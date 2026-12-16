"""VeriSonuç: sayı, sınıflama, sentetik PDF, Excel/HTML, pencere içe aktarımı."""

from __future__ import annotations

import inspect

import pytest

from verisonuc.birimler import birim_donustur, derinlik_aralik, sayi
from verisonuc.dogrula import dogrula_kayit
from verisonuc.modeller import Deger, Kayit
from verisonuc.sinifla import sinif_bul


def test_sayi_virgul_ve_bilimsel():
    assert sayi("27,91") == pytest.approx(27.91)
    assert sayi("1.234,50") == pytest.approx(1234.50)
    assert abs(sayi("2,4x10^-8") - 2.4e-8) < 1e-12
    assert sayi("NP") is None
    a, b = derinlik_aralik("0 75-1,50")
    assert a == pytest.approx(0.75)
    assert b == pytest.approx(1.50)


def test_birim_kgcm2():
    deger, birim, notu = birim_donustur("qu", 1.2, "1,20", "serbest basınç qu (kg/cm2)")
    assert birim == "kPa"
    assert deger == pytest.approx(1.2 * 98.0665)
    assert "98" in notu


def test_sinif_basliklari():
    assert sinif_bul("SU MUHTEVASI TAYİNİ RAPOR FORMU\nSondaj No")[0] == "su"
    assert sinif_bul("DANE BOYU DAĞILIMI RAPOR FORMU")[0] == "elek"
    assert sinif_bul("ATTERBERG KIVAM LİMİTLERİ")[0] == "atterberg"
    assert sinif_bul("PRESİYOMETRE DENEY SONUÇLARI")[0] == "presiyometre"
    assert sinif_bul("APLIKASYON KROKİSİ 3517 NOLU")[0] == "kroki"
    assert sinif_bul("İÇİNDEKİLER\n1. Giriş ........ 3\nSPT deneyleri")[0] == "icindekiler"


def test_su_dogrulama_ve_onarim():
    iyi = Kayit("su", "SK-1", 3, 3.45, "12", 1, {
        "kap_g": Deger("kap_g", 70, "g", 1),
        "kap_yas": Deger("kap_yas", 180, "g", 1),
        "kap_kuru": Deger("kap_kuru", 156, "g", 1),
        "w": Deger("w", 27.91, "%", 1),
    })
    dogrula_kayit(iyi)
    assert not iyi.degerler["w"].supheli
    assert "doğrulandı" in iyi.degerler["w"].neden

    kotu = Kayit("su", "SK-1", 6, 6.45, "14", 1, {
        "kap_g": Deger("kap_g", 70, "g", 1),
        "kap_yas": Deger("kap_yas", 180, "g", 1),
        "kap_kuru": Deger("kap_kuru", 156, "g", 1),
        "w": Deger("w", 40, "%", 1),
    })
    dogrula_kayit(kotu)
    assert kotu.degerler["w"].supheli

    onar = Kayit("su", "SK-1", 3, None, None, 1, {
        "kap_g": Deger("kap_g", 700, "g", 1, guven=60),
        "kap_yas": Deger("kap_yas", 180, "g", 1),
        "kap_kuru": Deger("kap_kuru", 156, "g", 1),
        "w": Deger("w", 27.91, "%", 1),
    })
    dogrula_kayit(onar)
    assert onar.degerler["kap_g"].deger == pytest.approx(70)
    assert onar.degerler["w"].supheli  # onarım yine kontrol ister


def _rapor(tmp_path):
    from tests.sentetik_veri_uret import uret
    from verisonuc.ozetle import ozetle
    pdf = uret(tmp_path / "sentetik.pdf")
    rapor, _uyari = ozetle(pdf, onbellek=False)
    return rapor


