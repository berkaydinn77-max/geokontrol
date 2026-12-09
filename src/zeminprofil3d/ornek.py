"""Gerçek sondaj olmayan, tutarlı örnek saha. Ankara civarı ITRF96 3° TM, dilim 33."""

from __future__ import annotations

import math
from pathlib import Path

from zeminprofil3d.koordinat import tm_ileri
from zeminprofil3d.sablon import sablon_yaz
from zeminprofil3d.schema import (
    Deney,
    JeofizikHat,
    JeofizikNokta,
    JeofizikSeviye,
    Saha,
    Sondaj,
    Tabaka,
)

_LAT0 = 39.9050
_LON0 = 32.8550
_MERIDYEN = 33

# yerel doğu, yerel kuzey, kot, derinlikler (dolgu, kil, kum, kuyu dibi), sınıflar, YASS
_KUYU = {
    "SK-1": (0.0, 0.0, 912.40, (1.0, 6.2, 11.0, 18.0), ("CL", "CL", "SM", "KAYA"), 4.2),
    "SK-2": (18.0, 1.5, 911.85, (0.8, 5.4, 10.2, 17.0), ("CL", "CL", "SP", "KAYA"), 3.8),
    "SK-3": (37.0, -0.5, 911.20, (1.3, 7.6, 12.4, 16.5), ("ML", "CH", "SM", "KAYA"), 3.4),
    "SK-4": (2.0, 24.0, 913.10, (0.6, 4.8, 9.5, 20.0), ("CL", "CL", "SM", "KAYA"), 4.9),
    "SK-5": (20.0, 25.5, 912.35, (1.1, 6.0, 11.8, 18.5), ("CL", "CH", "SC", "KAYA"), 4.1),
    "SK-6": (39.0, 23.0, 911.55, (0.9, 8.0, 13.2, 15.5), ("CL", "CL", "SM", "KAYA"), 3.1),
}
_BIRIM = ("Dolgu", "Kil", "Kum", "Kaya")
_TANIM = {
    "Dolgu": "Kontrolsüz dolgu, killi siltli",
    "Kil": "Katı kil, yer yer yüksek plastisiteli",
    "Kum": "Orta sıkı kum, siltli",
    "Kaya": "Orta ayrışmış kireçtaşı",
}


def ornek_saha() -> Saha:
    saha = Saha(
        proje_adi="Örnekparsel zemin profili",
        il="Ankara",
        ilce="Çankaya",
        mahalle="Örnek",
        pafta="ÖRN",
        ada="100",
        parsel="1",
        koordinat_sistemi="ITRF96_TM3",
        dilim=float(_MERIDYEN),
        not_="Sentetik saha. Gerçek sondaj değildir. Y doğu, X kuzey.",
    )
    for no, (east, north, kot, taban, sinif, yass) in _KUYU.items():
        lat, lon = _cografi(east, north)
        y, x = tm_ileri(lat, lon, _MERIDYEN, "grs80")
        saha.sondajlar.append(
            Sondaj(
                no=no,
                y_dogu=round(y, 2),
                x_kuzey=round(x, 2),
                enlem=round(lat, 6),
                boylam=round(lon, 6),
                kot_m=kot,
                derinlik_m=taban[3],
                yass_m=yass,
                koordinat_sistemi="ITRF96_TM3",
                dilim=float(_MERIDYEN),
                cap_mm=114,
            )
        )
        ust = 0.0
        for birim, sin, alt in zip(_BIRIM, sinif, taban):
            tanim = _TANIM[birim]
            if birim == "Kil" and sin == "CH":
                tanim = "Yüksek plastisiteli katı kil"
            saha.tabakalar.append(
                Tabaka(no, ust, alt, tanim, sin, birim, "")
            )
            ust = alt
        _spt(saha, no, taban[2])
        _laboratuvar(saha, no, taban)
        _karot(saha, no, taban[2], taban[3])
    _masw(saha, ("SK-1", "SK-2", "SK-3"), "MASW-1", (180, 250, 330, 920))
    _masw(saha, ("SK-4", "SK-5", "SK-6"), "MASW-2", (165, 230, 300, 860))
    _elektrik(saha)
    return saha


