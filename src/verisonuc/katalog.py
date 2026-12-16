"""Deney türleri, sütun adları ve fiziksel aralıklar.

Sayfa sınıfı form başlığından, sütun alanı tablo başlığından gelir.
İkisi ayrıdır: bir sıvılaşma sayfası SPT-N sütunu da taşıyabilir.
"""

from __future__ import annotations

import re

from verisonuc.birimler import yumusat

# kod, penceredeki ad, Excel sayfa adı (≤31 karakter)
DENEYLER = [
    ("sondaj_liste", "Sondajlar", "Sondajlar"),
    ("zemin", "Zemin tanımı", "Tabakalar"),
    ("spt", "SPT", "SPT"),
    ("su", "Su muhtevası", "Su muhtevası"),
    ("birim_hacim", "Birim hacim ağırlık", "Birim hacim"),
    ("ozgul", "Özgül ağırlık", "Özgül ağırlık"),
    ("elek", "Elek analizi", "Elek analizi"),
    ("hidrometre", "Hidrometre", "Hidrometre"),
    ("atterberg", "Atterberg", "Atterberg"),
    ("sinif", "Sınıflandırma", "Sınıflandırma"),
    ("serbest", "Serbest basınç", "Serbest basınç"),
    ("uc_eksenli", "Üç eksenli", "Üç eksenli"),
    ("kesme", "Kesme kutusu", "Kesme kutusu"),
    ("konsolidasyon", "Konsolidasyon", "Konsolidasyon"),
    ("sisme", "Şişme", "Şişme"),
    ("permeabilite", "Permeabilite", "Permeabilite"),
    ("kaya", "Kaya", "Kaya"),
    ("jeofizik", "Jeofizik", "Jeofizik"),
    ("kimyasal", "Kimyasal", "Kimyasal"),
    ("cpt", "CPT", "CPT"),
    ("presiyometre", "Presiyometre", "Presiyometre"),
]

DENEY_AD = {k: ad for k, ad, _s in DENEYLER}
DENEY_SAYFA = {k: sayfa for k, _ad, sayfa in DENEYLER}

# Sayfa sınıfı. Puan, başlık cümlesi. Yüksek puan kazanır.
SAYFA_SINIF = [
    ("su", "Su muhtevası", 12, ("su muhtevasi tayini", "su muhtevasi", "muhtevasi tayini", "muhtevasi rapor", "muhtevasi", "water content")),
    ("elek", "Elek analizi", 10, ("dane boyu dagilim", "dane capi dagilim", "elek analizi", "tane boyu dagilim", "grain size")),
    ("hidrometre", "Hidrometre", 8, ("hidrometre", "hidrometrik analiz")),
    ("atterberg", "Atterberg", 10, ("kivam limit", "atterberg", "likit limit", "plastik limit")),
    ("birim_hacim", "Birim hacim ağırlık", 8, ("birim hacim agirlik", "dogal birim hacim")),
    ("ozgul", "Özgül ağırlık", 8, ("ozgul agirlik", "specific gravity")),
    ("serbest", "Serbest basınç", 10, ("serbest basinc", "unconfined compression")),
    ("uc_eksenli", "Üç eksenli", 10, ("uc eksenli", "triaxial")),
    ("kesme", "Kesme kutusu", 10, ("kesme kutusu", "direkt kesme", "direct shear")),
    ("konsolidasyon", "Konsolidasyon", 10, ("konsolidasyon", "odometre", "odemetre")),
    ("sisme", "Şişme", 8, ("sisme basinc", "sisme yuzde", "sisme potansiyel")),
    ("permeabilite", "Permeabilite", 8, ("permeabilite", "gecirgenlik katsayi")),
    ("kaya", "Kaya", 8, ("nokta yuk", "point load", "tek eksenli basinc", "kaya mekanik")),
    ("sondaj_log", "Sondaj logu", 9, ("sondaj log", "kuyu logu", "log of boring")),
    ("spt", "SPT", 9, ("standart penetrasyon", "spt deney", "spt-n", "spt n")),
    ("sivilsma", "Sıvılaşma tablosu", 8, ("sivilasma analiz", "sivi lasma")),
    ("presiyometre", "Presiyometre", 10, ("presiyometre", "pressiyometre")),
    ("cpt", "CPT", 8, ("koni penetrasyon", "cpt deney")),
    ("jeofizik", "Jeofizik", 8, ("masw", "remi", "sismik kirilma", "elektrik ozdirenc", "vs30", "jeofizik")),
    ("kimyasal", "Kimyasal", 8, ("kimyasal analiz", "sulfat", "klorur")),
    ("kroki", "Aplikasyon / kroki", 11, ("aplikasyon kroki", "aplikasyon krokisi", "vaziyet plani")),
    ("sondaj_liste", "Sondaj listesi", 6, ("sondaj ozet", "kuyu bilgileri", "sondaj listesi")),
]

