"""Şev duraylılığı.

Esas dairesel çözüm: TBDY 2018 Denk. (16.30)–(16.32), sınır γRk ≥ 1,10
(Madde 16.13.11(c)). Deprem katsayısı Denk. (16.28): kh = 0,2 SDS ST, kv = ±0,5 kh.
Fellenius karşılaştırma kalemidir. Kritik daire aranmaz; girilen yüzey kontrol edilir.
"""

from __future__ import annotations

import math

from geokontrol.sonuc import LITERATUR, TS_EN, YONETMELIK, Sonuc

KAYNAK_BISHOP = (
    "TBDY 2018 Denk. (16.30)–(16.32) ve Madde 16.13.11. "
    "Dayanım parametreleri güvenlik sayısına bölünerek mobilize edilir; "
    "klasik Bishop sadeleştirilmiş yinelemesi ile aynıdır (çift bölme yapılmaz). "
    "Hc/Rd verilmezse 0 alınır."
)
KAYNAK_KH = (
    "TBDY 2018 Denk. (16.28): FH = 0,5 · (0,4 SDS) · ST · W ⇒ kh = 0,2 SDS ST ; "
    "kv = ±0,5 kh. Madde 16.13.11 metnindeki kh = 0,2 SDS, ST=1 haline karşılık gelir."
)
KAYNAK_SINIR = (
    "TBDY 2018 Madde 16.13.11(c): özel riskler hariç γRk ≥ 1,10 yeterli kabul edilebilir. "
    "Madde 16.13.1: DTS=4 için depremli şev analizi yapılmayabilir."
)
KAYNAK_FEL = (
    "Fellenius (ordinary method of slices), literatür karşılaştırması. "
    "TBDY esas yöntemi Denk. (16.30) Bishop biçimidir."
)
KAYNAK_SONSUZ = (
    "Sonsuz şev limit denge denklemi. TBDY 16.13 limit dengeye izin verir, "
    "bu denklemi yazmaz. TS EN 1997-1 Madde 11.5 genel stabiliteyi ister, yöntem dayatmaz."
)


def kh_tbdy(sds: float, st: float = 1.0) -> tuple[float, float]:
    kh = 0.2 * sds * st
    kv = 0.5 * kh
    return kh, kv


def st_onerilen(beta_derece: float | None, sirt: bool = False) -> tuple[float, str]:
    if beta_derece is None:
        return 1.0, "Şev açısı verilmedi; ST=1."
    if beta_derece <= 15:
        return 1.0, "Madde 16.13.10: β ≤ 15° ise topoğrafik büyütme ihmal edilebilir (ST=1)."
    if sirt and beta_derece >= 30:
        return 1.4, "Madde 16.13.10: sırtta ve β ≥ 30° ise ST ≥ 1,4; alt sınır 1,4 kullanıldı."
    return 1.2, "Madde 16.13.10: β > 15° topoğrafik düzensizlikte ST ≥ 1,2; alt sınır kullanıldı."


def _dilim_W(d: dict) -> float:
    if d.get("W_kN") is not None:
        return float(d["W_kN"])
    return float(d["gamma_kN_m3"]) * float(d["b_m"]) * float(d["h_m"])


def fellenius(dilimler: list[dict], kh: float = 0.0, kv: float = 0.0) -> float:
    res = 0.0
    drv = 0.0
    for d in dilimler:
        a = math.radians(float(d["alpha_derece"]))
        W = _dilim_W(d)
        b = float(d["b_m"])
        c = float(d.get("c_kPa") or 0.0)
        phi = math.radians(float(d.get("phi_derece") or 0.0))
        u = float(d.get("u_kPa") or 0.0)
        cos_a = math.cos(a)
        if abs(cos_a) < 1e-8:
            continue
        uzunluk = b / cos_a
        normal = (1.0 - kv) * W * cos_a - kh * W * math.sin(a) - u * uzunluk
        if normal < 0:
            normal = 0.0
        res += c * uzunluk + normal * math.tan(phi)
        drv += (1.0 - kv) * W * math.sin(a) + kh * W * cos_a
    if drv <= 1e-8:
        return math.inf
    return res / drv


