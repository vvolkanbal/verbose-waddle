# Elle kontrol tablosu — temel veriler (Faz 2)

## Doğrulama sonucu (2026-12-06, program tarafından yapıldı)

**9 aylık ana ortaklık net kârı — 10/10 tuttu.** Bağımsız kaynak: şirketlerin KAP
açıklamalarını aktaran haberler (Foreks, Bloomberg HT, CNBC-e, Endeks24 vb.).

| Kod | Program | Bağımsız kaynak | Sonuç |
|---|---:|---:|---|
| AKBNK | 46,0 | 45,95 | ✓ |
| ISCTR | 40,4 | 40,44 | ✓ |
| KCHOL | 56,4 | 56,4 | ✓ |
| SAHOL | 19,6 | 19,57 | ✓ (kaynaklar "net kâr" diyor; ana ortaklık ayrımı net değil) |
| THYAO | 80,3 | 80,33 | ✓ |
| TUPRS | 121,3 | 121,30 | ✓ |
| BIMAS | 26,2 | 26,15 | ✓ |
| FROTO | 19,3 | 19,26 | ✓ |
| EREGL | 11,1 | 11,14 | ✓ |
| ASELS | 26,5 | 26,47 | ✓ |

**Özkaynak — dolaylı sınandı.** Haberlerde özkaynak rakamı yayımlanmadığı için bağımsız
karşılaştırma yapılamadı. Bunun yerine programın okuduğu satırlar bilanço özdeşlikleriyle
sınandı: aktif = pasif ve ana ortaklık özkaynağı + azınlık payları = toplam özkaynak.
Veri setindeki 14.273 dönemin 14.272'sinde fark %0,5'in altında (tek istisna RTALB 2014/3,
%0,6). 2026/9 döneminde 648 sınamanın hepsi geçti. Program yanlış satır okusaydı bu
özdeşlikler bozulurdu. Bu sınama artık her çalıştırmada otomatik yapılır ve bozulursa
"Veri uyarıları" bölümünde görünür.

**Holding payları:** YKBNK %61,17 (Yapı Kredi'nin kendi ortaklık yapısı sayfası) doğrulandı.
ARCLK için KAP'taki Koç Holding bağlı ortaklıklar tablosunda %48,53 görünüyor (önceki
varsayım %40,5'ti); tablonun tarihi doğrulanamadığı için "doğrulanmadı" olarak işaretli.

Aşağıdaki tablo ve yönergeler isteyen kullanıcının kendi kontrolü için duruyor.

---

Amaç: Programın bilanço rakamlarını doğru okuduğunu birkaç hissede bağımsız kaynakla
karşılaştırarak doğrulamak. Program bir hissede yanlış rakam okuyorsa ucuzluk skoru ve
tüm sonuçlar o hissede yanlış olur.

- Fiyat tarihi: **2026-12-04** · Son dönem: **2026/9 (9 aylık)** · Program sürümü 0.9.0
- Tutarlar **milyar TL**.
- **9 aylık net kâr** ve **özkaynak**, KAP'taki tablodan birebir kontrol edilecek rakamlardır.
- **Tahmini son 12 ay (TTM)** programın hesabıdır: 9 aylık kâr ÷ şirketin 2022 öncesi
  yıllarda 9 ayda yaptığı tipik gelir payı. (Veri kaynağındaki 2022 sonrası yıllık rakamlar
  enflasyon düzeltmesiyle sonradan değiştirildiği için kullanılmıyor; bkz. sürüm notları.)
- F/K = piyasa değeri / tahmini TTM net kâr · PD/DD = piyasa değeri / özkaynak.

| Kod | Grup | Piyasa değeri | 9 aylık net kâr | Tahmini TTM net kâr | Özkaynak | F/K | PD/DD | Program "ucuz" diyor mu |
|---|---|---:|---:|---:|---:|---:|---:|---|
| AKBNK | Banka | 301,3 | 46,0 | 62,3 | 330,3 | 4,84 | 0,91 | Evet |
| ISCTR | Banka | 290,7 | 40,4 | 55,4 | 458,2 | 5,25 | 0,63 | Evet |
| KCHOL | Holding | 478,0 | 56,4 | 78,1 | 851,8 | 6,12 | 0,56 | Evet |
| SAHOL | Holding | 160,5 | 19,6 | 27,1 | 442,4 | 5,93 | 0,36 | Evet |
| THYAO | Ulaştırma | 437,8 | 80,3 | 108,2 | 1.135,1 | 4,05 | 0,39 | Hayır (kalite düşük) |
| TUPRS | Enerji | 645,0 | 121,3 | 167,4 | 522,9 | 3,85 | 1,23 | Evet |
| BIMAS | Perakende | 447,6 | 26,2 | 35,5 | 221,7 | 12,60 | 2,02 | Evet |
| FROTO | Otomotiv | 234,4 | 19,3 | 28,1 | 196,0 | 8,34 | 1,20 | Hayır (kalite düşük) |
| EREGL | Demir-çelik | 211,7 | 11,1 | 15,6 | 337,0 | 13,57 | 0,63 | Evet |
| ASELS | Savunma | 1.531,0 | 26,5 | 45,4 | 335,0 | 33,73 | 4,57 | Hayır |

## Nasıl kontrol edilir (hisse başına ~3 dakika)

1. **KAP** (kap.org.tr) → şirket sayfası → *Finansal Rapor* → 2026 / 9 aylık **konsolide** tablo.
2. **9 aylık net kâr:** Gelir tablosunda *"Ana ortaklık payları"* satırı (cari dönem, 1 Ocak–30 Eylül 2026).
3. **Özkaynak:** Bilançoda *"Ana ortaklığa ait özkaynaklar"* (azınlık payları hariç), 30 Eylül 2026.
4. İsterseniz piyasa değerini aracı kurum ekranıyla karşılaştırın.

## Nasıl yorumlanır

- **9 aylık kâr ve özkaynakta ±%2 içinde fark:** doğru (yuvarlama).
- **%5'ten büyük fark:** program yanlış satırı veya yanlış tabloyu (ör. konsolide olmayan)
  okuyor olabilir. Hisseyi ve iki rakamı bana bildirin; kodu düzeltirim.
- **F/K'nın aracı kurum ekranından farklı olması normaldir:** onlar son 12 ayı geçmiş
  yıllık rakamla hesaplar; program mevsimsel tahmin kullanır. Burada yalnız 9 aylık kâr ve
  özkaynağın tutması önemlidir.
- Önce **KCHOL, SAHOL, AKBNK, ISCTR**'ye bakın: holding ve banka tabloları farklı yapıda,
  yanlış satır okunma ihtimali en yüksek yer burası.
