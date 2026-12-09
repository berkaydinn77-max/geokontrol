"""Taşıma gücü.

Esas model: TBDY 2018 Denk. (16.8) + Tablo 16.2.
Şekil ve eğiklik: TBDY 16.8.3.2 sayı vermez → TS EN 1997-1 Ek D.
Derinlik katsayısı Ek D'de yoktur; esas modelde 1 alınır.
Terzaghi, Meyerhof, Hansen ve Vesic yalnızca karşılaştırma kalemidir.
"""

from __future__ import annotations

import math

from geokontrol.sonuc import LITERATUR, TS_EN, TUTARLILIK, YONETMELIK, Sonuc
from geokontrol.zemin import GAMMA_W, gerilme_profil, rad, ucuncu_terim_gamma

KAYNAK_NK = (
    "TBDY 2018 Denk. (16.8b); aynı katsayılar TS EN 1997-1:2004 Ek D"
)
KAYNAK_SEKIL = (
    "TBDY 2018 Madde 16.8.3.2 genel kabul görmüş bağıntıya bırakır; "
    "şekil ve eğiklik için TS EN 1997-1 Ek D kullanıldı. "
    "Ek D derinlik katsayısı vermez, esas modelde dc=dq=dγ=1."
)
KAYNAK_TASARIM = (
    "TBDY 2018 Denk. (16.6) ve (16.7), Tablo 16.2 γRv=1,4. "
    "Sayısal olarak TS EN 1997-1 Ek A Set R2 (Tasarım Yaklaşımı 2) ile aynıdır. "
    "Parametreler karakteristiktir (Ek A Set M1); malzeme katsayısı ayrıca uygulanmaz."
)


def prandtl(phi_derece: float) -> tuple[float, float, float]:
    """Nc, Nq ve TBDY/EC7 Nγ = 2(Nq−1)tanφ′. φ=0 için Nc=π+2, Nq=1, Nγ=0."""
    if phi_derece <= 1e-8:
        return math.pi + 2.0, 1.0, 0.0
    p = rad(phi_derece)
    nq = math.exp(math.pi * math.tan(p)) * (math.tan(math.pi / 4.0 + p / 2.0) ** 2)
    nc = (nq - 1.0) / math.tan(p)
    ng = 2.0 * (nq - 1.0) * math.tan(p)
    return nc, nq, ng


def meyerhof_ng(phi_derece: float, nq: float) -> float:
    if phi_derece <= 1e-8:
        return 0.0
    return (nq - 1.0) * math.tan(rad(1.4 * phi_derece))


def hansen_ng(phi_derece: float, nq: float) -> float:
    if phi_derece <= 1e-8:
        return 0.0
    return 1.5 * (nq - 1.0) * math.tan(rad(phi_derece))


def vesic_ng(phi_derece: float, nq: float) -> float:
    """Vesic (1973): Nγ = 2(Nq+1)tanφ. TBDY/EC7 bundan farklıdır."""
    if phi_derece <= 1e-8:
        return 0.0
    return 2.0 * (nq + 1.0) * math.tan(rad(phi_derece))


# Das, Principles of Foundation Engineering, Terzaghi genel kayma tablosu.
_TERZAGHI_TABLO = {
    0: (5.70, 1.00, 0.00),
    5: (7.34, 1.64, 0.14),
    10: (9.60, 2.69, 0.56),
    15: (12.86, 4.45, 1.52),
    20: (17.69, 7.44, 3.64),
    25: (25.13, 12.72, 9.70),
    30: (37.16, 22.46, 19.70),
    35: (57.75, 41.44, 42.40),
    40: (95.66, 81.27, 100.40),
    45: (172.28, 173.28, 297.50),
    50: (347.50, 415.14, 1153.20),
}


def terzaghi_nq_kapali(phi_derece: float) -> tuple[float, float]:
    """Terzaghi Nq ve Nc kapalı formu. φ=0 için tablo Nc=5,70."""
    if phi_derece <= 1e-8:
        return 5.70, 1.00
    p = rad(phi_derece)
    pay = math.exp(2.0 * (3.0 * math.pi / 4.0 - p / 2.0) * math.tan(p))
    payda = 2.0 * math.cos(math.pi / 4.0 + p / 2.0) ** 2
    nq = pay / payda
    nc = (nq - 1.0) / math.tan(p)
    return nc, nq


def terzaghi_ng_kumbhojkar(phi_derece: float, nq: float) -> float:
    """Kumbhojkar (1993) yaklaşımı. Terzaghi Nγ'nin kapalı formu yoktur."""
    if phi_derece <= 1e-8:
        return 0.0
    p = rad(phi_derece)
    return 2.0 * (nq + 1.0) * math.tan(p) / (1.0 + 0.4 * math.sin(4.0 * p))


def terzaghi_tablo(phi_derece: float) -> tuple[float, float, float]:
    acilar = sorted(_TERZAGHI_TABLO)
    if phi_derece <= acilar[0]:
        return _TERZAGHI_TABLO[acilar[0]]
    if phi_derece >= acilar[-1]:
        return _TERZAGHI_TABLO[acilar[-1]]
    for a, b in zip(acilar, acilar[1:]):
        if a <= phi_derece <= b:
            t = (phi_derece - a) / (b - a)
            fa, fb = _TERZAGHI_TABLO[a], _TERZAGHI_TABLO[b]
            return tuple(fa[i] + t * (fb[i] - fa[i]) for i in range(3))
    return _TERZAGHI_TABLO[30]


