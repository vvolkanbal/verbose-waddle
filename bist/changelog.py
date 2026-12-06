"""Geliştirme tarihçesi ve yetenek seviyeleri.

Tek kaynak budur: ``CHANGELOG.md`` bu dosyadan üretilir (``python tools/make_changelog.py``)
ve defterler sürüm notlarını buradan gösterir.

Yetenek seviyeleri geliştiricinin değerlendirmesidir; ölçüt tablosu ``LEVELS``
içinde tanımlıdır ve her seviye için gerekçe yazılır.
"""

from __future__ import annotations

import pandas as pd

AREAS = {
    "veri": "Veri",
    "temel": "Temel analiz",
    "teknik": "Teknik sinyal",
    "backtest": "Backtest",
    "saglamlik": "Sağlamlık testleri",
    "takip": "İleriye dönük takip",
    "kullanim": "Kullanım ve raporlama",
}

LEVELS = {
    0: ("Yok", "Bu yetenek yok."),
    1: ("Başlangıç", "Kısmen var; önemli parçaları eksik."),
    2: ("İşlevsel", "Çalışıyor ve günlük kullanıma uygun; bağımsız doğrulaması yapılmadı."),
    3: ("Doğrulanmış", "Birim testleri ve/veya bağımsız kaynakla karşılaştırma ile sınandı."),
    4: ("İleri", "Doğrulanmış; ayrıca bilinen yanlılıklar (ör. hayatta kalma) giderilmiş."),
}

# 4. seviye ("İleri") için alan bazında ölçülebilir ölçütler. durum: "tamam", "kısmen", "eksik", "engelli"
# (dış veri/izin gerekir) veya "zaman" (yalnız zamanla sağlanır). Seviye 4 yalnız tüm ölçütler
# "tamam" olunca verilir; "engelli" kalan ölçüt varsa nedeni sınırlamalarda yazılır.
LEVEL4_CRITERIA = {
    "veri": [
        ("Fiyat ve net kâr bağımsız kaynakla karşılaştırıldı", "tamam"),
        ("Bilanço özdeşlikleri her çalıştırmada sınanıyor", "tamam"),
        ("Düzeltilmemiş kurumsal işlem sıçramaları otomatik yakalanıp düzeltiliyor", "tamam"),
        ("İkinci kaynakla düzenli (haftalık) örneklem karşılaştırması", "tamam"),
    ],
    "temel": [
        ("Mali tablo geleceğe bakması giderildi (TMS 29 yıllık satırları)", "tamam"),
        ("Son 12 ay tahmininin hata payı gerçek değeri bilinen yıllarda ölçüldü", "tamam"),
        ("Bankalarda özkaynak kârlılığına göre düzeltilmiş PD/DD", "tamam"),
    ],
    "teknik": [
        ("Sinyal, aynı hisse ve yılda rastgele girişten anlamlı iyi (Holm düzeltmeli p < 0,05)", "eksik"),
        ("Önceden kaydedilmiş ileriye dönük testte backtest ile uyumlu", "zaman"),
    ],
    "backtest": [
        ("Hayatta kalma yanlılığı: zamanında evren", "tamam"),
        ("Borsadan silinmiş şirketler evrende", "kısmen"),
        ("Likidite sınırı ve hacme bağlı kayma maliyeti", "tamam"),
        ("Temettü stopajı", "tamam"),
        ("Bağımsız denetimden geçti", "tamam"),
    ],
    "saglamlik": [
        ("Rastgele giriş, bootstrap, duyarlılık, maliyet, yürüyen pencere, dönem", "tamam"),
        ("Denenen tüm varyantlar için aşırı uyum olasılığı (PBO) ve düzeltilmiş Sharpe", "tamam"),
    ],
    "takip": [
        ("Karar kuralları önceden yazılı (işlem sayısı, kâr faktörü, endeks ve nakit karşılaştırması)", "tamam"),
        ("Kayıtların zamanı değiştirilemez biçimde tutuluyor (otomatik-rapor dalının git geçmişi)", "tamam"),
        ("En az bir portföyde 30 zamanında kaydedilmiş kapanan işlem", "zaman"),
    ],
    "kullanim": [
        ("Günlük çalışma tamamen otomatik", "tamam"),
        ("Rapor başında sağlık satırı (son veri, uyarı sayısı, faiz tablosu güncel mi)", "tamam"),
        ("Kâğıt portföyleri grafikle gösteren pano", "tamam"),
        ("PPK toplantısından sonra faiz tablosu eksikse uyarı", "tamam"),
    ],
}


def criteria_table() -> pd.DataFrame:
    return pd.DataFrame([{"Alan": AREAS[a], "Ölçüt": c, "Durum": d}
                         for a, cs in LEVEL4_CRITERIA.items() for c, d in cs])


