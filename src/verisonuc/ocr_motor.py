"""Okuyucu seçimi.

Tercih Tesseract + Türkçe (`tur`). Başlıkları RapidOCR'den daha doğru okur.
Tesseract yoksa pip ile gelen RapidOCR yedek olur; şüpheli değer çoğalır.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

# Dört çekirdekte birden çok Tesseract, OpenMP ile kilitlenebiliyor.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

OCR_SURE = 25

from verisonuc.ayarlar import tesseract_kayitli
from verisonuc.modeller import Kelime

_KURULUM = (
    "Türkçe okuyucu (Tesseract) bulunamadı.\n\n"
    "Kurulum:\n"
    "1. https://github.com/UB-Mannheim/tesseract/wiki adresinden Windows kurucusunu indirin.\n"
    "2. Kurulumda Additional language data (ek diller) listesinden Turkish — tur kutusunu işaretleyin.\n"
    "3. Kurulum yolu şunlardan biri olabilir:\n"
    "   - C:\\Users\\KULLANICI\\AppData\\Local\\Tesseract-OCR\\tesseract.exe\n"
    "   - C:\\Program Files\\Tesseract-OCR\\tesseract.exe\n"
    "4. Tesseract'ı Göster düğmesiyle tesseract.exe dosyasını seçin. Yol kaydedilir.\n\n"
    "Tesseract kurulana kadar program, pip ile gelen yedek okuyucuyu dener. "
    "Yedek okuyucu Türkçe başlıklarda zayıftır. '?' işaretli satırları siz kontrol edin."
)

_TUR_YOK = (
    "Tesseract bulundu fakat Türkçe dil paketi (tur) yok.\n\n"
    "Kurucuyu yeniden çalıştırın (UB Mannheim). Ek diller listesinden Turkish kutusunu işaretleyin.\n"
    "https://github.com/UB-Mannheim/tesseract/wiki\n\n"
    "Dil paketi olmadan Türkçe başlıklar eksik okunur."
)


def _dosya(yol: str | Path | None) -> str | None:
    if not yol:
        return None
    aday = Path(yol)
    if aday.is_file():
        return str(aday)
    if aday.is_dir():
        exe = aday / "tesseract.exe"
        if exe.is_file():
            return str(exe)
    return None


def _kayit_defteri() -> str | None:
    if os.name != "nt":
        return None
    try:
        import winreg
    except ImportError:
        return None
    for kovan in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(kovan, r"Software\Tesseract-OCR") as anahtar:
                deger, _tur = winreg.QueryValueEx(anahtar, "InstallDir")
        except OSError:
            continue
        bulunan = _dosya(str(deger).strip()) if deger else None
        if bulunan:
            return bulunan
    return None


def tesseract_bul(
    ortam: dict | None = None,
    which=None,
    kayitci=None,
) -> str | None:
    """Kayıtlı ayar, TESSERACT_CMD, PATH, AppData, Program Files, kayıt defteri."""
    env = os.environ if ortam is None else ortam
    which = shutil.which if which is None else which
    kayitci = _kayit_defteri if kayitci is None else kayitci

    kayitli = tesseract_kayitli(env)
    if kayitli:
        bulunan = _dosya(kayitli)
        if bulunan:
            return bulunan

    komut = str(env.get("TESSERACT_CMD") or "").strip()
    if komut:
        bulunan = _dosya(komut)
        if bulunan:
            return bulunan

    try:
        yolda = which("tesseract")
    except (OSError, TypeError):
        yolda = None
    if yolda:
        bulunan = _dosya(yolda)
        if bulunan:
            return bulunan

    yerel = env.get("LOCALAPPDATA")
    if yerel:
        bulunan = _dosya(Path(yerel) / "Tesseract-OCR" / "tesseract.exe")
        if bulunan:
            return bulunan

    for anahtar, sabit in (
        ("ProgramFiles", r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        ("ProgramFiles(x86)", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    ):
        kok = env.get(anahtar)
        if kok:
            bulunan = _dosya(Path(kok) / "Tesseract-OCR" / "tesseract.exe")
            if bulunan:
                return bulunan
        bulunan = _dosya(sabit)
        if bulunan:
            return bulunan

    try:
        return _dosya(kayitci())
    except Exception:
        return None


def tessdata_dizini(exe: str) -> Path | None:
    yan = Path(exe).resolve().parent / "tessdata"
    return yan if yan.is_dir() else None


def tesseract_hazirla(exe: str) -> None:
    """Bulunan exe için tessdata klasörünü işaretle."""
    tess = tessdata_dizini(exe)
    if tess is not None and not os.environ.get("TESSDATA_PREFIX"):
        os.environ["TESSDATA_PREFIX"] = str(tess.parent)


def tesseract_exe() -> str | None:
    bulunan = tesseract_bul()
    if bulunan:
        tesseract_hazirla(bulunan)
    return bulunan


def _tessdata_arg(exe: str) -> list[str]:
    tess = tessdata_dizini(exe)
    if tess is None:
        return []
    return ["--tessdata-dir", str(tess)]


def _diller(exe: str) -> set[str]:
    try:
        cikti = subprocess.run(
            [exe, "--list-langs", *_tessdata_arg(exe)],
            check=False, capture_output=True, text=True, timeout=20,
            env=os.environ.copy(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return set()
    diller = set()
    for satir in (cikti.stdout or "").splitlines() + (cikti.stderr or "").splitlines():
        s = satir.strip().lower()
        if s and " " not in s and not s.startswith("list"):
            diller.add(s)
    return diller


def tesseract_durum() -> tuple[str, str]:
    """('hazir'|'tur_yok'|'yok', kullanıcı metni)."""
    exe = tesseract_exe()
    if not exe:
        return "yok", _KURULUM
    diller = _diller(exe)
    if "tur" not in diller:
        return "tur_yok", f"{_TUR_YOK}\n\nBulunan program:\n{exe}"
    return "hazir", ""


def rapidocr_var() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except ImportError:
        return False


def motor_sec(tercih: str = "otomatik") -> tuple[str, str]:
    """(motor kodu, uyarı metni). motor: tesseract | rapid | yok."""
    durum, metin = tesseract_durum()
    if tercih == "tesseract":
        if durum == "hazir":
            return "tesseract", ""
        return ("rapid", metin) if rapidocr_var() else ("yok", metin)
    if tercih == "rapid":
        if rapidocr_var():
            return "rapid", "Yedek okuyucu seçildi. Türkçe başlıklar zayıf olabilir."
        return "yok", "Yedek okuyucu (rapidocr) kurulu değil."
    if durum == "hazir":
        return "tesseract", ""
    if rapidocr_var():
        uyari = metin or "Tesseract yok. Yedek okuyucu kullanılacak."
        return "rapid", uyari
    return "yok", metin or _KURULUM


def _tesseract_oku(img, lang: str) -> list[Kelime]:
    import pytesseract

    exe = tesseract_exe()
    if exe:
        pytesseract.pytesseract.tesseract_cmd = exe
    ek = ""
    if exe:
        tess = tessdata_dizini(exe)
        if tess is not None:
            ek = f' --tessdata-dir "{tess}"'
    veri = pytesseract.image_to_data(
        img, lang=lang, output_type=pytesseract.Output.DICT, config="--psm 6" + ek,
        timeout=OCR_SURE,
    )
    cikti = []
    n = len(veri.get("text") or [])
    for i in range(n):
        metin = (veri["text"][i] or "").strip()
        if not metin:
            continue
        try:
            guven = float(veri["conf"][i])
        except (TypeError, ValueError):
            guven = -1
        if guven < 0:
            continue
        x, y = int(veri["left"][i]), int(veri["top"][i])
        w, h = int(veri["width"][i]), int(veri["height"][i])
        cikti.append(Kelime(metin, x, y, x + w, y + h, guven))
    return cikti


_RAPID = None


def _rapid_oku(img) -> list[Kelime]:
    global _RAPID
    if _RAPID is None:
        from rapidocr_onnxruntime import RapidOCR
        _RAPID = RapidOCR()
    import numpy as np
    dizi = np.array(img.convert("RGB"))
    sonuc, _sure = _RAPID(dizi)
    cikti = []
    for satir in sonuc or []:
        kutu, metin, skor = satir[0], satir[1], float(satir[2])
        xs = [p[0] for p in kutu]
        ys = [p[1] for p in kutu]
        cikti.append(Kelime(str(metin), min(xs), min(ys), max(xs), max(ys), skor * 100.0))
    return cikti


def oku_goruntu(img, motor: str) -> list[Kelime]:
    if motor == "tesseract":
        durum, _ = tesseract_durum()
        lang = "tur+eng" if durum == "hazir" else "eng"
        return _tesseract_oku(img, lang)
    if motor == "rapid":
        return _rapid_oku(img)
    return []


def yon_bul(img) -> int:
    """Tesseract OSD: sayfayı dikleştirmek için saat yönünde derece."""
    exe = tesseract_exe()
    if not exe:
        return 0
    try:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = exe
        ek = ""
        tess = tessdata_dizini(exe)
        if tess is not None:
            ek = f' --tessdata-dir "{tess}"'
        osd = pytesseract.image_to_osd(img, lang="osd", timeout=8, config=ek.strip())
    except Exception:
        return 0
    for satir in osd.splitlines():
        if satir.strip().lower().startswith("rotate:"):
            try:
                return int(satir.split(":")[1].strip()) % 360
            except ValueError:
                return 0
    return 0