def _efektif_olcu(B: float, L: float | None, e_b: float, e_l: float, sekil: str):
    serit = sekil in {"serit", "şerit", "surekli", "sürekli"}
    if L is None or serit:
        L_kullan = None
        b_eff = B - 2.0 * abs(e_b)
        if b_eff <= 0:
            raise ValueError("Efektif genişlik pozitif değil (eksantrisite B/2'yi aşıyor).")
        return b_eff, None, True
    L_kullan = L
    if sekil in {"kare", "daire"}:
        L_kullan = B
    b_eff = B - 2.0 * abs(e_b)
    l_eff = L_kullan - 2.0 * abs(e_l)
    if b_eff <= 0 or l_eff <= 0:
        raise ValueError("Efektif boyut pozitif değil.")
    # Kısa kenar B′ olsun (Ek D)
    if l_eff < b_eff:
        b_eff, l_eff = l_eff, b_eff
    return b_eff, l_eff, False


def ec7_sekil(phi: float, b: float, l: float | None) -> tuple[float, float, float]:
    """Ek D şekil katsayıları. Şerit için B/L = 0."""
    oran = 0.0 if l is None else b / l
    if phi <= 1e-8:
        return 1.0 + 0.2 * oran, 1.0, 1.0
    nc, nq, _ = prandtl(phi)
    sq = 1.0 + oran * math.sin(rad(phi))
    sc = (sq * nq - 1.0) / (nq - 1.0)
    sg = 1.0 - 0.3 * oran
    return sc, sq, sg


def ec7_egiklik(phi: float, H: float, V: float, alan: float, c: float,
                b: float, l: float | None, theta_derece: float = 90.0):
    """Ek D eğiklik. θ, H'nin L doğrultusu ile açısı (derece). Şeritte θ=90°, m=mB."""
    if H <= 0 or V <= 0:
        return 1.0, 1.0, 1.0, 0.0
    oran = 0.0 if l is None else b / l
    # Şerit: B/L→0 ⇒ mB→2, mL tanımsız kalmasın; yük genişlik doğrultusunda, m=2
    if l is None:
        m = 2.0
    else:
        mb = (2.0 + oran) / (1.0 + oran) if oran < 1e6 else 1.0
        # oran = B/L, mB = (2+B/L)/(1+B/L), mL = (2+L/B)/(1+L/B)
        mb = (2.0 + b / l) / (1.0 + b / l)
        ml = (2.0 + l / b) / (1.0 + l / b)
        th = rad(theta_derece)
        m = ml * math.cos(th) ** 2 + mb * math.sin(th) ** 2
    if phi <= 1e-8:
        sinir = alan * c
        if H >= sinir:
            return 0.0, 1.0, 1.0, m
        ic = 0.5 * (1.0 + math.sqrt(1.0 - H / sinir))
        return ic, 1.0, 1.0, m
    kot = 1.0 / math.tan(rad(phi))
    payda = V + alan * c * kot
    if payda <= 0:
        return 0.0, 0.0, 0.0, m
    x = 1.0 - H / payda
    if x <= 0:
        return 0.0, 0.0, 0.0, m
    iq = x ** m
    ig = x ** (m + 1.0)
    nc, _, _ = prandtl(phi)
    ic = iq - (1.0 - iq) / (nc * math.tan(rad(phi)))
    return max(ic, 0.0), iq, ig, m


def meyerhof_katsayi(phi: float, b: float, l: float | None, df: float, alpha: float):
    """Meyerhof (1963) şekil, derinlik (Df/B≤1) ve eğiklik. Karşılaştırma."""
    oran = 0.0 if l is None else b / l
    dfb = 0.0 if b <= 0 else min(df / b, 1.0)
    if phi <= 10.0:
        kp = 1.0
        sc = 1.0 + 0.2 * oran
        sq, sg = 1.0, 1.0
        dc = 1.0 + 0.2 * dfb
        dq = dg = 1.0
    else:
        kp = math.tan(math.pi / 4.0 + rad(phi) / 2.0) ** 2
        sk = math.sqrt(kp)
        sc = 1.0 + 0.2 * kp * oran
        sq = sg = 1.0 + 0.1 * kp * oran
        dc = 1.0 + 0.2 * sk * dfb
        dq = dg = 1.0 + 0.1 * sk * dfb
    if alpha <= 0 or phi <= 0:
        ic = iq = ig = 1.0
    else:
        ic = iq = (1.0 - alpha / 90.0) ** 2
        ig = 0.0 if alpha >= phi else (1.0 - alpha / phi) ** 2
    return dict(sc=sc, sq=sq, sg=sg, dc=dc, dq=dq, dg=dg, ic=ic, iq=iq, ig=ig)