def test_sentetik_sondaj_spt_su(tmp_path):
    rapor = _rapor(tmp_path)
    sondaj = {k.sondaj for k in rapor.kayitlar if k.deney == "sondaj_liste"}
    assert sondaj >= {"SK-1", "SK-2", "SK-3"}
    sk1 = next(k for k in rapor.kayitlar if k.deney == "sondaj_liste" and k.sondaj == "SK-1")
    assert sk1.degerler["yass"].deger == pytest.approx(4.5)
    assert sk1.sayfa >= 1
    y3 = next(k for k in rapor.kayitlar if k.deney == "sondaj_liste" and k.sondaj == "SK-3")
    assert isinstance(y3.degerler["yass"].deger, str)

    spt = [k for k in rapor.kayitlar if k.deney == "spt" and k.sondaj == "SK-1" and k.derinlik_m == pytest.approx(1.5)]
    assert spt
    assert spt[0].degerler["n"].deger == pytest.approx(7)
    assert spt[0].degerler["n60"].deger == pytest.approx(8)
    assert spt[0].degerler["n160"].deger == pytest.approx(12)
    assert any(
        k.deney == "spt" and k.degerler.get("n") and k.degerler["n"].deger == pytest.approx(120)
        and k.degerler["n"].supheli
        for k in rapor.kayitlar
    )


def test_sentetik_laboratuvar(tmp_path):
    rapor = _rapor(tmp_path)
    su = [k for k in rapor.kayitlar if k.deney == "su" and k.derinlik_m == pytest.approx(3)]
    assert su
    assert su[0].degerler["w"].deger == pytest.approx(27.91)
    assert not su[0].degerler["w"].supheli
    kotu = [k for k in rapor.kayitlar if k.deney == "su" and k.derinlik_m == pytest.approx(6)]
    assert kotu and kotu[0].degerler["w"].supheli

    qu = next(k for k in rapor.kayitlar if k.deney == "serbest")
    assert qu.degerler["qu"].deger == pytest.approx(1.2 * 98.0665, rel=1e-3)
    assert "kPa" in qu.degerler["qu"].neden or qu.degerler["qu"].birim == "kPa"

    uu = [k for k in rapor.kayitlar if k.deney == "uc_eksenli" and k.degerler.get("cu")]
    assert any(k.degerler["cu"].deger == pytest.approx(45) for k in uu)
    kesme = next(k for k in rapor.kayitlar if k.deney == "kesme")
    assert kesme.degerler["c"].deger == pytest.approx(10)
    assert kesme.degerler["phi_rez"].deger == pytest.approx(14)

    kons = next(k for k in rapor.kayitlar if k.deney == "konsolidasyon")
    assert kons.degerler["cc"].deger == pytest.approx(0.32)
    assert kons.degerler["e0"].deger == pytest.approx(0.81)
    sisme = next(k for k in rapor.kayitlar if k.deney == "sisme")
    assert sisme.degerler["sisme_basinc"].deger == pytest.approx(85)
    perm = next(k for k in rapor.kayitlar if k.deney == "permeabilite")
    assert perm.degerler["k"].deger == pytest.approx(2.4e-8, rel=1e-6)

    elek_kotu = [k for k in rapor.kayitlar if k.deney == "elek" and k.sondaj == "SK-2"]
    assert elek_kotu and elek_kotu[0].degerler["ince"].supheli
    at = [k for k in rapor.kayitlar if k.deney == "atterberg" and k.derinlik_m == pytest.approx(6)]
    assert at and at[0].degerler["pi"].supheli

    kaya = next(k for k in rapor.kayitlar if k.deney == "kaya" and "rqd" in k.degerler)
    assert kaya.degerler["rqd"].deger == pytest.approx(42)
    assert kaya.degerler["ucs"].deger == pytest.approx(18.4)
    assert any(k.deney == "jeofizik" and k.degerler.get("vs30") and k.degerler["vs30"].deger == pytest.approx(332) for k in rapor.kayitlar)
    assert any(k.deney == "jeofizik" and k.degerler.get("vs") and k.degerler["vs"].deger == pytest.approx(190) for k in rapor.kayitlar)
    assert any(k.deney == "kimyasal" and k.degerler.get("ph") and k.degerler["ph"].deger == pytest.approx(7.4) for k in rapor.kayitlar)
    assert any(k.deney == "cpt" and k.degerler.get("qc") for k in rapor.kayitlar)
    assert any(k.deney == "presiyometre" and k.degerler.get("plimit") for k in rapor.kayitlar)
    assert rapor.taninmayan
    assert all(t.baslik == "Tanınmayan tablo" and t.sayfa for t in rapor.taninmayan)
    assert any("840" in n for n in rapor.notlar)


