"""Sıvılaşma.

Esas yöntem TBDY 2018 EK 16B ve Madde 16.6 (FS ≥ 1,10).
Youd vd. (2001) ve Idriss & Boulanger (2014) karşılaştırma kalemidir.
"""

from __future__ import annotations

import math

from geokontrol.parse import kod_metin
from geokontrol.sonuc import LITERATUR, YONETMELIK, Sonuc
from geokontrol.zemin import GAMMA_W, gerilme_profil

KAYNAK_TBDY = (
    "TBDY 2018 Madde 16.6 ve EK 16B: Denk. (16B.1)–(16B.6) ve Denk. (16.3). "
    "Güvenlik koşulu τR / τdeprem ≥ 1,10."
)
KAYNAK_YOUD = (
    "Karşılaştırma: Youd vd., NCEER/NSF 2001. TBDY esas kontrolü değildir. "
    "CN = min(1,7; √(100/σ′v)), ince dane düzeltmesi ΔN eklemedir (β=1)."
)
KAYNAK_IB = (
    "Karşılaştırma: Idriss ve Boulanger, UCD/CGM-14/01 (2014). "
    "TBDY esas kontrolü değildir."
)


def cr_tij(tij_boyu_m: float | None, derinlik_m: float) -> tuple[float, str]:
    """Tablo 16B.1 tij boyu. Boy verilmezse derinlik kullanılır.

    3 m'den kısa tij için resmi tablo satırı metin çözümünde net değildir;
    Youd vd. (2001) ile uyumlu 0,75 kullanılır.
    """
    z = tij_boyu_m if tij_boyu_m is not None else derinlik_m
    if z < 3:
        return 0.75, "Tij < 3 m: 0,75 (Youd vd. 2001; Tablo 16B.1 metninde <3 m satırı net okunamadı)."
    if z < 4:
        return 0.75, "Tablo 16B.1: 3–4 m, CR=0,75."
    if z < 6:
        return 0.85, "Tablo 16B.1: 4–6 m, CR=0,85."
    if z < 10:
        return 0.95, "Tablo 16B.1: 6–10 m, CR=0,95."
    return 1.00, "Tablo 16B.1: 10 m'den derin, CR=1,00."


def cb_cap(cap_mm: float | None) -> tuple[float, str]:
    if cap_mm is None or cap_mm <= 115:
        return 1.00, "Tablo 16B.1: çap 65–115 mm, CB=1,00."
    if cap_mm <= 150:
        return 1.05, "Tablo 16B.1: çap 150 mm, CB=1,05."
    return 1.15, "Tablo 16B.1: çap 200 mm, CB=1,15 (150–200 mm arası 1,15'e yuvarlandı)."


def cn_tbdy(sigma_eff: float) -> float:
    if sigma_eff <= 0:
        raise ValueError("Efektif gerilme pozitif olmalı.")
    return min(1.70, 9.78 / math.sqrt(sigma_eff))


def ince_dane_tbdy(idi: float) -> tuple[float, float]:
    """Denk. (16B.3b) α, β. IDI yüzde."""
    if idi <= 5.0:
        return 0.0, 1.0
    if idi < 35.0:
        alpha = math.exp(1.76 - 190.0 / (idi ** 2))
        beta = 0.99 + (idi ** 1.5) / 1000.0
        return alpha, beta
    return 5.0, 1.2


def crr_youd_tbdy(n_160f: float) -> float | None:
    """Denk. (16B.4b). N≥30 ise eğri düşey kabul edilir, sıvılaşma beklenmez."""
    if n_160f >= 30.0:
        return None
    n = min(n_160f, 29.99)
    return (
        1.0 / (34.0 - n)
        + n / 135.0
        + 50.0 / ((10.0 * n + 45.0) ** 2)
        - 1.0 / 200.0
    )