def hansen_katsayi(phi: float, b: float, l: float | None, df: float,
                   H: float, V: float, alan: float, c: float):
    oran = 0.0 if l is None else b / l
    nc, nq, _ = prandtl(phi)
    if phi <= 1e-8:
        sc = 1.0 + 0.2 * oran
        sq, sg = 1.0, 1.0
    else:
        sc = 1.0 + (nq / nc) * oran
        sq = 1.0 + oran * math.tan(rad(phi))
        sg = max(0.6, 1.0 - 0.4 * oran) if l is not None else 1.0
    dfb = 0.0 if b <= 0 else df / b
    if phi <= 1e-8:
        dc = 1.0 + 0.4 * (dfb if dfb <= 1 else math.atan(dfb))
        dq = 1.0
    else:
        k = 2.0 * math.tan(rad(phi)) * (1.0 - math.sin(rad(phi))) ** 2
        if dfb <= 1:
            dc = 1.0 + 0.4 * dfb
            dq = 1.0 + k * dfb
        else:
            dc = 1.0 + 0.4 * math.atan(dfb)
            dq = 1.0 + k * math.atan(dfb)
    dg = 1.0
    ic, iq, ig = _hansen_egim(phi, H, V, alan, c)
    return dict(sc=sc, sq=sq, sg=sg, dc=dc, dq=dq, dg=dg, ic=ic, iq=iq, ig=ig)


def _hansen_egim(phi, H, V, alan, c):
    if H <= 0 or V <= 0:
        return 1.0, 1.0, 1.0
    if phi <= 1e-8:
        if alan * c <= 0 or H >= alan * c:
            return 0.0, 1.0, 1.0
        ic = 0.5 - 0.5 * math.sqrt(1.0 - H / (alan * c))
        return max(ic, 0.0), 1.0, 1.0
    kot = 1.0 / math.tan(rad(phi))
    payda = V + alan * c * kot
    iq = max(0.0, 1.0 - 0.5 * H / payda) ** 5
    ig = max(0.0, 1.0 - 0.7 * H / payda) ** 5
    nc, nq, _ = prandtl(phi)
    ic = iq - (1.0 - iq) / (nq - 1.0) if nq > 1 else iq
    return max(ic, 0.0), iq, ig


def vesic_katsayi(phi, b, l, df, H, V, alan, c, theta=90.0):
    """Vesic şekil ve derinlik Hansen ile aynı aile; eğiklik Ek D / Vesic m üssü."""
    h = hansen_katsayi(phi, b, l, df, 0.0, 0.0, alan, c)
    ic, iq, ig, _ = ec7_egiklik(phi, H, V, alan, c, b, l, theta)
    h.update(ic=ic, iq=iq, ig=ig)
    return h


def terzaghi_sekil(sekil: str, b: float, l: float | None) -> tuple[float, float]:
    if sekil == "daire":
        return 1.3, 0.6
    if sekil == "kare" or (l is not None and abs(l - b) / b < 1e-6):
        return 1.3, 0.8
    if l is None:
        return 1.0, 1.0
    oran = b / l
    return 1.0 + 0.3 * oran, 1.0 - 0.2 * oran


def _qult(c, nc, sc, dc, ic, q, nq, sq, dq, iq, g, b, ng, sg, dg, ig) -> float:
    return (
        c * nc * sc * dc * ic
        + q * nq * sq * dq * iq
        + 0.5 * g * b * ng * sg * dg * ig
    )


def _alan(b, l, serit: bool) -> float:
    if serit or l is None:
        return b * 1.0  # 1 m şerit
    return b * l


def partial_faktorler() -> dict:
    """TS EN 1997-1 Ek A önerilen değerler. Türkiye ulusal eki bu sürümde doğrulanamadı."""
    return {
        "A1": {"gG_olumsuz": 1.35, "gG_olumlu": 1.0, "gQ_olumsuz": 1.5},
        "A2": {"gG_olumsuz": 1.0, "gG_olumlu": 1.0, "gQ_olumsuz": 1.3},
        "M1": {"g_phi": 1.0, "g_c": 1.0, "g_cu": 1.0},
        "M2": {"g_phi": 1.25, "g_c": 1.25, "g_cu": 1.4},
        "R1": {"gRv": 1.0, "gRh": 1.0},
        "R2": {"gRv": 1.4, "gRh": 1.1},
        "R3": {"gRv": 1.0, "gRh": 1.0},
    }


def tasarim_yaklasimlari(c: float, phi: float, cu: float) -> dict[str, dict]:
    """Direnç tarafı. Etkiler yeniden birleştirilmez; kullanıcı qo verir."""
    pf = partial_faktorler()
    def azalt(gc, gp, gcu):
        phi_d = math.degrees(math.atan(math.tan(rad(phi)) / gp)) if phi > 0 else 0.0
        return c / gc, phi_d, cu / gcu
    c1, p1, u1 = azalt(pf["M1"]["g_c"], pf["M1"]["g_phi"], pf["M1"]["g_cu"])
    c2, p2, u2 = azalt(pf["M2"]["g_c"], pf["M2"]["g_phi"], pf["M2"]["g_cu"])
    return {
        "TY2_TBDY": {
            "c": c1, "phi": p1, "cu": u1, "gR": pf["R2"]["gRv"],
            "kaynak": KAYNAK_TASARIM,
        },
        "TY1_K2": {
            "c": c2, "phi": p2, "cu": u2, "gR": pf["R1"]["gRv"],
            "kaynak": (
                "TS EN 1997-1 Madde 2.4.7.3.4.2 Tasarım Yaklaşımı 1 Kombinasyon 2 "
                "(A2+M2+R1). Bina türü temelde esas olan TBDY Tablo 16.2'dir; bu kalem bilgidir."
            ),
        },
        "TY3": {
            "c": c2, "phi": p2, "cu": u2, "gR": pf["R3"]["gRv"],
            "kaynak": (
                "TS EN 1997-1 Madde 2.4.7.3.4.4 Tasarım Yaklaşımı 3 (M2+R3). "
                "Bilgi kalemidir; yük birleşimi yeniden kurulmaz."
            ),
        },
    }


