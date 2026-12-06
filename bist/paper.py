"""Kâğıt üzerinde takip (ileriye dönük test).

Backtest geçmişe bakar; bu modül ise belirlenen başlangıç tarihinden sonra oluşan
sinyalleri, gerçek parayla işlem yapılmadan, backtest'teki kuralların aynısıyla
izler:

- Başlangıç tarihinden itibaren seçili stratejilerin temel filtreli sinyalleri
  ``backtest.run_trades`` ile simüle edilir. Böylece giriş, stop, iz süren stop,
  hedef ve süre kuralları backtest ile birebir aynıdır.
- İşlemler sınırlı sermayeli portföye ``backtest.run_portfolio`` ile yerleştirilir.
- Her sinyalin ilk görüldüğü an ``gunluk/kagit_gunlugu.csv`` dosyasına yazılır.
  Sinyal günü çalıştırılmadan sonradan yakalanan sinyaller "sonradan" diye
  işaretlenir; bunlar gerçek zamanlı test sayılmaz.
- Gerçekleşen sonuçlar, backtest'in örneklem dışı işlemlerinden yeniden
  örnekleme ile elde edilen beklenen aralıkla karşılaştırılır.
"""

from __future__ import annotations

import json
import math
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd

from bist import backtest, strategies
from bist.config import Settings

LOG_COLS = ["sinyal_tarihi", "kod", "strateji", "ilk_gorulme", "kayit", "sinyal_kapanis", "ucuzluk"]


# Birbirinden bağımsız kâğıt portföyler. Her biri kendi başlangıç tarihi, sermayesi
# ve günlüğüyle tutulur; yan yana karşılaştırılır.
VARIANTS = {
    "kirilim": {"label": "Kırılım (4 ATR hedef)", "strategies": ("kirilim",), "overrides": {"target_atr": 4.0}},
    "kirilim_hedefsiz": {"label": "Kırılım (hedefsiz)", "strategies": ("kirilim",), "overrides": {"target_atr": 0.0}},
    "ucuz_rejim": {"label": "Ucuz + rejim (hedefsiz, teknik sinyalsiz)", "strategies": ("ucuz_rejim",),
                   "overrides": {"target_atr": 0.0}},
    # 2026-12-06'da, geçmiş sonuçlarına bakılmadan önce tanımlanan ileriye dönük test adayları.
    # Kuralları değiştirmeyin; değişiklik yeni bir portföy olarak eklenmelidir.
    "kirilim_kalite": {"label": "Kırılım + kalite ≥ 70 (hedefsiz)", "strategies": ("kirilim",),
                       "overrides": {"target_atr": 0.0}, "min_quality": 70.0},
    "ucuz_trend": {"label": "Ucuz + hisse trendi (hedefsiz)", "strategies": ("ucuz_trend",),
                   "overrides": {"target_atr": 0.0}},
}


def _files(key: str) -> tuple[tuple, tuple]:
    """(günlük, durum) dosya yolları. İlk portföy eski dosya adlarını korur."""
    tag = "" if key == "kirilim" else f"_{key}"
    return ("gunluk", f"kagit{tag}_gunlugu.csv"), ("gunluk", f"kagit{tag}_ayar.json")


