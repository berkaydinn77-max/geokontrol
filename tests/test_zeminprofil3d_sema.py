"""Veri sözleşmesi."""

import ast
from pathlib import Path

from zeminprofil3d.schema import (
    SOZLESME,
    Deney,
    Saha,
    Sondaj,
    Tabaka,
    dogrula,
    saha_sozluk,
    saha_sozluktan,
)


def test_sozlesme_ve_derinlik():
    assert SOZLESME == "1"
    deney = Deney("SK-1", "RQD", None, 10, 11.5, {"RQD (%)": 70})
    assert deney.orta_derinlik() == 10.75
    nokta = Deney("SK-1", "SPT", 4.5)
    assert nokta.orta_derinlik() == 4.5


def test_sozluk_gidis_donus():
    saha = Saha(
        proje_adi="Deneme",
        sondajlar=[Sondaj("SK-1", y_dogu=1, x_kuzey=2, kot_m=10, derinlik_m=5, yass_m=2)],
        tabakalar=[Tabaka("SK-1", 0, 5, "Kil", "CL", "Kil")],
        deneyler=[Deney("SK-1", "SPT", 1.5, parametreler={"N": 8})],
    )
    geri = saha_sozluktan(saha_sozluk(saha))
    assert geri.proje_adi == "Deneme"
    assert geri.sondajlar[0].y_dogu == 1
    assert geri.tabakalar[0].sinif == "CL"
    assert geri.deneyler[0].parametreler["N"] == 8


def test_yass_uyarisi():
    saha = Saha(sondajlar=[Sondaj("SK-1", derinlik_m=10, yass_m=12, kot_m=1)])
    uyarilar = dogrula(saha)
    assert any("YASS" in u for u in uyarilar)


def test_tkinter_ve_tarayici_ust_seviyede_yok():
    import zeminprofil3d

    kok = Path(zeminprofil3d.__file__).parent
    for dosya in kok.glob("*.py"):
        if dosya.name == "sekme.py":
            continue
        agac = ast.parse(dosya.read_text(encoding="utf-8"))
        for dugum in agac.body:
            if isinstance(dugum, ast.Import):
                adlar = [a.name for a in dugum.names]
            elif isinstance(dugum, ast.ImportFrom):
                adlar = [dugum.module or ""]
            else:
                continue
            for ad in adlar:
                assert not ad.startswith("tkinter")
                assert ad != "webbrowser"
        assert "webbrowser.open" not in dosya.read_text(encoding="utf-8")
