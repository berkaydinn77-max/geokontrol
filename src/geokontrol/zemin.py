"""Birim hacim ağırlık, yeraltı suyu ve düşey gerilme. SI: kN, m, kPa."""

from __future__ import annotations

import math

GAMMA_W = 9.81


def _f(d, anahtar, varsayilan=None):
    if d is None:
        return varsayilan
    v = d.get(anahtar)
    return varsayilan if v is None else v


def tabaka_dilimleri(tabakalar: list[dict]) -> list[dict]:
    """Üst derinliği verilmemiş tabakaları yüzeyden itibaren dizer."""
    dilimler = []
    imlec = 0.0
    for t in tabakalar or []:
        kal = _f(t, "kalinlik_m")
        ust = _f(t, "derinlik_ust_m")
        if ust is None:
            ust = imlec
        if kal is None:
            continue
        dilimler.append({**t, "derinlik_ust_m": float(ust), "kalinlik_m": float(kal)})
        imlec = float(ust) + float(kal)
    return dilimler


def gerilme(z: float, gamma: float, gamma_sat: float | None, yass: float | None,
            gamma_w: float = GAMMA_W) -> tuple[float, float]:
    """Tek tip zemin kolonunda z derinliğinde (σv, σ′v)."""
    if z < 0:
        raise ValueError("Derinlik negatif olamaz.")
    gsat = gamma if gamma_sat is None else gamma_sat
    if yass is None or yass >= z:
        sv = gamma * z
        return sv, sv
    zw = max(yass, 0.0)
    sv = gamma * zw + gsat * (z - zw)
    se = gamma * zw + (gsat - gamma_w) * (z - zw)
    return sv, se


def gerilme_profil(z: float, tabakalar: list[dict] | None, gamma: float | None,
                   gamma_sat: float | None, yass: float | None,
                   gamma_w: float = GAMMA_W) -> tuple[float, float]:
    """Tabakalı profil. Tabaka yoksa tek γ ile hesaplanır."""
    dilimler = tabaka_dilimleri(tabakalar or [])
    if not dilimler:
        if gamma is None:
            raise ValueError("Gerilme için γ veya tabaka profili gerekli.")
        return gerilme(z, gamma, gamma_sat, yass, gamma_w)

    sinirlar = {0.0, float(z)}
    if yass is not None:
        sinirlar.add(min(max(yass, 0.0), z))
    for t in dilimler:
        sinirlar.add(min(max(t["derinlik_ust_m"], 0.0), z))
        sinirlar.add(min(max(t["derinlik_ust_m"] + t["kalinlik_m"], 0.0), z))
    noktalar = sorted(x for x in sinirlar if 0 <= x <= z + 1e-9)
    sv = se = 0.0
    for a, b in zip(noktalar, noktalar[1:]):
        if b <= a:
            continue
        orta = 0.5 * (a + b)
        t = tabaka_bul(orta, dilimler)
        g = _f(t, "gamma_kN_m3", gamma) if t else gamma
        gs = _f(t, "gamma_sat_kN_m3", gamma_sat if gamma_sat is not None else g) if t else (
            gamma_sat if gamma_sat is not None else gamma
        )
        if g is None:
            raise ValueError(f"{orta:.2f} m kotunda birim hacim ağırlık yok.")
        su = yass is not None and orta > yass
        birim = (gs if gs is not None else g) if su else g
        dsv = birim * (b - a)
        sv += dsv
        se += dsv - (gamma_w * (b - a) if su else 0.0)
    return sv, se


def tabaka_bul(z: float, dilimler: list[dict]) -> dict | None:
    for t in dilimler:
        ust = t["derinlik_ust_m"]
        alt = ust + t["kalinlik_m"]
        if ust - 1e-9 <= z < alt - 1e-9 or abs(z - alt) < 1e-9 and z > ust:
            return t
    if dilimler and z >= dilimler[-1]["derinlik_ust_m"] + dilimler[-1]["kalinlik_m"] - 1e-9:
        return dilimler[-1]
    return None


def ucuncu_terim_gamma(B: float, Df: float, gamma: float, gamma_sat: float | None,
                       yass: float | None, gamma_w: float = GAMMA_W) -> tuple[float, str]:
    """Nγ terimindeki γ. Su tablası taban ile taban+B arasındaysa doğrusal ara değer.

    TS EN 1997-1 Ek D, temel altındaki zeminin efektif birim hacim ağırlığını kullanır.
    Ara değer, su tablasının B kadar altında tam etki vermemesi için yaygın uygulamadır
    ve Ek D'de ayrı bir denklem olarak yazılmaz.
    """
    gsat = gamma if gamma_sat is None else gamma_sat
    g_prime = gsat - gamma_w
    if yass is None:
        return gamma, "Yeraltı suyu yok; Nγ teriminde doğal γ."
    dw = yass - Df  # taban kotundan su tablasına derinlik (negatifse tabanın üstünde)
    if dw >= B:
        return gamma, "Su tablası temel tabanının B kadar altında veya daha derin; Nγ teriminde doğal γ."
    if dw <= 0:
        return g_prime, "Su tablası temel tabanında veya üstünde; Nγ teriminde γ′."
    g = g_prime + (dw / B) * (gamma - g_prime)
    return g, "Su tablası taban ile taban+B arasında; Nγ birim hacim ağırlığı doğrusal ara değer."


def rad(derece: float) -> float:
    return math.radians(derece)


def der(radyan: float) -> float:
    return math.degrees(radyan)
