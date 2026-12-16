"""PDF sayfasını okur. Metin katmanı varsa okuyucu çalışmaz."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from pathlib import Path

import pymupdf
from PIL import Image

from verisonuc import onbellek
from verisonuc.modeller import HamSayfa, HucreHam, Kelime
from verisonuc.ocr_motor import motor_sec, oku_goruntu, yon_bul
from verisonuc.onisle import hazirla
from verisonuc.sinifla import sinif_bul

Ilerleme = Callable[[int, int, str], None]


def metin_yeterli(metin: str) -> bool:
    return sum(1 for c in metin if c.isalnum()) >= 40


def _plumber_tablolar(yol: Path, sayfa_no: int) -> list[list[list[HucreHam]]]:
    import pdfplumber
    cikti = []
    with pdfplumber.open(str(yol)) as pdf:
        if sayfa_no - 1 >= len(pdf.pages):
            return []
        sayfa = pdf.pages[sayfa_no - 1]
        for tablo in sayfa.extract_tables() or []:
            satirlar = []
            for satir in tablo:
                if not satir:
                    continue
                hucre = []
                for h in satir:
                    if h is None:
                        hucre.append(HucreHam("", 100))
                    else:
                        metin = " ".join(str(h).replace("\n", " ").split())
                        hucre.append(HucreHam(metin, 100))
                if any(h.metin for h in hucre):
                    satirlar.append(hucre)
            if len(satirlar) >= 2:
                cikti.append(satirlar)
    return cikti


def _pymupdf_kelime(page) -> list[Kelime]:
    cikti = []
    for w in page.get_text("words") or []:
        # x0, y0, x1, y1, word, block, line, word_no
        cikti.append(Kelime(str(w[4]), float(w[0]), float(w[1]), float(w[2]), float(w[3]), 100))
    return cikti


def _zoom(page) -> float:
    imgs = page.get_images(full=True) or []
    if not imgs or page.rect.height <= 0:
        return 2.6
    en = max((im[3] or 0) for im in imgs)
    dogal = en / float(page.rect.height)
    return max(2.2, min(3.4, dogal if dogal > 0 else 2.6))


def _kucult(img: Image.Image, sinir: int = 2000) -> Image.Image:
    en = max(img.size)
    if en <= sinir:
        return img
    oran = sinir / en
    return img.resize(
        (max(1, int(img.width * oran)), max(1, int(img.height * oran))),
        Image.Resampling.LANCZOS,
    )


def _std(pix) -> tuple[float, float]:
    data = pix.samples
    if not data:
        return 0.0, 0.0
    step = max(1, len(data) // 3000)
    vals = data[::step]
    ort = sum(vals) / len(vals)
    deg = (sum((v - ort) ** 2 for v in vals) / len(vals)) ** 0.5
    return ort, deg


def _baskin_gorsel(doc, page) -> Image.Image | None:
    """Boş beyaz katmanı atlayıp asıl form görüntüsünü alır."""
    aday = []
    for im in page.get_images(full=True) or []:
        w, h = im[2] or 0, im[3] or 0
        if w * h < 250_000:
            continue
        try:
            pix = pymupdf.Pixmap(doc, im[0])
        except Exception:
            continue
        ort, deg = _std(pix)
        if deg < 20 or (ort > 230 and deg < 40):
            continue
        aday.append((w * h, im))
    if not aday:
        return None
    aday.sort(key=lambda x: x[0], reverse=True)
    im = aday[0][1]
    try:
        pix = pymupdf.Pixmap(doc, im[0])
    except Exception:
        return None
    if pix.n > 3:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    mode = "RGB" if pix.n >= 3 else "L"
    try:
        img = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
    except Exception:
        return None
    if img.mode != "RGB":
        img = img.convert("RGB")
    return _kucult(img, 2000)


def _goruntu(doc, page) -> Image.Image:
    baskin = _baskin_gorsel(doc, page)
    if baskin is not None:
        return baskin
    zoom = _zoom(page)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    return _kucult(img, 1700)


def _cevir(img: Image.Image, derece: int) -> Image.Image:
    if derece % 360 == 0:
        return img
    return img.rotate(-derece, expand=True, fillcolor=255)


def _ocr_sayfa(img: Image.Image, motor: str) -> tuple[str, list[Kelime], int]:
    from verisonuc.sinifla import sinif_bul as _sf

    def bir_kez(goruntu, aci):
        try:
            hazir = hazirla(goruntu)
            kelimeler = oku_goruntu(hazir, motor)
        except Exception:
            return -1, "", [], aci
        metin = _kelime_metni(kelimeler)
        kod, _ad, _e = _sf(metin)
        skor = 0 if kod in {"fotograf", "metin"} else 2
        skor += min(6, sum(1 for k in kelimeler if any(c.isalpha() for c in k.metin)) // 15)
        return skor, metin, kelimeler, aci

    yon = yon_bul(img)
    adaylar = [yon]
    for ekstra in (0, 90, 270, 180):
        if ekstra not in adaylar:
            adaylar.append(ekstra)
    en_iyi = None
    for i, aci in enumerate(adaylar):
        skor, metin, kelimeler, _a = bir_kez(_cevir(img, aci), aci)
        if en_iyi is None or skor > en_iyi[0]:
            en_iyi = (skor, metin, kelimeler, aci)
        if skor < 0:
            break
        # İlk deneme başlığı bulduysa diğer dönüşleri deneme.
        if i == 0 and skor >= 2 and len(metin) > 80:
            break
        if en_iyi[0] >= 4:
            break
    assert en_iyi is not None
    return en_iyi[1], en_iyi[2], en_iyi[3], en_iyi[0] < 0


def _spt_seridi(img: Image.Image, motor: str) -> str:
    """Logun darbe sütunu. Tam sayfa OCR 1,50'yi 4,50 okuyabiliyor."""
    from verisonuc.ocr_motor import oku_goruntu
    from verisonuc.onisle import hazirla

    w, h = img.size
    serit = img.crop((int(w * 0.04), int(h * 0.30), int(w * 0.50), int(h * 0.86)))
    try:
        kelimeler = oku_goruntu(hazirla(serit), motor)
    except Exception:
        return ""
    metin = _kelime_metni(kelimeler)
    return "\n".join(s for s in metin.splitlines() if "50/" in s or "50 /" in s)


