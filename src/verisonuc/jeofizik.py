"""Jeofizik sayıları.

Vs30 yalnız 'Vs30 = ...' sonuç satırından veya sonuç tablosundan alınır.
TBDY sınıf sınırları (360, 760, 1500) ve ZA–ZF tablosu ölçüm değildir.
Eğri tablosuzsa sayı uydurulmaz.
"""

from __future__ import annotations

import re

from verisonuc.birimler import norm_sondaj, sayi, tr_sayi, yumusat
from verisonuc.modeller import Deger, HamSayfa, Kayit

_SINIF_TABLO = re.compile(r"\bz\s*[a-f]\b|zemin\s+cinsi|saglam,\s*sert\s+kaya", re.IGNORECASE)
_SINIR = {360.0, 760.0, 1500.0}
_ARALIK = re.compile(r"(\d+(?:[.,]\d+)?)\s*[-–]\s*(\d+(?:[.,]\d+)?)")
_SAYISAL = {"vs", "vp", "ozdirenc", "vs30", "f0", "t0", "hv", "poisson", "g_dyn", "e_dyn"}


def jeofizik_sayfa_mi(sayfa: HamSayfa) -> bool:
    if sayfa.sinif == "jeofizik" or "jeofizik" in sayfa.etiketler:
        return True
    y = yumusat(sayfa.metin or "")
    return any(k in y for k in ("masw", "remi", "mikrotremor", "sismik kirilma", "ozdirenc", "vs30"))


def _yontem(metin: str) -> str:
    y = " " + yumusat(metin or "")
    for anahtar, ad in (
        ("masw", "MASW"), ("remi", "ReMi"), ("spac", "SPAC"),
        ("mikrotremor", "Mikrotremor"), ("kirilma", "Sismik kırılma"),
        ("sismik", "Sismik kırılma"), ("ozdirenc", "Özdirenç"), (" des", "Özdirenç"),
    ):
        if anahtar in y:
            return ad
    return ""


def _deger(alan, deger, birim, sayfa, guven, neden="") -> Deger:
    return Deger(alan, deger, birim, sayfa.no, "" if not isinstance(deger, str) else str(deger), guven, neden=neden)


def _kayit(sayfa, sondaj, z0, z1, alanlar, yontem, guven) -> Kayit | None:
    if yontem and "yontem" not in alanlar:
        alanlar["yontem"] = _deger("yontem", yontem, "", sayfa, guven)
    if not any(a in alanlar for a in _SAYISAL | {"grafik", "zemin_sinifi"}):
        return None
    return Kayit("jeofizik", sondaj, z0, z1, None, sayfa.no, alanlar, sayfa.kaynak)


def _vs30_satir(satir: str):
    """Sonuç satırıysa sayı veya 'a–b' yazısı. Sınıf tablosuysa None."""
    if _SINIF_TABLO.search(satir):
        return None
    y = yumusat(re.sub(r"(\d)\s*,\s*(\d)", r"\1.\2", satir))
    if not re.search(r"vs\s*30\s*[:=]", y) and not re.search(r"vs\s*30\s+\d", y):
        return None
    m = re.search(
        r"vs\s*30\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:ile|-|–)\s*([0-9]+(?:\.[0-9]+)?)",
        y,
    )
    if m:
        a, b = sayi(m.group(1)), sayi(m.group(2))
        if a and b and 50 < a <= 2000 and 50 < b <= 2000 and b > a and a not in _SINIR:
            return f"{tr_sayi(a)}–{tr_sayi(b)}"
    m = re.search(r"vs\s*30\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)", y)
    if not m:
        return None
    deger = sayi(m.group(1))
    if deger is None or deger <= 50 or deger > 2000:
        return None
    if deger in _SINIR and (">" in satir or "kaya" in y):
        return None
    return deger


def _sayisal_var(kayitlar: list[Kayit]) -> bool:
    for k in kayitlar:
        if k.deney != "jeofizik":
            continue
        for alan, d in k.degerler.items():
            if alan in _SAYISAL and d.deger not in (None, ""):
                return True
    return False


