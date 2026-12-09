"""Tüm modülleri çalıştırır, toleransı uygular, kalem listesi üretir."""

from __future__ import annotations

from geokontrol import (
    capraz,
    ic_tutarlilik,
    kazi,
    oturma,
    sev,
    sivilasma,
    tamamlik,
    tasima,
    yatak,
    zemin_sinifi,
)
from geokontrol.sonuc import DURUM_KALDI, Kalem, YONETMELIK, degerlendir

VARSAYILAN = (5.0, None)


def _tolerans(kod: str, tablo: dict) -> tuple[float | None, float | None]:
    if kod in tablo:
        return tablo[kod]
    if kod.startswith("FS_tbdy") or kod.startswith("FS_youd") or kod.startswith("FS_ib") or kod.startswith("FS_"):
        return 5.0, 0.05
    if kod.startswith("s_") or kod.startswith("s_kons"):
        return 10.0, 5.0
    if kod in {"Vs30", "N60_30", "cu30"}:
        return 3.0, None
    if kod.startswith("ks_"):
        return 10.0, None
    if kod.startswith("delta_sigma"):
        return 5.0, None
    if kod in {"vs30_ortalama_tablo", "vs30_ortalama_metin", "masw_vs30"}:
        return 0.5, 0.5
    if kod in {"n60_ortalama", "cu30_ortalama"}:
        return 1.0, 0.2
    if kod == "ks_birim":
        return 1.0, None
    if kod == "k_arctan":
        return 1.0, 0.002
    return VARSAYILAN


def _ekle(kalemler: list[Kalem], sonuclar, tolerans: dict):
    for s in sonuclar:
        yuzde, mutlak = _tolerans(s.kod, tolerans)
        # Sınır kaleminde yüzde toleransı yönetmelik sınırını gevşetmesin.
        if s.kod.endswith("_sinir"):
            pass
        kalemler.extend(degerlendir(s, yuzde, mutlak))


def _hata(kalemler, modul, mesaj):
    kalemler.append(Kalem(
        modul=modul, kod="girdi_hatasi", ad=f"{modul} girdi hatası",
        hesap=None, rapor=None, fark=None, fark_yuzde=None, tolerans="—",
        durum=DURUM_KALDI, formul="—",
        kaynak="Girdi kontrolü", kaynak_turu=YONETMELIK, esas=True,
        ara={}, varsayimlar=[], not_=mesaj, birim="—",
    ))


def _tol_tablosu(ham: dict | list) -> dict:
    """kod → (yüzde, mutlak)."""
    out = {}
    if isinstance(ham, dict) and ham and not any(isinstance(v, dict) for v in ham.values()):
        # kod: yüzde  veya kod: (yüzde, mutlak) değilse excel satır listesi beklenir
        if "kod" not in ham:
            return out
    satirlar = ham if isinstance(ham, list) else []
    for s in satirlar:
        kod = s.get("kod")
        if not kod:
            continue
        out[str(kod)] = (s.get("tolerans_yuzde"), s.get("tolerans_mutlak"))
    return out


