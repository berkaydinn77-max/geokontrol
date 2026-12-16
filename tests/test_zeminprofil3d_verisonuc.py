"""Sentetik veri raporu: VeriSonuç Excel → ZeminProfil3D modeli."""

from pathlib import Path

import pytest
from matplotlib.figure import Figure
from openpyxl import Workbook

from zeminprofil3d.cizim import profil_ciz
from zeminprofil3d.oku import saha_oku
from zeminprofil3d.sahne import sahne_hazirla
from zeminprofil3d.schema import ATANMAMIS, YEREL_ETIKET, Secenek

KOK = Path(__file__).resolve().parents[1]
PDF = KOK / "tests" / "fixtures" / "sentetik_veri_raporu.pdf"


def test_sentetik_pdf_verisonuc_profil(tmp_path):
    from verisonuc.ozetle import disa_aktar, ozetle

    rapor, _uyari = ozetle(PDF, onbellek=False)
    excel, _html = disa_aktar(rapor, tmp_path / "cikti")
    saha = saha_oku(excel)
    assert saha.kaynak_turu == "verisonuc"
    assert saha.eksen == "y_kuzey"
    sk1 = next(s for s in saha.sondajlar if s.no == "SK-1")
    assert sk1.y_dogu == pytest.approx(512890.45)
    assert sk1.x_kuzey == pytest.approx(4412345.12)
    assert sk1.kot_m == pytest.approx(912.35)
    assert sk1.yass_m == pytest.approx(4.5)
    sk3 = next(s for s in saha.sondajlar if s.no == "SK-3")
    assert sk3.derinlik_m == pytest.approx(15)
    assert not any(t.sondaj == "SK-3" for t in saha.tabakalar)
    assert "görülmedi" in sk3.not_
    cpt = next(s for s in saha.sondajlar if s.no == "CPT-1")
    assert cpt.koordinat_sistemi == YEREL_ETIKET
    assert cpt.y_dogu is not None
    sup = next(d for d in saha.deneyler if d.tur == "SPT" and d.sondaj == "SK-2" and d.supheli)
    assert sup.parametreler["N"] == pytest.approx(120)
    assert "N" in sup.supheli_alanlar
    assert any(h.yontem == "MASW" and any(s.vs_m_s == pytest.approx(190) for s in h.seviyeler) for h in saha.jeofizik)
    assert any(t.sondaj == "SK-1" and t.sinif == "CL" for t in saha.tabakalar)

    sahne = sahne_hazirla(saha, Secenek(), n=12)
    assert "SK-3" in sahne.konum and "CPT-1" in sahne.konum
    bilgi = profil_ciz(Figure(), sahne, Secenek())
    assert any("SK-1" in b.metin and "SPT" in b.metin for b in bilgi)
    assert any(b.metin.startswith("?") for b in bilgi)
    assert any("MASW" in b.metin or "Jeofizik" in b.metin for b in bilgi)


def test_bos_sondaj_atanmamis(tmp_path):
    wb = Workbook()
    ozet = wb.active
    ozet.title = "Özet"
    ozet["A1"] = "VeriSonuç değerlendirme"
    sondaj = wb.create_sheet("Sondajlar")
    sondaj.append([
        "Sondaj", "Derinlik (m)", "Derinlik bitiş (m)", "Numune", "Sayfa", "Kaynak",
        "Y (m)", "Birim", "İşaret", "Not", "X (m)", "Birim", "İşaret", "Not",
        "Kot (m)", "Birim", "İşaret", "Not",
    ])
    sondaj.append(["SK-1", 10, None, None, 1, "metin", 100, "m", None, None, 200, "m", None, None, 50, "m", None, None])
    su = wb.create_sheet("Su muhtevası")
    su.append([
        "Sondaj", "Derinlik (m)", "Derinlik bitiş (m)", "Numune", "Sayfa", "Kaynak",
        "Su muhtevası", "Birim", "İşaret", "Not",
    ])
    su.append([None, 3, 3.4, None, 5, "metin", 22, "%", "?", "sondaj adı okunamadı"])
    yol = tmp_path / "bos.xlsx"
    wb.save(yol)
    saha = saha_oku(yol)
    deney = next(d for d in saha.deneyler if d.tur == "SU_MUHTEVASI")
    assert deney.sondaj == ATANMAMIS
    assert deney.supheli
    assert any(s.no == ATANMAMIS for s in saha.sondajlar)
    deney.sondaj = "SK-1"
    assert all(d.sondaj == "SK-1" for d in saha.deneyler if d.tur == "SU_MUHTEVASI")
