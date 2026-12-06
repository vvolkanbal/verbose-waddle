"""Günlük otomatik çalıştırma: veriyi günceller, taramayı ve kâğıt takibi yapar,
okunabilir bir ``RAPOR.md`` ve Excel raporları üretir.

Komut satırı:  ``python -m bist.otomatik --veri BIST_Analiz --cikti rapor``

GitHub Actions iş akışı (``.github/workflows/gunluk.yml``) bunu her işlem günü
sabahı çalıştırır; sonuçlar depodaki ``otomatik-rapor`` dalına yazılır.
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

TR = timezone(timedelta(hours=3))


def md_table(df: pd.DataFrame, digits: int = 2, max_rows: int = 50) -> str:
    """Bağımlılıksız Markdown tablo."""
    if df is None or len(df) == 0:
        return "_Yok._"
    df = df.head(max_rows)

    def fmt(v):
        if isinstance(v, (float, np.floating)):
            if np.isnan(v):
                return ""
            return f"{v:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")
        if isinstance(v, pd.Timestamp):
            return str(v.date())
        return str(v).replace("|", "/")

    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(out)


CODE_BRANCH = "ccr-9f8e3eb9-tu6tz4"


def report_links(repo_url: str) -> list[str]:
    r, b = repo_url.rstrip("/"), CODE_BRANCH
    return [
        f"Geçmiş günlerin raporları: [gecmis/]({r}/tree/otomatik-rapor/gecmis) · "
        f"Excel raporları: [raporlar/]({r}/tree/otomatik-rapor/raporlar)",
        f"Grafikler: [kâğıt portföyler]({r}/blob/otomatik-rapor/grafikler/kagit.png) · "
        f"[backtest]({r}/blob/otomatik-rapor/grafikler/backtest.png)",
        f"Kâğıt takip kayıtları: [durum/gunluk]({r}/tree/otomatik-rapor/durum/gunluk) · otomatik güncelleme "
        f"durumu: [otomatik_durum.json]({r}/blob/otomatik-rapor/durum/ayarlar/otomatik_durum.json)",
        f"Raporların zaman kaydı: [otomatik-rapor geçmişi]({r}/commits/otomatik-rapor)",
        f"Sürüm notları ve seviyeler: [CHANGELOG.md]({r}/blob/{b}/CHANGELOG.md) · "
        f"program geçmişi: [kod dalı]({r}/commits/{b})",
        f"Çalışmalar / elle çalıştırma: [Actions → Günlük tarama]({r}/actions/workflows/gunluk.yml)",
        f"Kullanım kılavuzu: [README]({r}/blob/{b}/README.md)",
    ]


def health_line(ctx, update_info: dict | None, today: pd.Timestamp | None = None) -> str:
    """Rapor başındaki tek satırlık sağlık özeti."""
    from bist import rates

    today = (today or pd.Timestamp(datetime.now(TR).date())).normalize()
    last = ctx.last_date.normalize()
    age = int(np.busday_count(last.date(), today.date()))  # son veriden bu yana iş günü
    errors = len((update_info or {}).get("errors", {}))
    n_warn = len(ctx.warnings) + (1 if errors else 0)
    rate_last = rates.rate_table(ctx.settings.data_dir).index.max()
    ppk_w = rates.ppk_warning(today, ctx.settings.data_dir, rates.confirmed_date(ctx.settings.data_dir))
    nxt = rates.next_ppk(today, ctx.settings.data_dir)
    xc = getattr(ctx, "crosscheck", None)
    if xc is not None and len(xc):
        bad = int((xc["fark_gun"] > 0).sum())
        xc_txt = f"{pd.Timestamp(xc['tarih'].max()).date()}, {len(xc) - bad}/{len(xc)} hisse uyumlu"
    else:
        xc_txt = "yapılmadı"
    n_cur = max(len(ctx.current_codes), 1)
    if age > 3 or errors > 0.1 * n_cur:
        status = "SORUN"
    elif n_warn or ppk_w or (xc is not None and len(xc) and bad):
        status = "DİKKAT"
    else:
        status = "TAMAM"
    parts = [f"**Sağlık: {status}**",
             f"son veri {last.date()}" + ("" if age <= 1 else f" ({age} iş günü önce)"),
             f"veri uyarısı {n_warn}" + (f" (alınamayan hisse {errors})" if errors else ""),
             f"faiz tablosu {rate_last.date()}" + (" — PPK kararı eksik" if ppk_w else " (güncel)")
             + (f", sonraki PPK {nxt.date()}" if nxt is not None else ""),
             f"ikinci kaynak: {xc_txt}"]
    return " · ".join(parts)


def build_markdown(ctx, scan: dict, bt, papers: list, update_info: dict | None, repo_url: str = "",
                   charts: dict | None = None) -> str:
    from bist import changelog, paper, pipeline

    now = datetime.now(TR).strftime("%Y-%m-%d %H:%M")
    d = scan["date"].date()
    lines = [
        f"# BIST 100 günlük rapor — {d}",
        "",
        f"Oluşturulma: {now} (TR) · Program sürümü {changelog.current_version()} · "
        "Karar desteğidir, yatırım tavsiyesi değildir.",
        "",
    ]
    lines += [health_line(ctx, update_info), ""]
    if getattr(ctx, "auto_notes", None):
        lines += ["**Bugün otomatik güncellenenler:** " + " ".join(ctx.auto_notes), ""]
    regime = ("**UYGUN** — XU100 200 günlük ortalamanın üstünde" if scan["regime_ok"]
              else "**UYGUN DEĞİL** — XU100 200 günlük ortalamanın altında; yeni sinyal üretilmez")
    lines += [f"**Piyasa rejimi:** {regime}", ""]

    # kâğıt portföyler: önce ne yapılacak
    if papers:
        lines += ["## Bugün ne yapılmalı (kâğıt portföyler)", ""]
        any_action = False
        for r in papers:
            if len(r.pending):
                any_action = True
                lines += [f"**{r.label} — alınacaklar** (giriş bugünün ağırlıklı ortalama fiyatından varsayılır)", "",
                          md_table(r.pending[["kod", "sirket", "sinyal_kapanis", "tahmini_stop", "tahmini_hedef",
                                              "onerilen_lot", "tutar_TL"]]), ""]
        if not any_action:
            lines += ["Yeni alım yok. Açık pozisyonlar aşağıdaki stop seviyeleriyle izlenir.", ""]
        if charts and charts.get("kagit"):
            lines += [f"![Kâğıt portföyler]({charts['kagit']})", ""]
        lines += ["### Karşılaştırma", "", md_table(paper.compare(papers)), "",
                  "_sayılan_kapanan_: sinyal günü kaydedilmiş ve kapanmış işlem. Değerlendirme en az 20 işlemden sonra anlamlıdır.", ""]
        for r in papers:
            lines += [f"### {r.label}", "",
                      f"Başlangıç {r.summary['baslangic']} · değer {format(r.summary['guncel_deger_TL'], ',.0f').replace(',', '.')} TL "
                      f"({r.summary['getiri_%']:+.1f}%) · XU100 {r.summary['xu100_ayni_donem_%']:+.1f}% · "
                      f"nakit {r.summary.get('nakit_ayni_donem_%', 0):+.1f}% · durum: **{r.evaluation['status']}**", ""]
            if len(r.open):
                lines += ["Açık pozisyonlar (_guncel_stop_: bugün için geçerli stop):", "",
                          md_table(r.open[["kod", "giris_tarihi", "giris", "lot", "son_kapanis", "guncel_stop", "hedef",
                                           "kz_%", "gun", "kalan_gun"]]), ""]
            if len(r.closed):
                lines += ["Son kapanan işlemler:", "",
                          md_table(r.closed.tail(10)[["kod", "giris_tarihi", "cikis_tarihi", "neden", "getiri_%", "R",
                                                      "fazla_getiri_%", "kayit"]]), ""]

    # tarama sinyalleri
    lines += ["## Teknik al sinyalleri (temel filtreyi geçenler)", ""]
    if not scan["regime_ok"]:
        lines += ["Rejim filtresi nedeniyle sinyal yok.", ""]
        if len(scan["ignoring_regime"]):
            lines += ["Bilgi amaçlı, rejim filtresi olmasaydı:", "",
                      md_table(scan["ignoring_regime"][["kod", "sirket", "strateji", "temel_filtre", "kapanis", "ucuzluk"]]), ""]
    elif len(scan["buy"]) == 0:
        lines += ["Bugün sinyal yok.", ""]
    else:
        lines += [md_table(scan["buy"][["kod", "sirket", "strateji", "kapanis", "stop", "hedef", "lot", "ucuzluk",
                                         "kalite", "bt_isabet_%", "od_kar_faktoru"]]), ""]

    # ucuzluk
    t = pipeline.ranking_table(scan["ranking"])
    n_cheap = int((t["Ucuz mu"] == "EVET").sum())
    lines += [f"## Ucuzluk sıralaması (ilk 20; ucuz kabul edilen {n_cheap}/{len(t)})", "",
              md_table(t.head(20)[["Kod", "Şirket", "Model grubu", "Ucuzluk skoru", "Kalite skoru", "Ucuz mu",
                                   "F/K", "PD/DD", "FD/FAVÖK", "Temettü verimi %", "PEG (USD)"]]), ""]
    hold = t[t["Holding iskontosu %"].notna()] if "Holding iskontosu %" in t else t.iloc[:0]
    if len(hold):
        lines += ["### Holding iskontosu (yalnız borsadaki iştirakler)", "",
                  md_table(hold[["Kod", "Şirket", "Holding iskontosu %", "İskonto 3 yıllık yüzdelik"]]), "",
                  "_Yüzdelik 1'e yakınsa iskonto son 3 yılın en genişlerinden (görece ucuz). Pay oranları ve "
                  "kaynakları Excel raporundaki 'Holding iskontosu' sayfasında._", ""]

    col = "Banka PD/DD sapması (ROE'ye göre) %"
    bank = t[t[col].notna()].sort_values(col) if col in t else t.iloc[:0]
    if len(bank):
        lines += ["### Bankalar: özkaynak kârlılığına göre PD/DD", "",
                  md_table(bank[["Kod", "Şirket", "PD/DD", "ÖzK kârlılığı", col]]), "",
                  "_Negatif = kârlılığına göre beklenenden ucuz (o günkü banka kesitinde PD/DD–ROE doğrusundan "
                  "sapma). Yalnız bilgi amaçlı; ucuzluk skoruna girmez. 2016–2026 sınamasında 6 aylık getiriyle "
                  "ilişkisi ham PD/DD'den güçlü ama istatistiksel olarak anlamlı değil._", ""]

    # backtest özeti
    if bt is not None:
        st = bt.stats_filtered
        lines += ["## Stratejilerin geçmiş başarısı (temel filtreli)", "",
                  md_table(st[["strateji", "donem", "islem", "isabet_%", "kar_faktoru", "ort_R", "ort_fazla_getiri_%"]]), ""]
        ps = bt.portfolio_stats
        if charts and charts.get("backtest"):
            lines += [f"![Backtest portföyü]({charts['backtest']})", ""]
        lines += [f"Portföy simülasyonu (2016+): yıllık {ps.get('yillik_getiri_%', np.nan):.1f}% · XU100 "
                  f"{ps.get('xu100_yillik_%', np.nan):.1f}% · nakit {ps.get('nakit_yillik_%', np.nan):.1f}% · "
                  f"en büyük düşüş {ps.get('en_buyuk_dusus_%', np.nan):.1f}%", ""]

    # uyarılar
    warns = list(ctx.warnings)
    if update_info and update_info.get("errors"):
        warns.insert(0, "Veri alınamayan hisseler: " + ", ".join(sorted(update_info["errors"])))
    lines += ["## Veri uyarıları", ""] + ([f"- {w}" for w in warns] if warns else ["Yok."]) + [""]
    fr = getattr(ctx, "freshness", None)
    if fr is not None and len(fr):
        lines += ["## Veri güncelliği", "", md_table(fr.rename(columns={"veri": "Veri", "son": "Son", "durum": "Durum"})), "",
                  "_Tüm veriler kullanıcı müdahalesi olmadan otomatik güncellenir; güncel olmayan veri hesaplamaya "
                  "girerse yukarıdaki uyarılarda belirtilir._", ""]
    if repo_url:
        lines += ["## Bağlantılar", "", *[f"- {x}" for x in report_links(repo_url)], ""]
    return "\n".join(lines)


def run(data_dir: str, out_dir: str, update: bool = True, keep_days: int = 20, repo_url: str = "", log=print) -> str:
    from bist import load_settings, paper, pipeline
    from bist.data.update import update_all

    from bist import auto
    from bist.data import status

    s = load_settings(data_dir)
    now = pd.Timestamp(datetime.now(TR).replace(tzinfo=None))
    info, price, notes = None, None, []
    if update:
        info = update_all(s, log=log)
        price = auto.ensure_fresh_prices(s, now, log=log)
        try:
            notes = auto.refresh_external(s, now, log=log)
        except Exception as exc:  # otomatik güncelleme hatası raporu durdurmasın
            log(f"Otomatik güncelleme hatası: {exc}")
        dc = status.load(s.data_dir).get("borsadan_cikis", {})
        if dc.get("tarih") == str(now.date()) and dc.get("eklenen"):
            notes.append("BIST Tüm listesinden çıkan hisseler borsadan çıkış olarak kaydedildi: "
                         + ", ".join(dc["eklenen"]) + ".")
    ctx = pipeline.build_context(s, log=log)
    ctx.warnings += auto.warnings(s, now)
    if price and not price.get("guncel"):
        ctx.warnings.insert(0, f"Kaynakta {price['beklenen']} işlem gününün verisi yok; hesaplamalar {price['son']} "
                               f"verisiyle yapıldı ({price['deneme']} kez beklenip yeniden denendi; resmî tatil veya "
                               "kaynak gecikmesi olabilir).")
    ctx.auto_notes = notes
    xcheck = None
    if update:
        from bist.data import crosscheck
        try:
            xcheck, w = crosscheck.run(ctx.daily, sorted(ctx.current_codes), s.path("gunluk", "ikinci_kaynak.csv"))
            if w:
                ctx.warnings.append(w)
        except Exception as exc:  # karşılaştırma hatası raporu durdurmasın
            ctx.warnings.append(f"İkinci kaynak karşılaştırması hata verdi: {exc}")
    ctx.crosscheck = xcheck
    ctx.freshness = auto.freshness_table(ctx, info, price)
    bt = pipeline.run_backtest(ctx, log=log)
    scan = pipeline.daily_scan(ctx, bt)
    papers = []
    for key in s.paper_variants:
        try:
            papers.append(paper.track(ctx, key))
        except Exception as exc:  # bir portföyün hatası raporu durdurmasın
            ctx.warnings.append(f"Kâğıt portföy '{key}' güncellenemedi: {exc}")
    files = [pipeline.save_report(ctx, scan, bt)] + [paper.save_report(ctx, r) for r in papers]
    pipeline.append_signal_log(ctx, scan)
    from bist import pano
    charts = {}
    for key, fn in (("kagit", lambda p: pano.paper_chart(ctx, papers, p)),
                    ("backtest", lambda p: pano.backtest_chart(ctx, bt, p))):
        try:
            if fn(os.path.join(out_dir, "grafikler", f"{key}.png")):
                charts[key] = f"grafikler/{key}.png"
        except Exception as exc:  # grafik hatası raporu durdurmasın
            ctx.warnings.append(f"Grafik '{key}' çizilemedi: {exc}")
    md = build_markdown(ctx, scan, bt, papers, info, repo_url, charts)

    os.makedirs(os.path.join(out_dir, "gecmis"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "raporlar"), exist_ok=True)
    with open(os.path.join(out_dir, "RAPOR.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    with open(os.path.join(out_dir, "gecmis", f"{scan['date'].date()}.md"), "w", encoding="utf-8") as fh:
        # geçmiş kopyada grafikler o günün değil güncel grafiklerdir; bağlantı üst klasöre işaret eder
        fh.write(md.replace("](grafikler/", "](../grafikler/"))
    for f in files:
        shutil.copy2(f, os.path.join(out_dir, "raporlar", os.path.basename(f)))
    # eski Excel dosyalarını temizle (Markdown geçmişi kalır)
    cutoff = (scan["date"] - pd.Timedelta(days=keep_days)).date()
    for f in glob.glob(os.path.join(out_dir, "raporlar", "*.xlsx")):
        stamp = os.path.basename(f).rsplit("_", 1)[-1].removesuffix(".xlsx")
        try:
            if pd.Timestamp(stamp).date() < cutoff:
                os.remove(f)
        except ValueError:
            pass
    # kalıcı durum: kâğıt portföy günlükleri ve ayarlar
    for sub in ("gunluk", "ayarlar"):
        src = s.path(sub)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(out_dir, "durum", sub), dirs_exist_ok=True)
    log(f"Rapor yazıldı: {os.path.join(out_dir, 'RAPOR.md')}")
    return md


def main(argv=None):
    ap = argparse.ArgumentParser(description="BIST 100 günlük otomatik tarama")
    ap.add_argument("--veri", default="BIST_Analiz", help="veri klasörü")
    ap.add_argument("--cikti", default="rapor", help="raporların yazılacağı klasör")
    ap.add_argument("--guncelleme-yok", action="store_true", help="veriyi indirmeden mevcut veriyle çalış")
    ap.add_argument("--depo-url", default="", help="rapor içindeki bağlantılar için depo adresi")
    a = ap.parse_args(argv)
    # önceki durum (kâğıt portföy günlükleri, ayarlar) çıktı klasöründen geri yüklenir
    for sub in ("gunluk", "ayarlar"):
        src = os.path.join(a.cikti, "durum", sub)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(a.veri, sub), dirs_exist_ok=True)
    run(a.veri, a.cikti, update=not a.guncelleme_yok, repo_url=a.depo_url)


if __name__ == "__main__":
    main()