def hesapla(g: dict) -> list[Sonuc]:
    """g: temel girdileri ve isteğe bağlı rapordaki değerler."""
    B = float(g["B_m"])
    L = g.get("L_m")
    Df = float(g.get("Df_m") or 0.0)
    c = float(g.get("c_kPa") or 0.0)
    phi = float(g.get("phi_derece") or 0.0)
    cu = float(g.get("cu_kPa") or c)
    gamma = float(g["gamma_kN_m3"])
    gamma_sat = g.get("gamma_sat_kN_m3")
    yass = g.get("yass_m")
    gamma_w = float(g.get("gamma_w") or GAMMA_W)
    sekil = (g.get("sekil") or "dikdortgen").strip().lower()
    e_b = float(g.get("e_B_m") or 0.0)
    e_l = float(g.get("e_L_m") or 0.0)
    H = float(g.get("H_kN") or 0.0)
    V = float(g.get("V_kN") or 0.0)
    alpha = float(g.get("egiklik_derece") or 0.0)
    theta = float(g.get("yuk_yon_aci_derece") or 90.0)
    yerel = bool(g.get("yerel_kesme"))
    tabakalar = g.get("tabakalar")
    yontem = (g.get("yontem") or "tbdy_ec7").strip().lower()
    drenaj = (g.get("drenaj") or "otomatik").strip().lower()

    b_eff, l_eff, serit = _efektif_olcu(B, L, e_b, e_l, sekil)
    sv, se = gerilme_profil(Df, tabakalar, gamma, gamma_sat, yass, gamma_w)
    g_ng, g_not = ucuncu_terim_gamma(b_eff, Df, gamma, gamma_sat, yass, gamma_w)
    alan = _alan(b_eff, l_eff, serit)
    varsayim = [
        g_not,
        "Esas modelde derinlik katsayısı 1'dir (TS EN 1997-1 Ek D derinlik katsayısı içermez).",
        "Yükler SI birimindedir (kPa, m, kN).",
    ]
    if abs(e_b) > B / 6.0 or (L and abs(e_l) > L / 6.0):
        varsayim.append(
            "Eksantrisite çekirdek dışında. Efektif boyut B′=B−2e kullanıldı "
            "(TS EN 1997-1 Madde 6.5.4)."
        )
    if serit:
        varsayim.append("Şerit temel: sonuçlar 1 m uzunluk içindir.")
    if gamma_sat is None and yass is not None and yass < Df + b_eff:
        varsayim.append("γsat verilmedi; γsat=γ kabul edildi.")

    if drenaj == "otomatik":
        drenajsiz = phi <= 1.0 and cu > 0
    else:
        drenajsiz = drenaj in {"drenajsiz", "drenajsız", "undrained"}

    # Eğik yük: V yoksa ve c=0 ise H/V = tan α ile Ek D uygulanabilir.
    H_ec, V_ec = H, V
    if H_ec <= 0 and alpha > 0 and V_ec > 0:
        H_ec = V_ec * math.tan(rad(alpha))
    elif H_ec <= 0 and alpha > 0 and c <= 0 and not drenajsiz:
        # c=0: oran yeterli. V=1, H=tan α
        V_ec = 1.0
        H_ec = math.tan(rad(alpha))
        varsayim.append("Eğiklik yalnızca H/V=tan α ile kuruldı (c′=0).")
    elif H_ec <= 0 and alpha > 0:
        varsayim.append(
            "c′>0 iken Ek D eğiklik katsayısı için V ve H gerekir; esas modelde i=1 bırakıldı."
        )

    sonuclar: list[Sonuc] = []

    def govde(c_k, phi_k, cu_k, etiket, kaynak, tur, esas, gR, rapor_q=None):
        if drenajsiz:
            sc, _, _ = ec7_sekil(0.0, b_eff, l_eff)
            ic, _, _, m = ec7_egiklik(0.0, H_ec, max(V_ec, 1e-9), alan, cu_k, b_eff, l_eff, theta)
            # Drenajsız Ek D: R/A′ = (π+2) cu sc ic + q . q toplam sürşarj.
            qult = (math.pi + 2.0) * cu_k * sc * ic + sv
            ara = {"sc": sc, "ic": ic, "m": m, "q_toplam_kPa": sv, "cu": cu_k}
            formul = "R/A′ = (π+2) cu sc ic + q"
            kaynak_bu = (
                "TBDY 16.8.1.2 drenajsız durumu işaret eder, katsayı vermez. "
                "TS EN 1997-1 Ek D drenajsız taşıma direnci."
            )
            nc = nq = ng = None
        else:
            nc, nq, ng = prandtl(phi_k)
            sc, sq, sg = ec7_sekil(phi_k, b_eff, l_eff)
            ic, iq, ig, m = ec7_egiklik(phi_k, H_ec, V_ec, alan, c_k, b_eff, l_eff, theta)
            qult = _qult(c_k, nc, sc, 1, ic, se, nq, sq, 1, iq, g_ng, b_eff, ng, sg, 1, ig)
            ara = {
                "Nc": nc, "Nq": nq, "Ng": ng, "sc": sc, "sq": sq, "sg": sg,
                "dc": 1.0, "dq": 1.0, "dg": 1.0, "ic": ic, "iq": iq, "ig": ig,
                "m": m, "q_efektif_kPa": se, "gamma_Ng": g_ng, "B_eff": b_eff,
                "L_eff": l_eff, "c": c_k, "phi": phi_k,
            }
            formul = "qk = c′ Nc sc ic + q′ Nq sq iq + 0,5 γ′ B′ Nγ sγ iγ"
            kaynak_bu = kaynak
        q_net = qult - (se if not drenajsiz else sv)
        qt = qult / gR
        qt_net = q_net / gR
        ortak_not = etiket
        sonuclar.append(Sonuc(
            "Taşıma gücü", f"qult_{etiket}", f"Karakteristik / hesap taşıma direnci ({etiket})",
            qult, "kPa", formul, kaynak_bu, tur, esas=esas, ara=ara,
            varsayimlar=varsayim, rapor=rapor_q, not_=ortak_not,
        ))
        sonuclar.append(Sonuc(
            "Taşıma gücü", f"qnet_{etiket}", f"Net taşıma direnci ({etiket})",
            q_net, "kPa", "qnet = qk − σv0 (drenajlıda σ′v0)",
            kaynak_bu, tur, esas=False, ara=ara, varsayimlar=varsayim,
        ))
        sonuclar.append(Sonuc(
            "Taşıma gücü", f"qt_{etiket}", f"Tasarım taşıma direnci qk/γR ({etiket})",
            qt, "kPa", f"qt = qk / {gR}",
            kaynak_bu, tur, esas=esas, ara={"gR": gR, **ara}, varsayimlar=varsayim,
        ))
        return qult, q_net, qt, qt_net, ara

    yak = tasarim_yaklasimlari(c, phi, cu)
    rapor_qult = g.get("rapor_qult_kPa")
    # Esas model rapordaki qult ile ancak kullanıcı yöntemi tbdy/ec7 ise kıyaslanır.
    rapor_esas = rapor_qult if yontem in {"tbdy", "tbdy_ec7", "ec7", "ts_en"} else None
    kaynak_esas = KAYNAK_TASARIM + " " + KAYNAK_NK + " " + KAYNAK_SEKIL
    q_esas, qnet_esas, qt_esas, qtnet_esas, ara_esas = govde(
        yak["TY2_TBDY"]["c"], yak["TY2_TBDY"]["phi"], yak["TY2_TBDY"]["cu"],
        "TBDY_EC7", kaynak_esas,
        YONETMELIK, True, yak["TY2_TBDY"]["gR"], rapor_esas,
    )
    # kaynak boş kaldıysa drenajsız dalı kendi kaynağını yazdı
    govde(
        yak["TY1_K2"]["c"], yak["TY1_K2"]["phi"], yak["TY1_K2"]["cu"],
        "EC7_TY1", yak["TY1_K2"]["kaynak"], TS_EN, False, 1.0, None,
    )
    govde(
        yak["TY3"]["c"], yak["TY3"]["phi"], yak["TY3"]["cu"],
        "EC7_TY3", yak["TY3"]["kaynak"], TS_EN, False, 1.0, None,
    )

    qo = g.get("qo_kPa")
    tanim = (g.get("basinc_tanimi") or "brut").strip().lower()
    if qo is not None:
        sinir = qtnet_esas if tanim in {"net"} else qt_esas
        sonuclar.append(Sonuc(
            "Taşıma gücü", "qo_tbdy",
            "Taban basıncı, tasarım taşıma direncine karşı",
            float(qo), "kPa",
            "qo ≤ qt  (TBDY Denk. 16.6). qt = qk / 1,4",
            KAYNAK_TASARIM, YONETMELIK, esas=True,
            ara={"qt_kPa": sinir, "tanim": tanim},
            varsayimlar=varsayim + [
                "Net tanım seçildiyse qt,net = (qk − σv0) / 1,4 ile kıyaslanır.",
                "qo tasarım etkisi olarak alınır; TBDY Bölüm 4 yük birleşimi yeniden kurulmaz.",
            ],
            sinir=sinir, sinir_yon="max",
            sinir_ad="TBDY 16.8: qo ≤ qt (Tablo 16.2, γRv=1,4)",
        ))

    # Literatür karşılaştırmaları (derinlik katsayılı)
    phi_t, c_t = phi, c
    if yerel:
        phi_t = math.degrees(math.atan((2.0 / 3.0) * math.tan(rad(phi)))) if phi > 0 else 0.0
        c_t = (2.0 / 3.0) * c
        varsayim.append("Terzaghi yerel kayma: c′=2c/3, φ′=arctan(2/3 tanφ).")

    def literatur(ad, kod, nc, nq, ng, k, kaynak, formul):
        qult = _qult(
            c_t, nc, k["sc"], k["dc"], k["ic"], se, nq, k["sq"], k["dq"], k["iq"],
            g_ng, b_eff, ng, k["sg"], k["dg"], k["ig"],
        )
        rapor = rapor_qult if yontem == kod else None
        sonuclar.append(Sonuc(
            "Taşıma gücü", f"qult_{kod}", f"qult — {ad} (karşılaştırma)",
            qult, "kPa", formul, kaynak, LITERATUR, esas=False,
            ara={"Nc": nc, "Nq": nq, "Ng": ng, **k, "q_efektif_kPa": se, "gamma_Ng": g_ng},
            varsayimlar=["Bu kalem yönetmelik esas kontrolü değildir."] + varsayim,
            rapor=rapor,
            not_="Rapor bu yöntemi beyan ettiyse aritmetik kontrol yapılır.",
        ))
        return qult

    # Meyerhof
    nc, nq, _ = prandtl(phi)
    mk = meyerhof_katsayi(phi, b_eff, l_eff, Df, alpha if H_ec <= 0 else 0.0)
    if H_ec > 0 and V_ec > 0 and alpha <= 0:
        alpha_m = math.degrees(math.atan(H_ec / V_ec))
        mk = meyerhof_katsayi(phi, b_eff, l_eff, Df, alpha_m)
    q_mey = literatur(
        "Meyerhof 1963", "meyerhof", nc, nq, meyerhof_ng(phi, nq), mk,
        "Literatür karşılaştırması: Meyerhof (1963). TBDY esas kontrolü değildir. "
        "Derinlik katsayısında Df/B≤1 sınırı kullanılmıştır.",
        "qult = c Nc sc dc ic + q Nq sq dq iq + 0,5 γ B Nγ sγ dγ iγ",
    )
    hk = hansen_katsayi(phi, b_eff, l_eff, Df, H_ec, V_ec, alan, c)
    literatur(
        "Hansen 1970", "hansen", nc, nq, hansen_ng(phi, nq), hk,
        "Literatür karşılaştırması: Hansen (1970). TBDY esas kontrolü değildir.",
        "qult = c Nc sc dc ic + q Nq sq dq iq + 0,5 γ B Nγ sγ dγ iγ ; Nγ=1,5(Nq−1)tanφ′",
    )
    vk = vesic_katsayi(phi, b_eff, l_eff, Df, H_ec, V_ec, alan, c, theta)
    literatur(
        "Vesic 1973", "vesic", nc, nq, vesic_ng(phi, nq), vk,
        "Literatür karşılaştırması: Vesic (1973), Nγ=2(Nq+1)tanφ′. "
        "TBDY/EC7 Nγ=2(Nq−1)tanφ′ kullanır; ikisi karıştırılmamalıdır.",
        "qult = c Nc sc dc ic + q Nq sq dq iq + 0,5 γ B Nγ sγ dγ iγ",
    )

    nc_t, nq_t = terzaghi_nq_kapali(phi_t)
    ng_t = terzaghi_ng_kumbhojkar(phi_t, nq_t)
    sc_t, sg_t = terzaghi_sekil(sekil if sekil != "dikdortgen" else "", b_eff, l_eff)
    if sekil in {"dikdortgen", "serit", "şerit"} or sekil not in {"kare", "daire"}:
        sc_t, sg_t = terzaghi_sekil("serit" if serit else "dikdortgen", b_eff, l_eff)
    kt = dict(sc=sc_t, sq=1, sg=sg_t, dc=1, dq=1, dg=1, ic=1, iq=1, ig=1)
    literatur(
        "Terzaghi (Kumbhojkar Nγ)", "terzaghi", nc_t, nq_t, ng_t, kt,
        "Literatür karşılaştırması: Terzaghi (1943). Nγ için Kumbhojkar (1993) yaklaşımı. "
        "Eğiklik ve derinlik katsayısı yoktur.",
        "qult = c Nc sc + γ Df Nq + 0,5 γ B Nγ sγ",
    )
    nc_tb, nq_tb, ng_tb = terzaghi_tablo(phi_t)
    literatur(
        "Terzaghi tablo", "terzaghi_tablo", nc_tb, nq_tb, ng_tb, kt,
        "Literatür karşılaştırması: Terzaghi genel kayma tablosu (Das). "
        "Dereceler arasında doğrusal ara değer.",
        "qult = c Nc sc + q Nq + 0,5 γ B Nγ sγ",
    )

    # İç tutarlılık: rapor qult, FS, qa
    fs = g.get("FS")
    qa = g.get("rapor_qa_kPa")
    if rapor_qult and fs and qa:
        surcharge = se
        aday = {
            "brut_bolu_FS": rapor_qult / fs,
            "net_bolu_FS": (rapor_qult - surcharge) / fs,
            "net_bolu_FS_arti_ortu": (rapor_qult - surcharge) / fs + surcharge,
        }
        en_yakin = min(aday, key=lambda k: abs(aday[k] - qa))
        sonuclar.append(Sonuc(
            "Taşıma gücü", "qa_tutarlilik",
            f"Rapor qa ile qult/FS tutarlılığı (en yakın tanım: {en_yakin})",
            aday[en_yakin], "kPa",
            "qa ?= qult/FS  veya  (qult−σ′v0)/FS  veya  (qult−σ′v0)/FS+σ′v0",
            "Rapor iç tutarlılığı. TBDY γRv=1,4 ile izin verilebilir gerilme FS değeri aynı şey değildir.",
            TUTARLILIK, esas=False, ara=aday, rapor=qa,
            varsayimlar=["Üç tanım denenir; en yakını raporla kıyaslanır."],
        ))

    if fs and yontem in {"tbdy", "tbdy_ec7", "ec7"} and abs(fs - 1.4) > 0.05:
        sonuclar.append(Sonuc(
            "Taşıma gücü", "fs_gammar_uyari",
            "Beyan edilen FS ile TBDY γRv",
            float(fs), "—",
            "TBDY Tablo 16.2 γRv=1,4 karakteristik dirence uygulanır; klasik FS=3 yerine geçmez.",
            KAYNAK_TASARIM, YONETMELIK, esas=False,
            rapor=1.4,
            not_="Klasik emniyet gerilmesi (çoğu raporda FS=3) ile TBDY dayanım katsayısı farklı güvenlik çerçeveleridir.",
        ))

    # Meyerhof daha yüksek direnç veriyorsa ve qo esas modeli aşıyorsa açıklama kalemi govde içinde üretilir
    if qo is not None and qt_esas < float(qo) <= (q_mey / 1.4):
        sonuclar.append(Sonuc(
            "Taşıma gücü", "derinlik_katsayisi_araligi",
            "qo, derinlik katsayısız qt ile Meyerhof qt arasında",
            float(qo), "kPa",
            "Esas qt derinlik katsayısızdır; Meyerhof derinlik katsayılı qt daha yüksektir.",
            KAYNAK_SEKIL, YONETMELIK, esas=False,
            ara={"qt_esas": qt_esas, "qt_meyerhof": q_mey / 1.4},
            not_=(
                "TBDY 16.8.3.2 derinlik katsayısına izin verir fakat denklem vermez; "
                "Ek D'de de yoktur. Esas kontrol muhafazakâr olan katsayısız modeli kullanır."
            ),
        ))

    # Yatay kayma
    if g.get("Vth_kN") is not None or g.get("Ptv_kN") is not None:
        sonuclar.extend(_kayma(g, drenajsiz, cu, c, phi, alan))

    if g.get("Nk_kN") is not None and g.get("SDS") is not None:
        sonuclar.extend(_bag_kirisi(g))

    if g.get("Qks_kN") is not None or g.get("Qku_kN") is not None or g.get("Qktv_kN") is not None:
        sonuclar.extend(_kazik(g))

    return sonuclar


