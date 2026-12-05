"""İş Yatırım veri bağdaştırıcısı.

- ``HisseTekil``: günlük düzeltilmiş fiyat, ağırlıklı ortalama fiyat (AOF), hacim,
  piyasa değeri, USD/TRY ve XU100 değeri.
- ``MaliTablo``: çeyreklik mali tablolar (bilanço, gelir tablosu, nakit akışı).

Bu uç noktalar resmî bir API değildir; yapı değişirse bu dosya güncellenmelidir.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from bist.data.http import Fetcher

BASE = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/"
DAILY_URL = BASE.replace("IsYatirim.Website", "Isyatirim.Website") + "HisseTekil"
STATEMENT_URL = BASE + "MaliTablo"

# Banka ve sigortalar UFRS formatında raporlar; diğerleri XI_29.
STATEMENT_GROUPS = ("XI_29", "UFRS_K", "UFRS")
TOTAL_ASSET_CODES = {"XI_29": "1BL", "UFRS_K": "1Z", "UFRS": "1Z"}

DAILY_COLUMNS = {
    "HGDG_KAPANIS": "close",
    "HGDG_AOF": "vwap",
    "HGDG_MIN": "low",
    "HGDG_MAX": "high",
    "HGDG_HACIM": "volume",
    "PD": "mcap",
    "DD_DEGER": "usdtry",
    "END_DEGER": "xu100",
    "SERMAYE": "capital",
    "HG_KAPANIS": "close_raw",
}


# ---------------------------------------------------------------- günlük veri
def parse_daily(records: list[dict]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=list(DAILY_COLUMNS.values()))
    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["HGDG_TARIH"], format="%d-%m-%Y")
    keep = [c for c in DAILY_COLUMNS if c in df.columns]
    df = df.set_index("date")[keep].rename(columns=DAILY_COLUMNS)
    df = df.apply(pd.to_numeric, errors="coerce")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    # AOF bazı eski günlerde boş olabilir; kapanışla doldur.
    if "vwap" in df:
        df["vwap"] = df["vwap"].where(df["vwap"] > 0, df["close"])
    return df


def fetch_daily(fetcher: Fetcher, code: str, start: date | str, end: date | str | None = None) -> pd.DataFrame:
    start = pd.Timestamp(start)
    end = pd.Timestamp(end or date.today())
    params = {"hisse": code, "startdate": start.strftime("%d-%m-%Y"), "enddate": end.strftime("%d-%m-%Y")}
    data = fetcher.get_json(DAILY_URL, params)
    return parse_daily(data.get("value") or [])


# ---------------------------------------------------------------- mali tablolar
def quarter_list(start_year: int, end: date | None = None) -> list[int]:
    """start_year'dan bugüne kadar dönem kodları (YYYYMM, MM ∈ 3,6,9,12)."""
    end = end or date.today()
    out = []
    for y in range(start_year, end.year + 1):
        for m in (3, 6, 9, 12):
            period_end = pd.Timestamp(year=y, month=m, day=1) + pd.offsets.MonthEnd(0)
            if period_end.date() < end:
                out.append(y * 100 + m)
    return out


def _to_float(x):
    if x is None:
        return np.nan
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def parse_statement(payload: dict, periods: list[int], code: str, group: str) -> pd.DataFrame:
    """MaliTablo yanıtını uzun formata çevirir: code, period, item, name, value, group."""
    rows = []
    for item in payload.get("value") or []:
        for i, p in enumerate(periods, start=1):
            val = _to_float(item.get(f"value{i}"))
            if np.isnan(val):
                continue
            rows.append({
                "code": code,
                "period": p,
                "item": item.get("itemCode"),
                "name": (item.get("itemDescTr") or "").strip(),
                "value": val,
                "group": group,
            })
    return pd.DataFrame(rows, columns=["code", "period", "item", "name", "value", "group"])


def _has_data(df: pd.DataFrame, group: str) -> set[int]:
    """Toplam varlıkları sıfırdan farklı olan dönemler."""
    if df.empty:
        return set()
    ta = df[(df["item"] == TOTAL_ASSET_CODES[group]) & (df["value"] != 0)]
    return set(ta["period"].unique())


def fetch_statements(fetcher: Fetcher, code: str, periods: list[int],
                     groups: tuple[str, ...] = STATEMENT_GROUPS) -> pd.DataFrame:
    """Verilen dönemlerin mali tablolarını indirir.

    Her 4 dönemlik parça için gruplar sırayla denenir; dönem başına ilk dolu
    sonuç alınır (banka konsolide tablosu yoksa solo tabloya düşer).
    """
    frames = []
    for i in range(0, len(periods), 4):
        chunk = periods[i:i + 4]
        remaining = set(chunk)
        # Kaynak her istekte tam 4 dönem bekler; eksik kalan parça son dönemle doldurulur.
        padded = chunk + [chunk[-1]] * (4 - len(chunk))
        for group in groups:
            if not remaining:
                break
            params = {"companyCode": code, "exchange": "TRY", "financialGroup": group}
            for j, p in enumerate(padded, start=1):
                params[f"year{j}"] = p // 100
                params[f"period{j}"] = p % 100
            try:
                payload = fetcher.get_json(STATEMENT_URL, params)
            except RuntimeError:
                continue
            df = parse_statement(payload, padded, code, group).drop_duplicates(["period", "item"])
            ok = _has_data(df, group) & remaining
            if ok:
                frames.append(df[df["period"].isin(ok)])
                remaining -= ok
    if not frames:
        return pd.DataFrame(columns=["code", "period", "item", "name", "value", "group"])
    return pd.concat(frames, ignore_index=True)
