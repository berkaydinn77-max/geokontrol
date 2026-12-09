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

from verisonuc.modeller import Kelime

_KURULUM = (
    "Türkçe okuyucu (Tesseract) bulunamadı.\n\n"
    "Kurulum:\n"
    "1. https://github.com/UB-Mannheim/tesseract/wiki adresinden Windows kurucusunu indirin.\n"
    "2. Kurulumda Additional language data (ek diller) listesinden Turkish — tur kutusunu işaretleyin.\n"
    "3. Kurulum yolu çoğunlukla şudur: C:\\Program Files\\Tesseract-OCR\\tesseract.exe\n"
    "4. VeriSonuç'u kapatıp yeniden açın.\n\n"
    "Tesseract kurulana kadar program, pip ile gelen yedek okuyucuyu dener. "
    "Yedek okuyucu Türkçe başlıklarda zayıftır. '?' işaretli satırları siz kontrol edin."
)

_TUR_YOK = (
    "Tesseract kurulu fakat Türkçe dil paketi (tur) yok.\n\n"
    "Kurucuyu yeniden çalıştırın ve Turkish dilini işaretleyin:\n"
    "https://github.com/UB-Mannheim/tesseract/wiki\n\n"
    "Dil paketi olmadan Türkçe başlıklar eksik okunur."
)


def tesseract_exe() -> str | None:
    ortam = os.environ.get("TESSERACT_CMD", "").strip()
    if ortam and Path(ortam).is_file():
        return ortam
    bulunan = shutil.which("tesseract")
    if bulunan:
        return bulunan
    for aday in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if Path(aday).is_file():
            return aday
    return None


def _diller(exe: str) -> set[str]:
    try:
        cikti = subprocess.run(
            [exe, "--list-langs"],
            check=False, capture_output=True, text=True, timeout=20,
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
        return "tur_yok", _TUR_YOK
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
    veri = pytesseract.image_to_data(
        img, lang=lang, output_type=pytesseract.Output.DICT, config="--psm 6",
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
        osd = pytesseract.image_to_osd(img, lang="osd", timeout=8)
    except Exception:
        return 0
    for satir in osd.splitlines():
        if satir.strip().lower().startswith("rotate:"):
            try:
                return int(satir.split(":")[1].strip()) % 360
            except ValueError:
                return 0
    return 0