def _kayma(g, drenajsiz, cu, c, phi, alan_temel) -> list[Sonuc]:
    """TBDY 16.8.4. alan_temel efektif alan olabilir; kaymada tam taban alanı istenir."""
    B = float(g["B_m"])
    L = g.get("L_m") or B
    if (g.get("sekil") or "") in {"serit", "şerit"}:
        A = B * 1.0
    else:
        A = B * float(L)
    gamma_rh = 1.1
    gamma_rp = 1.4
    Vth = g.get("Vth_kN")
    Ptv = g.get("Ptv_kN")
    tan_delta = g.get("tan_delta")
    yuzey = (g.get("surtunme_yuzeyi") or "yerinde_dokme").lower()
    sinirlar = {
        "yerinde_dokme": 0.6,
        "onuretim": 0.4,
        "onuretimli": 0.4,
        "beton_beton": 0.5,
        "kaya": 0.5,
    }
    tavan = None
    for anahtar, deger in sinirlar.items():
        if anahtar in yuzey:
            tavan = deger
            break
    varsay = [
        "TBDY Tablo 16.3 tavanı, saha deneyi ile daha yüksek bir δ kanıtlanmadıkça uygulanır."
    ]
    if tan_delta is None and phi > 0 and not drenajsiz:
        tan_delta = math.tan(rad(phi))
        varsay.append("tan δ verilmedi; drenajlı durumda tanφ kullanıldı, sonra Tablo 16.3 tavanı uygulandı.")
    if tavan is not None and tan_delta is not None and tan_delta > tavan:
        varsay.append(f"tan δ {tan_delta:.3f} iken Tablo 16.3 tavanı {tavan:.2f} uygulandı.")
        tan_delta = tavan
    if drenajsiz or (g.get("yass_deprem_surtunme") and cu):
        # 16.8.4.6 su altı depremde drenajsız
        Rth = A * cu / gamma_rh
        formul = "Rth = Ac cu / γRh , γRh=1,1 (TBDY Denk. 16.11, Tablo 16.2)"
        kaynak_ek = " Su altı deprem sürtünmesi 16.8.4.6 ile drenajsızdır." if g.get("yass_deprem_surtunme") else ""
    else:
        if Ptv is None or tan_delta is None:
            return [Sonuc(
                "Taşıma gücü", "kayma_eksik", "Yatay kayma için veri eksik",
                None, "kN", "TBDY Denk. (16.10)",
                "TBDY 2018 Madde 16.8.4", YONETMELIK, esas=True,
                not_="Drenajlı kayma için Ptv ve tan δ (veya φ) gerekir.",
            )]
        Rth = Ptv * tan_delta / gamma_rh
        formul = "Rth = Ptv tanδ / γRh , γRh=1,1 (TBDY Denk. 16.10)"
        kaynak_ek = ""
    Rpk = float(g.get("Rpk_kN") or 0.0)
    Rpt = Rpk / gamma_rp
    kapasite = Rth + 0.3 * Rpt
    out = [Sonuc(
        "Taşıma gücü", "kayma_kapasite",
        "Kayma tasarım direnci Rth + 0,3 Rpt",
        kapasite, "kN", formul + " ; Vth ≤ Rth + 0,3 Rpt (Denk. 16.9, pasif katkısı 16.7.3.3)",
        "TBDY 2018 Madde 16.8.4, Tablo 16.2 (γRh=1,1, γRp=1,4), Tablo 16.3, Madde 16.7.3.3."
        + kaynak_ek,
        YONETMELIK, esas=True,
        ara={"Rth": Rth, "Rpt": Rpt, "tan_delta": tan_delta, "A_m2": A},
        varsayimlar=varsay,
        rapor=g.get("rapor_kayma_kN"),
        sinir=float(Vth) if Vth is not None else None,
        sinir_yon="min",
        sinir_ad="TBDY Denk. (16.9): Rth+0,3 Rpt ≥ Vth",
    )]
    return out


