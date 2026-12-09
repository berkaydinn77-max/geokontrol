"""Sentetik veri raporu. Gerçek sondaj değildir.

Hem testler hem tests/fixtures/sentetik_veri_raporu.pdf bu fonksiyonla üretilir.
"""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

KOK = Path(__file__).resolve().parents[1]
FONT = KOK / "src" / "geokontrol" / "yazi" / "DejaVuSans.ttf"
FONT_K = KOK / "src" / "geokontrol" / "yazi" / "DejaVuSans-Bold.ttf"

# Su muhtevası: (180-156)/(156-70)*100 = 27.907
SU_IYI = {
    "sondaj": "SK-1", "derinlik": (3.0, 3.45),
    "kap": 70.0, "yas": 180.0, "kuru": 156.0, "w": 27.91,
}
SU_KOTU_W = 40.0  # aynı ağırlıklar, w yanlış


def _pdf() -> FPDF:
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=14)
    pdf.add_font("DejaVu", "", str(FONT))
    pdf.add_font("DejaVu", "B", str(FONT_K))
    return pdf


def _baslik(pdf: FPDF, metin: str) -> None:
    pdf.set_font("DejaVu", "B", 13)
    pdf.set_x(pdf.l_margin)
    pdf.cell(0, 8, metin, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    pdf.set_font("DejaVu", size=9)


def _yazi(pdf: FPDF, metin: str) -> None:
    pdf.set_font("DejaVu", size=10)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 5, metin)
    pdf.ln(1)


def _tablo(pdf: FPDF, satirlar: list[list[str]]) -> None:
    pdf.set_font("DejaVu", size=8)
    with pdf.table(width=190, borders_layout="ALL", line_height=6) as tablo:
        for satir in satirlar:
            row = tablo.row()
            for hucre in satir:
                row.cell(str(hucre))
    pdf.ln(2)


