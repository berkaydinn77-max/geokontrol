"""ZeminProfil3D veri sözleşmesi, sürüm 1.

Saha araştırması dört kayıttan kurulur:

- Sondaj: numara, koordinat, kot, derinlik, YASS
- Tabaka: sondaj, üst/alt derinlik, tanım, USCS sınıfı, isteğe bağlı birim
- Deney: sondaj, derinlik veya aralık, tür, parametreler, kaynak sayfa
- Jeofizik: hat veya nokta koordinatları ve derinlik–Vs / özdirenç profili

Koordinat: Türkiye'de Y doğu (easting), X kuzey (northing). Ayrıntı
``docs/zeminprofil3d-veri-sozlesmesi.md`` dosyasındadır.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

SOZLESME = "1"
ATANMAMIS = "Atanmamış"
# Kuyu boyu ve sahne ölçeği için üst sınır. Saha.maks_derinlik_m ile değiştirilebilir.
MAKS_DERINLIK_M = 150.0
# Koordinatı olmadığı için ızgaraya dizilen kuyuların etiketi.
YEREL_ETIKET = "Yerel (koordinat yok)"

YONTEMLER = ("dogrusal", "idw", "kriging")
ESLEMELER = ("birim", "sinif", "sira")


class VeriHatasi(Exception):
    """Kullanıcıya gösterilecek Türkçe veri hatası."""


@dataclass
class Sondaj:
    no: str
    y_dogu: float | None = None
    x_kuzey: float | None = None
    enlem: float | None = None
    boylam: float | None = None
    kot_m: float | None = None
    derinlik_m: float | None = None
    yass_m: float | None = None
    koordinat_sistemi: str = ""
    dilim: float | None = None
    cap_mm: float | None = None
    not_: str = ""
    supheli: bool = False
    supheli_alanlar: list[str] = field(default_factory=list)
    notlar: list[str] = field(default_factory=list)
    guven: dict[str, float] = field(default_factory=dict)
    # Sondaj sayfasındaki aday kuyu boyları. Log seçimi bunlardan yapılır.
    derinlik_adaylari: list[float] = field(default_factory=list)
    derinlik_log_m: float | None = None
    yass_haric: bool = False


@dataclass
class Tabaka:
    sondaj: str
    ust_m: float
    alt_m: float
    tanim: str = ""
    sinif: str = ""
    birim: str = ""
    renk: str = ""
    supheli: bool = False
    not_: str = ""
    cizilir: bool = True


@dataclass
class Deney:
    sondaj: str
    tur: str
    derinlik_m: float | None = None
    ust_m: float | None = None
    alt_m: float | None = None
    parametreler: dict[str, object] = field(default_factory=dict)
    sayfa: str = ""
    numune: str = ""
    supheli: bool = False
    supheli_alanlar: list[str] = field(default_factory=list)
    notlar: list[str] = field(default_factory=list)
    guven: dict[str, float] = field(default_factory=dict)
    cizilir: bool = True

    def orta_derinlik(self) -> float | None:
        if self.derinlik_m is not None:
            return float(self.derinlik_m)
        if self.ust_m is not None and self.alt_m is not None:
            return (float(self.ust_m) + float(self.alt_m)) / 2.0
        if self.ust_m is not None:
            return float(self.ust_m)
        if self.alt_m is not None:
            return float(self.alt_m)
        return None


@dataclass
class JeofizikNokta:
    hat: str
    sira: int = 0
    y_dogu: float | None = None
    x_kuzey: float | None = None
    enlem: float | None = None
    boylam: float | None = None
    kot_m: float | None = None


@dataclass
class JeofizikSeviye:
    hat: str
    ust_m: float
    alt_m: float
    istasyon_m: float | None = None
    vs_m_s: float | None = None
    vp_m_s: float | None = None
    ozdirenc_ohm_m: float | None = None
    supheli: bool = False
    supheli_alanlar: list[str] = field(default_factory=list)
    notlar: list[str] = field(default_factory=list)
    guven: dict[str, float] = field(default_factory=dict)
    cizilir: bool = True


@dataclass
class JeofizikEtiket:
    """Derinlik aralığı olmayan jeofizik değeri. Vs30 burada durur; katman olmaz."""

    hat: str
    alan: str
    deger: float
    supheli: bool = False
    guven: float | None = None
    not_: str = ""
    sayfa: str = ""


@dataclass
class JeofizikHat:
    ad: str
    yontem: str = ""
    noktalar: list[JeofizikNokta] = field(default_factory=list)
    seviyeler: list[JeofizikSeviye] = field(default_factory=list)
    etiketler: list[JeofizikEtiket] = field(default_factory=list)


@dataclass
class Saha:
    proje_adi: str = ""
    il: str = ""
    ilce: str = ""
    mahalle: str = ""
    pafta: str = ""
    ada: str = ""
    parsel: str = ""
    koordinat_sistemi: str = ""
    dilim: float | None = None
    not_: str = ""
    eksen: str = ""  # "" Y doğu; "y_kuzey" VeriSonuç Y sütunu kuzeydir
    maks_derinlik_m: float = MAKS_DERINLIK_M
    sondajlar: list[Sondaj] = field(default_factory=list)
    tabakalar: list[Tabaka] = field(default_factory=list)
    deneyler: list[Deney] = field(default_factory=list)
    jeofizik: list[JeofizikHat] = field(default_factory=list)
    uyarilar: list[str] = field(default_factory=list)
    kaynak: str = ""
    kaynak_turu: str = ""
    sondaj_sayfasi: str = ""
    sondaj_baslik_satiri: int = 1


@dataclass
class Secenek:
    """Penceredeki gösterim seçimleri. Enterpolasyonu değiştirenler yeniden hesap ister."""

    katmanlar: bool = True
    deneyler: frozenset[str] | None = None
    jeofizik: bool = True
    yass: bool = True
    yuzeyler: bool = True
    yontem: str = "idw"
    abarti: float = 3.0
    esleme: str = "birim"


@dataclass(frozen=True)
class DeneyTuru:
    kod: str
    ad: str
    kisa: str
    renk: str
    sembol: str


DENEY_TURLERI: tuple[DeneyTuru, ...] = (
    DeneyTuru("SPT", "SPT", "SPT", "#1F4E79", "D"),
    DeneyTuru("UD", "Örselenmemiş numune (UD)", "UD", "#A32020", "o"),
    DeneyTuru("SPT_NUMUNE", "SPT numunesi", "SPTn", "#3D5A80", "o"),
    DeneyTuru("KAROT", "Karot", "KR", "#6B4F3A", "s"),
    DeneyTuru("SU_MUHTEVASI", "Su muhtevası", "w", "#2E86AB", "v"),
    DeneyTuru("ELEK", "Elek analizi", "El", "#C47B00", "^"),
    DeneyTuru("ATTERBERG", "Atterberg limitleri", "At", "#6B3FA0", "P"),
    DeneyTuru("SERBEST_BASINC", "Serbest basınç", "qu", "#B00020", "X"),
    DeneyTuru("UU", "Üç eksenli UU", "UU", "#0B6E4F", "h"),
    DeneyTuru("CU", "Üç eksenli CU", "CU", "#157A45", "H"),
    DeneyTuru("CD", "Üç eksenli CD", "CD", "#3D8B6E", "8"),
    DeneyTuru("UC_EKSENLI", "Üç eksenli", "3E", "#0B6E4F", "h"),
    DeneyTuru("KESME_KUTUSU", "Kesme kutusu", "KK", "#9A3412", "d"),
    DeneyTuru("KONSOLIDASYON", "Konsolidasyon", "Kons", "#7C3AED", "p"),
    DeneyTuru("NOKTA_YUKLEME", "Nokta yükleme", "Is50", "#444444", "*"),
    DeneyTuru("KAYA_UCS", "Kaya tek eksenli (UCS)", "UCS", "#222222", "s"),
    DeneyTuru("RQD", "RQD / TCR", "RQD", "#555555", "s"),
    DeneyTuru("PERMEABILITE", "Permeabilite", "k", "#0369A1", "v"),
    DeneyTuru("PRESYOMETRE", "Presiyometre", "Pres", "#9D174D", "D"),
    DeneyTuru("VANE", "Vane", "Vane", "#A16207", "<"),
)

_DENEY_INDEX = {t.kod: t for t in DENEY_TURLERI}

USCS_RENK = {
    "GW": "#E69F00",
    "GP": "#D55E00",
    "GM": "#C49A6C",
    "GC": "#A67C52",
    "SW": "#F0E442",
    "SP": "#E6C35C",
    "SM": "#C4B07B",
    "SC": "#A89870",
    "ML": "#7FB069",
    "CL": "#D4A017",
    "OL": "#6E6E6E",
    "MH": "#B7A7C9",
    "CH": "#8C5A3C",
    "OH": "#5C4033",
    "PT": "#3D2B1F",
    "DOLGU": "#C48B9F",
    "KAYA": "#6E7F8D",
    "KIRECTASI": "#8FA4B5",
}

BIRIM_RENK = {
    "dolgu": "#C48B9F",
    "kil": "#C4842A",
    "kum": "#E0B84A",
    "silt": "#7FB069",
    "cakil": "#E69F00",
    "kaya": "#6E7F8D",
    "kirectasi": "#8FA4B5",
}

_PALET = ("#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2", "#B279A2", "#FF9DA6", "#9D755D")


def deney_turu(kod: str) -> DeneyTuru | None:
    return _DENEY_INDEX.get(kod)


def deney_adi(kod: str) -> str:
    tur = _DENEY_INDEX.get(kod)
    return tur.ad if tur else kod


def deney_kisa(kod: str) -> str:
    tur = _DENEY_INDEX.get(kod)
    return tur.kisa if tur else kod[:6]


def deney_rengi(kod: str) -> str:
    tur = _DENEY_INDEX.get(kod)
    if tur:
        return tur.renk
    return _PALET[sum(ord(c) for c in kod) % len(_PALET)]


def deney_sembol(kod: str) -> str:
    tur = _DENEY_INDEX.get(kod)
    return tur.sembol if tur else "o"


def katman_anahtar(tabaka: Tabaka, esleme: str, sira: int) -> str:
    if esleme == "sira":
        return f"Katman {sira + 1}"
    if esleme == "sinif":
        return (tabaka.sinif or tabaka.tanim or "Tanımsız").strip()
    if tabaka.birim.strip():
        return tabaka.birim.strip()
    if tabaka.sinif.strip():
        return tabaka.sinif.strip()
    return tabaka.tanim.strip() or "Tanımsız"


def katman_rengi(tabaka: Tabaka) -> str:
    if tabaka.renk.strip():
        return tabaka.renk.strip()
    birim = tabaka.birim.strip().casefold()
    for anahtar, renk in BIRIM_RENK.items():
        if anahtar in birim:
            return renk
    sinif = tabaka.sinif.strip().upper().replace("İ", "I")
    if sinif in USCS_RENK:
        return USCS_RENK[sinif]
    kok = sinif.split("-")[0].split("/")[0]
    if kok in USCS_RENK:
        return USCS_RENK[kok]
    ad = tabaka.birim or tabaka.sinif or tabaka.tanim or "?"
    return _PALET[sum(ord(c) for c in ad) % len(_PALET)]


def deney_metni(deney: Deney) -> str:
    from zeminprofil3d.metin import tr_sayi

    baslik = deney_adi(deney.tur)
    if deney.supheli:
        baslik = "? " + baslik
    satir = [baslik, f"Sondaj: {deney.sondaj}"]
    if deney.numune:
        satir.append(f"Numune: {deney.numune}")
    if deney.ust_m is not None and deney.alt_m is not None:
        satir.append(f"Aralık: {tr_sayi(deney.ust_m)}–{tr_sayi(deney.alt_m)} m")
    elif deney.derinlik_m is not None:
        satir.append(f"Derinlik: {tr_sayi(deney.derinlik_m)} m")
    for anahtar, deger in deney.parametreler.items():
        if str(anahtar).startswith("_") or deger in (None, ""):
            continue
        isaret = "? " if anahtar in deney.supheli_alanlar else ""
        guven = deney.guven.get(anahtar)
        ek = f" (güven {tr_sayi(guven, 0)})" if guven is not None and isaret else ""
        if isinstance(deger, float):
            satir.append(f"{isaret}{anahtar}: {tr_sayi(deger, 3)}{ek}".strip())
        else:
            satir.append(f"{isaret}{anahtar}: {deger}{ek}".strip())
    for not_ in deney.notlar:
        satir.append(f"Not: {not_}")
    if deney.sayfa:
        satir.append(f"Sayfa: {deney.sayfa}")
    return "\n".join(satir)


def dogrula(saha: Saha) -> list[str]:
    """Çizimi durdurmayan Türkçe uyarılar."""
    uyarilar: list[str] = []
    nolar = [s.no for s in saha.sondajlar]
    if len(nolar) != len(set(nolar)):
        uyarilar.append("Yinelenen sondaj numarası var. Excel'de numaraları benzersiz yapın.")
    for s in saha.sondajlar:
        if s.derinlik_m is None:
            uyarilar.append(f"{s.no}: derinlik boş.")
        if s.yass_m is not None and s.derinlik_m is not None and s.yass_m > s.derinlik_m + 0.05:
            uyarilar.append(f"{s.no}: YASS ({s.yass_m:g} m), kuyu dibinden derin.")
        if s.kot_m is None:
            uyarilar.append(f"{s.no}: kot boş. Zemin yüzeyi 0 m kabul edilir.")
    for t in saha.tabakalar:
        if t.alt_m <= t.ust_m:
            uyarilar.append(f"{t.sondaj}: tabaka alt derinliği üstten büyük değil ({t.ust_m:g}–{t.alt_m:g}).")
    return uyarilar


def saha_sozluk(saha: Saha) -> dict:
    return asdict(saha)


def _nesne(sinif, veri: dict):
    alanlar = {f.name for f in sinif.__dataclass_fields__.values()}
    return sinif(**{k: v for k, v in veri.items() if k in alanlar})


def saha_sozluktan(veri: dict) -> Saha:
    saha = _nesne(Saha, veri)
    saha.sondajlar = [_nesne(Sondaj, s) for s in veri.get("sondajlar") or []]
    saha.tabakalar = [_nesne(Tabaka, s) for s in veri.get("tabakalar") or []]
    saha.deneyler = [_nesne(Deney, s) for s in veri.get("deneyler") or []]
    jeo = []
    for ham in veri.get("jeofizik") or []:
        hat = _nesne(JeofizikHat, ham)
        hat.noktalar = [_nesne(JeofizikNokta, n) for n in ham.get("noktalar") or []]
        hat.seviyeler = [_nesne(JeofizikSeviye, n) for n in ham.get("seviyeler") or []]
        hat.etiketler = [_nesne(JeofizikEtiket, n) for n in ham.get("etiketler") or []]
        jeo.append(hat)
    saha.jeofizik = jeo
    saha.uyarilar = list(veri.get("uyarilar") or [])
    return saha
