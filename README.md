# VeriSonuç ve ZeminProfil3D

Bu depoda iki program vardır. İkisi de pencerenin içinde sonuç gösterir. Tarayıcı kendiliğinden açılmaz.

Hesap kontrol programı (GEOKONTROL) ertelendi. Kodu git geçmişindedir. Onu içeren son kayıt `f37ad9a` (`Find a per-user Tesseract install and let the user pick the exe`).

## Kurulum (Windows, Python 3.13)

`python --version` çalışmalıdır. Betikler önce `python` kullanır. `python` yoksa `py -3.13` denenir; `py` önce çağrılmaz.

```bat
cd %USERPROFILE%\Documents
git clone https://github.com/berkaydinn77-max/geokontrol.git
cd geokontrol
python -m pip install -U pip
python -m pip install -e .
```

`git` tanınmazsa:

```bat
"%ProgramFiles%\Git\cmd\git.exe" clone https://github.com/berkaydinn77-max/geokontrol.git
```

`verisonuc.bat` ve `zeminprofil3d.bat` her açılışta `git pull` dener. Yeni kayıt geldiyse `python -m pip install -e . -q` kurar. Git veya kurulum olmazsa uyarı yazıp eldeki sürümle açılır.

## VeriSonuç

Veri raporu PDF'ini okuyup deneyleri özetler. Raporu imzalayan mühendis sorumludur. Sonuçlar program penceresinde görünür.

`verisonuc.bat` dosyasına çift tıklayın. Masaüstü kısayolu için `verisonuc_kisayol.bat` dosyasına bir kez çift tıklayın.

```bat
python -m verisonuc
python -m verisonuc ozet rapor.pdf -o cikti_klasoru
```

Pencerede PDF'i ve isteğe bağlı sayfa aralığını seçip **Özetle** deyin. Üstte sayfa, kayıt, şüpheli değer ve sondaj sayacı vardır. İlk sekme **Rapor Özeti**dir: sondaj, toplam boy, YASS, deney türü tablosu (olmayan tür **yok**), kuyu–derinlik matrisi ve yalnız okunan sayılardan kurulan kısa cümleler. Satıra tıklayınca ilgili tablo açılır. Sonra Deneyler, **Tüm Sonuçlar**, **Jeofizik**, Kontrol Edilmeli ve Grafikler gelir. Son sekme **3B Profil**dir; ilk açılışta bellekten yüklenir. **3B Profil** düğmesi bu sekmeye geçer.

Deneyler sekmesinde sondaj ve deney ağacı, seçilen satırın derinliği, sayfa numarası ve güveni durur. Düşük güvenli satır sarıdır ve değerin başında ? vardır. Sondaj logundaki SPT ham darbe olarak okunur; ret için N ve eşdeğer N uydurulmaz. N60 ve (N1)60, Ayarlar’daki enerji oranıyla türetilir (varsayılan %60) ve ham N’den ayrı durur. YASS, yeraltı suyu hücresinden okunur. Koordinat ve yan derinlik kutusu YASS sayılmaz; okunamazsa hücre boş kalır. Kuyu derinliği log başlığından veya kuyu sonundan gelir. Logun arka sayfası, önceki logun kuyusuna bağlanır. «Sondaj No» sütun başlığı kuyu adı olmaz. Jeofizik sekmesinde Vs–derinlik ve özdirenç grafikleri vardır. Vs30 yalnız rapordaki sonuç satırından alınır; TBDY sınıf sınırları (360, 760, 1500) ölçüm diye yazılmaz. Eğri tablosuzsa özette de «grafik olarak var, sayısallaştırılmadı» denir, «yok» denmez.

Excel ve HTML ancak **Dışa Aktar** ile yazılır. İlk sayfa Rapor Özeti’dir. Diğer sayfalar: Özet, Sondajlar, Tabakalar, deney türü başına bir sayfa, Jeofizik, Tüm Sonuçlar, Sondaj özeti, Kaynak. Aktarım sayfası düz listedir.

