"""Excel şablonu yazma ve okuma."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from geokontrol.io.sema import (
    EVET_ANAHTAR,
    SAYFA_VERI,
    SKALER,
    TABLO,
    TABLO_VERI,
)
from geokontrol.kaynaklar import TABLO as KAYNAK_TABLOSU
from geokontrol.parse import evet, kod_metin, metin, sayi
from geokontrol.tamamlik import EK12

_BASLIK = PatternFill("solid", fgColor="1F4E79")
_BASLIK_FONT = Font(color="FFFFFF", bold=True, name="Calibri")
_ETIKET = PatternFill("solid", fgColor="D6E3F0")
_SARI = PatternFill("solid", fgColor="FFF2CC")
_INCE = Border(
    left=Side(style="thin", color="BFBFBF"),
    right=Side(style="thin", color="BFBFBF"),
    top=Side(style="thin", color="BFBFBF"),
    bottom=Side(style="thin", color="BFBFBF"),
)


def _baslik_hucre(hucre, yazi):
    hucre.value = yazi
    hucre.fill = _BASLIK
    hucre.font = _BASLIK_FONT
    hucre.alignment = Alignment(wrap_text=True, vertical="center")


def _evet_dogrulama(ws, hucreler: str):
    dv = DataValidation(type="list", formula1='"evet,hayir"', allow_blank=True)
    dv.error = "evet veya hayir yazın"
    dv.errorTitle = "Geçersiz değer"
    dv.add(hucreler)
    ws.add_data_validation(dv)


def _deger_yaz(anahtar, deger):
    if isinstance(deger, bool) or anahtar in EVET_ANAHTAR:
        if deger is None or deger == "":
            return None
        bayrak = deger if isinstance(deger, bool) else evet(deger)
        if bayrak is None:
            return deger
        return "evet" if bayrak else "hayir"
    return deger


def sablon_yaz(yol: str | Path, veri: dict | None = None, sarilar: set[str] | None = None) -> Path:
    """Boş veya dolu çalışma kitabını yazar. sarilar: sarı boyanacak anahtarlar (PDF çıkarımı)."""
    yol = Path(yol)
    veri = veri or {}
    sarilar = sarilar or set()
    wb = Workbook()
    kullanim = wb.active
    kullanim.title = "Kullanim"
    _kullanim_sayfasi(kullanim)

    for sayfa, alanlar in SKALER.items():
        ws = wb.create_sheet(sayfa)
        ws.sheet_view.showGridLines = False
        ws.freeze_panes = "A3"
        basliklar = ["Anahtar", "Türkçe ad", "Değer", "Birim", "Açıklama"]
        for col, ad in enumerate(basliklar, 1):
            _baslik_hucre(ws.cell(1, col), ad)
        ws.row_dimensions[1].height = 22
        kaynak = veri.get(SAYFA_VERI[sayfa]) or {}
        evet_satir = []
        for i, (anahtar, ad, birim, aciklama) in enumerate(alanlar, start=2):
            ws.cell(i, 1, anahtar).fill = _ETIKET
            ws.cell(i, 2, ad)
            deger = kaynak.get(anahtar)
            hucre = ws.cell(i, 3, _deger_yaz(anahtar, deger) if deger is not None else None)
            if anahtar in sarilar:
                hucre.fill = _SARI
            ws.cell(i, 4, birim)
            ws.cell(i, 5, aciklama)
            for col in range(1, 6):
                ws.cell(i, col).border = _INCE
                ws.cell(i, col).alignment = Alignment(vertical="center", wrap_text=True)
            if anahtar in EVET_ANAHTAR:
                evet_satir.append(i)
        if evet_satir:
            _evet_dogrulama(ws, f"C{evet_satir[0]}:C{evet_satir[-1]}")
        ws.column_dimensions["A"].width = 28
        ws.column_dimensions["B"].width = 52
        ws.column_dimensions["C"].width = 22
        ws.column_dimensions["D"].width = 16
        ws.column_dimensions["E"].width = 62
        ws.auto_filter.ref = f"A1:E{1 + len(alanlar)}"
        ws.cell(1, 1).comment = Comment(
            "A sütunundaki anahtarları değiştirmeyin. Yalnızca C sütununu doldurun.",
            "geokontrol",
        )

    for sayfa, kolonlar in TABLO.items():
        ws = wb.create_sheet(sayfa)
        ws.freeze_panes = "A3"
        for col, (anahtar, ad) in enumerate(kolonlar, 1):
            _baslik_hucre(ws.cell(1, col), anahtar)
            hucre = ws.cell(2, col, ad)
            hucre.font = Font(italic=True, color="1F4E79")
            ws.column_dimensions[get_column_letter(col)].width = max(16, len(ad) + 2)
        satirlar = list(veri.get(TABLO_VERI[sayfa]) or [])
        if sayfa == "Bolumler" and not satirlar:
            for kod, ad, _kosul in EK12:
                satirlar.append({"kod": kod, "baslik": ad, "var": None})
        for r, kayit in enumerate(satirlar, start=3):
            for c, (anahtar, _ad) in enumerate(kolonlar, 1):
                ham = kayit.get(anahtar)
                hucre = ws.cell(r, c, _deger_yaz(anahtar, ham) if ham is not None else None)
                hucre.border = _INCE
                if anahtar in sarilar:
                    hucre.fill = _SARI
        if sayfa == "Bolumler":
            _evet_dogrulama(ws, "C3:C40")

    ks = wb.create_sheet("Kaynaklar")
    for col, ad in enumerate(["Kontrol", "Esas kaynak", "Boşlukta yedek", "Karşılaştırma"], 1):
        _baslik_hucre(ks.cell(1, col), ad)
    for i, kayit in enumerate(KAYNAK_TABLOSU, start=2):
        ks.cell(i, 1, kayit["kontrol"])
        ks.cell(i, 2, kayit["esas"])
        ks.cell(i, 3, kayit["yedek"])
        ks.cell(i, 4, kayit["karsilastirma"])
        for col in range(1, 5):
            ks.cell(i, col).alignment = Alignment(wrap_text=True, vertical="top")
    for col, gen in enumerate([36, 55, 55, 42], 1):
        ks.column_dimensions[get_column_letter(col)].width = gen
    ks.row_dimensions[1].height = 22

    if veri.get("pdf_bulgular"):
        ps = wb.create_sheet("PDF_cikarim")
        for col, ad in enumerate(["Anahtar", "Bulunan", "Guven", "Baglam"], 1):
            _baslik_hucre(ps.cell(1, col), ad)
        for i, bulgu in enumerate(veri["pdf_bulgular"], start=2):
            ps.cell(i, 1, bulgu.get("anahtar"))
            ps.cell(i, 2, bulgu.get("deger"))
            ps.cell(i, 3, bulgu.get("guven"))
            ps.cell(i, 4, bulgu.get("baglam"))
            ps.cell(i, 2).fill = _SARI
        ps.column_dimensions["A"].width = 28
        ps.column_dimensions["B"].width = 22
        ps.column_dimensions["D"].width = 80

    yol.parent.mkdir(parents=True, exist_ok=True)
    wb.save(yol)
    return yol


def _kullanim_sayfasi(ws):
    satirlar = [
        "GEOKONTROL — geoteknik etüt raporu hesap kontrolü",
        "",
        "Bu dosyayı doldurup GEOKONTROL penceresinde Excel veri dosyası olarak seçin.",
        "Komut satırından: python -m geokontrol kontrol bu_dosya.xlsx -o kontrol.html",
        "",
        "Nasıl doldurulur",
        "1. Her sayfada A sütunu anahtardır; değiştirmeyin.",
        "2. Skaler sayfalarda yalnızca C (Değer) sütununu doldurun.",
        "3. Tablolarda 1. satır anahtar, 2. satır Türkçe başlıktır. Veriyi 3. satırdan yazın.",
        "4. evet/hayir hücrelerinde listeden seçin.",
        "5. Sarı hücreler PDF'den tahmin edilmiştir; mutlaka kontrol edin.",
        "6. Rapordaki iddia edilen sonuçlar rapor_ ile başlayan satırlara yazılır.",
        "",
        "Esas kaynak sırası: TBDY 2018 ve Bakanlık düzenlemeleri, boşlukta TS EN 1997-1.",
        "Terzaghi, Meyerhof, Hansen ve Vesic yalnızca karşılaştırma kalemidir.",
        "Ayrıntılı eşleme Kaynaklar sayfasındadır.",
        "",
        "Birimler SI: m, kN, kPa, kN/m³. Açı derece.",
    ]
    for i, satir in enumerate(satirlar, 1):
        ws.cell(i, 1, satir)
        if i == 1:
            ws.cell(i, 1).font = Font(bold=True, size=16, color="1F4E79")
    ws.column_dimensions["A"].width = 110


def _coz(anahtar: str, ham):
    if ham is None or ham == "":
        return None
    if anahtar in EVET_ANAHTAR:
        return evet(ham)
    sayisal = sayi(ham)
    if sayisal is not None and anahtar not in {
        "DTS", "BKS", "zemin_sinifi_rapor", "rapor_sinif", "sekil", "yontem",
        "drenaj", "basinc_tanimi", "surtunme_yuzeyi", "temel_tipi", "omur",
        "sistem", "zemin_cinsi", "proje_adi", "il", "ilce", "mahalle", "pafta",
        "ada", "parsel", "rapor_no", "rapor_tarihi", "sondaj", "kod", "baslik",
    }:
        return sayisal
    if anahtar == "DTS":
        return kod_metin(ham)
    return metin(ham)


def oku(yol: str | Path) -> dict:
    wb = load_workbook(Path(yol), data_only=True)
    veri: dict = {}
    for sayfa, hedef in SAYFA_VERI.items():
        if sayfa not in wb.sheetnames:
            continue
        ws = wb[sayfa]
        blok = {}
        for row in ws.iter_rows(min_row=2, values_only=True):
            anahtar = row[0]
            if not anahtar or str(anahtar).startswith("Anahtar"):
                continue
            blok[str(anahtar)] = _coz(str(anahtar), row[2] if len(row) > 2 else None)
        veri[hedef] = blok
    for sayfa, hedef in TABLO_VERI.items():
        if sayfa not in wb.sheetnames:
            continue
        ws = wb[sayfa]
        baslik = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
        anahtarlar = [str(b) if b else "" for b in baslik]
        kayitlar = []
        for row in ws.iter_rows(min_row=3, values_only=True):
            if row is None or all(h is None or h == "" for h in row):
                continue
            # Türkçe başlık satırı 2'de; yine de anahtar tekrarı gelirse atla
            if row[0] and str(row[0]) == anahtarlar[0]:
                continue
            kayit = {}
            bos = True
            for i, anahtar in enumerate(anahtarlar):
                if not anahtar or anahtar == "None":
                    continue
                ham = row[i] if i < len(row) else None
                if ham not in (None, ""):
                    bos = False
                kayit[anahtar] = _coz(anahtar, ham)
            if not bos:
                kayitlar.append(kayit)
        veri[hedef] = kayitlar
    return veri
