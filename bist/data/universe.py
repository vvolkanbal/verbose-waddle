"""Hisse evreni: BIST 100 bileşenleri, model grupları ve sektörler.

Kaynaklar
- Borsa İstanbul endeks bileşen dosyası (resmî, günlük güncellenir).
- İş Yatırım "Temel Değerler ve Oranlar" sayfası (sektör adları).
"""

from __future__ import annotations

import html
import io
import re

import pandas as pd

from bist.data.http import Fetcher

BIST_INDEX_CSV = "https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv"
ISY_SUMMARY_PAGE = (
    "https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/Temel-Degerler-Ve-Oranlar.aspx"
)

# Değerleme modeli grupları. Sıra önemlidir: ilk eşleşen grup kullanılır.
GROUP_INDEXES = [
    ("finans", ("XBANK", "XSGRT")),  # bankalar ve sigortalar: F/K, PD/DD
    ("holding_gyo", ("XHOLD", "XGMYO")),  # holdingler ve GYO'lar: PD/DD ağırlıklı
]
DEFAULT_GROUP = "sanayi"  # diğerleri: F/K, PD/DD, FD/FAVÖK, FD/Satış


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "cp1254", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def parse_index_csv(raw: bytes | str) -> pd.DataFrame:
    """Borsa İstanbul bileşen dosyasını ayrıştırır: code, name, index, date."""
    text = raw if isinstance(raw, str) else _decode(raw)
    lines = text.splitlines()
    # 1. satır Türkçe, 2. satır İngilizce başlık
    body = "\n".join(lines[2:])
    df = pd.read_csv(io.StringIO(body), sep=";", header=None, dtype=str)
    df = df.iloc[:, :6]
    df.columns = ["code", "name", "index", "index_name", "index_name_en", "date"]
    df["code"] = df["code"].str.strip().str.replace(r"\.E$", "", regex=True)
    df["index"] = df["index"].str.strip()
    df["name"] = df["name"].str.strip()
    return df[["code", "name", "index", "date"]]


def fetch_index_members(fetcher: Fetcher) -> pd.DataFrame:
    return parse_index_csv(fetcher.get(BIST_INDEX_CSV).content)


def parse_sector_table(page_html: str) -> pd.DataFrame:
    """İş Yatırım özet tablosundan kod, ad ve sektör çıkarır."""
    m = re.search(r'<table[^>]*id="summaryBasicData".*?</table>', page_html, re.S)
    if not m:
        return pd.DataFrame(columns=["code", "company", "sector"])
    rows = re.findall(r"<tr>(.*?)</tr>", m.group(0), re.S)
    out = []
    for row in rows:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) < 3:
            continue
        clean = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in cells]
        out.append({"code": clean[0], "company": clean[1], "sector": clean[2]})
    return pd.DataFrame(out)


def fetch_sectors(fetcher: Fetcher) -> pd.DataFrame:
    return parse_sector_table(fetcher.get(ISY_SUMMARY_PAGE).text)


def build_universe(members: pd.DataFrame, sectors: pd.DataFrame | None = None,
                   index_code: str = "XU100") -> pd.DataFrame:
    """Seçilen endeksin bileşenlerini model grubu ve sektörle birlikte döndürür."""
    base = members[members["index"] == index_code][["code", "name"]].drop_duplicates("code")
    groups = {}
    for group, idx_list in reversed(GROUP_INDEXES):  # önceliği yüksek olan en son yazar
        for code in members.loc[members["index"].isin(idx_list), "code"]:
            groups[code] = group
    base["group"] = base["code"].map(groups).fillna(DEFAULT_GROUP)
    if sectors is not None and not sectors.empty:
        base = base.merge(sectors[["code", "company", "sector"]], on="code", how="left")
    else:
        base["company"] = base["name"]
        base["sector"] = None
    base["company"] = base["company"].fillna(base["name"])
    base["sector"] = base["sector"].fillna("Bilinmiyor")
    return base.sort_values("code").reset_index(drop=True)
