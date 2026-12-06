"""TCMB politika faizi (bir hafta vadeli repo) kararlarının otomatik alınması.

Kaynak: TCMB'nin herkese açık "1 Hafta Repo" faiz sayfası. Sayfa tablosu okunur ve
programdaki bilinen kararlarla (``bist.rates.POLICY_RATE``) karşılaştırılır: bilinen 2018+
kararların en az %90'ı tarih (±3 gün) ve oran olarak tutmazsa sayfa yapısı değişmiş
sayılır, okunan veri KULLANILMAZ ve raporda uyarı verilir. Tutarsa yeni kararlar
``ayarlar/faiz.csv`` dosyasına eklenir.
"""

from __future__ import annotations

import html
import json
import os
import re
from datetime import datetime

import pandas as pd

URL = ("https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/"
       "Para+Politikasi/Merkez+Bankasi+Faiz+Oranlari/1+Hafta+Repo")
_DATE = re.compile(r"(\d{1,2})[./](\d{1,2})[./](\d{2,4})")
_NUM = re.compile(r"^-?\d{1,3}(?:[.,]\d{1,2})?$")


def parse_rate_table(page: str) -> pd.Series:
    """Sayfadaki tablo satırlarından (tarih → faiz %) serisi."""
    out = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, flags=re.S | re.I):
        cells = [html.unescape(re.sub(r"<[^>]+>", " ", c)).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.S | re.I)]
        cells = [re.sub(r"\s+", " ", c) for c in cells]
        if not cells:
            continue
        m = _DATE.search(cells[0])
        if not m:
            continue
        d, mo, y = (int(x) for x in m.groups())
        y = y + 2000 if y < 100 else y
        nums = [float(c.replace(",", ".")) for c in cells[1:] if _NUM.match(c)]
        nums = [v for v in nums if 0 < v < 100]
        if not nums:
            continue
        try:
            out[pd.Timestamp(year=y, month=mo, day=d)] = nums[-1]  # son sütun: borç verme (politika faizi)
        except ValueError:
            continue
    return pd.Series(out, dtype=float).sort_index()


def validate(parsed: pd.Series, known: pd.Series, since: str = "2018-07-01",
             min_matches: int = 10, min_share: float = 0.9) -> tuple[bool, str]:
    if len(parsed) == 0:
        return False, "sayfada okunabilir faiz satırı yok"
    k = known[(known.index >= since) & (known.index <= parsed.index.max())]
    if len(k) < min_matches:
        return False, f"sayfadaki satırlar bilinen kararlarla karşılaştırılamadı ({len(parsed)} satır)"
    hit = 0
    for d, r in k.items():
        near = parsed[(parsed.index >= d - pd.Timedelta(days=1)) & (parsed.index <= d + pd.Timedelta(days=3))]
        hit += int(((near - r).abs() < 0.01).any())
    share = hit / len(k)
    ok = hit >= min_matches and share >= min_share
    return ok, f"bilinen {len(k)} kararın {hit}'i tuttu (%{share * 100:.0f})"


def new_decisions(parsed: pd.Series, known: pd.Series) -> pd.Series:
    last = known.index.max()
    return parsed[parsed.index > last + pd.Timedelta(days=3)]


def refresh(data_dir: str, fetcher=None, today: pd.Timestamp | None = None) -> dict:
    """Faiz kararlarını alır, doğrular, yenileri ``ayarlar/faiz.csv``'ye ekler. Durum sözlüğü döner."""
    from bist import rates
    from bist.data.http import Fetcher

    today = pd.Timestamp(today or datetime.now()).normalize()
    st = {"son_deneme": str(today.date()), "basarili": False}
    try:
        fetcher = fetcher or Fetcher(pause_sec=0.5, retries=2, timeout=30)
        parsed = parse_rate_table(fetcher.get(URL).text)
        known = rates.rate_table(data_dir)
        ok, msg = validate(parsed, known)
        st["mesaj"] = msg
        if not ok:
            st["hata"] = "TCMB sayfası beklenen biçimde değil: " + msg
            return st
        new = new_decisions(parsed, known)
        if len(new):
            path = os.path.join(data_dir, "ayarlar", "faiz.csv")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            old = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame(columns=["tarih", "faiz"])
            add = pd.DataFrame({"tarih": [d.strftime("%Y-%m-%d") for d in new.index], "faiz": new.to_numpy()})
            pd.concat([old[["tarih", "faiz"]], add]).drop_duplicates("tarih", keep="last").to_csv(path, index=False)
        st.update(basarili=True, son_basarili=str(today.date()), yeni_karar=len(new),
                  son_karar=str(parsed.index.max().date()), son_faiz=float(parsed.iloc[-1]))
    except Exception as exc:  # ağ / biçim hatası çalışmayı durdurmasın
        st["hata"] = f"TCMB sayfasına ulaşılamadı: {exc}"
    return st
