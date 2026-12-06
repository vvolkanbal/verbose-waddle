"""Uçtan uca akış: veriyi yükle, skorla, sinyal üret, backtest yap, tarama raporu çıkar."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd

from bist import backtest, extras, fundamental, rates, strategies, technical
from bist.config import Settings
from bist.data import membership as membership_mod
from bist.data.clean import repair_corporate_actions
from bist.data.store import Store


@dataclass
class Context:
    settings: Settings
    universe: pd.DataFrame
    daily: dict
    indicators: dict
    regime: pd.Series
    signals: dict
    fundamentals: pd.DataFrame
    panel: pd.DataFrame
    closes: pd.DataFrame
    xu100: pd.Series
    usdtry: pd.Series
    warnings: list = field(default_factory=list)
    cash_rate: pd.Series | None = None  # günlük yıllık politika faizi (ondalık)
    membership: pd.DataFrame | None = None  # zamanında evren üyeliği (çeyreklik)
    extra_daily: dict = field(default_factory=dict)  # evren dışı holding iştirakleri (yalnız piyasa değeri için)
    corporate_fixes: pd.DataFrame | None = None  # onarılan kurumsal işlem sıçramaları
    crosscheck: pd.DataFrame | None = None  # son ikinci kaynak karşılaştırması

    @property
    def current_codes(self) -> set:
        u = self.universe
        return set(u.loc[u["current"], "code"]) if "current" in u else set(u["code"])

    @property
    def last_date(self) -> pd.Timestamp:
        return self.closes.index.max()


def drop_non_trading(d: pd.DataFrame) -> pd.DataFrame:
    """İşlem görmeyen günleri (işlem yasağı/durdurma: hacim 0 veya en düşük/en yüksek 0) atar.

    Bu satırlar bırakılırsa ``low <= stop`` sahte stop tetikler ve ATR haftalarca şişer.
    """
    bad = pd.Series(False, index=d.index)
    for col in ("volume", "low", "high", "close"):
        if col in d:
            bad |= ~(d[col] > 0)
    return d[~bad]


def _market_series(daily: dict, col: str) -> pd.Series:
    parts = [d[col] for d in daily.values() if col in d]
    return pd.concat(parts).groupby(level=0).last().sort_index().dropna() if parts else pd.Series(dtype=float)


def build_context(s: Settings, log=print) -> Context:
    store = Store(s)
    uni = store.universe()
    uni["current"] = True
    mem = store.membership() if s.universe_mode == "zamaninda" else None
    member = None
    if mem is not None and not mem.empty:
        broad = store.broad_universe()
        dl = membership_mod.delisted_frame(s.data_dir)[["code", "name", "group", "company", "sector"]]
        broad = dl if broad is None else pd.concat([broad, dl], ignore_index=True).drop_duplicates("code")
        extra = sorted(set(mem["code"]) - set(uni["code"]))
        if broad is not None and extra:
            add = broad[broad["code"].isin(extra)].copy()
            add["current"] = False
            uni = pd.concat([uni, add], ignore_index=True)
        log(f"Zamanında evren: {mem['date'].nunique()} çeyrek, {mem['code'].nunique()} farklı hisse "
            f"(bugünkü BIST 100 dışında {len(extra)}).")
    elif s.universe_mode == "zamaninda":
        log("Uyarı: zamanında evren üyeliği yok; bugünkü BIST 100 listesi kullanılıyor (veri güncellemesi gerekli).")
    codes = uni["code"].tolist()
    daily, fixes = {}, []
    for c, d in store.all_daily(codes).items():
        daily[c], ev = repair_corporate_actions(drop_non_trading(d))
        fixes += [{"kod": c, **e} for e in ev]
    fixes = pd.DataFrame(fixes, columns=["kod", "tarih", "ham_getiri_%", "sermaye_orani", "yontem",
                                         "duzeltilmis_getiri_%"])
    if mem is not None and not mem.empty:
        member = {c: membership_mod.daily_mask(mem, c, d.index) for c, d in daily.items()}
    stm = store.all_statements(codes)
    log(f"Veri: {len(daily)} hissenin günlük verisi, {stm['code'].nunique() if not stm.empty else 0} hissenin mali tablosu.")
    xu100 = _market_series(daily, "xu100")
    usd = _market_series(daily, "usdtry")
    regime = strategies.market_regime(xu100) if s.regime_filter else None
    ind, sigs = {}, {}
    for code, d in daily.items():
        d = d.dropna(subset=["close", "high", "low"])
        if len(d) < 250:
            continue
        ind[code] = technical.add_indicators(d)
        sigs[code] = strategies.signals(ind[code], s.strategies, regime)
        if member is not None:
            sigs[code] = sigs[code].mul(member[code].reindex(sigs[code].index).fillna(False), axis=0).astype(bool)
    fund = fundamental.build_fundamentals(stm, daily, s)
    panel = fundamental.daily_panel(fund, daily, uni, s, member)
    extra_daily = {}
    for c in set(extras.stake_table(s.data_dir)["istirak"]) - set(daily):
        d = store.daily(c)
        if d is not None and not d.empty:
            extra_daily[c] = drop_non_trading(d)
    if not panel.empty:
        panel = extras.add_to_panel(panel, daily, {c: d["mcap"] for c, d in extra_daily.items() if "mcap" in d},
                                    s.data_dir, s.history_window_days,
                                    banks=set(uni.loc[uni["sector"] == "Bankacılık", "code"]) if "sector" in uni else set())
    closes = pd.DataFrame({c: d["close"] for c, d in ind.items()}).sort_index()
    cur = set(uni.loc[uni["current"], "code"])
    warnings = data_quality({c: d for c, d in daily.items() if c in cur}, stm[stm["code"].isin(cur)] if not stm.empty else stm,
                            closes.index.max())
    cash_rate = rates.policy_rate(closes.index, s.data_dir)
    w = rates.rate_warning(max(pd.Timestamp.today(), closes.index.max()), closes.index.max(), s.data_dir)
    if w:
        warnings.append(w)
    recent = fixes[(fixes["kod"].isin(cur)) & (fixes["tarih"] > closes.index.max() - pd.Timedelta(days=365))]
    for r in recent.itertuples():
        warnings.append(f"{r.kod} {r.tarih.date()}: kaynakta düzeltilmemiş sermaye işlemi (tek günde "
                        f"%{r._3:+.0f}); {r.yontem}.")
    for w in warnings[:10]:
        log("  Uyarı: " + w)
    return Context(s, uni, daily, ind, regime if regime is not None else pd.Series(dtype=bool),
                   sigs, fund, panel, closes, xu100, usd, warnings, cash_rate, mem, extra_daily, fixes)


def data_quality(daily: dict, stm: pd.DataFrame, last: pd.Timestamp) -> list[str]:
    """Basit veri kalite kontrolleri."""
    out = []
    stale = {c: d.index.max() for c, d in daily.items() if len(d) and d.index.max() < last}
    if stale:
        out.append(f"Hesaplamada {last.date()} tarihli olmayan (eski) fiyat kullanıldı: "
                   + ", ".join(f"{c} ({v.date()})" for c, v in sorted(stale.items()))
                   + ". Otomatik yeniden indirme denendi; kaynakta yeni veri yok (işlem durdurma olabilir).")
    for c, d in daily.items():
        r = d["close"].pct_change().abs()
        n = int((r > 0.25).sum())
        if n > 3:
            out.append(f"{c}: {n} günde %25'ten büyük fiyat sıçraması (veri hatası olabilir)")
    if not stm.empty:
        latest = stm.groupby("code")["period"].max()
        lag = latest[latest < latest.max() - 100]
        if len(lag):
            out.append("Mali tablosu 1 yıldan eski: " + ", ".join(lag.index))
        bad = fundamental.identity_check(stm)
        for r in bad.itertuples():
            out.append(f"{r.kod} {r.donem}: bilanço özdeşliği tutmuyor ({r.sinama}, fark %{r._4:.1f}); "
                       "mali tablo yanlış okunuyor olabilir")
    if (last - pd.Timestamp.today().normalize()).days < -7:
        out.append(f"Son veri tarihi {last.date()}; veri güncellemesi gerekebilir.")
    return out


def cheap_map(ctx: Context, min_quality: float | None = None) -> dict[str, pd.Series]:
    """Hisse → gün bazında "ucuz" bayrağı. min_quality verilirse kalite eşiği ayrıca sıkılaştırılır."""
    p = ctx.panel
    flag = p["is_cheap"]
    if min_quality is not None:
        flag = flag & (p["quality"] >= min_quality)
    p = p.assign(_ok=flag.fillna(False).astype(bool))
    return {c: g.set_index("date")["_ok"] for c, g in p.groupby("code")}


def value_priority(ctx: Context) -> dict:
    p = ctx.panel.dropna(subset=["value_score"])
    return dict(zip(zip(p["code"], p["date"]), p["value_score"]))


@dataclass
class BacktestResult:
    trades_filtered: pd.DataFrame
    trades_unfiltered: pd.DataFrame
    stats_filtered: pd.DataFrame
    stats_unfiltered: pd.DataFrame
    portfolio: dict
    portfolio_stats: dict


def run_backtest(ctx: Context, log=print) -> BacktestResult:
    s = ctx.settings
    log("Backtest: temel filtreli ve filtresiz işlemler simüle ediliyor...")
    tf = backtest.run_trades(ctx.indicators, ctx.signals, s, cheap=cheap_map(ctx), bench=ctx.xu100)
    tu = backtest.run_trades(ctx.indicators, ctx.signals, s, bench=ctx.xu100)
    sf, su = backtest.stats_table(tf, s), backtest.stats_table(tu, s)
    groups = ctx.universe.set_index("code")["group"].to_dict()
    pf = backtest.run_portfolio(tf, ctx.closes, s, priority=value_priority(ctx), groups=groups,
                                cash_rate=ctx.cash_rate)
    ps = backtest.equity_stats(pf["equity"], ctx.xu100, ctx.usdtry, pf.get("cash_index"))
    ps["islem_sayisi"] = len(pf["trades"])
    ps["ort_doluluk_%"] = 100 * pf["exposure"].mean() if len(pf["exposure"]) else np.nan
    ps["nakit_faiz_geliri_TL"] = pf.get("cash_interest", 0.0)
    return BacktestResult(tf, tu, sf, su, pf, ps)


def strategy_summary(bt: BacktestResult) -> pd.DataFrame:
    """Her strateji için örneklem dışı ve tüm dönem özet (tarama tablosuna eklenir)."""
    st = bt.stats_filtered
    rows = {}
    for strat, g in st.groupby("strateji"):
        all_ = g[g["donem"] == "Tümü"].iloc[0]
        oos = g[g["donem"] == "Örneklem dışı"].iloc[0]
        rows[strat] = {
            "bt_islem": all_.get("islem", 0),
            "bt_isabet_%": all_.get("isabet_%", np.nan),
            "bt_kar_faktoru": all_.get("kar_faktoru", np.nan),
            "bt_ort_getiri_%": all_.get("ort_getiri_%", np.nan),
            "bt_ort_fazla_getiri_%": all_.get("ort_fazla_getiri_%", np.nan),
            "od_islem": oos.get("islem", 0),
            "od_kar_faktoru": oos.get("kar_faktoru", np.nan),
        }
    return pd.DataFrame(rows).T


def daily_scan(ctx: Context, bt: BacktestResult | None = None) -> dict:
    """Son işlem günü için ucuz hisse listesi ve al sinyalleri."""
    s = ctx.settings
    last = ctx.last_date
    cur = ctx.current_codes
    ranking = fundamental.latest_ranking(ctx.panel[ctx.panel["code"].isin(cur)], ctx.universe)
    cheap_codes = set(ranking.loc[ranking["is_cheap"], "code"])
    summary = strategy_summary(bt) if bt is not None else None
    rows = []
    for code, sg in ctx.signals.items():
        if code not in cur or last not in sg.index:
            continue
        today = sg.loc[last]
        fired = [k for k, v in today.items() if v]
        if not fired:
            continue
        d = ctx.indicators[code].loc[last]
        r = ranking[ranking["code"] == code]
        rr = r.iloc[0] if len(r) else pd.Series(dtype=object)
        atr = d["atr14"]
        stop = d["close"] - s.stop_atr * atr
        target = d["close"] + s.target_atr * atr if s.target_atr > 0 else np.nan
        risk = d["close"] - stop
        lot = math.floor(min(s.risk_per_trade * s.capital / risk, s.max_weight * s.capital / d["close"])) if risk > 0 else 0
        for strat in fired:
            row = {
                "kod": code, "sirket": rr.get("company"), "sektor": rr.get("sector"),
                "strateji": strategies.STRATEGY_LABELS.get(strat, strat), "_strat": strat,
                "temel_filtre": "GEÇTİ" if code in cheap_codes else "geçmedi",
                "kapanis": d["close"], "ucuzluk": rr.get("value_score"), "kalite": rr.get("quality"),
                "F/K": rr.get("pe"), "PD/DD": rr.get("pb"), "FD/FAVÖK": rr.get("ev_ebitda"),
                "stop": stop, "hedef": target, "lot": lot, "risk_TL": lot * risk,
                "RSI": d["rsi14"], "ADX": d["adx14"], "goreli_hacim": d["relvol"],
            }
            if summary is not None and strat in summary.index:
                row.update(summary.loc[strat].to_dict())
            rows.append(row)
    sig = pd.DataFrame(rows)
    if not sig.empty:
        sig = sig.sort_values(["temel_filtre", "ucuzluk"], ascending=[True, False]).reset_index(drop=True)
    regime_ok = bool(ctx.regime.reindex([last]).fillna(False).iloc[0]) if len(ctx.regime) else True
    return {"date": last, "signals": sig, "ranking": ranking, "regime_ok": regime_ok,
            "buy": sig[sig["temel_filtre"] == "GEÇTİ"] if not sig.empty else sig,
            "ignoring_regime": signals_ignoring_regime(ctx, ranking) if not regime_ok else pd.DataFrame()}


def signals_ignoring_regime(ctx: Context, ranking: pd.DataFrame) -> pd.DataFrame:
    """Piyasa rejimi olumsuzken, filtre olmasaydı son gün oluşacak sinyaller (bilgi amaçlı)."""
    last = ctx.last_date
    r = ranking.set_index("code")
    rows = []
    for code, d in ctx.indicators.items():
        if code not in r.index or last not in d.index:
            continue
        sg = strategies.signals(d.iloc[-260:], ctx.settings.strategies, None)
        if last not in sg.index:
            continue
        for strat, v in sg.loc[last].items():
            if v:
                rows.append({"kod": code, "sirket": r.at[code, "company"] if code in r.index else None,
                             "strateji": strategies.STRATEGY_LABELS.get(strat, strat),
                             "temel_filtre": "GEÇTİ" if code in r.index and r.at[code, "is_cheap"] else "geçmedi",
                             "kapanis": d.at[last, "close"],
                             "ucuzluk": r.at[code, "value_score"] if code in r.index else np.nan})
    out = pd.DataFrame(rows)
    return out.sort_values(["temel_filtre", "ucuzluk"], ascending=[True, False]).reset_index(drop=True) if len(out) else out


# ------------------------------------------------------------------ çıktılar
RANKING_COLS = {
    "code": "Kod", "company": "Şirket", "sector": "Sektör", "group": "Model grubu",
    "close": "Kapanış", "value_score": "Ucuzluk skoru", "quality": "Kalite skoru",
    "is_cheap": "Ucuz mu", "pe": "F/K", "pb": "PD/DD", "ev_ebitda": "FD/FAVÖK",
    "ev_sales": "FD/Satış", "roe": "ÖzK kârlılığı", "revenue_growth_usd": "Satış büyümesi (USD)",
    "earnings_growth_usd": "Kâr büyümesi (USD)", "div_yield": "Temettü verimi %",
    "peg_usd": "PEG (USD)", "nav_discount": "Holding iskontosu %",
    "nav_discount_pct": "İskonto 3 yıllık yüzdelik",
    "bank_pb_gap": "Banka PD/DD sapması (ROE'ye göre) %", "period": "Son mali dönem",
}


def ranking_table(ranking: pd.DataFrame) -> pd.DataFrame:
    t = ranking[[c for c in RANKING_COLS if c in ranking]].rename(columns=RANKING_COLS)
    t["Ucuz mu"] = t["Ucuz mu"].map({True: "EVET", False: ""})
    for c in ("Temettü verimi %", "Holding iskontosu %", "Banka PD/DD sapması (ROE'ye göre) %"):
        if c in t:
            t[c] = t[c] * 100
    return t


def save_report(ctx: Context, scan: dict, bt: BacktestResult | None, name: str = "tarama") -> str:
    os.makedirs(ctx.settings.path("raporlar"), exist_ok=True)
    out = ctx.settings.path("raporlar", f"{name}_{scan['date'].date()}.xlsx")
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        sig = scan["signals"].drop(columns=["_strat"], errors="ignore")
        sig.to_excel(xw, sheet_name="Sinyaller", index=False)
        ranking_table(scan["ranking"]).to_excel(xw, sheet_name="Ucuzluk sıralaması", index=False)
        extras.holding_report(ctx).to_excel(xw, sheet_name="Holding iskontosu", index=False)
        if bt is not None:
            bt.stats_filtered.to_excel(xw, sheet_name="Backtest (filtreli)", index=False)
            bt.stats_unfiltered.to_excel(xw, sheet_name="Backtest (filtresiz)", index=False)
            pd.DataFrame([bt.portfolio_stats]).T.rename(columns={0: "değer"}).to_excel(xw, sheet_name="Portföy")
            bt.trades_filtered.to_excel(xw, sheet_name="İşlemler (filtreli)", index=False)
        pd.DataFrame({"uyari": ctx.warnings}).to_excel(xw, sheet_name="Veri uyarıları", index=False)
        if ctx.corporate_fixes is not None and len(ctx.corporate_fixes):
            ctx.corporate_fixes.to_excel(xw, sheet_name="Veri düzeltmeleri", index=False)
    return out


def append_signal_log(ctx: Context, scan: dict) -> str | None:
    sig = scan["signals"]
    if sig.empty:
        return None
    path = ctx.settings.path("gunluk", "sinyal_gunlugu.csv")
    rec = sig[["kod", "_strat", "temel_filtre", "kapanis", "stop", "hedef", "ucuzluk", "kalite"]].copy()
    rec.insert(0, "tarih", scan["date"].date())
    rec.insert(1, "kayit_zamani", datetime.now().strftime("%Y-%m-%d %H:%M"))
    rec = rec.rename(columns={"_strat": "strateji"})
    if os.path.exists(path):
        old = pd.read_csv(path)
        rec = pd.concat([old, rec.astype({"tarih": str})]).drop_duplicates(["tarih", "kod", "strateji"], keep="first")
    rec.to_csv(path, index=False)
    return path
