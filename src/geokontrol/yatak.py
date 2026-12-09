"""Yatak katsayısı.

TBDY ve TS EN 1997 zorunlu bir ks formülü vermez.
ks = q/s tanım tutarlılığı ile Bowles ve Vesic karşılaştırması yapılır.
"""

from __future__ import annotations

from geokontrol.sonuc import LITERATUR, TUTARLILIK, Sonuc

KAYNAK_TANIM = (
    "ks = q / s tanımı. TBDY 2018 ve TS EN 1997-1 zorunlu bir yatak katsayısı denklemi vermez; "
    "bu kalem raporun kendi q ve s değerlerinin iç tutarlılığıdır."
)
KAYNAK_BOWLES = (
    "Bowles (1996) yaklaşık bağıntı: 25 mm oturma için ks (kN/m³) ≈ 40 · qa (kPa). "
    "Yönetmelik hükmü değildir."
)
KAYNAK_VESIC = (
    "Vesic (1961) yaklaşık yatak katsayısı ks = Es / (B (1−ν²)). "
    "Yönetmelik hükmü değildir."
)


def bowles_ks(qa_kPa: float) -> float:
    return 40.0 * qa_kPa


def vesic_ks(Es_kPa: float, B_m: float, nu: float) -> float:
    return Es_kPa / (B_m * (1.0 - nu ** 2))


def hesapla(g: dict) -> list[Sonuc]:
    out: list[Sonuc] = []
    q = g.get("q_kPa")
    s_m = g.get("s_m")
    if s_m is None and g.get("s_mm") is not None:
        s_m = float(g["s_mm"]) / 1000.0
    rapor = g.get("rapor_ks_kN_m3")
    if q is not None and s_m:
        ks = float(q) / float(s_m)
        out.append(Sonuc(
            "Yatak katsayısı", "ks_q_s",
            "Yatak katsayısı ks = q / s",
            ks, "kN/m³", "ks = q / s",
            KAYNAK_TANIM, TUTARLILIK, esas=False,
            ara={"q_kPa": q, "s_m": s_m},
            rapor=rapor,
            varsayimlar=["q ve s aynı temele ve aynı yük düzeyine ait olmalıdır."],
        ))
    if q is not None:
        out.append(Sonuc(
            "Yatak katsayısı", "ks_bowles",
            "Bowles yaklaşımı (25 mm oturma)",
            bowles_ks(float(q)), "kN/m³", "ks ≈ 40 · qa",
            KAYNAK_BOWLES, LITERATUR, esas=False,
            rapor=rapor if (g.get("yontem") or "").lower() == "bowles" else None,
            varsayimlar=["Bağıntı, izin verilen oturmanın 25 mm olduğu kabule dayanır."],
        ))
    if g.get("Es_kPa") and g.get("B_m"):
        nu = float(g.get("nu") if g.get("nu") is not None else 0.3)
        out.append(Sonuc(
            "Yatak katsayısı", "ks_vesic",
            "Vesic yaklaşımı",
            vesic_ks(float(g["Es_kPa"]), float(g["B_m"]), nu), "kN/m³",
            "ks = Es / (B (1−ν²))",
            KAYNAK_VESIC, LITERATUR, esas=False,
            rapor=rapor if (g.get("yontem") or "").lower() == "vesic" else None,
        ))
    if not out and rapor is not None:
        out.append(Sonuc(
            "Yatak katsayısı", "ks_eksik",
            "Yatak katsayısı kontrolü için q ve s (veya Es, B) gerekli",
            None, "kN/m³", "ks = q / s",
            KAYNAK_TANIM, TUTARLILIK,
            not_="Rapor ks vermiş; yeniden hesap için q ve s girilmemiş.",
        ))
    return out
