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


def test_sayfa35_sikilik_lejanti_kuyu_boyu_olmaz():
    """Sayfa 35: N 0-4 / 5-10 / 11-30 ve ayrışma yüzdeleri kuyu boyu değildir.

    SK-3'ün 21 m logu ve SK-1'in gerçek SPT kotu durur.
    """
    sikilik = [
        (0, "N 0-4 Çok Gevşek"),
        (10, "N 5-10 Gevşek"),
        (20, "N 11-30 Orta Sıkı"),
    ]
    ayrisma = [
        (25, "25–35 % Az ayrışmış"),
        (35, "35–50 % Orta ayrışmış"),
        (50, "50–75 % Çok ayrışmış"),
        (75, "75–90 % Çok ayrışmış"),
        (90, "90–100 % Tamamen Ayrışmış"),
        (100, "100 % Tamamen Ayrışmış"),
    ]
    kirik = [
        (3.0, "FA 3"),
        (None, "g İni"),
        (7.0, "i i ; i 7"),
    ]
    kayitlar = []
    for der, yazi in sikilik + ayrisma:
        kayitlar.append(Kayit("sondaj_liste", "SK-2", float(der), None, None, 35, {
            "tanim": Deger("tanim", yazi, "", 35, yazi, 80),
        }, "ocr"))
    for der, yazi in kirik:
        kayitlar.append(Kayit("sondaj_liste", "SK-2", der, None, None, 35, {
            "tanim": Deger("tanim", yazi, "", 35, yazi, 40),
        }, "ocr"))
    kayitlar.append(Kayit("sondaj_liste", "SK-3", 21.0, None, None, 34, {
        "kot": _deger("kot", 11),
    }, "ocr"))
    kayitlar.append(Kayit("spt", "SK-3", 6.0, None, None, 34, {"n": _deger("n", 14)}, "ocr"))
    kayitlar.append(Kayit("spt", "SK-1", 4.5, None, None, 33, {"n": _deger("n", 9)}, "ocr"))
    kayitlar.append(Kayit("spt", "SK-1", 7.5, None, None, 33, {"n": _deger("n", 16)}, "ocr"))
    rapor = Rapor("ozet_soguk.json", 224, 1, 224, {}, kayitlar, [], [], [], "tesseract")
    saha = saha_sonuctan(rapor)
    sk2 = next(s for s in saha.sondajlar if s.no == "SK-2")
    sk3 = next(s for s in saha.sondajlar if s.no == "SK-3")
    sk1 = next(s for s in saha.sondajlar if s.no == "SK-1")
    assert sk2.derinlik_m is None
    assert sk3.derinlik_m == 21
    assert sk1.derinlik_m == 7.5
    neden = " ".join(sk2.notlar)
    for der in (0, 10, 20, 25, 35, 50, 75, 90, 100):
        assert f"{der:g}" in neden
    assert "sıkılık" in neden and "20" in neden
    assert "Derinlik 7 m okuma parçası" in neden
    assert "Derinlik 3 m okuma parçası" in neden
    assert "son deney" in " ".join(sk1.notlar)
    sahne = sahne_hazirla(saha, Secenek(), n=8)
    assert sahne.konum["SK-2"].derinlik == 0
    assert sahne.konum["SK-3"].derinlik == 21
    assert sahne.konum["SK-1"].derinlik == 7.5
    fig = Figure()
    profil_ciz(fig, sahne, Secenek())
    z0, _z1 = fig.axes[0].get_zlim()
    assert z0 > -40

    yalniz = Rapor("lejant.json", 1, 1, 1, {}, [
        Kayit("sondaj_liste", "SK-2", 90.0, None, None, 35, {
            "tanim": Deger("tanim", "90–100 % Tamamen Ayrışmış", "", 35, "lejant", 70),
        }, "ocr"),
        Kayit("zemin", "SK-2", 25.0, 50.0, None, 35, {
            "tanim": Deger("tanim", "25–50 % Az ayrışmış", "", 35, "lejant", 70),
        }, "ocr"),
    ], [], [], [], "tesseract")
    saha2 = saha_sonuctan(yalniz)
    sk = next(s for s in saha2.sondajlar if s.no == "SK-2")
    assert sk.derinlik_m is None
    assert "Derinlik" in sk.supheli_alanlar
    sahne2 = sahne_hazirla(saha2, Secenek(), n=6)
    assert sahne2.konum["SK-2"].derinlik == 0
    fig2 = Figure()
    profil_ciz(fig2, sahne2, Secenek())
    alt, _ust = fig2.axes[0].get_zlim()
    assert alt > -30


