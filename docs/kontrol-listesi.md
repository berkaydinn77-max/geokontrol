# Kontrol listesi

Bu liste, VeriSonuç ve ZeminProfil3D için kabul ölçütüdür. Bir iş ancak burada yazan kontrol elle veya komutla doğrulandıktan ve kanıtı (sayı, sayfa, ekran görüntüsü) kayda geçtikten sonra **OK** sayılır. Kanıtsız “çalışıyor” kabul edilmez.

Ortam: depo kökünde `python -m pip install -e ".[dev]"`, Tesseract ve `tur` dil paketi, başsız ekran için Xvfb. İstemci veri raporu PDF’leri depoya konmaz; kontrol kopyası depo dışında durur. Yer gerçeği de depo dışındadır: sayfa görüntüsünden okunmuş sondaj, derinlik ve değer.

Karar iki değerden biridir: **OK** veya **DÜZELTME GEREKLİ**. İkincisinde her bulgu numaralıdır; önem (yüksek / orta / düşük), kanıt ve hangi ajana gittiği yazılır.

## 1. Tek pencere

**Beklenen:** VeriSonuç tek penceredir. Arayüz Türkçedir. Özet ve ayrıntı bu pencerenin içindedir. Tarayıcı veya ikinci bir HTML penceresi açılmaz. HTML ve Excel yalnızca **Dışa Aktar** ile yazılır.

**Doğrulama:**

1. `python -m verisonuc` ile pencereyi açın. Üst başlık, düğmeler ve sekmeler Türkçe mi bakın.
2. Bir veri raporu seçip **Özetle** deyin. İş bitince süreç listesinde yeni bir tarayıcı veya ikinci `Tk` penceresi olmamalı. Pencere sayısı ekran görüntüsünden sayılır.
3. Özet bitmeden çıktı klasöründe `verisonuc_ozet.xlsx` ve `verisonuc_rapor.html` oluşmamalı. **Dışa Aktar** sonrası ikisi de oluşmalı; bu sırada tarayıcı açılmamalı.

**Geçer:** Sonuçlar pencerede okunur, dışa aktarım yalnız düğmeyle olur.

## 2. Sekme sırası ve gömülü 3B profil

**Beklenen:** Sekmeler soldan sağa şöyle biter: ilki **Rapor Özeti**, sonuncusu **3B Profil**. 3B tuval bu sekmenin içindedir; ayrı ZeminProfil3D penceresi açılmaz. Tuval, pencere büyüyünce ve küçülünce sekmeyle birlikte yeniden boyutlanır; köşede sabit küçük bir şekil kalmaz.

**Doğrulama:**

1. Özet bittikten sonra sekme yazılarını soldan sağa okuyun. İlk yazı `Rapor Özeti`, son yazı `3B Profil` olmalıdır.
2. **3B Profil** seçiliyken ekran görüntüsü alın. Tuvalin ebeveyni bu sekme olmalıdır (`winfo_parent` / `winfo_toplevel` aynı penceredir). İkinci bir `Toplevel` yoktur.
3. Pencereyi belirgin biçimde büyütün (örneğin 1100×700 iken 1600×1000). Aynı sekmeyi yeniden görüntüleyin. 3B tuvalin piksel genişliği ve yüksekliği artmış olmalıdır. Kesit, matris ve plan da aynı pencerenin içinde kalır.
4. Bileşen sözleşmesi: `zeminprofil3d.sekme.ProfilSekmesi` bir `ttk.Frame`dir; `yukle_sonuc(rapor)`, `yukle_excel(yol)` ve `temizle()` vardır. `docs/zeminprofil3d-sekme.md` bu kullanımı yazar. `yukle_sonuc` geçici Excel yazmaz (çağrı sırasında yeni `.xlsx` oluşmamalı). `zeminprofil3d.bat` aynı bileşeni açan ince başlatıcıdır; ikinci bir çizim programı gömmez.

