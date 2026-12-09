"""Başlık ağacı, bölüm eşlemesi ve blok tablosu kolonları."""

from geokontrol.baslik import durum_yig, duz_liste, norm_tr, toc_satirlari  # noqa: E402
from geokontrol.baslik import Baslik, BaslikAgaci
from geokontrol.baslik_esle import bakanlik_kodu, modulleri_bul
from geokontrol.bolum import basliklara_dagit
from geokontrol.io.pdf_oku import bloklari_tablodan
from geokontrol.ic_tutarlilik import hesapla as ic_hesapla
from geokontrol.sonuc import DURUM_KALDI, DURUM_UYARI, degerlendir


def _agac_toc(metin: str, sayfa_sayisi: int = 55) -> BaslikAgaci:
    ham = toc_satirlari(metin)
    from geokontrol.baslik import _agac_kur

    kok = _agac_kur(ham, sayfa_sayisi, "toc")
    for n in duz_liste(BaslikAgaci(kok, "toc", sayfa_sayisi, Baslik("eksik", 1, "", "Eksik / Boş Başlıklar", 0), Baslik("disari", 1, "", "Başlık dışı hesaplar", 0))):
        if n.kimlik in {"eksik", "disari"}:
            continue
        n.moduller = modulleri_bul(n.tam_ad)
        n.bakanlik = bakanlik_kodu(n.tam_ad)
    return BaslikAgaci(
        kok, "toc", sayfa_sayisi,
        Baslik("eksik", 1, "", "Eksik / Boş Başlıklar", 0),
        Baslik("disari", 1, "", "Başlık dışı hesaplar", 0),
    )


ORNEK_TOC = """
İçindekiler Tablosu
9.1.1
Yüzeysel Temeller ...................................................................................................... 28
b)
Yatak Katsayısı Hesaplanması ks (ton/m3) ........................................................................... 32
c)
Oturma Analizi ................................................................................................................... 33
9.2 Zemin İyileştirme Alternatifleri..................................................................................... 39
11  İKSA SİSTEMLERİ- ŞEV DURAYLILIK ANALİZLERİ ....................................... 40
"""


def test_toc_numara_harf_ve_sayfa():
    ham = toc_satirlari(ORNEK_TOC)
    adlar = [h.ad for h in ham]
    assert any("Yüzeysel Temeller" in a for a in adlar)
    yatak = next(h for h in ham if "Yatak" in h.ad)
    assert yatak.sayfa == 32
    assert yatak.numara == "b)"
    oturma = next(h for h in ham if "Oturma" in h.ad)
    assert oturma.sayfa == 33
    assert "yatak" in modulleri_bul(yatak.numara + " " + yatak.ad)
    yuzey = next(h for h in ham if "Yüzeysel" in h.ad)
    mod = modulleri_bul("9.1.1 " + yuzey.ad)
    assert "tasima" in mod and "oturma" in mod


def test_esleme_yazim_farki():
    assert "sivilasma" in modulleri_bul("10.1.1.3 Sıvılaşma Hesabı")
    assert "zemin_sinifi" in modulleri_bul("Yerel Zemin Sınıfının Belirlenmesi")
    assert "deprem" in modulleri_bul("9. DEPREMSELLİK")
    assert "kazi" in modulleri_bul("11. İksa sistemine ilişkin değerlendirme")
    assert "sisme" in modulleri_bul("Şişme potansiyeli")
    assert "yass" in modulleri_bul("6.2 Yeraltı ve Yerüstü Suları")
    assert bakanlik_kodu("1. GİRİŞ") == "giris"
    assert norm_tr("İksa") == "iksa"


def test_agac_derinlik_ve_eksik():
    agac = _agac_toc(ORNEK_TOC)
    duz = [b for b in duz_liste(agac) if b.kimlik not in {"eksik", "disari"}]
    yatak = next(b for b in duz if "Yatak" in b.ad)
    yuzey = next(b for b in duz if "Yüzeysel" in b.ad)
    assert yatak.duzey > yuzey.duzey
    assert yatak.sayfa_bit >= yatak.sayfa
    basliklara_dagit(agac, {"proje": {"temel_tipi": "yuzeysel", "H_m": 4, "iksa": True}}, [])
    assert agac.eksik.kalemler
    assert any("GİRİŞ" in k.ad or "Giriş" in k.ad for k in agac.eksik.kalemler)
    assert any("iksa" in norm_tr(k.ad) or "kazi" in norm_tr(k.ad) for k in agac.eksik.kalemler)