def ornek_yaz(yol: str | Path) -> Path:
    return sablon_yaz(yol, ornek_saha())


def _cografi(east: float, north: float) -> tuple[float, float]:
    lat = _LAT0 + north / 111_320.0
    lon = _LON0 + east / (111_320.0 * math.cos(math.radians(_LAT0)))
    return lat, lon


def _n(no: str, derinlik: float, kum_ustu: float) -> int:
    kayma = sum(ord(c) for c in no) % 3
    if derinlik < 1.6:
        return 4 + kayma
    if derinlik < kum_ustu - 3:
        return 7 + int(derinlik * 0.7) + kayma
    return 12 + int(derinlik * 0.9) + kayma


def _spt(saha: Saha, no: str, kum_taban: float) -> None:
    derinlik = 1.5
    while derinlik < kum_taban - 0.15:
        n = _n(no, derinlik, kum_taban)
        saha.deneyler.append(
            Deney(
                sondaj=no,
                tur="SPT",
                derinlik_m=derinlik,
                parametreler={
                    "N": n,
                    "N60": n,
                    "Enerji (%)": 60,
                    "Tij boyu (m)": round(derinlik, 2),
                },
                sayfa="SPT",
                numune=f"{no}-S{int(derinlik * 10):02d}",
            )
        )
        derinlik = round(derinlik + 1.5, 2)


def _laboratuvar(saha: Saha, no: str, taban: tuple[float, float, float, float]) -> None:
    dolgu, kil, kum, _dip = taban
    ud_ust = round(dolgu + 0.8, 2)
    ud_alt = round(min(ud_ust + 0.6, kil - 0.2), 2)
    orta = round((ud_ust + ud_alt) / 2, 2)
    saha.deneyler.append(
        Deney(no, "UD", orta, ud_ust, ud_alt, {}, "Numuneler", f"{no}-UD1")
    )
    plast = no in {"SK-3", "SK-5"}
    saha.deneyler.append(
        Deney(
            no, "SU_MUHTEVASI", orta, None, None,
            {"w (%)": 36 if plast else 24},
            "SuMuhtevasi", f"{no}-UD1",
        )
    )
    saha.deneyler.append(
        Deney(
            no, "ATTERBERG", orta, None, None,
            {
                "LL": 68 if plast else 42,
                "PL": 26 if plast else 20,
                "PI": 42 if plast else 22,
                "w (%)": 36 if plast else 24,
            },
            "Atterberg", f"{no}-UD1",
        )
    )
    if no in {"SK-1", "SK-2", "SK-4", "SK-6"}:
        saha.deneyler.append(
            Deney(
                no, "SERBEST_BASINC", orta, None, None,
                {"qu (kPa)": 145 if no != "SK-6" else 96, "Birim deformasyon (%)": 6},
                "SerbestBasinc", f"{no}-UD1",
            )
        )
        saha.deneyler.append(
            Deney(
                no, "UU", orta, None, None,
                {"cu (kPa)": 70 if no != "SK-6" else 48, "phi (derece)": 0, "c (kPa)": 70},
                "UcEksenli", f"{no}-UD1",
            )
        )
    if no in {"SK-1", "SK-4", "SK-6"}:
        saha.deneyler.append(
            Deney(
                no, "KONSOLIDASYON", orta, None, None,
                {"Cc": 0.28, "Cr": 0.05, "Cv": 2.5e-7, "e0": 0.82, "Pc (kPa)": 180},
                "Konsolidasyon", f"{no}-UD1",
            )
        )
    if no in {"SK-1", "SK-4"}:
        saha.deneyler.append(
            Deney(
                no, "KESME_KUTUSU", orta, None, None,
                {"c (kPa)": 18, "phi (derece)": 22},
                "KesmeKutusu", f"{no}-UD1",
            )
        )
    kum_d = round(kil + 1.2, 2)
    saha.deneyler.append(
        Deney(no, "SPT_NUMUNE", kum_d, None, None, {}, "Numuneler", f"{no}-SP1")
    )
    saha.deneyler.append(
        Deney(
            no, "ELEK", kum_d, None, None,
            {"Cakil (%)": 8, "Kum (%)": 62, "Ince dane (%)": 30, "Cu": 8, "Cc": 1.1},
            "Elek", f"{no}-SP1",
        )
    )
    saha.deneyler.append(
        Deney(no, "SU_MUHTEVASI", kum_d, None, None, {"w (%)": 14}, "SuMuhtevasi", f"{no}-SP1")
    )
    if no in {"SK-2", "SK-5"}:
        saha.deneyler.append(
            Deney(
                no, "PERMEABILITE", kum_d, None, None,
                {"k (m/s)": 3.2e-5, "Deney yöntemi": "sabit seviyeli"},
                "Permeabilite", f"{no}-SP1",
            )
        )
    if no == "SK-3":
        saha.deneyler.append(
            Deney(
                no, "CU", orta, None, None,
                {"c (kPa)": 12, "phi (derece)": 24, "cu (kPa)": 55},
                "UcEksenli", f"{no}-UD1",
            )
        )