def _bag_kirisi(g) -> list[Sonuc]:
    nk = float(g["Nk_kN"])
    sds = float(g["SDS"])
    sinif = (g.get("zemin_sinifi") or "").upper()
    nb = 0.10 * sds * nk
    out = [Sonuc(
        "Taşıma gücü", "bag_kirisi_Nb",
        "Bağ kirişi tasarım eksenel kuvveti Nb",
        nb, "kN", "Nb = 0,10 SDS Nk",
        "TBDY 2018 Denk. (16.13), Madde 16.8.5.3",
        YONETMELIK, esas=True, rapor=g.get("rapor_Nb_kN"),
        ara={"Nk": nk, "SDS": sds},
    )]
    if sinif == "ZA":
        out.append(Sonuc(
            "Taşıma gücü", "bag_kirisi_ZA",
            "ZA zemininde bağ kirişi",
            "yapılmayabilir", "—",
            "Tablo 16.1 ZA ise bağ kirişi yapılmayabilir (16.8.5.1).",
            "TBDY 2018 Madde 16.8.5.1", YONETMELIK, esas=False,
        ))
    else:
        boy = g.get("bag_kirisi_mm")
        rho = g.get("bag_kirisi_donati_orani")
        if boy is not None:
            out.append(Sonuc(
                "Taşıma gücü", "bag_kirisi_boyut",
                "Bağ kirişi en küçük boyutu",
                float(boy), "mm", "En küçük boyut 300 mm (16.8.5.4)",
                "TBDY 2018 Madde 16.8.5.4", YONETMELIK, esas=True,
                sinir=300.0, sinir_yon="min",
                sinir_ad="TBDY 16.8.5.4: bağ kirişi ≥ 300 mm",
            ))
        if rho is not None:
            out.append(Sonuc(
                "Taşıma gücü", "bag_kirisi_donati",
                "Bağ kirişi boyuna donatı oranı",
                float(rho), "—", "Donatı oranı ≥ %0,5 (0,005)",
                "TBDY 2018 Madde 16.8.5.4", YONETMELIK, esas=True,
                sinir=0.005, sinir_yon="min",
                sinir_ad="TBDY 16.8.5.4: donatı oranı ≥ 0,005",
            ))
    return out


