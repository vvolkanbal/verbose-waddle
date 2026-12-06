"""Backtest sağlamlık testleri.

Backtest sonucunun şans, aşırı uyum veya varsayımlara bağlı olup olmadığını
sınar. Her yöntem ayrı seçilebilir:

- ``rastgele``: Rastgele giriş kıyası. Her gerçek işlem için aynı hissede, aynı
  yıl içinde ve aynı uygunluk koşullarında (temel filtre, piyasa rejimi) rastgele
  bir gün seçilir ve aynı çıkış kurallarıyla simüle edilir. Sinyal, rastgele
  girişten anlamlı biçimde iyi değilse değer katmıyordur.
- ``bootstrap``: İşlemlerin yeniden örneklenmesiyle ortalama R, isabet, kâr
  faktörü ve fazla getiri için %5-%95 güven aralığı.
- ``duyarlilik``: Stop ve hedef çarpanlarının ızgarasında sonuçlar. Sonuç yalnız
  dar bir parametre bölgesinde iyiyse aşırı uyum işaretidir.
- ``maliyet``: Komisyon ve kaymanın 2 ve 3 katında sonuçlar.
- ``yuruyen``: Yürüyen pencere testi. Her yıl parametreler yalnız o yıldan önce
  kapanmış işlemlere bakılarak seçilir ve o yıl test edilir.
- ``donem``: Yıllara ve piyasa yönüne (XU100'ün son 6 aylık getirisi) göre kırılım.

Hayatta kalma yanlılığı düzeltmesi geçmiş endeks bileşen listeleri gerektirdiği
için bu modülde yoktur.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from bist import backtest, strategies
from bist.config import Settings

METHODS = {
    "rastgele": "Rastgele giriş kıyası",
    "bootstrap": "Bootstrap güven aralığı",
    "duyarlilik": "Parametre duyarlılığı",
    "maliyet": "Maliyet stres testi",
    "yuruyen": "Yürüyen pencere testi",
    "donem": "Dönem ve piyasa yönü kırılımı",
}
STOP_GRID = (1.5, 2.0, 2.5, 3.0)
TARGET_GRID = (3.0, 4.0, 6.0, 0.0)  # 0 = hedef yok


@dataclass
class MethodResult:
    name: str
    tables: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    seconds: float = 0.0


def _lbl(x):
    return strategies.STRATEGY_LABELS.get(x, x)


def _closed(t: pd.DataFrame) -> pd.DataFrame:
    return t[t["status"] == "kapali"]


def _periods(t: pd.DataFrame, s: Settings):
    oos = pd.Timestamp(s.oos_start)
    return (("Tümü", t), ("Örneklem dışı", t[t["signal_date"] >= oos]))


def _summary(t: pd.DataFrame) -> dict:
    st = backtest.trade_stats(t)
    return {"islem": st.get("islem", 0), "isabet_%": st.get("isabet_%", np.nan),
            "ort_R": st.get("ort_R", np.nan), "kar_faktoru": st.get("kar_faktoru", np.nan),
            "ort_fazla_getiri_%": st.get("ort_fazla_getiri_%", np.nan)}


def holm(p: pd.Series) -> pd.Series:
    """Holm-Bonferroni ile çoklu deneme düzeltmesi."""
    p = p.dropna()
    if p.empty:
        return p
    order = p.sort_values()
    m = len(order)
    adj = np.maximum.accumulate([(m - i) * v for i, v in enumerate(order.to_numpy())])
    return pd.Series(np.minimum(adj, 1.0), index=order.index).reindex(p.index)


# ------------------------------------------------------------------ yöntemler
def random_entry(ctx, trades: pd.DataFrame, cheap: dict | None, sims: int = 100, seed: int = 0) -> MethodResult:
    s = ctx.settings
    rng = np.random.default_rng(seed)
    t = _closed(trades)
    start = pd.Timestamp(s.backtest_start)
    regime = ctx.regime if s.regime_filter and len(ctx.regime) else None
    rows = []
    for code, g in t.groupby("code"):
        d = ctx.indicators[code]
        arrays = backtest.prepare_arrays(d)
        ok = (d.index >= start) & (arrays["atr"] > 0)
        ok[-1] = False
        if cheap is not None:
            ok &= cheap.get(code, pd.Series(dtype=bool)).reindex(d.index).fillna(False).astype(bool).to_numpy()
        if regime is not None:
            ok &= regime.reindex(d.index).fillna(False).astype(bool).to_numpy()
        years = d.index.year.to_numpy()
        pool = {y: np.flatnonzero(ok & (years == y)) for y in np.unique(years)}
        for _, tr in g.iterrows():
            cand = pool.get(tr["signal_date"].year, np.array([], int))
            if len(cand) == 0:
                continue
            for k in range(sims):
                i = int(rng.choice(cand))
                rec = backtest.simulate_trade(d, i, s, arrays)
                if rec is None or rec["status"] != "kapali":
                    continue
                rows.append({"sim": k, "strategy": tr["strategy"], "signal_date": d.index[i],
                             "entry_date": rec["entry_date"], "exit_date": rec["exit_date"],
                             "ret": rec["ret"], "r_multiple": rec["r_multiple"]})
    rnd = pd.DataFrame(rows)
    res = MethodResult("rastgele")
    if rnd.empty:
        res.notes.append("Rastgele simülasyon için yeterli uygun gün bulunamadı.")
        return res
    backtest.add_benchmark(rnd, ctx.xu100)
    out = []
    oos = pd.Timestamp(s.oos_start)
    for strat in sorted(t["strategy"].unique()):
        for label, real in _periods(t[t["strategy"] == strat], s):
            if len(real) < 5:
                continue
            r = rnd[rnd["strategy"] == strat]
            if label != "Tümü":
                r = r[r["signal_date"] >= oos]
            per = r.groupby("sim").agg(R=("r_multiple", "mean"), fazla=("excess", "mean"),
                                       isabet=("ret", lambda x: (x > 0).mean()))
            real_r = real["r_multiple"].mean()
            out.append({
                "strateji": _lbl(strat), "donem": label, "islem": len(real),
                "sinyal_ort_R": real_r, "rastgele_ort_R": per["R"].mean(),
                "rastgele_%95_R": per["R"].quantile(0.95),
                "sinyal_fazla_%": 100 * real["excess"].mean(), "rastgele_fazla_%": 100 * per["fazla"].mean(),
                "sinyal_isabet_%": 100 * (real["ret"] > 0).mean(), "rastgele_isabet_%": 100 * per["isabet"].mean(),
                "p_degeri": (1 + (per["R"] >= real_r).sum()) / (1 + len(per)),
            })
    tab = pd.DataFrame(out)
    if len(tab):
        for label in tab["donem"].unique():
            m = tab["donem"] == label
            tab.loc[m, "p_duzeltilmis"] = holm(tab.loc[m, "p_degeri"]).to_numpy()
        tab["yorum"] = np.where(tab["p_duzeltilmis"] < 0.05, "Sinyal rastgeleden anlamlı iyi",
                                np.where((tab["p_degeri"] < 0.5) & (tab["sinyal_ort_R"] > tab["rastgele_ort_R"]),
                                         "Sinyal biraz iyi; fark anlamlı değil",
                                         "Sinyal rastgeleden iyi değil"))
    res.tables["Sinyal ve rastgele giriş karşılaştırması"] = tab
    res.notes += [
        f"Her gerçek işlem için {sims} rastgele giriş: aynı hisse, aynı yıl, aynı uygunluk koşulları ve aynı çıkış kuralları.",
        "p değeri: rastgele simülasyonların gerçek sinyal kadar veya daha iyi ortalama R üretme oranı. "
        "Düzeltilmiş p, birden fazla strateji denendiği için Holm yöntemiyle büyütülür; 0,05 altı anlamlı kabul edilir.",
        "Rastgele girişler de aynı stop ve hedefi kullandığı için bu test yalnız giriş sinyalinin katkısını ölçer.",
    ]
    return res


def bootstrap(ctx, trades: pd.DataFrame, draws: int = 5000, seed: int = 0) -> MethodResult:
    s = ctx.settings
    rng = np.random.default_rng(seed)
    t = _closed(trades)
    out = []
    for strat in ["TÜMÜ"] + sorted(t["strategy"].unique()):
        sub = t if strat == "TÜMÜ" else t[t["strategy"] == strat]
        for label, g in _periods(sub, s):
            n = len(g)
            if n < 10:
                continue
            idx = rng.integers(0, n, size=(draws, n))
            R = g["r_multiple"].to_numpy(float)[idx].mean(axis=1)
            ret = g["ret"].to_numpy(float)[idx]
            win = (ret > 0).mean(axis=1) * 100
            gains = np.where(ret > 0, ret, 0).sum(axis=1)
            losses = -np.where(ret <= 0, ret, 0).sum(axis=1)
            pf = np.divide(gains, losses, out=np.full(draws, np.inf), where=losses > 0)
            ex = 100 * np.nanmean(g["excess"].to_numpy(float)[idx], axis=1)
            q = lambda a: np.nanquantile(a, [0.05, 0.95])  # noqa: E731
            row = {"strateji": _lbl(strat) if strat != "TÜMÜ" else "TÜMÜ", "donem": label, "islem": n}
            for name, a, real in (("ort_R", R, g["r_multiple"].mean()), ("isabet_%", win, 100 * (g["ret"] > 0).mean()),
                                  ("kar_faktoru", pf, backtest.trade_stats(g)["kar_faktoru"]),
                                  ("fazla_getiri_%", ex, 100 * g["excess"].mean())):
                lo, hi = q(a)
                row[name] = real
                row[f"{name}_alt"] = lo
                row[f"{name}_ust"] = hi
            row["P(ort_R>0)_%"] = 100 * (R > 0).mean()
            row["P(fazla>0)_%"] = 100 * (ex > 0).mean()
            out.append(row)
    res = MethodResult("bootstrap", {"Güven aralıkları (%5 - %95)": pd.DataFrame(out)})
    res.notes += [
        f"İşlemler {draws} kez yerine koyarak yeniden örneklendi. *_alt* ve *_ust* sütunları %90 güven aralığıdır.",
        "Aralığın alt ucu sıfırın (kâr faktöründe 1'in) altındaysa sonuç şanstan ayırt edilemiyor demektir.",
        "Yöntem işlemlerin birbirinden bağımsız olduğunu varsayar; aynı günlerde yoğunlaşan işlemler aralığı olduğundan dar gösterebilir.",
    ]
    return res


def _grid_trades(ctx, cheap, log=print) -> dict:
    s = ctx.settings
    out = {}
    for st in STOP_GRID:
        for tg in TARGET_GRID:
            sp = s.with_overrides(stop_atr=st, target_atr=tg)
            out[(st, tg)] = backtest.run_trades(ctx.indicators, ctx.signals, sp, cheap=cheap, bench=ctx.xu100)
        log(f"  Parametre ızgarası: stop {st} ATR tamam")
    return out


def sensitivity(ctx, grid: dict) -> MethodResult:
    s = ctx.settings
    res = MethodResult("duyarlilik")
    oos = pd.Timestamp(s.oos_start)
    rows = []
    for (st, tg), t in grid.items():
        t = _closed(t)
        for strat in sorted(t["strategy"].unique()):
            g = t[t["strategy"] == strat]
            for label, sub in (("Tümü", g), ("Örneklem dışı", g[g["signal_date"] >= oos])):
                rows.append({"strateji": _lbl(strat), "donem": label, "stop_ATR": st,
                             "hedef_ATR": tg if tg > 0 else "yok", **_summary(sub)})
    df = pd.DataFrame(rows)
    res.tables["Tüm kombinasyonlar"] = df
    for strat in df["strateji"].unique():
        sub = df[(df["strateji"] == strat) & (df["donem"] == "Örneklem dışı")]
        res.tables[f"{strat}: örneklem dışı kâr faktörü (satır stop, sütun hedef)"] = \
            sub.pivot(index="stop_ATR", columns="hedef_ATR", values="kar_faktoru").round(2)
    summ = []
    for (strat, label), g in df.groupby(["strateji", "donem"]):
        dflt = g[(g["stop_ATR"] == s.stop_atr) & (g["hedef_ATR"].astype(str) == (str(s.target_atr) if s.target_atr > 0 else "yok"))]
        summ.append({"strateji": strat, "donem": label, "kombinasyon": len(g),
                     "PF>1_olan_%": 100 * (g["kar_faktoru"] > 1).mean(),
                     "ort_R>0_olan_%": 100 * (g["ort_R"] > 0).mean(),
                     "medyan_PF": g["kar_faktoru"].median(),
                     "varsayilan_PF": dflt["kar_faktoru"].iloc[0] if len(dflt) else np.nan,
                     "en_iyi_PF": g["kar_faktoru"].max()})
    res.tables["Özet"] = pd.DataFrame(summ)
    res.notes += [
        f"Stop {list(STOP_GRID)} × hedef {[x if x else 'yok' for x in TARGET_GRID]} ATR; iz süren stop ve süre sınırı sabit.",
        "Sağlam bir stratejide kombinasyonların çoğunda kâr faktörü 1'in üstündedir ve varsayılan değer medyana yakındır. "
        "Yalnız birkaç kombinasyon iyiyse sonuç parametre seçimine bağlıdır.",
        "Bu tabloya bakarak en iyi kombinasyonu seçmek aşırı uyumdur; seçim yapılacaksa yürüyen pencere testi kullanılmalıdır.",
    ]
    return res


def cost_stress(ctx, cheap, base: pd.DataFrame, multipliers=(1, 2, 3)) -> MethodResult:
    s = ctx.settings
    rows = []
    for m in multipliers:
        t = base if m == 1 else backtest.run_trades(
            ctx.indicators, ctx.signals, s.with_overrides(commission=s.commission * m, slippage=s.slippage * m),
            cheap=cheap, bench=ctx.xu100)
        t = _closed(t)
        for strat in ["TÜMÜ"] + sorted(t["strategy"].unique()):
            g = t if strat == "TÜMÜ" else t[t["strategy"] == strat]
            for label, sub in _periods(g, s):
                rows.append({"strateji": _lbl(strat) if strat != "TÜMÜ" else "TÜMÜ", "donem": label,
                             "maliyet_kati": m, "tek_yon_maliyet_%": 100 * m * (s.commission + s.slippage),
                             **_summary(sub)})
    res = MethodResult("maliyet", {"Maliyet katlarına göre sonuçlar": pd.DataFrame(rows)})
    res.notes.append("Komisyon ve kayma birlikte artırılır. Kâr faktörü 2 katta 1'in altına iniyorsa "
                     "strateji gerçek işlem koşullarına (geniş fiyat aralığı, sığ tahta) hassastır.")
    return res


def walk_forward(ctx, grid: dict, min_trades: int = 20, warmup_years: int = 3) -> MethodResult:
    s = ctx.settings
    res = MethodResult("yuruyen")
    first = pd.Timestamp(s.backtest_start).year + warmup_years
    last = ctx.last_date.year
    default = (s.stop_atr, s.target_atr)
    strats = sorted({x for t in grid.values() for x in t["strategy"].dropna().unique()})
    choices, wf_parts, def_parts = [], [], []
    for y in range(first, last + 1):
        y0, y1 = pd.Timestamp(f"{y}-01-01"), pd.Timestamp(f"{y + 1}-01-01")
        for strat in strats:
            best, best_score = default, -np.inf
            for combo, t in grid.items():
                past = t[(t["strategy"] == strat) & (t["status"] == "kapali") & (t["exit_date"] < y0)]
                if len(past) < min_trades:
                    continue
                score = past["ret"].mean()  # R stop genişliğine bağlı; getiri birimi ortak
                if score > best_score:
                    best, best_score = combo, score
            choices.append({"yil": y, "strateji": _lbl(strat), "stop_ATR": best[0],
                            "hedef_ATR": best[1] if best[1] > 0 else "yok",
                            "gecmis_ort_getiri_%": 100 * best_score if np.isfinite(best_score) else np.nan})
            for combo, parts in ((best, wf_parts), (default, def_parts)):
                if combo not in grid:
                    continue
                t = grid[combo]
                parts.append(t[(t["strategy"] == strat) & (t["signal_date"] >= y0) & (t["signal_date"] < y1)])
    wf = pd.concat(wf_parts) if wf_parts else pd.DataFrame()
    df = pd.concat(def_parts) if def_parts else pd.DataFrame()
    rows = []
    for strat in strats:
        for name, t in (("Yürüyen pencere", wf), ("Sabit varsayılan", df)):
            if t.empty:
                continue
            g = _closed(t[t["strategy"] == strat])
            rows.append({"strateji": _lbl(strat), "yontem": name, **_summary(g)})
    res.tables["Yürüyen pencere ve sabit parametre karşılaştırması"] = pd.DataFrame(rows)
    res.tables["Her yıl seçilen parametreler"] = pd.DataFrame(choices)
    res.notes += [
        f"Test {first}-{last} yılları. Her yıl başında, o tarihten önce kapanmış işlemlerde en yüksek ortalama işlem getirisini veren "
        f"stop/hedef kombinasyonu seçilir (en az {min_trades} işlem; yoksa varsayılan) ve yalnız o yıl uygulanır.",
        "Yürüyen pencere sonucu sabit parametreden belirgin kötüyse, geçmişte iyi görünen parametreler geleceği "
        "öngörmüyor demektir. Benzerse varsayılan parametreler tesadüfen seçilmiş iyi bir nokta değildir.",
    ]
    return res


def period_breakdown(ctx, trades: pd.DataFrame) -> MethodResult:
    t = _closed(trades).copy()
    res = MethodResult("donem")
    if t.empty:
        return res
    t["yil"] = t["signal_date"].dt.year
    rows = []
    for (strat, y), g in t.groupby(["strategy", "yil"]):
        rows.append({"strateji": _lbl(strat), "yil": y, **_summary(g)})
    res.tables["Yıllara göre"] = pd.DataFrame(rows)
    x = ctx.xu100.sort_index()
    x = x[~x.index.duplicated(keep="last")]
    mom = (x / x.shift(126) - 1).reindex(t["signal_date"], method="ffill").to_numpy()
    t["piyasa"] = np.where(mom > 0, "XU100 6 ayda yükselmiş", "XU100 6 ayda düşmüş")
    rows = []
    for (strat, ph), g in t.groupby(["strategy", "piyasa"]):
        rows.append({"strateji": _lbl(strat), "piyasa": ph, **_summary(g)})
    res.tables["Piyasa yönüne göre"] = pd.DataFrame(rows)
    yr = res.tables["Yıllara göre"]
    for strat, g in yr.groupby("strateji"):
        g = g[g["islem"] >= 5]
        if len(g):
            res.notes.append(f"{strat}: en az 5 işlem olan {len(g)} yılın {int((g['ort_R'] > 0).sum())} tanesinde ortalama R pozitif.")
    res.notes.append("Sonuç birkaç olağanüstü yıldan geliyorsa, strateji o koşullar tekrar etmedikçe zayıf kalabilir.")
    return res


# ------------------------------------------------------------------ ana giriş
def run(ctx, methods=None, trades: pd.DataFrame | None = None, sims: int = 100, log=print) -> dict:
    """Seçilen sağlamlık testlerini çalıştırır. trades verilmezse temel filtreli backtest kullanılır."""
    from bist.pipeline import cheap_map

    methods = list(methods or METHODS)
    unknown = set(methods) - set(METHODS)
    if unknown:
        raise ValueError(f"Bilinmeyen yöntem: {', '.join(sorted(unknown))}")
    cheap = cheap_map(ctx)
    if trades is None:
        trades = backtest.run_trades(ctx.indicators, ctx.signals, ctx.settings, cheap=cheap, bench=ctx.xu100)
    out, grid = {}, None
    for m in methods:
        t0 = time.time()
        log(f"{METHODS[m]} çalışıyor...")
        if m == "rastgele":
            r = random_entry(ctx, trades, cheap, sims=sims)
        elif m == "bootstrap":
            r = bootstrap(ctx, trades)
        elif m in ("duyarlilik", "yuruyen"):
            if grid is None:
                grid = _grid_trades(ctx, cheap, log)
            r = sensitivity(ctx, grid) if m == "duyarlilik" else walk_forward(ctx, grid)
        elif m == "maliyet":
            r = cost_stress(ctx, cheap, trades)
        else:
            r = period_breakdown(ctx, trades)
        r.seconds = time.time() - t0
        out[m] = r
    return out


def save_report(ctx, results: dict, name: str = "saglamlik") -> str:
    import os
    os.makedirs(ctx.settings.path("raporlar"), exist_ok=True)
    out = ctx.settings.path("raporlar", f"{name}_{ctx.last_date.date()}.xlsx")
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        for m, r in results.items():
            row = 0
            sheet = METHODS[m][:31]
            pd.DataFrame({"not": r.notes}).to_excel(xw, sheet_name=sheet, index=False)
            row = len(r.notes) + 2
            for title, tab in r.tables.items():
                pd.DataFrame({title: []}).to_excel(xw, sheet_name=sheet, index=False, startrow=row)
                tab.to_excel(xw, sheet_name=sheet, startrow=row + 1, index=not isinstance(tab.index, pd.RangeIndex))
                row += len(tab) + 4
    return out
