"""Colab defterlerini üretir: python tools/make_notebooks.py notebooks"""
import json, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else "notebooks"
BRANCH = "ccr-9f8e3eb9-tu6tz4"
REPO = "vvolkanbal/verbose-waddle"

def md(text): return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)}
def code(text, hide=False):
    meta = {"cellView": "form"} if hide else {}
    return {"cell_type": "code", "metadata": meta, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(keepends=True)}
def nb(cells, name):
    return {"nbformat": 4, "nbformat_minor": 0,
            "metadata": {"colab": {"name": name, "provenance": []},
                         "kernelspec": {"name": "python3", "display_name": "Python 3"},
                         "language_info": {"name": "python"}},
            "cells": cells}

SETUP = f'''
#@title 1) Kurulum: paketi yükle ve Google Drive'ı bağla
#@markdown Veriler ve raporlar bu Drive klasöründe saklanır.
VERI_KLASORU = "/content/drive/MyDrive/BIST_Analiz"  #@param {{type:"string"}}
DAL = "{BRANCH}"  #@param {{type:"string"}}
import subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--force-reinstall", "--no-deps",
                f"git+https://github.com/{REPO}.git@{{DAL}}"], check=True)
from google.colab import drive
drive.mount("/content/drive")
import bist
print("Kurulum tamam. Paket sürümü:", bist.__version__)
'''

VERSION_CELL = '''
#@title Sürüm ve yenilikler
#@markdown Son sürümde eklenenler ve yetenek seviyeleri. Tüm tarihçe: depodaki CHANGELOG.md.
GOSTERILECEK_SURUM_SAYISI = 1  #@param {type:"integer"}
from bist import changelog
changelog.show(GOSTERILECEK_SURUM_SAYISI)
'''

SETTINGS = '''
#@title 2) Ayarlar
SERMAYE_TL = 100000  #@param {type:"number"}
ISLEM_BASINA_RISK_YUZDE = 1.0  #@param {type:"number"}
KOMISYON_YUZDE = 0.15  #@param {type:"number"}
MIN_UCUZLUK_SKORU = 60  #@param {type:"slider", min:0, max:100, step:5}
MIN_KALITE_SKORU = 50  #@param {type:"slider", min:0, max:100, step:5}
EVREN = "zamaninda"  #@param ["zamaninda", "guncel"]
#@markdown *zamaninda:* backtest her çeyrek o tarihteki büyüklük ve likiditeye göre seçilen BIST 100 benzeri listeyle yapılır (hayatta kalma yanlılığını azaltır; ilk indirme ~45 dk). *guncel:* yalnız bugünkü BIST 100 (hızlı, ama geçmiş sonuçları olduğundan iyi gösterir).
PIYASA_REJIM_FILTRESI = True  #@param {type:"boolean"}
NAKIT_FAIZI = True  #@param {type:"boolean"}
NAKIT_FAIZ_ORANI = 0.85  #@param {type:"number"}
#@markdown Boştaki nakit, TCMB politika faizinin bu oranı kadar getiri kazanır (vergi ve masraf sonrası para piyasası fonu varsayımı).
from bist import load_settings
ayar = load_settings(
    VERI_KLASORU,
    capital=SERMAYE_TL,
    risk_per_trade=ISLEM_BASINA_RISK_YUZDE / 100,
    commission=KOMISYON_YUZDE / 100,
    min_value_score=MIN_UCUZLUK_SKORU,
    min_quality_score=MIN_KALITE_SKORU,
    universe_mode=EVREN,
    regime_filter=PIYASA_REJIM_FILTRESI,
    cash_yield=NAKIT_FAIZI,
    cash_yield_factor=NAKIT_FAIZ_ORANI,
)
print("Ayarlar yüklendi.")
'''