RELEASES = [
    {
        "version": "0.1.0", "date": "2026-12-05 21:22", "title": "İlk çalışan sürüm",
        "added": [
            "BIST 100 listesi ve banka, sigorta, holding, GYO grupları Borsa İstanbul'dan otomatik alınır.",
            "İş Yatırım'dan 2014'ten bugüne günlük fiyat, hacim, piyasa değeri ve çeyreklik mali tablolar; artımlı güncelleme.",
            "TTM hesaplı F/K, PD/DD, FD/FAVÖK, FD/Satış; grup içi ve kendi geçmişine göre ucuzluk skoru; kalite skoru.",
            "Geleceğe bakmama: bilanço, dönem sonundan 60/75/130 gün sonra kullanılabilir sayılır.",
            "Üç teknik strateji (trend dönüşü, kırılım, trendde geri çekilme) ve XU100 200 günlük ortalama rejim filtresi.",
            "Backtest: ertesi gün AOF'tan giriş, ATR stop, iz süren stop, hedef, süre sınırı, tavan/taban kilidi, maliyetler.",
            "Örneklem içi (2016-2022) / dışı (2023+) ayrımı, endekse göre fazla getiri, temel filtreli/filtresiz kıyas.",
            "Sınırlı sermayeli portföy simülasyonu; TL, XU100 ve USD bazında karşılaştırma.",
            "Google Colab defterleri (günlük tarama, backtest), Excel raporu, sinyal günlüğü.",
        ],
        "fixed": [],
        "levels": {
            "veri": (3, "Çarpanlar İş Yatırım'ın yayımladıklarıyla karşılaştırıldı: medyan sapma F/K %0,3, PD/DD %2,7."),
            "temel": (2, "Sanayi şirketlerinde doğru; bankalarda F/K, azınlık payı nedeniyle sapıyordu."),
            "teknik": (2, "Göstergeler birim testli; strateji parametreleri önceden sabit, sinyal değeri henüz sınanmadı."),
            "backtest": (3, "İşlem kuralları birim testli; maliyet, kilit ve örneklem dışı ayrımı var. Hayatta kalma yanlılığı var."),
            "saglamlik": (1, "Yalnız örneklem içi/dışı ayrımı ve filtreli/filtresiz kıyas."),
            "takip": (0, "Yok."),
            "kullanim": (2, "Colab defterleri ve Excel raporu."),
        },
    },
    {
        "version": "0.1.1", "date": "2026-12-05 21:42", "title": "Banka hesapları ve endeks kıyası düzeltmeleri",
        "added": ["Rejim olumsuzken, filtre olmasaydı oluşacak sinyaller bilgi amaçlı gösterilir."],
        "fixed": [
            "Bankalarda kâr ve özsermaye ana ortaklık payıyla hesaplanır (ör. ISCTR F/K 3,3 yerine 4,5; İş Yatırım 4,6).",
            "Endeks getirisi eşlemesi tekrarlı tarihlerde hata veriyordu.",
            "Dört dönemden az isteklerde eksik gelen son çeyrek mali tabloları artık indirilir.",
        ],
        "levels": {
            "temel": (3, "Banka düzeltmesiyle dört çarpan tüm gruplarda İş Yatırım ile tutarlı."),
        },
    },
    {
        "version": "0.2.0", "date": "2026-12-05 23:57", "title": "Kâğıt üzerinde takip",
        "added": [
            "Günlük tarama defterine kâğıt portföy: ilk çalıştırma gününden itibaren kırılım sinyalleri backtest kurallarıyla izlenir.",
            "Yarın alınacaklar ve önerilen lot, açık pozisyonlar ve yarınki stop, kapanan işlemler, XU100 kıyası.",
            "Dürüstlük kaydı: sinyal günü kaydedilmeyen işlemler 'sonradan' işaretlenir ve değerlendirmeye katılmaz.",
            "Backtest beklentisiyle karşılaştırma ve dört durumlu karar: yetersiz örnek, beklentinin altında, uyumlu, geçiş ölçütleri sağlandı.",
        ],
        "fixed": [],
        "levels": {
            "takip": (2, "Çalışıyor ve birim testli; canlı piyasada henüz işlem birikmedi."),
        },
    },
    {
        "version": "0.3.0", "date": "2026-12-06 00:18", "title": "Sağlamlık testleri ve geliştirme tarihçesi",
        "added": [
            "Backtest defterinde seçilebilir altı sağlamlık testi: rastgele giriş kıyası, bootstrap güven aralığı, "
            "parametre duyarlılığı, maliyet stres testi, yürüyen pencere testi, dönem ve piyasa yönü kırılımı.",
            "Çoklu deneme düzeltmesi (Holm) rastgele giriş testine eklendi.",
            "Geliştirme tarihçesi ve yetenek seviyeleri; defterlerin başında gösterilir.",
            "Kâğıt üzerinde takip günlük tarama defterinde açılıp kapatılabilir.",
        ],
        "fixed": [],
        "findings": [
            "Rastgele giriş kıyası: aynı hisse, aynı yıl ve aynı uygunluk günlerinde rastgele girişler, kırılım sinyaline "
            "yakın sonuç verdi (ort. R tüm dönem 0,45'e 0,45; örneklem dışı 0,47'ye 0,38; düzeltilmiş p 0,74). "
            "Getirinin büyük kısmı giriş sinyalinden değil, temel filtre, piyasa rejimi ve çıkış kurallarından geliyor.",
            "Trendde geri çekilme rastgele girişten kötü; trend dönüşü örneklem dışında rastgeleden iyi değil.",
            "Parametre duyarlılığı: kırılımda 16 stop/hedef kombinasyonunun tamamında kâr faktörü 1'in üstünde; sonuç parametreye bağlı değil.",
            "Hedefsiz çıkış (yalnız iz süren stop) üç stratejide de daha yüksek kâr faktörü verdi; yürüyen pencere testi de "
            "her yıl hedefsiz çıkışı seçti. Varsayılan 4 ATR hedef kazançları erken kesiyor olabilir.",
            "Maliyet 2 katında kırılım kârlı kalıyor (örneklem dışı PF 1,67); diğer iki strateji başa baş.",
        ],
        "levels": {
            "teknik": (2, "Göstergeler birim testli. Rastgele giriş testine göre giriş sinyallerinin katkısı istatistiksel olarak anlamlı değil."),
            "saglamlik": (3, "Altı yöntem birim testli. Hayatta kalma yanlılığı düzeltmesi geçmiş endeks listesi gerektirdiği için yok."),
            "kullanim": (3, "Defter uçtan uca otomatik çalıştırılarak sınandı; sürüm notları ve seçilebilir yöntemler."),
        },
    },
    {
        "version": "0.4.0", "date": "2026-12-06 00:27", "title": "Üç kâğıt portföy ve teknik sinyalsiz kıyas stratejisi",
        "added": [
            "Kâğıt üzerinde takip üç bağımsız portföyle yan yana yürür: kırılım (4 ATR hedef), kırılım (hedefsiz), "
            "ucuz + rejim (hedefsiz, teknik sinyalsiz). Her biri ayrı seçilebilir ve kendi günlüğünü tutar.",
            "Yeni kıyas stratejisi 'Ucuz + rejim': teknik sinyal kullanmadan, ucuz hisseye piyasa olumluyken girer; "
            "backtest defterinde seçilebilir. Günlük taramada varsayılan olarak kapalıdır.",
            "Kâğıt portföylerin karşılaştırma tablosu; kapasite nedeniyle alınmayan sinyaller ayrıca sayılır.",
        ],
        "fixed": [],
        "findings": [
            "İşlem bazında (temel filtreli, örneklem dışı) kırılım, teknik sinyalsiz kurala göre belirgin iyi: "
            "ort. R 0,47'ye 0,12 (4 ATR hedef), 0,92'ye 0,26 (hedefsiz). Rastgele giriş testiyle birlikte okununca, "
            "kırılımın katkısı girişin günü değil, hangi hisse ve dönemde işlem açılacağının seçimi.",
            "Temel filtre değer katıyor: teknik sinyalsiz kural filtresiz uygulandığında örneklem dışı endekse göre "
            "fazla getiri negatife dönüyor (hedefsizde +0,57'den -0,27'ye).",
            "Portföy düzeyinde (2023'te sıfırdan başlayan portföy) hiçbir varyant XU100'ü geçmedi: yıllık kırılım %7-9, "
            "ucuz + rejim hedefsiz %17,8; XU100 %18,2. Kırılım portföyü sermayenin yalnız %17-22'sini kullanıyor.",
            "Boşta bekleyen nakit faiz kazanmadığı için düşük doluluklu kırılım portföyü TL bazında olduğundan çok kötü görünüyor; "
            "nakit getirisi eklenmeden portföy kıyası adil değil.",
            "Hedefsiz çıkış portföy düzeyinde dört karşılaştırmanın üçünde en büyük düşüşü azalttı ve Sharpe oranını artırdı; kırılımın 2023 sonrası portföyünde fark yok.",
        ],
        "levels": {
            "takip": (2, "Üç portföy yan yana; canlı piyasada henüz işlem birikmedi."),
        },
    },
    {
        "version": "0.5.0", "date": "2026-12-06 00:38", "title": "Boştaki nakde faiz getirisi",
        "added": [
            "Portföy simülasyonlarında ve kâğıt portföylerde boştaki nakit, TCMB politika faizinin %85'i kadar getiri kazanır "
            "(oran ve açma/kapama defter ayarlarında).",
            "2016'dan bugüne politika faizi tablosu (TCMB PPK kararları; Haziran 2018 öncesi yaklaşık fonlama maliyeti). "
            "Yeni kararlar Drive'da ayarlar/faiz.csv dosyasına eklenebilir; tablo eskiyince uyarı verilir.",
            "Portföy özetlerinde ve grafiklerde aynı dönemde yalnız nakitte durmanın getirisi kıyas olarak gösterilir.",
        ],
        "fixed": [
            "Önceki sürümlerde boştaki nakit getirisiz varsayıldığı için düşük doluluklu portföyler (özellikle kırılım) "
            "TL bazında olduğundan çok kötü görünüyordu.",
        ],
        "findings": [
            "2023'te sıfırdan başlayan portföylerde yalnız nakitte durmak yıllık %30,9 getirdi; XU100 %18,2.",
            "Kırılım portföyü (nakit faizli) yıllık %33,7 (4 ATR hedef) ve %33,5 (hedefsiz); en büyük düşüş %-6,1 ile %-7,4. "
            "Nakdin yalnızca 3 puan kadar üstünde: getirinin çoğu sermayenin %80'inin boşta faiz kazanmasından geliyor.",
            "Ucuz + rejim portföyü 2023 sonrası nakdin altında kaldı (yıllık %21,8 ve %26,4); düşüşü XU100 kadar derin (%-30 ile %-35).",
            "2016'dan bugüne: kırılım hedefsiz yıllık %35,9, ucuz + rejim hedefsiz %37,8; XU100 %28,5, nakit %18,4.",
            "USD bazında 2023 sonrası yalnız kırılım portföyü pozitif (yaklaşık +%15); XU100 %-29.",
        ],
        "levels": {
            "backtest": (3, "Nakit getirisi eklendi; maliyet, kilit, örneklem dışı ayrımı var. Hayatta kalma yanlılığı hâlâ var."),
        },
    },
    {
        "version": "0.6.0", "date": "2026-12-06 00:50", "title": "Her gün otomatik çalışma",
        "added": [
            "GitHub Actions ile her işlem günü sabahı (Salı-Cumartesi 05:50 TR) otomatik çalışma: veri güncelleme, tarama, "
            "üç kâğıt portföyün takibi ve rapor. Kullanıcının bilgisayarı veya Colab açık olmak zorunda değil.",
            "Sonuçlar depodaki otomatik-rapor dalına yazılır: RAPOR.md (telefondan okunabilir günlük özet), "
            "gecmis/ (her günün raporu), raporlar/ (son 20 günün Excel dosyaları), durum/ (kâğıt portföy günlükleri).",
            "Sabah çalıştığı için sinyal günü kaydı her gün 'zamanında' olur; kâğıt takibin değerlendirmesi kesintisiz birikir.",
        ],
        "fixed": [],
        "levels": {
            "kullanim": (3, "Günlük çalışma tamamen otomatik; Colab defterleri isteğe bağlı inceleme için."),
        },
    },
    {
        "version": "0.7.0", "date": "2026-12-06 02:17", "title": "Hayatta kalma yanlılığı düzeltmesi: zamanında evren",
        "added": [
            "Backtest artık her çeyrek, o tarihe kadarki verilerle seçilen BIST 100 benzeri evrenle yapılır: BIST Tüm'deki "
            "575 hisseden en likit 200'ü arasından piyasa değeri en büyük 100 hisse. İçinde bulunulan çeyrekte resmî liste kullanılır.",
            "Ucuzluk sıralaması ve sinyaller her gün o günkü evrenle sınırlanır. Günlük tarama bugünkü resmî BIST 100 ile devam eder.",
            "Defterlerde evren seçimi (zamanında / güncel). Varsayılan zamanında.",
        ],
        "fixed": [
            "Backtest bugünkü BIST 100 listesiyle yapıldığı için geçmişte endeksten düşen hisseler dışarıda kalıyor ve sonuçlar şişiyordu.",
        ],
        "findings": [
            "Tahmin kuralı içinde bulunulan çeyrekte resmî listeyle 72/100 örtüşüyor (yalnız hacme göre seçim 57/100). Fark büyük "
            "ölçüde halka açıklık oranından geliyor; bu veri yok. 2016'dan bu yana 44 çeyrekte 247 farklı hisse, çeyrek başına ortalama 7 değişim.",
            "Yanlılık belirgin: zamanında evrende bugün BIST 100'de olmayan hisselerdeki kırılım işlemleri 2023 sonrası kâr faktörü 0,73 "
            "ve işlem başına endekse göre %-5,2; bugünkü üyelerde 1,79 ve %+1,0.",
            "Kırılım örneklem dışı: kâr faktörü 1,85'ten 1,58'e, işlem başına fazla getiri %+1,27'den %+0,16'ya düştü.",
            "Portföy (nakit faizli): kırılım hedefsiz 2016+ yıllık %35,9'dan %24,5'e (XU100 %28,5, nakit %18,4); 2023+ %33,5'ten %26,5'e "
            "(nakit %30,9). USD bazında 2023+ kırılım %-1 ile %-8 arası (XU100 %-29).",
            "Düzeltilmiş sonuçlarla hiçbir strateji 2016'dan bu yana XU100'ü ve 2023'ten bu yana nakdi belirgin biçimde geçmiyor. "
            "Kırılımın kalan avantajı düşük düşüş (2023+ %-6 ile %-8; XU100 %-30).",
        ],
        "levels": {
            "backtest": (3, "Hayatta kalma yanlılığı büyük ölçüde azaltıldı; kotasyondan çıkan şirketlerin verisi olmadığı ve "
                            "evren resmî listenin tahmini olduğu için tam giderilmedi."),
            "teknik": (2, "Düzeltilmiş evrende kırılımın endekse göre fazla getirisi sıfıra yakın; diğer stratejiler negatif."),
        },
    },
    {
        "version": "0.8.0", "date": "2026-12-06 21:37", "title": "İleriye dönük test adayları",
        "added": [
            "İki yeni kâğıt portföy: 'Kırılım + kalite ≥ 70 (hedefsiz)' ve 'Ucuz + hisse trendi (hedefsiz)'. Kurallar geçmiş "
            "sonuçlarına bakılmadan önce sabitlendi ve yalnız gelecek veriyle değerlendirilecek (geçmiş veride aşırı uyumu önlemek için).",
            "Yeni strateji 'Ucuz + hisse trendi': kapanış ve SMA50, SMA200'ün üstündeyken ucuz hisseye girilir; backtest defterinde de seçilebilir.",
        ],
        "fixed": [],
        "levels": {
            "takip": (2, "Beş kâğıt portföy yan yana; iki tanesi önceden kaydedilmiş ileriye dönük test adayı."),
        },
    },
    {
        "version": "0.9.0", "date": "2026-12-06 22:19", "title": "Bağımsız denetim düzeltmeleri",
        "added": [
            "Yeni ayar `restated_annual_from` (varsayılan 2022): enflasyon muhasebesiyle sonradan yeniden düzenlenmiş "
            "yıllık bilanço satırları atılır, ara dönemlerde son 12 ay rakamı yılbaşından beri olan rakam × 12 / ay olarak hesaplanır. "
            "0 verilirse eski davranış.",
            "Elle kontrol tablosu (docs/elle_kontrol_2026-12.md): 10 hissenin temel rakamları ve KAP'ta nasıl doğrulanacağı.",
        ],
        "fixed": [
            "KRİTİK: Giriş günü stop olan işlem portföy simülasyonunda hiç kapanmıyordu; zarar yazılmıyor, pozisyon "
            "sonsuza kadar açık kalıp yer tutuyordu. Portföy getirisi ve düşüşü bu nedenle yanlıştı (kâğıt takip dahil).",
            "KRİTİK: Artımlı veri güncellemesinde, iki güncelleme arasında temettü/bedelsiz/bölünme olursa eski ve yeni "
            "düzeltilmiş fiyatlar karışıp sahte fiyat sıçraması oluşuyordu. Örtüşen günlerde fiyat değişmişse artık tüm geçmiş yeniden indirilir.",
            "Geleceğe bakma: Veri kaynağı 2022 ve sonrası yıllık satırları, sonraki yıl enflasyona göre yeniden düzenlenmiş "
            "rakamlarla tutuyor (2022 özkaynağı medyan ~2,7 kat şişkin, sonraki 1. çeyrekte geri düşüyor). Bu rakamlar "
            "açıklandıkları gün bilinmiyordu; artık kullanılmıyor.",
            "İşlem görmeyen günler (hacim 0, en düşük/en yüksek 0; ör. işlem yasağı) sahte stop tetikliyor ve ATR'yi şişiriyordu; artık atılıyor.",
            "Yürüyen pencere testi parametreyi ortalama R ile seçiyordu; R stop genişliğine bağlı olduğu için hep en dar "
            "stop seçiliyordu. Artık ortalama işlem getirisiyle seçilir.",
            "Rastgele giriş testinde sinyalin ortalama R'si rastgele girişlerin ortalamasının altındayken de 'biraz iyi' yazılıyordu; düzeltildi.",
            "Nakit getirisi: politika faizi basit faizdir; artık günlük bileşik işletilir (önceden yıllık bileşik sayılıp "
            "düşük hesaplanıyordu; %50 faizde 1,50 yerine 1,65 kat).",
        ],
        "findings": [
            "Düzeltmelerden sonra (zamanında evren, kırılım, hedefsiz): 2016+ yıllık %29,2; XU100 %28,5; nakit %20,9; "
            "en büyük düşüş %-12 (XU100 %-30). 2023+: yıllık %37,3; nakit %36,9; XU100 %18,2. Nakde karşı fark küçük ve belirsiz.",
            "Rastgele giriş testi (kırılım, hedefsiz, örneklem dışı): sinyalin ortalama R'si 0,98, aynı hisse ve yılda rastgele "
            "girişlerin 0,90; fark anlamlı değil (p=0,38). Endekse göre fazla getiri rastgele girişlerde daha yüksek. Getiri "
            "kırılım sinyalinden çok ucuzluk ve rejim filtresi, hedefsiz çıkış ve nakit getirisinden geliyor.",
            "Son 12 ay tahmini, şirketin 2022 öncesi yıllardaki mevsimsel gelir dağılımıyla yapılır (ör. dördüncü çeyreği güçlü şirketlerde 9 ay × 4/3 yanıltır).",
            "Bağımsız denetim fiyat verisini Yahoo ile karşılaştırdı (6 hisse, ~500 gün): günlük getiri farkı medyan %0,0002 veya altında.",
            "Kalan bilinen sınırlamalar: ara dönem rakamlarının da sonradan düzeltilip düzeltilmediği doğrulanamadı; "
            "yıllıklandırılan son 12 ay rakamı mevsimselliği yok sayar; borsadan silinmiş şirketler evrende yok.",
        ],
        "levels": {
            "veri": (3, "Fiyat verisi bağımsız kaynakla doğrulandı; düzeltme değişikliği ve işlem görmeyen günler yakalanıyor."),
            "backtest": (3, "Bağımsız denetimde bulunan muhasebe hatası düzeltildi; mali tablo geleceğe bakması giderildi."),
        },
    },
    {
        "version": "0.10.0", "date": "2026-12-06 22:36", "title": "Temettü verimi, PEG ve holding iskontosu",
        "added": [
            "Temettü verimi (son 12 ay): fiyat verisindeki düzeltme katsayısından, ek kaynak gerekmeden ve zamanında hesaplanır. "
            "Bedelsiz/bedelli gibi sermaye işlemleri ayıklanır. Nakit akış tablosundaki ödenen temettülerle tutarlı çıktı "
            "(ör. TUPRS %5,1 / %6,3, ISMEN %12,8 / %15,4; tablo azınlık paylarına ödenenleri de içerdiği için biraz yüksektir).",
            "PEG (USD): F/K ÷ USD bazında yıllık kâr büyümesi (%); yalnız büyüme en az %5 ise.",
            "Holding iskontosu (yalnız borsadaki iştirakler) ve iskontonun son 3 yıldaki yüzdelik yeri: SAHOL ve KCHOL. "
            "Pay oranları kaynaklarıyla birlikte koddadır; `ayarlar/holding_paylari.csv` ile düzeltilebilir veya holding eklenebilir.",
            "Üçü de ucuzluk sıralamasında, Excel raporunda ('Holding iskontosu' sayfası) ve günlük RAPOR.md'de gösterilir.",
        ],
        "fixed": [],
        "findings": [
            "Bu göstergeler bilgi amaçlıdır; ucuzluk skoruna ve stratejilere katılmadı. Geçmiş veride denenip iyi görüneni "
            "seçmek aşırı uyum riski taşır; eklenmeleri ileriye dönük test olarak ayrıca karar gerektirir.",
            "Holding iskontosu yayımlanan NAD iskontolarından düşüktür (ör. SAHOL ~%38, şirket sunumunda ~%57): halka açık "
            "olmayan iştirakler ve holdingin net nakdi dahil değildir. Seviyesinden çok kendi geçmişine göre konumu anlamlıdır.",
            "KCHOL'da ARCLK ve YKBNK payları doğrulanmadı; KAP ortaklık yapısından kontrol edilmeli.",
        ],
        "levels": {
            "temel": (3, "Çarpanlara temettü verimi, PEG ve holding iskontosu eklendi; mali tablo geleceğe bakması giderildi."),
        },
    },
    {
        "version": "0.10.1", "date": "2026-12-06 22:44", "title": "Temel veri doğrulaması",
        "added": [
            "Bilanço özdeşliği sınaması her çalıştırmada yapılır (aktif = pasif; ana ortaklık + azınlık = toplam özkaynak). "
            "Tutmazsa veri uyarısı verilir; program yanlış satır okuyorsa bu yakalanır.",
        ],
        "fixed": [
            "Holding payları: YKBNK %61,17 (Yapı Kredi ortaklık yapısı sayfası), ARCLK %48,53 (KAP bağlı ortaklıklar tablosu; tarih doğrulanamadı).",
        ],
        "findings": [
            "10 hissenin 2026/9 ana ortaklık net kârı bağımsız kaynaklarla karşılaştırıldı: 10/10 tuttu (fark %0,5'in altında).",
            "Bilanço özdeşlikleri veri setindeki 14.273 dönemin 14.272'sinde tuttu; 2026/9 döneminde hepsi.",
            "Özkaynak rakamları haberlerde yayımlanmadığı için bağımsız kaynakla doğrudan karşılaştırılamadı; KAP'ın "
            "veri servislerine bu ortamdan erişim izni yok.",
        ],
        "levels": {
            "veri": (3, "Fiyat ve net kâr bağımsız kaynaklarla doğrulandı; bilanço özdeşlikleri her çalıştırmada sınanıyor."),
        },
    },
    {
        "version": "0.11.0", "date": "2026-12-06 22:57", "title": "4. seviye ölçütleri",
        "added": [
            "Her yetenek alanı için ölçülebilir 4. seviye ölçütleri ve durumları (CHANGELOG.md'de tablo).",
            "Kâğıt takipte önceden kaydedilmiş ek karar kuralı: işlem ölçütleri sağlansa bile portföy aynı dönemde "
            "nakdin gerisindeyse 'NAKDİ GEÇEMEDİ' denir, geçiş verilmez.",
        ],
        "fixed": [],
        "levels": {},
    },
    {
        "version": "0.12.0", "date": "2026-12-06 23:00", "title": "Aşırı uyum ölçümü",
        "added": [
            "Yeni sağlamlık yöntemi 'asiri_uyum': denenen tüm varyantlar (strateji × stop × hedef) üzerinden backtest aşırı "
            "uyum olasılığı (PBO, CSCV yöntemi) ve en iyi varyant için çoklu denemeye göre düzeltilmiş Sharpe (DSR). "
            "Getiriler aynı tutma süresindeki nakit getirisine göre ölçülür. Backtest defterinde seçilebilir.",
            "Ayar `trials_tried`: geliştirme boyunca denenen toplam yapılandırma sayısı düzeltmeye eklenebilir.",
        ],
        "fixed": [],
        "findings": [
            "80 varyant (5 strateji × 16 stop/hedef), 2016-2026, nakde göre: PBO 0,21 (geçmişte en iyi görünenin yeni dönemde "
            "ortalamanın altında kalma olasılığı düşük-orta). Sıralama tutarlı: en iyiler hep 'Ucuz + rejim' ve 'Ucuz + hisse "
            "trendi'; 'Trend dönüşü' hep en kötü.",
            "Ama en iyi varyantın nakde göre yıllık Sharpe'ı 0,82, 80 denemede şansla ulaşılabilecek eşik 0,89: DSR 0,40 "
            "(200 deneme varsayımıyla 0,23). Nakde göre fazla getiri şanstan ayırt edilemiyor.",
            "Yalnız 2023+ döneminde seçilen varyantın örneklem dışı Sharpe'ı medyanda ~0; ayrımların yarısında negatif.",
            "Sonuç: Strateji ailesi seçimi tutarlı, ama nakde karşı kanıtlanmış bir üstünlük yok. Gerçek para için ileriye "
            "dönük kanıt şart.",
        ],
        "levels": {
            "saglamlik": (4, "Yedi yöntem; aşırı uyum olasılığı ve çoklu denemeye göre düzeltilmiş Sharpe nakde göre ölçülüyor."),
        },
    },
    {
        "version": "0.13.0", "date": "2026-12-06 23:18", "title": "Gerçekçi maliyetler ve borsadan çıkan şirketler",
        "added": [
            "Temettü stopajı (%15): elde tutarken hak kullanımı gelen temettünün vergisi getiriden düşülür.",
            "Likidite sınırı: pozisyon 20 günlük medyan işlem hacminin en fazla %5'i (`max_adv_frac`).",
            "Piyasa etkisi maliyeti: günlük oynaklık × √(emir / günlük hacim) (`impact_k`); giriş ve çıkışta.",
            "Borsadan çıkmış 15 şirket (Soda, Trakya Cam, Anadolu Cam, Denizli Cam, Adana Çimento A/B/C, Aslan Çimento, "
            "Denizbank, İzocam, Kipa, Akfen Holding, Bank Asya, Pimaş, Transtürk) verileriyle zamanında evren aday kümesine "
            "eklendi; 10'u ilgili çeyreklerde evrene giriyor. Çıkış gününde açık pozisyon son fiyattan kapatılır.",
        ],
        "fixed": [
            "Zamanında evren seçiminde son günlerde işlem görmeyen veya bilinen çıkış tarihi geçmiş hisse seçilmez.",
        ],
        "findings": [
            "Yeni maliyetlerle (100 bin TL, hedefsiz): kırılım 2016+ yıllık %26,7 (önce %29,2), 2023+ %33,8 (nakit %36,9). "
            "Ucuz + rejim 2016+ %26,4 (önce %29,4); fark çoğunlukla stopajdan, çünkü ucuz hisseler yüksek temettü dağıtıyor.",
            "Kapasite: Ucuz + rejim 10 milyon TL sermayede 2016+ yıllık ~%20'ye (nakit düzeyi) iniyor; kırılım 50 milyon TL'de "
            "~%24. Küçük sermayede likidite kısıtı önemsiz.",
            "2023+ döneminde hiçbir strateji nakdi geçmiyor (nakit %36,9; en iyisi kırılım %33,8).",
            "Borsadan çıkan şirketlerin tam listesi bulunamadı: Borsa İstanbul faaliyet raporları yalnız sayı veriyor, KAP veri "
            "servisine bu ortamdan erişim yok. Bu ölçüt 'kısmen' kaldı; bu yüzden backtest 3. seviyede.",
        ],
        "levels": {
            "backtest": (3, "Stopaj, likidite sınırı ve piyasa etkisi eklendi; borsadan çıkan şirketlerin listesi eksik olduğu için 4 değil."),
        },
    },
    {
        "version": "0.14.0", "date": "2026-12-06 23:23", "title": "Son 12 ay tahmininin hatası ölçüldü; banka PD/DD'si",
        "added": [
            "Bankalar için 'ROE'ye göre PD/DD sapması': her gün banka kesitinde log(PD/DD)–ROE doğrusundan sapma. "
            "Raporda ayrı tablo ve Excel sütunu; yalnız bilgi amaçlı, ucuzluk skoruna girmez.",
        ],
        "fixed": [
            "Son 12 ay (TTM) tahmininde mevsimsel pay artık yıl sonu gelirine değil, gerçek TTM gelirine göre "
            "hesaplanıyor. Eski yöntem büyüyen şirketlerde TTM'yi sistematik olarak fazla tahmin ediyordu. "
            "Ucuz bayraklarının %0,34'ü değişti (Jaccard 0,985); kâğıt takip kuralları fiilen etkilenmedi.",
        ],
        "findings": [
            "TTM tahmin hatası, gerçek TTM'nin bilindiği 2017–2021 ara dönemlerinde (gelirde 3.468, net kârda 3.633 "
            "gözlem) ölçüldü. Gelir: medyan hata eski yöntem %10,4 / basit ay÷12 %8,1 / yeni %6,8; "
            "medyan sapma +%7,0 / +%2,3 / +%1,1.",
            "Net kâr tahmini şirket bazında çok gürültülü: medyan hata ~%40 (1. çeyrekte ~%60, 3. çeyrekte ~%24); "
            "işaret %14 oranında yanlış. Yöntem değişikliği bunu düzeltmiyor; kâr oynaklığından geliyor. Sonuç: "
            "özellikle 1. çeyrek verisiyle hesaplanan F/K'ya tek başına güvenilmemeli; ucuzluk skoru PD/DD ve "
            "diğer çarpanlarla birlikte bakıyor.",
            "Banka PD/DD sapmasının sonraki 6 ay getirisiyle sıra korelasyonu ortalama 0,07 (ham PD/DD 0,01); "
            "örtüşme düzeltmeli t ≈ 0,8, yani anlamlı değil. 2023+ döneminde daha güçlü (0,19) ama örneklem küçük "
            "(ayda ~9 banka).",
        ],
        "levels": {
            "temel": (4, "TMS 29 geleceğe bakması giderildi, TTM hata payı ölçülüp sapması düzeltildi, bankalar için "
                         "ROE'ye göre PD/DD eklendi. Sınır: net kâr TTM tahmini şirket bazında gürültülü."),
        },
    },
    {
        "version": "0.15.0", "date": "2026-12-06 23:27", "title": "Kurumsal işlem onarımı ve ikinci kaynak karşılaştırması",
        "added": [
            "Kurumsal işlem onarımı (`bist/data/clean.py`): düzeltilmiş kapanışta tek günde %25'ten büyük sıçrama "
            "ve ±3 gün içinde sermaye değişikliği varsa, kaynak düzeltmemişse ve sermaye oranı fiyatı açıklıyorsa "
            "geçmiş fiyatlar sermaye oranıyla düzeltilir; açıklamıyorsa (bedelli artırım) o günün getirisi sıfırlanır. "
            "Veri dosyası değişmez; her yüklemede yeniden yapılır. Onarımlar Excel'de 'Veri düzeltmeleri' sayfasında, "
            "son bir yıldakiler veri uyarılarında.",
            "İkinci kaynak karşılaştırması (`bist/data/crosscheck.py`): haftada bir, 3 sabit + 7 dönüşümlü hissenin son "
            "~1 aylık ham kapanışı Yahoo Finance ile karşılaştırılır; %1'den büyük fark uyarı olur. Kaynağa "
            "ulaşılamazsa çalışma durmaz, not düşülür. Sonuçlar `gunluk/ikinci_kaynak.csv`'de birikir.",
        ],
        "fixed": [],
        "findings": [
            "587 hissenin tüm geçmişinde sermaye değişikliğiyle birlikte 7 sahte sıçrama bulundu: POLHO 2025-09-16 "
            "(+%319, 5'e 1 ters bölünme; sermaye oranıyla düzeltildi, gerçek günlük getiri −%16), ERCB 2022-01-13 "
            "(+%136), AKFGY 2021-08-03 (−%48), MERIT 2021-06-14 (+%41), FENER 2018-10-11 (+%33), GSRAY 2014-02-27 "
            "(+%48), TRNSK 2014-05-20 (−%30) — bunlarda sıçrama sıfırlandı. Kalan büyük hareketler yalnız sermaye "
            "değişmeyen, çok sığ işlem gören ISATR ve ISBTR'de.",
            "Varsayılan portföy simülasyonu değişmedi (onarılan günlerde işlem yoktu).",
            "İlk ikinci kaynak karşılaştırması (2026-12-06): 10 hisse × 23 gün, tüm kapanışlar birebir aynı.",
        ],
        "levels": {
            "veri": (4, "Bağımsız kaynak doğrulaması, bilanço özdeşlikleri, kurumsal işlem onarımı ve haftalık "
                        "ikinci kaynak karşılaştırması tamam."),
        },
    },
    {
        "version": "0.16.0", "date": "2026-12-06 23:32", "title": "Sağlık satırı, grafikler ve PPK uyarısı",
        "added": [
            "Rapor başında tek satırlık sağlık özeti: TAMAM / DİKKAT / SORUN; son veri tarihi, veri uyarısı sayısı, faiz "
            "tablosunun son kaydı ve sonraki PPK, son ikinci kaynak karşılaştırması. SORUN: veri 3 iş gününden eski "
            "veya hisselerin %10'undan fazlası alınamadı.",
            "Grafikler (`bist/pano.py`): kâğıt portföylerin değeri (XU100 ve nakitle, başlangıç = 100) ve backtest "
            "portföyü (logaritmik). `grafikler/` klasörüne yazılır ve RAPOR.md'de görünür.",
            "PPK takvimi (2026 tamamı ve 2027 ilk yarısı; `ayarlar/ppk.csv` ile genişletilebilir). Toplantının ertesi "
            "günü karar faiz tablosunda yoksa uyarı verilir; takvim biterse yeni tarihler istenir.",
        ],
        "fixed": [],
        "findings": [
            "Backtest portföy grafiği varsayılan strateji ayarının 2016+ döneminde XU100'ün ve nakdin altında "
            "kaldığını açıkça gösteriyor (100 → ~516; XU100 ~1.549, nakit ~793).",
        ],
        "levels": {
            "kullanim": (4, "Tamamen otomatik günlük çalışma, sağlık satırı, grafikler ve PPK uyarısı."),
        },
    },
    {
        "version": "0.17.0", "date": "2026-12-06 23:50", "title": "Kullanıcıdan bağımsız otomatik güncellemeler",
        "added": [
            "Politika faizi TCMB'den her gün otomatik alınır (`bist/data/tcmb.py`). Okunan tablo, bilinen 2018+ "
            "kararların en az %90'ıyla (±3 gün) tutmazsa kullanılmaz ve uyarı verilir. Toplantıdan sonra teyit "
            "edilen faiz, değişmemiş olsa da güncel sayılır; elle satır eklemek gerekmez.",
            "Holding iştirak payları haftada bir iştiraklerin ortaklık yapısından (İş Yatırım şirket kartı) doğrulanır; "
            "değişen pay otomatik güncellenir (`ayarlar/holding_paylari_oto.csv`). Dolaylı paylar için aracı şirket "
            "katsayıları kullanılır (Koç Finansal Hizmetler, Enerji Yatırımları).",
            "Borsadan çıkışların otomatik saptanması: BIST Tüm listesinden düşen hisse, son işlem günüyle "
            "`ayarlar/borsadan_cikanlar.csv`'ye yazılır ve zamanında evrende kullanılır; listeye dönerse silinir.",
            "Fiyat güncelliği: piyasa verisi beklenen işlem gününden geride ise 10 dk arayla iki kez beklenip yeniden "
            "indirilir; son 30 günde geride kalan hisseler tüm geçmişleriyle yeniden indirilir.",
            "Raporda 'Bugün otomatik güncellenenler' satırı ve 'Veri güncelliği' tablosu (fiyat, mali tablo, faiz, "
            "holding payları, ikinci kaynak, borsadan çıkanlar).",
        ],
        "fixed": [
            "Eski fiyat uyarısı artık 7 gün değil, hesaplama gününden geride kalan her hisse için ve tarihleriyle verilir.",
            "Yerleşik holding payları ortaklık yapısıyla güncellendi: AKBNK %40,75, FROTO %39,32; ARCLK %48,53 doğrulandı.",
        ],
        "findings": [
            "İlk otomatik pay doğrulaması: 12 payın 10'u ortaklık yapısından doğrulandı. AKCNS ve BRSAN'da Sabancı'nın "
            "payı ortak girişim üzerinden olduğu için otomatik doğrulanamıyor; yerleşik değer kullanılıyor.",
            "TCMB okuyucusu geliştirme ortamından sınanamadı (erişim kapalı); yapısı bilinen kararlarla doğrulanmadan "
            "veri kullanılmayacak biçimde yazıldı. İlk günlük çalışmanın 'Veri güncelliği' tablosu sonucu gösterecek.",
        ],
        "levels": {},
    },
]

