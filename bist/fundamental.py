"""Temel analiz: son on iki ay (TTM) toplamları, çarpanlar, kalite ve ucuzluk skoru.

Geleceğe bakmama kuralı: bir dönemin mali tablosu, dönem sonundan itibaren
ayarlardaki gecikme kadar gün geçmeden kullanılmaz (``availability_date``).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from bist.config import Settings

# Standart alan -> kalem kodu (statement group'a göre)
FIELDS = {
    "XI_29": {
        "total_assets": "1BL",
        "current_assets": "1A",
        "current_liab": "2A",
        "cash": "1AA",
        "st_investments": "1AB",
        "st_debt": "2AA",
        "lt_debt": "2BA",
        "equity": "2O",
        "revenue": "3C",
        "gross_profit": "3D",
        "selling_exp": "3DA",
        "admin_exp": "3DB",
        "rnd_exp": "3DC",
        "op_profit": "3DF",
        "net_income": "3Z",
        "dna": "4B",
        "cfo": "4C",
    },
    "UFRS": {
        "total_assets": "1Z",
        "equity": "2O",  # azınlık payları dahil; aşağıda düşülür
        "minority_equity": "2OVA",
        "revenue": "3CE",  # faaliyet gelirleri toplamı
        "net_income": "3Z",  # azınlık dahil; varsa ana ortaklık payı (3ZA) kullanılır
        "net_income_parent": "3ZA",
    },
}
FIELDS["UFRS_K"] = FIELDS["UFRS"]

# Yılbaşından kümülatif raporlanan (akım) kalemler
FLOW_FIELDS = ["revenue", "gross_profit", "selling_exp", "admin_exp", "rnd_exp",
               "op_profit", "net_income", "dna", "cfo"]

# Değerleme grubu -> ucuzluk için kullanılan çarpanlar (düşük = ucuz)
GROUP_METRICS = {
    "sanayi": ["pe", "pb", "ev_ebitda", "ev_sales"],
    "finans": ["pe", "pb"],
    "holding_gyo": ["pb", "pe"],
}

RATIO_LABELS = {
    "pe": "F/K",
    "pb": "PD/DD",
    "ev_ebitda": "FD/FAVÖK",
    "ev_sales": "FD/Satış",
    "roe": "ÖzK Kârlılığı",
}


# ------------------------------------------------------------ dönem bazlı tablo
def period_end(period: pd.Series) -> pd.Series:
    y, m = period // 100, period % 100
    return pd.to_datetime(dict(year=y, month=m, day=1)) + pd.offsets.MonthEnd(0)


def availability_date(period: pd.Series, s: Settings) -> pd.Series:
    m = period % 100
    lag = np.select([m == 12, m == 6], [s.lag_annual, s.lag_q2], default=s.lag_q1_q3)
    return period_end(period) + pd.to_timedelta(lag, unit="D")


def statements_wide(long: pd.DataFrame) -> pd.DataFrame:
    """Uzun formatlı tabloları (code, period) başına standart alanlara çevirir."""
    if long.empty:
        return pd.DataFrame()
    parts = []
    for group, mapping in FIELDS.items():
        sub = long[long["group"] == group]
        if sub.empty:
            continue
        inv = {v: k for k, v in mapping.items()}
        sub = sub[sub["item"].isin(inv)].assign(field=lambda d: d["item"].map(inv))
        w = sub.pivot_table(index=["code", "period"], columns="field", values="value", aggfunc="last")
        w["stmt_group"] = group
        parts.append(w)
    wide = pd.concat(parts).sort_index()
    wide = wide[~wide.index.duplicated(keep="first")]
    for f in set().union(*[m.keys() for m in FIELDS.values()]):
        if f not in wide:
            wide[f] = np.nan
    # Banka/sigorta: kâr ve özsermaye ana ortaklık payı üzerinden
    fin = wide["stmt_group"].isin(["UFRS", "UFRS_K"])
    parent_ni = wide["net_income_parent"].where(wide["net_income_parent"] != 0)
    wide.loc[fin, "net_income"] = parent_ni[fin].fillna(wide.loc[fin, "net_income"])
    wide.loc[fin, "equity"] = wide.loc[fin, "equity"] - wide.loc[fin, "minority_equity"].fillna(0)
    return wide.drop(columns=["net_income_parent", "minority_equity"])


# Bilanço özdeşlikleri: (grup, ad, sol kalemler, sağ kalem). Program yanlış satır okursa bozulur.
IDENTITIES = [
    ("XI_29", "aktif = pasif", ["1BL"], "2ODB"),
    ("XI_29", "ana ortaklık + azınlık = toplam özkaynak", ["2O", "2ODA"], "2N"),
    ("UFRS", "aktif = pasif", ["1Z"], "2Z"),
    ("UFRS_K", "aktif = pasif", ["1Z"], "2Z"),
]


def identity_check(statements_long: pd.DataFrame, tol: float = 0.005) -> pd.DataFrame:
    """Her hissenin son döneminde bilanço özdeşliklerini sınar; tutmayanları döndürür."""
    if statements_long.empty:
        return pd.DataFrame(columns=["kod", "donem", "sinama", "fark_%"])
    s = statements_long
    last = s.groupby("code")["period"].transform("max")
    s = s[s["period"] == last]
    w = s.pivot_table(index=["code", "period", "group"], columns="item", values="value", aggfunc="last")
    rows = []
    for (code, per, grp), r in w.iterrows():
        for g, name, left, right in IDENTITIES:
            if g != grp or right not in r or any(k not in r for k in left):
                continue
            a, b = sum(r[k] for k in left), r[right]
            if not (np.isfinite(a) and np.isfinite(b)) or max(abs(a), abs(b)) == 0:
                continue
            diff = abs(a - b) / max(abs(a), abs(b))
            if diff >= tol:
                rows.append({"kod": code, "donem": int(per), "sinama": name, "fark_%": 100 * diff})
    return pd.DataFrame(rows, columns=["kod", "donem", "sinama", "fark_%"])


def seasonal_share(w: pd.DataFrame, before_year: int) -> np.ndarray:
    """Her satır için yılbaşından beri gelirin son on iki ay (TTM) gelirine tipik oranı.

    Yalnız ``before_year`` öncesi yıllardan (yeniden düzenleme olmayan dönem; TTM orada
    YTD + önceki yıllık − önceki aynı dönem ile kesin bilinir) şirketin kendi medyan oranı
    kullanılır; yoksa ay / 12. Oran 0,6–1,6 × (ay / 12) ile sınırlanır.

    Not: 0.14.0'a kadar oran yıl sonu gelirine göre alınıyordu; bu, büyüyen (enflasyonlu)
    şirketlerde TTM'yi sistematik olarak fazla tahmin ettiriyordu (2017–2021 sınamasında
    gelirde medyan +%7). TTM'ye göre alınan oranda sapma ~%1.
    """
    codes = w.index.get_level_values("code")
    per = w.index.get_level_values("period").to_numpy()
    month, year = per % 100, per // 100
    base = month / 12.0
    rev = w["revenue"] if "revenue" in w else pd.Series(np.nan, index=w.index)
    cur = rev.to_numpy()
    prev_annual = rev.reindex(pd.MultiIndex.from_arrays([codes, (year - 1) * 100 + 12])).to_numpy()
    prev_same = rev.reindex(pd.MultiIndex.from_arrays([codes, per - 100])).to_numpy()
    ttm = cur + prev_annual - prev_same
    ok = (month != 12) & (year < before_year) & (cur > 0) & (ttm > 0)
    hist = pd.DataFrame({"code": codes[ok], "month": month[ok], "r": cur[ok] / ttm[ok]})
    med = hist.groupby(["code", "month"])["r"].median()
    est = med.reindex(pd.MultiIndex.from_arrays([codes, month])).to_numpy()
    est = np.where(np.isfinite(est), est, base)
    return np.clip(est, 0.6 * base, np.minimum(1.6 * base, 1.0))


def add_ttm(wide: pd.DataFrame, annualize_from: int = 0) -> pd.DataFrame:
    """Akım kalemler için TTM: YTD(t) + Yıllık(t-1) - YTD(aynı çeyrek, t-1).

    annualize_from > 0 ise o yıl ve sonrasındaki ara dönemlerde TTM, önceki yılın yıllık
    satırı kullanılmadan YTD / mevsimsel pay olarak tahmin edilir (bkz. ``seasonal_share``,
    ``drop_restated_annual``).
    """
    w = wide.copy()
    codes = w.index.get_level_values("code")
    per = w.index.get_level_values("period").to_numpy()
    month = per % 100
    idx_prev_annual = pd.MultiIndex.from_arrays([codes, (per // 100 - 1) * 100 + 12])
    idx_prev_same = pd.MultiIndex.from_arrays([codes, per - 100])
    share = seasonal_share(w, annualize_from - 1) if annualize_from else None
    for f in FLOW_FIELDS:
        cur = w[f].to_numpy()
        pa = w[f].reindex(idx_prev_annual).to_numpy()
        ps = w[f].reindex(idx_prev_same).to_numpy()
        ttm = np.where(month == 12, cur, cur + pa - ps)
        if annualize_from:
            ann = (month != 12) & (per // 100 >= annualize_from)
            ttm = np.where(ann, cur / share, ttm)
        w[f + "_ttm"] = ttm
    # FAVÖK = brüt kâr + esas faaliyet giderleri (negatif) + amortisman
    core = (w["gross_profit_ttm"] + w["selling_exp_ttm"].fillna(0)
            + w["admin_exp_ttm"].fillna(0) + w["rnd_exp_ttm"].fillna(0))
    core = core.where(w["gross_profit_ttm"].notna(), w["op_profit_ttm"])
    w["ebitda_ttm"] = core + w["dna_ttm"].fillna(0)
    w["net_debt"] = (w["st_debt"].fillna(0) + w["lt_debt"].fillna(0)
                     - w["cash"].fillna(0) - w["st_investments"].fillna(0))
    return w


def add_quality(w: pd.DataFrame, usd_at_period_end: pd.Series | None = None) -> pd.DataFrame:
    """0-100 kalite skoru. Sanayi için 7, finans için 4 basit ölçüt; eksik ölçütler sayılmaz."""
    w = w.copy()
    codes = w.index.get_level_values("code")
    per = w.index.get_level_values("period")
    lag_idx = pd.MultiIndex.from_arrays([codes, per - 100])

    def lag(col):
        return w[col].reindex(lag_idx).to_numpy()

    usd = (usd_at_period_end.reindex(w.index).to_numpy()
           if usd_at_period_end is not None else np.full(len(w), np.nan))
    w["usd_pe"] = usd

    roa = w["net_income_ttm"] / w["total_assets"]
    roe = w["net_income_ttm"] / w["equity"].where(w["equity"] > 0)
    w["roe"] = roe
    w["roa"] = roa
    cr = w["current_assets"] / w["current_liab"]
    gm = w["gross_profit_ttm"] / w["revenue_ttm"]
    at = w["revenue_ttm"] / w["total_assets"]
    w["_cr"], w["_gm"], w["_at"] = cr, gm, at
    rev_usd = w["revenue_ttm"] / w["usd_pe"]
    ni_usd = w["net_income_ttm"] / w["usd_pe"]
    eq_usd = w["equity"] / w["usd_pe"]
    w["_rev_usd"], w["_ni_usd"], w["_eq_usd"] = rev_usd, ni_usd, eq_usd
    w["revenue_growth_usd"] = rev_usd / w["_rev_usd"].reindex(lag_idx).to_numpy() - 1
    w["earnings_growth_usd"] = ni_usd / w["_ni_usd"].reindex(lag_idx).to_numpy() - 1

    def pt(cond, valid):
        return np.where(valid, cond.astype(float), np.nan)

    is_fin = w["stmt_group"].isin(["UFRS", "UFRS_K"]).to_numpy()
    ni = w["net_income_ttm"].to_numpy()
    nd_ebitda = w["net_debt"] / w["ebitda_ttm"]
    ind_pts = np.column_stack([
        pt(ni > 0, ~np.isnan(ni)),
        pt(roa.to_numpy() > lag("roa"), ~np.isnan(roa.to_numpy()) & ~np.isnan(lag("roa"))),
        pt(w["cfo_ttm"].to_numpy() > 0, w["cfo_ttm"].notna().to_numpy()),
        pt(((w["net_debt"] <= 0) | ((w["ebitda_ttm"] > 0) & (nd_ebitda < 3))).to_numpy(),
           w["ebitda_ttm"].notna().to_numpy()),
        pt(cr.to_numpy() > lag("_cr"), cr.notna().to_numpy() & ~np.isnan(lag("_cr"))),
        pt(gm.to_numpy() > lag("_gm"), gm.notna().to_numpy() & ~np.isnan(lag("_gm"))),
        pt(at.to_numpy() > lag("_at"), at.notna().to_numpy() & ~np.isnan(lag("_at"))),
    ])
    fin_pts = np.column_stack([
        pt(ni > 0, ~np.isnan(ni)),
        pt(roe.to_numpy() > lag("roe"), roe.notna().to_numpy() & ~np.isnan(lag("roe"))),
        pt(eq_usd.to_numpy() > lag("_eq_usd"), eq_usd.notna().to_numpy() & ~np.isnan(lag("_eq_usd"))),
        pt(ni_usd.to_numpy() > lag("_ni_usd"), ni_usd.notna().to_numpy() & ~np.isnan(lag("_ni_usd"))),
    ])

    def score(pts, min_n):
        n = np.sum(~np.isnan(pts), axis=1)
        s = np.nansum(pts, axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(n >= min_n, 100 * s / n, np.nan), n

    q_ind, n_ind = score(ind_pts, 3)
    q_fin, n_fin = score(fin_pts, 2)
    w["quality"] = np.where(is_fin, q_fin, q_ind)
    w["quality_n"] = np.where(is_fin, n_fin, n_ind)
    return w.drop(columns=["_cr", "_gm", "_at", "_rev_usd", "_ni_usd", "_eq_usd"])


# ------------------------------------------------------------ günlük panel
def _usd_at_period_end(wide: pd.DataFrame, daily: dict[str, pd.DataFrame]) -> pd.Series:
    usd = pd.concat([d["usdtry"] for d in daily.values() if "usdtry" in d]).groupby(level=0).last()
    usd = usd.dropna().sort_index()
    pe = period_end(pd.Series(wide.index.get_level_values("period"), index=wide.index))
    vals = usd.reindex(usd.index.union(pe.unique())).ffill().reindex(pe.to_numpy()).to_numpy()
    return pd.Series(vals, index=wide.index)


def drop_restated_annual(wide: pd.DataFrame, from_year: int) -> pd.DataFrame:
    """Enflasyon muhasebesi (TMS 29) döneminin yıllık satırlarını atar.

    Veri kaynağı 2022 ve sonrası yıllık (12. ay) satırlarını, şirketin sonraki yıl
    yayımladığı enflasyona göre yeniden düzenlenmiş karşılaştırmalı rakamlarla tutuyor:
    özkaynak ve gelirler, o tarihte açıklanandan çok daha yüksek (2022'de medyan ~2,7 kat)
    ve bir sonraki 1. çeyrekte geri düşüyor. Bu rakamlar açıklandıkları gün bilinmiyordu
    (geleceğe bakma) ve ara dönemlerle aynı birimde değil. Bu satırlar atılınca yıllık
    raporun beklendiği aralıkta 3. çeyrek rakamları geçerli kalır.
    """
    per = wide.index.get_level_values("period").to_numpy()
    bad = (per % 100 == 12) & (per // 100 >= from_year)
    return wide[~bad]


def build_fundamentals(statements_long: pd.DataFrame, daily: dict[str, pd.DataFrame],
                       s: Settings) -> pd.DataFrame:
    """Dönem bazlı temel tablo (TTM, kalite, kullanılabilirlik tarihi)."""
    wide = statements_wide(statements_long)
    if wide.empty:
        return wide
    y = s.restated_annual_from
    wide = add_ttm(wide, annualize_from=y + 1 if y else 0)
    if y:
        wide = drop_restated_annual(wide, y)
    wide = add_quality(wide, _usd_at_period_end(wide, daily))
    per = pd.Series(wide.index.get_level_values("period"), index=wide.index)
    wide["period_end"] = period_end(per).to_numpy()
    wide["available"] = availability_date(per, s).to_numpy()
    return wide


DAILY_FUND_COLS = ["stmt_group", "net_income_ttm", "revenue_ttm", "ebitda_ttm", "equity",
                   "net_debt", "roe", "quality", "revenue_growth_usd", "earnings_growth_usd"]


def daily_panel(fund: pd.DataFrame, daily: dict[str, pd.DataFrame], universe: pd.DataFrame,
                s: Settings, member: dict[str, pd.Series] | None = None) -> pd.DataFrame:
    """Her hisse ve gün için çarpanlar, ucuzluk ve kalite skorları (uzun format).

    member verilirse yalnız hissenin evrende olduğu günler tutulur; böylece ucuzluk
    sıralaması her gün o günkü evren içinde yapılır.
    """
    groups = universe.set_index("code")["group"].to_dict()
    frames = []
    for code, d in daily.items():
        if code not in groups or fund.empty or code not in fund.index.get_level_values("code"):
            continue
        f = fund.xs(code, level="code").reset_index()
        f = f.dropna(subset=["available"]).sort_values("available")
        left = d[["close", "mcap"]].reset_index().rename(columns={"index": "date"})
        left = left.rename(columns={left.columns[0]: "date"}).sort_values("date")
        m = pd.merge_asof(left, f[["available", "period"] + DAILY_FUND_COLS],
                          left_on="date", right_on="available", direction="backward")
        m["code"] = code
        m["group"] = groups[code]
        if member is not None:
            mk = member.get(code)
            if mk is None:
                continue
            m = m[mk.reindex(pd.DatetimeIndex(m["date"])).fillna(False).astype(bool).to_numpy()]
        frames.append(m)
    if not frames:
        return pd.DataFrame()
    p = pd.concat(frames, ignore_index=True)
    is_fin = p["stmt_group"].isin(["UFRS", "UFRS_K"])
    mcap = p["mcap"]
    p["pe"] = (mcap / p["net_income_ttm"]).where(p["net_income_ttm"] > 0)
    p["pb"] = (mcap / p["equity"]).where(p["equity"] > 0)
    ev = (mcap + p["net_debt"]).where(~is_fin)
    p["ev_ebitda"] = (ev / p["ebitda_ttm"]).where((p["ebitda_ttm"] > 0) & (ev > 0))
    p["ev_sales"] = (ev / p["revenue_ttm"]).where((p["revenue_ttm"] > 0) & (ev > 0) & ~is_fin)
    return add_scores(p, s)


def _cheapness(p: pd.DataFrame, metric: str) -> pd.Series:
    """Aynı gün ve aynı grup içinde 1 = en ucuz, 0 = en pahalı."""
    g = p.groupby(["date", "group"])[metric]
    r = g.rank(method="average")
    n = g.transform("count")
    out = np.where(n > 1, 1 - (r - 1) / (n - 1), 0.5)
    return pd.Series(np.where(p[metric].notna(), out, np.nan), index=p.index)


def add_scores(p: pd.DataFrame, s: Settings) -> pd.DataFrame:
    p = p.copy()
    rel = []
    for metric in {m for ms in GROUP_METRICS.values() for m in ms}:
        c = _cheapness(p, metric)
        use = p["group"].map(lambda g, m=metric: m in GROUP_METRICS.get(g, []))
        rel.append(c.where(use))
    p["cheap_rel"] = pd.concat(rel, axis=1).mean(axis=1)
    # Hissenin kendi geçmişine göre PD/DD konumu
    p = p.sort_values(["code", "date"])
    p["cheap_hist"] = 1 - (p.groupby("code")["pb"]
                           .transform(lambda x: x.rolling(s.history_window_days, min_periods=250)
                                      .rank(pct=True)))
    ws, wh = s.weight_sector, s.weight_history
    both = p["cheap_rel"].notna() & p["cheap_hist"].notna()
    p["value_score"] = np.where(both, (ws * p["cheap_rel"] + wh * p["cheap_hist"]) / (ws + wh),
                                p["cheap_rel"]) * 100
    cheap = (p["value_score"] >= s.min_value_score) & (p["quality"] >= s.min_quality_score)
    if s.require_positive_earnings:
        cheap &= p["net_income_ttm"] > 0
    p["is_cheap"] = cheap
    return p.reset_index(drop=True)


def latest_ranking(panel: pd.DataFrame, universe: pd.DataFrame) -> pd.DataFrame:
    """Her hissenin son günkü değerleri, ucuzluk skoruna göre sıralı."""
    last = panel.sort_values("date").groupby("code").tail(1)
    last = last.merge(universe[["code", "company", "sector"]], on="code", how="left")
    return last.sort_values("value_score", ascending=False).reset_index(drop=True)