def test_excel_html(tmp_path):
    from verisonuc.ozetle import disa_aktar
    rapor = _rapor(tmp_path)
    excel, html = disa_aktar(rapor, tmp_path / "cikti")
    from openpyxl import load_workbook
    wb = load_workbook(excel)
    for ad in ("Özet", "SPT", "Su muhtevası", "Kontrol Edilmeli", "Kaynak", "Aktarım", "Tanınmayan"):
        assert ad in wb.sheetnames
    assert "Casagrande" in html.read_text(encoding="utf-8")
    assert "Değerlendirme" in html.read_text(encoding="utf-8")
    assert "verisonuc" in html.name


def test_grafik_bos_ve_dolu(tmp_path):
    from verisonuc.grafik import casagrande_figur, spt_figur
    from verisonuc.modeller import Rapor
    bos = Rapor("x", 1, 1, 1, {}, [], [], [], [], "metin")
    assert spt_figur(bos).axes
    rapor = _rapor(tmp_path)
    assert casagrande_figur(rapor).axes


def test_gui_tarayici_yok():
    import verisonuc.gui as gui
    kaynak = inspect.getsource(gui)
    assert gui.BASLIK == "VeriSonuç"
    assert "webbrowser" not in kaynak
    assert "Dışa Aktar" in kaynak
    assert "FigureCanvasTkAgg" in kaynak
    assert "Kontrol Edilmeli" in kaynak
    assert callable(gui.main)


@pytest.mark.skipif(not __import__("verisonuc.gui", fromlist=["TK_VAR"]).TK_VAR, reason="tkinter yok")
def test_pencere_sekmeleri():
    from verisonuc.gui import VeriSonucPencere
    pencere = VeriSonucPencere()
    try:
        pencere.update_idletasks()
        adlar = [pencere.defter.tab(t, "text") for t in pencere.defter.tabs()]
        assert "Deneyler" in adlar
        assert "Kontrol Edilmeli" in adlar
        assert adlar[0] == "Rapor Özeti"
        assert adlar[-1] == "3B Profil"
        assert "Tüm Sonuçlar" in adlar
        assert "Jeofizik" in adlar
        assert "Grafikler" in adlar
        assert "ZeminProfil3D'de Göster" not in inspect.getsource(__import__("verisonuc.gui", fromlist=["gui"]))
        assert str(pencere.aktar_btn["state"]) == "disabled"
    finally:
        pencere.destroy()


def test_log_yass_derinlik_ve_ret():
    from verisonuc.cikar import sayfa_cikar
    from verisonuc.modeller import HamSayfa
    metin = (
        "SONDAJ LOGU\nSondaj Derinliği 21,00 m\nSondaj No SK-2\n"
        "27091770 Yeraltı suyu (m) : 2,50\n"
        "1,50 SPT-1 10 50/2 R siltli kum\n"
        "4,50 SPT-3 1 5 9 14 siSa-siltli kumlar\n"
        "Kıvam Durum (ince daneli)\n"
        "N 90-100 % Çok iyi\n"
    )
    kayit, _t = sayfa_cikar(HamSayfa(34, metin, sinif="sondaj_log"))
    liste = [k for k in kayit if k.deney == "sondaj_liste"]
    assert liste and liste[0].degerler["derinlik"].deger == pytest.approx(21)
    assert "yass" not in liste[0].degerler
    assert not any(k.deney == "sondaj_liste" and k.degerler.get("derinlik") and k.degerler["derinlik"].deger == pytest.approx(90) for k in kayit)
    ret = next(k for k in kayit if k.deney == "spt" and "ret" in k.degerler)
    assert ret.derinlik_m == pytest.approx(1.5)
    assert ret.degerler["ret_darbe"].deger == 50
    assert ret.degerler["ret_cm"].deger == pytest.approx(2)
    assert "n" not in ret.degerler
    assert "n_esdeger" not in ret.degerler
    olcu = next(k for k in kayit if k.deney == "spt" and k.derinlik_m == pytest.approx(4.5))
    assert olcu.degerler["n"].deger == pytest.approx(14)
    assert [olcu.degerler[a].deger for a in ("n15_1", "n15_2", "n15_3")] == [1, 5, 9]
    temiz = (
        "SONDAJ LOGU\nSondaj Derinliği 12,00 m\nSondaj No SK-1\n"
        "Yeraltı suyu (m) : 4,20\n"
    )
    kayit, _t = sayfa_cikar(HamSayfa(2, temiz, sinif="sondaj_log"))
    liste = [k for k in kayit if k.deney == "sondaj_liste"]
    assert liste[0].degerler["yass"].deger == pytest.approx(4.2)
    assert not liste[0].degerler["yass"].supheli


