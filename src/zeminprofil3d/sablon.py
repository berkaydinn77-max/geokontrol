"""Boş veya doldurulmuş ZeminProfil3D Excel şablonu."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from zeminprofil3d.schema import Saha

_BASLIK = PatternFill("solid", fgColor="1F4E79")
_BASLIK_YAZI = Font(color="FFFFFF", bold=True, name="Calibri", size=11)
_INCE = Border(
    left=Side(style="thin", color="D0D7E2"),
    right=Side(style="thin", color="D0D7E2"),
    top=Side(style="thin", color="D0D7E2"),
    bottom=Side(style="thin", color="D0D7E2"),
)
_SAR = Alignment(wrap_text=True, vertical="center")

_PROJE = [
    ("program", "Program", "zeminprofil3d", "Bu satırı değiştirmeyin."),
    ("sozlesme", "Sözleşme", "1", "Veri sözleşmesi sürümü."),
    ("proje_adi", "Proje adı", "", "Rapor kapağındaki ad"),
    ("il", "İl", "", ""),
    ("ilce", "İlçe", "", ""),
    ("mahalle", "Mahalle", "", ""),
    ("pafta", "Pafta", "", ""),
    ("ada", "Ada", "", ""),
    ("parsel", "Parsel", "", ""),
    ("koordinat_sistemi", "Koordinat sistemi", "ITRF96_TM3", "ITRF96_TM3, ED50_TM3, WGS84 veya lokal"),
    ("dilim", "Dilim (merkez meridyen)", "33", "3° TM: 27, 30, 33, 36, 39, 42 veya 45"),
    ("not", "Not", "", ""),
]

_SONDAJ = [
    "Sondaj No", "Y (Doğu, m)", "X (Kuzey, m)", "Enlem", "Boylam", "Kot (m)",
    "Derinlik (m)", "YASS (m)", "Koordinat Sistemi", "Dilim", "Çap (mm)", "Not",
]
_TABAKA = ["Sondaj No", "Üst (m)", "Alt (m)", "Tanım", "Sınıf (USCS)", "Birim", "Renk"]
_SPT = ["Sondaj No", "Derinlik (m)", "N", "N60", "Enerji (%)", "Tij boyu (m)", "Numune No", "Not"]
_NUMUNE = ["Sondaj No", "Derinlik (m)", "Üst (m)", "Alt (m)", "Tür", "Numune No", "Not"]
_SU = ["Sondaj No", "Derinlik (m)", "Numune No", "w (%)"]
_ELEK = ["Sondaj No", "Derinlik (m)", "Numune No", "Cakil (%)", "Kum (%)", "Ince dane (%)", "Cu", "Cc"]
_ATTERBERG = ["Sondaj No", "Derinlik (m)", "Numune No", "LL", "PL", "PI", "w (%)"]
_SERBEST = ["Sondaj No", "Derinlik (m)", "Numune No", "qu (kPa)", "Birim deformasyon (%)"]
_UC = ["Sondaj No", "Derinlik (m)", "Numune No", "Tür", "c (kPa)", "phi (derece)", "cu (kPa)"]
_KESME = ["Sondaj No", "Derinlik (m)", "Numune No", "c (kPa)", "phi (derece)"]
_KONS = ["Sondaj No", "Derinlik (m)", "Numune No", "Cc", "Cr", "Cv", "e0", "Pc (kPa)"]
_NOKTA = ["Sondaj No", "Derinlik (m)", "Numune No", "Is50 (MPa)"]
_UCS = ["Sondaj No", "Derinlik (m)", "Numune No", "UCS (MPa)"]
_RQD = ["Sondaj No", "Üst (m)", "Alt (m)", "RQD (%)", "TCR (%)", "SCR (%)"]
_PERM = ["Sondaj No", "Derinlik (m)", "Numune No", "k (m/s)", "Deney yöntemi"]
_PRES = ["Sondaj No", "Derinlik (m)", "Numune No", "EM (kPa)", "pl (kPa)"]
_VANE = ["Sondaj No", "Derinlik (m)", "Numune No", "cu (kPa)"]
_HAT = ["Hat", "Yöntem", "Sıra", "Y (Doğu, m)", "X (Kuzey, m)", "Enlem", "Boylam", "Kot (m)"]
_PROFIL = ["Hat", "İstasyon (m)", "Üst (m)", "Alt (m)", "Vs (m/s)", "Vp (m/s)", "Özdirenç (ohm.m)"]

_ACIKLAMA = """ZeminProfil3D şablonu

Y koordinatı doğudur (easting), X koordinatı kuzeydir (northing). Türkiye'deki 3° Transversal Merkator ölçmeleri bu sırayı kullanır. Sağa değer Y sütununa, yukarı değer X sütununa yazılır.

Koordinat sistemi: ITRF96_TM3 (TUREF, GRS80), ED50_TM3 (Hayford), WGS84 (yalnız enlem/boylam) veya lokal. Dilim, 3° dilimin merkez meridyenidir (27, 30, 33, 36, 39, 42, 45). Sahte doğu 500000 m kabul edilir. Program ED50 ile ITRF arasında datum kaydırması yapmaz.

