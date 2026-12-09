"""Şablon, VeriSonuç adaptörü ve koordinat."""

from openpyxl import Workbook

from zeminprofil3d.koordinat import tm_dilim, tm_ileri, yerel_oner
from zeminprofil3d.metin import katla, sayi
from zeminprofil3d.oku import koordinat_kaydet, saha_oku
from zeminprofil3d.ornek import ornek_saha, ornek_yaz
from zeminprofil3d.sablon import sablon_yaz
from zeminprofil3d.schema import Sondaj
from zeminprofil3d.verisonuc import sablon_mu


def test_sayi_virgul():
    assert sayi("12,5") == 12.5
    assert sayi("1.234,5") == 1234.5
    assert sayi("") is None
    assert katla("Y (Doğu, m)") == "ydogum"
    assert katla("Özdirenç (ohm.m)") == "ozdirencohmm"


def test_tm_merkez_meridyen_dogu_500000():
    y, x = tm_ileri(39.0, 33.0, 33, "grs80")
    assert abs(y - 500_000) < 0.05
    assert 4_200_000 < x < 4_500_000
    y2, _x2 = tm_ileri(39.0, 33.01, 33, "grs80")
    assert y2 > y
    assert tm_dilim(32.85) == 33


def test_sablon_gidis_donus(tmp_path):
    yol = tmp_path / "ornek.xlsx"
    ornek_yaz(yol)
    from openpyxl import load_workbook

    assert sablon_mu(load_workbook(yol))
    saha = saha_oku(yol)
    assert saha.kaynak_turu == "sablon"
    assert saha.proje_adi.startswith("Örnekparsel")
    assert len(saha.sondajlar) == 6
    assert {s.no for s in saha.sondajlar} == {f"SK-{i}" for i in range(1, 7)}
    assert all(s.y_dogu and s.y_dogu > 1000 for s in saha.sondajlar)
    assert saha.sondajlar[0].y_dogu < saha.sondajlar[0].x_kuzey
    assert len(saha.tabakalar) == 24
    spt = [d for d in saha.deneyler if d.tur == "SPT"]
    assert len(spt) >= 30
    assert any(d.tur == "ATTERBERG" for d in saha.deneyler)
    assert any(d.tur == "RQD" for d in saha.deneyler)
    yontem = {h.yontem for h in saha.jeofizik}
    assert yontem == {"MASW", "Elektrik"}
    assert sum(1 for h in saha.jeofizik if h.yontem == "MASW") == 2
    ilk = next(d for d in spt if d.sondaj == "SK-1" and d.derinlik_m == 1.5)
    assert ilk.parametreler["N"] == 4 or int(ilk.parametreler["N"]) >= 4


def test_koordinat_geri_yazilir(tmp_path):
    yol = tmp_path / "saha.xlsx"
    sablon_yaz(yol, ornek_saha())
    saha = saha_oku(yol)
    saha.sondajlar[0].y_dogu = 111.25
    saha.sondajlar[0].kot_m = 900.5
    saha.sondajlar[0].koordinat_sistemi = "lokal"
    koordinat_kaydet(saha)
    geri = saha_oku(yol)
    sk1 = next(s for s in geri.sondajlar if s.no == "SK-1")
    assert sk1.y_dogu == 111.25
    assert sk1.kot_m == 900.5
    assert sk1.koordinat_sistemi == "lokal"
    assert len(geri.deneyler) == len(saha.deneyler)


def test_verisonuc_takma_ad(tmp_path):
    wb = Workbook()
    ozet = wb.active
    ozet.title = "Özet"
    ozet.append(["Kuyu", "Y (Doğu, m)", "X (Kuzey, m)", "Kot (m)", "Derinlik (m)", "YASS (m)"])
    ozet.append(["SK-1", 500100, 4420000, 100, 15, "4,5"])
    ozet.append(["SK-2", 500120, 4420010, 101, 16, 5])
    tabaka = wb.create_sheet("Tabakalar")
    tabaka.append(["Sondaj", "Üst (m)", "Alt (m)", "Tanım", "USCS"])
    tabaka.append(["SK-1", 0, 5, "Kil", "CL"])
    tabaka.append(["SK-1", 5, 15, "Kum", "SM"])
    tabaka.append(["SK-2", 0, 16, "Kil", "CL"])
    spt = wb.create_sheet("SPT")
    spt.append(["Kuyu", "Derinlik", "SPT-N", "N60"])
    spt.append(["SK-1", 1.5, 8, 9])
    spt.append(["SK-2", "3,0", 12, 13])
    su = wb.create_sheet("Su Muhtevası")
    su.append(["Sondaj No", "Derinlik (m)", "w (%)"])
    su.append(["SK-1", 2, 28])
    kaynak = wb.create_sheet("Kaynak")
    kaynak.append(["dosya", "sayfa"])
    kaynak.append(["rapor.pdf", 4])
    yol = tmp_path / "verisonuc.xlsx"
    wb.save(yol)
    saha = saha_oku(yol)
    assert saha.kaynak_turu == "verisonuc"
    assert {s.no for s in saha.sondajlar} == {"SK-1", "SK-2"}
    sk1 = next(s for s in saha.sondajlar if s.no == "SK-1")
    assert sk1.yass_m == 4.5
    assert sk1.y_dogu == 500100
    assert len(saha.tabakalar) == 3
    spt_kayit = [d for d in saha.deneyler if d.tur == "SPT"]
    assert len(spt_kayit) == 2
    assert spt_kayit[0].parametreler["SPT-N"] == 8
    assert any(d.tur == "SU_MUHTEVASI" and d.parametreler["w (%)"] == 28 for d in saha.deneyler)
    assert all("rapor.pdf" not in (d.sayfa or "") for d in saha.deneyler)


def test_yerel_izgara_yalniz_hepsi_bosken():
    sondajlar = [Sondaj("A", derinlik_m=5), Sondaj("B", derinlik_m=6)]
    uyari = yerel_oner(sondajlar)
    assert sondajlar[0].y_dogu == 0
    assert sondajlar[1].x_kuzey == 15 or sondajlar[1].y_dogu == 15
    assert uyari
    karisik = [Sondaj("A", y_dogu=1, x_kuzey=2), Sondaj("B")]
    yerel_oner(karisik)
    assert karisik[1].y_dogu is None
