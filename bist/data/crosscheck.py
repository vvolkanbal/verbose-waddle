"""İkinci kaynakla haftalık örneklem karşılaştırması (Yahoo Finance).

Ana kaynağın (İş Yatırım) ham kapanışları, her hafta dönüşümlü seçilen birkaç hissede son
~1 ayın bağımsız kaynaktaki kapanışlarıyla karşılaştırılır. Amaç kaynağın sessizce bozulmasını
(yanlış hisse, kayık tarih, eksik gün) erken yakalamak. Kaynağa ulaşılamazsa (ör. HTTP 429)
karşılaştırma atlanır ve yalnız not düşülür; günlük çalışma durmaz.
"""

from __future__ import annotations

import os
from datetime import date

import pandas as pd

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{code}.IS"
ALWAYS = ["THYAO", "AKBNK", "TUPRS"]  # her hafta bakılan büyük hisseler


def fetch_yahoo(fetcher, code: str, rng: str = "1mo") -> pd.Series:
    j = fetcher.get_json(YAHOO.format(code=code), {"range": rng, "interval": "1d"})
    r = j["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 10800)
    idx = pd.to_datetime([t + off for t in r["timestamp"]], unit="s").normalize()
    return pd.Series(r["indicators"]["quote"][0]["close"], index=idx, dtype=float).dropna()


def sample_codes(codes: list[str], today: date, n: int = 10) -> list[str]:
    fixed = [c for c in ALWAYS if c in codes]
    rest = sorted(c for c in codes if c not in ALWAYS)
    week = today.isocalendar()[1] + today.isocalendar()[0] * 53
    k = max(n - len(fixed), 0)
    start = (week * k) % max(len(rest), 1)
    return fixed + (rest[start:] + rest[:start])[:k]


def compare(own: pd.Series, other: pd.Series, tol: float = 0.01) -> dict:
    common = own.index.intersection(other.index)
    if len(common) == 0:
        return {"gun": 0, "fark_gun": 0, "en_buyuk_fark_%": float("nan")}
    rel = (own[common] / other[common] - 1).abs()
    return {"gun": len(common), "fark_gun": int((rel > tol).sum()), "en_buyuk_fark_%": round(rel.max() * 100, 2)}


def run(daily: dict, codes: list[str], log_path: str, fetcher=None, today: date | None = None,
        every_days: int = 7) -> tuple[pd.DataFrame | None, str | None]:
    """Son karşılaştırma ``every_days`` günden eskiyse yeniden yapar. (sonuç tablosu, uyarı) döner."""
    from bist.data.http import Fetcher

    today = today or date.today()
    old = pd.read_csv(log_path, parse_dates=["tarih"]) if os.path.exists(log_path) else None
    if old is not None and len(old) and (pd.Timestamp(today) - old["tarih"].max()).days < every_days:
        last = old[old["tarih"] == old["tarih"].max()]
        return last, None
    fetcher = fetcher or Fetcher(pause_sec=1.0, retries=2, timeout=20)
    rows, failed = [], []
    for c in sample_codes([c for c in codes if c in daily], today):
        d = daily[c]
        own = (d["close_raw"] if "close_raw" in d else d["close"]).iloc[-30:]
        try:
            other = fetch_yahoo(fetcher, c)
        except Exception:
            failed.append(c)
            continue
        rows.append({"tarih": pd.Timestamp(today), "kod": c, **compare(own, other)})
    if not rows:
        return None, f"İkinci kaynak karşılaştırması yapılamadı (Yahoo'ya ulaşılamadı: {', '.join(failed)}); gelecek çalışmada yeniden denenecek."
    res = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    pd.concat([old, res], ignore_index=True).to_csv(log_path, index=False) if old is not None else res.to_csv(log_path, index=False)
    bad = res[(res["fark_gun"] > 0) | (res["gun"] < 5)]
    warn = None
    if len(bad):
        warn = ("İkinci kaynakla fiyat farkı (%1'den büyük): " +
                ", ".join(f"{r.kod} ({r.fark_gun}/{r.gun} gün, en çok %{r._5:.1f})" for r in bad.itertuples()))
    return res, warn