def rd_tbdy(z: float) -> float:
    """Denk. (16B.6)."""
    if z <= 9.15:
        return 1.0 - 0.00765 * z
    if z <= 23.0:
        return 1.174 - 0.0267 * z
    if z <= 30.0:
        return 0.744 - 0.008 * z
    return 0.50


def msf_tbdy(mw: float) -> float:
    """Denk. (16B.4c) CM = 10^2,24 / Mw^2,56."""
    return (10.0 ** 2.24) / (mw ** 2.56)


def rd_idriss(z: float, mw: float) -> float:
    """Idriss (1999), Idriss & Boulanger (2014) Denk. 2.14. Argüman radyan."""
    alpha = -1.012 - 1.126 * math.sin(z / 11.73 + 5.133)
    beta = 0.106 + 0.118 * math.sin(z / 11.28 + 5.142)
    return math.exp(alpha + beta * mw)


def delta_n_ib(fc: float) -> float:
    x = fc + 0.01
    return math.exp(1.63 + 9.7 / x - (15.7 / x) ** 2)


def ib_2014_nokta(n60_ham_enerjili: float, sigma_eff: float, fc: float,
                  mw: float, amax_g: float, sigma_v: float, z: float) -> dict:
    """(N1)60cs yinelemeli. n60_ham_enerjili = N·CE·CB·CR·CS (CN hariç)."""
    pa = 100.0
    n_cs = max(n60_ham_enerjili, 1.0)
    CN = 1.0
    n1 = n60_ham_enerjili
    for _ in range(40):
        m = 0.784 - 0.0768 * math.sqrt(max(n_cs, 0.0))
        CN = min(1.7, (pa / sigma_eff) ** m)
        n1 = CN * n60_ham_enerjili
        yeni = n1 + delta_n_ib(fc)
        if abs(yeni - n_cs) < 1e-4:
            n_cs = yeni
            break
        n_cs = yeni
    n_lim = min(n_cs, 37.0)
    c_sigma = min(0.3, 1.0 / (18.9 - 2.55 * math.sqrt(max(n_lim, 0.0))))
    k_sigma = min(1.1, 1.0 - c_sigma * math.log(sigma_eff / pa))
    msf_max = min(2.2, 1.09 + (n_cs / 31.5) ** 2)
    msf = 1.0 + (msf_max - 1.0) * (8.64 * math.exp(-mw / 4.0) - 1.325)
    crr = math.exp(
        n_cs / 14.1
        + (n_cs / 126.0) ** 2
        - (n_cs / 23.6) ** 3
        + (n_cs / 25.4) ** 4
        - 2.8
    )
    rd = rd_idriss(z, mw)
    csr = 0.65 * (sigma_v / sigma_eff) * amax_g * rd
    fs = (crr * msf * k_sigma) / csr if csr > 0 else math.inf
    return {
        "CN": CN, "N1_60": n1, "N1_60cs": n_cs, "CRR75": crr, "MSF": msf,
        "Ksigma": k_sigma, "rd": rd, "CSR": csr, "FS": fs, "Csigma": c_sigma,
    }


def youd_nokta(N: float, sigma_eff: float, sigma_v: float, fc: float,
               CR: float, CS: float, CB: float, CE: float,
               mw: float, amax_g: float, z: float) -> dict:
    pa = 100.0
    CN = min(1.7, math.sqrt(pa / sigma_eff))
    n160 = N * CN * CR * CS * CB * CE
    if fc <= 5:
        dN = 0.0
    elif fc < 35:
        dN = math.exp(1.76 - 190.0 / (fc ** 2))
    else:
        dN = 5.0
    ncs = n160 + dN
    crr = crr_youd_tbdy(ncs)
    rd = rd_tbdy(z)
    csr = 0.65 * (sigma_v / sigma_eff) * amax_g * rd
    msf = msf_tbdy(mw)
    if crr is None or csr <= 0:
        fs = math.inf
    else:
        fs = crr * msf / csr
    return {"CN": CN, "N1_60": n160, "N1_60cs": ncs, "dN": dN, "CRR75": crr,
            "rd": rd, "CSR": csr, "MSF": msf, "FS": fs}


