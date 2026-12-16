"""Kontrol bulguları: bayrak, ölçülülük, yerel etiket, Vs30."""

from matplotlib.figure import Figure

from verisonuc.modeller import Deger, Kayit, Rapor
from zeminprofil3d.bellek import saha_sonuctan
from zeminprofil3d.cizim import profil_ciz
from zeminprofil3d.koordinat import yerel_oner
from zeminprofil3d.olcu import supheli_listesi
from zeminprofil3d.sahne import sahne_hazirla
from zeminprofil3d.schema import ATANMAMIS, YEREL_ETIKET, Saha, Secenek, Sondaj


def _deger(alan, deger, guven=100.0, supheli=False, neden=""):
    return Deger(alan, deger, "m", 37, str(deger), guven, supheli, neden)


def _rapor() -> Rapor:
    """veri_raporu_2'deki hatalı satırların birebir karşılığı."""
    return Rapor(
        "veri_raporu_2.pdf",
        224,
        1,
        224,
        {"koordinat_sistemi": "ITRF96_TM3"},
        [
            Kayit("sondaj_liste", "SK-2", 21.0, None, None, 34, {
                "kot": _deger("kot", 12.0),
                "sistem": _deger("sistem", "ITRF96_TM3", neden="datum"),
            }, "ocr"),
            Kayit("sondaj_liste", "SK-2", 90.0, None, None, 35, {}, "ocr"),
            Kayit("zemin", "SK-2", 0.0, 90.0, None, 35, {
                "tanim": Deger("tanim", "ayrışma lejantı", "", 35, "ayrışma", 80),
            }, "ocr"),
            Kayit("spt", "SK-2", 3.0, None, None, 34, {"n": _deger("n", 8)}, "ocr"),
            Kayit("sondaj_liste", "SK-3", 21.0, None, None, 37, {
                "yass": _deger("yass", 83.0, guven=50, supheli=True, neden="sayfa 37"),
                "kot": _deger("kot", 11.5),
                "sistem": _deger("sistem", "ITRF96_TM3"),
            }, "ocr"),
            Kayit("atterberg", None, 1800.0, 18.45, None, 69, {
                "ll": _deger("ll", 58),
            }, "ocr"),
            Kayit("jeofizik", "SK-3", 5.0, 10.0, None, 40, {
                "vs": _deger("vs", 220.0, guven=50, supheli=True, neden="Vs okunamadı"),
            }, "ocr"),
            *[
                Kayit("jeofizik", None, None, None, None, 41, {"vs30": _deger("vs30", hiz)}, "ocr")
                for hiz in (145, 1500, 760, 360, 163)
            ],
        ],
        [],
        [],
        [],
        "rapid",
    )


def test_bayrak_derinlik_yerel_ve_vs30():
    saha = saha_sonuctan(_rapor())
    sk2 = next(s for s in saha.sondajlar if s.no == "SK-2")
    sk3 = next(s for s in saha.sondajlar if s.no == "SK-3")
    assert sk2.derinlik_m == 21
    assert sk3.derinlik_m == 21
    assert sk3.yass_m == 83
    assert sk3.yass_haric
    assert "YASS" in sk3.supheli_alanlar
    assert sk3.guven.get("YASS") == 50
    assert sk2.koordinat_sistemi == YEREL_ETIKET
    assert sk3.koordinat_sistemi == YEREL_ETIKET
    assert saha.koordinat_sistemi == YEREL_ETIKET
    assert any(s.no == ATANMAMIS and s.derinlik_m is None for s in saha.sondajlar)
    ters = next(d for d in saha.deneyler if d.sondaj == ATANMAMIS)
    assert not ters.cizilir and ters.supheli
    assert not any(t.cizilir and t.alt_m == 90 for t in saha.tabakalar)
    seviye = next(s for h in saha.jeofizik for s in h.seviyeler if s.vs_m_s == 220)
    assert seviye.supheli and seviye.guven.get("Vs") == 50 and seviye.cizilir
    assert not any(
        s.ust_m == 0 and s.alt_m == 30 and s.vs_m_s in {145, 1500, 760, 360, 163}
        for h in saha.jeofizik for s in h.seviyeler
    )
    vs30 = [e.deger for h in saha.jeofizik for e in h.etiketler if e.alan == "Vs30"]
    assert sorted(vs30) == [145, 163, 360, 760, 1500]
    metin = "\n".join(supheli_listesi(saha))
    assert "SK-3" in metin and "YASS" in metin and "83" in metin and "güven" in metin
    assert "220" in metin and "1800" in metin and "90" in metin

    sahne = sahne_hazirla(saha, Secenek(), n=8)
    assert "Yerel (koordinat yok)" in sahne.sistem_metni
    assert "ITRF" not in sahne.sistem_metni
    assert sahne.konum["SK-2"].derinlik == 21
    assert ATANMAMIS not in sahne.konum or sahne.konum[ATANMAMIS].derinlik == 0
    fig = Figure()
    bilgi = profil_ciz(fig, sahne, Secenek())
    z0, z1 = fig.axes[0].get_zlim()
    assert z1 - z0 < 80
    assert any("220" in b.metin and b.metin.startswith("?") for b in bilgi)
    assert any("Vs30" in b.metin for b in bilgi)
    assert not any("0" in (b.metin or "") and "30" in (b.metin or "") and "760" in (b.metin or "") and "–" in (b.metin or "") for b in bilgi)


def test_yerel_oner_datum_etiketini_eger():
    kuyu = Sondaj("SK-3", koordinat_sistemi="ITRF96_TM3", derinlik_m=21, kot_m=10)
    yerel_oner([kuyu])
    assert kuyu.y_dogu == 0
    assert kuyu.koordinat_sistemi == YEREL_ETIKET
    saha = Saha(sondajlar=[kuyu], koordinat_sistemi="ITRF96_TM3", dilim=27)
    from zeminprofil3d.olcu import yerel_basligi_duzelt

    yerel_basligi_duzelt(saha)
    sahne = sahne_hazirla(saha, Secenek(), n=6)
    assert sahne.sistem_metni.startswith("Yerel (koordinat yok)")
    assert "ITRF" not in sahne.sistem_metni