def test_sondaj_no_baslik_kuyu_degil():
    from verisonuc.birimler import norm_sondaj
    from verisonuc.cikar import _sayfa_sondaj, rapor_kur
    from verisonuc.modeller import HamSayfa
    assert norm_sondaj("No 2") is None
    assert norm_sondaj("NO-3") is None
    assert norm_sondaj("SK-2") == "SK-2"
    assert _sayfa_sondaj("Tablo 3 SPT-N\nSondaj No\n2\n17\n25\n") is None
    assert _sayfa_sondaj("Sondaj No: SK-3\nDerinlik 6,00") == "SK-3"
    once = HamSayfa(32, "SONDAJ LOGU\nSondaj Derinliği 26,00 m\nSondaj No SK-1\n3,00 SPT-2 3 4 5 9 kil\n", sinif="sondaj_log")
    arka = HamSayfa(33, "SONDAJ LOGU\nSonda Derinliği 21,00 m\n16,50 SPT-11 2 4 6 kil\n25,50 SPT-17 50/3 R\n", sinif="sondaj_log")
    rapor = rapor_kur([once, arka], "x", 2, 32, 33, "test")
    assert "NO-2" not in rapor.sondajlar()
    devam = [k for k in rapor.kayitlar if k.sayfa == 33 and k.deney == "spt"]
    assert devam and all(k.sondaj == "SK-1" for k in devam)


def test_su_ve_presiyometre_formu():
    from verisonuc.cikar import sayfa_cikar
    from verisonuc.modeller import HamSayfa
    su = sayfa_cikar(HamSayfa(55, "Su muhtevası (%) 32,64\nSondaj No SK-1\n", sinif="su"))[0]
    w = next(k for k in su if k.deney == "su" and k.degerler.get("w"))
    assert w.degerler["w"].deger == pytest.approx(32.64)
    assert not w.degerler["w"].supheli
    yogun = sayfa_cikar(HamSayfa(
        52,
        "TOPLU SONUÇ RAPORU\nSK-1 SPT 6.00-6.45 1,83 19,74 2,28 29,54\n",
        sinif="elek",
    ))[0]
    iyi = [k for k in yogun if k.deney == "su" and k.degerler.get("w") and not k.degerler["w"].supheli]
    assert any(k.degerler["w"].deger == pytest.approx(19.74) for k in iyi)
    kotu = [k for k in yogun if k.deney == "su" and k.degerler.get("w") and k.degerler["w"].deger == pytest.approx(1.83)]
    assert not kotu or kotu[0].degerler["w"].supheli
    form = (
        "PRESİYOMETRE DENEY RAPORU\nSondaj No SK-3\nDeney Der./Test Depth (m) 6.00\n"
        "Limit Basınç/Limit Pressure PL (kg/cm²) 5,21\n"
        "Net Limit Basınç PL* 3,01\n"
        "Elastisite Modülü Em (kg/cm²) 33,05\n"
    )
    kayit, _t = sayfa_cikar(HamSayfa(40, form, sinif="presiyometre"))
    pres = next(k for k in kayit if k.deney == "presiyometre" and k.sayfa == 40)
    assert pres.sondaj == "SK-3"
    assert pres.derinlik_m == pytest.approx(6)
    assert pres.degerler["emodul"].deger == pytest.approx(33.05 * 98.0665, rel=1e-3)
    assert pres.degerler["plimit"].deger == pytest.approx(5.21 * 98.0665, rel=1e-3)
    assert pres.degerler["plnet"].deger == pytest.approx(3.01 * 98.0665, rel=1e-3)