# Sütun alanı → (etiket, birim, deney veya None=meta). Deney None ise satırın
# diğer alanları deney türünü belirler; c ve phi sayfa sınıfına bakılır.
ALANLAR = {
    "sondaj": ("Sondaj no", "", None),
    "derinlik": ("Derinlik", "m", None),
    "numune": ("Numune", "", None),
    "ornek_tipi": ("Örnek tipi", "", None),
    "deney_turu": ("Deney türü", "", None),
    "yontem": ("Yöntem", "", None),
    "ortam": ("Ortam", "", None),
    "koord_y": ("Koordinat Y", "m", "sondaj_liste"),
    "koord_x": ("Koordinat X", "m", "sondaj_liste"),
    "kot": ("Kot", "m", "sondaj_liste"),
    "yass": ("YASS", "m", "sondaj_liste"),
    "tanim": ("Zemin tanımı", "", "zemin"),
    "n15_1": ("0–15 cm", "darbe", "spt"),
    "n15_2": ("15–30 cm", "darbe", "spt"),
    "n15_3": ("30–45 cm", "darbe", "spt"),
    "n": ("SPT N", "darbe", "spt"),
    "n60": ("N60", "darbe", "spt"),
    "n160": ("N1,60", "darbe", "spt"),
    "ret": ("Ret", "", "spt"),
    "ret_darbe": ("Ret darbe", "darbe", "spt"),
    "ret_cm": ("Ret ilerleme", "cm", "spt"),
    "n_esdeger": ("Eşdeğer N (türetilmiş)", "darbe", "spt"),
    "n60_tur": ("N60 (türetilmiş)", "darbe", "spt"),
    "n160_tur": ("(N1)60 (türetilmiş)", "darbe", "spt"),
    "w": ("Su muhtevası", "%", "su"),
    "kap_no": ("Kap no", "", "su"),
    "kap_g": ("Kap ağırlığı", "g", "su"),
    "kap_yas": ("Kap+yaş", "g", "su"),
    "kap_kuru": ("Kap+kuru", "g", "su"),
    "gamma_n": ("Doğal birim hacim ağırlık", "kN/m³", "birim_hacim"),
    "gamma_d": ("Kuru birim hacim ağırlık", "kN/m³", "birim_hacim"),
    "gs": ("Özgül ağırlık Gs", "", "ozgul"),
    "cakil": ("Çakıl", "%", "elek"),
    "kum": ("Kum", "%", "elek"),
    "ince": ("İnce dane", "%", "elek"),
    "d10": ("D10", "mm", "elek"),
    "d30": ("D30", "mm", "elek"),
    "d60": ("D60", "mm", "elek"),
    "cu_dane": ("Cu (dane)", "", "elek"),
    "cc_dane": ("Cc (dane)", "", "elek"),
    "silt": ("Silt", "%", "hidrometre"),
    "kil": ("Kil", "%", "hidrometre"),
    "ll": ("LL", "%", "atterberg"),
    "pl": ("PL", "%", "atterberg"),
    "pi": ("PI", "%", "atterberg"),
    "uscs": ("USCS / TS 1500", "", "sinif"),
    "qu": ("qu", "kPa", "serbest"),
    "cu": ("cu", "kPa", "uc_eksenli"),
    "c": ("c", "kPa", None),
    "phi": ("φ", "°", None),
    "c_rez": ("c rezidüel", "kPa", "kesme"),
    "phi_rez": ("φ rezidüel", "°", "kesme"),
    "cc": ("Cc", "", "konsolidasyon"),
    "cr": ("Cr", "", "konsolidasyon"),
    "e0": ("e0", "", "konsolidasyon"),
    "sigma_p": ("σ′p", "kPa", "konsolidasyon"),
    "mv": ("mv", "m²/kN", "konsolidasyon"),
    "sisme_basinc": ("Şişme basıncı", "kPa", "sisme"),
    "sisme_yuzde": ("Şişme yüzdesi", "%", "sisme"),
    "k": ("k", "cm/s", "permeabilite"),
    "ucs": ("Tek eksenli basınç", "MPa", "kaya"),
    "is50": ("Is(50)", "MPa", "kaya"),
    "rqd": ("RQD", "%", "kaya"),
    "tcr": ("TCR", "%", "kaya"),
    "scr": ("SCR", "%", "kaya"),
    "ayrisma": ("Ayrışma", "", "kaya"),
    "vs": ("Vs", "m/s", "jeofizik"),
    "vp": ("Vp", "m/s", "jeofizik"),
    "vs30": ("Vs30", "m/s", "jeofizik"),
    "ozdirenc": ("Özdirenç", "ohm.m", "jeofizik"),
    "f0": ("f0", "Hz", "jeofizik"),
    "t0": ("T0", "s", "jeofizik"),
    "hv": ("H/V", "", "jeofizik"),
    "grafik": ("Grafik", "", "jeofizik"),
    "zemin_sinifi": ("Yerel zemin sınıfı", "", "jeofizik"),
    "hat": ("Hat", "", "jeofizik"),
    "so4": ("SO4", "", "kimyasal"),
    "cl": ("Cl", "", "kimyasal"),
    "ph": ("pH", "", "kimyasal"),
    "qc": ("qc", "MPa", "cpt"),
    "fs_cpt": ("fs", "kPa", "cpt"),
    "rf": ("Rf", "%", "cpt"),
    "plimit": ("Limit basınç", "kPa", "presiyometre"),
    "plnet": ("Net limit basınç", "kPa", "presiyometre"),
    "emodul": ("Elastisite modülü", "kPa", "presiyometre"),
}

