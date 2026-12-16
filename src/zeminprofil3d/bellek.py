"""VeriSonuç belleğindeki sonucu Excel'e yazmadan Saha modeline çevirir.

Rapor nesnesi, sayfa sözlüğü veya tablo (DataFrame / satır listesi) kabul edilir.
Eksik alanlar atlanır; SPT 15 cm vuruşları, red ve jeofizik tabloları varsa kullanılır.
"""

from __future__ import annotations

from zeminprofil3d.koordinat import eksikleri_yerlestir
from zeminprofil3d.metin import katla, sayi
from zeminprofil3d.schema import (
    JeofizikHat,
    JeofizikNokta,
    Saha,
    Sondaj,
    VeriHatasi,
)
from zeminprofil3d.verisonuc import (
    _deney_satiri,
    _jeofizik_satiri,
    _kaya_satirlari,
    _sinif_doldur,
    _sondaj_satiri,
    _tabaka_satiri,
    _uc_eksen_turu,
    _uzun_vs_at,
)

_TUR = {
    "sondajliste": "sondaj",
    "sondajlar": "sondaj",
    "zemin": "tabaka",
    "tabakalar": "tabaka",
    "spt": "SPT",
    "su": "SU_MUHTEVASI",
    "sumuhteva": "SU_MUHTEVASI",
    "sumuhtevasi": "SU_MUHTEVASI",
    "elek": "ELEK",
    "elekanalizi": "ELEK",
    "hidrometre": "HIDROMETRE",
    "atterberg": "ATTERBERG",
    "serbest": "SERBEST_BASINC",
    "serbestbasinc": "SERBEST_BASINC",
    "uceksenli": "UC_EKSENLI",
    "kesme": "KESME_KUTUSU",
    "kesmekutusu": "KESME_KUTUSU",
    "konsolidasyon": "KONSOLIDASYON",
    "permeabilite": "PERMEABILITE",
    "kaya": "KAYA",
    "presiyometre": "PRESYOMETRE",
    "cpt": "CPT",
    "kimyasal": "KIMYASAL",
    "sisme": "SISME",
    "birimhacim": "BIRIM_HACIM",
    "ozgul": "OZGUL",
    "ozgulagirlik": "OZGUL",
    "sinif": "SINIF",
    "siniflandirma": "SINIF",
    "jeofizik": "jeofizik",
    "masw": "jeofizik",
    "remi": "jeofizik",
    "sismik": "jeofizik",
    "sismikkirilma": "jeofizik",
    "kirilma": "jeofizik",
    "elektrik": "jeofizik",
    "ozdirenc": "jeofizik",
    "rezistivite": "jeofizik",
    "hv": "HV",
    "hvsr": "HV",
    "hvsnokta": "HV",
}

_JEO_HAT = {
    "masw": "MASW",
    "remi": "ReMi",
    "sismik": "Sismik kırılma",
    "sismikkirilma": "Sismik kırılma",
    "kirilma": "Sismik kırılma",
    "elektrik": "Elektrik",
    "ozdirenc": "Elektrik",
    "rezistivite": "Elektrik",
    "hv": "H/V",
    "hvsr": "H/V",
}

_ETIKET = {
    "n15_1": "0–15 cm",
    "n15_2": "15–30 cm",
    "n15_3": "30–45 cm",
    "n": "N",
    "n60": "N60",
    "n160": "N1,60",
    "red": "Red",
    "ret": "Red",
    "refusal": "Red",
    "n_red": "Red",
    "koord_y": "Y (m)",
    "koord_x": "X (m)",
    "kot": "Kot (m)",
    "yass": "YASS (m)",
    "tanim": "Zemin tanımı",
    "uscs": "USCS",
    "vs": "Vs",
    "vp": "Vp",
    "vs30": "Vs30",
    "ozdirenc": "Özdirenç",
    "f0": "f0",
    "a0": "A0",
    "frekans": "f0",
    "genlik": "A0",
}


def saha_sonuctan(sonuc) -> Saha:
    """Rapor, Saha, sayfa sözlüğü veya Tüm Sonuçlar tablosunu okur."""
    if sonuc is None:
        raise VeriHatasi("Gösterilecek sonuç yok.")
    if isinstance(sonuc, Saha):
        return sonuc
    if _kayitlari_var(sonuc):
        saha = _rapordan(sonuc)
    elif _json_rapor_mu(sonuc):
        saha = _rapordan(_json_rapor(sonuc))
    elif isinstance(sonuc, dict):
        saha = _sozlukten(sonuc)
    elif _tablo_mu(sonuc):
        saha = _tablodan({"Tüm Sonuçlar": sonuc})
    else:
        tablolar = getattr(sonuc, "tablolar", None) or getattr(sonuc, "tum_sonuclar", None)
        if isinstance(tablolar, dict):
            saha = _sozlukten(tablolar)
        elif _tablo_mu(tablolar):
            saha = _tablodan({"Tüm Sonuçlar": tablolar})
        else:
            raise VeriHatasi("Sonuç tanınmadı. VeriSonuç raporu veya tablo beklenir.")
    saha.kaynak_turu = "verisonuc"
    saha.uyarilar.extend(eksikleri_yerlestir(saha.sondajlar))
    from zeminprofil3d.olcu import yerel_basligi_duzelt

    yerel_basligi_duzelt(saha)
    return saha