Okunanlar: sondaj (no, derinlik, koordinat, kot, YASS), zemin tanımı, sondaj logundaki SPT (15 cm darbeleri, N, ret), su muhtevası, birim hacim ağırlık, özgül ağırlık, elek ve hidrometre, Atterberg, USCS, serbest basınç, üç eksenli, kesme kutusu, konsolidasyon, şişme, permeabilite, kaya (UCS, Is(50), RQD, TCR, SCR), jeofizik (Vs, Vp, Vs30, f0, özdirenç), kimyasal, CPT, presiyometre. Her değerde sayfa numarası durur.

Metin katmanı varsa okuyucu çalışmaz. Taranmış sayfada tercih Tesseract ve Türkçe dil paketidir (`tur`). Kurulum: https://github.com/UB-Mannheim/tesseract/wiki adresindeki Windows kurucusunda Turkish kutusunu işaretleyin. Yol `C:\Users\KULLANICI\AppData\Local\Tesseract-OCR\tesseract.exe` veya `C:\Program Files\Tesseract-OCR\tesseract.exe` olabilir. **Ayarlar → Tesseract'ı Göster...** ile `tesseract.exe` seçilir. Tesseract yoksa pip ile gelen yedek okuyucu denenir. Su muhtevası kap ağırlıklarından yeniden hesaplanır (TS EN ISO 17892-1). Uymayan değer silinmez, ? ile işaretlenir.

Taranmış veya eğik föylerde ondalık ayracı kaybolabilir. Grafik eğrisi sayısallaştırılmaz. Bu program taşıma gücü hesabı yapmaz.

## ZeminProfil3D

Saha araştırma verisini pencerenin içinde üç boyutlu zemin profili olarak gösterir. Sondajlar koordinatında, katman renkleriyle; deneyler derinliklerinde; YASS, jeofizik ve katman yüzeyleri aynı görünürdedir. Ayrıntı için noktanın üzerine gelinir veya tıklanır.

`zeminprofil3d.bat` dosyasına çift tıklayın. Masaüstü simgesi için bir kez `zeminprofil3d_kisayol.bat`.

1. **Aç** veya **VeriSonuç'tan Aç** ile Excel'i seçin. **Örnek veri** sentetik bir saha çizer. **Boş şablon** elle doldurulacak dosyayı yazar.
2. Şüpheli hücreler `?` ile işaretlenir ve listelenir. Sondaj adı boş satırlar **Atanmamış** grubundadır; listeden bir kuyuya atanır. Koordinatı olmayan kuyu yerel bir noktaya konur; tabloda Y (doğu), X (kuzey) ve kot yazılır. Katmanı olmayan kuyu gri kolon olarak çizilir.
3. **Profili Oluştur** 3B profili, planı, kesiti ve derinlik–deney matrisini sekmelere çizer. Sol tuş döndürür, tekerlek yakınlaştırır.
4. **Kesit Al** sondaj sırasını seçer. **Dışa Aktar** HTML veya PNG kaydeder; tarayıcı açılmaz.

```bat
python -m zeminprofil3d sablon -o sablon.xlsx
```

Şablonda Y sağa (easting), X yukarı (northing) değeridir. Sistem `ITRF96_TM3`, `ED50_TM3`, `WGS84` veya `lokal` olabilir. Dilim, 3° TM merkez meridyenidir. ED50 ile ITRF arasında datum kaydırması yapılmaz. Sözleşme: `docs/zeminprofil3d-veri-sozlesmesi.md`.

Windows'ta pywebview kurulabilirse 3B sekme Edge WebView2 ile Plotly gösterir. Kurulamazsa aynı sekmede yerleşik görünüm kalır. Kesit ve matris her zaman pencerenin içindedir.

Aynı görünüm VeriSonuç penceresinin son sekmesidir. Nasıl eklenir: `docs/zeminprofil3d-sekme.md`. `zeminprofil3d.bat` aynı bileşeni tek başına açar.

Örnek saha `examples/zeminprofil3d/ornek_saha.xlsx` dosyasındadır. Gerçek sondaj değildir.

## Test

```bat
python -m pip install -e ".[dev]"
python -m pytest
```
