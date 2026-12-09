"""Oturma ve gerilme artışı.

TBDY 16.8.3.4 yer değiştirmenin sınırlı kalmasını ister, formül vermez.
Elastik ve konsolidasyon hesabı TS EN 1997-1 Madde 6.6.2 kapsamında yapılır.
Burland ve Burbidge yönetmelik hükmü değildir.
"""

from __future__ import annotations

import math

from geokontrol.sonuc import LITERATUR, TS_EN, YONETMELIK, Sonuc

KAYNAK_ELASTIK = (
    "TBDY 2018 Madde 16.8.3.4 formül vermez. "
    "TS EN 1997-1:2004 Madde 6.6.2 yer değiştirmenin elastisite teorisi ile "
    "hesaplanabileceğini söyler. Köşe çarpanı dikdörtgen yük için kapalı formdur."
)
KAYNAK_KONS = (
    "TBDY 2018 Madde 16.8.3.4. Tek boyutlu konsolidasyon (Cc, Cr) denklemi "
    "TS EN 1997-1 Madde 6.6.2 kapsamında kullanılır; EC7 bu denklemi numaralandırmaz."
)
KAYNAK_BOUSS = (
    "Boussinesq elastik gerilme artışı. TS EN 1997-1 Madde 6.6.2 elastisite teorisine girer; "
    "dikdörtgen için Newmark integrali EC7'de numaralı denklem değildir."
)
KAYNAK_IKI = (
    "2:1 gerilme yayılışı yaklaşık bir mühendislik modelidir. "
    "TBDY ve TS EN 1997-1 bu oranı zorunlu tutmaz."
)
KAYNAK_BB = (
    "Burland ve Burbidge (1985). TBDY ve Eurocode 7 bu ampirik yöntemi zorunlu tutmaz; "
    "karşılaştırma kalemidir. Etki derinliği zi = B^0,75 (m) yaklaşımı, makaledeki eğrinin "
    "yaygın kapalı karşılığıdır."
)


def etki_kose(m: float) -> float:
    """Esnek dikdörtgenin köşesinde Is. m = L/B ≥ 1 tercih edilir, m>0 yeter."""
    if m <= 0:
        raise ValueError("L/B pozitif olmalı.")
    return (1.0 / math.pi) * (
        math.log(m + math.sqrt(m * m + 1.0))
        + m * math.log((1.0 + math.sqrt(m * m + 1.0)) / m)
    )


def elastik_oturma(q_kPa: float, B: float, L: float, E_kPa: float, nu: float,
                   konum: str = "merkez") -> dict:
    """Yarı sonsuz, esnek yük. Merkez = dört köşenin süperpozisyonu.

    s = q B (1−ν²) / E · I
    """
    if E_kPa <= 0 or B <= 0 or L <= 0:
        raise ValueError("E, B ve L pozitif olmalı.")
    if nu >= 0.5:
        # ν=0,5 için (1−ν²) tanımlı kalır; sınırda sayısal sorun yok.
        pass
    bb, ll = (B, L) if B <= L else (L, B)
    if konum == "kose":
        I = etki_kose(ll / bb)
        genislik = bb
    else:
        # merkez: B/2 × L/2 dört parça
        I = etki_kose(ll / bb)
        genislik = bb / 2.0
        I = 4.0 * (genislik / bb) * I
        # s = 4 * q * (B/2) * (1-nu^2)/E * Is(L/B)
        # I_merkez, B cinsinden: s = q * B * (1-nu^2)/E * I_merkez
        # I_merkez = 4 * (1/2) * Is = 2 Is
        I = 2.0 * etki_kose(ll / bb)
        genislik = bb
    carpan = (1.0 - nu ** 2) / E_kPa
    s_m = q_kPa * genislik * carpan * I
    return {"s_m": s_m, "s_mm": s_m * 1000.0, "I": I, "konum": konum}


def boussinesq_nokta(Q_kN: float, z: float, r: float) -> float:
    if z <= 0:
        raise ValueError("Boussinesq için z>0 gerekir.")
    return (3.0 * Q_kN) / (2.0 * math.pi * z * z) * (1.0 / (1.0 + (r / z) ** 2) ** 2.5)


