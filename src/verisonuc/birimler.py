"""Türkçe sayı, birim ve sondaj adı.

Bilimsel yazım, birim dönüşümü ve OCR'nin boşlukla böldüğü ondalıklar burada okunur.
"""

from __future__ import annotations

import math
import re


def norm(s: str) -> str:
    s = s.lower()
    return (
        s.replace("ı", "i")
        .replace("İ".lower(), "i")
        .replace("ş", "s")
        .replace("ğ", "g")
        .replace("ü", "u")
        .replace("ö", "o")
        .replace("ç", "c")
    )


def _sayi(deger):
    """Metni float yapar. Binlik nokta ve ondalık virgül desteklenir."""
    if deger is None or deger == "":
        return None
    if isinstance(deger, bool):
        return None
    if isinstance(deger, (int, float)):
        if isinstance(deger, float) and (math.isnan(deger) or math.isinf(deger)):
            return None
        return float(deger)
    metin = str(deger).strip()
    if not metin or metin.lower() in {"-", "—", "yok", "none", "nan"}:
        return None
    metin = metin.replace(" ", "").replace("\u00a0", "")
    metin = metin.replace("%", "")
    metin = re.sub(r"[kK][Pp][Aa]|[kK][Nn]/[mM]3|[mM][mM]|[mM]/[sS]$", "", metin)
    if "," in metin and "." in metin:
        if metin.rfind(",") > metin.rfind("."):
            metin = metin.replace(".", "").replace(",", ".")
        else:
            metin = metin.replace(",", "")
    elif "," in metin:
        metin = metin.replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3}){2,}", metin):
        metin = metin.replace(".", "")
    try:
        return float(metin)
    except ValueError:
        return None

_BILIM = re.compile(
    r"([+-]?\d+(?:[.,]\d+)?)\s*[x×*]\s*10\s*\^?\s*([+-]?\d+)",
    re.IGNORECASE,
)