PLANNED = [
    "Resmî geçmiş BIST 100 bileşen listeleriyle (KAP dönem değişikliği duyuruları) evren tahmininin doğrulanması.",
    "Holding iskontosuna halka açık olmayan iştirakler ve holding net nakdi; diğer holdingler (DOHOL, AGHOL, ALARK).",
    "PPK kararlarının faiz tablosuna otomatik eklenmesi.",
]


def current_version() -> str:
    return RELEASES[-1]["version"]


def levels_table() -> pd.DataFrame:
    """Sürüm × yetenek alanı seviye tablosu (önceki sürümün seviyesi devralınır)."""
    state, rows = {}, []
    for r in RELEASES:
        for k, (lvl, _) in r["levels"].items():
            state[k] = lvl
        rows.append({"Sürüm": r["version"], "Tarih (TR)": r["date"], **{AREAS[k]: state.get(k, 0) for k in AREAS}})
    return pd.DataFrame(rows).set_index("Sürüm")


def current_levels() -> pd.DataFrame:
    """Güncel seviye, adı ve en son gerekçesi."""
    out = {}
    for r in RELEASES:
        for k, (lvl, why) in r["levels"].items():
            out[k] = (lvl, why, f"{r['version']} ({r['date']})")
    return pd.DataFrame([{"Alan": AREAS[k], "Seviye": out[k][0], "Seviye adı": LEVELS[out[k][0]][0],
                          "Gerekçe": out[k][1], "Son değişim": out[k][2]} for k in AREAS if k in out])


