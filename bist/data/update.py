"""Veri güncelleme: evren, günlük veri ve mali tablolar (artımlı)."""

from __future__ import annotations

import time
from datetime import date, timedelta

import pandas as pd

from bist.config import Settings
from bist.data import isyatirim, membership, universe
from bist.data.http import Fetcher
from bist.data.store import Store


def update_universe(store: Store, fetcher: Fetcher, log=print, data_dir: str | None = None) -> pd.DataFrame:
    members = universe.fetch_index_members(fetcher)
    try:
        sectors = universe.fetch_sectors(fetcher)
    except RuntimeError as exc:
        log(f"  Uyarı: sektör listesi alınamadı ({exc}); sektörler 'Bilinmiyor' olarak kalacak.")
        sectors = None
    uni = universe.build_universe(members, sectors)
    if len(uni) < 90:
        raise RuntimeError(f"BIST 100 listesi eksik geldi ({len(uni)} hisse).")
    store.save_universe(uni)
    broad = universe.build_universe(members, sectors, index_code="XUTUM")
    if len(broad) >= 300:
        prev = store.broad_universe()
        if data_dir and prev is not None:
            last = {}
            for c in set(prev["code"]) - set(broad["code"]):
                d = store.daily(c)
                last[c] = d.index.max() if d is not None and len(d) else None
            added = membership.detect_delisted(prev, broad, last, data_dir, pd.Timestamp.today().normalize())
            if added:
                log(f"  BIST Tüm listesinden çıkan hisseler (borsadan çıkış olarak kaydedildi): {', '.join(added)}")
                from bist.data import status
                status.save(data_dir, "borsadan_cikis", {"tarih": str(pd.Timestamp.today().date()), "eklenen": added})
            broad = pd.concat([broad, prev[prev["code"].isin(added)]], ignore_index=True)  # geçmiş için tutulur
        store.save_broad_universe(broad)
    else:
        log(f"  Uyarı: BIST Tüm listesi eksik geldi ({len(broad)} hisse); geniş evren güncellenmedi.")
    return uni


def adjustment_changed(old: pd.DataFrame, new: pd.DataFrame, tol: float = 1e-3) -> bool:
    """Örtüşen günlerde düzeltilmiş kapanış değişmişse True (düzeltme katsayısı değişmiş)."""
    # eski verinin son günü gün içi (kesinleşmemiş) olabilir; karşılaştırmaya alınmaz
    common = old.index[old.index < old.index.max()].intersection(new.index)
    if len(common) == 0 or "close" not in old or "close" not in new:
        return len(common) == 0  # örtüşme yoksa güvenli taraf: yeniden indir
    a, b = old.loc[common, "close"].astype(float), new.loc[common, "close"].astype(float)
    ok = (a > 0) & (b > 0)
    if not ok.any():
        return False
    diff = (b[ok] - a[ok]).abs()
    # 4 ondalık yuvarlama nedeniyle çok düşük fiyatlarda küçük mutlak farklar normaldir
    return bool(((diff > tol * a[ok]) & (diff > 2e-4)).any())


def update_daily(store: Store, fetcher: Fetcher, code: str, settings: Settings, full: bool = False) -> int:
    """Günlük veriyi günceller; eklenen satır sayısını döndürür. full=True: tüm geçmiş yeniden indirilir."""
    old = None if full else store.daily(code)
    if old is not None and not old.empty:
        start = old.index.max() - timedelta(days=10)
    else:
        start = pd.Timestamp(settings.price_start)
    new = isyatirim.fetch_daily(fetcher, code, start)
    if new.empty:
        return 0
    if old is not None and not old.empty and adjustment_changed(old, new):
        # Arada temettü/bedelsiz/bölünme olmuş: kaynak tüm geçmişi yeni duruma göre düzeltir.
        # Eski satırlarla birleştirmek sahte fiyat sıçraması yaratır; tüm geçmiş yeniden indirilir.
        full = isyatirim.fetch_daily(fetcher, code, pd.Timestamp(settings.price_start))
        if not full.empty:
            old, new = None, full
    if old is not None and not old.empty:
        merged = pd.concat([old[old.index < new.index.min()], new])
    else:
        merged = new
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    store.save_daily(code, merged)
    return len(merged) - (0 if old is None else len(old))


def _periods_to_fetch(old: pd.DataFrame | None, all_periods: list[int]) -> list[int]:
    if old is None or old.empty:
        return all_periods
    have = set(old["period"].unique())
    recent_cut = all_periods[-6:]  # son 1,5 yılda eksik dönemler her seferinde yeniden denenir
    missing = [p for p in all_periods if p not in have]
    # Eski ve hiç verisi olmayan dönemler (şirket o tarihte yokmuş) tekrar denenmez.
    first = min(have)
    return [p for p in missing if p > first or p in recent_cut]


def update_statements(store: Store, fetcher: Fetcher, code: str, settings: Settings) -> int:
    old = store.statements(code)
    periods = isyatirim.quarter_list(settings.fin_start_year)
    todo = _periods_to_fetch(old, periods)
    if not todo:
        return 0
    groups = list(isyatirim.STATEMENT_GROUPS)
    if old is not None and not old.empty:
        preferred = old.sort_values("period")["group"].iloc[-1]
        groups.remove(preferred)
        groups.insert(0, preferred)
    new = isyatirim.fetch_statements(fetcher, code, todo, tuple(groups))
    if new.empty:
        return 0
    merged = new if old is None else pd.concat([old, new], ignore_index=True)
    merged = merged.drop_duplicates(["period", "item"], keep="last")
    store.save_statements(code, merged)
    return new["period"].nunique()