def _ocr_yazi(img: Image.Image, psm: int) -> str:
    from verisonuc.ocr_motor import OCR_SURE, tessdata_dizini, tesseract_durum, tesseract_exe

    exe = tesseract_exe()
    if not exe:
        return ""
    try:
        import pytesseract
    except Exception:
        return ""
    pytesseract.pytesseract.tesseract_cmd = exe
    durum, _metin = tesseract_durum()
    lang = "tur+eng" if durum == "hazir" else "eng"
    ek = ""
    tess = tessdata_dizini(exe)
    if tess is not None:
        ek = f' --tessdata-dir "{tess}"'
    try:
        return pytesseract.image_to_string(
            img, lang=lang, config=f"--psm {psm}{ek}", timeout=OCR_SURE,
        ) or ""
    except Exception:
        return ""


def _sayfa_resmi(page, zoom: float) -> Image.Image:
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def _esik(img: Image.Image, t: int = 160) -> Image.Image:
    from PIL import ImageOps

    gri = ImageOps.autocontrast(img.convert("L"))
    return gri.point(lambda p, esik=t: 0 if p < esik else 255)


def _serit_metin(kutu: Image.Image, n: int = 7) -> list[str]:
    kw, kh = kutu.size
    cikti = []
    for i in range(n):
        serit = kutu.crop((0, max(0, int(kh * i / n) - 3), kw, min(kh, int(kh * (i + 1) / n) + 8)))
        satir = " ".join(_ocr_yazi(serit, 7).split())
        if satir and any(c.isdigit() for c in satir):
            cikti.append(satir)
    return cikti


