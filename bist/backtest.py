"""Backtest motoru.

Kurallar
- Sinyal gün kapanışında oluşur; giriş ertesi günün ağırlıklı ortalama fiyatından
  (AOF) yapılır. Açılış fiyatı kaynakta olmadığı için AOF, gerçekçi bir dolum
  fiyatı olarak kullanılır.
- Başlangıç stopu: giriş - stop_atr × ATR(14). İz süren stop: en yüksek kapanış
  - trail_atr × ATR. Hedef: giriş + target_atr × ATR. Süre sınırı: max_hold_days.
- Aynı gün hem stop hem hedef görülürse stop varsayılır (tedbirli).
- Stop, gün içi en düşük fiyatla tetiklenir; AOF stopun altındaysa (boşluklu
  düşüş) çıkış AOF'tan yapılır.
- Tavan kilitli günde alınamaz, taban kilitli günde satılamaz (ertesi güne kalır).
- Her yönde komisyon ve kayma uygulanır.
- Elde tutma sırasında hak kullanım günü gelen nakit temettünün stopajı (``dividend_tax``)
  getiriden düşülür (kaynağın düzeltilmiş fiyatları temettüyü brüt yeniden yatırılmış sayar).
- Portföyde pozisyon, 20 günlük medyan işlem hacminin ``max_adv_frac`` oranıyla sınırlanır ve
  emir büyüklüğüne göre kare kök piyasa etkisi maliyeti (``impact_k``) eklenir.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from bist.config import Settings


def _locks(close, high, low):
    prev = np.roll(close, 1)
    prev[0] = np.nan
    flat = np.isclose(high, low)
    with np.errstate(invalid="ignore"):
        up = flat & (close >= prev * 1.095)
        down = flat & (close <= prev * 0.905)
    return up, down


def simulate_trade(d: pd.DataFrame, i: int, s: Settings, arrays: dict | None = None) -> dict | None:
    """d.index[i] günü kapanışta oluşan sinyal için tek işlemi simüle eder."""
    a = arrays or prepare_arrays(d)
    n = len(a["close"])
    e = i + 1
    if e >= n:
        return {"status": "bekliyor", "signal_i": i}
    if a["lock_up"][e]:
        return None
    atr0 = a["atr"][i]
    if not (atr0 > 0) or not (a["vwap"][e] > 0):
        return None
    entry = a["vwap"][e] * (1 + s.slippage)
    stop0 = entry - s.stop_atr * atr0
    target = entry + s.target_atr * atr0 if s.target_atr > 0 else math.inf
    stop, highest = stop0, entry
    pending = None
    exit_i = exit_px = reason = None
    for k in range(e, n):
        if pending:
            if not a["lock_down"][k]:
                exit_i, exit_px, reason = k, a["vwap"][k], pending
                break
            continue
        if k > e and s.trail_atr > 0 and a["atr"][k - 1] > 0:
            stop = max(stop, highest - s.trail_atr * a["atr"][k - 1])
        if a["low"][k] <= stop:
            why = "stop" if stop <= stop0 + 1e-9 else "iz_stop"
            if a["lock_down"][k]:
                pending = why
                continue
            exit_i, exit_px, reason = k, min(stop, a["vwap"][k]), why
            break
        if a["high"][k] >= target:
            exit_i, exit_px, reason = k, target, "hedef"
            break
        highest = max(highest, a["close"][k])
        if k - e + 1 >= s.max_hold_days:
            exit_i, exit_px, reason = k, a["close"][k], "sure"
            break
    idx = d.index
    rec = {
        "signal_date": idx[i], "entry_date": idx[e], "entry": entry,
        "stop0": stop0, "target": target if math.isfinite(target) else np.nan,
    }
    if exit_i is None and a.get("delisted"):  # hisse borsadan çıktı: son fiyattan kapatılır
        exit_i, exit_px, reason = n - 1, a["close"][n - 1], "borsadan_cikis"
    if exit_i is None:  # işlem hâlâ açık
        last = n - 1
        px = a["close"][last]
        rec.update(status="acik", exit_date=pd.NaT, exit_px=np.nan, reason="acik",
                   days=last - e + 1, mark_px=px)
        net_exit = px * (1 - s.slippage) * (1 - s.commission)
    else:
        rec.update(status="kapali", exit_date=idx[exit_i], exit_px=exit_px, reason=reason,
                   days=exit_i - e + 1, mark_px=exit_px)
        net_exit = exit_px * (1 - s.slippage) * (1 - s.commission)
    rec["stop_now"] = stop  # açık işlemde bir sonraki gün için geçerli stop seviyesi
    last_k = exit_i if exit_i is not None else n - 1
    div = float(a["div"][e + 1:last_k + 1].sum()) if "div" in a else 0.0
    rec["div_tax"] = s.dividend_tax * div  # hisse başı, düzeltilmiş fiyat biriminde
    net_exit -= rec["div_tax"] * (1 - s.slippage) * (1 - s.commission)
    rec["adv20"] = a["adv"][i] if "adv" in a else np.nan
    rec["atr_pct"] = atr0 / a["close"][i] if a["close"][i] > 0 else np.nan
    rec["ret"] = net_exit / (entry * (1 + s.commission)) - 1
    rec["r_multiple"] = (rec["mark_px"] - entry) / (entry - stop0)
    return rec


def prepare_arrays(d: pd.DataFrame) -> dict:
    close = d["close"].to_numpy(float)
    high = d["high"].to_numpy(float)
    low = d["low"].to_numpy(float)
    up, down = _locks(close, high, low)
    out = {"close": close, "high": high, "low": low, "vwap": d["vwap"].to_numpy(float),
           "atr": d["atr14"].to_numpy(float), "lock_up": up, "lock_down": down}
    if "volume" in d:
        out["adv"] = d["volume"].rolling(20, min_periods=10).median().to_numpy(float)
    if "close_raw" in d:
        from bist.extras import dividend_events
        ev = dividend_events(d)
        out["div"] = pd.Series(0.0, index=d.index).add(ev, fill_value=0.0).reindex(d.index).fillna(0.0).to_numpy(float)
    return out


def run_trades(ind: dict[str, pd.DataFrame], sigs: dict[str, pd.DataFrame], s: Settings,
               cheap: dict[str, pd.Series] | None = None, start: str | None = None,
               bench: pd.Series | None = None) -> pd.DataFrame:
    """Tüm sinyalleri bağımsız işlemler olarak simüle eder.

    cheap verilirse yalnız sinyal günü "ucuz" olan hisselerdeki sinyaller alınır.
    Aynı hisse ve stratejide açık işlem varken gelen yeni sinyal atlanır.
    """
    start_ts = pd.Timestamp(start or s.backtest_start)
    global_last = max((d.index[-1] for d in ind.values() if len(d)), default=pd.Timestamp.max)
    rows = []
    for code, d in ind.items():
        sg = sigs.get(code)
        if sg is None or sg.empty:
            continue
        arrays = prepare_arrays(d)
        # veri, tüm verinin son gününden 10 günden fazla önce bitiyorsa hisse borsadan çıkmıştır
        arrays["delisted"] = bool(len(d)) and (global_last - d.index[-1]).days > 10
        ok = None
        if cheap is not None:
            ok = cheap.get(code, pd.Series(dtype=bool)).reindex(d.index).fillna(False).astype(bool).to_numpy()
        pos = {dt: k for k, dt in enumerate(d.index)}
        for strat in sg.columns:
            busy_until = -1
            for dt in sg.index[sg[strat].to_numpy()]:
                if dt < start_ts:
                    continue
                i = pos[dt]
                if i <= busy_until or (ok is not None and not ok[i]):
                    continue
                rec = simulate_trade(d, i, s, arrays)
                if rec is None:
                    continue
                rec.update(code=code, strategy=strat)
                if rec["status"] == "bekliyor":
                    rec["signal_date"] = dt
                    rows.append(rec)
                    continue
                busy_until = pos[rec["exit_date"]] if rec["status"] == "kapali" else len(d)
                rows.append(rec)
    cols = ["code", "strategy", "status", "signal_date", "entry_date", "entry", "stop0", "target",
            "exit_date", "exit_px", "reason", "days", "mark_px", "ret", "r_multiple",
            "xu100_ret", "excess", "stop_now", "div_tax", "adv20", "atr_pct"]
    df = pd.DataFrame(rows)
    for c in cols:
        if c not in df:
            df[c] = np.nan
    if bench is not None and len(df):
        add_benchmark(df, bench)
    return df[cols].sort_values(["signal_date", "code"]).reset_index(drop=True)


def add_benchmark(df: pd.DataFrame, bench: pd.Series) -> None:
    """İşlemle aynı tarih aralığında XU100 getirisi ve işlemin endekse göre fazla getirisi."""
    b = bench.sort_index().dropna()
    if b.empty:
        return
    b = b[~b.index.duplicated(keep="last")]
    idx, vals = b.index.to_numpy(), b.to_numpy(float)

    def asof(dates: pd.Series) -> np.ndarray:
        d = pd.to_datetime(dates).to_numpy()
        pos = np.searchsorted(idx, d, side="right") - 1
        out = np.where(pos >= 0, vals[np.clip(pos, 0, None)], np.nan)
        return np.where(pd.isna(d), np.nan, out)

    start_v = asof(df["entry_date"])
    end_v = asof(df["exit_date"].fillna(b.index[-1]))
    df["xu100_ret"] = end_v / start_v - 1
    df["excess"] = df["ret"] - df["xu100_ret"]


# ------------------------------------------------------------------ istatistik
def trade_stats(trades: pd.DataFrame) -> dict:
    t = trades[trades["status"] == "kapali"]
    n = len(t)
    if n == 0:
        return {"islem": 0}
    r = t["ret"]
    wins, losses = r[r > 0], r[r <= 0]
    pf = wins.sum() / abs(losses.sum()) if losses.sum() != 0 else np.inf
    return {
        "islem": n,
        "isabet_%": 100 * len(wins) / n,
        "ort_getiri_%": 100 * r.mean(),
        "ort_kazanc_%": 100 * wins.mean() if len(wins) else 0.0,
        "ort_kayip_%": 100 * losses.mean() if len(losses) else 0.0,
        "kar_faktoru": pf,
        "ort_R": t["r_multiple"].mean(),
        "medyan_gun": t["days"].median(),
        **_excess_stats(t),
    }


def _excess_stats(t: pd.DataFrame) -> dict:
    if "excess" not in t or not t["excess"].notna().any():
        return {"ort_fazla_getiri_%": np.nan, "endeksi_gecen_%": np.nan}
    x = t["excess"].dropna()
    return {"ort_fazla_getiri_%": 100 * x.mean(), "endeksi_gecen_%": 100 * (x > 0).mean()}


def stats_table(trades: pd.DataFrame, s: Settings) -> pd.DataFrame:
    """Strateji × dönem (tümü / örneklem içi / örneklem dışı) istatistikleri."""
    oos = pd.Timestamp(s.oos_start)
    rows = []
    for strat in ["TÜMÜ"] + sorted(trades["strategy"].dropna().unique()):
        t = trades if strat == "TÜMÜ" else trades[trades["strategy"] == strat]
        for label, sub in (("Tümü", t), ("Örneklem içi", t[t["signal_date"] < oos]),
                           ("Örneklem dışı", t[t["signal_date"] >= oos])):
            rows.append({"strateji": strat, "donem": label, **trade_stats(sub)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ portföy
def run_portfolio(trades: pd.DataFrame, closes: pd.DataFrame, s: Settings,
                  priority: pd.Series | None = None, groups: dict | None = None,
                  cash_rate: pd.Series | None = None) -> dict:
    """Sınırlı sermaye ile işlemleri sırayla alan portföy simülasyonu.

    trades: run_trades çıktısı. closes: tarih × hisse kapanış tablosu.
    priority: (code, signal_date) -> öncelik (yüksek önce), ör. ucuzluk skoru.
    cash_rate: tarih → yıllık faiz (ondalık). Verilirse ve ``s.cash_yield`` açıksa boştaki
    nakit, faizin ``s.cash_yield_factor`` katı kadar getiri kazanır.
    """
    from bist.rates import cash_growth
    t = trades[trades["status"].isin(["kapali", "acik"])].copy()
    if priority is not None:
        t["prio"] = [priority.get((c, d), 0.0) for c, d in zip(t["code"], t["signal_date"])]
    else:
        t["prio"] = 0.0
    t = t.sort_values(["entry_date", "prio"], ascending=[True, False])
    by_entry = {d: g for d, g in t.groupby("entry_date")}
    by_exit: dict = {}
    dates = closes.index[closes.index >= pd.Timestamp(s.backtest_start)]
    closes = closes.ffill()
    cash, equity_prev = s.capital, s.capital
    positions: dict[str, dict] = {}
    equity, taken, exposure = [], [], []
    use_cash = cash_rate is not None and getattr(s, "cash_yield", False)
    growth = cash_growth(dates, cash_rate, s.cash_yield_factor) if use_cash else np.ones(len(dates))
    cash_interest = 0.0
    impact_paid = 0.0
    for k, dt in enumerate(dates):
        if growth[k] != 1.0 and cash > 0:
            cash_interest += cash * (growth[k] - 1)
            cash *= growth[k]
        for code in by_exit.pop(dt, []):
            p = positions.pop(code)
            cash += p["shares"] * p["exit_px"] * (1 - s.slippage) * (1 - s.commission) * (1 - p.get("imp", 0.0))
            impact_paid += p["shares"] * p["exit_px"] * p.get("imp", 0.0)
        for _, tr in by_entry.get(dt, pd.DataFrame()).iterrows():
            code = tr["code"]
            if code in positions or len(positions) >= s.max_positions:
                continue
            if groups and s.max_per_group:
                g = groups.get(code)
                if sum(1 for c in positions if groups.get(c) == g) >= s.max_per_group:
                    continue
            per_share_risk = tr["entry"] - tr["stop0"]
            if per_share_risk <= 0:
                continue
            limits = [s.risk_per_trade * equity_prev / per_share_risk,
                      s.max_weight * equity_prev / tr["entry"],
                      cash / (tr["entry"] * (1 + s.commission))]
            adv = tr.get("adv20", np.nan)
            if s.max_adv_frac and adv == adv and adv > 0:
                limits.append(s.max_adv_frac * adv / tr["entry"])
            shares = math.floor(min(limits))
            if shares < 1:
                continue
            imp = 0.0
            if s.impact_k and adv == adv and adv > 0 and tr.get("atr_pct", np.nan) == tr.get("atr_pct", np.nan):
                imp = s.impact_k * tr["atr_pct"] * math.sqrt(shares * tr["entry"] / adv)
            cost = shares * tr["entry"] * (1 + imp) * (1 + s.commission)
            if cost > cash:
                shares = math.floor(cash / (tr["entry"] * (1 + imp) * (1 + s.commission)))
                if shares < 1:
                    continue
                cost = shares * tr["entry"] * (1 + imp) * (1 + s.commission)
            cash -= cost
            impact_paid += shares * tr["entry"] * imp
            exit_net = tr["exit_px"] - (tr.get("div_tax", 0.0) or 0.0)
            positions[code] = {"shares": shares, "exit_px": exit_net, "imp": imp}
            if tr["status"] == "kapali":
                by_exit.setdefault(tr["exit_date"], []).append(code)
            taken.append({**tr.to_dict(), "lot": shares, "piyasa_etkisi_%": 100 * imp})
        # giriş günü kapanan işlemler (aynı gün stop): giriş döngüsünden sonra kapatılır
        for code in by_exit.pop(dt, []):
            p = positions.pop(code)
            cash += p["shares"] * p["exit_px"] * (1 - s.slippage) * (1 - s.commission) * (1 - p.get("imp", 0.0))
            impact_paid += p["shares"] * p["exit_px"] * p.get("imp", 0.0)
        mtm = sum(p["shares"] * closes.at[dt, c] for c, p in positions.items()
                  if c in closes.columns and not np.isnan(closes.at[dt, c]))
        equity_prev = cash + mtm
        equity.append((dt, equity_prev))
        exposure.append((dt, mtm / equity_prev if equity_prev > 0 else 0.0))
    eq = pd.Series(dict(equity), name="equity")
    return {"equity": eq, "exposure": pd.Series(dict(exposure), name="exposure"),
            "trades": pd.DataFrame(taken), "open_positions": positions, "cash": cash,
            "cash_interest": cash_interest, "impact_paid": impact_paid,
            "cash_index": pd.Series(np.cumprod(growth), index=dates, name="nakit") if use_cash else None}


def equity_stats(eq: pd.Series, bench: pd.Series | None = None, usd: pd.Series | None = None,
                 cash_index: pd.Series | None = None) -> dict:
    if eq.empty:
        return {}
    rets = eq.pct_change().dropna()
    years = max((eq.index[-1] - eq.index[0]).days / 365.25, 1e-9)
    dd = eq / eq.cummax() - 1
    out = {
        "toplam_getiri_%": 100 * (eq.iloc[-1] / eq.iloc[0] - 1),
        "yillik_getiri_%": 100 * ((eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1),
        "en_buyuk_dusus_%": 100 * dd.min(),
        "sharpe": (rets.mean() / rets.std() * np.sqrt(252)) if rets.std() > 0 else np.nan,
    }
    if bench is not None:
        b = bench.reindex(eq.index).ffill().dropna()
        if len(b) > 1:
            out["xu100_toplam_%"] = 100 * (b.iloc[-1] / b.iloc[0] - 1)
            out["xu100_yillik_%"] = 100 * ((b.iloc[-1] / b.iloc[0]) ** (1 / years) - 1)
            out["xu100_en_buyuk_dusus_%"] = 100 * (b / b.cummax() - 1).min()
    if cash_index is not None and len(cash_index.reindex(eq.index).dropna()) > 1:
        c = cash_index.reindex(eq.index).ffill()
        out["nakit_toplam_%"] = 100 * (c.iloc[-1] / c.iloc[0] - 1)
        out["nakit_yillik_%"] = 100 * ((c.iloc[-1] / c.iloc[0]) ** (1 / years) - 1)
    if usd is not None:
        u = usd.reindex(eq.index).ffill()
        e_usd = (eq / u).dropna()
        if len(e_usd) > 1:
            out["usd_bazli_toplam_%"] = 100 * (e_usd.iloc[-1] / e_usd.iloc[0] - 1)
        if bench is not None:
            b_usd = (bench.reindex(eq.index).ffill() / u).dropna()
            if len(b_usd) > 1:
                out["xu100_usd_bazli_toplam_%"] = 100 * (b_usd.iloc[-1] / b_usd.iloc[0] - 1)
    return out