def lpi_iwasaki(noktalar: list[tuple[float, float]]) -> float:
    """LPI = ∫ F w dz, 0–20 m. F=1−FS (FS<1), w=10−0,5z.

    noktalar: (derinlik, FS). Aralık, komşu derinliklerin yarısı.
    Iwasaki vd. (1982). TBDY LPI zorunlu tutmaz.
    """
    if not noktalar:
        return 0.0
    sirali = sorted((z, fs) for z, fs in noktalar if z <= 20)
    if not sirali:
        return 0.0
    toplam = 0.0
    for i, (z, fs) in enumerate(sirali):
        ust = 0.0 if i == 0 else 0.5 * (sirali[i - 1][0] + z)
        alt = 20.0 if i == len(sirali) - 1 else 0.5 * (z + sirali[i + 1][0])
        ust = max(0.0, ust)
        alt = min(20.0, alt)
        if alt <= ust:
            continue
        F = 0.0 if fs >= 1.0 or math.isinf(fs) else 1.0 - fs
        # w ortalaması
        w = 10.0 - 0.5 * (0.5 * (ust + alt))
        toplam += F * max(w, 0.0) * (alt - ust)
    return toplam


def _duzeltme_carpanlari(nokta: dict) -> tuple[float, float, float, float, list[str]]:
    notlar = []
    if nokta.get("CR") is not None:
        CR = float(nokta["CR"])
    else:
        CR, mesaj = cr_tij(nokta.get("tij_boyu_m"), float(nokta["derinlik_m"]))
        notlar.append(mesaj)
    if nokta.get("CB") is not None:
        CB = float(nokta["CB"])
    else:
        CB, mesaj = cb_cap(nokta.get("delgi_cap_mm"))
        notlar.append(mesaj)
    CS = float(nokta["CS"]) if nokta.get("CS") is not None else 1.0
    if nokta.get("CS") is None:
        notlar.append("CS verilmedi: standart iç tüplü alıcı, CS=1,00 (Tablo 16B.1).")
    if nokta.get("CE") is not None:
        CE = float(nokta["CE"])
    elif nokta.get("enerji_orani_yuzde") is not None:
        CE = float(nokta["enerji_orani_yuzde"]) / 60.0
        notlar.append("CE = enerji oranı / 60.")
    else:
        CE = 1.0
        notlar.append("CE verilmedi: 1,00 kabul edildi (enerji oranı %60).")
    return CR, CS, CB, CE, notlar


def tbdy_nokta(N, sigma_eff, sigma_v, fc, CR, CS, CB, CE, mw, sds, z) -> dict:
    CN = cn_tbdy(sigma_eff)
    n160 = N * CN * CR * CS * CB * CE
    alpha, beta = ince_dane_tbdy(fc)
    n160f = alpha + beta * n160
    crr = crr_youd_tbdy(n160f)
    cm = msf_tbdy(mw)
    rd = rd_tbdy(z)
    # τ = 0,65 σv (0,4 SDS) rd ; Rτ = CRR · CM · σ′v
    tau = 0.65 * sigma_v * (0.4 * sds) * rd
    if crr is None:
        fs = math.inf
        Rtau = math.inf
    else:
        Rtau = crr * cm * sigma_eff
        fs = Rtau / tau if tau > 0 else math.inf
    csr = tau / sigma_eff if sigma_eff else None
    return {
        "CN": CN, "N1_60": n160, "alpha": alpha, "beta": beta, "N1_60f": n160f,
        "CRR75": crr, "CM": cm, "rd": rd, "tau_deprem": tau, "R_tau": Rtau,
        "CSR": csr, "FS": fs,
    }


