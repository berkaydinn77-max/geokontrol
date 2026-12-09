"""Örnek veri: bir kısım kalem bilinçli olarak tutarsızdır."""

from __future__ import annotations

from geokontrol.oturma import konsolidasyon_tabaka
from geokontrol.sev import bishop
from geokontrol.tasima import hesapla as tasima_hesapla
from geokontrol.tamamlik import EK12


def ornek_veri() -> dict:
    temel = {
        "B_m": 1.5, "L_m": 1.5, "Df_m": 1.2, "sekil": "kare",
        "c_kPa": 20, "phi_derece": 25, "gamma_kN_m3": 18,
        "yontem": "meyerhof", "FS": 3, "qo_kPa": 400, "basinc_tanimi": "brut",
    }
    q_mey = next(s.deger for s in tasima_hesapla(temel) if s.kod == "qult_meyerhof")
    temel["rapor_qult_kPa"] = round(q_mey, 1)
    temel["rapor_qa_kPa"] = 50  # qult/FS ile tutarsız

    kons = konsolidasyon_tabaka(4.0, 0.8, 0.25, 0.05, 100.0, 150.0, 80.0)
    dilimler = [
        {"b_m": 2, "h_m": 2, "gamma_kN_m3": 18, "alpha_derece": 30, "c_kPa": 10, "phi_derece": 25, "u_kPa": 0},
        {"b_m": 2, "h_m": 1, "gamma_kN_m3": 18, "alpha_derece": 10, "c_kPa": 10, "phi_derece": 25, "u_kPa": 0},
    ]
    fs_b, _ = bishop(dilimler, 0, 0)

    bolumler = []
    for kod, ad, _k in EK12:
        var = kod != "kaynak"
        bolumler.append({"kod": kod, "baslik": ad, "var": var})

    return {
        "proje": {
            "proje_adi": "Örnek parsel geoteknik rapor kontrolü",
            "il": "Ankara", "ilce": "Çankaya", "mahalle": "Örnek",
            "pafta": "1", "ada": "100", "parsel": "5",
            "rapor_no": "ORNEK-1", "rapor_tarihi": "2026-01-15",
            "oturum_alani_m2": 400, "BYS": 6, "BKS": 3, "DTS": "2",
            "SDS": 0.75, "Mw": 7.5, "yass_m": 2.0, "gamma_w": 9.81,
            "temel_tipi": "yuzeysel", "Df_m": 1.2, "sondaj_sayisi": 3,
            "gevsek_iri_daneli": True, "iyilestirme": False,
            "H_m": 8, "iksa": True, "sevli": False,
            "zemin_sinifi_rapor": "ZD",
        },
        "temel": temel,
        "tabakalar": [
            {"derinlik_ust_m": 0, "kalinlik_m": 5, "gamma_kN_m3": 18, "gamma_sat_kN_m3": 20, "vs_m_s": 120, "N60": 8},
            {"derinlik_ust_m": 5, "kalinlik_m": 25, "gamma_kN_m3": 19, "gamma_sat_kN_m3": 21, "vs_m_s": 500, "N60": 35},
        ],
        "sondajlar": [
            {"sondaj": "SK-1", "derinlik_m": 15},
            {"sondaj": "SK-2", "derinlik_m": 15},
            {"sondaj": "SK-3", "derinlik_m": 18},
        ],
        "spt": [
            {
                "sondaj": "SK-1", "derinlik_m": 6, "N": 12,
                "enerji_orani_yuzde": 60, "ince_dane_yuzde": 10, "PI": 0,
                "rapor_FS": 1.40,
            }
        ],
        "oturma": {"yontem": "konsolidasyon"},
        "oturma_tabaka": [{
            "H_m": 4, "e0": 0.8, "Cc": 0.25, "Cr": 0.05,
            "sigma0_kPa": 100, "sigma_p_kPa": 150, "delta_sigma_kPa": 80,
            "rapor_s_mm": round(kons["s_mm"], 2),
        }],
        "sivilasma": {"gamma_kN_m3": 18, "gamma_sat_kN_m3": 20},
        "zemin_sinifi": {},
        "yatak": {"q_kPa": 150, "s_mm": 25, "rapor_ks_kN_m3": 10000, "yontem": "tanim"},
        "sev": {
            "deprem": False,
            "rapor_FS_bishop": round(fs_b, 3),
            "beta_derece": 20, "z_m": 3, "c_kPa": 0, "phi_derece": 30,
            "gamma_kN_m3": 18,
        },
        "dilimler": dilimler,
        "kazi": {
            "H_m": 8, "yass_taban_ustunde": False, "zemin_cinsi": "sıkı kum",
            "komsu_mesafe_m": 5, "cephe_m": 40, "omur": "gecici",
            "yatay_eleman": True, "sistem": "ankrajli", "deplasman_mm": 40,
            "rapor_kategori": 1,
            "SDS": 0.75, "r": 1.0, "phi_derece": 30, "delta_derece": 0,
            "beta_derece": 0, "psi_derece": 90,
        },
        "bolumler": bolumler,
        "tolerans": [],
    }