**Geçer:** Sıra doğru, tuval sekmenin içinde ve boyutlanıyor, bellekten yüklemede dosya yazılmıyor.

## 3. Rapor özeti bir dakikada okunur

**Beklenen:** **Rapor Özeti** sekmesi, raporu yaklaşık bir dakikada anlatır. Şunlar vardır: sondajlar, toplam metre, derinlik aralığı, yeraltı suyu; deney türü tablosu (kayıt sayısı, sondaj sayısı, derinlik aralığı, birimiyle min–ortanca–max, `?` sayısı; verisi olmayan türde **yok** satırı); sondaj × derinlik deney grafiği; yalnız çıkarılan değerlerden kurulan düz cümleler. Satıra tıklayınca ayrıntı ve sayfa numarası açılır.

**Doğrulama:**

1. Özeti kronometreyle okuyun. Sondaj listesi, toplam metre ve YASS, deney tablosundaki sayılarla aynı mı, tablodaki bir satırı elle toplayın.
2. Tabloda her deney türü ya dolu bir satırdır ya da **yok** yazar. Min ≤ ortanca ≤ max ve birim görünür. `?` sayısı, **Kontrol Edilmeli** listesindeki o türün sayısıyla aynı olmalıdır.
3. Grafikte her nokta bir kayda denk gelir; tıklanan satırın sayfa numarası, PDF’nin o sayfasıyla aynıdır.
4. Cümlelerdeki her sayı tabloda da vardır. Tabloda olmayan bir sayı cümlede geçiyorsa madde kalır.

**Geçer:** Özet, ayrıntı ve sayfa birbirini tutar; uydurma cümle yoktur.

## 4. Deney türlerinin tamamı

**Beklenen:** Aşağıdakiler ya kayıt olarak ya da sayfa referansıyla (yalnız şekilse) listelenir. Eksik tür sessizce atlanmaz; **yok** denir.

- Saha: SPT, presiyometre, CPT, permeabilite, karot / RQD
- Laboratuvar: su muhtevası w, elek / hidrometre, Atterberg, birim hacim ağırlık, Gs, kesme, serbest basınç (UCS), üç eksenli, konsolidasyon, şişme, nokta yükü, kimya
- Jeofizik: MASW / ReMi Vs–derinlik, Vs30, kırılma hızları ve dinamik parametreler, H/V f0, özdirenç

Şekil olarak yapıştırılmış ve sayısal tablosu olmayan veri, sayfa numarasıyla “şekil” diye durur; eksenden sayı uydurulmaz.

**Doğrulama:** Katalogdaki her kod için kayıt sayısını ve **yok** satırını yazın. Raporda olduğu halde listede olmayan bir bölüm için içindekiler sayfasını ve o sayfanın görüntüsünü kanıt gösterin.

**Geçer:** Raporda bulunan her tür ya sayıya ya da sayfa referansına bağlıdır.

## 5. Sondaj logundan SPT

**Beklenen:** SPT, laboratuvar özetinden değil sondaj logundan gelir. Her satırda sondaj, derinlik, 15 cm’lik üç darbe, N vardır. Red, red olarak kalır (`50/…` veya rapordaki red yazısı); N uydurulmaz. Sondaj adı log başlığından okunur.

**Doğrulama:** Yer gerçeğinden en az üç SPT satırı seçin. Program satırındaki sondaj, derinlik, üç darbe ve N ile sayfa görüntüsünü yan yana yazın. Red satırında sayısal N türetilmemiş olmalıdır. Sondaj adı, log başlığındaki adla aynı olmalıdır; komşu kuyunun adı kaymamalıdır.

**Geçer:** Seçilen satırların hepsi sayfayla birebir aynıdır; red korunmuştur.

## 6. Tüm Sonuçlar

**Beklenen:** **Tüm Sonuçlar**’ta her sondaj + derinlik için tek satır vardır ve o derinlikteki deneyler bu satırda birleşir. Ayrıca sondaj başına bir özet vardır.

