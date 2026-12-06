"""Nakit getirisi için TCMB politika faizi tablosu.

Portföy simülasyonlarında boşta bekleyen nakit, politika faizinin bir oranı
(``Settings.cash_yield_factor``) kadar getiri kazanır. Bu, para piyasası fonu veya
mevduatın vergi ve masraf sonrası getirisine tedbirli bir yaklaşımdır.

Kaynak: TCMB Para Politikası Kurulu karar duyuruları. Haziran 2018 öncesinde TCMB
fiilî fonlamayı politika faizinden değil geç likidite penceresinden yaptığı için
o dönemde yaklaşık ağırlıklı ortalama fonlama maliyeti kullanılmıştır.

Yeni kararlar her gün TCMB'den otomatik alınır ve veri klasöründeki ``ayarlar/faiz.csv``
dosyasına yazılır (``bist/data/tcmb.py``). Dosyaya elle de satır eklenebilir (sütunlar:
``tarih,faiz``). Dosyadaki satırlar bu tablodakilerle birleştirilir; aynı tarihte dosya geçerlidir.
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

# (yürürlük tarihi, yıllık faiz %, not)
POLICY_RATE = [
    ("2016-01-01", 8.00, "yaklaşık ağırlıklı ortalama fonlama maliyeti"),
    ("2017-01-11", 10.00, "yaklaşık AOFM; geç likidite penceresi kullanımı başladı"),
    ("2017-03-16", 11.75, "yaklaşık AOFM"),
    ("2017-04-27", 12.25, "geç likidite penceresi faizi"),
    ("2017-12-14", 12.75, "geç likidite penceresi faizi"),
    ("2018-04-25", 13.50, "geç likidite penceresi faizi"),
    ("2018-05-23", 16.50, "geç likidite penceresi faizi"),
    ("2018-06-01", 16.50, "bir hafta vadeli repo fonlama faizi oldu"),
    ("2018-06-07", 17.75, ""),
    ("2018-09-13", 24.00, ""),
    ("2019-07-25", 19.75, ""),
    ("2019-09-12", 16.50, ""),
    ("2019-10-24", 14.00, ""),
    ("2019-12-12", 12.00, ""),
    ("2020-01-16", 11.25, ""),
    ("2020-02-19", 10.75, ""),
    ("2020-03-17", 9.75, ""),
    ("2020-04-22", 8.75, ""),
    ("2020-05-21", 8.25, ""),
    ("2020-09-24", 10.25, ""),
    ("2020-11-19", 15.00, ""),
    ("2020-12-24", 17.00, ""),
    ("2021-03-18", 19.00, ""),
    ("2021-09-23", 18.00, ""),
    ("2021-10-21", 16.00, ""),
    ("2021-11-18", 15.00, ""),
    ("2021-12-16", 14.00, ""),
    ("2022-08-18", 13.00, ""),
    ("2022-09-22", 12.00, ""),
    ("2022-10-20", 10.50, ""),
    ("2022-11-24", 9.00, ""),
    ("2023-02-23", 8.50, ""),
    ("2023-06-22", 15.00, ""),
    ("2023-07-20", 17.50, ""),
    ("2023-08-24", 25.00, ""),
    ("2023-09-21", 30.00, ""),
    ("2023-10-26", 35.00, ""),
    ("2023-11-23", 40.00, ""),
    ("2023-12-21", 42.50, ""),
    ("2024-01-25", 45.00, ""),
    ("2024-03-21", 50.00, ""),
    ("2024-12-26", 47.50, ""),
    ("2025-01-23", 45.00, ""),
    ("2025-03-06", 42.50, ""),
    ("2025-04-17", 46.00, ""),
    ("2025-07-24", 43.00, ""),
    ("2025-09-11", 40.50, ""),
    ("2025-10-23", 39.50, ""),
    ("2025-12-11", 38.00, ""),
    ("2026-01-22", 37.00, ""),
    ("2026-10-22", 36.00, ""),
]

# PPK toplantı tarihleri (TCMB takvimi; 2026 tamamı ve 2027 ilk yarısı). Yenileri
# ``ayarlar/ppk.csv`` dosyasına ``tarih`` sütunuyla eklenebilir.
PPK_DATES = [
    "2026-01-22", "2026-03-12", "2026-04-22", "2026-06-11", "2026-07-23", "2026-09-10", "2026-10-22", "2026-12-10",
    "2027-01-21", "2027-03-18", "2027-04-22", "2027-06-10",
]

STALE_DAYS = 75  # PPK yılda 8 kez toplanır; son kayıttan bu kadar gün sonra uyarı verilir


def rate_table(data_dir: str | None = None) -> pd.Series:
    """Yürürlük tarihi → yıllık faiz (%) serisi; varsa ``ayarlar/faiz.csv`` ile birleştirilir."""
    t = pd.Series({pd.Timestamp(d): r for d, r, _ in POLICY_RATE}, dtype=float)
    path = os.path.join(data_dir, "ayarlar", "faiz.csv") if data_dir else None
    if path and os.path.exists(path):
        extra = pd.read_csv(path)
        extra = pd.Series(extra["faiz"].astype(float).to_numpy(), index=pd.to_datetime(extra["tarih"]))
        t = pd.concat([t[~t.index.isin(extra.index)], extra])
    return t.sort_index()


def policy_rate(index: pd.DatetimeIndex, data_dir: str | None = None) -> pd.Series:
    """Her gün için geçerli yıllık politika faizi (ondalık, ör. 0.36)."""
    t = rate_table(data_dir)
    pos = np.searchsorted(t.index.to_numpy(), pd.DatetimeIndex(index).to_numpy(), side="right") - 1
    vals = np.where(pos >= 0, t.to_numpy()[np.clip(pos, 0, None)], np.nan) / 100
    return pd.Series(vals, index=index, name="politika_faizi")


def stale_warning(last_date: pd.Timestamp, data_dir: str | None = None) -> str | None:
    t = rate_table(data_dir)
    gap = (pd.Timestamp(last_date) - t.index.max()).days
    if gap > STALE_DAYS:
        return (f"Faiz tablosunun son kaydı {t.index.max().date()} ({gap} gün önce). Sonraki PPK kararlarını "
                "ayarlar/faiz.csv dosyasına ekleyin; aksi halde son faiz geçerli sayılır.")
    return None


def ppk_dates(data_dir: str | None = None) -> pd.DatetimeIndex:
    d = pd.DatetimeIndex(pd.to_datetime(PPK_DATES))
    path = os.path.join(data_dir, "ayarlar", "ppk.csv") if data_dir else None
    if path and os.path.exists(path):
        d = d.union(pd.DatetimeIndex(pd.to_datetime(pd.read_csv(path)["tarih"])))
    return d.sort_values()


def next_ppk(today: pd.Timestamp, data_dir: str | None = None) -> pd.Timestamp | None:
    d = ppk_dates(data_dir)
    d = d[d >= pd.Timestamp(today).normalize()]
    return d[0] if len(d) else None


def confirmed_date(data_dir: str | None) -> pd.Timestamp | None:
    """Faiz tablosunun TCMB'den en son başarıyla teyit edildiği gün (otomatik durum kaydından)."""
    if not data_dir:
        return None
    from bist.data import status
    d = status.load(data_dir).get("faiz", {}).get("son_basarili")
    return pd.Timestamp(d) if d else None


