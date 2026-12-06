"""Ek değerleme göstergeleri: temettü verimi, PEG ve holding iskontosu.

Bu göstergeler ucuzluk sıralamasında bilgi amaçlı gösterilir; ucuzluk skoruna ve
stratejilere katılmaz (geçmiş veride denenip seçilmedikleri için aşırı uyum riski yok).

**Temettü verimi (son 12 ay)** fiyat verisinden, zamanında hesaplanır: kaynağın
düzeltilmiş kapanışı temettüye göre de düzeltilir. Hak kullanım (ex) gününde
düzeltme katsayısı (düzeltilmiş / ham kapanış) sıçrar ve ödenmiş sermaye değişmemişse
bu sıçrama nakit temettüdür. Sermaye değişen günler (bedelsiz/bedelli) atlanır.

**PEG (USD)** = F/K ÷ (USD bazında yıllık kâr büyümesi, %). Yalnız büyüme pozitifse.
Yüksek enflasyonda TL büyümesi anlamsız olduğu için USD büyümesi kullanılır. Tek yıllık
büyümeye dayanır; oynaktır.

**Holding iskontosu (yalnız borsadaki iştirakler)** = 1 − holding piyasa değeri ÷
Σ (pay × iştirak piyasa değeri). Halka açık olmayan iştirakler ve holdingin kendi net
nakdi/borcu dahil değildir; bu yüzden yayımlanan NAD iskontolarından farklıdır. Pay
oranları aşağıdaki tablodan gelir ve geçmiş için sabit varsayılır (pay değişiklikleri
geçmiş iskonto serisini bozabilir). Paylar haftada bir iştiraklerin ortaklık yapısından
(İş Yatırım şirket kartı) otomatik doğrulanır; değişen pay ``ayarlar/holding_paylari_oto.csv``
dosyasına yazılır (``refresh_stakes``). İsteyen ``ayarlar/holding_paylari.csv`` ile elle
düzeltebilir (sütunlar: ``holding,istirak,pay``); elle verilen pay önceliklidir.
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

# (holding, iştirak, holdingin etkin payı %, kaynak, doğrulandı mı)
HOLDING_STAKES = [
    ("SAHOL", "AKBNK", 40.75, "İş Yatırım ortaklık yapısı, 2026-12", True),
    ("SAHOL", "ENJSA", 40.0, "Sabancı Holding yatırımcı sunumu, Temmuz 2026", True),
    ("SAHOL", "CIMSA", 54.54, "Sabancı Holding analist notu, Ocak 2025 (2026 sunumlarında ~%55)", True),
    ("SAHOL", "AKCNS", 39.72, "Sabancı Holding analist notu, Ocak 2025 (2026 sunumlarında ~%40)", True),
    ("SAHOL", "BRSAN", 43.62, "Sabancı Holding analist notu, Ocak 2025 (2026 sunumlarında ~%44)", True),
    ("SAHOL", "AKGRT", 36.0, "Sabancı Holding analist notu, Ocak 2025", True),
    ("SAHOL", "KORDS", 71.11, "Sabancı Holding analist notu, Ocak 2025", True),
    ("KCHOL", "TUPRS", 42.1, "Aracı kurum raporu, 2024 (etkin pay)", True),
    ("KCHOL", "FROTO", 39.32, "İş Yatırım ortaklık yapısı, 2026-12", True),
    ("KCHOL", "TOASO", 37.6, "Aracı kurum raporu, 2024", True),
    ("KCHOL", "ARCLK", 48.53, "İş Yatırım ortaklık yapısı, 2026-12 (doğrudan pay)", True),
    ("KCHOL", "YKBNK", 61.17, "Yapı Kredi ortaklık yapısı sayfası: Koç Holding %20,22 + Koç Finansal Hizmetler", True),
]


# ------------------------------------------------------------------ temettü
def dividend_events(d: pd.DataFrame, min_yield: float = 0.001, max_yield: float = 0.35) -> pd.Series:
    """Hak kullanım günlerinde, düzeltilmiş fiyat biriminde hisse başı nakit temettü."""
    need = {"close", "close_raw"}
    if not need <= set(d.columns):
        return pd.Series(dtype=float)
    x = d[(d["close"] > 0) & (d["close_raw"] > 0)]
    f = x["close"] / x["close_raw"]
    ratio = f / f.shift(1)
    if "capital" in x:
        cap = x["capital"]
        changed = ((cap / cap.shift(1) - 1).abs() > 1e-6).astype(float)
        # Kaynakta sermaye değişikliği hak kullanım gününden birkaç gün önce/sonra görünebiliyor;
        # ±3 işlem günü içinde sermaye değişen olaylar temettü sayılmaz.
        near = changed.rolling(7, center=True, min_periods=1).max() > 0
        same_cap = ~near
    else:
        same_cap = pd.Series(True, index=x.index)
    # oran = 1 / k, k = (P - D) / P  →  düzeltilmiş birimde D = önceki düzeltilmiş kapanış × (oran − 1)
    # Tek seferde %35'ten büyük "temettü" pratikte sermaye işlemidir; atlanır.
    ev = same_cap & (ratio > 1 + min_yield) & (ratio < 1 / (1 - max_yield))
    amt = x["close"].shift(1) * (ratio - 1)
    return amt[ev].astype(float)


def dividend_yield(d: pd.DataFrame, days: int = 365) -> pd.Series:
    """Her gün için son 12 aydaki temettülerin o günkü fiyata oranı (ondalık)."""
    ev = dividend_events(d)
    s = pd.Series(0.0, index=d.index)
    if len(ev):
        s.loc[ev.index] = ev.to_numpy()
    total = s.rolling(f"{days}D").sum()
    return (total / d["close"]).where(d["close"] > 0)


# ------------------------------------------------------------------ PEG
def peg(pe: pd.Series, growth_usd: pd.Series, min_growth: float = 0.05) -> pd.Series:
    g = growth_usd * 100
    return (pe / g).where((pe > 0) & (growth_usd >= min_growth))


# ------------------------------------------------------------------ holding iskontosu
def stake_table(data_dir: str | None = None) -> pd.DataFrame:
    """Pay tablosu. Öncelik: kullanıcı dosyası > otomatik güncelleme dosyası > yerleşik tablo."""
    t = pd.DataFrame([{"holding": h, "istirak": c, "pay": p, "kaynak": k, "dogrulandi": v}
                      for h, c, p, k, v in HOLDING_STAKES])
    for name, label in (("holding_paylari_oto.csv", None), ("holding_paylari.csv", "ayarlar/holding_paylari.csv")):
        path = os.path.join(data_dir, "ayarlar", name) if data_dir else None
        if not (path and os.path.exists(path)):
            continue
        extra = pd.read_csv(path)
        if label or "kaynak" not in extra:
            extra = extra.assign(kaynak=label or name)
        extra = extra.assign(dogrulandi=True)
        key = set(zip(extra["holding"], extra["istirak"]))
        t = t[[(h, c) not in key for h, c in zip(t["holding"], t["istirak"])]]
        t = pd.concat([t, extra[["holding", "istirak", "pay", "kaynak", "dogrulandi"]]], ignore_index=True)
    t = t[t["pay"] > 0]
    return t.reset_index(drop=True)


# Ortaklık yapısında holdingin adı ve aracı şirketler (aracının payı × holdingin aracıdaki etkin payı)
HOLDER_NAMES = {"SAHOL": ("Hacı Ömer Sabancı Holding",), "KCHOL": ("Koç Holding Anonim",)}
VIA = {"KCHOL": {"Koç Finansal Hizmetler": 1.0,  # Koç Grubu'nun tamamına sahip olduğu ara şirket
                 "Enerji Yatırımları": 0.8276}}  # Koç'un etkin payı (TUPRS etkin %42,1 ile ayarlı)
CARD_URL = "https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/sirket-karti.aspx?hisse={code}"


def parse_shareholders(page: str) -> list[tuple[str, float]]:
    import re
    m = re.search(r"var OrtaklikYapisidata = (\[.*?\]);", page)
    return [(n, float(y)) for n, y in re.findall(r"name: '([^']*)',y: ([\d.]+)", m.group(1))] if m else []


def implied_stake(holding: str, rows: list[tuple[str, float]]) -> float | None:
    names, via = HOLDER_NAMES.get(holding, ()), VIA.get(holding, {})
    total, found = 0.0, False
    for n, y in rows:
        if any(n.startswith(h) for h in names):
            total, found = total + y, True
        for v, w in via.items():
            if n.startswith(v):
                total, found = total + y * w, True
    return round(total, 2) if found else None


def refresh_stakes(data_dir: str, fetcher=None, today: pd.Timestamp | None = None, tol: float = 0.25) -> dict:
    """İştiraklerin ortaklık yapısından holding paylarını doğrular; değişeni otomatik günceller."""
    from bist.data.http import Fetcher

    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    fetcher = fetcher or Fetcher(pause_sec=0.5, retries=2, timeout=30)
    cur = stake_table(data_dir)
    path = os.path.join(data_dir, "ayarlar", "holding_paylari_oto.csv")
    auto = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame(columns=["holding", "istirak", "pay", "kaynak"])
    changes, unverifiable, failed, ok = [], [], [], 0
    for r in cur.itertuples():
        if r.kaynak == "ayarlar/holding_paylari.csv":
            continue  # kullanıcının elle verdiği pay korunur
        try:
            rows = parse_shareholders(fetcher.get(CARD_URL.format(code=r.istirak)).text)
        except Exception:
            failed.append(r.istirak)
            continue
        new = implied_stake(r.holding, rows)
        if new is None:
            unverifiable.append(r.istirak)
            continue
        ok += 1
        if abs(new - r.pay) > tol:
            changes.append(f"{r.holding}/{r.istirak} %{r.pay:g} → %{new:g}")
            auto = auto[~((auto["holding"] == r.holding) & (auto["istirak"] == r.istirak))]
            auto = pd.concat([auto, pd.DataFrame([{"holding": r.holding, "istirak": r.istirak, "pay": new,
                              "kaynak": f"İş Yatırım ortaklık yapısı, otomatik {today.date()}"}])], ignore_index=True)
    if changes:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        auto.to_csv(path, index=False)
    return {"son_deneme": str(today.date()), "basarili": ok > 0,
            **({"son_basarili": str(today.date())} if ok else {}),
            "dogrulanan": ok, "degisen": changes, "dogrulanamayan": unverifiable, "alinamayan": failed}


def holding_discount(mcap: dict[str, pd.Series], stakes: pd.DataFrame) -> dict[str, pd.Series]:
    """Holding → günlük iskonto serisi (ondalık; pozitif = iskontolu).

    Bir iştirakin verisi olmayan günlerde o gün hesaplanmaz (eksik iştirak iskontoyu
    olduğundan küçük gösterirdi).
    """
    out = {}
    for h, g in stakes.groupby("holding"):
        if h not in mcap:
            continue
        parts = []
        for c, p in zip(g["istirak"], g["pay"]):
            if c not in mcap:
                parts = []
                break
            parts.append(mcap[c] * p / 100)
        if not parts:
            continue
        nav = pd.concat(parts, axis=1).dropna().sum(axis=1)
        hm = mcap[h].reindex(nav.index)
        out[h] = (1 - hm / nav).where(nav > 0).dropna()
    return out


def add_to_panel(panel: pd.DataFrame, daily: dict[str, pd.DataFrame], extra_mcap: dict[str, pd.Series],
                 data_dir: str | None = None, hist_days: int = 756,
                 banks: set[str] | None = None) -> pd.DataFrame:
    """Panele temettü verimi, PEG, holding iskontosu ve iskontonun kendi geçmişindeki yerini,
    bankalarda ROE'ye göre PD/DD sapmasını ekler."""
    p = panel.copy()
    dy = {c: dividend_yield(d) for c, d in daily.items()}
    p["div_yield"] = np.nan
    for c, idx in p.groupby("code").groups.items():
        if c in dy:
            p.loc[idx, "div_yield"] = dy[c].reindex(pd.DatetimeIndex(p.loc[idx, "date"])).to_numpy()
    p["peg_usd"] = peg(p["pe"], p["earnings_growth_usd"])
    mcap = {c: d["mcap"] for c, d in daily.items() if "mcap" in d}
    mcap.update({c: m for c, m in extra_mcap.items() if c not in mcap})
    disc = holding_discount(mcap, stake_table(data_dir))
    p["nav_discount"] = np.nan
    p["nav_discount_pct"] = np.nan
    for h, s in disc.items():
        idx = p.index[p["code"] == h]
        if not len(idx):
            continue
        dates = pd.DatetimeIndex(p.loc[idx, "date"])
        p.loc[idx, "nav_discount"] = s.reindex(dates).to_numpy()
        # iskontonun son ~3 yıldaki yüzdelik yeri (1 = en geniş iskonto, yani en ucuz)
        pct = s.rolling(hist_days, min_periods=250).rank(pct=True)
        p.loc[idx, "nav_discount_pct"] = pct.reindex(dates).to_numpy()
    p["bank_pb_gap"] = bank_pb_gap(p, banks) if banks else np.nan
    return p


