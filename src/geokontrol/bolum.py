"""Başlık başlık hesap.

Her başlığın kendi metnindeki sayılar yeğlenir. Eksik girdi raporun genelinden
alınırsa kalemin notunda yazılır. Eşleşmeyen kalemler «Başlık dışı hesaplar»dadır.
"""

from __future__ import annotations

import re

from geokontrol.baslik import Baslik, BaslikAgaci, duz_liste_kok, norm_tr
from geokontrol.baslik_esle import bakanlik_kodu
from geokontrol.motor import kontrol_et
from geokontrol.parse import sayi
from geokontrol.sonuc import DURUM_BILGI, DURUM_UYARI, YONETMELIK, Kalem, Sonuc, degerlendir
from geokontrol.tamamlik import EK12

_MODUL_AD = {
    "tasima": "Taşıma gücü",
    "oturma": "Oturma",
    "yatak": "Yatak katsayısı",
    "sivilasma": "Sıvılaşma",
    "zemin_sinifi": "Zemin sınıfı",
    "deprem": "Depremsellik",
    "sev": "Şev",
    "kazi": "Kazı",
    "sisme": "Şişme",
    "yass": "Yeraltı suyu",
    "tamamlik": "Tamamlık",
}


def _ara(metin: str, desen: str):
    es = re.search(desen, metin, flags=re.IGNORECASE | re.DOTALL)
    if not es:
        return None
    return sayi(es.group(1))


def yerel_sayilar(metin: str) -> dict:
    """Yalnız bu başlığın metninden okunan sayılar."""
    if not metin:
        return {}
    ks = re.search(r"kv\s*=\s*40\s*\*\s*([0-9]+(?:[.,][0-9]+)?)\s*\*\s*([0-9]+)\s*=\s*([0-9]+)", metin)
    return {
        "B_m": _ara(metin, r"(?:temel\s+)?(?:kısa kenarı|genişliği)[^\d]{0,40}([0-9]+(?:[.,][0-9]+)?)"),
        "L_m": _ara(metin, r"(?:uzun kenarı|temel uzunluğu)[^\d]{0,40}([0-9]+(?:[.,][0-9]+)?)"),
        "Df_m": _ara(metin, r"(?:gömme|gomme|Df)[^\d]{0,40}([0-9]+(?:[.,][0-9]+)?)"),
        "c_kPa": _ara(metin, r"\bcu\b[^\d]{0,20}([0-9]+(?:[.,][0-9]+)?)"),
        "phi_derece": _ara(metin, r"(?:φ|phi|sürtünme)[^\d]{0,30}([0-9]+(?:[.,][0-9]+)?)"),
        "gamma": _ara(metin, r"(?:γ|gamma|birim hacim)[^\d]{0,30}([0-9]+(?:[.,][0-9]+)?)"),
        "qk": _ara(metin, r"\bqk\b[^\d]{0,20}([0-9]+(?:[.,][0-9]+)?)"),
        "qt": _ara(metin, r"\bqt\b[^\d]{0,30}([0-9]{2,5})"),
        "qo": _ara(metin, r"\bqo\b[^\d]{0,30}([0-9]{2,5})"),
        "SDS": _ara(metin, r"\bSDS\b[^\d]{0,20}([0-9]+(?:[.,][0-9]+)?)"),
        "vs30": _ara(metin, r"Vs30[^\d]{0,20}([0-9]+(?:[.,][0-9]+)?)"),
        "oturma_cm": _ara(metin, r"toplam oturma[^\d]{0,20}~?\s*([0-9]+(?:[.,][0-9]+)?)"),
        "mv": _ara(metin, r"\bmv\b[^\d]{0,20}([0-9]+(?:[.,][0-9]+)?)"),
        "ks_ton": _ara(metin, r"([0-9]{3,5})\s*ton/m3"),
        "ks_kn": sayi(ks.group(3)) if ks else None,
        "H_m": _ara(metin, r"kaz[ıi]\s+derinliği[^\d]{0,20}([0-9]+(?:[.,][0-9]+)?)"),
    }


