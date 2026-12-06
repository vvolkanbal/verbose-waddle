# BIST 100 Temel + Teknik Analiz Tarayıcısı

BIST 100 hisselerini temel verilere göre ucuzluk sırasına koyar. Ucuz bulunanlarda kurallı teknik al sinyali arar ve her stratejinin geçmiş başarısını maliyetler dahil backtest ile ölçer. Google Colab'da çalışır; kurulum gerektirmez.

> **Uyarı:** Bu araç karar desteğidir, yatırım tavsiyesi değildir. Geçmiş performans gelecek getiriyi garanti etmez. Kişisel kullanım içindir.

**Sürüm 0.17.0** · Neyin eklendiği ve her yeteneğin hangi seviyede olduğu: [Geliştirme tarihçesi](CHANGELOG.md)

### Bağlantılar

| Ne için | Bağlantı |
|---|---|
| **Bugünkü rapor** (sağlık satırı, yapılacaklar, sinyaller, veri güncelliği) | [RAPOR.md](https://github.com/vvolkanbal/verbose-waddle/blob/otomatik-rapor/RAPOR.md) |
| Portföy grafikleri | [Kâğıt portföyler](https://github.com/vvolkanbal/verbose-waddle/blob/otomatik-rapor/grafikler/kagit.png) · [Backtest](https://github.com/vvolkanbal/verbose-waddle/blob/otomatik-rapor/grafikler/backtest.png) |
| Geçmiş günlerin raporları | [gecmis/](https://github.com/vvolkanbal/verbose-waddle/tree/otomatik-rapor/gecmis) |
| Excel raporları (son 20 gün) | [raporlar/](https://github.com/vvolkanbal/verbose-waddle/tree/otomatik-rapor/raporlar) |
| Kâğıt takip kayıtları ve otomatik güncelleme durumu | [durum/gunluk](https://github.com/vvolkanbal/verbose-waddle/tree/otomatik-rapor/durum/gunluk) · [durum/ayarlar](https://github.com/vvolkanbal/verbose-waddle/tree/otomatik-rapor/durum/ayarlar) |
| Raporların değiştirilemez zaman kaydı | [otomatik-rapor dalı geçmişi](https://github.com/vvolkanbal/verbose-waddle/commits/otomatik-rapor) |
| Sürüm notları ve yetenek seviyeleri | [CHANGELOG.md](https://github.com/vvolkanbal/verbose-waddle/blob/ccr-9f8e3eb9-tu6tz4/CHANGELOG.md) |
| Program değişiklik geçmişi | [Kod dalı geçmişi](https://github.com/vvolkanbal/verbose-waddle/commits/ccr-9f8e3eb9-tu6tz4) |
| Günlük çalışmalar / elle çalıştırma | [Actions → Günlük tarama](https://github.com/vvolkanbal/verbose-waddle/actions/workflows/gunluk.yml) (*Run workflow*) |
| Colab defterleri (isteğe bağlı) | [Günlük tarama](https://colab.research.google.com/github/vvolkanbal/verbose-waddle/blob/ccr-9f8e3eb9-tu6tz4/notebooks/01_gunluk_tarama.ipynb) · [Backtest](https://colab.research.google.com/github/vvolkanbal/verbose-waddle/blob/ccr-9f8e3eb9-tu6tz4/notebooks/02_backtest.ipynb) |

## Otomatik günlük rapor

Program her işlem günü sabahı kendiliğinden çalışır; hiçbir şey yapmanız gerekmez. **Günlük rapor:**
[RAPOR.md](https://github.com/vvolkanbal/verbose-waddle/blob/otomatik-rapor/RAPOR.md)

- **Ne zaman:** Salı-Cumartesi 05:50 (TR), önceki işlem gününün kapanış verisiyle; rapor genellikle 06:00 civarında hazırdır. GitHub zamanlanmış görevleri yoğun saatlerde birkaç dakika ile yarım saat gecikebilir.
- **Ne yapar:** Veriyi günceller, ucuz hisseleri ve teknik sinyalleri tarar, kâğıt portföyleri backtest kurallarıyla günceller ve raporu yazar.
- **Kullanıcıdan bağımsız güncellemeler:** Fiyatlar ve mali tablolar (her gün), politika faizi (her gün, TCMB), holding iştirak payları (haftalık, ortaklık yapısından), borsadan çıkan hisseler (BIST Tüm listesinden düşenler), ikinci kaynak karşılaştırması (haftalık). Fiyat verisi beklenen işlem gününden geride ise program 10 dakika arayla iki kez bekleyip yeniden indirir; geride kalan tek tek hisseler tüm geçmişleriyle yeniden indirilir. Hâlâ güncel olmayan veri hesaplamaya girerse rapordaki uyarılarda ve "Veri güncelliği" tablosunda belirtilir. Durumlar `ayarlar/otomatik_durum.json` dosyasında tutulur.
- **Nerede:** Depodaki `otomatik-rapor` dalı. `RAPOR.md` son günün özeti (en üstte sağlık satırı: TAMAM / DİKKAT / SORUN), `grafikler/` portföy grafikleri, `gecmis/` her günün raporu, `raporlar/` son 20 günün Excel dosyaları, `durum/` kâğıt portföy günlükleri (silinmemeli).
- **Hata olursa:** GitHub, iş akışı başarısız olduğunda depo sahibine e-posta gönderir. Elle çalıştırmak için deponun **Actions** sekmesinde *Günlük tarama → Run workflow*.
- **Gizlilik:** Depo herkese açık olduğu için raporlar da herkese açıktır.
- **Colab ile ilişkisi:** Colab defterleri ayrı bir veri klasörü (Drive) kullanır ve isteğe bağlı inceleme içindir. Asıl kâğıt takip kaydı otomatik çalışmadır.

## Hızlı başlangıç (Google Colab)

| Defter | Ne zaman | Aç |
|---|---|---|
| Günlük tarama | Her işlem günü akşamı | [![Colab'da aç](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/vvolkanbal/verbose-waddle/blob/ccr-9f8e3eb9-tu6tz4/notebooks/01_gunluk_tarama.ipynb) |
| Backtest | Strateji ve parametre denemek için | [![Colab'da aç](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/vvolkanbal/verbose-waddle/blob/ccr-9f8e3eb9-tu6tz4/notebooks/02_backtest.ipynb) |

1. Yukarıdaki bağlantıdan defteri açın ve Google hesabınızla giriş yapın.
2. Menüden **Çalışma zamanı → Tümünü çalıştır**'ı seçin.
3. Google Drive erişimi istendiğinde izin verin. Veriler ve raporlar Drive'daki `BIST_Analiz` klasöründe saklanır.
4. 4. adımın başında sağlık satırı ve "Veri güncelliği" tablosu görünür; faiz, holding payları ve borsadan çıkışlar defterde de otomatik güncellenir.

İlk çalıştırma verileri 2014'ten bugüne indirir: zamanında evrenle yaklaşık 45 dakika (575 hissenin fiyatı, yaklaşık 250 hissenin bilançosu), güncel evrenle 15-20 dakika. Sonraki çalıştırmalar yalnız yeni günleri ve yeni bilançoları indirir (5-15 dakika).

**Başka bir bilgisayarda:** Hiçbir şey kurmanız gerekmez. Aynı Google hesabıyla bağlantıyı açıp çalıştırmanız yeterlidir; veriler Drive'da olduğu için kaldığınız yerden devam eder. Farklı bir Google hesabında çalıştırırsanız ilk çalıştırma veriyi yeniden indirir.

## Ne üretir

- **Al sinyalleri:** Son işlem günü, temel filtreyi geçen hisselerde oluşan teknik sinyaller. Her sinyal için önerilen stop, hedef ve lot ile stratejinin geçmiş istatistikleri gösterilir.
- **Ucuzluk sıralaması:** 100 hissenin çarpanları, ucuzluk ve kalite skorları.
- **Backtest raporu:** Strateji başına isabet oranı, ortalama getiri, kâr faktörü, endekse göre fazla getiri. Sonuçlar örneklem içi (2016-2022) ve örneklem dışı (2023 sonrası) dönemler için ayrı verilir. Temel filtreli ve filtresiz sonuçlar karşılaştırılır.
- **Portföy simülasyonu:** Sınırlı sermaye ve pozisyon sayısıyla sermaye eğrisi, XU100 ve USD bazında karşılaştırma.
- **Kâğıt üzerinde takip:** Gerçek para koymadan, ilk çalıştırma gününden itibaren oluşan sinyalleri backtest kurallarının aynısıyla izler (ayrıntı aşağıda).
- **Excel raporu ve sinyal günlüğü:** Drive'daki `raporlar/` ve `gunluk/` klasörlerine kaydedilir.

## Yöntem

### Veri
| Veri | Kaynak |
|---|---|
| BIST 100 bileşenleri; banka, sigorta, holding, GYO endeks üyelikleri | Borsa İstanbul bileşen dosyası |
| Günlük düzeltilmiş fiyat, ağırlıklı ortalama fiyat, hacim, piyasa değeri, USD/TRY, XU100 | İş Yatırım |
| Çeyreklik bilanço, gelir tablosu, nakit akışı | İş Yatırım |
| Sektör adları | İş Yatırım |

| Haftalık örneklem karşılaştırması (ikinci kaynak) | Yahoo Finance |

İş Yatırım uç noktaları resmî bir API değildir; yapı değişirse `bist/data/isyatirim.py` güncellenmelidir.

**Veri denetimleri (her çalıştırmada):** bilanço özdeşlikleri (aktif = pasif; ana ortaklık + azınlık = toplam özkaynak); kaynağın düzeltmediği sermaye işlemi sıçramalarının onarımı (`bist/data/clean.py`; ters bölünmede sermaye oranıyla düzeltilir, bedelli artırımda sıçrama günü sıfırlanır); haftada bir 10 hissenin son ~1 aylık kapanışının Yahoo Finance ile karşılaştırılması (`bist/data/crosscheck.py`; kaynağa ulaşılamazsa atlanır).

### Temel analiz
- Gelir tablosu kalemleri son on iki aylık (TTM) toplama çevrilir.
- Çarpanlar: F/K, PD/DD, FD/FAVÖK, FD/Satış. Hisseler üç değerleme grubunda kendi içinde kıyaslanır:
  - **Sanayi:** dört çarpanın tamamı.
  - **Finans** (banka ve sigorta): F/K ve PD/DD.
  - **Holding ve GYO:** PD/DD ve F/K.
- **Ucuzluk skoru (0-100):** grup içi göreli ucuzluk (%60) ile hissenin kendi son 3 yıllık PD/DD geçmişine göre konumu (%40).
- **Kalite skoru (0-100):** kârlılık, aktif kârlılığında iyileşme, faaliyet nakit akışı, borçluluk, cari oran, brüt marj ve aktif devir hızı. Bankalarda kâr, ÖzK kârlılığı ve USD bazında özsermaye/kâr büyümesi kullanılır.
- **Ucuz hisse:** ucuzluk ≥ 60, kalite ≥ 50 ve son on iki ay kârı pozitif. Eşikler ayarlanabilir.
- **Geleceğe bakmama:** Kaynakta bilanço açıklanma tarihi yoktur. Bir dönemin tablosu, dönem sonundan itibaren tedbirli bir gecikme geçmeden kullanılmaz: 3 ve 9 aylık dönemler için 60 gün, 6 aylık için 75 gün, yıllık için 130 gün.

### Teknik stratejiler
Parametreler önceden sabitlenmiştir; geçmiş veriye göre ayarlanmamıştır.

| Strateji | Kural |
|---|---|
| Trend dönüşü | EMA20, EMA50'yi yukarı keser; kapanış EMA20 üstünde; hacim 20 günlük ortalamanın üstünde |
| Kırılım | Kapanış önceki 55 günün zirvesini ilk kez aşar; hacim ortalamanın 1,5 katı; ADX ≥ 20 |
| Trendde geri çekilme | Fiyat ve SMA50, SMA200 üstünde; RSI(14) 40'ın altından yukarı döner |
| Ucuz + rejim (kıyas) | Teknik koşul yok: temel filtre ve piyasa rejimi uygunsa girilir, pozisyon kapanınca koşul sürüyorsa yeniden girilir. Günlük taramada kapalı, backtest'te seçilebilir |

**Piyasa rejimi filtresi:** XU100 200 günlük ortalamasının altındayken yeni sinyal üretilmez. Ayarlardan kapatılabilir.

### İşlem ve backtest kuralları
- Sinyal gün kapanışında oluşur. Giriş, ertesi günün ağırlıklı ortalama fiyatından (AOF) yapılır; kaynakta açılış fiyatı olmadığı için AOF gerçekçi bir dolum fiyatı olarak kullanılır.
- Çıkış kuralları:
  - **Başlangıç stopu:** giriş − 2 × ATR(14).
  - **İz süren stop:** en yüksek kapanış − 3 × ATR.
  - **Hedef:** giriş + 4 × ATR.
  - **Süre sınırı:** 40 işlem günü.
- Aynı gün hem stop hem hedef görülürse stop varsayılır. Boşluklu düşüşte çıkış AOF'tan yapılır.
- Tavan kilitli günde alım, taban kilitli günde satım yapılmaz.
- Maliyetler: tek yönde %0,15 komisyon ve %0,10 kayma; elde tutarken alınan temettünün %15 stopajı; portföyde pozisyon 20 günlük medyan işlem hacminin en fazla %5'i ve emir büyüklüğüne göre piyasa etkisi (günlük oynaklık × √(emir / hacim)).
- **Nakit getirisi:** Boştaki nakit, TCMB politika faizinin %85'i kadar getiri kazanır (para piyasası fonunun vergi ve masraf sonrası getirisine tedbirli yaklaşım; oran ayarlanabilir). Faiz tablosu `bist/rates.py` içindedir. Haziran 2018 öncesinde TCMB fiilî fonlamayı geç likidite penceresinden yaptığı için o dönem yaklaşık fonlama maliyeti kullanılır. Yeni PPK kararları her gün TCMB'nin politika faizi sayfasından otomatik alınır (`bist/data/tcmb.py`); okunan tablo bilinen 2018+ kararların en az %90'ıyla tutmazsa kullanılmaz ve uyarı verilir. PPK toplantısından sonra faiz TCMB'den teyit edilemezse veri uyarısı çıkar. Portföy sonuçları XU100 ile birlikte yalnız nakitte durmanın getirisiyle de karşılaştırılır.
- **Portföy simülasyonu:** işlem başına sermayenin %1'i riske edilir. En fazla 8 pozisyon açılır, tek hisse en fazla %20 ağırlık alır ve aynı değerleme grubundan en fazla 3 hisse tutulur. Aynı gün birden fazla sinyal varsa ucuzluk skoru yüksek olan önce alınır.

### Zamanında evren (hayatta kalma yanlılığı)
Backtest yalnız bugünkü BIST 100 listesiyle yapılırsa, geçmişte endeksten düşen (çoğunlukla kötü giden) hisseler dışarıda kalır ve sonuçlar şişer. Bunu önlemek için varsayılan olarak her çeyrek başında, yalnız o tarihe kadarki verilerle BIST 100 benzeri bir evren kurulur:

- Aday kümesi BIST Tüm'deki hisselerdir. Önceki 126 işlem gününün medyan işlem hacmine göre en likit 200 hisse arasından medyan piyasa değeri en büyük 100 hisse seçilir. En az 250 günlük işlem geçmişi gerekir.
- İçinde bulunulan çeyrekte resmî BIST 100 listesi kullanılır. Günlük tarama her zaman resmî listeyle yapılır.
- Ucuzluk sıralaması her gün o günkü evren içinde yapılır; evrende olmayan hissede sinyal üretilmez.
- Tahmin kuralı içinde bulunulan çeyrekte resmî listeyle yaklaşık 72/100 örtüşür. Fark büyük ölçüde halka açıklık oranından gelir; bu veri kaynakta yoktur. Amaç resmî listeyi kopyalamak değil, her tarihte yalnız geçmiş veriyle tanımlanmış, benzer büyüklük ve likiditede bir evren kurmaktır.
- Kotasyondan tamamen çıkmış şirketlerin verisi olmadığı için küçük bir yanlılık kalır.

Etkisi büyüktür: düzeltmeyle kırılımın örneklem dışı kâr faktörü 1,85'ten 1,58'e, işlem başına endekse göre fazla getirisi %+1,27'den %+0,16'ya düşmüştür. Ayrıntı: [Geliştirme tarihçesi](CHANGELOG.md).

### Kâğıt üzerinde takip (ileriye dönük test)
Backtest geçmişe bakar ve aşırı uyum riski taşır. Gerçek parayla başlamadan önce yöntemin canlı piyasada da işlediğini görmek için günlük tarama defterinin 8. adımı bir kâğıt portföy tutar.

- **Başlangıç:** İlk çalıştırma günü. Başlangıç tarihi ve sermaye Drive'daki `gunluk/kagit_ayar.json` dosyasına kaydedilir; sonradan form değerleri değişse de geçmiş sonuçlar değişmez. *Sıfırla* seçeneği eski takibi arşivleyip yeniden başlatır.
- **Portföyler:** Üç bağımsız kâğıt portföy yan yana izlenir; her biri ayrı seçilebilir:
  - *Kırılım (4 ATR hedef)*: varsayılan kurallar.
  - *Kırılım (hedefsiz)*: çıkış yalnız stop, iz süren stop ve süre sınırıyla. Sağlamlık testlerinde daha iyi sonuç verdi; canlı veride doğrulanması için ayrı izlenir.
  - *Ucuz + rejim (hedefsiz)*: teknik sinyal kullanmaz; temel filtreden geçen hisseye piyasa olumluyken girer. Teknik sinyalin katkısını ölçmek için kıyas portföyüdür.
  - *Kırılım + kalite ≥ 70 (hedefsiz)* ve *Ucuz + hisse trendi (hedefsiz)*: 6 Aralık 2026'da, geçmiş sonuçlarına bakılmadan tanımlanan ileriye dönük test adaylarıdır. Geçmiş veride ayarlanmadıkları için yalnız gelecek veriyle değerlendirilirler; kuralları değiştirilmez, değişiklik yeni portföy olarak eklenir.
- **Kurallar:** Sinyaller temel filtre, piyasa rejimi, giriş, stop, iz süren stop, hedef, süre sınırı ve portföy sınırları dahil backtest ile aynı kodla simüle edilir.
- **Günlük çıktı:** Yarın alınacak hisseler ve önerilen lot, açık pozisyonlar ve yarınki stop seviyeleri, kapanan işlemler, portföy değeri ve XU100 kıyası. Excel raporu `raporlar/kagit_takip_<tarih>.xlsx` dosyasına yazılır.
- **Dürüstlük kaydı:** Her sinyalin ilk görüldüğü an `gunluk/kagit_gunlugu.csv` dosyasına yazılır. Defter sinyal günü çalıştırılmadıysa sinyal *sonradan* diye işaretlenir ve değerlendirmeye katılmaz.
- **Değerlendirme:** Zamanında kaydedilen kapanmış işlemler, backtest'in örneklem dışı işlemleriyle karşılaştırılır. Aynı sayıda işlem için ortalama R'nin %5-%95 aralığı yeniden örnekleme ile hesaplanır.

| Durum | Koşul (ayarlanabilir) | Anlamı |
|---|---|---|
| Yetersiz örnek | 20'den az kapanan işlem | Sonuç büyük ölçüde şanstır; karar verilmez |
| Beklentinin altında | Ortalama R, beklenen aralığın altında | Gerçek parayla başlamayın; nedeni inceleyin |
| Backtest ile uyumlu | Aralık içinde | Takibe devam |
| Geçiş ölçütleri sağlandı | En az 30 işlem, kâr faktörü ≥ 1,2, endekse göre pozitif fazla getiri | Küçük ölçekte gerçek para düşünülebilir |

Piyasa rejimi olumsuzken yeni sinyal oluşmaz; bu dönemde kâğıt portföy boş kalabilir. Kırılım stratejisi temel filtreyle backtest'te yılda 1 ile 46 arasında (2016-2026 ortalaması 25 civarı) işlem üretti. Bu nedenle 20-30 işlemlik bir örneklem genellikle bir yıl kadar, olumsuz piyasa döneminde daha uzun sürer.

### Sağlamlık testleri
Backtest defterinin 7. adımında istenen testler işaretlenerek seçilir. Sonuçlar `raporlar/saglamlik_<tarih>.xlsx` dosyasına da yazılır.

| Test | Sorduğu soru | Nasıl |
|---|---|---|
| Rastgele giriş kıyası | Sinyal, rastgele girişten iyi mi? | Her işlem için aynı hissede, aynı yılda, aynı uygunluk koşullarında rastgele gün seçilir ve aynı çıkış kurallarıyla simüle edilir. p değeri Holm yöntemiyle çoklu denemeye göre düzeltilir. |
| Bootstrap güven aralığı | Sonuç şanstan ayırt edilebiliyor mu? | İşlemler 5000 kez yeniden örneklenir; ortalama R, isabet, kâr faktörü ve fazla getiri için %90 aralık. |
| Parametre duyarlılığı | Sonuç parametre seçimine mi bağlı? | 4 stop × 4 hedef ATR çarpanı ızgarası. |
| Maliyet stres testi | Gerçek işlem maliyetleri daha yüksekse? | Komisyon ve kayma 1, 2 ve 3 katı. |
| Yürüyen pencere testi | Parametreler geçmişe bakarak seçilseydi? | Her yıl, yalnız o yıldan önce kapanan işlemlere göre en iyi kombinasyon seçilir ve o yıl uygulanır. |
| Dönem ve piyasa yönü | Sonuç birkaç iyi yıldan mı geliyor? | Yıllara ve XU100'ün son 6 aylık yönüne göre kırılım. |

Hayatta kalma yanlılığı zamanında evrenle azaltılmıştır (yukarıya bakın).

### Bilinen sınırlamalar
- **Hayatta kalma yanlılığı (azaltıldı):** Zamanında evren kullanılır. Borsadan çıkmış 15 şirket (ör. Soda, Trakya Cam, Anadolu Cam, Kipa, Denizbank) verileriyle aday kümesine eklenmiştir; çıkış gününde pozisyon son fiyattan kapatılır. Tam liste kamuya açık bir kaynakta bulunamadığı için liste eksik olabilir. Evren resmî listenin tahminidir. "Güncel" evren seçilirse geçmiş sonuçlar olduğundan iyi görünür.
- **Enflasyon muhasebesi (TMS 29):** Veri kaynağı 2022 ve sonrası yıllık satırları sonradan yeniden düzenlenmiş rakamlarla tutar; bunlar açıklandıkları gün bilinmediği için kullanılmaz (`restated_annual_from`). Ara dönemlerde son 12 ay rakamı "yılbaşından beri ÷ şirketin 2022 öncesi tipik payı" olarak tahmin edilir. 2017–2021'de ölçülen hata: gelirde medyan %7, net kârda medyan ~%40 (1. çeyrekte ~%60). 1. çeyrek verisiyle hesaplanan F/K'ya tek başına güvenmeyin. Ara dönem rakamlarının da sonradan değiştirilip değiştirilmediği doğrulanamadı.
- **Nominal getiri yanıltıcıdır:** TL bazında getiri enflasyon nedeniyle şişkin görünür. Değerlendirmede *endekse göre fazla getiri* ve *USD bazında* sonuçlar esas alınmalıdır.
- **Nakit getirisi yaklaşıktır:** Politika faizinin sabit bir oranı kullanılır; gerçek fon getirisi, vergi ve masraflar zamanla değişir.
- **Ek göstergeler bilgi amaçlıdır:** Temettü verimi, PEG ve holding iskontosu ucuzluk skoruna katılmaz. Holding iskontosu yalnız borsadaki iştiraklerle hesaplanır ve pay oranları geçmiş için sabit varsayılır (`bist/extras.py`, `ayarlar/holding_paylari.csv`).
- **Kapsam:** Haber, yönetim kalitesi ve bilanço dipnotları değerlendirilmez.

## Yerel bilgisayarda çalıştırma (isteğe bağlı)

Python 3.10 veya üstü gerekir.

```bash
pip install "git+https://github.com/vvolkanbal/verbose-waddle.git@ccr-9f8e3eb9-tu6tz4"
```

```python
from bist import load_settings, pipeline
from bist.data.update import update_all

ayar = load_settings("BIST_Analiz")  # verinin saklanacağı klasör
update_all(ayar)
ctx = pipeline.build_context(ayar)
bt = pipeline.run_backtest(ctx)
tarama = pipeline.daily_scan(ctx, bt)
print(tarama["buy"])
print(pipeline.save_report(ctx, tarama, bt))
```

Defterler Jupyter'da da açılabilir. Kurulum ve Drive hücrelerini atlayıp `VERI_KLASORU` değişkenini yerel bir klasöre ayarlamanız yeterlidir.

## Geliştirme

```bash
pip install -e ".[test]"
pytest
```

| Modül | Görev |
|---|---|
| `bist/data/` | Kaynak bağdaştırıcıları, depolama, artımlı güncelleme, zamanında evren (`membership.py`) |
| `bist/fundamental.py` | TTM, çarpanlar, kalite ve ucuzluk skorları |
| `bist/technical.py` | Göstergeler (yalnız pandas) |
| `bist/strategies.py` | Al sinyali stratejileri ve piyasa rejimi |
| `bist/backtest.py` | İşlem simülasyonu, istatistikler, portföy |
| `bist/pipeline.py` | Uçtan uca akış, tarama, Excel raporu |
| `bist/paper.py` | Kâğıt üzerinde takip ve backtest beklentisiyle karşılaştırma |
| `bist/robustness.py` | Sağlamlık testleri |
| `bist/rates.py` | TCMB politika faizi tablosu ve nakit getirisi |
| `bist/otomatik.py` | Günlük otomatik çalıştırma ve RAPOR.md |
| `.github/workflows/gunluk.yml` | Zamanlanmış GitHub Actions iş akışı |
| `bist/changelog.py` | Geliştirme tarihçesi ve yetenek seviyeleri (CHANGELOG.md buradan üretilir) |
| `tools/make_notebooks.py` | Colab defterlerini üretir |
| `tools/make_changelog.py` | CHANGELOG.md dosyasını üretir |
| `bist/config.py` | Tüm ayarlar ve varsayılanlar |