def jeofizik_ekle(sayfa: HamSayfa, mevcut: list[Kayit]) -> list[Kayit]:
    if not jeofizik_sayfa_mi(sayfa) or sayfa.sinif in {"kroki", "fotograf", "icindekiler", "sondaj_log"}:
        return []
    metin = sayfa.metin or ""
    y = yumusat(re.sub(r"(\d)\s*,\s*(\d)", r"\1.\2", metin))
    guven = 76 if sayfa.kaynak == "ocr" else 95
    yontem = _yontem(metin) or "Jeofizik"
    sondajlar = []
    for m in re.finditer(r"\bS\s*K\s*[-–]?\s*(\d{1,2})\b", metin, re.IGNORECASE):
        if int(m.group(1)) <= 40:
            no = f"SK-{int(m.group(1))}"
            if no not in sondajlar:
                sondajlar.append(no)
    sondaj = sondajlar[0] if len(sondajlar) == 1 else None
    cikti: list[Kayit] = []

    def ekle(z0, z1, alanlar, yontem_satir=""):
        k = _kayit(sayfa, sondaj, z0, z1, alanlar, yontem_satir or yontem, guven)
        if k:
            cikti.append(k)

    for satir in metin.splitlines():
        vs30 = _vs30_satir(satir)
        if vs30 is None:
            continue
        ekle(None, None, {"vs30": _deger(
            "vs30", vs30, "m/s", sayfa, guven,
            "Raporda yazılı Vs30. Sınıf tablosundan alınmadı, yeniden hesaplanmadı.",
        )})
        break
    if "zemin sinif" in y or "yerel zemin" in y or "tbdy" in y:
        sm = re.search(r"\bZ\s*([A-F])\b", metin)
        if sm and not _SINIF_TABLO.search(metin[: sm.start() + 8] if False else ""):
            # Sınıf, sonuç cümlesindeyse (tablo satırı değil) yaz.
            pencere = metin[max(0, sm.start() - 80): sm.end() + 40]
            if not re.search(r"1500|760|360|>\s*50", pencere):
                ekle(None, None, {"zemin_sinifi": _deger(
                    "zemin_sinifi", "Z" + sm.group(1).upper(), "", sayfa, guven,
                    "Raporda yazılı sınıf. Vs30'dan hesaplanmadı.",
                )})
    for desen, alan, birim in (
        (re.compile(r"(?:f\s*0|f0)\s*[:=]\s*([0-9]+(?:[.,][0-9]+)?)"), "f0", "Hz"),
        (re.compile(r"(?:t\s*0|t0)\s*[:=]\s*([0-9]+(?:[.,][0-9]+)?)"), "t0", "s"),
        (re.compile(r"h\s*/\s*v(?:\s*genlik)?\s*[:=]\s*([0-9]+(?:[.,][0-9]+)?)"), "hv", ""),
    ):
        mm = desen.search(y)
        if mm and sayi(mm.group(1)) is not None:
            ekle(None, None, {alan: _deger(alan, sayi(mm.group(1)), birim, sayfa, guven)}, "Mikrotremor")

    mod: list[str] = []
    for satir in metin.splitlines():
        ys = yumusat(satir)
        if any(k in ys for k in (" vs", "vp", "ozdirenc")) and not _ARALIK.search(satir) and sum(c.isdigit() for c in satir) < 3:
            mod = []
            if re.search(r"\bvs\b", ys) and "vs30" not in ys.replace(" ", ""):
                mod.append("vs")
            if "vp" in ys:
                mod.append("vp")
            if "ozdirenc" in ys or "ohm" in ys:
                mod.append("ozdirenc")
            continue
        ar = _ARALIK.search(satir)
        if not ar:
            continue
        a, b = sayi(ar.group(1)), sayi(ar.group(2))
        if a is None or b is None or b <= a or b > 200:
            continue
        def yil(deger: float) -> bool:
            n = int(deger)
            if not (1990 <= n <= 2035) or abs(deger - n) > 0.01:
                return False
            return re.search(rf"\d{{1,2}}[./]\d{{1,2}}[./]{n}|{n}\s*tarih|[a-z]+[- ]{n}", ys) is not None
        kalan = []
        for tok in re.findall(r"\d+(?:[.,]\d+)?", satir[ar.end():]):
            deger = sayi(tok)
            if deger is not None and not yil(deger):
                kalan.append(deger)
        alanlar = {}
        satir_y = _yontem(satir) or yontem
        if "ozdirenc" in yumusat(satir) or satir_y == "Özdirenç":
            aday = [v for v in kalan if 0.2 <= v <= 100000]
            if aday:
                alanlar["ozdirenc"] = _deger("ozdirenc", aday[0], "ohm.m", sayfa, guven)
        elif len(kalan) >= 2 and kalan[1] > kalan[0] * 1.15 and 40 <= kalan[0] <= 2500:
            alanlar["vs"] = _deger("vs", kalan[0], "m/s", sayfa, guven)
            alanlar["vp"] = _deger("vp", kalan[1], "m/s", sayfa, guven)
        elif len(kalan) == 1 and 40 <= kalan[0] <= 2500:
            kod = "vp" if satir_y == "Sismik kırılma" else "vs"
            alanlar[kod] = _deger(kod, kalan[0], "m/s", sayfa, guven)
        if alanlar:
            sk = norm_sondaj(satir) 
            k = _kayit(sayfa, sk or sondaj, a, b, alanlar, satir_y, guven)
            if k:
                cikti.append(k)

    if not _sayisal_var(mevcut + cikti):
        ekle(None, None, {"grafik": _deger(
            "grafik", "grafik olarak var, sayısallaştırılmadı", "", sayfa, 90,
            "Sayfada jeofizik eğrisi var; tablo sayısı okunamadı.",
        )})
    return cikti