def _pres_kutu(page) -> str:
    """Fotoğraftaki sonuç kutusu. Tam sayfa okuması PL ve Em'i kaçırıyor."""
    from PIL import ImageOps

    from verisonuc.birimler import yumusat

    try:
        img = _sayfa_resmi(page, 3.5)
    except Exception:
        return ""
    w, h = img.size
    parca = []
    ust = _esik(img.crop((int(w * 0.02), int(h * 0.06), int(w * 0.98), int(h * 0.32))))
    baslik = _ocr_yazi(ust, 6).strip()
    if baslik:
        parca.append(baslik)
    kutu = img.crop((int(w * 0.46), int(h * 0.58), int(w * 0.98), int(h * 0.82)))
    gri = ImageOps.autocontrast(kutu.convert("L"))
    parca.extend(_serit_metin(gri))
    for satir in _serit_metin(_esik(kutu)):
        y = yumusat(satir)
        if "pl" in y and "elastisite" not in y and re.search(r"\d+[.,]\d+", satir):
            parca.append(satir)
    metin = "\n".join(parca)
    y = yumusat(metin)
    if not any(k in y for k in ("pl", "elastisite", "em", "sk-")):
        return ""
    return metin


def _su_kutu(page) -> str:
    """Atterberg formunun sol tablosu. Su muhtevası satırı tam sayfada kayboluyor."""
    from PIL import ImageOps

    try:
        img = _sayfa_resmi(page, 2.6).convert("L")
        img = ImageOps.autocontrast(img)
    except Exception:
        return ""
    w, h = img.size
    sol = img.crop((int(w * 0.03), int(h * 0.10), int(w * 0.62), int(h * 0.58)))
    from verisonuc.birimler import yumusat

    satirlar = []
    for satir in _ocr_yazi(sol, 6).splitlines():
        y = yumusat(satir)
        if any(k in y for k in ("muhtev", "sondaj", "derinlik", "sk-")):
            satirlar.append(satir.strip())
    return "\n".join(s for s in satirlar if s)


def _form_ek(page, metin: str) -> str:
    from verisonuc.birimler import yumusat

    # Virgül, yumusat'ta düşer; 32,64 var mı diye bakmadan önce noktaya çevrilir.
    ham = re.sub(r"(\d)\s*,\s*(\d)", r"\1.\2", metin or "")
    y = yumusat(ham)
    ek = []
    pres = ("presiyometre" in y or "pressuremeter" in y) and (
        "deney der" in y or "test depth" in y or "deney raporu" in y
    )
    if pres and not re.search(r"(?:elastisite|em\s*\(?\s*kg).{0,40}\d+[.,]\d+", y):
        kutu = _pres_kutu(page)
        if kutu:
            ek.append(kutu)
    form = ("atterberg" in y or "likit limit" in y) and "plastik limit" in y
    if form and not re.search(r"su\s+muhtev\w*.{0,40}\d+[.,]\d+", y):
        kutu = _su_kutu(page)
        if kutu:
            ek.append(kutu)
    return "\n".join(ek)


def _kelime_metni(kelimeler: list[Kelime]) -> str:
    if not kelimeler:
        return ""
    from verisonuc.tablo_kur import satirlara_bol
    return "\n".join(" ".join(k.metin for k in s) for s in satirlara_bol(kelimeler))


def _isle_sayfa(yol: str, no: int, motor: str, karma: str | None, onbellek_acik: bool) -> HamSayfa:
    doc = pymupdf.open(yol)
    try:
        page = doc[no - 1]
        metin = page.get_text("text") or ""
        if metin_yeterli(metin):
            kod, ad, etiket = sinif_bul(metin)
            ham = HamSayfa(
                no=no, metin=metin, kelimeler=_pymupdf_kelime(page),
                tablolar=[], kaynak="metin", motor="metin", aci=0,
                sinif=kod, sinif_adi=ad, etiketler=etiket,
            )
        else:
            kayit = None
            zaman = False
            if onbellek_acik and karma:
                kayit = onbellek.yukle(karma, motor, no)
            if kayit:
                metin_o, kelimeler, aci = kayit
            else:
                if motor == "yok":
                    metin_o, kelimeler, aci = "", [], 0
                else:
                    metin_o, kelimeler, aci, zaman = _ocr_sayfa(_goruntu(doc, page), motor)
                if onbellek_acik and karma and motor != "yok" and not zaman:
                    onbellek.kaydet(karma, motor, no, metin_o, kelimeler, aci)
            if not zaman and motor != "yok":
                from verisonuc.log_spt import log_mu
                if log_mu(metin_o):
                    ek = _spt_seridi(_goruntu(doc, page), motor)
                    if ek:
                        metin_o = metin_o + "\n" + ek
                if motor == "tesseract":
                    ek = _form_ek(page, metin_o)
                    if ek:
                        metin_o = metin_o + "\n" + ek
            if zaman:
                kod, ad, etiket = "zaman", "Okuma zaman aşımı", set()
            else:
                kod, ad, etiket = sinif_bul(metin_o)
            ham = HamSayfa(
                no=no, metin=metin_o, kelimeler=kelimeler, tablolar=[],
                kaynak="ocr", motor=motor, aci=aci,
                sinif=kod, sinif_adi=ad, etiketler=etiket,
            )
    finally:
        doc.close()
    if ham.kaynak == "metin":
        try:
            ham.tablolar = _plumber_tablolar(Path(yol), no)
        except Exception:
            ham.tablolar = []
    else:
        from verisonuc.tablo_kur import kelimeden_tablolar
        ham.tablolar = kelimeden_tablolar(ham.kelimeler, ham.sinif)
    return ham