def test_durum_ust_basliga_yayilir():
    cocuk = Baslik("c", 2, "b)", "Yatak", 2, moduller=["yatak"])
    cocuk.kalemler.append(Baslik.__new__)  # placeholder replaced below
    from geokontrol.sonuc import DURUM_GECTI, Kalem

    def kalem(durum):
        return Kalem(
            modul="Yatak katsayısı", kod="ks", ad="ks", hesap=1, rapor=1,
            fark=0, fark_yuzde=0, tolerans="—", durum=durum, formul="ks=q/s",
            kaynak="TBDY", kaynak_turu="literatur", esas=False, ara={},
            varsayimlar=[], not_="", birim="kN/m³",
        )

    cocuk.kalemler = [kalem(DURUM_KALDI)]
    ust = Baslik("u", 1, "9.1.1", "Yüzeysel Temeller", 1, moduller=["tasima", "oturma", "yatak"], cocuklar=[cocuk])
    ust.kalemler = [kalem(DURUM_GECTI)]
    durum, say = durum_yig(ust)
    assert durum == DURUM_KALDI
    assert say[DURUM_KALDI] == 1
    assert say[DURUM_GECTI] == 1


def test_blok_kolonlari_kv_qo_degildir():
    tablo = [
        ["Blok Adı", "Temel Taşıma\nGücü\nTasarım\nDayanımı, qt\n(kPa)", "Oturma\n(cm)", "Zemin Gerilmeleri (kPa)", None, None, "Yatak\nKatsayısı\n(ton/m³)", "Değerlendirme"],
        [None, None, None, "G+Q", "1.4G+1.6Q", "G+Q+E", "kv", None],
        ["C Blok", "417", "~20", "800", "1150", "1050", "2300", "Taşıma Gücü, Oturma ve Sıvılaşma Problemi"],
        ["A5 Blok", "415", "~15", "200", "300", "325", "2300", "Oturma ve Sıvılaşma Problemi"],
    ]
    bloklar = bloklari_tablodan(tablo)
    assert len(bloklar) == 2
    c = bloklar[0]
    assert c["qt_kPa"] == 417
    assert c["oturma_cm"] == 20
    assert c["kv_ton_m3"] == 2300
    assert 2300 not in c["gerilmeler"]
    assert 1150 in c["gerilmeler"] and 1050 in c["gerilmeler"]
    assert 800 in c["gerilmeler"]
    sonuclar = ic_hesapla({"icinde": {"bloklar": [c]}})
    sinirlar = [s for s in sonuclar if s.kod.startswith("qo_")]
    assert sinirlar
    assert all(s.sinir == 417 for s in sinirlar)
    assert all(s.deger != 2300 for s in sinirlar)
    oturma = next(s for s in sonuclar if s.kod.startswith("oturma_sinir"))
    assert oturma.deger == 200
    kalem = []
    for s in sinirlar:
        kalem.extend(degerlendir(s))
    assert any(k.durum == DURUM_KALDI and k.hesap == 1150 for k in kalem)
    assert any(k.durum == DURUM_KALDI and k.hesap == 1050 for k in kalem)


def test_baslik_disi_kalem():
    agac = _agac_toc("1. GİRİŞ .... 4\n")
    from geokontrol.sonuc import DURUM_BILGI, Kalem

    yabanci = Kalem(
        modul="Deneme", kod="x", ad="başlıksız", hesap=1, rapor=2,
        fark=-1, fark_yuzde=-50, tolerans="—", durum=DURUM_BILGI, formul="—",
        kaynak="—", kaynak_turu="tutarlilik", esas=False, ara={},
        varsayimlar=[], not_="", birim="—",
    )
    basliklara_dagit(agac, {"proje": {}}, [yabanci])
    assert yabanci in agac.disari.kalemler
    assert any(k.durum == DURUM_UYARI for k in agac.eksik.kalemler)
