"""Program ayarları.

Tüm eşikler, ağırlıklar ve maliyetler burada tanımlıdır. Veri klasöründeki
``ayarlar/ayarlar.json`` dosyası varsa buradaki varsayılanların üzerine yazar.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields, replace


@dataclass
class Settings:
    # --- Depolama ---
    data_dir: str = "BIST_Analiz"  # Colab'da: /content/drive/MyDrive/BIST_Analiz

    # --- Veri indirme ---
    fin_start_year: int = 2014  # mali tabloların indirileceği ilk yıl
    price_start: str = "2014-01-01"  # günlük verinin başlangıcı
    request_pause_sec: float = 0.25  # kaynak siteyi yormamak için istekler arası bekleme

    # --- Bilanço açıklanma gecikmeleri (gün, dönem sonundan itibaren) ---
    # Gerçek açıklanma tarihi kaynakta yok; geleceğe bakmamak için tedbirli varsayım.
    lag_q1_q3: int = 60
    lag_q2: int = 75
    lag_annual: int = 130
    # Bu yıldan itibaren yıllık satırlar yeniden düzenlenmiş (TMS 29) rakamlar; atılır ve TTM ara
    # dönemden yıllıklandırılır. 0 = kapalı (eski davranış).
    restated_annual_from: int = 2022
    # Geliştirme boyunca denenen toplam yapılandırma sayısı (düzeltilmiş Sharpe için); 0 = yalnız ızgara
    trials_tried: int = 0

    # --- Temel analiz ---
    weight_sector: float = 0.6  # grup içi göreli ucuzluğun ağırlığı
    weight_history: float = 0.4  # hissenin kendi geçmişine göre ucuzluğun ağırlığı
    history_window_days: int = 756  # ~3 yıl
    min_value_score: float = 60.0  # "ucuz" sayılmak için asgari ucuzluk skoru (0-100)
    min_quality_score: float = 50.0  # asgari kalite skoru (0-100)
    require_positive_earnings: bool = True

    # --- Evren ---
    # "zamaninda": backtest her çeyrek o tarihteki likiditeye göre tahmin edilen BIST 100
    # benzeri listeyle yapılır (hayatta kalma yanlılığını azaltır; ~575 hissenin günlük
    # verisi indirilir). "guncel": yalnız bugünkü BIST 100 listesi.
    universe_mode: str = "zamaninda"
    pit_size: int = 100
    pit_lookback_days: int = 126
    pit_liquidity_pool: int = 200  # bu kadar likit hisse arasından piyasa değeri en büyük pit_size hisse
    pit_min_history_days: int = 250

    # --- Teknik analiz ---
    strategies: tuple = ("trend_donusu", "kirilim", "geri_cekilme")
    regime_filter: bool = True  # XU100 200 günlük ortalamanın altındaysa sinyal yok
    stop_atr: float = 2.0
    trail_atr: float = 3.0
    target_atr: float = 4.0  # 0 = hedef yok
    max_hold_days: int = 40  # ~8 hafta

    # --- Maliyetler (tek yön) ---
    commission: float = 0.0015
    slippage: float = 0.001
    dividend_tax: float = 0.15  # bireysel yatırımcı temettü stopajı (Aralık 2024'ten beri %15)
    max_adv_frac: float = 0.05  # pozisyon en fazla 20 günlük medyan işlem hacminin bu oranı
    impact_k: float = 1.0  # piyasa etkisi = impact_k × günlük oynaklık × √(emir / günlük hacim); 0 = kapalı

    # --- Portföy ---
    capital: float = 100_000.0
    risk_per_trade: float = 0.01
    max_positions: int = 8
    max_weight: float = 0.20
    max_per_group: int = 3
    cash_yield: bool = True  # boştaki nakit politika faizine bağlı getiri kazanır
    cash_yield_factor: float = 0.85  # politika faizinin bu oranı (vergi/masraf sonrası tedbirli varsayım)

    # --- Backtest ---
    backtest_start: str = "2016-01-01"
    oos_start: str = "2023-01-01"  # örneklem dışı dönemin başlangıcı

    # --- Kâğıt üzerinde takip (ileriye dönük test) ---
    paper_variants: tuple = ("kirilim", "kirilim_hedefsiz", "ucuz_rejim", "kirilim_kalite", "ucuz_trend")  # bkz. bist/paper.py VARIANTS
    paper_min_trades: int = 20  # bu sayıdan az kapanan işlemle değerlendirme yapılmaz
    paper_go_trades: int = 30  # gerçek paraya geçişi düşünmek için asgari işlem
    paper_go_profit_factor: float = 1.2

    extra: dict = field(default_factory=dict)

    # Yardımcılar
    def path(self, *parts: str) -> str:
        return os.path.join(self.data_dir, *parts)

    def with_overrides(self, **kwargs) -> "Settings":
        return replace(self, **kwargs)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["strategies"] = list(self.strategies)
        d["paper_variants"] = list(self.paper_variants)
        return d


def load_settings(data_dir: str | None = None, **overrides) -> Settings:
    """Varsayılanları, varsa ``ayarlar/ayarlar.json`` ile ve sonra ``overrides`` ile birleştirir."""
    s = Settings()
    if data_dir:
        s = replace(s, data_dir=data_dir)
    cfg_file = s.path("ayarlar", "ayarlar.json")
    if os.path.exists(cfg_file):
        with open(cfg_file, encoding="utf-8") as fh:
            stored = json.load(fh)
        valid = {f.name for f in fields(Settings)}
        stored = {k: v for k, v in stored.items() if k in valid and k != "data_dir"}
        for k in ("strategies", "paper_variants"):
            if k in stored:
                stored[k] = tuple(stored[k])
        s = replace(s, **stored)
    for k in ("strategies", "paper_variants"):
        if k in overrides:
            overrides[k] = tuple(overrides[k])
    return replace(s, **overrides)


def save_settings(s: Settings) -> str:
    os.makedirs(s.path("ayarlar"), exist_ok=True)
    out = s.path("ayarlar", "ayarlar.json")
    d = s.to_dict()
    d.pop("data_dir", None)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)
    return out