def _kayitlari_var(sonuc) -> bool:
    kayitlar = getattr(sonuc, "kayitlar", None)
    if not kayitlar:
        return False
    ilk = kayitlar[0]
    return hasattr(ilk, "deney") and hasattr(ilk, "degerler")


def _rapordan(rapor) -> Saha:
    proje = getattr(rapor, "proje", None) or {}
    saha = Saha(
        proje_adi=str(proje.get("proje_adi") or proje.get("ad") or "VeriSonuç özeti"),
        kaynak_turu="verisonuc",
        koordinat_sistemi=str(proje.get("koordinat_sistemi") or proje.get("sistem") or ""),
    )
    sondajlar: dict[str, Sondaj] = {}
    siniflar: list[dict] = []
    hatlar: dict[str, JeofizikHat] = {}
    for kayit in rapor.kayitlar:
        tur_kod = katla(getattr(kayit, "deney", "") or "")
        tur = _TUR.get(tur_kod, getattr(kayit, "deney_adi", None) or getattr(kayit, "deney", "") or "Deney")
        alan = _alan(kayit)
        if tur == "sondaj":
            _sondaj_satiri(sondajlar, alan, saha)
        elif tur == "tabaka":
            _tabaka_satiri(saha, sondajlar, alan)
        elif tur == "jeofizik":
            _jeofizik_kaydi(hatlar, kayit, alan, tur_kod)
        elif tur == "HV":
            _hv_kaydi(saha, sondajlar, hatlar, kayit, alan)
        elif tur == "SINIF":
            siniflar.append(alan)
            _deney_satiri(saha, sondajlar, "SINIF", alan)
        elif tur == "KAYA":
            _kaya_satirlari(saha, sondajlar, alan)
        else:
            deney_turu = _uc_eksen_turu(tur, alan) if tur == "UC_EKSENLI" else tur
            _deney_satiri(saha, sondajlar, deney_turu, alan)
        _koordinatli_nokta(hatlar, kayit, alan, tur_kod)
    _sinif_doldur(saha, siniflar)
    saha.sondajlar = list(sondajlar.values())
    for hat in hatlar.values():
        _uzun_vs_at(hat)
        if hat.seviyeler or hat.noktalar or hat.etiketler:
            saha.jeofizik.append(hat)
    from zeminprofil3d.olcu import olculeri_denetle

    olculeri_denetle(saha)
    if not saha.sondajlar and not saha.deneyler and not saha.jeofizik:
        raise VeriHatasi("Sonuçta sondaj, deney veya jeofizik yok.")
    return saha


def _alan(kayit) -> dict:
    alan = {
        "sondaj": getattr(kayit, "sondaj", None),
        "derinlikm": getattr(kayit, "derinlik_m", None),
        "derinlikbitism": getattr(kayit, "derinlik_bit_m", None),
        "numune": getattr(kayit, "numune", None),
        "sayfa": getattr(kayit, "sayfa", ""),
    }
    parametre = []
    degerler = getattr(kayit, "degerler", None) or {}
    for kod, ham in degerler.items():
        etiket, deger, birim, isaret, neden, guven = _deger_parcala(kod, ham)
        if etiket is None:
            continue
        if hasattr(ham, "ham"):
            ham_yazi = getattr(ham, "ham", "") or ""
        elif isinstance(ham, dict):
            ham_yazi = ham.get("ham") or ham.get("Ham") or ""
        else:
            ham_yazi = ""
        parametre.append((etiket, deger, birim, isaret, neden, guven, ham_yazi))
    alan["_param"] = parametre
    return alan


