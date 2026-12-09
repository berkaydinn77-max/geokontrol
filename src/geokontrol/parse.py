"""Türkçe sayı ve evet/hayır ayrıştırma."""

from __future__ import annotations

import math
import re


def sayi(deger):
    """Excel/PDF metnini float yapar. Binlik nokta ve ondalık virgül desteklenir."""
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
        # 1.234.567 binlik. Tek nokta (1.176, 0.455) ondalıktır.
        metin = metin.replace(".", "")
    try:
        return float(metin)
    except ValueError:
        return None


def evet(deger) -> bool | None:
    if deger is None or deger == "":
        return None
    if isinstance(deger, bool):
        return deger
    if isinstance(deger, (int, float)) and not isinstance(deger, bool):
        if deger == 1:
            return True
        if deger == 0:
            return False
    metin = str(deger).strip().lower()
    metin = (
        metin.replace("ı", "i")
        .replace("İ", "i")
        .replace("ş", "s")
        .replace("ğ", "g")
        .replace("ü", "u")
        .replace("ö", "o")
        .replace("ç", "c")
    )
    if metin in {"evet", "e", "var", "true", "yes", "1"}:
        return True
    if metin in {"hayir", "h", "yok", "false", "no", "0"}:
        return False
    return None


def kod_metin(deger) -> str:
    """1.0 gibi Excel sayılarını '1' yapar; DTS=1a metin kalır."""
    if deger is None:
        return ""
    if isinstance(deger, bool):
        return "evet" if deger else "hayir"
    if isinstance(deger, float) and deger.is_integer():
        return str(int(deger))
    if isinstance(deger, int):
        return str(deger)
    return str(deger).strip()


def metin(deger) -> str | None:
    if deger is None:
        return None
    s = str(deger).strip()
    return s or None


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
