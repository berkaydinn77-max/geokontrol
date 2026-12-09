"""Türkçe metin, sayı ve başlık eşlemesi."""

from __future__ import annotations

import re

_KATLA = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")


def katla(metin: object) -> str:
    """Başlık karşılaştırması için harf, rakam dışı her şeyi atar."""
    s = str(metin or "").strip().casefold().replace("i̇", "i")
    s = s.translate(_KATLA)
    return re.sub(r"[^a-z0-9]+", "", s)


def sayi(deger: object) -> float | None:
    """1234,5 ve 1.234,5 biçimlerini okur. Boş veya yazı ise None."""
    if deger is None or deger is False:
        return None
    if isinstance(deger, bool):
        return None
    if isinstance(deger, (int, float)):
        if deger != deger:  # NaN
            return None
        return float(deger)
    s = str(deger).strip().replace(" ", "").replace("%", "")
    if not s or s in {"-", "—", "yok", "Yok"}:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def tr_sayi(deger: object, nd: int = 2) -> str:
    n = sayi(deger)
    if n is None:
        return "—" if deger in (None, "") else str(deger)
    if nd == 0 or abs(n - round(n)) < 10 ** (-(nd + 1)) and nd <= 0:
        return f"{n:.0f}".replace(".", ",")
    metin = f"{n:.{nd}f}".replace(".", ",")
    return metin


def html_kacis(metin: object) -> str:
    s = str(metin)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def hucre_yazi(deger: object) -> str:
    if deger is None:
        return ""
    if isinstance(deger, float):
        if deger != deger:
            return ""
        return tr_sayi(deger, 2)
    return str(deger).strip()