def _deger_parcala(kod, ham):
    guven = None
    if hasattr(ham, "deger"):
        deger = ham.deger
        birim = getattr(ham, "birim", "") or ""
        neden = getattr(ham, "neden", "") or ""
        guven = getattr(ham, "guven", None)
        supheli = bool(getattr(ham, "supheli", False))
        isaret = getattr(ham, "isaret", "") or ""
        etiket = getattr(ham, "etiket", None) or _ETIKET.get(str(kod), str(kod))
    elif isinstance(ham, dict):
        deger = ham.get("deger", ham.get("Deger"))
        birim = ham.get("birim") or ham.get("Birim") or ""
        neden = ham.get("neden") or ham.get("Not") or ""
        isaret = ham.get("isaret") or ham.get("İşaret") or ""
        guven = ham.get("guven", ham.get("Guven"))
        if str(ham.get("supheli") or ham.get("Supheli") or "").lower() in {"evet", "?", "true", "1"}:
            isaret = "?"
            supheli = True
        else:
            supheli = False
        etiket = ham.get("etiket") or _ETIKET.get(str(kod), str(kod))
    else:
        deger, birim, neden, isaret, supheli = ham, "", "", "", False
        etiket = _ETIKET.get(str(kod), str(kod))
    if isinstance(guven, str):
        from zeminprofil3d.metin import sayi

        guven = sayi(guven)
    if isinstance(guven, (int, float)) and not isinstance(guven, bool) and float(guven) < 70:
        supheli = True
    if supheli and str(isaret or "").strip() != "?":
        isaret = "?"
    if katla(str(kod)) in {"red", "ret", "refusal", "nred"} or _red_metin(deger):
        etiket = "Red"
    return etiket, deger, birim, isaret, neden, guven


def _red_metin(deger) -> bool:
    if not isinstance(deger, str):
        return False
    s = deger.strip().lower()
    return s.startswith("50/") or s in {"red", "ret", "refusal", "r"}


def _jeofizik_kaydi(hatlar, kayit, alan, tur_kod: str) -> None:
    yontem = _JEO_HAT.get(tur_kod, "Jeofizik")
    hat = _hat(hatlar, _hat_adi(kayit, alan, yontem), yontem)
    elektrik = _hat(hatlar, "E-1", "Elektrik")
    _jeofizik_satiri(hat, elektrik, alan)


def _hv_kaydi(saha, sondajlar, hatlar, kayit, alan) -> None:
    _deney_satiri(saha, sondajlar, "HV", alan)
    _koordinatli_nokta(hatlar, kayit, alan, "hv")


def _koordinatli_nokta(hatlar, kayit, alan, tur_kod: str) -> None:
    yontem = _JEO_HAT.get(tur_kod)
    if not yontem:
        return
    y_ham = x_ham = enlem = boylam = kot = None
    for ad, deger, *_kalan in alan["_param"]:
        k = katla(ad)
        if k in {"ym", "y", "koordinaty"}:
            y_ham = deger
        elif k in {"xm", "x", "koordinatx"}:
            x_ham = deger
        elif k == "enlem":
            enlem = sayi(deger)
        elif k == "boylam":
            boylam = sayi(deger)
        elif k in {"kotm", "kot"}:
            kot = sayi(deger)
    from zeminprofil3d.verisonuc import _yx_ayir

    dogu, kuzey, _eksen = _yx_ayir(y_ham, x_ham)
    if dogu is None and enlem is None:
        return
    hat = _hat(hatlar, _hat_adi(kayit, alan, yontem), yontem)
    hat.noktalar.append(JeofizikNokta(
        hat.ad, len(hat.noktalar) + 1, dogu, kuzey, enlem, boylam, kot,
    ))


def _hat(havuz: dict[str, JeofizikHat], ad: str, yontem: str) -> JeofizikHat:
    if ad not in havuz:
        havuz[ad] = JeofizikHat(ad=ad, yontem=yontem)
    elif yontem and not havuz[ad].yontem:
        havuz[ad].yontem = yontem
    return havuz[ad]


def _hat_adi(kayit, alan, yontem: str) -> str:
    for ad, deger, *_ in alan.get("_param") or []:
        if katla(ad) in {"hat", "hatno", "profil"} and deger not in (None, ""):
            return str(deger).strip()
    hazir = getattr(kayit, "hat", None)
    if hazir:
        return str(hazir)
    return yontem or "Jeofizik"


def _sozlukten(tablolar: dict) -> Saha:
    duz = {}
    ham_kayit = []
    for ad, tablo in tablolar.items():
        if katla(ad) in {"tumsonuclar", "aktarim"} or _uzun_mu(tablo):
            ham_kayit.extend(_uzun_satirlar(tablo))
        else:
            duz[ad] = tablo
    if ham_kayit:
        return _rapordan(_BasitRapor(ham_kayit))
    return _tablodan(duz)


def _uzun_mu(tablo) -> bool:
    kolon = {_k(k) for k in _kolonlar(tablo)}
    return "parametre" in kolon and "deger" in kolon