def bishop(dilimler: list[dict], kh: float = 0.0, kv: float = 0.0,
           fs0: float = 1.5) -> tuple[float, int]:
    def oran(fs: float) -> float:
        num = 0.0
        den = 0.0
        for d in dilimler:
            a = math.radians(float(d["alpha_derece"]))
            W = _dilim_W(d)
            b = float(d["b_m"])
            c = float(d.get("c_kPa") or 0.0)
            phi = math.radians(float(d.get("phi_derece") or 0.0))
            u = float(d.get("u_kPa") or 0.0)
            hc = float(d.get("Hc_Rd") or 0.0)
            tan_p = math.tan(phi)
            ma = math.cos(a) * (1.0 + math.tan(a) * tan_p / fs)
            if ma < 0.15:
                ma = 0.15
            num += (c * b + ((1.0 - kv) * W - u * b) * tan_p) / ma
            den += (1.0 - kv) * W * math.sin(a) + kh * W * (math.cos(a) - hc)
        if den <= 1e-8:
            return math.inf
        return num / den

    fs = fs0
    for i in range(1, 61):
        yeni = oran(fs)
        if math.isinf(yeni):
            return yeni, i
        if abs(yeni - fs) < 1e-5:
            return yeni, i
        fs = yeni
    return fs, 60


def sonsuz_sev(beta_derece: float, c: float, phi: float, gamma: float, z: float,
               kh: float = 0.0, kv: float = 0.0, sizinti: bool = False,
               gamma_sat: float | None = None, gamma_w: float = 9.81) -> float:
    b = math.radians(beta_derece)
    p = math.radians(phi)
    if sizinti:
        gs = gamma if gamma_sat is None else gamma_sat
        gp = gs - gamma_w
        # Paralel sızma, kh=kv=0 klasik form; depremde efektif ağırlık ile yaklaşık
        num = c + ((1.0 - kv) * gp * z * math.cos(b) - kh * gs * z * math.sin(b)) * math.cos(b) * math.tan(p)
        den = ((1.0 - kv) * gs * z * math.sin(b) + kh * gs * z * math.cos(b)) * math.cos(b)
    else:
        num = c + ((1.0 - kv) * gamma * z * math.cos(b) ** 2 - kh * gamma * z * math.cos(b) * math.sin(b)) * math.tan(p)
        den = (1.0 - kv) * gamma * z * math.sin(b) * math.cos(b) + kh * gamma * z * math.cos(b) ** 2
    if den <= 1e-9:
        return math.inf
    return num / den


def _sinir_uygula(fs: float, dts: str | None, deprem: bool) -> float | None:
    if not deprem:
        return None
    if dts is not None and str(dts).strip().lower() == "4":
        return None
    if math.isinf(fs):
        return None
    return 1.10


