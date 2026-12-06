"""Kurallı al sinyali stratejileri.

Her strateji, göstergeleri eklenmiş günlük veriyi alır ve gün kapanışında
oluşan sinyalleri True/False serisi olarak döndürür. İşleme ertesi gün girilir.
Parametreler önceden sabitlenmiştir; geçmişe göre ayarlanmamıştır.
"""

from __future__ import annotations

import pandas as pd

from bist.technical import sma


def trend_donusu(d: pd.DataFrame) -> pd.Series:
    """Trend dönüşü: EMA20, EMA50'yi yukarı keser; fiyat EMA20 üstünde, hacim ortalama üstü."""
    cross = (d["ema20"] > d["ema50"]) & (d["ema20"].shift() <= d["ema50"].shift())
    return cross & (d["close"] > d["ema20"]) & (d["relvol"] >= 1.0)


def kirilim(d: pd.DataFrame) -> pd.Series:
    """Kırılım: kapanış önceki 55 günün zirvesini ilk kez aşar; hacim 1,5 kat, ADX ≥ 20."""
    above = d["close"] > d["hh55"]
    first = above & ~above.shift(fill_value=False)
    return first & (d["relvol"] >= 1.5) & (d["adx14"] >= 20)


def geri_cekilme(d: pd.DataFrame) -> pd.Series:
    """Yükselen trendde geri çekilme: fiyat ve SMA50 SMA200 üstünde; RSI 40'ın altından yukarı döner."""
    uptrend = (d["close"] > d["sma200"]) & (d["sma50"] > d["sma200"])
    turn = (d["rsi14"] >= 40) & (d["rsi14"].shift() < 40)
    return uptrend & turn


def ucuz_rejim(d: pd.DataFrame) -> pd.Series:
    """Teknik sinyalsiz kıyas: her gün aday. Temel filtre ve piyasa rejimi uygulandığında
    "ucuz hisse + olumlu piyasa" kuralına dönüşür; pozisyon kapanınca koşul sürüyorsa
    ertesi gün yeniden girilir. Çıkışlar diğer stratejilerle aynıdır.
    """
    return d["atr14"].notna() & (d["atr14"] > 0)


def ucuz_trend(d: pd.DataFrame) -> pd.Series:
    """Teknik sinyal yok; hissenin kendi uzun vadeli trendi yukarıyken her gün aday:
    kapanış ve SMA50, SMA200'ün üstünde. Temel filtre ve rejimle birlikte kullanılır;
    pozisyon kapanınca koşul sürüyorsa yeniden girilir.
    """
    return (d["close"] > d["sma200"]) & (d["sma50"] > d["sma200"]) & (d["atr14"] > 0)


STRATEGIES = {
    "trend_donusu": trend_donusu,
    "kirilim": kirilim,
    "geri_cekilme": geri_cekilme,
    "ucuz_rejim": ucuz_rejim,
    "ucuz_trend": ucuz_trend,
}

STRATEGY_LABELS = {
    "trend_donusu": "Trend dönüşü",
    "kirilim": "Kırılım",
    "geri_cekilme": "Trendde geri çekilme",
    "ucuz_rejim": "Ucuz + rejim (teknik sinyalsiz)",
    "ucuz_trend": "Ucuz + hisse trendi",
}


def market_regime(xu100: pd.Series, n: int = 200) -> pd.Series:
    """XU100 n günlük ortalamanın üstündeyse True."""
    return (xu100 > sma(xu100, n)).fillna(False)


def signals(d: pd.DataFrame, names, regime: pd.Series | None = None) -> pd.DataFrame:
    """Seçilen stratejilerin sinyal tablosu (sütun başına bir strateji)."""
    out = pd.DataFrame(index=d.index)
    for name in names:
        sig = STRATEGIES[name](d).fillna(False)
        if regime is not None:
            sig &= regime.reindex(d.index).fillna(False).astype(bool)
        out[name] = sig.astype(bool)
    return out
