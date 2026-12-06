# Elle kontrol tablosu — temel veriler (Faz 2)

Amaç: Programın kullandığı bilanço rakamlarının doğru okunduğunu, birkaç hissede
bağımsız kaynakla karşılaştırarak doğrulamak. Program bir hissede yanlış rakam
okuyorsa ucuzluk skoru ve tüm sonuçlar o hissede yanlış olur.

- Fiyat tarihi: **2026-12-04** · Son dönem: **2026/9 (3. çeyrek)**
- Tutarlar **milyar TL**. TTM = son 12 ay (2026/9 dokuz aylık + 2025 yıllık − 2025/9 dokuz aylık).
- F/K = piyasa değeri / TTM net kâr · PD/DD = piyasa değeri / özkaynak.

| Kod | Grup | Piyasa değeri | TTM net kâr | Özkaynak | F/K | PD/DD | Program "ucuz" diyor mu |
|---|---|---:|---:|---:|---:|---:|---|
| AKBNK | Banka | 301,3 | 64,3 | 330,3 | 4,69 | 0,91 | Evet |
| ISCTR | Banka | 290,7 | 64,2 | 458,2 | 4,53 | 0,63 | Evet |
| KCHOL | Holding | 478,0 | 65,1 | 851,8 | 7,34 | 0,56 | Evet |
| SAHOL | Holding | 160,5 | 25,3 | 442,4 | 6,34 | 0,36 | Evet |
| THYAO | Ulaştırma | 437,8 | 146,2 | 1.135,1 | 2,99 | 0,39 | Hayır (kalite düşük) |
| TUPRS | Enerji | 645,0 | 129,7 | 522,9 | 4,97 | 1,23 | Evet |
| BIMAS | Perakende | 447,6 | 34,7 | 221,7 | 12,89 | 2,02 | Evet |
| FROTO | Otomotiv | 234,4 | 32,5 | 196,0 | 7,21 | 1,20 | Hayır (kalite düşük) |
| EREGL | Demir-çelik | 211,7 | 9,4 | 337,0 | 22,53 | 0,63 | Evet |
| ASELS | Savunma | 1.531,0 | 48,6 | 335,0 | 31,51 | 4,57 | Hayır |

## Nasıl kontrol edilir (hisse başına ~5 dakika)

1. **KAP** (kap.org.tr) → şirket sayfası → *Finansal Rapor* → 2026 / 9 aylık konsolide tablo.
2. **Net kâr:** Gelir tablosunda *"Ana ortaklık payları"* satırındaki dönem kârı
   (bankalarda da ana ortaklık payı). 2025 yıllık ve 2025/9 raporlarından aynı satırı
   alıp TTM'yi hesaplayın.
3. **Özkaynak:** Bilançoda *"Ana ortaklığa ait özkaynaklar"* (azınlık payları hariç).
4. **Piyasa değeri / F/K / PD/DD:** Aracı kurum ekranı veya İş Yatırım şirket kartı.

## Nasıl yorumlanır

- **±%5 içinde fark:** normal (yuvarlama, farklı TTM tanımı).
- **Net kârda veya özkaynakta %10'dan büyük fark:** muhtemelen program yanlış satırı
  okuyor (ör. azınlık payı dahil toplam kâr, konsolide olmayan tablo). Bu durumda
  hisseyi ve iki rakamı bana bildirin; kodu düzeltirim.
- **F/K'da fark ama net kâr ve piyasa değeri tutuyorsa:** kaynak farklı TTM veya
  dönem kullanıyordur; hata değildir.
- Özellikle **holdingler (KCHOL, SAHOL)** ve **bankalar** riskli: tablo yapıları
  sanayi şirketlerinden farklı, yanlış satır okunma ihtimali en yüksek yer burası.