def boussinesq_kose(B: float, L: float, z: float) -> float:
    """Köşe altı düşey gerilme çarpanı I (Δσ = q I)."""
    if z <= 0:
        return 1.0
    m = B / z
    n = L / z
    if m <= 0 or n <= 0:
        return 0.0
    R = math.sqrt(m * m + n * n + 1.0)
    payda1 = m * m + n * n + 1.0 + (m * m) * (n * n)
    t1 = (2.0 * m * n * R / payda1) * ((m * m + n * n + 2.0) / (m * m + n * n + 1.0))
    den = m * m + n * n + 1.0 - (m * m) * (n * n)
    num = 2.0 * m * n * R
    aci = math.atan2(num, den)
    if aci < 0:
        aci += math.pi
    return (t1 + aci) / (4.0 * math.pi)


def boussinesq_merkez(B: float, L: float, z: float) -> float:
    return 4.0 * boussinesq_kose(B / 2.0, L / 2.0, z)


def gerilme_iki_bir(q: float, B: float, L: float, z: float) -> float:
    """Ortalama Δσ = q B L / ((B+z)(L+z))."""
    if z < 0:
        raise ValueError("z negatif olamaz.")
    return q * (B * L) / ((B + z) * (L + z))


def konsolidasyon_tabaka(H: float, e0: float, Cc: float, Cr: float | None,
                         sigma0: float, sigma_p: float | None, delta: float) -> dict:
    """Tek tabaka, metre. OCR = σ′p / σ′0."""
    if sigma0 <= 0 or H <= 0 or (1.0 + e0) <= 0:
        raise ValueError("Konsolidasyon girdileri pozitif olmalı.")
    sp = sigma0 if sigma_p is None else sigma_p
    ocr = sp / sigma0
    sigma1 = sigma0 + delta
    cr = 0.0 if Cr is None else Cr
    if sp <= sigma0 * 1.001:
        # normal konsolide
        sc = Cc * H / (1.0 + e0) * math.log10(sigma1 / sigma0) if sigma1 > sigma0 else 0.0
        rejim = "normal_konsolide"
    elif sigma1 <= sp:
        sc = cr * H / (1.0 + e0) * math.log10(sigma1 / sigma0) if sigma1 > sigma0 else 0.0
        rejim = "asiri_konsolide_sigma1_sigma_p_altinda"
    else:
        sc = (
            cr * H / (1.0 + e0) * math.log10(sp / sigma0)
            + Cc * H / (1.0 + e0) * math.log10(sigma1 / sp)
        )
        rejim = "asiri_konsolide_oncesolide_asildi"
    return {"s_m": sc, "s_mm": sc * 1000.0, "OCR": ocr, "rejim": rejim, "sigma1": sigma1}


def burland_burbidge(q_kPa: float, B: float, L: float, N_ort: float,
                     sigma_v0: float = 0.0, H_kum: float | None = None,
                     t_yil: float | None = None, R3: float = 0.3, Rt: float = 0.2,
                     ince_siltli_su_alti: bool = False) -> dict:
    """Ortalama ani oturma, mm.

    Ic = 1,71 / N^1,4
    zi = B^0,75
    fs = [1,25 (L/B) / (L/B + 0,25)]²
    q′ > σ′v0 ise q_etkin = q′ − (2/3) σ′v0 ; aksi halde q′/3.
    """
    if N_ort < 7:
        raise ValueError("Burland ve Burbidge, ortalama N < 7 için önerilmez.")
    N = N_ort
    if ince_siltli_su_alti and N > 15:
        N = 15.0 + 0.5 * (N - 15.0)
    Ic = 1.71 / (N ** 1.4)
    zi = B ** 0.75
    oran = L / B
    fs = (1.25 * oran / (oran + 0.25)) ** 2
    if H_kum is None or H_kum >= zi:
        fH = 1.0
    else:
        fH = (H_kum / zi) * (2.0 - H_kum / zi)
    if t_yil is None or t_yil < 3:
        ft = 1.0
    else:
        ft = 1.0 + R3 + Rt * math.log10(t_yil / 3.0)
    if q_kPa <= sigma_v0:
        q_et = q_kPa / 3.0
    else:
        q_et = q_kPa - (2.0 / 3.0) * sigma_v0
    s_mm = fs * fH * ft * q_et * (B ** 0.7) * Ic
    return {
        "s_mm": s_mm, "Ic": Ic, "zi_m": zi, "fs": fs, "fH": fH, "ft": ft,
        "q_etkin": q_et, "N_kullanilan": N,
    }