def test_masw_grafik_ozette_yok_degil():
    from verisonuc.modeller import Deger, Kayit, Rapor
    from verisonuc.rapor_ozeti import rapor_ozeti
    grafik = Kayit("jeofizik", None, None, None, None, 11, {
        "grafik": Deger("grafik", "grafik olarak var, sayısallaştırılmadı", "", 11, "", 90),
        "yontem": Deger("yontem", "MASW", "", 11, "", 90),
    })
    rapor = Rapor("x.pdf", 1, 1, 1, {}, [grafik], [], [], [], "tesseract")
    masw = next(s for s in rapor_ozeti(rapor).satirlar if s.kod == "masw")
    assert masw.sayi == 1
    assert "sayısallaştırılmadı" in masw.aralik
    assert 11 in masw.sayfalar


def test_derinlik_virgul_onarimi():
    from verisonuc.birimler import derinlik_oku
    a, b, neden, sup = derinlik_oku("1800-18,45")
    assert a == pytest.approx(18)
    assert b == pytest.approx(18.45)
    assert sup and "onar" in neden.lower()


def test_vs30_sinif_tablosu_alinmaz():
    from verisonuc.cikar import sayfa_cikar
    from verisonuc.modeller import HamSayfa
    tablo = (
        "Yerel Zemin Sınıfı\n"
        "ZA Sağlam, sert kayalar > 1500\n"
        "ZB Az ayrışmış 760 - 1500\n"
        "ZC Çok sıkı kum 360 - 760\n"
    )
    kayit, _t = sayfa_cikar(HamSayfa(122, tablo, sinif="jeofizik", etiketler={"jeofizik"}))
    assert not any(k.degerler.get("vs30") and k.degerler["vs30"].deger in {360, 760, 1500} for k in kayit)
    sonuc = "MASW\nVs30 = 145,3 m/s\n"
    kayit, _t = sayfa_cikar(HamSayfa(24, sonuc, sinif="jeofizik", etiketler={"jeofizik"}))
    assert any(k.degerler.get("vs30") and k.degerler["vs30"].deger == pytest.approx(145.3) for k in kayit)
    sekil = "MASW Vs derinlik grafiği\nŞekil. Tablo yoktur.\n"
    kayit, _t = sayfa_cikar(HamSayfa(98, sekil, sinif="jeofizik", etiketler={"jeofizik"}))
    assert any(k.degerler.get("grafik") and "sayısallaştırılmadı" in str(k.degerler["grafik"].deger) for k in kayit)
    assert not any(k.degerler.get("vs") for k in kayit)


def test_elek_etiketli_yuzde():
    from verisonuc.cikar import sayfa_cikar
    from verisonuc.modeller import HamSayfa
    metin = (
        "DANE ÇAPI DAĞILIM EĞRİSİ\nSondaj kuyusu SK-2\n"
        "Numune adı/Derinlik SPT / 10,50-10,95\n"
        "Çakıl miktarı % 6,15\nKum miktarı % 73,79\nİnce(kil - silt) miktarı % 20,06\n"
    )
    kayit, _t = sayfa_cikar(HamSayfa(90, metin, sinif="elek", etiketler={"elek"}))
    elek = [k for k in kayit if k.deney == "elek" and k.sondaj == "SK-2"]
    assert elek
    assert elek[0].degerler["cakil"].deger == pytest.approx(6.15)
    assert elek[0].degerler["kum"].deger == pytest.approx(73.79)
    assert elek[0].degerler["ince"].deger == pytest.approx(20.06)