def _kod_modul(kalem: Kalem) -> str | None:
    ad = kalem.modul
    for kod, isim in _MODUL_AD.items():
        if ad == isim:
            return kod
    kod = kalem.kod
    if kod.startswith(("qo", "qt", "anlatim", "sigma", "k_")):
        return "tasima"
    if "oturma" in kod:
        return "oturma"
    if kod.startswith(("liq", "rd")):
        return "sivilasma"
    if kod.startswith("ks"):
        return "yatak"
    if any(p in kod for p in ("vs30", "n60", "cu30", "sinif", "masw")):
        return "zemin_sinifi"
    if kod.startswith("sondaj") or kod.startswith("bolum"):
        return "tamamlik"
    return None


def _en_uygun(dugumler: list[Baslik], modul: str, kalem: Kalem | None = None) -> Baslik | None:
    aday = [b for b in dugumler if modul in b.moduller]
    if kalem is not None and isinstance(kalem.hesap, (int, float)) and abs(float(kalem.hesap)) >= 20:
        token = str(int(round(abs(float(kalem.hesap)))))
        parca = kalem.ad.split(":")[0].strip() if ":" in kalem.ad else ""
        hits = []
        for b in dugumler:
            metin = b.metin or ""
            if token not in metin:
                continue
            if parca and parca not in metin and norm_tr(parca) not in norm_tr(metin):
                continue
            hits.append(b)
        if hits:
            return min(hits, key=lambda b: (len(b.metin), b.sayfa_bit - b.sayfa, b.sayfa))
    if not aday:
        return None
    return min(aday, key=lambda b: (b.sayfa, -b.duzey))


def _not_ekle(kalem: Kalem, notu: str) -> None:
    if not notu:
        return
    if notu not in (kalem.girdi_notu or ""):
        kalem.girdi_notu = (kalem.girdi_notu + " " + notu).strip()


