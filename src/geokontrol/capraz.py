"""Geoteknik rapor ile veri raporu çapraz kontrolü.

Ham ölçüler veri raporundan, tasarım kabulleri geoteknik rapordan gelir.
Veri raporu yoksa kontroller atlanır ve uyarı üretilir.
"""

from __future__ import annotations

from geokontrol.sonuc import DURUM_UYARI, LITERATUR, TUTARLILIK, YONETMELIK, Sonuc

KAYNAK = (
    "Zemin ve Temel Etüdü Uygulama Esasları Tebliği (RG 09.03.2019/30709): "
    "geoteknik rapor, veri raporundaki arazi ve laboratuvar verisine dayanır."
)
KAYNAK_PHI = (
    "φ′ için SPT korelasyonu Peck, Hanson ve Thornburn (1974): "
    "φ ≈ 27,1 + 0,3 N − 0,00054 N². TBDY bu korelasyonu zorunlu tutmaz; "
    "seçilen φ′ laboratuvar ve korelasyonun desteklediği aralığın üstündeyse uyarıdır."
)


def peck_phi(n: float) -> float:
    n = max(0.0, min(float(n), 50.0))
    return 27.1 + 0.3 * n - 0.00054 * n * n


def _yakin(a: float, b: float, tolerans_m: float = 0.4) -> bool:
    return abs(a - b) <= tolerans_m


