# GEOKONTROL

Türkçe geoteknik etüt raporu hesap kontrol programı. Rapordaki girdileri ve iddia edilen sonuçları alır, hesapları yeniden yapar ve **GEÇTİ (PASS) / UYARI (WARNING) / KALDI (FAIL)** olarak ayırır. Her satırda formül, ara değer ve dayanak (madde, tablo veya Eurocode maddesi) yazar.

Bu bir tasarım programı değildir. Raporu imzalayan mühendis sorumludur.

Pencereyi açmak için depo klasöründeki `arayuz.bat` dosyasına çift tıklayın. Masaüstüne simge için `kisayol_olustur.bat` dosyasına bir kez çift tıklayın; sonra **GeoKontrol** simgesini kullanın.

## Kaynak sırası

1. Türkiye Bina Deprem Yönetmeliği 2018 (RG 18.03.2018/30364 Mükerrer), özellikle Bölüm 16 ve EK 16B.
2. Zemin ve Temel Etüdü Uygulama Esasları ve Rapor Formatına Dair Tebliğ (RG 09.03.2019/30709), EK-12.
3. Kazı Destek Yapıları Hakkında Yönetmelik (RG 18.12.2022/32047) ve Planlı Alanlar İmar Yönetmeliği md. 5/32.
4. Bunların sayı vermediği adımlarda **TS EN 1997-1:2004 (Eurocode 7)**. Türkiye’ye ait farklı bir ulusal ek bu sürümde doğrulanamadı; Ek A’daki önerilen katsayılar kullanılır.
5. Terzaghi, Meyerhof, Hansen, Vesic, Burland ve Burbidge, Bowles: yalnızca karşılaştırma. Yönetmelik hükmü diye sunulmaz.

| Kontrol | Esas kaynak | Boşlukta | Karşılaştırma |
| --- | --- | --- | --- |
| Taşıma gücü katsayıları Nc, Nq, Nγ | TBDY Denk. (16.8b) | TS EN 1997-1 Ek D (aynı Nγ) | Terzaghi, Meyerhof, Hansen, Vesic 1973 |
| Şekil ve eğiklik | TBDY 16.8.3.2 sayı vermez | Ek D | Meyerhof / Hansen / Vesic |
| Derinlik katsayısı | Ek D’de yok | Esas modelde 1 | Meyerhof, Hansen |
| Tasarım direnci qo ≤ qk/γRv | TBDY Tablo 16.2, γRv=1,4 | Ek A Set R2 ile aynı sayı | TY1 ve TY3 bilgi |
| Yatay kayma, bağ kirişi | TBDY 16.8.4 ve 16.8.5 | EN 1997-1 §6.5.3 | — |
| Ani oturma, mv oturması, konsolidasyon | TBDY 16.8.3.4 formül vermez | EN 1997-1 §6.6.2 | — |
| 2:1 gerilme, Burland ve Burbidge, Bowles ks, Vesic ks | Zorunlu değil | — | Literatür |
| Boussinesq | — | EN 1997-1 §6.6.2 elastisite | — |
| Sıvılaşma FS ≥ 1,10 | TBDY 16.6 ve EK 16B | — | Youd 2001, Idriss ve Boulanger 2014 |
| Yerel zemin sınıfı | TBDY Tablo 16.1, Denk. (16.2) | — | — |
| Dairesel şev | TBDY 16.13, γRk ≥ 1,10 | EN 1997-1 §11.5 | Fellenius |
| Dayanma kh, devrilme ≥ 1,3 | TBDY 16.12 | EN 1997-1 Ek C (statik) | — |
| Kazı kategorisi ve deplasman | KDYY Tablo 1.1, md. 2.12.7–2.12.10 | — | — |
| Şevli kazı | KDYY şevli kazıyı kapsamaz | 2018/10 Genelge §2 (yürürlük notu, uyarı) | — |
| Rapor bölümleri ve sondaj sayısı | Tebliğ EK-12, TBDY EK 16A | — | — |
| Rapor içi tablo tutarlılığı | Geoteknik rapordaki SPT, Vs, laboratuvar özeti ve hesap tablosu | — | — |

Aynı tablo Excel şablonunun Kaynaklar sayfasındadır.

## Kurulum (Windows, Python 3.13)

Program Python 3.10 ve üzerinde çalışır. Windows kurulumu Microsoft Store **Python 3.13** içindir. Komut İstemi'nde `python --version` 3.13 yazmalıdır. Betikler bu `python` komutunu kullanır. `python --version` çalışmazsa `py -3.13` denenir; `py` önce çağrılmaz.