def _yerel_hesap(baslik: Baslik, yerel: dict, genel: dict) -> list[Kalem]:
    """Başlıkta en az bir sayı varsa ilgili modülü, eksikleri not düşerek çalıştırır."""
    from geokontrol.oturma import hesapla as oturma_hesapla
    from geokontrol.tasima import hesapla as tasima_hesapla
    from geokontrol.yatak import hesapla as yatak_hesapla
    from geokontrol.zemin_sinifi import hesapla as zs_hesapla

    borc: list[str] = []

    def al(anahtar: str, y_anahtar: str | None = None):
        y_anahtar = y_anahtar or anahtar
        if yerel.get(y_anahtar) is not None:
            return yerel[y_anahtar]
        temel = (genel.get("temel") or {})
        proje = (genel.get("proje") or {})
        ot = genel.get("oturma") or {}
        yat = genel.get("yatak") or {}
        havuz = {**proje, **temel, **ot, **yat}
        if havuz.get(anahtar) is not None:
            borc.append(anahtar)
            return havuz[anahtar]
        return None

    kalemler: list[Kalem] = []
    yerel_var = any(v is not None for v in yerel.values())
    if not yerel_var:
        return []

    if "tasima" in baslik.moduller and (yerel.get("B_m") or yerel.get("qk") or yerel.get("qt") or yerel.get("c_kPa")):
        g = {
            "B_m": al("B_m"),
            "L_m": al("L_m"),
            "Df_m": al("Df_m") or 0.0,
            "c_kPa": al("c_kPa", "c_kPa"),
            "phi_derece": al("phi_derece") or 0,
            "cu_kPa": yerel.get("c_kPa") or al("cu_kPa"),
            "gamma_kN_m3": al("gamma_kN_m3", "gamma"),
            "sekil": "dikdortgen",
            "yontem": "vesic" if (yerel.get("c_kPa") and not yerel.get("phi_derece")) else "tbdy_ec7",
            "drenaj": "drenajsiz" if yerel.get("c_kPa") else "otomatik",
            "rapor_qult_kPa": yerel.get("qk"),
            "qo_kPa": yerel.get("qo") or yerel.get("qt"),
            "basinc_tanimi": "brut",
            "tabakalar": genel.get("tabakalar") or [],
        }
        if g["B_m"] and g["gamma_kN_m3"]:
            try:
                for s in tasima_hesapla(g):
                    if borc:
                        s.not_ = (s.not_ + " Bu başlıkta olmayan girdiler raporun genelinden alındı: " + ", ".join(borc) + ".").strip()
                    kalemler.extend(degerlendir(s, 5.0, None))
            except (ValueError, ZeroDivisionError, TypeError) as exc:
                kalemler.append(_bilgi(baslik, "Taşıma gücü", f"Başlık girdisi hesaplanamadı: {exc}"))

    if "oturma" in baslik.moduller and (yerel.get("oturma_cm") or yerel.get("mv") or yerel.get("B_m")):
        g = {
            "B_m": al("B_m"),
            "L_m": al("L_m"),
            "q_kPa": yerel.get("qo"),
            "mv_m2_kN": yerel.get("mv"),
            "H_oturma_m": _ara_basit(baslik.metin),
            "yontem": "mv",
            "rapor_s_cm": yerel.get("oturma_cm"),
        }
        if g["mv_m2_kN"] or g["rapor_s_cm"]:
            try:
                for s in oturma_hesapla(g):
                    if borc:
                        s.not_ = (s.not_ + " Eksik girdi rapor genelinden alındı.").strip()
                    kalemler.extend(degerlendir(s, 10.0, 5.0))
            except (ValueError, ZeroDivisionError, TypeError, KeyError):
                pass

    if "yatak" in baslik.moduller and (yerel.get("ks_ton") or yerel.get("ks_kn")):
        g = {
            "q_kPa": yerel.get("qt") or yerel.get("qo") or al("qo_kPa"),
            "s_mm": (yerel.get("oturma_cm") or 0) * 10 if yerel.get("oturma_cm") else None,
            "rapor_ks_kN_m3": yerel.get("ks_kn") or ((yerel.get("ks_ton") or 0) * 10 or None),
            "yontem": "bowles",
        }
        try:
            for s in yatak_hesapla(g):
                s.not_ = (s.not_ + " Yatak katsayısı bu başlığın metninden okundu.").strip()
                kalemler.extend(degerlendir(s, 10.0, None))
        except (ValueError, ZeroDivisionError, TypeError):
            pass

    if "zemin_sinifi" in baslik.moduller and yerel.get("vs30"):
        g = {
            "rapor_sinif": (genel.get("proje") or {}).get("zemin_sinifi_rapor"),
            "katmanlar": [],
        }
        try:
            for s in zs_hesapla(g):
                kalemler.extend(degerlendir(s, 3.0, None))
        except (ValueError, ZeroDivisionError, TypeError):
            pass

    for k in kalemler:
        k.baslik_id = baslik.kimlik
        k.sayfa = k.sayfa or baslik.sayfa
        if borc:
            _not_ekle(k, "Eksik girdi bu başlıkta yok; raporun başka bölümünden alındı: " + ", ".join(borc) + ".")
    return kalemler


def _ara_basit(metin: str):
    return _ara(metin or "", r"s[ıi]k[ıi]şabilir tabaka[^\d]{0,30}([0-9]+(?:[.,][0-9]+)?)")


def _bilgi(baslik: Baslik, modul: str, notu: str) -> Kalem:
    return Kalem(
        modul=modul, kod="baslik_bilgi", ad=baslik.tam_ad or baslik.ad,
        hesap=None, rapor=None, fark=None, fark_yuzde=None, tolerans="—",
        durum=DURUM_BILGI, formul="—", kaynak="Başlık metni", kaynak_turu="tutarlilik",
        esas=False, ara={}, varsayimlar=[], not_=notu, birim="—",
        baslik_id=baslik.kimlik, sayfa=baslik.sayfa, girdi_notu=notu,
    )