def _uzun_satirlar(tablo):
    grup: dict[tuple, _BasitKayit] = {}
    for satir in _satirlar(tablo):
        anahtar = (
            str(satir.get("deney") or satir.get("deneyadi") or ""),
            str(satir.get("sondaj") or ""),
            satir.get("derinlikm") or satir.get("derinlik_m"),
            satir.get("derinlikbitm") or satir.get("derinlik_bit_m"),
            satir.get("sayfa"),
        )
        kayit = grup.get(anahtar)
        if kayit is None:
            kayit = _BasitKayit(
                deney=str(satir.get("deney") or satir.get("deneyadi") or "deney"),
                sondaj=satir.get("sondaj") or None,
                derinlik_m=sayi(satir.get("derinlikm") if "derinlikm" in satir else satir.get("derinlik_m")),
                derinlik_bit_m=sayi(satir.get("derinlikbitm") or satir.get("derinlik_bit_m")),
                numune=satir.get("numune"),
                sayfa=satir.get("sayfa") or 0,
            )
            grup[anahtar] = kayit
        kod = str(satir.get("parametre") or "deger")
        kayit.degerler[kod] = {
            "deger": satir.get("deger"),
            "birim": satir.get("birim") or "",
            "neden": satir.get("not") or "",
            "supheli": satir.get("supheli"),
            "isaret": satir.get("isaret") or "",
            "guven": satir.get("guven"),
            "etiket": satir.get("parametreadi") or _ETIKET.get(kod, kod),
        }
    return list(grup.values())


def _tablodan(tablolar: dict) -> Saha:
    """Sayfa adı → satır tablosu. Sütunlar VeriSonuç Excel'i ile aynı olabilir."""
    from openpyxl import Workbook

    from zeminprofil3d.verisonuc import verisonuc_oku

    wb = Workbook()
    ilk = wb.active
    ilk.title = "Özet"
    ilk["A1"] = "VeriSonuç değerlendirme"
    for ad, tablo in tablolar.items():
        ws = wb.create_sheet(str(ad)[:31])
        kolonlar = _kolonlar(tablo)
        if not kolonlar:
            continue
        ws.append(kolonlar)
        for satir in _satirlar(tablo):
            ws.append([satir.get(_k(k)) for k in kolonlar])
    return verisonuc_oku(wb)


def _kolonlar(tablo) -> list:
    if hasattr(tablo, "columns"):
        return [str(c) for c in list(tablo.columns)]
    if isinstance(tablo, list) and tablo and isinstance(tablo[0], dict):
        return list(tablo[0].keys())
    return []


def _satirlar(tablo):
    if hasattr(tablo, "iterrows"):
        for _i, satir in tablo.iterrows():
            yield {_k(k): satir[k] for k in tablo.columns}
        return
    if isinstance(tablo, list):
        for satir in tablo:
            if isinstance(satir, dict):
                yield {_k(k): v for k, v in satir.items()}


def _k(ad) -> str:
    return katla(ad).replace("_", "")


class _BasitKayit:
    def __init__(self, deney, sondaj, derinlik_m, derinlik_bit_m, numune, sayfa):
        self.deney = deney
        self.sondaj = sondaj
        self.derinlik_m = derinlik_m
        self.derinlik_bit_m = derinlik_bit_m
        self.numune = numune
        self.sayfa = sayfa
        self.degerler: dict = {}


class _BasitRapor:
    def __init__(self, kayitlar):
        self.kayitlar = kayitlar
        self.proje = {}


def _json_rapor_mu(sonuc) -> bool:
    """VeriSonuç'un kaydettiği rapor: kayitlar listesi, her kayıtta deney ve degerler."""
    if not isinstance(sonuc, dict):
        return False
    kayitlar = sonuc.get("kayitlar")
    if not isinstance(kayitlar, list) or not kayitlar or not isinstance(kayitlar[0], dict):
        return False
    ilk = kayitlar[0]
    return "deney" in ilk and "degerler" in ilk


def _json_rapor(veri: dict) -> _BasitRapor:
    kayitlar = []
    for ham in veri.get("kayitlar") or []:
        if not isinstance(ham, dict):
            continue
        kayit = _BasitKayit(
            deney=ham.get("deney"),
            sondaj=ham.get("sondaj"),
            derinlik_m=ham.get("derinlik_m"),
            derinlik_bit_m=ham.get("derinlik_bit_m"),
            numune=ham.get("numune"),
            sayfa=ham.get("sayfa") or 0,
        )
        kayit.degerler = ham.get("degerler") or {}
        kayitlar.append(kayit)
    rapor = _BasitRapor(kayitlar)
    rapor.proje = veri.get("proje") if isinstance(veri.get("proje"), dict) else {}
    return rapor
