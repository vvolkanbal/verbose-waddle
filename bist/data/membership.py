"""Zamanında (point-in-time) BIST 100 benzeri evren.

Backtest bugünkü BIST 100 listesiyle yapılırsa, geçmişte endeksten düşen hisseler
dışarıda kalır ve sonuç olduğundan iyi görünür (hayatta kalma yanlılığı). Geçmiş
resmî bileşen listeleri elde olmadığı için her çeyrek başında, o güne kadarki
verilerle tahmini bir liste kurulur:

- Aday kümesi: Borsa İstanbul'da işlem gören tüm hisseler (BIST Tüm).
- Her çeyreğin ilk işlem gününde, önceki ``lookback`` işlem gününün medyan günlük
  işlem hacmine (TL) göre en likit ``size`` hisse seçilir. Yalnız o tarihe kadarki
  veri kullanılır.
- İçinde bulunulan çeyrek için resmî güncel BIST 100 listesi kullanılır.

Sınırlama: Borsadan tamamen çıkmış (kotasyondan silinmiş) şirketlerin verisi yoktur;
bu kalan yanlılık küçüktür ama sıfır değildir. Resmî endeks serbest dolaşım piyasa
değeri ve başka ölçütler de kullandığı için tahmini liste resmî listeyle birebir aynı
değildir; örtüşme oranı raporlanır.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def rebalance_dates(index: pd.DatetimeIndex, start: str | pd.Timestamp) -> list[pd.Timestamp]:
    """Her çeyreğin ilk işlem günü."""
    idx = pd.DatetimeIndex(index).sort_values()
    idx = idx[idx >= pd.Timestamp(start)]
    if idx.empty:
        return []
    q = idx.to_period("Q")
    first = pd.Series(idx, index=idx).groupby(q).min()
    return list(first)


def estimate_membership(daily: dict[str, pd.DataFrame], current: list[str], start: str,
                        size: int = 100, lookback: int = 63, min_history: int = 250) -> pd.DataFrame:
    """Uzun tablo: (tarih, kod, kaynak). tarih = çeyrek başı, kaynak = 'tahmin' veya 'resmi'."""
    vol = pd.DataFrame({c: d["volume"] for c, d in daily.items() if "volume" in d}).sort_index()
    vol = vol[~vol.index.duplicated(keep="last")]
    if vol.empty:
        return pd.DataFrame(columns=["date", "code", "source"])
    dates = rebalance_dates(vol.index, start)
    rows = []
    hist_count = vol.notna().cumsum()
    for k, r in enumerate(dates):
        last_q = k == len(dates) - 1
        if last_q and current:
            rows += [{"date": r, "code": c, "source": "resmi"} for c in sorted(current)]
            continue
        pos = vol.index.searchsorted(r) - 1  # yalnız r'den önceki günler
        if pos < lookback:
            continue
        window = vol.iloc[pos - lookback + 1: pos + 1]
        enough = window.notna().sum() >= 0.8 * lookback
        aged = hist_count.iloc[pos] >= min_history
        med = window.median()[enough & aged & (window.median() > 0)]
        top = med.sort_values(ascending=False).head(size).index
        rows += [{"date": r, "code": c, "source": "tahmin"} for c in sorted(top)]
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


def overlap_report(membership: pd.DataFrame, daily: dict, current: list[str], size: int = 100,
                   lookback: int = 63, min_history: int = 250) -> dict:
    """Tahmin yönteminin bugünkü resmî listeyle örtüşmesi (yöntemin doğrulaması)."""
    vol = pd.DataFrame({c: d["volume"] for c, d in daily.items() if "volume" in d}).sort_index()
    vol = vol[~vol.index.duplicated(keep="last")]
    dates = rebalance_dates(vol.index, vol.index[0])
    if not dates:
        return {}
    r = dates[-1]
    pos = vol.index.searchsorted(r) - 1
    window = vol.iloc[pos - lookback + 1: pos + 1]
    hist = vol.notna().cumsum().iloc[pos]
    med = window.median()[(window.notna().sum() >= 0.8 * lookback) & (hist >= min_history)]
    est = set(med.sort_values(ascending=False).head(size).index)
    cur = set(current)
    return {"ceyrek_basi": str(r.date()), "ortusen": len(est & cur), "resmi": len(cur),
            "yalniz_tahminde": sorted(est - cur), "yalniz_resmide": sorted(cur - est)}