def _uyari_bos(baslik: Baslik) -> Kalem:
    return Kalem(
        modul="Başlık", kod="bos_baslik", ad=baslik.tam_ad or baslik.ad,
        hesap=None, rapor=None, fark=None, fark_yuzde=None, tolerans="—",
        durum=DURUM_UYARI, formul="—",
        kaynak="Bakanlık rapor formatı / başlık içeriği",
        kaynak_turu=YONETMELIK, esas=False, ara={}, varsayimlar=[],
        not_="Başlık var ancak bu aralıkta hesap veya sayısal sonuç bulunamadı.",
        birim="—", baslik_id=baslik.kimlik, sayfa=baslik.sayfa,
        girdi_notu="Boş başlık.",
    )


def _eksik_kalem(ad: str, neden: str) -> Kalem:
    return Kalem(
        modul="Eksik başlık", kod="eksik_baslik", ad=ad,
        hesap=None, rapor=None, fark=None, fark_yuzde=None, tolerans="—",
        durum=DURUM_UYARI, formul="—",
        kaynak="Zemin ve Temel Etüdü Tebliği EK-12 ve proje türü",
        kaynak_turu=YONETMELIK, esas=True, ara={}, varsayimlar=[],
        not_=neden, birim="—", baslik_id="eksik", girdi_notu=neden,
    )


_HESAP_MODUL = {"tasima", "oturma", "yatak", "sivilasma", "zemin_sinifi", "deprem", "sev", "kazi", "sisme"}


def basliklara_dagit(agac: BaslikAgaci, veri: dict, kalemler: list[Kalem]) -> list[Kalem]:
    """Kalemleri başlıklara yerleştirir, bölüm içi yeniden hesap ekler, eksikleri yazar."""
    dugumler = duz_liste_kok(agac.kokler)
    yerlesen: set[int] = set()
    tum = list(kalemler)

    for b in dugumler:
        yerel = yerel_sayilar(b.metin)
        yeni = _yerel_hesap(b, yerel, veri)
        var_kod = {(k.modul, k.kod) for k in b.kalemler}
        for k in yeni:
            if (k.modul, k.kod) in var_kod:
                continue
            b.kalemler.append(k)
            tum.append(k)
            var_kod.add((k.modul, k.kod))

    for k in kalemler:
        modul = _kod_modul(k)
        hedef = _en_uygun(dugumler, modul, k) if modul else None
        if hedef is None:
            agac.disari.kalemler.append(k)
            k.baslik_id = agac.disari.kimlik
            if not k.girdi_notu:
                _not_ekle(k, "Bu hesap, eşleşen bir rapor başlığının altında değil.")
            continue
        if any(v.modul == k.modul and v.kod == k.kod for v in hedef.kalemler):
            yerlesen.add(id(k))
            continue
        yerel = yerel_sayilar(hedef.metin)
        if not any(v is not None for v in yerel.values()):
            _not_ekle(k, "Bu başlıkta ayrı girdi ayrılmadı; raporun genelindeki değerler kullanıldı.")
        k.baslik_id = hedef.kimlik
        k.sayfa = k.sayfa or hedef.sayfa
        hedef.kalemler.append(k)

    # Boş hesap başlıkları
    for b in dugumler:
        hesap_mi = bool(set(b.moduller) & _HESAP_MODUL)
        if hesap_mi and not b.kalemler and not b.cocuklar:
            rakam = sum(ch.isdigit() for ch in (b.metin or ""))
            if rakam >= 30:
                bilgi = _bilgi(
                    b, "Başlık",
                    "Bu başlıkta sayılar var; otomatik modül girdisi ayrılmadı. Sayfadaki hesaba bakın.",
                )
                b.kalemler.append(bilgi)
                tum.append(bilgi)
            else:
                b.bos = True
                uyari = _uyari_bos(b)
                b.kalemler.append(uyari)
                tum.append(uyari)
                agac.eksik.kalemler.append(_eksik_kalem(
                    b.tam_ad,
                    "Başlık duruyor ancak içinde hesap yok.",
                ))

    if agac.kaynak != "modul":
        _eksikleri_doldur(agac, veri, dugumler)
    for k in agac.eksik.kalemler:
        if k not in tum:
            tum.append(k)
    return tum