def rate_warning(today: pd.Timestamp, last_data: pd.Timestamp, data_dir: str | None = None) -> str | None:
    conf = confirmed_date(data_dir)
    w = ppk_warning(today, data_dir, conf)
    if w or (conf is not None and (pd.Timestamp(today) - conf).days <= 10):
        return w
    return stale_warning(last_data, data_dir)


def ppk_warning(today: pd.Timestamp, data_dir: str | None = None,
                confirmed: pd.Timestamp | None = None) -> str | None:
    """Son PPK toplantısının kararı faiz tablosunda yoksa uyarı.

    ``confirmed``: faiz tablosunun TCMB'den en son otomatik teyit edildiği gün. Toplantıdan sonra
    teyit edilmişse (faiz değişmemiş olsa bile) tablo günceldir. Teyit yoksa toplantının ertesi
    günü karar tabloda aranır. Takvim listesi biterse ve otomatik teyit de yoksa uyarı verilir.
    """
    today = pd.Timestamp(today).normalize()
    dates = ppk_dates(data_dir)
    past = dates[dates < today]  # karar 14:00'te açıklanır; ertesi gün beklenir
    last_entry = rate_table(data_dir).index.max()
    conf = pd.Timestamp(confirmed).normalize() if confirmed is not None else None
    if len(past) and past[-1] > last_entry and not (conf is not None and conf > past[-1]):
        return (f"{past[-1].date()} PPK kararı faiz tablosuna işlenemedi (son kayıt {last_entry.date()}; TCMB'den "
                f"otomatik alma başarısız). Nakit getirisi son bilinen faizle hesaplanıyor; program her gün "
                f"yeniden deniyor.")
    recent_conf = conf is not None and (today - conf).days <= 10
    if len(dates) and today > dates[-1] + pd.Timedelta(days=30) and not recent_conf:
        return (f"PPK takvimi {dates[-1].date()} tarihinde bitiyor ve faiz TCMB'den otomatik teyit edilemiyor; "
                "faiz kararları kaçırılabilir.")
    return None


def cash_growth(dates: pd.DatetimeIndex, annual: pd.Series, factor: float) -> np.ndarray:
    """Ardışık işlem günleri arasında nakdin büyüme çarpanı (ilk gün 1).

    Politika faizi basit (bir hafta vadeli repo) faizdir; para piyasası getirisi her gün
    yeniden yatırıldığı için günlük bileşik işletilir: (1 + r/365)^gün. Yüzde 50 faizde bu
    yıllık yaklaşık 1,65 kat eder (basit faizin yıllık bileşik sayılması 1,50 verirdi).
    t-1 günündeki faiz t gününe kadar geçerlidir.
    """
    dates = pd.DatetimeIndex(dates)
    r = annual.reindex(dates).ffill().fillna(0).to_numpy() * factor
    days = np.r_[0, np.diff(dates.to_numpy()).astype("timedelta64[D]").astype(float)]
    prev = np.r_[0, r[:-1]]
    return (1 + prev / 365) ** days
