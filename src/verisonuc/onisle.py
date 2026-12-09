"""Sayfa görüntüsünü okuyucuya hazırlar.

Gri ton, kontrast, hafif gürültü temizliği ve küçük eğiklik düzeltmesi.
Sert eşik, temiz formdaki ondalık virgülünü sildiği için yalnız gri
telefon fotoğraflarında uygulanır.
"""

from __future__ import annotations

from PIL import Image, ImageOps


def _egim_acisi(img: Image.Image) -> float:
    """Yatay izdüşüm varyansını büyüten küçük açıyı arar (−8°…8°)."""
    kucuk = img.copy()
    kucuk.thumbnail((700, 700))
    en_iyi, en_skor = 0.0, -1.0
    for derece10 in range(-80, 81, 5):
        derece = derece10 / 10.0
        den = kucuk.rotate(derece, expand=False, fillcolor=255)
        gri = list(den.getdata())
        w, h = den.size
        if w < 20 or h < 20:
            continue
        satir = []
        for y in range(0, h, 2):
            satir.append(sum(gri[y * w:(y + 1) * w]))
        ort = sum(satir) / len(satir)
        skor = sum((v - ort) ** 2 for v in satir) / len(satir)
        if skor > en_skor:
            en_skor = skor
            en_iyi = derece
    return en_iyi if abs(en_iyi) >= 0.4 else 0.0


def _otsu(img: Image.Image) -> Image.Image:
    hist = img.histogram()
    toplam = sum(hist)
    if toplam <= 0:
        return img
    sum_t = sum(i * h for i, h in enumerate(hist))
    sum_b = 0.0
    w_b = 0.0
    en_iyi, esik = 0.0, 128
    for i, h in enumerate(hist):
        w_b += h
        if w_b == 0:
            continue
        w_f = toplam - w_b
        if w_f == 0:
            break
        sum_b += i * h
        m_b = sum_b / w_b
        m_f = (sum_t - sum_b) / w_f
        ayr = w_b * w_f * (m_b - m_f) ** 2
        if ayr > en_iyi:
            en_iyi, esik = ayr, i
    return img.point(lambda p, t=esik: 255 if p > t else 0)


def hazirla(img: Image.Image) -> Image.Image:
    """Beyaz formda çizgiyi inceltmez. Telefon fotoğrafında eşik uygulanır."""
    gri = ImageOps.grayscale(img)
    kucuk = gri.resize((40, 40))
    ornek = list(kucuk.getdata())
    if sum(ornek) / len(ornek) < 110:
        # Bazı taramalar siyah zeminde durur. Form beyaz olmalı.
        gri = ImageOps.invert(gri)
        ornek = list(gri.resize((40, 40)).getdata())
    ort = sum(ornek) / len(ornek)
    beyaz = sum(1 for p in ornek if p > 200) / len(ornek)
    # Beyaz laboratuvar formunda eğiklik araması tablo çizgisini bozuyor.
    if beyaz >= 0.45:
        return gri
    gri = ImageOps.autocontrast(gri, cutoff=1)
    aci = _egim_acisi(gri)
    if abs(aci) >= 1.0:
        gri = gri.rotate(aci, expand=True, fillcolor=255)
    if 90 <= ort <= 170:
        gri = _otsu(gri)
    return gri