**Doğrulama:** Aynı sondaj ve aynı derinlikteki SPT, w ve LL satırlarını sayın. Tüm Sonuçlar’da bunlar tek satırda mı, yoksa kopya satırlar mı bakın. Sondaj özetindeki derinlik, o kuyunun log son derinliğiyle aynı mı bakın.

**Geçer:** Anahtar sondaj + derinliktir; özet kuyu derinliğini aşmaz veya eksiltmez.

## 7. Uydurma sayı yok

**Beklenen:** Her değer bir sayfaya bağlıdır. Düşük güven `?` ile görünür ve silinmez. Okunamayan hücre boş bırakılır veya `?` olur; yakın değerden tamamlanmaz.

**Doğrulama:**

1. Rastgele on değerde sayfa numarasını PDF görüntüsüyle açın. Sayı veya `?` sayfada yoksa madde kalır.
2. `?` işaretli değer, pencerede ve 3B profilin şüpheli listesinde `?` olarak durur. Jeofizik Vs, Vs30 ve özdirenç için de bayrak düşmemelidir.
3. 3B profil, koordinatı olmayan kuyuyu uydurma ülke koordinatına koymaz. Yerel ızgara kullanıyorsa tabloda sistem `lokal` yazar ve uyarı metni bunu söyler. Derinlik, VeriSonuç kaydındaki derinlikle aynıdır.

**Geçer:** İzlenemeyen sayı yoktur; `?` kaybolmaz.

## 8. Yer gerçeğine göre doğruluk

**Beklenen:** Depo dışındaki yer gerçeği örneğiyle program çıktısı karşılaştırılır. Tam tutanların payı yazılır.

**Doğrulama:** Her yer gerçeği satırı için programda aynı sayfa, sondaj ve derinlikteki değeri bulun. Tam sayı eşleşmesi (red metni dahil) doğru sayılır. `?` veya yanlış sayı yanlış sayılır. Pay: doğru / örnek sayısı. Yüzdeyi bulguya yazın. Örnek yaklaşık 15 değerdir ve SPT, w, LL/PL, elek yüzdesi, presiyometre, Vs veya Vs30, sondaj derinliği ve YASS türlerine yayılır.

**Geçer:** Pay rapora yazılmıştır. Eşik, bu turda ayrıca konmuşsa onun altı **DÜZELTME GEREKLİ**dir. Eşik yoksa payın kendisi kanıttır; bariz yanlışlar (başka kuyu, başka derinlik, uydurulmuş N) tek başına düzeltme gerektirir.

## 9. Tesseract bulunması ve Türkçe dil paketi

**Beklenen:** Program Tesseract’ı sırayla şuralarda arar: kaydedilmiş ayar, `TESSERACT_CMD`, PATH, `%LOCALAPPDATA%\Tesseract-OCR`, `C:\Program Files\Tesseract-OCR`, `C:\Program Files (x86)\Tesseract-OCR`, kayıt defteri `Software\Tesseract-OCR`. **Tesseract'ı Göster** düğmesi exe seçtirir ve yolu saklar. `tur` yoksa Türkçe ve anlaşılır bir uyarı çıkar; sessizce İngilizceye düşülmez.

**Doğrulama:**

1. Birim test `tests/test_tesseract_yolu.py` bu sırayı sahte yollarla dener. Ayrıca `tesseract --list-langs` çıktısında `tur` vardır.
2. Pencerede **Tesseract'ı Göster** (Ayarlar veya ilk kurulum) bir dosya seçtirir. Seçilen yol sonraki açılışta kullanılır.
3. `tur` kurulu değilken (yalnız bu deneme için dil paketini gizleyerek) uyarı metninde Türkçe dil paketinin eksik olduğu ve kurulum adımı okunur. Pencere çökmez.

**Geçer:** Dört konum ve kayıt defteri denenir; `tur` yoksa Türkçe mesaj vardır.

## 10. Windows başlatma betikleri

