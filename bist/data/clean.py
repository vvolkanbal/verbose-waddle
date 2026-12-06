"""Fiyat verisi temizliği: kaynağın düzeltmediği veya yanlış düzelttiği kurumsal işlemler.

Veri kaynağı düzeltilmiş kapanışı temettü, bedelsiz ve bölünmelere göre geriye doğru düzeltir.
Bazı sermaye işlemlerinde (ters bölünme, bedelli + bedelsiz karışık artırım) bu düzeltme hiç
yapılmamış ya da yanlış yapılmıştır; düzeltilmiş seride tek günde %25'ten büyük sahte bir
sıçrama kalır (ör. POLHO 2025-09-16 +%319, AKFGY 2021-08-03 −%48). Borsa İstanbul'da günlük
fiyat sınırı ±%10 olduğundan bu büyüklükte bir hareket, aynı günlerde sermaye de değişmişse
neredeyse kesin bir veri hatasıdır.

Onarım (veri dosyası değişmez; her yüklemede yeniden yapılır, kaynak düzeltirse kendiliğinden
devreden çıkar):
- Kaynak hiç düzeltmemişse ve sermaye oranı fiyat değişimini açıklıyorsa (±%20) geçmiş fiyatlar
  sermaye oranıyla düzeltilir; o günün gerçek getirisi korunur.
- Aksi halde (bedelli artırım: abonelik fiyatı bilinmez) sıçrama günü getirisi sıfırlanır.
Sermaye değişmeden olan büyük hareketlere (ör. çok sığ hisseler, uzun işlem durdurma) dokunulmaz.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PRICE_COLS = ("close", "vwap", "high", "low")


def repair_corporate_actions(d: pd.DataFrame, jump: float = 0.25, window: int = 3,
                             explain_tol: float = 0.2) -> tuple[pd.DataFrame, list[dict]]:
    if d is None or len(d) < 3 or "capital" not in d or "close" not in d:
        return d, []
    close = d["close"].to_numpy(float)
    cap = d["capital"].to_numpy(float)
    raw = d["close_raw"].to_numpy(float) if "close_raw" in d else close
    n = len(d)
    with np.errstate(divide="ignore", invalid="ignore"):
        ret = close[1:] / close[:-1] - 1
    cand = np.where(np.abs(ret) > jump)[0] + 1
    events, factors = [], np.ones(n)
    for i in cand:
        lo, hi = max(i - window - 1, 0), min(i + window, n - 1)
        before, after = cap[lo], cap[hi]
        if not (np.isfinite(before) and np.isfinite(after) and before > 0 and after > 0) or before == after:
            continue
        k = after / before
        with np.errstate(divide="ignore", invalid="ignore"):
            adjf = (close[i] / raw[i]) / (close[i - 1] / raw[i - 1])
            p = raw[i] / raw[i - 1]
        if abs(adjf - 1) < 1e-3 and np.isfinite(p) and abs(np.log(p * k)) < np.log(1 + explain_tol):
            f, how = 1 / k, "sermaye oranıyla düzeltildi"
        else:
            f, how = close[i] / close[i - 1], "sıçrama günü getirisi sıfırlandı"
        if not np.isfinite(f) or f <= 0:
            continue
        factors[:i] *= f
        events.append({"tarih": d.index[i], "ham_getiri_%": round(ret[i - 1] * 100, 1),
                       "sermaye_orani": round(k, 4), "yontem": how,
                       "duzeltilmis_getiri_%": round((close[i] / (close[i - 1] * f) - 1) * 100, 1)})
    if not events:
        return d, []
    d = d.copy()
    for c in PRICE_COLS:
        if c in d:
            d[c] = d[c].to_numpy(float) * factors
    return d, events