UPDATE = '''
#@title 3) Verileri güncelle (otomatik)
#@markdown İlk çalıştırma verileri 2014'ten bugüne indirir: zamanında evrenle ~45 dk (575 hissenin fiyatı, ~250 hissenin bilançosu), güncel evrenle ~20 dk. Sonraki çalıştırmalar yalnız yeni günleri indirir (~5-15 dk).
#@markdown Fiyatlar ve bilançolarla birlikte politika faizi (TCMB), holding payları (haftalık) ve borsadan çıkan hisseler de kendiliğinden güncellenir. Fiyat verisi beklenen işlem gününden geride ise bir kez beklenip yeniden indirilir.
from datetime import datetime, timedelta, timezone
import pandas as pd
from bist import auto
from bist.data.update import update_all
simdi = pd.Timestamp(datetime.now(timezone(timedelta(hours=3))).replace(tzinfo=None))
guncelleme = update_all(ayar)
fiyat_durumu = auto.ensure_fresh_prices(ayar, simdi, wait_sec=120, tries=1)
for _not in auto.refresh_external(ayar, simdi):
    print("Otomatik güncellendi:", _not)
'''

ANALYZE = '''
#@title 4) Analiz, backtest ve veri sağlığı
import pandas as pd
from IPython.display import display, Markdown
from bist import auto, otomatik, pipeline
ctx = pipeline.build_context(ayar)
ctx.warnings += auto.warnings(ayar, simdi)
try:
    from bist.data import crosscheck
    ctx.crosscheck, _uyari = crosscheck.run(ctx.daily, sorted(ctx.current_codes), ayar.path("gunluk", "ikinci_kaynak.csv"))
    if _uyari:
        ctx.warnings.append(_uyari)
except Exception as _hata:
    ctx.warnings.append(f"İkinci kaynak karşılaştırması yapılamadı: {_hata}")
if fiyat_durumu and not fiyat_durumu.get("guncel"):
    ctx.warnings.insert(0, f"Kaynakta {fiyat_durumu['beklenen']} verisi yok; hesaplamalar {fiyat_durumu['son']} verisiyle yapıldı.")
bt = pipeline.run_backtest(ctx)
tarama = pipeline.daily_scan(ctx, bt)
display(Markdown(otomatik.health_line(ctx, guncelleme)))
display(Markdown("**Veri güncelliği**"))
display(auto.freshness_table(ctx, guncelleme, fiyat_durumu))
if ctx.warnings:
    display(Markdown("**Veri uyarıları**\\n\\n" + "\\n".join("- " + w for w in ctx.warnings)))
print("Analiz tamam. Son işlem günü:", tarama["date"].date())
'''