def _eksikleri_doldur(agac: BaslikAgaci, veri: dict, dugumler: list[Baslik]) -> None:
    basliklar = [norm_tr(b.tam_ad) for b in dugumler]
    kodlar = {b.bakanlik for b in dugumler if b.bakanlik}
    kodlar |= {bakanlik_kodu(b.tam_ad) for b in dugumler}
    proje = veri.get("proje") or {}
    metin = " ".join(b.metin for b in dugumler)
    n = norm_tr(metin)
    for kod, ad, kosul in EK12:
        gerek = kosul == "her" or (kosul == "yuzeysel" and proje.get("temel_tipi") != "kazikli")
        if kosul == "iksa" and not (proje.get("iksa") or proje.get("H_m") or "iksa" in n or "kazi" in n):
            gerek = False
        elif kosul == "iksa":
            gerek = True
        if kosul == "kazikli":
            gerek = proje.get("temel_tipi") == "kazikli" or "derin temel" in n
        if kosul == "iyilestirme":
            gerek = bool(proje.get("iyilestirme")) or "iyilestirme" in n
        if kosul == "bilgi":
            gerek = False
        if not gerek:
            continue
        if kod in kodlar or any(norm_tr(ad)[:12] in h for h in basliklar):
            continue
        agac.eksik.kalemler.append(_eksik_kalem(ad, "Tebliğ EK-12 başlığı raporda bulunamadı."))

    if (proje.get("H_m") or "kazi" in n or "hafriyat" in n or "iksa" in n):
        kazi_var = any("kazi" in b.moduller or "sev" in b.moduller for b in dugumler)
        kazi_hesap = any(b.kalemler and ("kazi" in b.moduller) for b in dugumler)
        if not kazi_var:
            agac.eksik.kalemler.append(
                _eksik_kalem("Kazı / iksa hesabı", "Raporda kazı veya iksa geçiyor; ayrı kazı hesabı başlığı yok.")
            )
        elif not kazi_hesap:
            agac.eksik.kalemler.append(
                _eksik_kalem("Kazı hesabı boş", "Kazı başlığı var ancak sayısal kazı hesabı bulunamadı.")
            )


def rapor_basliklari(veri: dict, pdf_yol, kalemler: list[Kalem] | None = None) -> tuple[BaslikAgaci | None, list[Kalem]]:
    """PDF başlık ağacını kurar. PDF okunamazsa modül sırasına düşer."""
    from geokontrol.baslik import pdf_baslik_agaci

    if kalemler is None:
        kalemler = kontrol_et(veri)
    agac = None
    if pdf_yol:
        try:
            agac = pdf_baslik_agaci(pdf_yol)
        except Exception:
            agac = None
    if agac is None or not agac.kokler:
        agac = _modullerden(kalemler)
    kalemler = basliklara_dagit(agac, veri, kalemler)
    return agac, kalemler


def _modullerden(kalemler: list[Kalem]) -> BaslikAgaci:
    from geokontrol.baslik import BaslikAgaci

    grup: dict[str, Baslik] = {}
    for i, k in enumerate(kalemler):
        if k.modul not in grup:
            grup[k.modul] = Baslik(
                kimlik=f"m{len(grup)+1}",
                duzey=1,
                numara="",
                ad=k.modul,
                sayfa=0,
                kaynak="modul",
                moduller=[_kod_modul(k) or ""],
            )
        grup[k.modul].kalemler.append(k)
    eksik = Baslik("eksik", 1, "", "Eksik / Boş Başlıklar", 0, kaynak="ozel")
    disari = Baslik("disari", 1, "", "Başlık dışı hesaplar", 0, kaynak="ozel")
    return BaslikAgaci(list(grup.values()), "modul", 0, eksik, disari, [])
