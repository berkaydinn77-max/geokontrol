# ZeminProfil3D veri sözleşmesi (sürüm 1)

Sözleşme `src/zeminprofil3d/schema.py` içindedir. Excel okuyucu `src/zeminprofil3d/verisonuc.py` hem bu şablonu hem VeriSonuç çalışma kitabını aynı kayıtlara çevirir. Başlıklar büyük-küçük harf, Türkçe karakter ve parantez içi birimden arındırılarak eşlenir.

Koordinat: **Y doğu (easting), X kuzey (northing)**. 3° Transversal Merkator'da sahte doğu 500000 m, ölçek 1 kabul edilir. `ITRF96_TM3` GRS80, `ED50_TM3` Hayford elipsoididir. İkisi arasında datum kaydırması yapılmaz. Enlem/boylam varsa ve Y/X boşsa seçilen dilime projeksiyon yapılır. Dilim, merkez meridyendir: 27, 30, 33, 36, 39, 42, 45. Hiç koordinat yoksa sondajlar yerel ızgaraya dizilir (`lokal`).

Derinlikler metre, zemin yüzeyinden aşağıdır. YASS da derinliktir. Kot, zemin yüzeyinin kotudur.

## Kayıtlar

- **Sondaj:** no, Y, X, enlem, boylam, kot, derinlik, YASS, koordinat sistemi, dilim, çap, not
- **Tabaka:** sondaj, üst, alt, tanım, sınıf (USCS), birim, renk. `birim` (Dolgu, Kil, Kum, Kaya) yüzey eşlemesinin anahtarıdır. Boşsa sınıf, o da boşsa tanım kullanılır. `sira` eşlemesi yukarıdan katman sırasını kullanır.
- **Deney:** sondaj, tür, derinlik veya üst/alt, parametreler sözlüğü, numune, kaynak sayfa
- **Jeofizik:** hat adı, yöntem (MASW, ReMi, Sismik kırılma, Elektrik), plan noktaları, derinlik dilimleri (Vs, Vp, özdirenç). İstasyon boşsa profil hattın tamamına uygulanır.

Deney türü kodları: SPT, UD, SPT_NUMUNE, KAROT, SU_MUHTEVASI, ELEK, ATTERBERG, SERBEST_BASINC, UU, CU, CD, UC_EKSENLI, KESME_KUTUSU, KONSOLIDASYON, NOKTA_YUKLEME, KAYA_UCS, RQD, PERMEABILITE, PRESYOMETRE, VANE. Tanınmayan bir sayfada sondaj ve derinlik sütunu varsa satırlar deney kabul edilir; sayfa adı tür olur.

## Şablon sayfaları

`python -m zeminprofil3d sablon` şunları yazar: Proje (anahtar / alan / değer / açıklama; `program = zeminprofil3d`), Sondajlar, Tabakalar, SPT, Numuneler, SuMuhtevasi, Elek, Atterberg, SerbestBasinc, UcEksenli, KesmeKutusu, Konsolidasyon, NoktaYukleme, KayaUCS, RQD_TCR, Permeabilite, Presiyometre, Vane, JeofizikHat, JeofizikProfil, Aciklama.

Numuneler sayfasında Tür: UD, SPT veya KAROT. Üç eksenli sayfasında Tür: UU, CU veya CD. Parametre sütunlarının başlığı, deney kaydındaki parametre adıdır (örnek `N`, `w (%)`, `qu (kPa)`, `RQD (%)`, `Vs (m/s)`).

## VeriSonuç adaptörü

VeriSonuç kitabı henüz `main` dalında yokken adaptör şu düzeni bekler ve sapmaları da okur:

- Sayfalar: Özet veya Sondaj, Tabakalar, deney türü başına bir sayfa, jeofizik, Kaynak
- Özet ya anahtar-değer (proje, il, koordinat sistemi) ya da sondaj tablosudur
- Kaynak sayfası atlanır. Deney satırındaki sayfa sütunu `Deney.sayfa` alanına yazılır
- Sütun takma adları: Sondaj/Kuyu, Y (Doğu)/easting, X (Kuzey)/northing, Kot, Derinlik, YASS, Üst, Alt, Tanım/Litoloji, USCS, Birim, Hat, İstasyon, Vs, Özdirenç

Sondaj sayfasının adı ve başlık satırı okunur. Penceredeki **Koordinatları kaydet** yalnız Y, X, enlem, boylam, kot, YASS, sistem ve dilimi o sayfaya geri yazar; deney sayfalarına dokunmaz. Eksik koordinat sütunu varsa sona ekler.

## Yüzey

Doğrusal (üçgen içinde barisentrik), IDW (kuvvet 2) veya sade ordinary kriging (üstel kovaryans). Izgara yalnız sondajların dışbükey kabuğundadır. Üçten az sondajda veya noktalar bir doğru üzerindeyse o yüzey çizilmez. Bu bir jeolojik model değildir.