ETIKET = {k: v[0] for k, v in ALANLAR.items()}
BIRIM = {k: v[1] for k, v in ALANLAR.items()}
METIN_ALAN = {"sondaj", "numune", "ornek_tipi", "deney_turu", "yontem", "ortam", "tanim", "uscs", "ayrisma", "yass_not"}

# Uzun kalıplar önce denenir (uzunluk sırası çalışma anında).
_KALIP = [
    ("n160", ("n1,60", "n1.60", "n160", "(n1)60", "n 1,60")),
    ("n60", ("n60", "n(60)", "n 60")),
    ("n15_1", ("0-15", "0–15")),
    ("n15_2", ("15-30", "15–30")),
    ("n15_3", ("30-45", "30–45")),
    ("kap_yas", ("kap+yas", "kap + yas", "kapyas", "yas numune", "yas agirlik")),
    ("kap_kuru", ("kap+kuru", "kap + kuru", "kapkuru", "kuru numune", "kuru agirlik")),
    ("kap_g", ("kap agirligi", "kap ag", "dara")),
    ("kap_no", ("kap no", "kapno")),
    ("w", ("su muhtevasi", "su icerigi", "water content", "muhtevasi", "muhteva", "w (%)", "w(%)")),
    ("gamma_d", ("kuru birim hacim", "gamma d", "yd")),
    ("gamma_n", ("dogal birim hacim", "birim hacim agirlik", "birim hacim", "gamma n", "yn")),
    ("gs", ("ozgul agirlik", "specific gravity")),
    ("cakil", ("cakil miktar", "cakil")),
    ("kum", ("kum miktar", "kum")),
    ("ince", ("ince dane", "ince(kil", "ince kil", "no.200", "no 200", "ince miktar", "silt+kil")),
    ("silt", ("silt miktar", "silt")),
    ("kil", ("kil miktar", "kil")),
    ("ll", ("likit limit",)),
    ("pl", ("plastik limit",)),
    ("pi", ("plastisite indis", "plastisite indeks")),
    ("uscs", ("uscs", "ts 1500", "zemin sinifi", "sinif")),
    ("qu", ("serbest basinc",)),
    ("cu", ("drenajsiz kohezyon", "cu (kpa)", "cu(kpa)")),
    ("c_rez", ("c reziduel", "c rezidüel", "kohezyon rez")),
    ("phi_rez", ("phi reziduel", "phi rez", "sur tunme rez")),
    ("sigma_p", ("on konsolidasyon", "sigma p", "sigmap", "onge", "sigma'p")),
    ("sisme_basinc", ("sisme basinc",)),
    ("sisme_yuzde", ("sisme yuzde", "sisme %")),
    ("plnet", ("net limit basinc", "net limit")),
    ("plimit", ("limit basinc",)),
    ("emodul", ("elastisite modul", "elastiste modul", "elastisite modulu", "ep (kg", "ep kg")),
    ("is50", ("is(50)", "is50", "nokta yuk")),
    ("ucs", ("tek eksenli", "ucs")),
    ("ozdirenc", ("ozdirenc", "ohm")),
    ("vs30", ("vs30", "vs 30")),
    ("koord_y", ("koordinat y", "y (m)", "northing")),
    ("koord_x", ("koordinat x", "x (m)", "easting")),
    ("ornek_tipi", ("ornek tipi", "ornek turu", "spt/ud", "spt ud")),
    ("deney_turu", ("deney turu", "deney tipi")),
    ("ayrisma", ("ayrisma", "bozunma")),
    ("tanim", ("zemin tanim", "tanim", "litoloji", "zemin cinsi")),
    ("numune", ("numune no", "ornek no", "numune")),
    ("derinlik", ("derinlik", "depth")),
    ("sondaj", ("sondaj no", "sondaj kuyusu", "kuyu no", "sondaj")),
    ("yontem", ("yontem",)),
    ("ortam", ("ortam",)),
    ("yass", ("y.a.s.s", "yass", "yeralti su")),
    ("kot", ("kuyu kotu", "kot")),
    ("so4", ("so4", "sulfat", "sulphate")),
    ("cl", ("klorur", "klorür", "klor")),
    ("k", ("permeabilite", "gecirgenlik")),
    ("rf", ("rf (%)", "rf%", "sur tunme orani")),
    ("qc", ("qc",)),
    ("fs_cpt", ("fs (kpa)", "fs(kpa)", "yan surtunme")),
    ("rqd", ("rqd",)),
    ("tcr", ("tcr",)),
    ("scr", ("scr",)),
    ("vp", ("vp",)),
    ("vs", ("vs",)),
    ("mv", ("mv",)),
    ("e0", ("e0", "bosluk orani")),
    ("cc", ("cc",)),
    ("cr", ("cr",)),
    ("d10", ("d10",)),
    ("d30", ("d30",)),
    ("d60", ("d60",)),
    ("phi", ("sur tunme", "phi", "ic sel")),
    ("c", ("kohezyon",)),
]