def update_all(settings: Settings, statements: bool = True, codes: list[str] | None = None,
               log=print) -> dict:
    """Evreni, günlük veriyi ve (isteğe bağlı) mali tabloları günceller."""
    store = Store(settings)
    fetcher = Fetcher(pause_sec=settings.request_pause_sec)
    t0 = time.time()
    log("Evren güncelleniyor (Borsa İstanbul bileşen listesi)...")
    uni = update_universe(store, fetcher, log, settings.data_dir)
    errors: dict[str, str] = {}
    explicit = codes is not None
    codes = codes or uni["code"].tolist()
    broad = store.broad_universe()
    dl = membership.delisted_frame(settings.data_dir)
    delisted = set(dl.loc[~dl["auto"], "code"])  # yalnız yerleşik listedekiler donuk; otomatik saptananlar izlenir
    if broad is not None:
        broad = pd.concat([broad, dl[["code", "name", "group", "company", "sector"]]],
                          ignore_index=True).drop_duplicates("code")
    if not explicit and settings.universe_mode == "zamaninda" and broad is not None:
        extra = sorted(set(broad["code"]) - set(codes))
        log(f"  Zamanında evren: {len(extra)} ek hissenin günlük verisi güncelleniyor (ilk seferde uzun sürer)...")
        for i, code in enumerate(extra, start=1):
            if code in delisted and store.daily(code) is not None:
                continue  # borsadan çıkmış: veri değişmez
            try:
                update_daily(store, fetcher, code, settings)
            except Exception as exc:
                errors[code] = str(exc)
            if i % 50 == 0 or i == len(extra):
                log(f"  {i}/{len(extra)} ek hisse ({time.time() - t0:.0f} sn)")
        daily_all = store.all_daily(sorted(set(broad["code"]) | set(codes)))
        mem = membership.estimate_membership(daily_all, uni["code"].tolist(), settings.backtest_start,
                                             settings.pit_size, settings.pit_lookback_days,
                                             settings.pit_min_history_days, settings.pit_liquidity_pool)
        store.save_membership(mem)
        ov = membership.overlap_report(daily_all, uni["code"].tolist(), settings.pit_size,
                                       settings.pit_lookback_days, settings.pit_min_history_days,
                                       settings.pit_liquidity_pool)
        log(f"  Üyelik tahmini: {mem['date'].nunique()} çeyrek, toplam {mem['code'].nunique()} farklı hisse. "
            f"Yöntemin bugünkü resmî listeyle örtüşmesi: {ov.get('ortusen')}/{ov.get('resmi')}.")
        codes = sorted(set(codes) | set(mem["code"]))
    log(f"  {len(codes)} hisse. Günlük veri ve mali tablolar güncelleniyor...")
    for i, code in enumerate(codes, start=1):
        try:
            frozen = code in delisted
            if not (frozen and store.daily(code) is not None):
                update_daily(store, fetcher, code, settings)
            if statements and not (frozen and store.statements(code) is not None):
                update_statements(store, fetcher, code, settings)
        except Exception as exc:  # tek hisse hatası tüm güncellemeyi durdurmasın
            errors[code] = str(exc)
        if i % 10 == 0 or i == len(codes):
            log(f"  {i}/{len(codes)} tamam ({time.time() - t0:.0f} sn)")
    stale = refresh_stale(store, fetcher, codes, settings, errors, delisted, log)
    if errors:
        log(f"  {len(errors)} hissede hata: " + ", ".join(sorted(errors)))
    return {"universe": uni, "errors": errors, "stale": stale, "seconds": time.time() - t0}


def refresh_stale(store: Store, fetcher: Fetcher, codes: list[str], settings: Settings, errors: dict,
                  frozen: set, log=print) -> dict:
    """Piyasanın son gününden geride kalan hisseleri tüm geçmişiyle yeniden indirir.

    Hâlâ geride kalanları {kod: son tarih} olarak döndürür (işlem durdurma, kaynak hatası vb.).
    """
    last = {}
    for c in codes:
        d = store.daily(c)
        if d is not None and len(d):
            last[c] = d.index.max()
    if not last:
        return {}
    market = max(last.values())
    # yalnız yakın zamanda geride kalanlar: yıllar önce işlem görmeyi bırakmışlar her gün yeniden indirilmez
    behind = [c for c, d in last.items() if market - pd.Timedelta(days=30) <= d < market and c not in frozen]
    behind += [c for c in codes if c not in last and c not in frozen]
    if not behind:
        return {}
    log(f"  {len(behind)} hissenin verisi {market.date()} tarihinden geride; yeniden indiriliyor...")
    still = {}
    for c in behind:
        try:
            update_daily(store, fetcher, c, settings, full=True)
            errors.pop(c, None)
        except Exception as exc:
            errors[c] = str(exc)
        d = store.daily(c)
        ld = d.index.max() if d is not None and len(d) else None
        if ld is None or ld < market:
            still[c] = None if ld is None else str(ld.date())
    return still