def _kazik(g) -> list[Sonuc]:
    deney = bool(g.get("kazik_yukleme_deneyi"))
    # Tablo 16.4
    if deney:
        g_sb, g_sc, g_u, g_t = 1.3, 1.4, 1.5, 1.4
    else:
        g_sb, g_sc, g_u, g_t = 1.5, 1.6, 2.0, None
    cekme = bool(g.get("kazik_cekme"))
    g_s = g_sc if cekme else g_sb
    Qks = g.get("Qks_kN")
    Qku = g.get("Qku_kN")
    Qktv = g.get("Qktv_kN")
    if Qks is not None and Qku is not None and not cekme:
        Qtv = Qks / g_sb + Qku / g_u
        formul = "Qtv = Qks/γRsb + Qku/γRu (Denk. 16.15a)"
    elif Qktv is not None and g_t:
        Qtv = Qktv / g_t
        formul = "Qtv = Qktv/γRt (Denk. 16.15b, yalnızca yükleme deneyi varsa)"
    else:
        return [Sonuc(
            "Kazık", "kazik_eksik", "Kazık tasarım direnci için veri eksik",
            None, "kN", "TBDY Denk. (16.15)",
            "TBDY 2018 Tablo 16.4", YONETMELIK,
            not_="Deney yokken toplam direnç tek katsayıya bölünemez (γRt tabloda yalnızca deney varsa).",
        )]
    return [Sonuc(
        "Kazık", "kazik_Qtv",
        "Kazık düşey tasarım direnci",
        Qtv, "kN", formul,
        "TBDY 2018 Tablo 16.4 ve Denk. (16.14)–(16.15). "
        "Birim çevre sürtünmesi ve uç direnci bu programda hesaplanmaz; karakteristik değerler girilir.",
        YONETMELIK, esas=True,
        ara={"gamma_Rsb": g_sb, "gamma_Ru": g_u, "gamma_Rt": g_t, "deney": deney},
        rapor=g.get("rapor_Qtv_kN"),
        sinir=float(g["Ptv_kazik_kN"]) if g.get("Ptv_kazik_kN") is not None else None,
        sinir_yon="min",
        sinir_ad="TBDY Denk. (16.14): Qtv ≥ Ptv",
        varsayimlar=[
            "16.9.2.2: deney katsayıları, her bina altında en az 1 ve kazıkların en az %1'inde deney varsa geçerlidir. Program bu koşulu yerinde doğrulayamaz.",
        ],
    )]
