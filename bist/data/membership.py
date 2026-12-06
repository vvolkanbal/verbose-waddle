"""Zamanında (point-in-time) BIST 100 benzeri evren.

Backtest bugünkü BIST 100 listesiyle yapılırsa, geçmişte endeksten düşen hisseler
dışarıda kalır ve sonuç olduğundan iyi görünür (hayatta kalma yanlılığı). Geçmiş
resmî bileşen listeleri elde olmadığı için her çeyrek başında, o güne kadarki
verilerle tahmini bir liste kurulur:

- Aday kümesi: Borsa İstanbul'da işlem gören tüm hisseler (BIST Tüm).
- Her çeyreğin ilk işlem gününde, önceki ``lookback`` işlem günündeki medyan günlük
  işlem hacmine (TL) göre en likit ``pool`` hisse arasından medyan piyasa değeri en
  büyük ``size`` hisse seçilir. En az ``min_history`` günlük işlem geçmişi gerekir
  (yeni halka arzlar hemen alınmaz). Yalnız o tarihe kadarki veri kullanılır.
- İçinde bulunulan çeyrek için resmî güncel BIST 100 listesi kullanılır.

Borsadan çıkmış şirketler: Veri kaynağı bazılarının geçmişini hâlâ veriyor. Bilinen ve
verisi doğrulanan şirketler ``DELISTED`` tablosundadır ve aday kümesine eklenir; o
tarihlerde kurala uyuyorlarsa evrene girerler. Tablo eksiksiz değildir (tam liste kamuya
açık bir kaynakta bulunamadı); kalan yanlılık azalmıştır ama sıfır değildir. Resmî endeks halka açık
(serbest dolaşımdaki) piyasa değerini kullanır; bu veri olmadığı için tahmini liste
resmî listeyle birebir aynı değildir (son çeyreklerde yaklaşık 70/100 örtüşme). Amaç
resmî listeyi kopyalamak değil, her tarihte yalnız geçmiş veriyle tanımlanmış, BIST
100'e benzer büyüklük ve likiditede bir evren kurmaktır.
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd


# Borsadan çıkmış, verisi kaynakta duran şirketler (2026-12'de veri kaynağından doğrulandı).
# (kod, şirket, sektör, model grubu, son işlem günü, çıkış nedeni)
DELISTED = [
    ("SODA", "Soda Sanayii", "Kimya", "sanayi", "2020-09-29", "Şişecam ile birleşme"),
    ("TRKCM", "Trakya Cam", "Cam", "sanayi", "2020-09-29", "Şişecam ile birleşme"),
    ("ANACM", "Anadolu Cam", "Cam", "sanayi", "2020-09-29", "Şişecam ile birleşme"),
    ("DENCM", "Denizli Cam", "Cam", "sanayi", "2020-09-29", "Şişecam ile birleşme"),
    ("ADANA", "Adana Çimento (A)", "Çimento", "sanayi", "2020-05-18", "OYAK Çimento ile birleşme"),
    ("ADBGR", "Adana Çimento (B)", "Çimento", "sanayi", "2020-05-18", "OYAK Çimento ile birleşme"),
    ("ADNAC", "Adana Çimento (C)", "Çimento", "sanayi", "2020-05-18", "OYAK Çimento ile birleşme"),
    ("ASLAN", "Aslan Çimento", "Çimento", "sanayi", "2020-05-18", "OYAK Çimento ile birleşme"),
    ("DENIZ", "Denizbank", "Banka", "finans", "2019-12-16", "Pay alım teklifi / borsadan çıkış"),
    ("IZOCM", "İzocam", "Yapı malzemeleri", "sanayi", "2019-10-01", "Borsadan çıkış"),
    ("KIPA", "Kipa", "Perakende", "sanayi", "2018-08-31", "Migros ile birleşme"),
    ("AKFEN", "Akfen Holding", "Holding", "holding_gyo", "2016-06-24", "Borsadan çıkış"),
    ("ASYAB", "Bank Asya", "Banka", "finans", "2016-07-25", "Faaliyet izni kaldırıldı"),
    ("PIMAS", "Pimaş", "Plastik", "sanayi", "2017-12-28", "Ege Profil ile birleşme"),
    ("TRNSK", "Transtürk Holding", "Holding", "holding_gyo", "2018-04-17", "Borsadan çıkış"),
]


AUTO_FILE = "borsadan_cikanlar.csv"  # ayarlar/ altında; otomatik saptananlar


def delisted_frame(data_dir: str | None = None) -> pd.DataFrame:
    """Yerleşik liste + (varsa) otomatik saptanan çıkışlar."""
    t = pd.DataFrame([{"code": c, "name": n, "company": n, "sector": sec, "group": g,
                       "last_date": pd.Timestamp(d), "reason": r, "auto": False}
                      for c, n, sec, g, d, r in DELISTED])
    path = os.path.join(data_dir, "ayarlar", AUTO_FILE) if data_dir else None
    if path and os.path.exists(path):
        a = pd.read_csv(path, parse_dates=["last_date"]).assign(auto=True)
        a = a[~a["code"].isin(t["code"])]
        t = pd.concat([t, a[t.columns]], ignore_index=True)
    return t


def detect_delisted(prev: pd.DataFrame | None, new: pd.DataFrame, last_dates: dict, data_dir: str,
                    today: pd.Timestamp) -> list[str]:
    """Önceki BIST Tüm listesinde olup yenisinde olmayan hisseleri ``ayarlar/borsadan_cikanlar.csv``'ye
    yazar; listeye geri dönenleri siler. Eklenen kodları döndürür."""
    path = os.path.join(data_dir, "ayarlar", AUTO_FILE)
    cols = ["code", "name", "company", "sector", "group", "last_date", "reason"]
    old = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame(columns=cols)
    back = old["code"].isin(new["code"])
    added = []
    if prev is not None and len(prev):
        gone = prev[~prev["code"].isin(new["code"]) & ~prev["code"].isin(old["code"])
                    & ~prev["code"].isin([d[0] for d in DELISTED])]
        rows = []
        for r in gone.itertuples():
            ld = last_dates.get(r.code)
            rows.append({"code": r.code, "name": getattr(r, "name", r.code), "company": getattr(r, "company", r.code),
                         "sector": getattr(r, "sector", "Bilinmiyor"), "group": getattr(r, "group", "sanayi"),
                         "last_date": (ld or today).strftime("%Y-%m-%d"),
                         "reason": f"BIST Tüm listesinden çıktı (otomatik saptandı {today.date()})"})
            added.append(r.code)
        old = pd.concat([old[~back], pd.DataFrame(rows, columns=cols)], ignore_index=True)
    else:
        old = old[~back]
    if added or back.any():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        old[cols].to_csv(path, index=False)
    return added


def rebalance_dates(index: pd.DatetimeIndex, start: str | pd.Timestamp) -> list[pd.Timestamp]:
    """Her çeyreğin ilk işlem günü."""
    idx = pd.DatetimeIndex(index).sort_values()
    idx = idx[idx >= pd.Timestamp(start)]
    if idx.empty:
        return []
    q = idx.to_period("Q")
    first = pd.Series(idx, index=idx).groupby(q).min()
    return list(first)


def _frames(daily: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    vol = pd.DataFrame({c: d["volume"] for c, d in daily.items() if "volume" in d}).sort_index()
    mc = pd.DataFrame({c: d["mcap"] for c, d in daily.items() if "mcap" in d}).sort_index()
    vol = vol[~vol.index.duplicated(keep="last")]
    mc = mc[~mc.index.duplicated(keep="last")].reindex(index=vol.index, columns=vol.columns)
    return vol, mc


def select_at(vol: pd.DataFrame, mc: pd.DataFrame, r: pd.Timestamp, size: int, pool: int,
              lookback: int, min_history: int, hist_count: pd.DataFrame | None = None) -> list[str]:
    """r tarihinden önceki verilerle seçilen evren."""
    pos = vol.index.searchsorted(r) - 1
    if pos < lookback:
        return []
    w = vol.iloc[pos - lookback + 1: pos + 1]
    m = mc.iloc[pos - lookback + 1: pos + 1]
    hist = (hist_count if hist_count is not None else vol.notna().cumsum()).iloc[pos]
    # son 5 işlem gününde işlem görmeyen (borsadan çıkmış veya uzun süre durdurulmuş) hisse seçilmez
    recent = vol.iloc[max(pos - 4, 0): pos + 1].notna().any()
    ok = (w.notna().sum() >= 0.8 * lookback) & (hist >= min_history) & recent
    med_v = w.median()[ok]
    med_v = med_v[med_v > 0]
    liquid = med_v.sort_values(ascending=False).head(pool).index
    med_m = m[liquid].median().dropna()
    return sorted(med_m.sort_values(ascending=False).head(size).index)


def estimate_membership(daily: dict[str, pd.DataFrame], current: list[str], start: str,
                        size: int = 100, lookback: int = 126, min_history: int = 250,
                        pool: int = 200, data_dir: str | None = None) -> pd.DataFrame:
    """Uzun tablo: (tarih, kod, kaynak). tarih = çeyrek başı, kaynak = 'tahmin' veya 'resmi'."""
    vol, mc = _frames(daily)
    if vol.empty:
        return pd.DataFrame(columns=["date", "code", "source"])
    dates = rebalance_dates(vol.index, start)
    rows = []
    hist_count = vol.notna().cumsum()
    dl = delisted_frame(data_dir)
    dead = dict(zip(dl["code"], dl["last_date"]))
    for k, r in enumerate(dates):
        last_q = k == len(dates) - 1
        if last_q and current:
            rows += [{"date": r, "code": c, "source": "resmi"} for c in sorted(current)]
            continue
        gone = [c for c, d in dead.items() if d < r and c in vol.columns]
        v_r = vol.drop(columns=gone) if gone else vol
        top = select_at(v_r, mc.drop(columns=gone) if gone else mc, r, size, pool, lookback, min_history,
                        hist_count.drop(columns=gone) if gone else hist_count)
        rows += [{"date": r, "code": c, "source": "tahmin"} for c in top]
    return pd.DataFrame(rows)


def daily_mask(membership: pd.DataFrame, code: str, index: pd.DatetimeIndex) -> pd.Series:
    """Hissenin her gün evrende olup olmadığı (çeyrek boyunca geçerli)."""
    if membership is None or membership.empty:
        return pd.Series(True, index=index)
    dates = np.array(sorted(membership["date"].unique()), dtype="datetime64[ns]")
    mine = set(pd.to_datetime(membership.loc[membership["code"] == code, "date"]).to_numpy())
    idx = pd.DatetimeIndex(index).to_numpy()
    pos = np.searchsorted(dates, idx, side="right") - 1
    out = np.zeros(len(idx), bool)
    valid = pos >= 0
    out[valid] = [dates[p] in mine for p in pos[valid]]
    return pd.Series(out, index=index)


def overlap_report(daily: dict, current: list[str], size: int = 100, lookback: int = 126,
                   min_history: int = 250, pool: int = 200) -> dict:
    """Tahmin kuralının içinde bulunulan çeyrekte resmî listeyle örtüşmesi (yöntemin doğrulaması)."""
    vol, mc = _frames(daily)
    dates = rebalance_dates(vol.index, vol.index[0])
    if not dates:
        return {}
    r = dates[-1]
    est = set(select_at(vol, mc, r, size, pool, lookback, min_history))
    cur = set(current)
    return {"ceyrek_basi": str(r.date()), "ortusen": len(est & cur), "resmi": len(cur),
            "yalniz_tahminde": sorted(est - cur), "yalniz_resmide": sorted(cur - est)}
