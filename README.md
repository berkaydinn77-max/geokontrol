# GEOKONTROL

Türkçe geoteknik etüt raporu hesap kontrol programı. Rapordaki girdileri ve iddia edilen sonuçları alır, hesapları yeniden yapar ve **GEÇTİ (PASS) / UYARI (WARNING) / KALDI (FAIL)** olarak ayırır. Her satırda formül, ara değer ve dayanak (madde, tablo veya Eurocode maddesi) yazar.

Bu bir tasarım programı değildir. Raporu imzalayan mühendis sorumludur.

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

Program Python 3.10 ve üzerinde çalışır. Windows için denenen ve önerilen sürüm **Python 3.13**’tür. Bağımlılıklar (openpyxl, pdfplumber, PyMuPDF 1.x, fpdf2) bu sürümde tekerlek ile kurulur.

1. [Python 3.13 Windows kurulum dosyasını](https://www.python.org/downloads/windows/) indirin (64-bit).
2. Kurulumun ilk ekranında **Add python.exe to PATH** kutusunu işaretleyin. Sonra Install Now.
3. Yeni bir Komut İstemi açın. Şunlar sürüm yazmalı:

```bat
py -3.13 --version
```

4. Bu projenin klasörüne gidin (içinde `pyproject.toml` olan yer).
5. Paketi kurun:

```bat
py -3.13 -m pip install -U pip
py -3.13 -m pip install -e .
```

İsterseniz önce sanal ortam:

```bat
py -3.13 -m venv .venv
.venv\Scripts\activate
py -3.13 -m pip install -U pip
py -3.13 -m pip install -e .
```

`py -3.13` her zaman kayıtlı Python 3.13’ü açar. Ortam açıkken `python` de aynı işi görür.

Kontrol:

```bat
py -3.13 -m geokontrol --surum
```

### macOS ve Linux

```bash
python3.13 -m pip install -e .
```

## Kullanım

Boş şablon:

```bat
py -3.13 -m geokontrol sablon -o sablon.xlsx
```

A sütunundaki anahtarları değiştirmeyin. C sütununu doldurun. Tablolarda 3. satırdan yazın.

Geoteknik rapor PDF'i. Çıkarılan değerler Excel şablonuna yazılır, hesap kontrolü bu değerlerle yapılır. Rapordaki SPT, Vs ve laboratuvar özet tabloları kendi içlerinde de karşılaştırılır.

```bat
py -3.13 -m geokontrol kontrol --geoteknik rapor.pdf -o kontrol.html --sablon doldurulmus.xlsx
```

Doldurulmuş Excel:

```bat
py -3.13 -m geokontrol kontrol veri.xlsx -o kontrol.html
```

Çıkış kodu: KALDI varsa 2, aksi halde 0.

PDF’yi `kontrol.bat` üzerine sürükleyip bırakın. Rapor, PDF ile aynı klasörde `kontrol.html` olarak açılır.

## Güncelleme

ZIP indirmek gerekmez. Git bir kez kurulur, depo bir kez klonlanır. Sonraki güncellemeler `guncelle.bat` dosyasına çift tıklamaktır.

### 1. Git for Windows

https://git-scm.com/download/win adresinden kurun. Kurulum sorularında varsayılanlar yeterlidir.

### 2. Origin komut satırı ve oturum

Bu depo özeldir. `git clone` ve `git pull` için Origin oturumu gerekir.

Bu ortamdaki Origin CLI (`origin` 2026.11.03) şunu yazıyor: dizüstü bilgisayarda önce `origin auth login` (tarayıcı), sonra `origin auth setup-git`. Bu komut git’i, `origin.cursor.com` için Origin CLI kimliği kullanacak şekilde ayarlar. Klon, HTTPS üzerindendir:

```bat
origin repo clone berk-ayd-n/geokontrol
```

Aynı iş, Git ile:

```bat
git clone https://origin.cursor.com/berk-ayd-n/geokontrol.git
```

`origin auth login` tarayıcıda Cursor hesabını açar. `origin auth status` oturumu gösterir. Oturum yoksa klon ve `guncelle.bat` reddedilir.

Origin CLI kurulumu için bu ikilinin kendi yardımında Windows `.exe` adresi yok. Arama ile bulunan Cursor başlangıç notu kurulumu şöyle veriyor (bu sayfa buradan açılınca 404 döndü, satır satır yeniden okunamadı):

```bat
curl -fsSL https://downloads.cursor.com/origin/install.sh | sh
```

Bu komut macOS, Linux ve Windows’ta Git Bash içindir. Yerel bir Windows kurulum dosyası bu ortamda doğrulanamadı. Üçüncü taraf notlar (2026-08) Windows’ta WSL istediğini yazıyor; o notlar burada yeniden denenmedi. Git Bash’te kurulum olmazsa Ubuntu WSL içinde aynı iki komutu (`origin auth login`, `origin auth setup-git`) çalıştırın, klonu yine Windows klasöründe değil, WSL ev dizininde alın. `guncelle.bat` ise Git for Windows’un gördüğü kopyada çalışır. WSL ve Windows Git ayrı kopyalarsa çift tık o kopyayı güncellemez.

Kullanıcı adı ve parola ile düz `git clone` bu ortamda denenemedi. Doğrulanan yol Origin CLI oturumudur.

### 3. İlk kurulum ve sonraki güncellemeler

Klonlanan klasörde bir kez:

```bat
py -3.13 -m pip install -e .
```

`py` yoksa `python -m pip install -e .`

Bundan sonra her güncellemede `guncelle.bat` dosyasına çift tıklayın. Betik kendi klasöründe `git pull --ff-only origin main` çalıştırır, ardından `py -3.13 -m pip install -e .` kurar. `py` yoksa veya 3.13 bulunamazsa `python` dener. Pencere sonda açık kalır.

Kontrol için PDF’yi `kontrol.bat` üzerine bırakın.

PDF çıkarımı tahmindir. Grafik sayfalarında sayı eksendedir; Türkçe Tesseract (`--ocr`) bu grafiklerden güvenilir sayı çıkarmaz, bu yüzden varsayılan kapalıdır. Taranmış (görüntüsü alınmış) sayfalar için Tesseract kuruluysa `--ocr` eklenebilir.

Örnek hesap dosyası (gerçek sondaj değildir):

```bat
py -3.13 -m geokontrol ornek -o ornek
```

Ekim 2026 tarihli örnek geoteknik raporun kontrol çıktısı `examples/gercek_geoteknik_kontrol.html` dosyasındadır. Kaynak PDF depoya konmamıştır.

## Sonraki aşama

Tebliğ, etüdü veri raporu ve geoteknik rapor olarak ayırır. Birinci sürüm yalnız geoteknik raporu okur. Veri raporu girişi (sondaj logu, ham SPT, jeofizik, presiyometre, vane, laboratuvar) ve bununla tasarım kabullerinin çapraz kontrolü sonraki sürüme bırakıldı. `geokontrol/capraz.py` ve `oku_veri_raporu` bu iş için duruyor; komut satırına bağlı değildir.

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
py -3.13 -m pip install -e ".[dev]"
py -3.13 -m pytest
```

Bu depo Python 3.13.18 üzerinde kurulup test edilmiştir.