# ------------------------------------------------------------------ durum
def load_state(s: Settings, key: str = "kirilim") -> dict | None:
    path = s.path(*_files(key)[1])
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def init_state(s: Settings, start: pd.Timestamp, capital: float, reset: bool = False,
               key: str = "kirilim") -> dict:
    """Takibin başlangıç tarihini ve sermayesini kalıcı olarak kaydeder.

    Kayıt varsa ve reset istenmemişse mevcut kayıt döner (sonradan değişen form
    değerleri geçmiş sonuçları değiştirmesin diye).
    """
    log_file, state_file = _files(key)
    state = load_state(s, key)
    if state is not None and not reset:
        return state
    os.makedirs(s.path("gunluk"), exist_ok=True)
    if reset:
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        for parts in (log_file, state_file):
            p = s.path(*parts)
            if os.path.exists(p):
                root, ext = os.path.splitext(p)
                shutil.move(p, f"{root}_arsiv_{stamp}{ext}")
    state = {"baslangic": str(pd.Timestamp(start).date()), "sermaye": float(capital),
             "olusturma": datetime.now().strftime("%Y-%m-%d %H:%M"),
             "portfoy": key, "ad": VARIANTS.get(key, {}).get("label", key)}
    with open(s.path(*state_file), "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
    return state


def update_log(s: Settings, trades: pd.DataFrame, last_date: pd.Timestamp, now: str | None = None,
               key: str = "kirilim") -> pd.DataFrame:
    """Yeni görülen sinyalleri günlüğe ekler; eski kayıtlara dokunmaz."""
    path = s.path(*_files(key)[0])
    old = pd.read_csv(path, dtype={"sinyal_tarihi": str}) if os.path.exists(path) else pd.DataFrame(columns=LOG_COLS)
    seen = set(zip(old["sinyal_tarihi"].astype(str), old["kod"], old["strateji"]))
    now = now or datetime.now().strftime("%Y-%m-%d %H:%M")
    rows = []
    for _, t in trades.iterrows():
        key = (str(pd.Timestamp(t["signal_date"]).date()), t["code"], t["strategy"])
        if key in seen:
            continue
        rows.append({"sinyal_tarihi": key[0], "kod": key[1], "strateji": key[2], "ilk_gorulme": now,
                     "kayit": "zamanında" if pd.Timestamp(t["signal_date"]) == last_date else "sonradan",
                     "sinyal_kapanis": t.get("signal_close", np.nan), "ucuzluk": t.get("value_score", np.nan)})
    log = pd.concat([old, pd.DataFrame(rows, columns=LOG_COLS)], ignore_index=True) if rows else old
    os.makedirs(os.path.dirname(path), exist_ok=True)
    log.to_csv(path, index=False)
    return log


# ------------------------------------------------------------------ değerlendirme
def expected_range(base: pd.Series, n: int, q=(0.05, 0.95), draws: int = 4000, seed: int = 0) -> tuple:
    """Backtest işlemlerinden n'lik örneklerin ortalaması için %5-%95 aralığı."""
    base = pd.Series(base).dropna().to_numpy(float)
    if n <= 0 or len(base) < 10:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    means = rng.choice(base, size=(draws, n), replace=True).mean(axis=1)
    return tuple(np.quantile(means, q))


def verdict(n: int, mean_r: float, rng: tuple, pf: float, excess: float, s: Settings) -> tuple[str, str]:
    """(durum, açıklama). Eşikler ayarlardan gelir; değer yargısı içerir."""
    lo, hi = rng
    if n < s.paper_min_trades:
        return ("YETERSİZ ÖRNEK",
                f"{n} kapanan işlem var; değerlendirme için en az {s.paper_min_trades} gerekir. "
                "Az işlemle görülen başarı veya başarısızlık büyük ölçüde şanstır.")
    if not np.isnan(lo) and mean_r < lo:
        return ("BEKLENTİNİN ALTINDA",
                "Ortalama R, backtest'e göre beklenen aralığın altında. Gerçek parayla başlamayın; "
                "piyasa koşulu, veri veya kural sorunu olup olmadığını inceleyin.")
    ok_go = n >= s.paper_go_trades and pf >= s.paper_go_profit_factor and excess > 0
    if ok_go:
        return ("GEÇİŞ ÖLÇÜTLERİ SAĞLANDI",
                f"En az {s.paper_go_trades} işlem, kâr faktörü ≥ {s.paper_go_profit_factor} ve endekse göre "
                "pozitif fazla getiri. Gerçek parayla küçük ölçekte (ör. planlanan sermayenin bir kısmı) "
                "başlamak düşünülebilir.")
    if not np.isnan(hi) and mean_r > hi:
        return ("BEKLENTİNİN ÜSTÜNDE", "Sonuç backtest beklentisinden iyi; şans payı yüksek olabilir. Takibe devam.")
    return ("BACKTEST İLE UYUMLU", "Sonuçlar beklenen aralıkta. Geçiş ölçütleri sağlanana kadar takibe devam.")


def portfolio_gate(evaluation: dict, summary: dict) -> dict:
    """Önceden kaydedilmiş ek karar kuralı (0.11.0): işlem ölçütleri sağlansa bile portföy aynı
    dönemde nakdin (para piyasası) gerisindeyse geçiş verilmez. Backtest'te stratejilerin asıl
    rakibinin endeks değil nakit olduğu görüldüğü için eklendi."""
    if evaluation.get("status") != "GEÇİŞ ÖLÇÜTLERİ SAĞLANDI":
        return evaluation
    got, cash = summary.get("getiri_%", np.nan), summary.get("nakit_ayni_donem_%", np.nan)
    if np.isfinite(got) and np.isfinite(cash) and got < cash:
        return {**evaluation, "status": "NAKDİ GEÇEMEDİ",
                "text": f"İşlem ölçütleri sağlandı ama portföy getirisi (%{got:.1f}) aynı dönemde nakdin "
                        f"(%{cash:.1f}) gerisinde. Hisse riski almanın karşılığı yok; takibe devam."}
    return evaluation


# ------------------------------------------------------------------ ana akış
@dataclass
class PaperResult:
    key: str
    label: str
    start: pd.Timestamp
    capital: float
    last_date: pd.Timestamp
    summary: dict
    pending: pd.DataFrame
    open: pd.DataFrame
    closed: pd.DataFrame
    skipped: pd.DataFrame
    evaluation: dict
    equity: pd.Series
    log: pd.DataFrame
    notes: list = field(default_factory=list)


def _paper_signals(ctx, names) -> dict:
    regime = ctx.regime if ctx.settings.regime_filter and len(ctx.regime) else None
    return {c: strategies.signals(d, names, regime) for c, d in ctx.indicators.items()}


def track(ctx, variant: str = "kirilim", start: str | None = None, capital: float | None = None,
          reset: bool = False) -> PaperResult:
    """Bir kâğıt portföyü günceller. İlk çağrıda başlangıç son işlem günüdür."""
    from bist.pipeline import cheap_map, value_priority  # döngüsel içe aktarmayı önle

    if variant not in VARIANTS:
        raise ValueError(f"Bilinmeyen kâğıt portföy: {variant}. Seçenekler: {', '.join(VARIANTS)}")
    spec = VARIANTS[variant]
    s = ctx.settings.with_overrides(**spec["overrides"])
    last = ctx.last_date
    state = init_state(s, pd.Timestamp(start) if start else last, capital or s.capital, reset=reset, key=variant)
    p_start, p_cap = pd.Timestamp(state["baslangic"]), float(state["sermaye"])
    names = spec["strategies"]
    sp = s.with_overrides(backtest_start=str(p_start.date()), capital=p_cap)
    notes = []
    if p_start > last:
        notes.append(f"Başlangıç tarihi ({p_start.date()}) son veri gününden sonra.")

    sigs = _paper_signals(ctx, names)
    cheap = cheap_map(ctx, spec.get("min_quality"))
    prio = value_priority(ctx)
    groups = ctx.universe.set_index("code")["group"].to_dict()
    company = ctx.universe.set_index("code")["company"].to_dict() if "company" in ctx.universe else {}

    trades = backtest.run_trades(ctx.indicators, sigs, sp, cheap=cheap, start=sp.backtest_start, bench=ctx.xu100)
    trades["signal_close"] = [ctx.closes.at[d, c] if c in ctx.closes and d in ctx.closes.index else np.nan
                              for c, d in zip(trades["code"], trades["signal_date"])]
    trades["value_score"] = [prio.get((c, d), np.nan) for c, d in zip(trades["code"], trades["signal_date"])]
    log = update_log(s, trades, last, key=variant)
    late = set(zip(log.loc[log["kayit"] == "sonradan", "sinyal_tarihi"].astype(str), log.loc[log["kayit"] == "sonradan", "kod"]))
    trades["kayit"] = ["sonradan" if (str(pd.Timestamp(d).date()), c) in late else "zamanında"
                       for c, d in zip(trades["code"], trades["signal_date"])]

    active = trades[trades["status"].isin(["acik", "kapali"])]
    pf = backtest.run_portfolio(active, ctx.closes, sp, priority=prio, groups=groups,
                                cash_rate=getattr(ctx, "cash_rate", None))
    eq = pf["equity"]
    taken = pf["trades"]
    key = lambda df: set(zip(df["code"], df["signal_date"])) if len(df) else set()  # noqa: E731
    taken_keys = key(taken)
    skipped = active[[k not in taken_keys for k in zip(active["code"], active["signal_date"])]]

    equity_now = float(eq.iloc[-1]) if len(eq) else p_cap
    exposure_now = float(pf["exposure"].iloc[-1]) if len(pf["exposure"]) else 0.0
    cash_now = float(pf.get("cash", equity_now * (1 - exposure_now)))

    # açık ve kapanan pozisyonlar (portföye alınanlar)
    def lbl(x):
        return strategies.STRATEGY_LABELS.get(x, x)

    open_rows, closed_rows = [], []
    for _, t in taken.iterrows() if len(taken) else []:
        base = {"kod": t["code"], "sirket": company.get(t["code"]), "strateji": lbl(t["strategy"]),
                "kayit": t.get("kayit"), "sinyal": t["signal_date"].date(), "giris_tarihi": t["entry_date"].date(),
                "giris": t["entry"], "lot": int(t["lot"])}
        if t["status"] == "acik":
            px = t["mark_px"]
            open_rows.append({**base, "son_kapanis": px, "guncel_stop": t["stop_now"], "hedef": t["target"],
                              "kz_%": 100 * t["ret"], "kz_TL": t["lot"] * (px - t["entry"]), "R": t["r_multiple"],
                              "gun": int(t["days"]), "kalan_gun": int(max(s.max_hold_days - t["days"], 0)),
                              "xu100_%": 100 * t["xu100_ret"]})
        else:
            closed_rows.append({**base, "cikis_tarihi": t["exit_date"].date(), "cikis": t["exit_px"],
                                "neden": t["reason"], "getiri_%": 100 * t["ret"], "R": t["r_multiple"],
                                "kz_TL": t["lot"] * (t["exit_px"] * (1 - s.slippage) * (1 - s.commission)
                                                     - t["entry"] * (1 + s.commission)),
                                "gun": int(t["days"]), "xu100_%": 100 * t["xu100_ret"],
                                "fazla_getiri_%": 100 * t["excess"]})
    open_df, closed_df = pd.DataFrame(open_rows), pd.DataFrame(closed_rows)

    # bugünkü sinyaller: yarın AOF'tan alınacak; lot mevcut portföy ve sınırlarla
    pend = trades[trades["status"] == "bekliyor"].sort_values("value_score", ascending=False)
    held = {c for c in pf["open_positions"]}
    n_open = len(held)
    group_count = pd.Series([groups.get(c) for c in held]).value_counts().to_dict() if held else {}
    pend_rows, cash_left = [], cash_now
    for _, t in pend.iterrows():
        code = t["code"]
        d = ctx.indicators[code].loc[t["signal_date"]]
        close, atr = d["close"], d["atr14"]
        stop_est = close - s.stop_atr * atr
        why, lot = "", 0
        if code in held:
            why = "zaten portföyde"
        elif n_open >= s.max_positions:
            why = f"en fazla {s.max_positions} pozisyon doldu"
        elif s.max_per_group and group_count.get(groups.get(code), 0) >= s.max_per_group:
            why = "aynı gruptan sınır doldu"
        elif close - stop_est > 0:
            lot = math.floor(min(s.risk_per_trade * equity_now / (close - stop_est),
                                 s.max_weight * equity_now / close, cash_left / (close * (1 + s.commission))))
            if lot < 1:
                why = "yetersiz nakit"
        if lot >= 1 and not why:
            n_open += 1
            group_count[groups.get(code)] = group_count.get(groups.get(code), 0) + 1
            cash_left -= lot * close * (1 + s.commission)
        pend_rows.append({"kod": code, "sirket": company.get(code), "strateji": lbl(t["strategy"]),
                          "sinyal_kapanis": close, "ucuzluk": t["value_score"],
                          "tahmini_stop": stop_est,
                          "tahmini_hedef": close + s.target_atr * atr if s.target_atr > 0 else np.nan,
                          "onerilen_lot": lot if not why else 0, "tutar_TL": (lot * close) if not why else 0,
                          "durum": "YARIN AL (AOF)" if not why else "alınmayacak: " + why})
    pend_df = pd.DataFrame(pend_rows)
    n_not_taken = 0
    if len(pend_df):
        n_not_taken = int((pend_df["durum"] != "YARIN AL (AOF)").sum())
        pend_df = pend_df[pend_df["durum"] == "YARIN AL (AOF)"].reset_index(drop=True)

    # özet
    b = ctx.xu100.reindex(eq.index).ffill() if len(eq) else pd.Series(dtype=float)
    summary = {
        "baslangic": str(p_start.date()), "son_gun": str(last.date()),
        "baslangic_sermaye_TL": p_cap, "guncel_deger_TL": equity_now, "nakit_TL": cash_now,
        "nakit_faiz_geliri_TL": float(pf.get("cash_interest", 0.0)),
        "getiri_%": 100 * (equity_now / p_cap - 1),
        "xu100_ayni_donem_%": 100 * (b.iloc[-1] / b.iloc[0] - 1) if len(b.dropna()) > 1 else 0.0,
        "en_buyuk_dusus_%": 100 * float((eq / eq.cummax() - 1).min()) if len(eq) else 0.0,
        "nakit_ayni_donem_%": (100 * float(pf["cash_index"].iloc[-1] / pf["cash_index"].iloc[0] - 1)
                               if pf.get("cash_index") is not None and len(pf["cash_index"]) else 0.0),
        "acik_pozisyon": len(open_df), "kapanan_islem": len(closed_df),
        "yarin_alinacak": len(pend_df),
        "kapasite_nedeniyle_alinmayan_sinyal": n_not_taken,
        "stratejiler": ", ".join(lbl(x) for x in names),
    }
    if s.regime_filter and len(ctx.regime) and not bool(ctx.regime.reindex([last]).fillna(False).iloc[0]):
        notes.append("Piyasa rejimi olumsuz (XU100 200 günlük ortalamanın altında): yeni sinyal üretilmez, "
                     "açık pozisyonlar kurallarına göre izlenmeye devam eder.")
    evaluation = portfolio_gate(evaluate(ctx, trades, names, p_start, cheap, s), summary)
    return PaperResult(variant, spec["label"], p_start, p_cap, last, summary, pend_df, open_df, closed_df, skipped, evaluation, eq, log, notes)


def evaluate(ctx, trades: pd.DataFrame, names, p_start: pd.Timestamp, cheap, s: Settings | None = None) -> dict:
    """Gerçekleşen (bağımsız) işlemleri backtest beklentisiyle karşılaştırır."""
    s = s or ctx.settings
    sigs = _paper_signals(ctx, names)
    hist = backtest.run_trades(ctx.indicators, sigs, s, cheap=cheap, bench=ctx.xu100)
    hist = hist[(hist["status"] == "kapali") & (hist["signal_date"] < p_start)]
    base = hist[hist["signal_date"] >= pd.Timestamp(s.oos_start)]
    base_label = "örneklem dışı (2023 sonrası)"
    if len(base) < 30:
        base, base_label = hist, "tüm backtest dönemi"
    exp = backtest.trade_stats(base) if len(base) else {"islem": 0}
    real = trades[(trades["status"] == "kapali") & (trades["kayit"] == "zamanında")] if "kayit" in trades else trades.iloc[0:0]
    got = backtest.trade_stats(real) if len(real) else {"islem": 0}
    n = got.get("islem", 0)
    rng_r = expected_range(base["r_multiple"], n) if n else (np.nan, np.nan)
    rng_win = tuple(100 * x for x in expected_range((base["ret"] > 0).astype(float), n)) if n else (np.nan, np.nan)
    status, text = verdict(n, got.get("ort_R", np.nan), rng_r, got.get("kar_faktoru", np.nan),
                           got.get("ort_fazla_getiri_%", np.nan), s)
    rows = []
    for k, lab in (("islem", "Kapanan işlem"), ("isabet_%", "İsabet %"), ("ort_getiri_%", "Ort. getiri %"),
                   ("kar_faktoru", "Kâr faktörü"), ("ort_R", "Ort. R"), ("ort_fazla_getiri_%", "Ort. fazla getiri %"),
                   ("medyan_gun", "Medyan gün")):
        rows.append({"olcut": lab, "kagit_takip": got.get(k, np.nan), "backtest_beklenti": exp.get(k, np.nan)})
    table = pd.DataFrame(rows)
    table["beklenen_aralik_%5_%95"] = ""
    if n:
        table.loc[table["olcut"] == "Ort. R", "beklenen_aralik_%5_%95"] = f"{rng_r[0]:.2f} … {rng_r[1]:.2f}"
        table.loc[table["olcut"] == "İsabet %", "beklenen_aralik_%5_%95"] = f"{rng_win[0]:.0f} … {rng_win[1]:.0f}"
    return {"status": status, "text": text, "table": table, "base_label": base_label,
            "base_trades": len(base), "counted": n,
            "late_closed": int(((trades["status"] == "kapali") & (trades.get("kayit") == "sonradan")).sum())
            if "kayit" in trades else 0}


# ------------------------------------------------------------------ çıktı
def save_report(ctx, res: PaperResult) -> str:
    os.makedirs(ctx.settings.path("raporlar"), exist_ok=True)
    tag = "" if res.key == "kirilim" else f"_{res.key}"
    out = ctx.settings.path("raporlar", f"kagit_takip{tag}_{res.last_date.date()}.xlsx")
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        pd.Series(res.summary).to_frame("değer").to_excel(xw, sheet_name="Özet")
        res.pending.to_excel(xw, sheet_name="Yarın alınacak", index=False)
        res.open.to_excel(xw, sheet_name="Açık pozisyonlar", index=False)
        res.closed.to_excel(xw, sheet_name="Kapanan işlemler", index=False)
        ev = res.evaluation
        pd.DataFrame({"durum": [ev["status"]], "açıklama": [ev["text"]], "kıyas tabanı": [ev["base_label"]]}
                     ).to_excel(xw, sheet_name="Değerlendirme", index=False)
        ev["table"].to_excel(xw, sheet_name="Değerlendirme", index=False, startrow=3)
        if len(res.equity):
            res.equity.rename("portföy_TL").to_frame().to_excel(xw, sheet_name="Portföy değeri")
        res.log.to_excel(xw, sheet_name="Sinyal günlüğü", index=False)
    return out


def compare(results: list[PaperResult]) -> pd.DataFrame:
    """Kâğıt portföylerin yan yana özeti."""
    rows = []
    for r in results:
        t = r.evaluation["table"].set_index("olcut")["kagit_takip"]
        rows.append({"portföy": r.label, "başlangıç": r.summary["baslangic"],
                     "değer_TL": r.summary["guncel_deger_TL"], "getiri_%": r.summary["getiri_%"],
                     "xu100_%": r.summary["xu100_ayni_donem_%"], "nakit_%": r.summary.get("nakit_ayni_donem_%"),
                     "maks_düşüş_%": r.summary["en_buyuk_dusus_%"],
                     "açık": r.summary["acik_pozisyon"], "yarın_al": r.summary["yarin_alinacak"],
                     "sayılan_kapanan": r.evaluation["counted"], "ort_R": t.get("Ort. R"),
                     "kâr_faktörü": t.get("Kâr faktörü"), "durum": r.evaluation["status"]})
    return pd.DataFrame(rows)