daily_cells = [
    md(f'''
# BIST 100 Günlük Tarama

Temel analize göre ucuz olan BIST 100 hisselerinde teknik al sinyali arar ve her stratejinin geçmiş başarısını gösterir.

**Kullanım:** Menüden *Çalışma zamanı → Tümünü çalıştır*. İlk seferde Google Drive erişimine izin verin.

**Otomatik rapor:** Program her işlem günü sabahı GitHub'da kendiliğinden çalışır; bu defteri çalıştırmanız gerekmez. Günlük rapor: [RAPOR.md](https://github.com/{REPO}/blob/otomatik-rapor/RAPOR.md) · tarihçe: [CHANGELOG.md](https://github.com/{REPO}/blob/{BRANCH}/CHANGELOG.md). Bu defter isteğe bağlı inceleme içindir ve Drive'daki ayrı bir veri klasörünü kullanır.

**Uyarı:** Bu araç karar desteğidir, yatırım tavsiyesi değildir. Geçmiş performans gelecek getiriyi garanti etmez.
'''),
    code(SETUP, True), code(VERSION_CELL, True), code(SETTINGS, True), code(UPDATE, True), code(ANALYZE, True),
    code('''
#@title 5) Bugünün al sinyalleri (temel filtreyi geçenler)
from IPython.display import display, Markdown
rejim = "UYGUN" if tarama["regime_ok"] else "UYGUN DEĞİL — XU100 200 günlük ortalamanın altında, yeni sinyal üretilmez"
display(Markdown(f"**Tarih:** {tarama['date'].date()}  \\n**Piyasa rejimi:** {rejim}"))
al = tarama["buy"]
if not tarama["regime_ok"]:
    print("Rejim filtresi açık olduğu için bugün al sinyali üretilmedi.")
    bilgi = tarama["ignoring_regime"]
    if not bilgi.empty:
        display(Markdown("**Bilgi amaçlı: rejim filtresi olmasaydı oluşacak sinyaller** (bu koşullarda stratejiler geçmişte daha zayıf sonuç verdi)"))
        display(bilgi.round(2))
elif al.empty:
    print("Bugün temel filtreyi geçen hisselerde al sinyali yok.")
else:
    display(al.drop(columns=["_strat", "temel_filtre"]).round(2))
    display(Markdown("*stop*: önerilen zarar kes seviyesi, *hedef*: kâr al seviyesi, *lot*: sermaye ve risk ayarına göre önerilen adet. "
                     "*bt_*: stratejinin temel filtreli backtest sonuçları (tüm dönem), *od_*: örneklem dışı dönem (2023 sonrası)."))
digerleri = tarama["signals"]
if not digerleri.empty:
    digerleri = digerleri[digerleri["temel_filtre"] != "GEÇTİ"]
    if not digerleri.empty:
        display(Markdown("**Temel filtreyi geçmeyen hisselerdeki teknik sinyaller (yalnız bilgi amaçlı)**"))
        display(digerleri[["kod", "sirket", "strateji", "kapanis", "ucuzluk", "kalite", "F/K", "PD/DD"]].round(2))
''', True),
    code('''
#@title 6) Ucuzluk sıralaması (ilk 30)
tablo = pipeline.ranking_table(tarama["ranking"])
display(tablo.head(30).round(2))
print(f"Ucuz kabul edilen hisse sayısı: {(tablo['Ucuz mu'] == 'EVET').sum()} / {len(tablo)}")
''', True),
    code('''
#@title 7) Stratejilerin geçmiş başarısı
from bist import report
display(Markdown("**Temel filtreli işlemler** (yalnız sinyal günü ucuz olan hisseler)"))
display(bt.stats_filtered.round(2))
display(Markdown("**Karşılaştırma: temel filtresiz**"))
display(bt.stats_unfiltered.round(2))
display(Markdown("**Portföy simülasyonu** (sınırlı sermaye, en fazla %d pozisyon)" % ayar.max_positions))
display(pd.Series(bt.portfolio_stats).round(2).to_frame("değer"))
fig = report.plot_equity(bt.portfolio["equity"], ctx.xu100, ctx.usdtry, cash=bt.portfolio.get("cash_index"))
''', True),
    code('''
#@title 8) Kâğıt üzerinde takip (gerçek para yok)
#@markdown Seçilen her kâğıt portföy ilk çalıştırma gününden başlar; başlangıç tarihi ve sermaye Drive'a kaydedilir. Portföyler birbirinden bağımsızdır ve yan yana karşılaştırılır.
KIRILIM_4ATR_HEDEF = True  #@param {type:"boolean"}
KIRILIM_HEDEFSIZ = True  #@param {type:"boolean"}
UCUZ_REJIM_HEDEFSIZ = True  #@param {type:"boolean"}
KIRILIM_KALITE70 = True  #@param {type:"boolean"}
UCUZ_HISSE_TRENDI = True  #@param {type:"boolean"}
#@markdown *Ucuz + rejim:* teknik sinyal kullanmaz; ucuz hisseleri piyasa olumluyken alır, iz süren stopla çıkar.
KAGIT_SERMAYE_TL = 100000  #@param {type:"number"}
#@markdown Sermaye yalnız bir portföyün ilk çalıştırmasında (veya sıfırlamada) kullanılır.
KAGIT_SIFIRLA = False  #@param {type:"boolean"}
#@markdown **Sıfırla:** seçili portföylerin eski takibi arşivlenir ve bugünden yeniden başlar. Bir kez çalıştırdıktan sonra işareti kaldırın.
AYRINTI_GOSTER = True  #@param {type:"boolean"}
from bist import paper, report
secili_portfoyler = [k for k, v in {"kirilim": KIRILIM_4ATR_HEDEF, "kirilim_hedefsiz": KIRILIM_HEDEFSIZ,
                                    "ucuz_rejim": UCUZ_REJIM_HEDEFSIZ, "kirilim_kalite": KIRILIM_KALITE70,
                                    "ucuz_trend": UCUZ_HISSE_TRENDI}.items() if v]
kagitlar = [paper.track(ctx, k, capital=KAGIT_SERMAYE_TL, reset=KAGIT_SIFIRLA) for k in secili_portfoyler]
if not kagitlar:
    print("Kâğıt üzerinde takip kapalı (hiçbir portföy seçilmedi).")
else:
    for n in kagitlar[0].notes:
        print("Not:", n)
    display(Markdown("### Kâğıt portföylerin karşılaştırması"))
    display(paper.compare(kagitlar).round(2))
    display(Markdown("*sayılan_kapanan*: sinyal günü kaydedilmiş (zamanında) ve kapanmış işlem sayısı. Değerlendirme en az 20 işlemden sonra anlamlıdır."))
    for kagit in kagitlar:
        print("Kâğıt takip raporu:", paper.save_report(ctx, kagit))
        if not AYRINTI_GOSTER:
            continue
        display(Markdown(f"## {kagit.label}"))
        display(Markdown("**Yarın alınacaklar**"))
        if kagit.pending.empty:
            print("Yeni alım yok.")
        else:
            display(kagit.pending.round(2))
            display(Markdown("Giriş ertesi günün ağırlıklı ortalama fiyatından (AOF) varsayılır. Stop ve hedef, gerçek giriş fiyatına göre yarın kesinleşir."))
        display(Markdown("**Açık pozisyonlar** (*guncel_stop*: yarın için geçerli stop)"))
        print("Açık pozisyon yok.") if kagit.open.empty else display(kagit.open.round(2))
        display(Markdown("**Kapanan işlemler**"))
        print("Henüz kapanan işlem yok.") if kagit.closed.empty else display(kagit.closed.round(2))
        ev = kagit.evaluation
        display(Markdown(f"**Değerlendirme: {ev['status']}** — {ev['text']} "
                         f"Kıyas tabanı: backtest {ev['base_label']}, {ev['base_trades']} işlem."))
        display(ev["table"].round(2))
        if len(kagit.equity) > 1:
            fig = report.plot_equity(kagit.equity, ctx.xu100, title=f"{kagit.label} (başlangıç = 100)")
''', True),
    code('''
#@title 9) Raporu Drive'a kaydet
dosya = pipeline.save_report(ctx, tarama, bt)
gunluk = pipeline.append_signal_log(ctx, tarama)
print("Excel raporu:", dosya)
if gunluk:
    print("Sinyal günlüğü:", gunluk)
''', True),
]