def test_ozet_soguk_sayfa35_kirik_derinlik_kuyu_boyu_olmaz():
    """Gerçek ozet_soguk satırları. Not «Sayısal seviye yok.» kırığı gizlemez."""
    kayitlar = [
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 3.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "FA 3", "birim": "", "guven": 28.0, "supheli": True, "isaret": "?", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 5.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "g İni", "birim": "", "guven": 29.0, "supheli": True, "isaret": "?", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 7.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "i i ; i 7", "birim": "", "guven": 41.0, "supheli": True, "isaret": "?", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 0.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "N 04 Çok Gevşek", "birim": "", "guven": 80, "supheli": False, "isaret": "", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 10.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "N 5-10 Gevşek", "birim": "", "guven": 80, "supheli": False, "isaret": "", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 20.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "N 11-30 Orta Sıkı", "birim": "", "guven": 80, "supheli": False, "isaret": "", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 35.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "N 31-50 Sıkı", "birim": "", "guven": 80, "supheli": False, "isaret": "", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 25.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "\" Az Ayrışmış", "birim": "", "guven": 36.0, "supheli": True, "isaret": "?", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 50.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "a Orta Ayrışmış", "birim": "", "guven": 38.0, "supheli": True, "isaret": "?", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 75.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "Vv Çok Ayrışmış", "birim": "", "guven": 72.0, "supheli": False, "isaret": "", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "sondaj_liste", "sondaj": "SK-2", "derinlik_m": 90.0, "derinlik_bit_m": None, "numune": None, "sayfa": 35, "degerler": {"yass": {"deger": "v Tamamen Ayrışmış", "birim": "", "guven": 75.0, "supheli": False, "isaret": "", "sayfa": 35, "neden": "Sayısal seviye yok."}}},
        {"deney": "presiyometre", "sondaj": "SK-3", "derinlik_m": 21.0, "derinlik_bit_m": None, "numune": None, "sayfa": 160, "degerler": {"plimit": {"deger": 600.16698, "birim": "kPa", "guven": 95.0, "supheli": False, "isaret": "", "sayfa": 160, "neden": "kg/cm² → kPa (×98,0665)"}}},
    ]
    saha = saha_sonuctan({"kayitlar": kayitlar})
    sk2 = next(s for s in saha.sondajlar if s.no == "SK-2")
    sk3 = next(s for s in saha.sondajlar if s.no == "SK-3")
    assert sk2.derinlik_m is None
    assert sk3.derinlik_m == 21
    neden = " ".join(sk2.notlar)
    assert "Derinlik 7 m okuma parçası" in neden
    assert "Derinlik 3 m okuma parçası" in neden
    assert "Derinlik 5 m okuma parçası" in neden
    sahne = sahne_hazirla(saha, Secenek(), n=8)
    assert sahne.konum["SK-2"].derinlik == 0
    assert sahne.konum["SK-3"].derinlik == 21


def test_guven_ekrandaki_sayinin_guvenidir():
    from zeminprofil3d.gui import _hucre_bayrak
    from zeminprofil3d.metin import tr_sayi
    from zeminprofil3d.olcu import supheli_listesi
    from zeminprofil3d.schema import Sondaj

    kayitlar = [
        Kayit("sondaj_liste", "SK-3", 21.0, None, None, 37, {
            "yass": _deger("yass", 83.0, guven=45, supheli=True, neden="YASS sayfa 37"),
            "kot": _deger("kot", 11),
        }, "ocr"),
        Kayit("sondaj_liste", "SK-3", 21.0, None, None, 37, {
            "yass": Deger("yass", "Çok Ayrışmış kil", "", 37, "Çok Ayrışmış", 67, True, "YASS Çok Ayrışmış"),
        }, "ocr"),
        Kayit("sondaj_liste", "SK-2", 21.0, None, None, 34, {
            "y": _deger("y", 2.0, guven=60, supheli=True, neden="Y koordinatı 2,0"),
            "kot": _deger("kot", 12),
        }, "ocr"),
        Kayit("sondaj_liste", "SK-2", 21.0, None, None, 34, {
            "y": _deger("y", 832832.0, guven=37, supheli=True, neden="Y koordinatı 832832"),
            "yass": _deger("yass", 27091770.0, guven=38, supheli=True, neden="YASS koordinat karıştı"),
        }, "ocr"),
    ]
    rapor = Rapor("ozet_soguk.json", 224, 1, 224, {}, kayitlar, [], [], [], "tesseract")
    saha = saha_sonuctan(rapor)
    sk3 = next(s for s in saha.sondajlar if s.no == "SK-3")
    sk2 = next(s for s in saha.sondajlar if s.no == "SK-2")
    assert sk3.yass_m == 83
    assert sk3.guven.get("YASS") == 45
    assert sk2.y_dogu == 15
    assert "Y" not in sk2.guven
    assert "X" not in sk2.guven
    assert "Y" not in sk2.supheli_alanlar
    hucre = _hucre_bayrak(sk2, "Y", sk2.y_dogu, tr_sayi)
    assert "37" not in hucre
    assert "güven" not in hucre
    metin = "\n".join(supheli_listesi(saha))
    yass = next(s for s in metin.splitlines() if "SK-3" in s and "YASS" in s)
    assert "45" in yass
    assert "67" not in yass
    sk2_yass = "\n".join(s for s in metin.splitlines() if "SK-2" in s and "YASS" in s)
    assert "27091770" in sk2_yass
    assert "kuyudan derin" in sk2_yass
    assert "sahneye çizilmedi" in sk2_yass
    assert "büyük" in sk2_yass

    elle = Sondaj(
        "SK-2",
        y_dogu=15,
        x_kuzey=0,
        yass_m=27091770,
        supheli=True,
        supheli_alanlar=["Y", "YASS"],
        notlar=["Y koordinatı 832832", "YASS koordinat karıştı"],
        guven={"Y": 37, "YASS": 38},
    )
    satirlar = supheli_listesi(Saha(sondajlar=[elle]))
    y_satir = next(s for s in satirlar if "· Y ·" in s or s.startswith("? SK-2 · Y "))
    yass_satir = next(s for s in satirlar if "YASS" in s)
    assert "koordinat karıştı" not in y_satir
    assert "koordinat karıştı" in yass_satir
    assert "832832" not in yass_satir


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