def uret(yol: str | Path) -> Path:
    yol = Path(yol)
    pdf = _pdf()
    pdf.add_page()
    _baslik(pdf, "ZEMİN VE TEMEL ETÜDÜ VERİ RAPORU")
    _yazi(pdf, "Proje adı: Sentetik Konut (gerçek ölçüm değildir)")
    _yazi(pdf, "Rapor no: VR-SENTETIK-001")
    _yazi(pdf, "Oturum alanı: 840 m²")
    _yazi(pdf, "Bu dosya VeriSonuç denemesidir. Arazi ölçüsü yoktur.")

    pdf.add_page()
    _baslik(pdf, "Sondaj kuyuları")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Koordinat Y", "Koordinat X", "Kot (m)", "YASS (m)"],
        ["SK-1", "18,00", "4412345,12", "512890,45", "912,35", "4,50"],
        ["SK-2", "12,00", "4412360,80", "512905,10", "911,80", "3,20"],
        ["SK-3", "15,00", "4412388,00", "512940,22", "910,10", "görülmedi"],
    ])

    pdf.add_page()
    _baslik(pdf, "Zemin tanımları")
    _yazi(pdf, "SK-1 sondajının 2,50-7,00 metre arasında kahverengi yüksek plastisiteli kil (CH) birimi gözlenmiştir.")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Zemin tanımı", "USCS"],
        ["SK-1", "0,00-2,50", "Kahverengi siltli kil", "CL"],
        ["SK-1", "12,00-18,00", "Ayrışmış kiltaşı", ""],
        ["SK-2", "0,00-6,00", "Siltli kum", "SM"],
    ])

    pdf.add_page()
    _baslik(pdf, "Standart penetrasyon deneyi (SPT)")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "0-15", "15-30", "30-45", "N", "N60", "N1,60"],
        ["SK-1", "1,50", "2", "3", "4", "7", "8", "12"],
        ["SK-1", "3,00", "4", "5", "6", "11", "13", "15"],
        ["SK-1", "4,50", "5", "7", "8", "15", "17", "18"],
        ["SK-1", "6,00", "6", "8", "9", "17", "19", "20"],
        ["SK-1", "7,50", "4", "6", "7", "13", "15", "16"],
        ["SK-1", "9,00", "8", "10", "12", "22", "25", "22"],
        ["SK-1", "10,50", "10", "14", "16", "30", "34", "28"],
        ["SK-1", "12,00", "15", "18", "22", "40", "45", "32"],
        ["SK-2", "1,50", "3", "4", "4", "8", "9", "11"],
        ["SK-2", "3,00", "4", "5", "6", "11", "12", "14"],
        ["SK-2", "4,50", "5", "6", "7", "13", "14", "16"],
        ["SK-2", "6,00", "6", "7", "8", "15", "16", "18"],
        ["SK-2", "9,00", "8", "9", "10", "19", "20", "21"],
        ["SK-2", "10,50", "40", "60", "60", "120", "130", "90"],
    ])

    pdf.add_page()
    _baslik(pdf, "Su muhtevası tayini rapor formu")
    _yazi(pdf, "Deney standardı: TS EN ISO 17892-1")
    _tablo(pdf, [
        ["Sondaj No", "Örnek tipi", "Derinlik (m)", "Kap no", "Kap ağırlığı (g)", "Kap+yaş (g)", "Kap+kuru (g)", "Su muhtevası (%)"],
        ["SK-1", "KAROT", "3,00-3,45", "12", "70,00", "180,00", "156,00", "27,91"],
        ["SK-1", "KAROT", "6,00-6,45", "14", "70,00", "180,00", "156,00", "40,00"],
    ])

    pdf.add_page()
    _baslik(pdf, "Doğal birim hacim ağırlık ve özgül ağırlık")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Doğal birim hacim ağırlık (kN/m3)", "Özgül ağırlık Gs"],
        ["SK-1", "3,00-3,45", "18,60", "2,72"],
        ["SK-2", "2,00-2,45", "1,86 g/cm3", "1,10"],
    ])

    pdf.add_page()
    _baslik(pdf, "Elek analizi ve hidrometre")
    _yazi(pdf, "Çakıl miktarı % ve kum miktarı % ile ince miktarı özeti. TS EN ISO 17892-4.")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Çakıl (%)", "Kum (%)", "İnce dane (%)", "Silt (%)", "Kil (%)"],
        ["SK-1", "3,00-3,45", "2", "35", "63", "40", "22"],
        ["SK-2", "2,00-2,45", "40", "40", "30", "18", "12"],
    ])

    pdf.add_page()
    _baslik(pdf, "Atterberg kıvam limitleri")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Likit limit", "Plastik limit", "Plastisite indisi", "USCS"],
        ["SK-1", "3,00-3,45", "62", "28", "34", "CH"],
        ["SK-1", "6,00-6,45", "48", "22", "30", "CL"],
        ["SK-2", "4,00-4,45", "55", "40", "15", "CH"],
    ])

    pdf.add_page()
    _baslik(pdf, "Serbest basınç deneyi")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Serbest basınç qu (kg/cm2)"],
        ["SK-1", "3,00-3,45", "1,20"],
    ])

    pdf.add_page()
    _baslik(pdf, "Üç eksenli basınç deneyi")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Deney türü", "c (kPa)", "φ (°)", "cu (kPa)"],
        ["SK-1", "3,00-3,45", "UU", "", "0", "45"],
        ["SK-1", "3,00-3,45", "CU", "12", "22", ""],
        ["SK-2", "4,50-4,95", "CD", "8", "31", ""],
    ])

    pdf.add_page()
    _baslik(pdf, "Kesme kutusu deneyi")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "c (kPa)", "φ (°)", "c rezidüel (kPa)", "φ rezidüel (°)"],
        ["SK-1", "3,00-3,45", "10", "21", "4", "14"],
    ])

    pdf.add_page()
    _baslik(pdf, "Konsolidasyon, şişme ve permeabilite")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Cc", "Cr", "e0", "σ′p (kPa)", "mv (m2/kN)", "Şişme basıncı (kPa)", "Şişme yüzdesi (%)", "Permeabilite k"],
        ["SK-1", "3,00-3,45", "0,32", "0,06", "0,81", "160", "0,00022", "85", "3,4", "2,4x10^-8 cm/s"],
    ])

    pdf.add_page()
    _baslik(pdf, "Kaya mekaniği — tek eksenli basınç ve nokta yükleme")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "TCR (%)", "SCR (%)", "RQD (%)", "Ayrışma", "Tek eksenli (MPa)", "Is(50) (MPa)"],
        ["SK-3", "8,00-9,00", "78", "55", "42", "W3 orta ayrışmış", "18,4", "1,6"],
    ])

    pdf.add_page()
    _baslik(pdf, "Jeofizik — MASW, ReMi, sismik kırılma, elektrik özdirenç")
    _yazi(pdf, "Vs30 = 332 m/s (raporda yazılı değer, yeniden hesaplanmadı).")
    _tablo(pdf, [
        ["Yöntem", "Derinlik (m)", "Vs (m/s)", "Vp (m/s)", "Özdirenç (ohm.m)"],
        ["MASW", "0-5", "190", "480", ""],
        ["MASW", "5-12", "280", "720", ""],
        ["MASW", "12-30", "460", "1400", ""],
        ["ReMi", "0-30", "305", "", ""],
        ["Sismik", "0-4", "", "450", ""],
        ["DES", "0-3", "", "", "45"],
    ])

    pdf.add_page()
    _baslik(pdf, "Kimyasal analiz")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Ortam", "SO4", "Cl", "pH"],
        ["SK-1", "4,50", "yeraltı suyu", "280 mg/L", "95 mg/L", "7,4"],
        ["SK-2", "3,00", "zemin", "0,12 %", "0,04 %", "8,1"],
    ])

    pdf.add_page()
    _baslik(pdf, "CPT koni penetrasyon deneyi")
    _yazi(pdf, "Sondaj No: CPT-1")
    _tablo(pdf, [
        ["Derinlik (m)", "qc (MPa)", "fs (kPa)", "Rf (%)"],
        ["0,50", "1,2", "40", "3,3"],
        ["1,00", "1,8", "55", "3,1"],
        ["2,00", "3,5", "80", "2,3"],
    ])

    pdf.add_page()
    _baslik(pdf, "Presiyometre deney sonuçları")
    _tablo(pdf, [
        ["Sondaj No", "Derinlik (m)", "Limit basınç (kg/cm2)", "Net limit basınç (kg/cm2)", "Elastisite modülü (kg/cm2)"],
        ["SK-1", "3,00", "4,01", "1,81", "13,90"],
        ["SK-1", "6,00", "5,21", "3,01", "33,05"],
    ])

    pdf.add_page()
    _baslik(pdf, "Kalibrasyon sertifikası")
    _tablo(pdf, [
        ["Cihaz", "Sertifika no", "Okuma"],
        ["Basınç ölçer", "KAL-2026-14", "1,00"],
        ["Terazi", "KAL-2026-15", "200,00"],
    ])

    yol.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(yol))
    return yol


if __name__ == "__main__":
    hedef = KOK / "tests" / "fixtures" / "sentetik_veri_raporu.pdf"
    print(uret(hedef))
