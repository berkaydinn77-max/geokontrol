"""Oturma, sıvılaşma, zemin sınıfı, şev, kazı, çapraz kontrol."""

import math

from geokontrol.capraz import peck_phi, sentetik_geoteknik_kabulleri
from geokontrol.kazi import kategori, mononobe_okabe_ka, rankine_ka
from geokontrol.motor import kontrol_et
from geokontrol.oturma import (
    boussinesq_merkez,
    boussinesq_nokta,
    elastik_oturma,
    etki_kose,
    gerilme_iki_bir,
    konsolidasyon_tabaka,
)
from geokontrol.sev import bishop, fellenius, sonsuz_sev
from geokontrol.sivilasma import cn_tbdy, msf_tbdy, rd_tbdy
from geokontrol.sonuc import DURUM_GECTI, DURUM_KALDI, DURUM_UYARI
from geokontrol.tamamlik import min_sondaj
from geokontrol.zemin import gerilme
from geokontrol.zemin_sinifi import harmonik, sinif_vs


def test_elastik_merkez_kare():
    el = elastik_oturma(100, 2, 2, 10000, 0.3, "merkez")
    beklenen = 100 * 2 * (1 - 0.3**2) / 10000 * (2 * etki_kose(1))
    assert abs(el["s_m"] - beklenen) < 1e-9
    assert abs(el["s_mm"] - 20.42) < 0.05


def test_boussinesq_ve_iki_bir():
    assert abs(boussinesq_nokta(100, 2, 0) - 3 * 100 / (2 * math.pi * 4)) < 1e-9
    assert abs(gerilme_iki_bir(100, 2, 2, 2) - 25) < 1e-9
    assert abs(boussinesq_merkez(2, 2, 2) - 0.336) < 0.02


def test_konsolidasyon_oc():
    k = konsolidasyon_tabaka(4, 0.8, 0.25, 0.05, 100, 150, 80)
    bek = (
        0.05 * 4 / 1.8 * math.log10(1.5)
        + 0.25 * 4 / 1.8 * math.log10(180 / 150)
    )
    assert abs(k["s_m"] - bek) < 1e-9
    assert abs(k["OCR"] - 1.5) < 1e-9


def test_mv_oturma_siniri():
    kalem = kontrol_et({
        "oturma": {
            "mv_m2_kN": 0.00013, "delta_sigma_kPa": 81, "H_oturma_m": 20,
            "rapor_s_cm": 20.61,
        }
    })
    mv = next(k for k in kalem if k.kod == "s_mv")
    assert mv.durum == DURUM_GECTI
    sinir = next(k for k in kalem if k.kod == "s_mv_sinir")
    assert sinir.durum == DURUM_KALDI


def test_sivi_katsayilari():
    assert abs(cn_tbdy(100) - 0.978) < 1e-6
    assert abs(msf_tbdy(7.5) - 1.0) < 0.01
    assert abs(rd_tbdy(6) - (1 - 0.00765 * 6)) < 1e-12
    assert abs(rd_tbdy(18) - (1.174 - 0.0267 * 18)) < 1e-12


def test_gerilme_su():
    sv, se = gerilme(6, 18, 20, 2, 9.81)
    assert abs(sv - (18 * 2 + 20 * 4)) < 1e-9
    assert abs(se - (18 * 2 + (20 - 9.81) * 4)) < 1e-9


def test_vs30_ve_sinif():
    vs, kal, _ = harmonik([(5, 120), (25, 500)])
    assert abs(kal - 30) < 1e-9
    assert abs(vs - 30 / (5 / 120 + 25 / 500)) < 1e-6
    assert sinif_vs(vs) == "ZD"
    assert sinif_vs(760) == "ZC"
    assert sinif_vs(180) == "ZD"
    assert sinif_vs(1500) == "ZB"
    assert sinif_vs(1500.1) == "ZA"


def test_fellenius_iki_dilim_ve_sonsuz():
    dilimler = [
        {"b_m": 2, "h_m": 2, "gamma_kN_m3": 18, "alpha_derece": 30, "c_kPa": 10, "phi_derece": 25},
        {"b_m": 2, "h_m": 1, "gamma_kN_m3": 18, "alpha_derece": 10, "c_kPa": 10, "phi_derece": 25},
    ]
    fs = fellenius(dilimler)
    assert abs(fs - 2.107) < 0.02
    fb, _ = bishop(dilimler)
    assert fb > fs
    assert abs(sonsuz_sev(20, 0, 30, 18, 3) - math.tan(math.radians(30)) / math.tan(math.radians(20))) < 1e-9


def test_kazi_kategori_ve_rankine():
    assert kategori({"H_m": 6, "zemin_cinsi": "kaya", "komsu_mesafe_m": 10, "cephe_m": 40, "omur": "gecici"})[0] == 1
    kat, _ = kategori({
        "H_m": 8, "yass_taban_ustunde": True, "zemin_cinsi": "sıkı kum",
        "komsu_mesafe_m": 5, "yatay_eleman": True, "omur": "gecici",
    })
    assert kat == 2
    assert kategori({"H_m": 6, "zemin_cinsi": "kaya", "yatay_eleman": True, "omur": "kalici", "komsu_mesafe_m": 20})[0] == 3
    ka = mononobe_okabe_ka(30, 0, 0, 90, 0)
    assert abs(ka - 1 / 3) < 1e-3
    assert abs(ka - rankine_ka(30)) < 1e-3


def test_sondaj_sayisi():
    assert min_sondaj(250, 6)["n"] == 3
    assert min_sondaj(400, 6)["n"] == 4
    assert min_sondaj(1500, 2)["n"] >= 7


def test_capraz_sentetik_celiski_ve_uyari():
    uyari = kontrol_et({"proje": {"proje_adi": "yalniz geoteknik"}})
    assert any(k.kod == "veri_raporu_yok" and k.durum == DURUM_UYARI for k in uyari)
    veri = sentetik_geoteknik_kabulleri()
    kalem = kontrol_et(veri)
    assert any(k.kod == "phi_lab_sinir" and k.durum == DURUM_KALDI for k in kalem)
    assert any(k.kod == "phi_spt_sinir" and k.durum == DURUM_KALDI for k in kalem)
    assert any(k.kod == "spt_N_1" and k.durum == DURUM_KALDI for k in kalem)
    assert any(k.kod == "yass_sinir" and k.durum == DURUM_KALDI for k in kalem)
    assert peck_phi(10) < 32


def test_ka_sismik_artar():
    statik = mononobe_okabe_ka(30, 15, 0, 90, 0)
    theta = math.degrees(math.atan(0.2 / 0.9))
    dinamik = mononobe_okabe_ka(30, 15, 0, 90, theta)
    assert dinamik > statik
