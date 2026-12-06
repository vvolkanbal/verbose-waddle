"""Kullanıcıdan bağımsız otomatik güncellemeler ve veri güncelliği denetimi.

Her günlük çalışmada:
- Fiyat verisi beklenen işlem gününden geride ise bir süre beklenip yeniden indirilir.
- Politika faizi kararları TCMB'den alınır (``bist/data/tcmb.py``).
- Holding iştirak payları haftada bir ortaklık yapısından doğrulanır/güncellenir.
- Borsadan çıkan hisseler BIST Tüm listesinden otomatik saptanır (``bist/data/update.py``).
Durumlar ``ayarlar/otomatik_durum.json``'a yazılır; rapor "Veri güncelliği" tablosunu buradan kurar.
Güncel olmayan bir veri hesaplamaya girerse rapor uyarı verir.
"""

from __future__ import annotations

import time

import pandas as pd

from bist.data import status

# Borsa İstanbul'un sabit tarihli tam gün tatilleri (dinî bayramlar her yıl değişir; onlarda
# bekleme/yeniden deneme boşa gider ama zarar vermez, uyarıda "tatil olabilir" denir)
FIXED_HOLIDAYS = {(1, 1), (4, 23), (5, 1), (5, 19), (7, 15), (8, 30), (10, 29)}


def expected_session(now: pd.Timestamp) -> pd.Timestamp:
    """Şu an itibarıyla kapanışı yayımlanmış olması gereken son işlem günü (TR saati)."""
    now = pd.Timestamp(now)
    d = now.normalize()
    if now.hour < 19:  # gün sonu verisi akşam yayımlanır
        d -= pd.Timedelta(days=1)
    while d.weekday() >= 5 or (d.month, d.day) in FIXED_HOLIDAYS:
        d -= pd.Timedelta(days=1)
    return d


def market_last_date(s) -> pd.Timestamp | None:
    from bist.data.store import Store
    st = Store(s)
    last = None
    for c in st.universe()["code"].head(30):
        d = st.daily(c)
        if d is not None and len(d):
            last = d.index.max() if last is None else max(last, d.index.max())
    return last


def ensure_fresh_prices(s, now: pd.Timestamp, log=print, wait_sec: int = 600, tries: int = 2,
                        sleep=time.sleep) -> dict:
    """Piyasa verisi beklenen günden geride ise bekleyip yalnız fiyatları yeniden günceller."""
    from bist.data.update import update_all
    exp = expected_session(now)
    last = market_last_date(s)
    st = {"beklenen": str(exp.date()), "son": str(last.date()) if last is not None else None, "deneme": 0}
    while last is not None and last < exp and st["deneme"] < tries:
        st["deneme"] += 1
        log(f"Fiyat verisi {last.date()} tarihli, beklenen {exp.date()}; {wait_sec // 60} dk sonra yeniden denenecek "
            f"({st['deneme']}/{tries}).")
        sleep(wait_sec)
        update_all(s, statements=False, log=log)
        last = market_last_date(s)
        st["son"] = str(last.date()) if last is not None else None
    st["guncel"] = last is not None and last >= exp
    return st


def refresh_external(s, now: pd.Timestamp, log=print, stake_every_days: int = 7) -> list[str]:
    """Faiz ve holding paylarını otomatik günceller; rapora yazılacak değişiklik notlarını döndürür."""
    from bist import extras
    from bist.data import tcmb

    today = pd.Timestamp(now).normalize()
    notes = []
    st = tcmb.refresh(s.data_dir, today=today)
    prev = status.load(s.data_dir).get("faiz", {})
    if not st.get("basarili") and prev.get("son_basarili"):
        st["son_basarili"] = prev["son_basarili"]
    status.save(s.data_dir, "faiz", st)
    if st.get("yeni_karar"):
        notes.append(f"TCMB'den {st['yeni_karar']} yeni faiz kararı alındı (son: {st['son_karar']}, %{st['son_faiz']:g}).")
    log("Faiz: " + ("TCMB'den teyit edildi" if st.get("basarili") else st.get("hata", "alınamadı")))

    prev = status.load(s.data_dir).get("holding_paylari", {})
    last_ok = prev.get("son_basarili")
    if not last_ok or (today - pd.Timestamp(last_ok)).days >= stake_every_days:
        hs = extras.refresh_stakes(s.data_dir, today=today)
        if not hs.get("basarili") and last_ok:
            hs["son_basarili"] = last_ok
        status.save(s.data_dir, "holding_paylari", hs)
        if hs.get("degisen"):
            notes.append("Holding payları otomatik güncellendi: " + "; ".join(hs["degisen"]) + ".")
        log(f"Holding payları: {hs.get('dogrulanan', 0)} doğrulandı, {len(hs.get('degisen', []))} değişti.")
    return notes