def release_markdown(r: dict) -> str:
    lines = [f"### {r['version']} — {r['title']} ({r['date']} TR)"]
    if r["added"]:
        lines.append("**Eklenenler**")
        lines += [f"- {x}" for x in r["added"]]
    if r["fixed"]:
        lines.append("**Düzeltmeler**")
        lines += [f"- {x}" for x in r["fixed"]]
    if r.get("findings"):
        lines.append("**Bulgular**")
        lines += [f"- {x}" for x in r["findings"]]
    if r["levels"]:
        lines.append("**Yetenek seviyesi değişimi**")
        lines += [f"- {AREAS[k]}: {lvl} ({LEVELS[lvl][0]}) — {why}" for k, (lvl, why) in r["levels"].items()]
    return "\n".join(lines)


def _md_table(df: pd.DataFrame, index: bool = True) -> str:
    cols = ([df.index.name or ""] if index else []) + list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for idx, row in df.iterrows():
        vals = ([str(idx)] if index else []) + [str(v) for v in row]
        out.append("| " + " | ".join(vals) + " |")
    return "\n".join(out)


def to_markdown() -> str:
    parts = [
        "# Geliştirme tarihçesi",
        "",
        "Bu dosya `bist/changelog.py` dosyasından üretilir; elle düzenlemeyin. Tarih ve saatler Türkiye "
        "saatidir (sürümün depoya gönderildiği an).",
        "",
        "## Yetenek seviyeleri",
        "",
        "Seviyeler geliştiricinin değerlendirmesidir. Ölçütler:",
        "",
        _md_table(pd.DataFrame([{"Seviye": k, "Ad": v[0], "Ölçüt": v[1]} for k, v in LEVELS.items()]), index=False),
        "",
        "### Güncel durum",
        "",
        _md_table(current_levels(), index=False),
        "",
        "### 4. seviye ölçütleri",
        "",
        "Bir alan ancak tüm ölçütleri *tamam* olunca 4. seviyeye çıkar. *zaman*: yalnız ileriye dönük "
        "kanıt birikince sağlanır; *engelli*: dış veri veya izin gerekir.",
        "",
        _md_table(criteria_table(), index=False),
        "",
        "### Sürümlere göre gelişim",
        "",
        _md_table(levels_table()),
        "",
        "## Sürümler",
        "",
    ]
    for r in reversed(RELEASES):
        parts += [release_markdown(r), ""]
    parts += ["## Planlananlar", ""] + [f"- {x}" for x in PLANNED] + [""]
    return "\n".join(parts)


def show(n_releases: int = 1):
    """Defterde sürüm notlarını ve yetenek tablosunu gösterir."""
    from IPython.display import Markdown, display

    display(Markdown(f"**Sürüm {current_version()}**"))
    for r in list(reversed(RELEASES))[:n_releases]:
        display(Markdown(release_markdown(r)))
    display(Markdown("**Yetenek seviyeleri** (0 yok · 1 başlangıç · 2 işlevsel · 3 doğrulanmış · 4 ileri)"))
    display(levels_table())
