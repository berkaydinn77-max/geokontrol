"""ITRF96 / ED50 3° Transversal Merkator ve yerel çerçeve.

Türkiye ölçmelerinde Y doğu (easting), X kuzey (northing) kabul edilir.
Bu modül datum kaydırması yapmaz: enlem/boylam, seçilen elipsoitte
doğrudan projekte edilir.
"""

from __future__ import annotations

import math

from zeminprofil3d.schema import Sondaj

_ELIPSOIT = {
    # GRS80 — ITRF96 / TUREF
    "grs80": (6_378_137.0, 1.0 / 298.257222101),
    # International 1924 (Hayford) — ED50
    "hayford": (6_378_388.0, 1.0 / 297.0),
}

_DILIMLER = (27, 30, 33, 36, 39, 42, 45)


def tm_dilim(boylam: float) -> int:
    """3° dilimin merkez meridyeni. Türkiye aralığı dışına taşarsa en yakına kırpılır."""
    aday = int(round(float(boylam) / 3.0) * 3)
    return min(_DILIMLER, key=lambda m: abs(m - aday))


def elipsoit(sistem: str) -> str:
    return "hayford" if "ed50" in (sistem or "").casefold() else "grs80"


def tm_ileri(
    enlem: float,
    boylam: float,
    meridyen: float,
    elipsoit_adi: str = "grs80",
    k0: float = 1.0,
    y_sifir: float = 500_000.0,
    x_sifir: float = 0.0,
) -> tuple[float, float]:
    """Enlem/boylam → (Y doğu, X kuzey) metre.

    3° TM için ölçek 1, sahte doğu 500000 m'dir (TUREF ve yaygın ED50 uygulaması).
    """
    a, f = _ELIPSOIT[elipsoit_adi]
    lat = math.radians(enlem)
    dlon = math.radians(boylam - meridyen)
    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)
    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    tan_lat = math.tan(lat)
    n = a / math.sqrt(1.0 - e2 * sin_lat * sin_lat)
    t = tan_lat * tan_lat
    c = ep2 * cos_lat * cos_lat
    aa = dlon * cos_lat
    m = _meridyen_yayi(lat, a, e2)
    dogu = y_sifir + k0 * n * (
        aa
        + (1.0 - t + c) * aa**3 / 6.0
        + (5.0 - 18.0 * t + t * t + 72.0 * c - 58.0 * ep2) * aa**5 / 120.0
    )
    kuzey = x_sifir + k0 * (
        m
        + n
        * tan_lat
        * (
            aa**2 / 2.0
            + (5.0 - t + 9.0 * c + 4.0 * c * c) * aa**4 / 24.0
            + (61.0 - 58.0 * t + t * t + 600.0 * c - 330.0 * ep2) * aa**6 / 720.0
        )
    )
    return dogu, kuzey


def _meridyen_yayi(lat: float, a: float, e2: float) -> float:
    e4 = e2 * e2
    e6 = e4 * e2
    aa = 1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0
    bb = 3.0 * e2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0
    cc = 15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0
    dd = 35.0 * e6 / 3072.0
    return a * (
        aa * lat
        - bb * math.sin(2.0 * lat)
        + cc * math.sin(4.0 * lat)
        - dd * math.sin(6.0 * lat)
    )


def koordinati_var(s: Sondaj) -> bool:
    if s.y_dogu is not None and s.x_kuzey is not None:
        return True
    return s.enlem is not None and s.boylam is not None


def yerel_oner(sondajlar: list[Sondaj], aralik: float = 15.0) -> list[str]:
    """Hiçbir sondajda koordinat yoksa yerel ızgara yazar.

    Bir kısmında koordinat varsa eksik olanlara dokunmaz; onlar çizimde atlanır.
    """
    eksik = [s for s in sondajlar if not koordinati_var(s)]
    if not eksik:
        return []
    if len(eksik) != len(sondajlar):
        return [
            f"{s.no}: koordinat yok. 3B görünümde bu sondaj atlanır; tablodan Y/X girin."
            for s in eksik
        ]
    kolon = max(1, math.ceil(math.sqrt(len(eksik))))
    for i, s in enumerate(eksik):
        s.y_dogu = float((i % kolon) * aralik)
        s.x_kuzey = float((i // kolon) * aralik)
        if not (s.koordinat_sistemi or "").strip():
            s.koordinat_sistemi = "lokal"
    return [
        "Koordinat bulunamadı. Sondajlar yerel ızgaraya dizildi (Y doğu, X kuzey, metre). "
        "Gerçek koordinatı tabloda düzeltip Koordinatları kaydet'e basın."
    ]