_KISA = {
    "n160": "n160",
    "n60": "n60",
    "ll": "ll",
    "pl": "pl",
    "pi": "pi",
    "qu": "qu",
    "cu": "cu",
    "gs": "gs",
    "rqd": "rqd",
    "tcr": "tcr",
    "scr": "scr",
    "e0": "e0",
    "mv": "mv",
    "cc": "cc",
    "cr": "cr",
    "qc": "qc",
    "rf": "rf",
    "ph": "ph",
    "cl": "cl",
    "n": "n",
    "w": "w",
    "c": "c",
    "k": "k",
    "vs": "vs",
    "vp": "vp",
    "phi": "phi",
}


def _hazir_baslik(baslik: str) -> str:
    b = yumusat(baslik).replace("'", "")
    b = re.sub(r"n\s*1\s*[,.]?\s*60", "n160", b)
    b = re.sub(r"n\s*\(\s*60\s*\)", "n60", b)
    b = re.sub(r"\bn\s+60\b", "n60", b)
    return b


def sutun_alani(baslik: str, sayfa_sinif: str = "") -> str | None:
    b = _hazir_baslik(baslik)
    if not b or b in {"-", "—"}:
        return None
    en_iyi = None
    en_uzun = 0
    tokenlar = set(re.findall(r"[a-z0-9+]+(?:-[a-z0-9+]+)*", b))
    for kod, kaliplar in _KALIP:
        for k in kaliplar:
            kk = yumusat(k).replace("'", "")
            if not kk or len(kk) < 2:
                continue
            sik = kk.replace(" ", "").replace("+", "")
            sb = b.replace(" ", "").replace("+", "")
            if len(sik) >= 6 and sik in sb:
                eslesti = True
            elif " " in kk or len(kk) >= 10:
                eslesti = kk in b
            else:
                eslesti = kk in tokenlar
            if eslesti and len(kk) > en_uzun:
                en_iyi = kod
                en_uzun = len(kk)
    if en_iyi:
        return _ayir_cu_cc(en_iyi, b, sayfa_sinif)
    tokenlar = set(re.findall(r"[a-z0-9]+", b))
    for tok, kod in _KISA.items():
        if tok in tokenlar and (len(tokenlar) <= 4 or tok == b):
            return _ayir_cu_cc(kod, b, sayfa_sinif)
    return None