def hesapla(veri: dict) -> list[Sonuc]:
    ham_spt = veri.get("veri_spt") or []
    ham_lab = veri.get("veri_lab") or []
    ham_vs = veri.get("veri_vs") or []
    ham_yass = veri.get("veri_yass") or []
    if not (ham_spt or ham_lab or ham_vs or ham_yass):
        return [Sonuc(
            "Çapraz kontrol", "veri_raporu_yok",
            "Veri raporu çapraz kontrolü",
            "atlandı", "—",
            "Geoteknik rapordaki SPT, Vs, laboratuvar ve YASS, veri raporundaki ham değerlerle karşılaştırılır.",
            KAYNAK,
            YONETMELIK, esas=False, durum=DURUM_UYARI,
            not_=(
                "Veri raporu verilmedi. Ham veri kontrolleri atlandı. "
                "Geoteknik raporun kendi tablolarıyla yapılan iç tutarlılık ayrıdır ve veri raporunun yerine geçmez."
            ),
        )]

    out: list[Sonuc] = []
    geo_spt = veri.get("spt") or []
    for i, ham in enumerate(ham_spt, start=1):
        if ham.get("N") is None or ham.get("derinlik_m") is None:
            continue
        aday = None
        for g in geo_spt:
            if g.get("N") is None or g.get("derinlik_m") is None:
                continue
            if ham.get("sondaj") and g.get("sondaj") and str(ham["sondaj"]) != str(g["sondaj"]):
                continue
            if _yakin(float(ham["derinlik_m"]), float(g["derinlik_m"])):
                aday = g
                break
        if aday is None:
            out.append(Sonuc(
                "Çapraz kontrol", f"spt_eslesme_{i}",
                f"Veri SPT N, {ham.get('sondaj') or ''} {ham['derinlik_m']} m",
                float(ham["N"]), "darbe",
                "Aynı sondaj ve derinlikte geoteknik rapor karşılığı",
                KAYNAK, YONETMELIK, esas=True,
                not_="Geoteknik raporda bu derinliğe yakın SPT satırı bulunamadı.",
                rapor="yok",
            ))
            continue
        out.append(Sonuc(
            "Çapraz kontrol", f"spt_N_{i}",
            f"SPT N, {ham.get('sondaj') or 'sondaj'} {ham['derinlik_m']} m",
            float(aday["N"]), "darbe",
            "N_geoteknik ?= N_veri",
            KAYNAK, YONETMELIK, esas=True, rapor=float(ham["N"]),
            not_="Derinlik eşlemesi ±0,40 m.",
        ))

    philer = [float(x["phi_derece"]) for x in ham_lab if x.get("phi_derece") is not None]
    culer = [float(x["cu_kPa"]) for x in ham_lab if x.get("cu_kPa") is not None]
    gammalar = [float(x["gamma_kN_m3"]) for x in ham_lab if x.get("gamma_kN_m3") is not None]
    temel = veri.get("temel") or {}
    if temel.get("phi_derece") is not None and philer:
        out.append(Sonuc(
            "Çapraz kontrol", "phi_lab",
            "Tasarım φ′, laboratuvar φ′ üst sınırı",
            float(temel["phi_derece"]), "derece",
            "φ′_tasarım ≤ max(φ′_lab) + 2°",
            KAYNAK, YONETMELIK, esas=True,
            sinir=max(philer) + 2.0, sinir_yon="max",
            sinir_ad=f"Laboratuvar φ′ en çok {max(philer):.1f}°; tasarım en fazla 2° yukarıda olabilir",
        ))
    nler = [float(x["N"]) for x in ham_spt if x.get("N") is not None]
    if temel.get("phi_derece") is not None and nler and float(temel["phi_derece"]) > 0:
        temsil = max(nler)
        ust = peck_phi(temsil) + 3.0
        out.append(Sonuc(
            "Çapraz kontrol", "phi_spt",
            "Tasarım φ′, SPT korelasyonunun üstü",
            float(temel["phi_derece"]), "derece",
            "φ′ ≤ Peck vd. (1974) + 3°",
            KAYNAK_PHI, LITERATUR, esas=False,
            sinir=ust, sinir_yon="max",
            sinir_ad=f"N={temsil:.0f} için Peck φ′≈{peck_phi(temsil):.1f}°; +3° pay",
            not_="Korelasyon ham N ile kuruldu. Enerji düzeltmesi veri raporunda yoksa sonuç göstergedir.",
        ))
    if temel.get("cu_kPa") is not None and culer:
        out.append(Sonuc(
            "Çapraz kontrol", "cu_lab",
            "Tasarım cu, laboratuvar/arazi aralığı",
            float(temel["cu_kPa"]), "kPa",
            "min(cu) ≤ cu_tasarım ≤ max(cu)",
            KAYNAK, YONETMELIK, esas=True,
            ara={"min": min(culer), "max": max(culer)},
            not_=(
                "Aralık dışıysa KALDI sayılır."
                if not (min(culer) - 1 <= float(temel["cu_kPa"]) <= max(culer) + 1)
                else "Tasarım cu, ölçülen aralığın içinde."
            ),
            rapor=float(temel["cu_kPa"]) if (min(culer) - 1 <= float(temel["cu_kPa"]) <= max(culer) + 1) else "aralik_disi",
        ))
        # The rapor trick above is messy if inside. Let me not use that.
    # Fix cu check properly below by replacing the last one if I appended a bad one.
    # I'll rebuild cu more cleanly: pop if I just added cu_lab and do it right.
    out = [s for s in out if s.kod != "cu_lab"]
    if temel.get("cu_kPa") is not None and culer:
        cu = float(temel["cu_kPa"])
        icerde = min(culer) - 1 <= cu <= max(culer) + 1
        out.append(Sonuc(
            "Çapraz kontrol", "cu_lab",
            "Tasarım cu ölçülen aralıkta mı",
            "evet" if icerde else "hayır", "—",
            f"{min(culer):.0f} ≤ cu ≤ {max(culer):.0f} kPa",
            KAYNAK, YONETMELIK, esas=True,
            rapor="evet",
            not_=f"Tasarım cu = {cu:.0f} kPa.",
        ))
    if temel.get("gamma_kN_m3") is not None and gammalar:
        out.append(Sonuc(
            "Çapraz kontrol", "gamma_lab",
            "Tasarım γ, laboratuvar γ ortancasına yakın mı",
            float(temel["gamma_kN_m3"]), "kN/m³",
            "γ_tasarım ?= ortanca(γ_lab)",
            KAYNAK, TUTARLILIK, esas=True,
            rapor=sorted(gammalar)[len(gammalar) // 2],
        ))

    proje = veri.get("proje") or {}
    yass_geo = proje.get("yass_m")
    yass_ham = [float(x["yass_m"]) for x in ham_yass if x.get("yass_m") is not None]
    if yass_geo is not None and yass_ham:
        alt, ust = min(yass_ham), max(yass_ham)
        yass_geo = float(yass_geo)
        if yass_geo < alt - 0.05:
            out.append(Sonuc(
                "Çapraz kontrol", "yass",
                "YASS, ölçülen en sığ seviyeden daha sığ",
                yass_geo, "m", "YASS_tasarım ≥ min(ölçülen)",
                KAYNAK, YONETMELIK, esas=True,
                sinir=alt, sinir_yon="min",
                sinir_ad=f"Veri raporu YASS aralığı {alt:.2f}–{ust:.2f} m",
            ))
        elif yass_geo > ust + 0.20:
            out.append(Sonuc(
                "Çapraz kontrol", "yass",
                "YASS, ölçülen en derinden daha derin",
                yass_geo, "m", "YASS_tasarım ≤ max(ölçülen)+0,20 m",
                KAYNAK, YONETMELIK, esas=True,
                sinir=ust + 0.20, sinir_yon="max",
                sinir_ad=f"Veri raporu YASS aralığı {alt:.2f}–{ust:.2f} m",
            ))
        else:
            out.append(Sonuc(
                "Çapraz kontrol", "yass",
                "YASS veri raporu aralığında",
                yass_geo, "m", "min ≤ YASS ≤ max",
                KAYNAK, YONETMELIK, esas=True, rapor=yass_geo,
                not_=f"Veri raporu aralığı {alt:.2f}–{ust:.2f} m.",
            ))

    if ham_vs and (veri.get("vs_profil") or veri.get("icinde", {}).get("vs30_sinif_icin")):
        # Tek profil varsa kalınlık ağırlıklı fark
        geo = veri.get("vs_profil") or []
        if geo and ham_vs:
            def ort_vs(kayitlar):
                pay = payda = 0.0
                for k in kayitlar:
                    h = k.get("kalinlik_m")
                    v = k.get("vs_m_s")
                    if h and v:
                        pay += float(h)
                        payda += float(h) / float(v)
                if payda <= 0:
                    return None
                return pay / payda
            g = ort_vs(geo)
            h = ort_vs(ham_vs)
            if g and h:
                out.append(Sonuc(
                    "Çapraz kontrol", "vs_profil",
                    "Vs profili harmonik ortalaması",
                    g, "m/s",
                    "Vs,geo ?= Vs,veri (aynı kalınlık tanımıyla)",
                    "TBDY Denk. (16.2) biçiminde karşılaştırma. Profiller aynı aralığı kapsamıyorsa sonuç yanıltıcı olabilir.",
                    YONETMELIK, esas=True, rapor=h,
                ))
    return out


def sentetik_veri() -> dict:
    """ORNEK / sentetik veri raporu. Gerçek saha ölçüsü değildir."""
    return {
        "veri_spt": [
            {"sondaj": "ORNEK-SK1", "derinlik_m": 6.0, "N": 18, "not": "ORNEK sentetik veri, gerçek ölçüm değildir"},
            {"sondaj": "ORNEK-SK1", "derinlik_m": 9.0, "N": 22, "not": "ORNEK sentetik"},
        ],
        "veri_lab": [
            {
                "sondaj": "ORNEK-SK1", "derinlik_m": 6.0,
                "gamma_kN_m3": 17.5, "c_kPa": 12, "phi_derece": 24,
                "w_yuzde": 28, "LL": 48, "PL": 24, "PI": 24, "FC": 40,
                "cu_kPa": 45, "Cc": 0.22,
            }
        ],
        "veri_vs": [
            {"derinlik_ust_m": 0, "kalinlik_m": 10, "vs_m_s": 180},
            {"derinlik_ust_m": 10, "kalinlik_m": 20, "vs_m_s": 320},
        ],
        "veri_yass": [{"sondaj": "ORNEK-SK1", "yass_m": 4.5}],
    }


def sentetik_geoteknik_kabulleri() -> dict:
    """Sentetik veri ile bilinçli olarak çelişen tasarım kabulleri."""
    return {
        "proje": {"yass_m": 2.0, "proje_adi": "ORNEK sentetik çapraz kontrol"},
        "temel": {"phi_derece": 40, "cu_kPa": 90, "gamma_kN_m3": 20, "B_m": None},
        "spt": [{"sondaj": "ORNEK-SK1", "derinlik_m": 6.2, "N": 11}],
        "vs_profil": [
            {"derinlik_ust_m": 0, "kalinlik_m": 10, "vs_m_s": 250},
            {"derinlik_ust_m": 10, "kalinlik_m": 20, "vs_m_s": 400},
        ],
        **sentetik_veri(),
    }