bt_cells = [
    md('''
# BIST 100 Backtest

Stratejileri ve parametreleri seçip geçmiş veride sınayın. Veri, günlük tarama defterinin indirdiği Drive klasöründen okunur; veri yoksa 3. adım indirir.

**Not:** Parametreleri sonuca bakarak defalarca değiştirmek aşırı uyuma yol açar. Örneklem dışı (2023 sonrası) sonuçları esas alın.
'''),
    code(SETUP, True), code(VERSION_CELL, True),
    code('''
#@title 2) Backtest ayarları
TREND_DONUSU = True  #@param {type:"boolean"}
KIRILIM = True  #@param {type:"boolean"}
GERI_CEKILME = True  #@param {type:"boolean"}
UCUZ_REJIM = False  #@param {type:"boolean"}
UCUZ_TREND = False  #@param {type:"boolean"}
#@markdown *Ucuz + rejim:* teknik sinyalsiz kıyas stratejisi; ucuz hisseye piyasa olumluyken girer.
STOP_ATR = 2.0  #@param {type:"number"}
IZ_STOP_ATR = 3.0  #@param {type:"number"}
HEDEF_ATR = 4.0  #@param {type:"number"}
#@markdown HEDEF_ATR = 0 ise hedef yoktur; çıkış yalnız stop, iz süren stop ve süre sınırıyla olur.
AZAMI_GUN = 40  #@param {type:"integer"}
BASLANGIC = "2016-01-01"  #@param {type:"string"}
ORNEKLEM_DISI_BASLANGIC = "2023-01-01"  #@param {type:"string"}
SERMAYE_TL = 100000  #@param {type:"number"}
ISLEM_BASINA_RISK_YUZDE = 1.0  #@param {type:"number"}
AZAMI_POZISYON = 8  #@param {type:"integer"}
KOMISYON_YUZDE = 0.15  #@param {type:"number"}
KAYMA_YUZDE = 0.10  #@param {type:"number"}
MIN_UCUZLUK_SKORU = 60  #@param {type:"slider", min:0, max:100, step:5}
MIN_KALITE_SKORU = 50  #@param {type:"slider", min:0, max:100, step:5}
EVREN = "zamaninda"  #@param ["zamaninda", "guncel"]
#@markdown *zamaninda:* backtest her çeyrek o tarihteki büyüklük ve likiditeye göre seçilen BIST 100 benzeri listeyle yapılır (hayatta kalma yanlılığını azaltır; ilk indirme ~45 dk). *guncel:* yalnız bugünkü BIST 100 (hızlı, ama geçmiş sonuçları olduğundan iyi gösterir).
PIYASA_REJIM_FILTRESI = True  #@param {type:"boolean"}
NAKIT_FAIZI = True  #@param {type:"boolean"}
NAKIT_FAIZ_ORANI = 0.85  #@param {type:"number"}
#@markdown Boştaki nakit, TCMB politika faizinin bu oranı kadar getiri kazanır (vergi ve masraf sonrası para piyasası fonu varsayımı).
secili = [k for k, v in {"trend_donusu": TREND_DONUSU, "kirilim": KIRILIM, "geri_cekilme": GERI_CEKILME, "ucuz_rejim": UCUZ_REJIM, "ucuz_trend": UCUZ_TREND}.items() if v]
from bist import load_settings
ayar = load_settings(
    VERI_KLASORU, strategies=secili, stop_atr=STOP_ATR, trail_atr=IZ_STOP_ATR, target_atr=HEDEF_ATR,
    max_hold_days=AZAMI_GUN, backtest_start=BASLANGIC, oos_start=ORNEKLEM_DISI_BASLANGIC,
    capital=SERMAYE_TL, risk_per_trade=ISLEM_BASINA_RISK_YUZDE / 100, max_positions=AZAMI_POZISYON,
    commission=KOMISYON_YUZDE / 100, slippage=KAYMA_YUZDE / 100,
    min_value_score=MIN_UCUZLUK_SKORU, min_quality_score=MIN_KALITE_SKORU, regime_filter=PIYASA_REJIM_FILTRESI, universe_mode=EVREN,
    cash_yield=NAKIT_FAIZI, cash_yield_factor=NAKIT_FAIZ_ORANI)
print("Seçili stratejiler:", secili)
''', True),
    code('''
#@title 3) Veri (yoksa indir)
import os
from bist.data.update import update_all
VERIYI_GUNCELLE = False  #@param {type:"boolean"}
if VERIYI_GUNCELLE or not os.path.exists(ayar.path("veri", "evren.parquet")):
    update_all(ayar)
else:
    print("Mevcut veri kullanılıyor.")
''', True),
    code('''
#@title 4) Backtest'i çalıştır
import pandas as pd
from IPython.display import display, Markdown
from bist import pipeline, report
ctx = pipeline.build_context(ayar)
bt = pipeline.run_backtest(ctx)
display(Markdown("### İşlem istatistikleri — temel filtreli"))
display(bt.stats_filtered.round(2))
display(Markdown("### Karşılaştırma — temel filtresiz (yalnız teknik)"))
display(bt.stats_unfiltered.round(2))
''', True),
    code('''
#@title 5) Portföy simülasyonu
display(pd.Series(bt.portfolio_stats).round(2).to_frame("değer"))
display(Markdown("### Yıllık getiriler"))
display(report.yearly_returns(bt.portfolio["equity"], ctx.xu100))
fig = report.plot_equity(bt.portfolio["equity"], ctx.xu100, ctx.usdtry, cash=bt.portfolio.get("cash_index"))
''', True),
    code('''
#@title 6) İşlem listesi ve çıkış nedenleri
t = bt.trades_filtered
display(t[t["status"] == "kapali"].groupby(["strategy", "reason"]).size().unstack(fill_value=0))
display(t.tail(30).round(dict.fromkeys(t.select_dtypes("number").columns, 3)))
''', True),
    code('''
#@title 7) Sağlamlık testleri (seçilebilir)
#@markdown Backtest sonucunun şans, aşırı uyum veya maliyet varsayımına bağlı olup olmadığını sınar. Ayrıntı: README, "Sağlamlık testleri".
RASTGELE_GIRIS_KIYASI = True  #@param {type:"boolean"}
#@markdown Sinyal, aynı hissede aynı yıl içinde rastgele girişten daha mı iyi?
BOOTSTRAP_GUVEN_ARALIGI = True  #@param {type:"boolean"}
#@markdown Sonuç şanstan ayırt edilebiliyor mu? (%90 güven aralığı)
PARAMETRE_DUYARLILIGI = True  #@param {type:"boolean"}
#@markdown Stop ve hedef değişince sonuç çöküyor mu?
MALIYET_STRES_TESTI = True  #@param {type:"boolean"}
#@markdown Komisyon ve kayma 2-3 katına çıkarsa?
YURUYEN_PENCERE = True  #@param {type:"boolean"}
#@markdown Parametreler her yıl yalnız geçmişe bakılarak seçilseydi?
DONEM_KIRILIMI = True  #@param {type:"boolean"}
#@markdown Sonuç birkaç iyi yıldan mı geliyor?
ASIRI_UYUM_OLASILIGI = True  #@param {type:"boolean"}
#@markdown Bu kadar varyant denendiyse en iyisi şans eseri mi iyi görünüyor? (PBO, düzeltilmiş Sharpe; nakde göre)
RASTGELE_SIMULASYON_SAYISI = 100  #@param {type:"integer"}
from bist import robustness
secim = {"rastgele": RASTGELE_GIRIS_KIYASI, "bootstrap": BOOTSTRAP_GUVEN_ARALIGI,
         "duyarlilik": PARAMETRE_DUYARLILIGI, "maliyet": MALIYET_STRES_TESTI,
         "yuruyen": YURUYEN_PENCERE, "donem": DONEM_KIRILIMI, "asiri_uyum": ASIRI_UYUM_OLASILIGI}
yontemler = [k for k, v in secim.items() if v]
if not yontemler:
    print("Hiçbir test seçilmedi.")
else:
    saglamlik = robustness.run(ctx, yontemler, trades=bt.trades_filtered, sims=RASTGELE_SIMULASYON_SAYISI)
    for m, r in saglamlik.items():
        display(Markdown(f"### {robustness.METHODS[m]}  \\n*({r.seconds:.0f} sn)*"))
        for baslik, tablo in r.tables.items():
            if baslik in ("Tüm kombinasyonlar", "Yıllara göre") and len(tablo) > 40:
                continue
            display(Markdown(f"**{baslik}**"))
            display(tablo.round(2))
        display(Markdown("\\n".join("- " + n for n in r.notes)))
    print("Sağlamlık raporu:", robustness.save_report(ctx, saglamlik))
''', True),
    code('''
#@title 8) Raporu Drive'a kaydet
tarama = pipeline.daily_scan(ctx, bt)
print("Excel raporu:", pipeline.save_report(ctx, tarama, bt, name="backtest"))
''', True),
]

json.dump(nb(daily_cells, "01_gunluk_tarama.ipynb"), open(f"{OUT}/01_gunluk_tarama.ipynb", "w"), ensure_ascii=False, indent=1)
json.dump(nb(bt_cells, "02_backtest.ipynb"), open(f"{OUT}/02_backtest.ipynb", "w"), ensure_ascii=False, indent=1)
print("ok")