def hesapla(g: dict) -> list[Sonuc]:
    out: list[Sonuc] = []
    yontem = (g.get("yontem") or "").lower()

    if g.get("q_kPa") and g.get("B_m") and g.get("E_kPa"):
        L = float(g.get("L_m") or g["B_m"])
        nu = float(g.get("nu") if g.get("nu") is not None else 0.3)
        el = elastik_oturma(float(g["q_kPa"]), float(g["B_m"]), L, float(g["E_kPa"]), nu, "merkez")
        rijit = el["s_mm"] * 0.93
        rapor = g.get("rapor_s_elastik_mm")
        if yontem not in {"", "elastik", "ani"}:
            rapor = None
        out.append(Sonuc(
            "Oturma", "s_elastik_merkez",
            "Esnek temel merkezi ani oturma",
            el["s_mm"], "mm",
            "s = q B (1−ν²) / Es · I ; merkezde dört köşe süperpozisyonu",
            KAYNAK_ELASTIK, TS_EN, esas=True,
            ara=el, rapor=rapor if yontem in {"", "elastik", "ani"} else None,
            varsayimlar=[
                "Yarı sonsuz homojen ortam, esnek taban basıncı.",
                "Gömülme (Fox) düzeltmesi esas sonuca katılmadı; EC7 sayı vermez.",
            ],
        ))
        out.append(Sonuc(
            "Oturma", "s_elastik_rijit",
            "Rijit temel yaklaşık oturması (0,93 × esnek merkez)",
            rijit, "mm",
            "s_rijit ≈ 0,93 s_esnek,merkez",
            "Literatür yaklaşımı (Bowles / Das). TS EN 1997-1 bu 0,93 çarpanını yazmaz.",
            LITERATUR, esas=False, ara={"carpan": 0.93},
            rapor=g.get("rapor_s_elastik_mm") if yontem == "rijit" else None,
        ))

    if g.get("q_kPa") and g.get("B_m") and g.get("z_m") is not None:
        B = float(g["B_m"])
        L = float(g.get("L_m") or B)
        z = float(g["z_m"])
        q = float(g["q_kPa"])
        d21 = gerilme_iki_bir(q, B, L, z)
        db = boussinesq_merkez(B, L, z) * q if z > 0 else q
        out.append(Sonuc(
            "Oturma", "delta_sigma_2_1", "Gerilme artışı 2:1",
            d21, "kPa", "Δσ = q B L / ((B+z)(L+z))",
            KAYNAK_IKI, LITERATUR, esas=False,
            rapor=g.get("rapor_delta_sigma_kPa") if yontem in {"", "2_1", "iki_bir"} else None,
        ))
        out.append(Sonuc(
            "Oturma", "delta_sigma_boussinesq", "Gerilme artışı, Boussinesq merkez",
            db, "kPa", "Δσ = q · I_Newmark , merkez = 4 × köşe(B/2, L/2)",
            KAYNAK_BOUSS, TS_EN, esas=False,
            rapor=g.get("rapor_delta_sigma_kPa") if yontem == "boussinesq" else None,
        ))

    tabakalar = g.get("tabakalar") or []
    if tabakalar:
        toplam = 0.0
        ara_t = []
        for i, t in enumerate(tabakalar, start=1):
            if t.get("Cc") is None and t.get("delta_sigma_kPa") is None:
                continue
            if t.get("Cc") is None:
                continue
            k = konsolidasyon_tabaka(
                float(t["H_m"]), float(t["e0"]), float(t["Cc"]),
                t.get("Cr"), float(t["sigma0_kPa"]), t.get("sigma_p_kPa"),
                float(t.get("delta_sigma_kPa") or 0.0),
            )
            toplam += k["s_mm"]
            ara_t.append({"tabaka": i, **k})
            if t.get("rapor_s_mm") is not None:
                out.append(Sonuc(
                    "Oturma", f"s_kons_tabaka_{i}", f"Konsolidasyon oturması, tabaka {i}",
                    k["s_mm"], "mm",
                    "sc = (H/(1+e0)) [Cr log(σ′p/σ′0) + Cc log((σ′0+Δσ)/σ′p)] (rejimine göre)",
                    KAYNAK_KONS, TS_EN, esas=True, ara=k, rapor=t.get("rapor_s_mm"),
                ))
        if ara_t:
            out.append(Sonuc(
                "Oturma", "s_kons_toplam", "Toplam konsolidasyon oturması",
                toplam, "mm", "sc = Σ sc,i",
                KAYNAK_KONS, TS_EN, esas=True, ara={"tabakalar": ara_t},
                rapor=g.get("rapor_s_kons_mm"),
                varsayimlar=["Drenaj yolu zaman hesabına girmez; yalnızca nihai oturma hesaplanır."],
            ))

    if g.get("mv_m2_kN") is not None and g.get("delta_sigma_kPa") is not None and g.get("H_oturma_m"):
        mv = float(g["mv_m2_kN"])
        dsig = float(g["delta_sigma_kPa"])
        H = float(g["H_oturma_m"])
        s_m = mv * dsig * H
        s_mm = s_m * 1000.0
        rapor_mm = g.get("rapor_s_mv_mm")
        if rapor_mm is None and g.get("rapor_s_cm") is not None:
            rapor_mm = float(g["rapor_s_cm"]) * 10.0
        out.append(Sonuc(
            "Oturma", "s_mv",
            "Tek boyutlu oturma (mv)",
            s_mm, "mm",
            "ΔH = mv · Δσ · H",
            "TBDY 16.8.3.4 formül vermez. TS EN 1997-1 Madde 6.6.2 sıkışmayı gerilme-şekil değiştirme ile hesaplamaya izin verir; "
            "mv yöntemi EC7'de numaralı denklem değildir. Raporlar çoğu kez bu bağıntıyı kullanır.",
            TS_EN, esas=True, ara={"mv": mv, "delta_sigma": dsig, "H_m": H, "s_cm": s_m * 100},
            rapor=rapor_mm,
            sinir=g.get("oturma_sinir_mm", 50.0),
            sinir_yon="max",
            sinir_ad="Raporun atıf yaptığı TS EN 1997-1 örnek sınırı: toplam oturma ≤ 50 mm (ulusal ek doğrulanmadı)",
            varsayimlar=[
                "50 mm sınırı EN 1997-1 Ek H / uygulamada sık anılan hizmet görebilirlik örneğidir; "
                "Türkiye ulusal eki bu sürümde doğrulanamadı. TBDY sayısal oturma sınırı vermez.",
            ],
        ))

    if g.get("N_ort") and g.get("B_m") and g.get("q_kPa"):
        bb = burland_burbidge(
            float(g["q_kPa"]), float(g["B_m"]), float(g.get("L_m") or g["B_m"]),
            float(g["N_ort"]), float(g.get("sigma_v0_kPa") or 0.0),
            g.get("H_kum_m"), g.get("t_yil"),
            ince_siltli_su_alti=bool(g.get("ince_siltli_su_alti")),
        )
        out.append(Sonuc(
            "Oturma", "s_burland", "Burland ve Burbidge oturması",
            bb["s_mm"], "mm",
            "s = fs fH ft q_etkin B^0,7 Ic ; Ic = 1,71 / N^1,4",
            KAYNAK_BB, LITERATUR, esas=False, ara=bb,
            rapor=g.get("rapor_s_burland_mm"),
            varsayimlar=[
                "Etki derinliği zi=B^0,75 (B metre). Makale bu derinliği eğri ile verir.",
                "t<3 yıl ise ft=1 (inşaat sonu).",
            ],
        ))
    return out
