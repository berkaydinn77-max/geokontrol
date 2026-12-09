"""Taşıma gücü: TBDY Denk. 16.8b / EC7 Ek D ve literatür karşılaştırması."""

import math

import pytest

from geokontrol.tasima import (
    hansen_ng,
    meyerhof_ng,
    prandtl,
    terzaghi_nq_kapali,
    terzaghi_tablo,
    vesic_ng,
    hesapla,
)


def test_prandtl_phi30_tablo_degerleri():
    nc, nq, ng = prandtl(30)
    # e^(π tan 30°) · tan²(60°) = 18,40 ; Nc = 30,14 ; Nγ = 2(Nq−1)tanφ ≈ 20,09
    assert nq == pytest.approx(math.exp(math.pi * math.tan(math.radians(30))) * (math.tan(math.radians(60)) ** 2))
    assert nc == pytest_nc(nq)
    assert ng == 2 * (nq - 1) * math.tan(math.radians(30))
    assert abs(nq - 18.401) < 0.01
    assert abs(nc - 30.140) < 0.01
    assert abs(ng - 20.093) < 0.01


def pytest_nc(nq):
    return (nq - 1) / math.tan(math.radians(30))


def test_phi0_nc_pi_arti_2():
    nc, nq, ng = prandtl(0)
    assert abs(nc - (math.pi + 2)) < 1e-9
    assert nq == 1
    assert ng == 0


def test_literatur_ng_ayrimi():
    _, nq, ng_ec7 = prandtl(30)
    assert meyerhof_ng(30, nq) == (nq - 1) * math.tan(math.radians(42))
    assert abs(hansen_ng(30, nq) - 1.5 * (nq - 1) * math.tan(math.radians(30))) < 1e-9
    assert abs(vesic_ng(30, nq) - 2 * (nq + 1) * math.tan(math.radians(30))) < 1e-9
    assert vesic_ng(30, nq) > ng_ec7


def test_terzaghi_phi30_tablo():
    nc, nq, ng = terzaghi_tablo(30)
    assert (nc, nq, ng) == (37.16, 22.46, 19.70)
    nc_k, nq_k = terzaghi_nq_kapali(30)
    assert abs(nq_k - 22.46) < 0.15


def test_ec7_kare_phi30_qult_kapali_form():
    """c=0, φ=30°, γ=18, B=L=2 m, Df=1 m, su yok. Derinlik katsayısı 1."""
    nc, nq, ng = prandtl(30)
    sc, sq, sg = 1 + 0.2 * 1, None, None  # yer tutucu
    sq = 1 + 1 * math.sin(math.radians(30))
    sc = (sq * nq - 1) / (nq - 1)
    sg = 0.7
    q = 18 * 1
    beklenen = q * nq * sq + 0.5 * 18 * 2 * ng * sg
    sonuclar = hesapla({
        "B_m": 2, "L_m": 2, "Df_m": 1, "c_kPa": 0, "phi_derece": 30,
        "gamma_kN_m3": 18, "sekil": "kare", "yontem": "tbdy_ec7",
    })
    qult = next(s for s in sonuclar if s.kod == "qult_TBDY_EC7")
    assert qult.kaynak_turu == "yonetmelik"
    assert "16.8" in qult.kaynak or "Ek D" in qult.kaynak or "Tablo 16.2" in qult.kaynak
    assert abs(qult.deger - beklenen) < 0.05
    assert abs(qult.ara["dc"] - 1.0) < 1e-9
    # γRv = 1,4
    qt = next(s for s in sonuclar if s.kod == "qt_TBDY_EC7")
    assert abs(qt.deger - beklenen / 1.4) < 0.05


def test_tbdy_qo_asarsa_kalir():
    from geokontrol.motor import kontrol_et
    from geokontrol.sonuc import DURUM_KALDI
    kalem = kontrol_et({
        "temel": {
            "B_m": 2, "L_m": 2, "Df_m": 1, "phi_derece": 30, "c_kPa": 0,
            "gamma_kN_m3": 18, "qo_kPa": 5000, "basinc_tanimi": "brut",
        }
    })
    sinir = next(k for k in kalem if k.kod == "qo_tbdy_sinir")
    assert sinir.durum == DURUM_KALDI
    assert "Tablo 16.2" in sinir.kaynak


def test_meyerhof_rapor_karsilastirmasi_derinlikli():
    """Meyerhof φ=25, kare 1,5 m, Df=1,2, c=20, γ=18. Rapor aynı formülü kullanmış olsun."""
    from geokontrol.tasima import meyerhof_katsayi
    phi = 25
    nc, nq, _ = prandtl(phi)
    ng = meyerhof_ng(phi, nq)
    k = meyerhof_katsayi(phi, 1.5, 1.5, 1.2, 0)
    q = 18 * 1.2
    qult = (
        20 * nc * k["sc"] * k["dc"]
        + q * nq * k["sq"] * k["dq"]
        + 0.5 * 18 * 1.5 * ng * k["sg"] * k["dg"]
    )
    assert k["dc"] > 1
    son = hesapla({
        "B_m": 1.5, "L_m": 1.5, "Df_m": 1.2, "c_kPa": 20, "phi_derece": 25,
        "gamma_kN_m3": 18, "yontem": "meyerhof", "rapor_qult_kPa": qult,
    })
    m = next(s for s in son if s.kod == "qult_meyerhof")
    assert abs(m.deger - qult) < 1e-6
    assert m.kaynak_turu == "literatur"
    # Esas model derinlik katsayısız olduğu için daha küçük olmalı (c ve q terimleri)
    esas = next(s for s in son if s.kod == "qult_TBDY_EC7")
    assert esas.ara["dc"] == 1.0
    assert abs(esas.deger - m.deger) > 1.0


def test_kayma_tablo_16_3_tavan_ve_pasif_yuzde_30():
    son = hesapla({
        "B_m": 2, "L_m": 2, "Df_m": 1, "phi_derece": 35, "c_kPa": 0,
        "gamma_kN_m3": 18, "Ptv_kN": 400, "Vth_kN": 100,
        "tan_delta": 0.9, "surtunme_yuzeyi": "yerinde_dokme",
        "Rpk_kN": 100,
    })
    kay = next(s for s in son if s.kod == "kayma_kapasite")
    # tanδ tavan 0,6; Rth = 400*0,6/1,1 ; Rpt = 100/1,4 ; kapasite = Rth+0,3 Rpt
    rth = 400 * 0.6 / 1.1
    rpt = 100 / 1.4
    assert abs(kay.deger - (rth + 0.3 * rpt)) < 1e-6
    assert "16.7.3.3" in kay.kaynak or "16.8.4" in kay.kaynak


def test_bag_kirisi_denk_16_13():
    son = hesapla({
        "B_m": 1.5, "L_m": 1.5, "Df_m": 1, "phi_derece": 28, "c_kPa": 5,
        "gamma_kN_m3": 18, "Nk_kN": 800, "SDS": 1.0, "zemin_sinifi": "ZD",
        "bag_kirisi_mm": 250,
    })
    nb = next(s for s in son if s.kod == "bag_kirisi_Nb")
    assert abs(nb.deger - 80) < 1e-9
    assert "16.13" in nb.formul or "16.13" in nb.kaynak