**Beklenen:** `.bat` dosyaları önce `python` kullanır; `py` başa yazılmaz. Her açılışta `git pull` denenir. `pip install -e .` yalnız yeni kayıt geldiyse çalışır. Temiz bir klondan açılır. Eski `geokontrol` / `kontrol.bat` / `arayuz.bat` yolları betiklerde ve kısayolda durmaz.

**Doğrulama:**

1. `verisonuc.bat`, `verisonuc_kisayol.bat`, `zeminprofil3d.bat`, `zeminprofil3d_kisayol.bat` içinde ilk Python çağrısı `python` mı, `py` değil mi bakın. `py` yalnız `python --version` başarısızsa yedektir.
2. Aynı dosyalarda `pip install -e .` satırı, `HEAD` değiştiyse çalışan dalın içindedir. Kayıt yokken kurulum komutu yoktur.
3. Temiz klon yönergesi `README.md` içindedir: `git clone` … `geokontrol`, sonra `python -m pip install -e .`.
4. Betiklerde `kontrol.bat`, `arayuz.bat`, `guncelle.bat` ve `python -m geokontrol` geçmez.

**Geçer:** Dört betik bu kurallara uyar ve temiz klon adımları README’de durur.

## 11. Yönetmelik sırası

**Beklenen:** Dayanak önce Türk mevzuatıdır: TBDY 2018 ve Zemin ve Temel Etüdü Uygulama Esasları ve Rapor Formatı (Bakanlık tebliği). Eurocode 7 (TS EN 1997-1) yalnız bunların sayı vermediği adımda kullanılır ve bu boşluk metinde söylenir.

**Doğrulama:** Hesap veya kabul yazan her modülde ilk atıf TBDY veya tebliğ midir bakın. Eurocode formülü, yanında “TBDY/tebliğ bu adımda sayı vermez” notu yoksa madde kalır. Arayüzdeki kaynak cümlesi de aynı sırayı söyler.

**Geçer:** Türk kaynak önde, Eurocode yalnız boşlukta ve etiketli.

## 12. Test, depo hijyeni, süre

**Beklenen:** `python -m pytest` geçer. Git’te istemci PDF’i yoktur. Taranmış raporda OCR önbelleği ikinci çalıştırmayı kısaltır; süre rapora yazılır.

**Doğrulama:**

1. `python -m pytest` çıktısındaki geçti / kaldı sayısı.
2. `git ls-files '*.pdf'` ve son kayıtların farkı. `tests/fixtures` içindeki sentetik PDF serbesttir; istemci veri raporu değildir. `git status` istemci PDF’si göstermemelidir.
3. İlk çalıştırma ve önbellekli ikinci çalıştırma için wall-clock süre, sayfa sayısı, motor (`tesseract` / `rapid` / `metin`) ve deney türü başına kayıt ve `?` sayısı yazılır. Önbellek ikinci turda aynı sayfayı yeniden OCR etmemelidir (süre belirgin düşer).

**Geçer:** Testler yeşil, istemci PDF’i repoda yok, süre ve sayımlar kayıtlı.

## Bu turda hangi ajana bakılır

| Madde | Ajan |
| --- | --- |
| 1, 3, 4, 5, 6, 8, 9 | VeriSonuç |
| 2 (bileşen, gömme, boyut, `yukle_sonuc` / `temizle`) | ZeminProfil3D |
| 2 (VeriSonuç penceresine son sekme olarak takma) | VeriSonuç |
| 7 | İkisi. Bayrağı düşüren taraf yazılır. |
| 10, 11, 12 | Değişen dosyanın sahibi |

VeriSonuç penceresine sekmenin bağlanması ZeminProfil3D işi değildir. ZeminProfil3D incelemesinde gerçek bir veri raporunun VeriSonuç çıktısı bileşene verilir; sentetik PDF yetmez. Bakılacaklar: çökme yok, sondaj konumları (yerel ızgara ise etiketli), derinlikler çıktıyla aynı, `?` duruyor. Kanıt: sekme içi ekran görüntüsü ve boyut değişiminden sonra ikinci görüntü.