def hesapla(g: dict) -> list[Sonuc]:
    out: list[Sonuc] = []
    dilimler = g.get("dilimler") or []
    sds = g.get("SDS")
    dts = g.get("DTS")
    beta = g.get("beta_derece")
    sirt = bool(g.get("sirt"))
    st_girilen = g.get("ST")
    st, st_not = st_onerilen(beta, sirt) if st_girilen is None else (float(st_girilen), "ST kullanıcıdan.")
    kh = g.get("kh")
    kv = g.get("kv")
    deprem = False
    varsay = [st_not, "Kritik kayma dairesi aranmaz; verilen dilimler kontrol edilir."]
    if kh is None and sds is not None and g.get("deprem", True):
        kh_h, kv_h = kh_tbdy(float(sds), st)
        kh = kh_h
        deprem = True
        varsay.append(f"kh = 0,2 · SDS · ST = {kh:.4f}.")
        if kv is None:
            # her iki işaret, küçük FS
            kv_aday = (kv_h, -kv_h)
        else:
            kv_aday = (float(kv),)
    else:
        kh = 0.0 if kh is None else float(kh)
        deprem = abs(kh) > 1e-9
        kv_aday = (0.0 if kv is None else float(kv),)

    if dilimler:
        sonuclar_b = []
        for kv_i in kv_aday:
            fs, niter = bishop(dilimler, kh, kv_i)
            sonuclar_b.append((fs, niter, kv_i))
        fs_b, niter, kv_sec = min(sonuclar_b, key=lambda t: t[0])
        fs_f = fellenius(dilimler, kh, kv_sec)
        sinir = _sinir_uygula(fs_b, dts, deprem)
        out.append(Sonuc(
            "Şev", "FS_bishop",
            "Bishop sadeleştirilmiş güvenlik sayısı",
            None if math.isinf(fs_b) else fs_b, "—",
            "γRk = Σ[(c′b + ((1−kv)W − ub) tanφ′) / mα] / Σ[(1−kv)W sinα + kh W (cosα − Hc/Rd)]",
            KAYNAK_BISHOP + " " + KAYNAK_KH,
            YONETMELIK, esas=True,
            ara={"yineleme": niter, "kh": kh, "kv": kv_sec, "ST": st, "FS_fellenius": fs_f},
            varsayimlar=varsay + ["kv'nin her iki işareti denendi, küçük FS alındı." if len(kv_aday) > 1 else ""],
            rapor=g.get("rapor_FS_bishop"),
            sinir=sinir, sinir_yon="min",
            sinir_ad="TBDY 16.13.11(c): depremli γRk ≥ 1,10",
        ))
        out.append(Sonuc(
            "Şev", "FS_fellenius",
            "Fellenius (ordinary) güvenlik sayısı",
            None if math.isinf(fs_f) else fs_f, "—",
            "FS = Σ[c l + (N − u l) tanφ] / Σ W sinα ; N Fellenius normali, depremli (1−kv), kh",
            KAYNAK_FEL, LITERATUR, esas=False,
            ara={"kh": kh, "kv": kv_sec},
            rapor=g.get("rapor_FS_fellenius"),
        ))
        if kh and g.get("rapor_kh") is not None:
            out.append(Sonuc(
                "Şev", "kh",
                "Şev deprem katsayısı kh",
                kh, "—", "kh = 0,2 SDS ST",
                KAYNAK_KH, YONETMELIK, esas=True, rapor=g.get("rapor_kh"),
            ))

    if beta is not None and g.get("z_m") and g.get("gamma_kN_m3") is not None:
        kv_s = kv_aday[0]
        fs_s = sonsuz_sev(
            float(beta), float(g.get("c_kPa") or 0.0), float(g.get("phi_derece") or 0.0),
            float(g["gamma_kN_m3"]), float(g["z_m"]),
            kh if dilimler or sds is not None else float(g.get("kh") or 0.0),
            kv_s, bool(g.get("sizinti")), g.get("gamma_sat_kN_m3"),
        )
        # kh sonsuz şev için: dilim yoksa da SDS'den gelsin
        if not dilimler and sds is not None and g.get("deprem", True):
            kh_h, _ = kh_tbdy(float(sds), st)
            fs_arti = sonsuz_sev(
                float(beta), float(g.get("c_kPa") or 0), float(g.get("phi_derece") or 0),
                float(g["gamma_kN_m3"]), float(g["z_m"]), kh_h, 0.5 * kh_h,
                bool(g.get("sizinti")), g.get("gamma_sat_kN_m3"),
            )
            fs_eksi = sonsuz_sev(
                float(beta), float(g.get("c_kPa") or 0), float(g.get("phi_derece") or 0),
                float(g["gamma_kN_m3"]), float(g["z_m"]), kh_h, -0.5 * kh_h,
                bool(g.get("sizinti")), g.get("gamma_sat_kN_m3"),
            )
            fs_s = min(fs_arti, fs_eksi)
            kh = kh_h
            deprem = True
        sinir = _sinir_uygula(fs_s, dts, deprem)
        out.append(Sonuc(
            "Şev", "FS_sonsuz",
            "Sonsuz şev güvenlik sayısı",
            None if math.isinf(fs_s) else fs_s, "—",
            "FS = [c + ((1−kv)γ z cos²β − kh γ z cosβ sinβ) tanφ] / [(1−kv)γ z sinβ cosβ + kh γ z cos²β]",
            KAYNAK_SONSUZ, TS_EN, esas=False,
            ara={"kh": kh, "beta": beta},
            rapor=g.get("rapor_FS_sonsuz"),
            sinir=sinir, sinir_yon="min",
            sinir_ad="TBDY 16.13.11(c) sonsuz şev modeline de uygulandı: γRk ≥ 1,10",
            varsayimlar=["Sızdırma bayrağı açıksa doygun birim hacim ve γ′ kullanılır."],
        ))
    return out
