"""Veri klasörü düzeni ve okuma/yazma.

<data_dir>/
    veri/evren.parquet            BIST 100 listesi, model grubu, sektör
    veri/genis_evren.parquet      BIST Tüm listesi (zamanında evren için)
    veri/uyelik.parquet           çeyreklik zamanında BIST 100 benzeri üyelik
    veri/gunluk/<KOD>.parquet     günlük piyasa verisi
    veri/mali/<KOD>.parquet       mali tablolar (uzun format)
    raporlar/                     tarih damgalı Excel raporları
    gunluk/sinyal_gunlugu.csv     verilen sinyallerin kaydı
    ayarlar/ayarlar.json          isteğe bağlı ayar dosyası
"""

from __future__ import annotations

import os

import pandas as pd

from bist.config import Settings


class Store:
    def __init__(self, settings: Settings):
        self.s = settings
        for sub in ("veri/gunluk", "veri/mali", "raporlar", "gunluk", "ayarlar"):
            os.makedirs(self.s.path(*sub.split("/")), exist_ok=True)

    # yollar
    def daily_path(self, code: str) -> str:
        return self.s.path("veri", "gunluk", f"{code}.parquet")

    def statements_path(self, code: str) -> str:
        return self.s.path("veri", "mali", f"{code}.parquet")

    def universe_path(self) -> str:
        return self.s.path("veri", "evren.parquet")

    def broad_universe_path(self) -> str:
        return self.s.path("veri", "genis_evren.parquet")

    def membership_path(self) -> str:
        return self.s.path("veri", "uyelik.parquet")

    def broad_universe(self) -> pd.DataFrame | None:
        return self._read(self.broad_universe_path())

    def membership(self) -> pd.DataFrame | None:
        return self._read(self.membership_path())

    def save_broad_universe(self, df: pd.DataFrame) -> None:
        df.to_parquet(self.broad_universe_path(), index=False)

    def save_membership(self, df: pd.DataFrame) -> None:
        df.to_parquet(self.membership_path(), index=False)

    # okuma
    @staticmethod
    def _read(path: str) -> pd.DataFrame | None:
        return pd.read_parquet(path) if os.path.exists(path) else None

    def universe(self) -> pd.DataFrame:
        df = self._read(self.universe_path())
        if df is None:
            raise FileNotFoundError("Evren dosyası yok. Önce veri güncellemesini çalıştırın.")
        return df

    def daily(self, code: str) -> pd.DataFrame | None:
        return self._read(self.daily_path(code))

    def statements(self, code: str) -> pd.DataFrame | None:
        return self._read(self.statements_path(code))

    def all_daily(self, codes) -> dict[str, pd.DataFrame]:
        out = {}
        for c in codes:
            df = self.daily(c)
            if df is not None and not df.empty:
                out[c] = df
        return out

    def all_statements(self, codes) -> pd.DataFrame:
        frames = [df for c in codes if (df := self.statements(c)) is not None and not df.empty]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    # yazma
    def save_universe(self, df: pd.DataFrame) -> None:
        df.to_parquet(self.universe_path(), index=False)

    def save_daily(self, code: str, df: pd.DataFrame) -> None:
        df.to_parquet(self.daily_path(code))

    def save_statements(self, code: str, df: pd.DataFrame) -> None:
        df.to_parquet(self.statements_path(code), index=False)