def _karot(saha: Saha, no: str, kaya_ust: float, dip: float) -> None:
    d = kaya_ust
    tur = 1
    while d + 1.2 <= dip + 0.05:
        alt = round(min(d + 1.5, dip), 2)
        rqd = min(92, 40 + tur * 12)
        saha.deneyler.append(
            Deney(
                no, "RQD", round((d + alt) / 2, 2), round(d, 2), alt,
                {"RQD (%)": rqd, "TCR (%)": min(98, rqd + 8), "SCR (%)": max(20, rqd - 15)},
                "RQD_TCR", f"{no}-K{tur}",
            )
        )
        if tur == 1 and no in {"SK-1", "SK-2", "SK-4", "SK-5"}:
            saha.deneyler.append(
                Deney(no, "NOKTA_YUKLEME", round(d + 0.4, 2), None, None, {"Is50 (MPa)": 2.4}, "NoktaYukleme", f"{no}-K1")
            )
        if tur == 1 and no in {"SK-1", "SK-3", "SK-4"}:
            saha.deneyler.append(
                Deney(no, "KAYA_UCS", round(d + 0.7, 2), None, None, {"UCS (MPa)": 28}, "KayaUCS", f"{no}-K1")
            )
        d = alt
        tur += 1


def _masw(saha: Saha, nolar: tuple[str, ...], ad: str, vs: tuple[int, int, int, int]) -> None:
    indeks = {s.no: s for s in saha.sondajlar}
    hat = JeofizikHat(ad=ad, yontem="MASW")
    for i, no in enumerate(nolar, start=1):
        s = indeks[no]
        hat.noktalar.append(
            JeofizikNokta(ad, i, s.y_dogu, s.x_kuzey, s.enlem, s.boylam, s.kot_m)
        )
    dilim = ((0.0, 2.0, vs[0]), (2.0, 6.0, vs[1]), (6.0, 11.0, vs[2]), (11.0, 20.0, vs[3]))
    for ust, alt, hiz in dilim:
        hat.seviyeler.append(JeofizikSeviye(ad, ust, alt, None, float(hiz), None, None))
    saha.jeofizik.append(hat)


def _elektrik(saha: Saha) -> None:
    """Güney kenarında kısa bir özdirenç hattı."""
    hat = JeofizikHat(ad="E-1", yontem="Elektrik")
    for i, east in enumerate((4.0, 14.0, 24.0, 34.0)):
        lat, lon = _cografi(east, -6.0)
        y, x = tm_ileri(lat, lon, _MERIDYEN, "grs80")
        hat.noktalar.append(JeofizikNokta("E-1", i + 1, round(y, 2), round(x, 2), round(lat, 6), round(lon, 6), 911.0))
    for ust, alt, rho in ((0.0, 4.0, 18.0), (4.0, 10.0, 90.0), (10.0, 20.0, 280.0)):
        hat.seviyeler.append(JeofizikSeviye("E-1", ust, alt, None, None, None, rho))
    saha.jeofizik.append(hat)