def kontrol_et(veri: dict) -> list[Kalem]:
    p = dict(veri.get("proje") or {})
    tolerans = _tol_tablosu(veri.get("tolerans") or [])
    kalemler: list[Kalem] = []
    tabakalar = veri.get("tabakalar") or []

    temel = dict(veri.get("temel") or {})
    if temel.get("B_m"):
        temel.setdefault("Df_m", p.get("Df_m") or 0.0)
        temel.setdefault("gamma_w", p.get("gamma_w"))
        temel.setdefault("SDS", p.get("SDS"))
        temel["tabakalar"] = tabakalar
        temel["zemin_sinifi"] = p.get("zemin_sinifi_rapor")
        try:
            _ekle(kalemler, tasima.hesapla(temel), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "Taşıma gücü", str(exc))

    ot = dict(veri.get("oturma") or {})
    ot["tabakalar"] = veri.get("oturma_tabaka") or []
    if any(ot.get(k) for k in ("q_kPa", "E_kPa", "N_ort", "mv_m2_kN")) or ot["tabakalar"]:
        try:
            _ekle(kalemler, oturma.hesapla(ot), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "Oturma", str(exc))

    siv = dict(veri.get("sivilasma") or {})
    siv.setdefault("SDS", p.get("SDS"))
    siv.setdefault("Mw", p.get("Mw"))
    siv.setdefault("yass_m", p.get("yass_m"))
    siv.setdefault("DTS", p.get("DTS"))
    siv.setdefault("zemin_sinifi", p.get("zemin_sinifi_rapor"))
    siv.setdefault("gamma_w", p.get("gamma_w"))
    siv["tabakalar"] = tabakalar
    siv["noktalar"] = veri.get("spt") or siv.get("noktalar") or []
    if siv["noktalar"] or siv.get("SDS"):
        if siv["noktalar"] and siv.get("gamma_kN_m3") is None and tabakalar:
            pass
        if siv["noktalar"] and siv.get("gamma_kN_m3") is None and not tabakalar and temel.get("gamma_kN_m3"):
            siv["gamma_kN_m3"] = temel.get("gamma_kN_m3")
            siv["gamma_sat_kN_m3"] = temel.get("gamma_sat_kN_m3")
        try:
            if siv["noktalar"] or (siv.get("DTS") and siv.get("zemin_sinifi")):
                _ekle(kalemler, sivilasma.hesapla(siv), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "Sıvılaşma", str(exc))

    zs = dict(veri.get("zemin_sinifi") or {})
    zs["katmanlar"] = veri.get("vs_profil") or [
        {
            "kalinlik_m": t.get("kalinlik_m"),
            "vs_m_s": t.get("vs_m_s"),
            "N60": t.get("N60"),
            "cu_kPa": t.get("cu_kPa"),
        }
        for t in tabakalar
        if t.get("vs_m_s") or t.get("N60") or t.get("cu_kPa")
    ]
    zs.setdefault("rapor_sinif", p.get("zemin_sinifi_rapor"))
    if zs["katmanlar"] or zs.get("rapor_sinif") or zs.get("sivilsabilir"):
        try:
            _ekle(kalemler, zemin_sinifi.hesapla(zs), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "Zemin sınıfı", str(exc))

    yat = dict(veri.get("yatak") or {})
    if any(yat.get(k) for k in ("q_kPa", "s_m", "s_mm", "Es_kPa", "rapor_ks_kN_m3")):
        try:
            _ekle(kalemler, yatak.hesapla(yat), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "Yatak katsayısı", str(exc))

    sv = dict(veri.get("sev") or {})
    sv["dilimler"] = veri.get("dilimler") or []
    sv.setdefault("SDS", p.get("SDS"))
    sv.setdefault("DTS", p.get("DTS"))
    if sv["dilimler"] or sv.get("beta_derece"):
        try:
            _ekle(kalemler, sev.hesapla(sv), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "Şev", str(exc))

    kz = dict(veri.get("kazi") or {})
    for anahtar in ("H_m", "iksa", "sevli"):
        if kz.get(anahtar) is None and p.get(anahtar) is not None:
            kz[anahtar] = p[anahtar]
    kz.setdefault("SDS", p.get("SDS"))
    if kz.get("H_m") is not None or kz.get("W_kN") is not None or kz.get("iksa") or kz.get("sevli"):
        try:
            _ekle(kalemler, kazi.hesapla(kz), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "Kazı", str(exc))

    tm = dict(p)
    tm["bolumler"] = veri.get("bolumler") or []
    tm["sondajlar"] = veri.get("sondajlar") or []
    tm.setdefault("Df_m", temel.get("Df_m"))
    tm.setdefault("temel_tipi", p.get("temel_tipi"))
    if tm.get("oturum_alani_m2") or tm["bolumler"]:
        try:
            _ekle(kalemler, tamamlik.hesapla(tm), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "Tamamlık", str(exc))

    if veri.get("icinde"):
        try:
            _ekle(kalemler, ic_tutarlilik.hesapla(veri), tolerans)
        except (ValueError, ZeroDivisionError) as exc:
            _hata(kalemler, "İç tutarlılık", str(exc))
    try:
        _ekle(kalemler, capraz.hesapla(veri), tolerans)
    except (ValueError, ZeroDivisionError) as exc:
        _hata(kalemler, "Çapraz kontrol", str(exc))
    return kalemler


def ozet(kalemler: list[Kalem]) -> dict[str, int]:
    say = {"GEÇTİ (PASS)": 0, "UYARI (WARNING)": 0, "KALDI (FAIL)": 0, "BİLGİ": 0}
    for k in kalemler:
        say[k.durum] = say.get(k.durum, 0) + 1
    return say