def holding_report(ctx) -> pd.DataFrame:
    """Holding iskontosu ayrıntısı: iştirak bazında değerler ve kaynaklar."""
    st = stake_table(ctx.settings.data_dir)
    rows = []
    for _, r in st.iterrows():
        m = _last_mcap(ctx, r["istirak"])
        rows.append({"holding": r["holding"], "istirak": r["istirak"], "pay_%": r["pay"],
                     "istirak_piyasa_degeri_mlr_TL": m / 1e9 if m else np.nan,
                     "holdinge_dusen_mlr_TL": m * r["pay"] / 100 / 1e9 if m else np.nan,
                     "kaynak": r["kaynak"], "dogrulandi": "evet" if r["dogrulandi"] else "HAYIR"})
    return pd.DataFrame(rows)


def _last_mcap(ctx, code):
    d = ctx.daily.get(code)
    if d is None:
        d = getattr(ctx, "extra_daily", {}).get(code)
    if d is None or "mcap" not in d or d["mcap"].dropna().empty:
        return None
    return float(d["mcap"].dropna().iloc[-1])


# ------------------------------------------------------------ banka: ROE'ye göre PD/DD (0.14.0)
def bank_pb_gap(panel: pd.DataFrame, banks: set[str], min_n: int = 6) -> pd.Series:
    """Bankalarda o günkü kesitte log(PD/DD) = a + b × ROE doğrusu kurulur; artık değer
    exp(artık) − 1 olarak döner. Negatif = ROE'sine göre beklenenden ucuz.

    Yalnız bilgi amaçlıdır; ucuzluk skoruna ve sinyallere girmez.
    """
    out = pd.Series(np.nan, index=panel.index)
    p = panel[panel["code"].isin(banks)]
    ok = (p["pb"] > 0) & p["roe"].between(-0.5, 1.5)
    p = p[ok]
    for _, g in p.groupby("date"):
        if len(g) < min_n:
            continue
        x, y = g["roe"].to_numpy(float), np.log(g["pb"].to_numpy(float))
        if np.ptp(x) == 0:
            continue
        b, a = np.polyfit(x, y, 1)
        out.loc[g.index] = np.exp(y - (a + b * x)) - 1
    return out