def yumusat(metin: str) -> str:
    """Başlık karşılaştırması için küçük harf, Türkçe foldsüz, simgeler yazılı."""
    if metin is None:
        return ""
    s = str(metin)
    s = (
        s.replace("φ", "phi")
        .replace("ϕ", "phi")
        .replace("γ", "gamma")
        .replace("σ", "sigma")
        .replace("′", "'")
        .replace("’", "'")
        .replace("–", "-")
        .replace("—", "-")
    )
    s = norm(s)
    s = s.replace("ı", "i")
    s = re.sub(r"[^a-z0-9%'./+-]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sayi(deger):
    """float ya da None. 2,4x10^-8 ve '28,42 %' okunur."""
    if isinstance(deger, str):
        ham = deger.strip()
        m = _BILIM.search(ham.replace(" ", ""))
        if m is None:
            m = _BILIM.search(ham)
        if m:
            taban = _sayi(m.group(1))
            if taban is not None:
                try:
                    return taban * (10 ** int(m.group(2)))
                except OverflowError:
                    return None
    return _sayi(deger)


def parca_sayi(metin: str):
    """'0 75' → 0,75 (OCR noktayı boşluk yapmışsa). Diğerleri sayi()."""
    if metin is None:
        return None
    s = str(metin).strip()
    m = re.fullmatch(r"(\d)\s+(\d{2})", s)
    if m:
        return float(f"{m.group(1)}.{m.group(2)}")
    return sayi(s.replace(" ", ""))


def derinlik_aralik(metin: str) -> tuple[float | None, float | None]:
    """'3,00-3,45' veya '0 75-1,50' → (baş, bitiş). Tek sayıda bitiş None."""
    a, b, _neden, _sup = derinlik_oku(metin)
    return a, b


def derinlik_oku(metin: str) -> tuple[float | None, float | None, str, bool]:
    """Derinlik aralığı. Kaybolmuş virgül yalnız tek aday varsa onarılır ve '?' kalır.

    (baş, bitiş, neden, şüpheli)
    """
    if metin is None:
        return None, None, "", False
    s = str(metin).strip().replace("–", "-").replace("—", "-")
    m = re.search(r"(.+?)\s*-\s*(.+)", s)
    if not m:
        a = parca_sayi(s)
        return a, None, "", False
    a = parca_sayi(m.group(1))
    b = parca_sayi(m.group(2))
    if a is None and b is None:
        return sayi(s), None, "", False
    neden = ""
    sup = False
    if a is not None and b is not None and a > b and a >= 100:
        aday = a / 100.0
        if 0 < aday <= b and (b - aday) <= 3:
            a = aday
            neden = "Ondalık virgülü okunamadı; 100'e bölününce aralık tuttuğu için onarıldı."
            sup = True
    if a is not None and b is not None and a > b:
        sup = True
        neden = (neden + " Başlangıç, bitişten büyük.").strip()
    if a is not None and b is not None and (b - a) > 15:
        sup = True
        neden = (neden + " Aralık 15 m'den uzun.").strip()
    if a is not None and a > 80:
        sup = True
        neden = (neden + " Derinlik 80 m üstü; kuyu boyuyla karşılaştırın.").strip()
    return a, b, neden, sup


def yass_denetle(deger: float | None, kuyu_m: float | None) -> tuple[bool, str]:
    """YASS, 0 ile kuyu derinliği arasında olmalı. (şüpheli, neden)."""
    if deger is None:
        return True, "Sayısal YASS yok."
    if deger >= 100000:
        return True, "Koordinat mertebesinde; YASS etiketiyle okunmadı."
    if deger < 0:
        return True, "YASS negatif."
    if kuyu_m is not None and kuyu_m > 0 and deger > kuyu_m + 0.05:
        return True, f"YASS, kuyu derinliği {kuyu_m:g} m'yi aşıyor."
    if kuyu_m is None and deger > 40:
        return True, "Kuyu derinliği yok; 40 m üstü YASS şüpheli."
    return False, ""


def norm_sondaj(metin: str | None) -> str | None:
    if not metin:
        return None
    s = str(metin).strip().upper().replace("–", "-").replace("—", "-")
    s = re.sub(r"\s+", "", s)
    m = re.search(r"(SK|BH|CPT|SD|KUYU)-?(\d{1,3})", s)
    if m:
        return f"{m.group(1)}-{int(m.group(2))}"
    if re.fullmatch(r"[A-Z]{1,4}-?\d{1,3}", s):
        m2 = re.fullmatch(r"([A-Z]{1,4})-?(\d{1,3})", s)
        # 'Sondaj No' başlığındaki No, kuyu adı değildir.
        if m2 and m2.group(1) not in {"NO", "SAYFA", "TABLO", "SEKIL"}:
            return f"{m2.group(1)}-{int(m2.group(2))}"
    if re.match(r"SK-?[LI](?:[^0-9]|$)", s):
        return "SK-1"
    return None


def tr_sayi(deger, nd: int = 2) -> str:
    if deger is None:
        return ""
    if isinstance(deger, str):
        return deger
    try:
        x = float(deger)
    except (TypeError, ValueError):
        return str(deger)
    if abs(x - round(x)) < 1e-9 and nd >= 0:
        return str(int(round(x)))
    s = f"{x:.{nd}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def birim_donustur(alan: str, deger: float, ham: str, baslik: str) -> tuple[float, str, str]:
    """Kanoniğe çevir. (değer, birim, not). Not boşsa çevirme yoktur."""
    from verisonuc.katalog import BIRIM

    baglam = yumusat(f"{ham} {baslik}")
    hedef = BIRIM.get(alan, "")
    if alan in {"qu", "c", "cu", "c_rez", "plimit", "plnet", "emodul", "sigma_p"}:
        if "mpa" in baglam and alan == "qu":
            return deger * 1000.0, "kPa", "MPa → kPa (×1000)"
        if "kg/cm" in baglam or "kgf/cm" in baglam or "kg cm" in baglam:
            return deger * 98.0665, "kPa", "kg/cm² → kPa (×98,0665)"
        if "mpa" in baglam:
            return deger * 1000.0, "kPa", "MPa → kPa (×1000)"
        return deger, hedef or "kPa", ""
    if alan in {"gamma_n", "gamma_d"}:
        if any(k in baglam for k in ("g/cm", "gr/cm", "t/m3", "t/m 3", "mg/m3")):
            return deger * 9.80665, "kN/m³", "g/cm³ veya t/m³ → kN/m³ (×9,81)"
        return deger, hedef or "kN/m³", ""
    if alan == "k":
        if "cm/s" in baglam or "cm/sn" in baglam:
            return deger, "cm/s", f"m/s karşılığı {tr_sayi(deger / 100.0, 4)}"
        if "m/s" in baglam or "m/sn" in baglam:
            return deger, "m/s", ""
        return deger, hedef or "cm/s", ""
    if alan == "ucs":
        return deger, "MPa" if "kpa" not in baglam else "kPa", ""
    if alan == "is50":
        return deger, "MPa", ""
    return deger, hedef, ""