def warnings(s, now: pd.Timestamp) -> list[str]:
    """Otomatik güncellemesi uzun süredir başarısız olan kaynaklar için uyarılar."""
    today = pd.Timestamp(now).normalize()
    out = []
    d = status.load(s.data_dir)
    hs = d.get("holding_paylari", {})
    if hs and not hs.get("basarili"):
        ok = hs.get("son_basarili")
        if not ok or (today - pd.Timestamp(ok)).days > 21:
            out.append(f"Holding payları {('en son ' + ok) if ok else 'hiç'} doğrulanabildi; holding iskontosu eski "
                       "paylarla hesaplanıyor (program her gün yeniden deniyor).")
    f = d.get("faiz", {})
    if f and not f.get("basarili") and "biçim" in f.get("hata", ""):
        out.append(f["hata"] + " Faiz kararları otomatik alınamıyor; program güncellenmeli.")
    return out


def freshness_table(ctx, info: dict | None, price: dict | None) -> pd.DataFrame:
    """Rapor için kaynak bazında güncellik tablosu."""
    from bist import rates
    from bist.data import membership

    s = ctx.settings
    d = status.load(s.data_dir)
    rows = []
    last = ctx.last_date.date()
    if price:
        p_ok = "güncel" if price.get("guncel") else f"ESKİ (beklenen {price['beklenen']}; {price['deneme']} kez yeniden denendi)"
    else:
        p_ok = "denetlenmedi (güncelleme kapalı)"
    stale = (info or {}).get("stale", {})
    rows.append({"veri": "Fiyatlar", "son": str(last), "durum": p_ok + (f"; {len(stale)} hissede eski veri" if stale else "")})
    stm = ctx.fundamentals
    if stm is not None and len(stm):
        per = pd.Series(stm.index.get_level_values("period")).groupby(stm.index.get_level_values("code")).max()
        cur = per[per.index.isin(ctx.current_codes)]
        top = int(cur.max()) if len(cur) else None
        lag = int((cur < top).sum()) if top else 0
        rows.append({"veri": "Mali tablolar", "son": f"{top // 100}/{top % 100}" if top else "-",
                     "durum": "her gün yeniden denenir" + (f"; {lag} hissede son dönem henüz yok" if lag else "")})
    f = d.get("faiz", {})
    rows.append({"veri": "Politika faizi", "son": str(rates.rate_table(s.data_dir).index.max().date()),
                 "durum": (f"TCMB'den teyit {f['son_basarili']}" if f.get("son_basarili") else "otomatik teyit yok")
                 + ("" if f.get("basarili", True) else f" — son deneme başarısız: {f.get('hata', '')}")})
    h = d.get("holding_paylari", {})
    rows.append({"veri": "Holding payları", "son": h.get("son_basarili", "-"),
                 "durum": (f"{h.get('dogrulanan', 0)} pay doğrulandı" if h else "henüz denetlenmedi")
                 + (f"; dolaylı, otomatik doğrulanamayan: {', '.join(h['dogrulanamayan'])}" if h.get("dogrulanamayan") else "")})
    xc = getattr(ctx, "crosscheck", None)
    rows.append({"veri": "İkinci kaynak (Yahoo)",
                 "son": str(pd.Timestamp(xc["tarih"].max()).date()) if xc is not None and len(xc) else "-",
                 "durum": (f"{int((xc['fark_gun'] == 0).sum())}/{len(xc)} hisse uyumlu" if xc is not None and len(xc)
                           else "yapılmadı")})
    dl = membership.delisted_frame(s.data_dir)
    rows.append({"veri": "Borsadan çıkanlar", "son": "-",
                 "durum": f"{int((~dl['auto']).sum())} yerleşik + {int(dl['auto'].sum())} otomatik saptanan"})
    return pd.DataFrame(rows)