def hesapla(g: dict) -> list[Sonuc]:
    """g: SDS, Mw, yass_m, gamma, tabakalar, noktalar=list, amax_g isteğe bağlı."""
    out: list[Sonuc] = []
    sds = g.get("SDS")
    mw = float(g.get("Mw") or 7.5)
    yass = g.get("yass_m")
    gamma = g.get("gamma_kN_m3")
    gamma_sat = g.get("gamma_sat_kN_m3")
    gamma_w = float(g.get("gamma_w") or GAMMA_W)
    tabakalar = g.get("tabakalar")
    amax = g.get("amax_g")
    if amax is None and sds is not None:
        amax = 0.4 * float(sds)
        amax_not = "Youd/IB için amax/g = 0,4·SDS alındı (TBDY spektrumunda T=0 ordinatı)."
    else:
        amax_not = "amax kullanıcıdan."
    lpi_cift = []

    for i, n in enumerate(g.get("noktalar") or [], start=1):
        z = float(n["derinlik_m"])
        sv, se = gerilme_profil(z, tabakalar, gamma, gamma_sat, yass, gamma_w)
        CR, CS, CB, CE, notlar = _duzeltme_carpanlari(n)
        fc = float(n.get("ince_dane_yuzde") or 0.0)
        N = float(n["N"])
        pi = n.get("PI")
        kapsam = True
        kapsam_not = ""
        if yass is not None and z < float(yass):
            kapsam = False
            kapsam_not = "Deney kotu yeraltı suyu üstünde; TBDY 16.6.2 kapsamında sıvılaşma tanımı uygulanmaz."
        elif z > 20:
            kapsam = False
            kapsam_not = "20 m'den derin; TBDY 16.6.2 tanımı yüzeyden 20 m'ye kadardır. FS bilgi olarak üretilir, 1,10 sınırı uygulanmaz."
        elif pi is not None and float(pi) >= 12:
            kapsam = False
            kapsam_not = "PI ≥ %12; TBDY 16.6.2 düşük kohezyon (PI<%12) tanımının dışındadır."
        elif pi is None:
            notlar.append("PI verilmedi; 16.6.2 koşulu doğrulanamadı, hesap yine de yapıldı.")

        if sds is None:
            out.append(Sonuc(
                "Sıvılaşma", f"sivilasma_{i}_eksik",
                f"{z:.2f} m — SDS yok",
                None, "—", "τdeprem için SDS gerekir (Denk. 16B.5).",
                KAYNAK_TBDY, YONETMELIK, esas=True,
            ))
            continue

        tb = tbdy_nokta(N, se, sv, fc, CR, CS, CB, CE, mw, float(sds), z)
        ara = {**tb, "sigma_v": sv, "sigma_eff": se, "CR": CR, "CS": CS, "CB": CB, "CE": CE, "z": z}
        sinir = 1.10 if kapsam and not math.isinf(tb["FS"]) else None
        not_ = " ".join(notlar + ([kapsam_not] if kapsam_not else []))
        if math.isinf(tb["FS"]):
            not_ = (not_ + " N1,60f ≥ 30: Denk. (16B.4b) eğrisi düşey; 16.6.5 tetiklenme değerlendirmesi gerekmez.").strip()
            deger = None
        else:
            deger = tb["FS"]
        out.append(Sonuc(
            "Sıvılaşma", f"FS_tbdy_{i}",
            f"TBDY FS, z={z:.2f} m",
            deger if deger is not None else "sıvılaşma beklenmez",
            "—",
            "FS = (CRR7,5 · CM · σ′v) / [0,65 σv (0,4 SDS) rd]",
            KAYNAK_TBDY, YONETMELIK, esas=True, ara=ara,
            varsayimlar=notlar,
            rapor=n.get("rapor_FS"),
            sinir=sinir, sinir_yon="min",
            sinir_ad=f"TBDY Denk. (16.3): z={z:.2f} m FS ≥ 1,10",
            not_=not_,
        ))
        if deger is not None:
            lpi_cift.append((z, deger))
        else:
            lpi_cift.append((z, 5.0))

        if amax is not None and kapsam:
            yo = youd_nokta(N, se, sv, fc, CR, CS, CB, CE, mw, float(amax), z)
            out.append(Sonuc(
                "Sıvılaşma", f"FS_youd_{i}",
                f"Youd vd. 2001 FS, z={z:.2f} m",
                None if math.isinf(yo["FS"]) else yo["FS"], "—",
                "FS = CRR7,5 · MSF / CSR ; CSR = 0,65 (σv/σ′v) amax rd",
                KAYNAK_YOUD, LITERATUR, esas=False, ara=yo,
                varsayimlar=[amax_not],
                rapor=n.get("rapor_FS_youd"),
            ))
            # N60 enerji düzeltmesi CN hariç
            n60 = N * CR * CS * CB * CE
            ib = ib_2014_nokta(n60, se, fc, mw, float(amax), sv, z)
            out.append(Sonuc(
                "Sıvılaşma", f"FS_ib2014_{i}",
                f"Idriss ve Boulanger 2014 FS, z={z:.2f} m",
                ib["FS"], "—",
                "FS = CRR7,5 · MSF · Kσ / CSR ; rd = exp(α(z)+β(z) Mw)",
                KAYNAK_IB, LITERATUR, esas=False, ara=ib,
                varsayimlar=[amax_not, "CN üssü m, (N1)60cs ile yinelenir."],
                rapor=n.get("rapor_FS_ib"),
            ))

    if lpi_cift:
        out.append(Sonuc(
            "Sıvılaşma", "LPI",
            "Sıvılaşma potansiyeli indisi (Iwasaki)",
            lpi_iwasaki(lpi_cift), "—",
            "LPI = ∫ (1−FS) (10−0,5z) dz  (FS<1, 0–20 m)",
            "Iwasaki vd. (1982). TBDY 16.6.7 sıvılaşma sonrası yer değiştirmeyi ister; LPI'yi zorunlu tutmaz.",
            LITERATUR, esas=False,
        ))

    # Tarama yükümlülüğü
    dts_n = kod_metin(g.get("DTS")).replace(" ", "").lower()
    sinif = (g.get("zemin_sinifi") or "").upper()
    zorunlu_sinif = sinif in {"ZD", "ZE", "ZF"}
    zorunlu_dts = dts_n in {"1", "1a", "2", "2a"}
    muaf = False
    if dts_n == "4":
        kil = g.get("kil_yuzde")
        pi = g.get("PI_temsil")
        fc = g.get("FC_temsil")
        n160 = g.get("N1_60_temsil")
        if kil is not None and pi is not None and float(kil) > 20 and float(pi) > 10:
            muaf = True
        if fc is not None and n160 is not None and float(fc) > 35 and float(n160) > 20:
            muaf = True
    if zorunlu_dts and zorunlu_sinif and not muaf:
        durum_metin = "Sıvılaşma tetiklenme değerlendirmesi zorunlu (16.6.1)."
        if not g.get("noktalar"):
            out.append(Sonuc(
                "Sıvılaşma", "sivilasma_zorunlu",
                "Sıvılaşma analizi yükümlülüğü",
                "eksik", "—", "16.6.1",
                "TBDY 2018 Madde 16.6.1", YONETMELIK, esas=True,
                rapor="var",
                not_=durum_metin + " SPT noktası girilmemiş.",
            ))
    elif dts_n == "4" and muaf:
        out.append(Sonuc(
            "Sıvılaşma", "sivilasma_muaf",
            "Sıvılaşma analizi muafiyeti",
            "muaf", "—", "16.6.6",
            "TBDY 2018 Madde 16.6.6", YONETMELIK, esas=False,
            not_="DTS=4 ve 16.6.6 koşullarından biri sağlandı; analiz yapılmayabilir.",
        ))
    return out