def oku_pdf(
    yol: str | Path,
    ilk: int | None = None,
    son: int | None = None,
    ilerleme: Ilerleme | None = None,
    iptal: threading.Event | None = None,
    motor_tercih: str = "otomatik",
    onbellek_acik: bool = True,
    workers: int = 2,
) -> tuple[list[HamSayfa], int, str, str]:
    """(sayfalar, toplam sayfa, motor, uyarı)."""
    yol = Path(yol)
    doc = pymupdf.open(str(yol))
    try:
        if doc.needs_pass:
            from verisonuc import VeriSonucHatasi
            raise VeriSonucHatasi("PDF şifreli. Şifresiz bir kopya kullanın.")
        toplam = doc.page_count
        metinli = []
        for i, page in enumerate(doc, start=1):
            metinli.append(metin_yeterli(page.get_text("text") or ""))
    finally:
        doc.close()

    a = 1 if ilk is None else max(1, ilk)
    b = toplam if son is None else min(toplam, son)
    if a > b:
        from verisonuc import VeriSonucHatasi
        raise VeriSonucHatasi("Sayfa aralığı geçersiz. İlk sayfa, son sayfadan büyük olamaz.")

    gorsel_var = any(not metinli[n - 1] for n in range(a, b + 1))
    motor, uyari = ("metin", "")
    if gorsel_var:
        motor, uyari = motor_sec(motor_tercih)
        if motor == "yok":
            from verisonuc import VeriSonucHatasi
            raise VeriSonucHatasi(uyari)

    karma = onbellek.dosya_karma(yol) if (gorsel_var and onbellek_acik) else None
    n_is = b - a + 1
    sonuclar: dict[int, HamSayfa] = {}
    bitti = 0
    kilit = threading.Lock()

    def bitir(ham: HamSayfa):
        nonlocal bitti
        with kilit:
            sonuclar[ham.no] = ham
            bitti += 1
            if ilerleme:
                ilerleme(bitti, n_is, f"Sayfa {ham.no} / {toplam} — {ham.sinif_adi}")

    isler = list(range(a, b + 1))
    # Metin sayfaları hızlıdır; görüntü sayfaları havuzda.
    gorseller = [n for n in isler if not metinli[n - 1]]
    yazilar = [n for n in isler if metinli[n - 1]]
    for n in yazilar:
        if iptal is not None and iptal.is_set():
            break
        bitir(_isle_sayfa(str(yol), n, motor, karma, onbellek_acik))

    if gorseller and not (iptal is not None and iptal.is_set()):
        from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
        havuz = max(1, workers)
        bekleyen = set()
        sira = 0
        with ThreadPoolExecutor(max_workers=havuz) as ex:
            while sira < len(gorseller) or bekleyen:
                if iptal is not None and iptal.is_set():
                    break
                while sira < len(gorseller) and len(bekleyen) < havuz:
                    n = gorseller[sira]
                    bekleyen.add(ex.submit(_isle_sayfa, str(yol), n, motor, karma, onbellek_acik))
                    sira += 1
                if not bekleyen:
                    break
                done, bekleyen = wait(bekleyen, return_when=FIRST_COMPLETED)
                for fu in done:
                    bitir(fu.result())
    sayfalar = [sonuclar[n] for n in isler if n in sonuclar]
    return sayfalar, toplam, motor, uyari