Bağımlılıklar (openpyxl, pdfplumber, PyMuPDF 1.x, fpdf2) bu sürümde tekerlek ile kurulur.

### 1. Git for Windows

https://git-scm.com/download/win adresinden kurun. Kurulum sorularında varsayılanlar yeterlidir.

`git` tanınmıyorsa program `C:\Program Files\Git\cmd\git.exe` yolundadır. `kontrol.bat` ve `guncelle.bat` önce `git` komutuna, yoksa bu dosyaya bakar.

Python 3.13 yüklü değilse Microsoft Store'dan Python 3.13 kurun. python.org kurulumunda ilk ekranda **Add python.exe to PATH** kutusunu işaretleyin.

### 2. Depoyu alın ve kurun

Komut İstemi:

```bat
cd %USERPROFILE%\Documents
git clone https://github.com/berkaydinn77-max/geokontrol.git
cd geokontrol
python -m pip install -U pip
python -m pip install -e .
```

`git` tanınmazsa klon:

```bat
cd %USERPROFILE%\Documents
"%ProgramFiles%\Git\cmd\git.exe" clone https://github.com/berkaydinn77-max/geokontrol.git
```

Depo özeldir. `git clone` sırasında GitHub tarayıcı giriş penceresi bir kez açılır.

İsterseniz sanal ortam (zorunlu değil):

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -U pip
python -m pip install -e .
```

Denetim:

```bat
python --version
python -m geokontrol --surum
```

### macOS ve Linux

```bash
python3.13 -m pip install -e .
```

## Pencere

Komut yazmadan açmak için depo klasöründeki `arayuz.bat` dosyasına çift tıklayın. Betik, `kontrol.bat` ile aynı sırayı izler: önce `git pull` dener, yeni kayıt geldiyse `python -m pip install -e . -q` kurar. Git yoksa veya çekme başarısız olursa kısa bir uyarı yazar ve eldeki sürümle pencereyi açar. `python` çalışıyorsa pencere `pythonw -m geokontrol arayuz` ile açılır; siyah konsol ekranda kalmaz. `pythonw` yoksa `python` kullanılır. `python` yoksa `py -3.13` denenir.

Masaüstüne simge koymak için `kisayol_olustur.bat` dosyasına bir kez çift tıklayın. Masaüstünde **GeoKontrol** oluşur. Sonra programa bu simgeyle girin. PDF'yi bu simgenin veya `arayuz.bat` dosyasının üzerine bırakmak da olur; pencere o dosyayla açılır.

Pencerede:

1. **Geoteknik rapor (PDF)** işaretliyken PDF'yi seçin. Seç düğmesi ve yapıştırılan yol aynı işe yarar. İsterseniz doldurulan Excel şablonunun kaydedileceği yeri de seçin; PDF'den okunan değerler o dosyaya yazılır.
2. Yalnız hazır Excel ile kontrol için **Excel veri dosyası**nı işaretleyip `.xlsx` dosyasını seçin.
3. Çıktı klasörü boşsa `kontrol.html`, PDF'nin (Excel modunda dosyanın) yanına yazılır.
4. **Kontrol Et**'e basın. Sonuçlar pencerenin içinde, raporun kendi başlık sırasıyla görünür: solda başlık ağacı, sağda seçilen başlığın hesapları. Tarayıcı açılmaz. **Dışa Aktar**, paylaşmak için `kontrol.html` ve Excel yazar. **Klasörü Aç**, çıktının klasörünü açar.
5. **Boş Excel şablonu**, boş şablonu oluşturur ve açar. Doldurduktan sonra onu Excel veri dosyası olarak seçin.
6. **Güncelle**, depoyu çeker ve kurar. Bitince pencereyi kapatıp programı yeniden açın.

Aynı pencere komutla:

```bat
python -m geokontrol arayuz
```

Kurulumdan sonra `geokontrol-arayuz` komutu da bu pencereyi açar.

## Kullanım

Boş şablon:

```bat
python -m geokontrol sablon -o sablon.xlsx
```

A sütunundaki anahtarları değiştirmeyin. C sütununu doldurun. Tablolarda 3. satırdan yazın.

Geoteknik rapor PDF'i. Çıkarılan değerler Excel şablonuna yazılır, hesap kontrolü bu değerlerle yapılır. Rapordaki SPT, Vs ve laboratuvar özet tabloları kendi içlerinde de karşılaştırılır.

```bat
python -m geokontrol kontrol --geoteknik rapor.pdf -o kontrol.html --sablon doldurulmus.xlsx
```

Doldurulmuş Excel:

```bat
python -m geokontrol kontrol veri.xlsx -o kontrol.html
```

Çıkış kodu: KALDI varsa 2, aksi halde 0.

Rapor kontrolü: PDF dosyasını `kontrol.bat` üzerine sürükleyip bırakın. Betik önce depoyu güncellemeyi dener, sonra program penceresini o PDF ile açar ve kontrolü kendisi başlatır. Sonuçlar pencerede kalır.

## Güncelleme

Elle güncellemek için `guncelle.bat` dosyasına çift tıklayın. Betik depo klasöründe `git pull` çalıştırır (bu klonda `origin` GitHub'dır), ardından `python -m pip install -e .` kurar. `python --version` çalışmazsa `py -3.13` kullanılır. Sonuç Türkçe yazılır. Pencere açık kalır; kapatmak için bir tuşa basın.

Penceredeki **Güncelle** düğmesi de `git pull` çalıştırır ve `python -m pip install -e . -q` kurar. İşlem bitince programı kapatıp yeniden açın.

PDF'yi `kontrol.bat` üzerine bırakmak da günceller. Betik her çalışmasında, nereden açılırsa açılsın, kendi klasöründe `git pull` dener. `git` komutu yoksa `C:\Program Files\Git\cmd\git.exe` kullanılır. Yeni kayıt geldiyse yalnızca o zaman `python -m pip install -e . -q` kurar. Git yoksa veya çekme başarısız olursa kısa bir uyarı yazar ve eldeki sürümle kontrole devam eder; kontrolü durdurmaz. Ardından `python -m geokontrol arayuz` ile pencereyi açar. `guncelle.bat` elle güncelleme olarak durur.

PDF çıkarımı tahmindir. Grafik sayfalarında sayı eksendedir; Türkçe Tesseract (`--ocr`) bu grafiklerden güvenilir sayı çıkarmaz, bu yüzden varsayılan kapalıdır. Taranmış (görüntüsü alınmış) sayfalar için Tesseract kuruluysa `--ocr` eklenebilir.

Örnek hesap dosyası (gerçek sondaj değildir):

```bat
python -m geokontrol ornek -o ornek
```

Ekim 2026 tarihli örnek geoteknik raporun kontrol çıktısı `examples/gercek_geoteknik_kontrol.html` dosyasındadır. Kaynak PDF depoya konmamıştır.

## ZeminProfil3D

Saha araştırma verisini pencerenin içinde üç boyutlu zemin profili olarak gösterir. Sondajlar koordinatında, katman renkleriyle; SPT ve laboratuvar deneyleri derinliklerinde; YASS, jeofizik hatları ve sondajlar arasında enterpole katman yüzeyleri aynı görünürdedir. Ayrıntı için noktanın üzerine gelinir veya tıklanır. Tarayıcı kendiliğinden açılmaz.

Pencere: depo klasöründe `zeminprofil3d.bat`. Masaüstü simgesi için bir kez `zeminprofil3d_kisayol.bat`. İkisi de `kontrol.bat` gibi önce `git pull` dener; yeni kayıt varsa `python -m pip install -e . -q` kurar. Git veya kurulum olmazsa uyarı yazıp eldeki sürümle açılır. `python` çalışıyorsa pencere `pythonw` ile açılır.

1. **Aç** ile VeriSonuç Excel çıktısını veya doldurulmuş şablonu seçin. **Örnek veri**, sentetik bir saha yazar ve çizer.
2. **VeriSonuç'tan Aç**, VeriSonuç Excel çıktısını getirir. Şüpheli hücreler `?` ile işaretlenir ve listelenir. Sondaj adı boş satırlar **Atanmamış** grubuna düşer; listeden bir kuyuya atanır. Koordinatı olmayan kuyu yerel bir noktaya konur; tabloda Y (doğu), X (kuzey) ve kot yazılır. Katmanı olmayan kuyu gri kolon olarak çizilir.
3. Sondaj tablosunda **Y doğu**, **X kuzey**, kot ve YASS hücrelerine çift tıklayıp düzeltin. **Koordinatları kaydet** yalnız bu alanları Excel'e yazar.
4. **Profili Oluştur** 3B profili, planı, kesiti ve derinlik–deney matrisini sekmelere çizer. Sol tuş döndürür, tekerlek yakınlaştırır.
5. **Kesit Al** seçilen sondaj sırasıyla 2B kesit çizer. **Matris** sekmesi hangi derinlikte hangi deneyin olduğunu gösterir.
6. **Dışa Aktar** isteğe bağlı HTML veya PNG kaydeder. HTML'yi program açmaz; dosya internetsiz açılır, plotly.js içindedir.

VeriSonuç penceresindeki **ZeminProfil3D'de Göster**, özeti geçici bir Excel'e yazar ve bu pencereyi o dosyayla açar.

Boş şablon:

```bat
python -m zeminprofil3d sablon -o sablon.xlsx
```

Şablonda Y sağa (easting), X yukarı (northing) değeridir. Sistem `ITRF96_TM3`, `ED50_TM3`, `WGS84` veya `lokal` olabilir. Dilim, 3° TM merkez meridyenidir. ED50–ITRF datum kaydırması yapılmaz. Sözleşme: `docs/zeminprofil3d-veri-sozlesmesi.md`.

Windows'ta pywebview kurulabilirse 3B sekme Edge WebView2 ile Plotly gösterir (üzerine gelince değer, lejant, düşey abartı). Kurulamazsa aynı sekmede yerleşik üç boyutlu görünüm kalır. Kesit ve matris her zaman pencerenin içindedir.

Örnek saha `examples/zeminprofil3d/ornek_saha.xlsx` dosyasındadır: altı sondaj, dolgu–kil–kum–kireçtaşı, 1,5 m'de bir SPT, laboratuvar, iki MASW hattı ve kısa bir elektrik hattı. Gerçek sondaj değildir.

## VeriSonuç

Veri raporu PDF'ini okuyup deneyleri özetler. GEOKONTROL'ün hesap kontrolü değildir; raporu imzalayan mühendis sorumludur. Sonuçlar program penceresinde görünür. Tarayıcı kendiliğinden açılmaz.

### Nasıl açılır

`verisonuc.bat` dosyasına çift tıklayın. Betik depoyu güncellemeyi dener (`git`, yoksa `C:\Program Files\Git\cmd\git.exe`), yeni kayıt geldiyse `python -m pip install -e . -q` kurar. Git veya kurulum olmazsa uyarı yazar ve eldeki sürümle açılır. `python` çalışır; `py` yalnız `python` yoksa denenir.

Masaüstü kısayolu için `verisonuc_kisayol.bat` dosyasına bir kez çift tıklayın. Kısayolun adı VeriSonuç'tur.

Komut penceresinden:

```bat
python -m verisonuc
python -m verisonuc ozet rapor.pdf -o cikti_klasoru
```

Pencerede PDF'i ve isteğe bağlı sayfa aralığını seçip **Özetle** deyin. Üstte sayfa, kayıt, şüpheli değer ve sondaj sayacı vardır. Deneyler sekmesinde sondaj ve deney ağacı, seçilen satırın derinliği, sayfa numarası ve güveni durur. Düşük güvenli satır sarıdır ve değerin başında ? vardır. Kontrol Edilmeli sekmesi yalnız bu satırları listeler. Grafikler sekmesinde SPT N–derinlik, su muhtevası / LL / PL–derinlik ve Casagrande grafiği çizilir.

Excel ve HTML ancak **Dışa Aktar** ile yazılır. **ZeminProfil3D'de Göster**, aynı Excel'i geçici dosyaya yazıp profil penceresini açar. ZeminProfil3D bu Excel'i açar: Sondajlar, Tabakalar (üst ve alt derinlik), deney sayfaları ve Jeofizik. Aktarım sayfası düz listedir. HTML yazdırılabilir özettir; düğme onu tarayıcıda açmaz.

### Ne okur

Sondaj (no, derinlik, koordinat, kot, YASS), zemin tanımı, SPT (N, N60, N1,60), su muhtevası, birim hacim ağırlık, özgül ağırlık, elek ve hidrometre (çakıl, kum, ince, silt, kil), Atterberg (LL, PL, PI), USCS / TS 1500, serbest basınç, üç eksenli (UU, CU, CD), kesme kutusu, konsolidasyon, şişme, permeabilite, kaya (tek eksenli, Is(50), RQD, TCR, SCR, ayrışma), jeofizik (Vs, Vp, Vs30, MASW, ReMi, sismik, özdirenç), kimyasal (SO4, Cl, pH), CPT, presiyometre. Her değerde sayfa numarası durur. Tanınmayan tablo sayfa numarasıyla listelenir.

Metin katmanı varsa okuyucu çalışmaz. Taranmış sayfada tercih Tesseract ve Türkçe dil paketidir (`tur`). Kurulum: https://github.com/UB-Mannheim/tesseract/wiki adresindeki Windows kurucusunda Turkish kutusunu işaretleyin. Kurulum yolu `C:\Users\KULLANICI\AppData\Local\Tesseract-OCR\tesseract.exe` veya `C:\Program Files\Tesseract-OCR\tesseract.exe` olabilir. Pencere menüsünden **Ayarlar → Tesseract'ı Göster...** ile `tesseract.exe` seçilir; yol kaydedilir. Türkçe dil paketi yoksa kurucuyu yeniden çalıştırıp Turkish kutusunu işaretleyin. Tesseract yoksa pip ile gelen yedek okuyucu denenir; Türkçe başlıklarda zayıftır, ? işaretleri çoğalır. Aynı PDF'nin okuması karma ile önbelleğe alınır; ikinci açılış daha hızlıdır. İsterseniz sayfa aralığı verin, işi Durdur ile kesin.

Su muhtevası, kap ağırlıklarından yeniden hesaplanır (TS EN ISO 17892-1). Uymayan değer silinmez, ? ile işaretlenir. kg/cm² → kPa ve g/cm³ → kN/m³ çevrimi not edilir.

### Sınırlar

Taranmış, eğik veya düşük çözünürlüklü föylerde ondalık ayracı kaybolabilir. Grafik eğrisi (elek grafiği, dispersiyon renk haritası) sayısallaştırılmaz; sayfadaki yazılı özet aranır. Aplikasyon krokisi sondaj koordinatı diye alınmaz. Bu program karakteristik değer seçmez ve taşıma gücü hesabı yapmaz. Türk yönetmeliği sayı vermiyorsa madde uydurulmaz.

Gerçek veri raporları bu depoya konmaz. Daha net bir tarama veya metin katmanlı bir föy gönderilirse okuma iyileştirilir.

## Sonraki aşama

Tebliğ, etüdü veri raporu ve geoteknik rapor olarak ayırır. Birinci sürümün hesap kontrolü yalnız geoteknik raporu okur. Veri raporunun deney özeti ayrı programdır: VeriSonuç (`python -m verisonuc`). Geoteknik rapor ile veri raporunun çapraz kontrolü (`geokontrol/capraz.py`, `oku_veri_raporu`) hâlâ komut satırına bağlı değildir.

## Doğrulanamayan veya sınırlı hususlar

- Türkiye’nin TS EN 1997-1 ulusal eki bu pakette ayrı bir katsayı seti olarak doğrulanmadı. Ek A önerilen değerleri kullanılır. Bina türü temelde esas olan TBDY Tablo 16.2’dir (γRv = 1,4). Klasik FS = 3 ile bu katsayı aynı şey değildir.
- TBDY 16.8.3.2 derinlik katsayısını literatüre bırakır. Ek D derinlik katsayısı içermez. Esas qo ≤ qt hesabında derinlik katsayısı 1’dir. Derinlik katsayılı Vesic/Meyerhof sonucu ayrı satırdadır.
- KDYY Tablo 2.1 kısmi katsayılarının tamamı Resmî Gazete hücresi hücre okunarak bu sürüme yazılmadı. Kategori ve deplasman sınırları, 18.12.2022 metni ve 14.07.2026 değişiklik karşılaştırmasından alındı. Kalıcı olup Kategori 1’e girmeyen yapının Kategori 3 sayılması notu İMO karşılaştırmasına dayanır.
- 2018/10 sayılı kazı genelgesi, kendi metninde özel yönetmelik çıkana kadar geçerli olduğunu yazar. KDYY destekli kazıyı düzenler ve şevli kazıyı kapsam dışı bırakır. Şevli kazı maddeleri uyarıdır, kendiliğinden KALDI değildir.
- Tablo 16B.1’de 3 m’den kısa tij için CR satırı, kullanılan metin dökümünde net değildir. 0,75 alınır (Youd vd. 2001).
- EK 16A.1.4(d) metin dökümünde DTS listesi 1a’yı yineler. 16.6.1 ile uyum için 2a de 20 m sondaj kuralına alındı.
- Kritik kayma dairesi aranmaz. Verilen dilimler kontrol edilir.
- Kazıkta birim çevre sürtünmesi hesaplanmaz. Karakteristik direnç girilir, Tablo 16.4 uygulanır.
- CPT ile sıvılaşma hesaplanmaz (TBDY 16.6.8 genel kabul gören yöntem der).
- Presiyometre ve vane ham eğrileri okunmaz. Raporda yazılmış özet sayılar kullanılır.
- Grafik olarak yapıştırılmış şekillerden eksen değeri okunmaz.

## Test

```bat
python -m pip install -e ".[dev]"
python -m pytest
```

Bu depo Python 3.13.18 üzerinde kurulup test edilmiştir.
