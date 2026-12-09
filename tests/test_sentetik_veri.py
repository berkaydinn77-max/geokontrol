"""Sentetik veri raporu PDF'si. Gerçek saha verisi değildir."""

from pathlib import Path

import pymupdf

from geokontrol.capraz import sentetik_geoteknik_kabulleri
from geokontrol.io.pdf_oku import oku_veri_raporu
from geokontrol.motor import kontrol_et
from geokontrol.sonuc import DURUM_KALDI
from geokontrol.yazi import font_yolu


def _yaz(yol: Path) -> None:
    doc = pymupdf.open()
    sayfa = doc.new_page()
    sayfa.insert_font(fontname="dj", fontfile=str(font_yolu()))
    sayfa.insert_text(
        (50, 72),
        "ORNEK SENTETİK VERİ RAPORU — gerçek saha ölçüsü değildir",
        fontname="dj", fontsize=14,
    )
    govde = (
        "ORNEK-SK1 6.0 m N = 18\n"
        "Doğal birim hacim ağırlık: 17.5\n"
        "Kohezyon: 12\n"
        "İçsel sürtünme: 24\n"
        "cu: 45\n"
        "YASS: 4.5\n"
        "Vs 0 m kalınlık 10 m 180\n"
        "Vs 10 m kalınlık 20 m 320\n"
    )
    sayfa.insert_text((50, 110), govde, fontname="dj", fontsize=12)
    doc.save(yol)
    doc.close()


def test_sentetik_pdf_capraz(tmp_path):
    pdf = tmp_path / "ORNEK_sentetik_veri_raporu.pdf"
    _yaz(pdf)
    ham = oku_veri_raporu(pdf)
    assert ham["veri_spt"] and ham["veri_spt"][0]["N"] == 18
    assert ham["veri_lab"][0]["phi_derece"] == 24
    assert ham["veri_yass"][0]["yass_m"] == 4.5
    assert len(ham["veri_vs"]) == 2
    geo = sentetik_geoteknik_kabulleri()
    geo["veri_spt"] = ham["veri_spt"]
    geo["veri_lab"] = ham["veri_lab"]
    geo["veri_vs"] = ham["veri_vs"]
    geo["veri_yass"] = ham["veri_yass"]
    kalem = kontrol_et(geo)
    assert any(k.kod == "phi_lab_sinir" and k.durum == DURUM_KALDI for k in kalem)
    assert not any(k.kod == "veri_raporu_yok" for k in kalem)