def _ayir_cu_cc(kod: str, baslik: str, sayfa_sinif: str) -> str:
    if kod == "cu" and sayfa_sinif in {"elek", "hidrometre"} and "kpa" not in baslik:
        return "cu_dane"
    if kod == "cc" and sayfa_sinif in {"elek", "hidrometre"}:
        return "cc_dane"
    if kod == "cc" and "egrilik" in baslik:
        return "cc_dane"
    if kod == "k" and sayfa_sinif not in {"permeabilite", ""} and "permeabilite" not in baslik and "gecirgenlik" not in baslik:
        if sayfa_sinif not in {"permeabilite"}:
            # tek harf k, permeabilite değilse yutma
            if baslik.strip() not in {"k", "k (cm/s)", "k(cm/s)"} and "cm/s" not in baslik:
                return kod if sayfa_sinif == "permeabilite" else kod
    return kod


# Aralık dışı değer şüpheli sayılır. Birim, dönüşümden sonraki birimdir.
ARALIK = {
    "n": (0, 100),
    "n60": (0, 120),
    "n160": (0, 120),
    "w": (0, 80),
    "kap_g": (15, 250),
    "kap_yas": (30, 600),
    "kap_kuru": (20, 550),
    "ll": (5, 150),
    "pl": (0, 80),
    "pi": (0, 100),
    "gs": (2.40, 2.95),
    "gamma_n": (12, 26),
    "gamma_d": (10, 24),
    "phi": (0, 50),
    "phi_rez": (0, 45),
    "qu": (0, 5000),
    "c": (0, 500),
    "cu": (0, 500),
    "c_rez": (0, 300),
    "rqd": (0, 100),
    "tcr": (0, 100),
    "scr": (0, 100),
    "ph": (0, 14),
    "vs": (40, 2500),
    "vp": (80, 6000),
    "vs30": (40, 2000),
    "cakil": (0, 100),
    "kum": (0, 100),
    "ince": (0, 100),
    "silt": (0, 100),
    "kil": (0, 100),
    "cc": (0, 3),
    "cr": (0, 1),
    "e0": (0.1, 4),
    "ucs": (0, 400),
    "is50": (0, 30),
}

USCS_RE = re.compile(
    r"\b(CL-ML|GW-GM|GP-GM|GW-GC|SW-SM|SP-SM|SW-SC|SP-SC|CL|CH|ML|MH|OL|OH|PT|GW|GP|GM|GC|SW|SP|SM|SC|CI)\b",
    re.IGNORECASE,
)