Enlem ve boylam dolu, Y/X boşsa program seçilen dilime projeksiyon yapar. İkisi de boşsa sondajlar yerel bir ızgaraya dizilir; koordinatı penceredeki tablodan düzeltip kaydedin.

Derinlikler metre cinsinden, zemin yüzeyinden aşağıya doğrudur. YASS da zemin yüzeyinden derinliktir. Kot, zemin yüzeyinin kotudur.

Tabakada Birim sütunu, renk ve yüzey eşlemesi içindir (Dolgu, Kil, Kum, Kaya). Sınıf, USCS kısaltmasıdır (CL, SM, …). Aynı birim farklı sondajlarda farklı sınıfta olabilir; yüzeyler birime göre birleşir.

Deney sayfalarında her satır bir deneydir. SPT derinliği deneyin kotudur. RQD/TCR için üst ve alt derinlik yazın. Numuneler sayfasında Tür: UD, SPT veya KAROT.

JeofizikHat, hattın plandaki noktalarıdır. JeofizikProfil, o hattın derinlik–Vs veya özdirenç dilimleridir. İstasyon boşsa profil hattın tamamına uygulanır. Yöntem: MASW, ReMi, Sismik kırılma veya Elektrik.

Bu dosyayı ZeminProfil3D penceresinden açın. Koordinat düzeltilince Koordinatları kaydet, diğer sayfaları silmez.
"""


def sablon_yaz(yol: str | Path, saha: Saha | None = None) -> Path:
    yol = Path(yol)
    saha = saha or Saha()
    wb = Workbook()
    proje = wb.active
    proje.title = "Proje"
    _baslik_yaz(proje, ["anahtar", "alan", "değer", "açıklama"])
    deger = _proje_deger(saha)
    for anahtar, etiket, varsayilan, aciklama in _PROJE:
        proje.append([anahtar, etiket, deger.get(anahtar, varsayilan), aciklama])
    _genislik(proje, [18, 32, 28, 72])

    _tablo(wb, "Sondajlar", _SONDAJ, [_sondaj_satir(s) for s in saha.sondajlar])
    _tablo(wb, "Tabakalar", _TABAKA, [
        [t.sondaj, t.ust_m, t.alt_m, t.tanim, t.sinif, t.birim, t.renk] for t in saha.tabakalar
    ])
    deney = _deney_grup(saha)
    _tablo(wb, "SPT", _SPT, deney["SPT"])
    _tablo(wb, "Numuneler", _NUMUNE, deney["Numuneler"])
    _tablo(wb, "SuMuhtevasi", _SU, deney["SuMuhtevasi"])
    _tablo(wb, "Elek", _ELEK, deney["Elek"])
    _tablo(wb, "Atterberg", _ATTERBERG, deney["Atterberg"])
    _tablo(wb, "SerbestBasinc", _SERBEST, deney["SerbestBasinc"])
    _tablo(wb, "UcEksenli", _UC, deney["UcEksenli"])
    _tablo(wb, "KesmeKutusu", _KESME, deney["KesmeKutusu"])
    _tablo(wb, "Konsolidasyon", _KONS, deney["Konsolidasyon"])
    _tablo(wb, "NoktaYukleme", _NOKTA, deney["NoktaYukleme"])
    _tablo(wb, "KayaUCS", _UCS, deney["KayaUCS"])
    _tablo(wb, "RQD_TCR", _RQD, deney["RQD_TCR"])
    _tablo(wb, "Permeabilite", _PERM, deney["Permeabilite"])
    _tablo(wb, "Presiyometre", _PRES, deney["Presiyometre"])
    _tablo(wb, "Vane", _VANE, deney["Vane"])
    _tablo(wb, "JeofizikHat", _HAT, _hat_satirlari(saha))
    _tablo(wb, "JeofizikProfil", _PROFIL, _profil_satirlari(saha))

    acik = wb.create_sheet("Aciklama")
    acik["A1"] = _ACIKLAMA.strip()
    acik["A1"].alignment = Alignment(wrap_text=True, vertical="top")
    acik.column_dimensions["A"].width = 120
    acik.row_dimensions[1].height = 320

    _dogrulama(wb["Sondajlar"])
    yol.parent.mkdir(parents=True, exist_ok=True)
    wb.save(yol)
    return yol


def _proje_deger(saha: Saha) -> dict:
    return {
        "program": "zeminprofil3d",
        "sozlesme": "1",
        "proje_adi": saha.proje_adi,
        "il": saha.il,
        "ilce": saha.ilce,
        "mahalle": saha.mahalle,
        "pafta": saha.pafta,
        "ada": saha.ada,
        "parsel": saha.parsel,
        "koordinat_sistemi": saha.koordinat_sistemi or "ITRF96_TM3",
        "dilim": "" if saha.dilim is None else saha.dilim,
        "not": saha.not_,
    }


def _sondaj_satir(s) -> list:
    return [
        s.no, s.y_dogu, s.x_kuzey, s.enlem, s.boylam, s.kot_m, s.derinlik_m, s.yass_m,
        s.koordinat_sistemi, s.dilim, s.cap_mm, s.not_,
    ]


def _deney_grup(saha: Saha) -> dict[str, list]:
    bos: dict[str, list] = {ad: [] for ad in (
        "SPT", "Numuneler", "SuMuhtevasi", "Elek", "Atterberg", "SerbestBasinc",
        "UcEksenli", "KesmeKutusu", "Konsolidasyon", "NoktaYukleme", "KayaUCS",
        "RQD_TCR", "Permeabilite", "Presiyometre", "Vane",
    )}
    yaprak = {
        "SPT": ("SPT", _SPT, False),
        "UD": ("Numuneler", _NUMUNE, True),
        "SPT_NUMUNE": ("Numuneler", _NUMUNE, True),
        "KAROT": ("Numuneler", _NUMUNE, True),
        "SU_MUHTEVASI": ("SuMuhtevasi", _SU, False),
        "ELEK": ("Elek", _ELEK, False),
        "ATTERBERG": ("Atterberg", _ATTERBERG, False),
        "SERBEST_BASINC": ("SerbestBasinc", _SERBEST, False),
        "UU": ("UcEksenli", _UC, True),
        "CU": ("UcEksenli", _UC, True),
        "CD": ("UcEksenli", _UC, True),
        "UC_EKSENLI": ("UcEksenli", _UC, True),
        "KESME_KUTUSU": ("KesmeKutusu", _KESME, False),
        "KONSOLIDASYON": ("Konsolidasyon", _KONS, False),
        "NOKTA_YUKLEME": ("NoktaYukleme", _NOKTA, False),
        "KAYA_UCS": ("KayaUCS", _UCS, False),
        "RQD": ("RQD_TCR", _RQD, False),
        "PERMEABILITE": ("Permeabilite", _PERM, False),
        "PRESYOMETRE": ("Presiyometre", _PRES, False),
        "VANE": ("Vane", _VANE, False),
    }
    tur_hucre = {"UD": "UD", "SPT_NUMUNE": "SPT", "KAROT": "KAROT", "UU": "UU", "CU": "CU", "CD": "CD"}
    for d in saha.deneyler:
        if d.tur not in yaprak:
            continue
        ad, baslik, tur_var = yaprak[d.tur]
        satir = []
        for h in baslik:
            if h == "Sondaj No":
                satir.append(d.sondaj)
            elif h == "Derinlik (m)":
                satir.append(d.derinlik_m)
            elif h == "Üst (m)":
                satir.append(d.ust_m)
            elif h == "Alt (m)":
                satir.append(d.alt_m)
            elif h == "Numune No":
                satir.append(d.numune)
            elif h == "Tür" and tur_var:
                satir.append(tur_hucre.get(d.tur, d.parametreler.get("Tür", "")))
            elif h == "Not":
                satir.append(d.parametreler.get("Not", ""))
            else:
                satir.append(d.parametreler.get(h, ""))
        bos[ad].append(satir)
    return bos


def _hat_satirlari(saha: Saha) -> list:
    satirlar = []
    for hat in saha.jeofizik:
        for i, n in enumerate(hat.noktalar, start=1):
            satirlar.append([
                hat.ad, hat.yontem, n.sira or i, n.y_dogu, n.x_kuzey, n.enlem, n.boylam, n.kot_m,
            ])
    return satirlar


def _profil_satirlari(saha: Saha) -> list:
    satirlar = []
    for hat in saha.jeofizik:
        for s in hat.seviyeler:
            satirlar.append([
                hat.ad, "" if s.istasyon_m is None else s.istasyon_m, s.ust_m, s.alt_m,
                s.vs_m_s, s.vp_m_s, s.ozdirenc_ohm_m,
            ])
    return satirlar


def _tablo(wb: Workbook, ad: str, baslik: list[str], satirlar: list) -> None:
    ws = wb.create_sheet(ad)
    _baslik_yaz(ws, baslik)
    for satir in satirlar:
        ws.append(["" if h is None else h for h in satir])
    _genislik(ws, [max(14, min(28, len(h) + 3)) for h in baslik])
    ws.auto_filter.ref = f"A1:{get_column_letter(len(baslik))}{max(1, ws.max_row)}"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.oddHeader.left.text = "ZeminProfil3D"
    ws.oddFooter.right.text = "Sayfa &P / &N"


def _baslik_yaz(ws, baslik: list[str]) -> None:
    ws.append(baslik)
    for hucre in ws[1]:
        hucre.fill = _BASLIK
        hucre.font = _BASLIK_YAZI
        hucre.alignment = _SAR
        hucre.border = _INCE
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(baslik))}1"
    ws.sheet_view.showGridLines = False


def _genislik(ws, genislikler: list[int]) -> None:
    for i, g in enumerate(genislikler, start=1):
        ws.column_dimensions[get_column_letter(i)].width = g


def _dogrulama(ws) -> None:
    kutu = DataValidation(type="list", formula1='"ITRF96_TM3,ED50_TM3,WGS84,lokal"', allow_blank=True)
    kutu.error = "Listeden seçin"
    kutu.errorTitle = "Koordinat sistemi"
    ws.add_data_validation(kutu)
    kutu.add("I2:I500")
