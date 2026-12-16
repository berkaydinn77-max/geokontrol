"""Tablolardan ve sayfa metninden deney satırları."""

from __future__ import annotations

import re

from verisonuc.birimler import (
    birim_donustur,
    derinlik_aralik,
    derinlik_oku,
    norm_sondaj,
    parca_sayi,
    sayi,
    yass_denetle,
    yumusat,
)
from verisonuc.dogrula import dogrula_kayit, spt_n_tamamla
from verisonuc.jeofizik import jeofizik_ekle
from verisonuc.katalog import ALANLAR, USCS_RE, sutun_alani
from verisonuc.log_spt import log_mu, logdan, n60_ekle
from verisonuc.modeller import Deger, HamSayfa, HucreHam, Kayit, Rapor, Taninmayan

_META = {"sondaj", "derinlik", "numune", "ornek_tipi", "deney_turu", "yontem", "ortam"}
_SIVI_IZIN = {"sondaj", "derinlik", "numune", "n", "n60", "n160", "n15_1", "n15_2", "n15_3", "uscs", "ince"}


def _baslik_govde(tablo: list[list[HucreHam]]) -> tuple[list[str], list[list[HucreHam]]]:
    satirlar = [r for r in tablo if any(h.metin.strip() for h in r)]
    if not satirlar:
        return [], []

    def veri_mi(r: list[HucreHam]) -> bool:
        dolu = [h for h in r if h.metin.strip()]
        if not dolu:
            return False
        nums = sum(1 for h in dolu if sayi(h.metin) is not None or derinlik_aralik(h.metin)[0] is not None)
        return nums >= max(1, int(len(dolu) * 0.45))

    i = 0
    while i < len(satirlar) and sum(1 for h in satirlar[i] if h.metin.strip()) <= 1:
        i += 1
    if i >= len(satirlar):
        return [], []
    baslik_satir = []
    while i < len(satirlar) and not veri_mi(satirlar[i]) and len(baslik_satir) < 3:
        baslik_satir.append(satirlar[i])
        i += 1
    if not baslik_satir:
        baslik_satir = [satirlar[0]]
        i = 1
    gen = max(len(r) for r in satirlar)
    baslik = []
    for col in range(gen):
        parca = []
        for hr in baslik_satir:
            if col < len(hr) and hr[col].metin.strip():
                parca.append(hr[col].metin.strip())
        baslik.append(" ".join(parca))
    return baslik, satirlar[i:]


def _deger_yap(alan: str, ham: HucreHam, baslik: str, sayfa: int) -> Deger | None:
    metin = ham.metin.strip()
    if not metin or metin in {"-", "—", "–"}:
        return None
    etiket, birim, _deney = ALANLAR[alan]
    if alan in {"tanim", "ayrisma", "ornek_tipi", "deney_turu", "yontem", "ortam", "numune"}:
        return Deger(alan, metin, birim, sayfa, metin, ham.guven)
    if alan == "uscs":
        m = USCS_RE.search(metin.upper())
        deger = m.group(1).upper() if m else metin
        return Deger(alan, deger, birim, sayfa, metin, ham.guven)
    if alan == "sondaj":
        ad = norm_sondaj(metin)
        if not ad:
            return None
        return Deger(alan, ad, "", sayfa, metin, ham.guven)
    if alan == "yass" and sayi(metin) is None:
        y = yumusat(metin)
        if y not in {"gorulmedi", "yok", "kuru"} and "gorulmedi" not in y:
            return None
        return Deger("yass", metin, "", sayfa, metin, min(ham.guven, 80), neden="Sayısal seviye yok.")
    if alan == "vs30":
        deger = sayi(metin)
        if deger in {360.0, 760.0, 1500.0}:
            return None
    if alan == "yass":
        deger = sayi(metin)
        sup, neden = yass_denetle(deger, None)
        if deger is not None and deger >= 100000:
            return Deger("yass", deger, "m", sayfa, metin, 40, True, neden)
        return Deger("yass", deger, "m", sayfa, metin, ham.guven if not sup else 50, sup, neden)
    if alan == "derinlik":
        a, b, neden, sup = derinlik_oku(metin)
        if a is None:
            return None
        notu = neden
        if b is not None:
            notu = (notu + f" aralik:{b}").strip()
        return Deger(alan, a, "m", sayfa, metin, ham.guven if not sup else 55, sup, notu)
    sayisal = parca_sayi(metin) if alan == "derinlik" else sayi(metin)
    if sayisal is None:
        sayisal = parca_sayi(metin)
    if sayisal is None:
        return None
    deger, birim2, notu = birim_donustur(alan, float(sayisal), metin, baslik)
    return Deger(alan, deger, birim2 or birim, sayfa, metin, ham.guven, neden=notu)


def _deney_kodu(alan: str, sayfa_sinif: str, etiketler: set[str], hucre_alan: dict[str, Deger]) -> str | None:
    _e, _b, deney = ALANLAR[alan]
    if alan in {"c", "phi"}:
        tur = ""
        dt = hucre_alan.get("deney_turu")
        if dt and isinstance(dt.deger, str):
            tur = yumusat(dt.deger)
        if sayfa_sinif == "kesme" or "kesme" in etiketler:
            return "kesme"
        if tur in {"uu", "cu", "cd"} or sayfa_sinif == "uc_eksenli" or "uc_eksenli" in etiketler:
            return "uc_eksenli"
        return "uc_eksenli"
    if alan == "yass" and isinstance(hucre_alan.get("yass").deger, str) if hucre_alan.get("yass") else False:
        return "sondaj_liste"
    return deney


def _satirdan(
    hucreler: list[HucreHam],
    baslik: list[str],
    alan_sutun: list[str | None],
    sayfa: HamSayfa,
    onceki: str | None,
) -> tuple[list[Kayit], str | None]:
    ham_alan: dict[str, Deger] = {}
    guven_alan: dict[str, float] = {}
    for i, alan in enumerate(alan_sutun):
        if not alan or i >= len(hucreler):
            continue
        if sayfa.sinif == "sivilsma" and alan not in _SIVI_IZIN and alan not in _META:
            continue
        if sayfa.sinif == "kroki":
            return [], onceki
        if alan == "pl" and sayfa.sinif == "presiyometre":
            alan = "plimit"
        ipucu = " ".join(baslik)
        d = _deger_yap(
            alan, hucreler[i],
            ((baslik[i] if i < len(baslik) else "") + " " + ipucu),
            sayfa.no,
        )
        if d is None:
            continue
        if alan not in ham_alan or d.guven >= guven_alan.get(alan, 0):
            ham_alan[alan] = d
            guven_alan[alan] = d.guven
    sondaj = None
    if "sondaj" in ham_alan and isinstance(ham_alan["sondaj"].deger, str):
        sondaj = ham_alan["sondaj"].deger
    elif onceki:
        sondaj = onceki
    derinlik = None
    bitis = None
    if "derinlik" in ham_alan:
        derinlik = ham_alan["derinlik"].deger if not isinstance(ham_alan["derinlik"].deger, str) else None
        m = re.search(r"aralik:([0-9.]+)", ham_alan["derinlik"].neden or "")
        if m:
            bitis = float(m.group(1))
            ham_alan["derinlik"].neden = ""
    numune = ham_alan["numune"].deger if "numune" in ham_alan else None
    if isinstance(numune, float):
        numune = str(numune)

    gruplar: dict[str, dict[str, Deger]] = {}
    for alan, d in ham_alan.items():
        if alan in _META or alan == "derinlik":
            continue
        deney = _deney_kodu(alan, sayfa.sinif, sayfa.etiketler, ham_alan)
        if not deney:
            continue
        gruplar.setdefault(deney, {})[alan] = d
    if not gruplar and sondaj and derinlik is not None and sayfa.sinif in {"sondaj_liste", "sondaj_log"}:
        pass
    kayitlar = []
    for deney, degerler in gruplar.items():
        k = Kayit(
            deney=deney, sondaj=sondaj, derinlik_m=derinlik if isinstance(derinlik, float) else None,
            derinlik_bit_m=bitis, numune=str(numune) if numune else None,
            sayfa=sayfa.no, degerler=degerler, kaynak=sayfa.kaynak,
        )
        if deney == "spt" and "ret" not in k.degerler:
            spt_n_tamamla(k)
        if "derinlik" in ham_alan and ham_alan["derinlik"].supheli:
            for d in k.degerler.values():
                d.supheli = True
                notu = ham_alan["derinlik"].neden
                if notu and notu not in d.neden:
                    d.neden = (d.neden + " " + notu).strip()
        kayitlar.append(k)
    yeni = sondaj or onceki
    return kayitlar, yeni


def tablodan(tablo: list[list[HucreHam]], sayfa: HamSayfa) -> tuple[list[Kayit], bool]:
    baslik, govde = _baslik_govde(tablo)
    if not baslik or not govde:
        return [], False
    alanlar = [sutun_alani(b, sayfa.sinif) for b in baslik]
    tanindi = any(a for a in alanlar if a and a not in {"sondaj", "derinlik", "numune"})
    if not tanindi:
        return [], False
    cikti = []
    onceki = _sayfa_sondaj(sayfa.metin)
    for satir in govde:
        # kısa satırları başlık genişliğine tamamla
        if len(satir) < len(alanlar):
            satir = satir + [HucreHam("", 100)] * (len(alanlar) - len(satir))
        kayitlar, onceki = _satirdan(satir, baslik, alanlar, sayfa, onceki)
        cikti.extend(kayitlar)
    adlar = {k.sondaj for k in cikti if k.sondaj}
    if len(adlar) == 1:
        ad = next(iter(adlar))
        for k in cikti:
            if not k.sondaj:
                k.sondaj = ad
    return cikti, True


_SAYFA_SONDAJ = re.compile(
    r"sondaj\s*(?:no|kuyusu|numaras[ıi])\s*[:\-/]?\s*((?:SK|BH|CPT|SD|KUYU)\s*[-–]?\s*\d{1,3})",
    re.IGNORECASE,
)


def _sayfa_sondaj(metin: str) -> str | None:
    m = _SAYFA_SONDAJ.search(metin or "")
    if not m:
        return None
    return norm_sondaj(m.group(1))


_REGEX = [
    ("elek", "cakil", r"cakil\s+miktar[ıi]?\s*%?\s*[:=]?\s*([0-9]+(?:[.,]\s*[0-9]+)?)"),
    ("elek", "kum", r"kum\s+miktar[ıi]?\s*%?\s*[:=]?\s*([0-9]+(?:[.,]\s*[0-9]+)?)"),
    ("elek", "ince", r"ince(?:\s*\(?\s*kil\s*[-–]\s*silt\s*\)?)?\s*miktar[ıi]?\s*%?\s*[:=]?\s*([0-9]+(?:[.,]\s*[0-9]+)?)"),
    ("hidrometre", "silt", r"silt\s*(?:miktar[ıi])?\s*%?\s*[:=]?\s*([0-9]+(?:[.,]\s*[0-9]+)?)"),
    ("hidrometre", "kil", r"(?<![a-z])kil\s*(?:miktar[ıi])?\s*%?\s*[:=]?\s*([0-9]+(?:[.,]\s*[0-9]+)?)"),
    ("atterberg", "ll", r"(?:likit\s+limit|l\s*l)\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)"),
    ("atterberg", "pl", r"(?:plastik\s+limit|p\s*l)\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)"),
    ("atterberg", "pi", r"(?:plastisite\s+ind[ie]s[ıi]|p\s*i)\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)"),
    ("permeabilite", "k", r"(?:permeabilite|ge[cç]irgenlik)\s*(?:k)?\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?\s*[x×]\s*10\s*\^?\s*[+-]?\d+)"),
    ("serbest", "qu", r"(?:serbest\s+bas[ıi]n[cç]|q\s*u)\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)"),
]

_KATMAN = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*[-–]\s*(\d+(?:[.,]\d+)?)\s*metre(?:\s+aras[ıi]nda)?(.{0,90})",
    re.IGNORECASE,
)
_SK_PAR = re.compile(r"(SK\s*[-–]?\s*\d+)", re.IGNORECASE)


def metinden(sayfa: HamSayfa) -> list[Kayit]:
    if sayfa.sinif in {"kroki", "fotograf", "icindekiler"} or log_mu(sayfa.metin):
        return []
    metin = sayfa.metin or ""
    y = yumusat(re.sub(r"(\d)\s*,\s*(\d)", r"\1.\2", metin))
    sondaj = _sayfa_sondaj(metin)
    if not sondaj and sayfa.sinif in {"elek", "hidrometre", "atterberg", "su", "presiyometre"}:
        msk = re.search(r"SK\s*[-–]?\s*(\d{1,2})\b", metin, re.IGNORECASE)
        if msk and int(msk.group(1)) <= 40:
            sondaj = f"SK-{int(msk.group(1))}"
    der_a, der_b = None, None
    mder = re.search(
        r"(?:numune[^\n]{0,40}derinlik|derinlik)\s*\(?m\)?\s*[:=]?\s*([0-9][0-9\s.,]{0,14}(?:[-–][0-9][0-9\s.,]{0,8})?)",
        y,
    )
    if mder:
        der_a, der_b = derinlik_aralik(mder.group(1))
    if der_a is None:
        m2 = re.search(r"derinlik[^\d]{0,30}(\d+[.,]\d+)\s*[-–]\s*(\d+[.,]\d+)", y)
        if m2:
            der_a, der_b = derinlik_aralik(f"{m2.group(1)}-{m2.group(2)}")
    cikti = []
    bulunan: dict[str, Deger] = {}
    for deney, alan, desen in _REGEX:
        if deney not in sayfa.etiketler and sayfa.sinif != deney:
            # Vs30 her jeofizik sayfada aranır; diğerleri yalnız ilgili sayfada
            if not (alan == "vs30" and "jeofizik" in sayfa.etiketler):
                continue
        m = re.search(desen, y, flags=re.IGNORECASE)
        if not m:
            continue
        ham = HucreHam(m.group(1), 75 if sayfa.kaynak == "ocr" else 95)
        d = _deger_yap(alan, ham, m.group(0), sayfa.no)
        if d is None:
            continue
        bulunan.setdefault(deney, {})
        if isinstance(bulunan[deney], dict):
            bulunan[deney][alan] = d
    for deney, degerler in bulunan.items():
        if not isinstance(degerler, dict) or not degerler:
            continue
        cikti.append(Kayit(
            deney=deney, sondaj=sondaj,
            derinlik_m=der_a, derinlik_bit_m=der_b,
            numune=None, sayfa=sayfa.no, degerler=degerler, kaynak=sayfa.kaynak,
        ))
    # Anlatıdaki tabaka cümleleri
    if sayfa.sinif in {"metin", "sondaj_log", "zemin"}:
        guncel = None
        for parca in re.split(r"\n+", metin):
            msk = _SK_PAR.search(parca)
            if msk:
                guncel = norm_sondaj(msk.group(1)) or guncel
            for mk in _KATMAN.finditer(parca):
                a, b = sayi(mk.group(1)), sayi(mk.group(2))
                if a is None or b is None or b <= a or b - a > 40:
                    continue
                tanim = " ".join(mk.group(3).split())
                if len(tanim) < 8:
                    continue
                degerler = {"tanim": Deger("tanim", tanim[:180], "", sayfa.no, tanim[:180], 90 if sayfa.kaynak == "metin" else 70)}
                us = USCS_RE.search(tanim.upper())
                if us:
                    degerler["uscs"] = Deger("uscs", us.group(1).upper(), "", sayfa.no, us.group(0), degerler["tanim"].guven)
                cikti.append(Kayit(
                    "zemin", guncel, a, b, None, sayfa.no, degerler, sayfa.kaynak,
                ))
                if us:
                    cikti.append(Kayit(
                        "sinif", guncel, a, b, None, sayfa.no,
                        {"uscs": degerler["uscs"]}, sayfa.kaynak,
                    ))
    return cikti


def _anahtar(k: Kayit, alan: str, d: Deger) -> tuple:
    der = round(k.derinlik_m, 2) if k.derinlik_m is not None else None
    if isinstance(d.deger, float):
        deger = round(d.deger, 3)
    else:
        deger = d.deger
    return (k.deney, k.sondaj, der, alan, deger)


def _tekillestir(kayitlar: list[Kayit]) -> list[Kayit]:
    gorulen = set()
    cikti = []
    for k in kayitlar:
        yeni = {}
        for alan, d in k.degerler.items():
            ana = _anahtar(k, alan, d)
            if ana in gorulen:
                continue
            gorulen.add(ana)
            yeni[alan] = d
        if not yeni:
            continue
        k.degerler = yeni
        cikti.append(k)
    return cikti


def _ll_pi(kayitlar: list[Kayit], sondaj, der) -> tuple[float | None, float | None]:
    ll = pi = None
    for k in kayitlar:
        if k.deney != "atterberg" or k.sondaj != sondaj:
            continue
        if der is not None and k.derinlik_m is not None and abs(k.derinlik_m - der) > 0.2:
            continue
        if "ll" in k.degerler and not isinstance(k.degerler["ll"].deger, str):
            ll = k.degerler["ll"].deger
        if "pi" in k.degerler and not isinstance(k.degerler["pi"].deger, str):
            pi = k.degerler["pi"].deger
    return ll, pi


_SU_ETIKET = re.compile(
    r"su\s+muhtev\w*[^\n]{0,50}?(\d+[.,]\d+)",
    re.IGNORECASE,
)
_SU_TAM = re.compile(
    r"su\s+muhtev\w*[^\n]{0,50}?(\d{3,4})(?!\d)",
    re.IGNORECASE,
)
_PRES_DER = re.compile(
    r"deney\s*der\w*[^\d]{0,40}(\d+[.,]\d+)",
    re.IGNORECASE,
)


def _ondaliklar(satir: str) -> list[tuple[float, str]]:
    cikti = []
    for ham in re.findall(r"\d+[.,]\d+", satir):
        deger = sayi(ham)
        if deger is not None:
            cikti.append((deger, ham))
    return cikti


def _su_deger(ham: str) -> tuple[float, str] | None:
    """Etiketteki yüzde. Virgülü yutulmuş 2877, 28,77 olur."""
    deger = sayi(ham)
    if deger is None:
        return None
    neden = "Su muhtevası etiketi."
    if re.fullmatch(r"\d{3,4}", ham) and deger >= 100:
        aday = deger / 100.0
        if 5 <= aday <= 80:
            return aday, "Ondalık ayracı onarıldı; su muhtevası etiketi."
        return None
    if 5 <= deger <= 80:
        return deger, neden
    return None


def _su_etiket(sayfa: HamSayfa) -> list[Kayit]:
    if log_mu(sayfa.metin):
        return []
    metin = sayfa.metin or ""
    bulunan = None
    ham = ""
    eslesmeler = list(_SU_ETIKET.finditer(metin)) or list(_SU_TAM.finditer(metin))
    for m in eslesmeler:
        aday = _su_deger(m.group(1))
        if aday:
            bulunan = aday
            ham = m.group(1)
            break
    if not bulunan:
        return []
    deger, neden = bulunan
    sondaj = _sayfa_sondaj(metin)
    if not sondaj:
        msk = re.search(r"SK\s*[-–]?\s*(\d{1,2})\b", metin, re.IGNORECASE)
        if msk and int(msk.group(1)) <= 40:
            sondaj = f"SK-{int(msk.group(1))}"
    der_a, der_b = None, None
    y = yumusat(re.sub(r"(\d)\s*,\s*(\d)", r"\1.\2", metin))
    mder = re.search(r"derinlik[^\d]{0,20}(\d+[.,]\d+)\s*[-–]\s*(\d+[.,]\d+)", y)
    if mder:
        der_a, der_b, _neden, sup = derinlik_oku(f"{mder.group(1)}-{mder.group(2)}")
        if sup or der_a is None:
            der_a, der_b = None, None
    w = Deger("w", deger, "%", sayfa.no, ham, 78, neden=neden)
    return [Kayit("su", sondaj, der_a, der_b, None, sayfa.no, {"w": w}, sayfa.kaynak)]


def _toplu_w(sayfa: HamSayfa) -> list[Kayit]:
    """Toplu sonuç satırında birim hacimden sonraki ondalık, su muhtevasıdır."""
    y = yumusat(sayfa.metin or "")
    if "toplu sonu" not in y:
        return []
    cikti = []
    for satir in (sayfa.metin or "").splitlines():
        msk = re.search(r"\b(SK)\s*[-–]?\s*(\d{1,2})\b", satir, re.IGNORECASE)
        mar = re.search(r"(\d+[.,]\d+)\s*[-–]\s*(\d+[.,]?\d*)", satir)
        if not msk or not mar:
            continue
        sondaj = f"SK-{int(msk.group(2))}"
        der_a, der_b, _n, sup = derinlik_oku(f"{mar.group(1)}-{mar.group(2)}")
        if sup or der_a is None:
            der_a, der_b = None, None
        toks = re.findall(r"\d+[.,]\d+|\d+", satir[mar.end():])
        if not toks:
            continue
        i = 0
        ilk = sayi(toks[0])
        if ilk is not None and (
            (re.search(r"[,.]", toks[0]) and 1.0 <= ilk <= 3.3)
            or (re.fullmatch(r"\d{3}", toks[0]) and 100 <= ilk <= 280)
        ):
            i = 1
        if i >= len(toks) or not re.search(r"[,.]", toks[i]):
            continue
        w = sayi(toks[i])
        if w is None or not (5 <= w <= 80):
            continue
        cikti.append(Kayit(
            "su", sondaj, der_a, der_b, None, sayfa.no,
            {"w": Deger("w", w, "%", sayfa.no, toks[i], 72, neden="Toplu sonuç tablosu, su muhtevası sütunu.")},
            sayfa.kaynak,
        ))
    return cikti


def _pres_form(sayfa: HamSayfa) -> list[Kayit]:
    """Fotoğraflı presiyometre formunun sonuç kutusu. Uydurma sayı yazılmaz."""
    metin = sayfa.metin or ""
    y = yumusat(metin)
    if not any(k in y for k in ("elastisite", "modulus", "limit basinc", "limit pressure", "pl*")):
        return []
    pl = pln = em = None
    for satir in metin.splitlines():
        s = yumusat(satir)
        sayilar = _ondaliklar(satir)
        if not sayilar:
            continue
        if "pl*" in s or "pl *" in satir.lower() or ("net" in s and "limit" in s):
            aday = [(d, h) for d, h in sayilar if 0.2 <= d <= 40]
            if pln is None and aday:
                pln = aday[-1]
        elif "elastisite" in s or "modulus" in s or re.search(r"\bem\b", s):
            aday = [(d, h) for d, h in sayilar if 2 <= d <= 120]
            if em is None and aday:
                em = aday[-1]
        elif ("limit" in s and "pl" in s) or re.search(r"\bpl\b", s):
            aday = [(d, h) for d, h in sayilar if 0.2 <= d <= 40]
            if pl is None and aday:
                pl = aday[-1]
    if not any((pl, pln, em)):
        return []
    sondaj = _sayfa_sondaj(metin)
    if not sondaj:
        msk = re.search(r"SK\s*[-–]?\s*(\d{1,2})\b", metin, re.IGNORECASE)
        if msk and int(msk.group(1)) <= 40:
            sondaj = f"SK-{int(msk.group(1))}"
    der = None
    md = _PRES_DER.search(y)
    if md:
        der = sayi(md.group(1))
        if der is None or not (0.3 <= der <= 80):
            der = None
    degerler = {}
    if pl:
        d = _deger_yap("plimit", HucreHam(pl[1], 74), "Limit basınç PL (kg/cm²)", sayfa.no)
        if d:
            degerler["plimit"] = d
    if pln:
        d = _deger_yap("plnet", HucreHam(pln[1], 74), "Net limit basınç PL* (kg/cm²)", sayfa.no)
        if d:
            degerler["plnet"] = d
    if em:
        d = _deger_yap("emodul", HucreHam(em[1], 74), "Elastisite modülü Em (kg/cm²)", sayfa.no)
        if d:
            degerler["emodul"] = d
    if not degerler or not sondaj or der is None:
        return []
    for d in degerler.values():
        d.neden = ("Presiyometre formu. " + d.neden).strip()
    return [Kayit("presiyometre", sondaj, der, None, None, sayfa.no, degerler, sayfa.kaynak)]


def sayfa_cikar(sayfa: HamSayfa) -> tuple[list[Kayit], list[Taninmayan]]:
    kayitlar: list[Kayit] = []
    taninmayan: list[Taninmayan] = []
    if sayfa.sinif == "kroki":
        return [], []
    log_sayfa = log_mu(sayfa.metin) or sayfa.sinif == "sondaj_log"
    if not log_sayfa:
        for tablo in sayfa.tablolar:
            bulunan, tanindi = tablodan(tablo, sayfa)
            kayitlar.extend(bulunan)
            if tanindi or sayfa.sinif in {"icindekiler", "fotograf", "kroki"}:
                continue
            govde_sayi = 0
            for satir in tablo[1:]:
                govde_sayi += sum(1 for h in satir if sayi(h.metin) is not None)
            on = " | ".join(h.metin for h in tablo[0] if h.metin)[:180]
            if len(tablo) >= 2 and len(tablo[0]) >= 2 and govde_sayi >= 2:
                taninmayan.append(Taninmayan(sayfa.no, "Tanınmayan tablo", on or "(başlık yok)"))
    kayitlar.extend(metinden(sayfa))
    kayitlar.extend(_su_etiket(sayfa))
    kayitlar.extend(_toplu_w(sayfa))
    kayitlar.extend(_pres_form(sayfa))
    kayitlar.extend(logdan(sayfa))
    kayitlar.extend(jeofizik_ekle(sayfa, kayitlar))
    kayitlar = _tekillestir(kayitlar)
    for k in kayitlar:
        ll, pi = _ll_pi(kayitlar, k.sondaj, k.derinlik_m)
        dogrula_kayit(k, ll, pi)
    return kayitlar, taninmayan


def _proje(sayfalar: list[HamSayfa]) -> dict:
    metin = "\n".join(s.metin for s in sayfalar[:4])
    proje = {}
    m = re.search(r"proje(?:\s*ad[ıi])?\s*[:：]\s*(.+)", metin, re.IGNORECASE)
    if m:
        proje["ad"] = " ".join(m.group(1).split())[:160]
    m = re.search(
        r"(?:oturum|taban)\s+alan[ıi]\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)\s*m",
        yumusat(metin),
    )
    if m:
        proje["oturum_alani_m2"] = sayi(m.group(1))
    m = re.search(r"rapor\s*no\s*[:：]\s*([A-Z0-9][A-Z0-9./-]{2,})", metin, re.IGNORECASE)
    if m:
        proje["rapor_no"] = m.group(1)
    return proje


def _form_mu(k: Kayit) -> bool:
    return any(str(d.neden).startswith("Presiyometre formu") for d in k.degerler.values())


def _pres_formu_tabloyla(kayitlar: list[Kayit]) -> None:
    """Fotoğraf hücresi dağınıkssa, aynı kuyu ve derinlikteki tablo satırı kullanılır."""
    referans: dict[tuple, dict[str, list]] = {}
    for k in kayitlar:
        if k.deney != "presiyometre" or _form_mu(k) or not k.sondaj or k.derinlik_m is None:
            continue
        ana = (k.sondaj, round(float(k.derinlik_m), 2))
        for alan in ("emodul", "plimit", "plnet"):
            d = k.degerler.get(alan)
            if d is None or isinstance(d.deger, str) or d.deger is None:
                continue
            referans.setdefault(ana, {}).setdefault(alan, []).append(d)
    for k in kayitlar:
        if k.deney != "presiyometre" or not _form_mu(k) or not k.sondaj or k.derinlik_m is None:
            continue
        ref = referans.get((k.sondaj, round(float(k.derinlik_m), 2)))
        if not ref:
            continue
        for alan, adaylar in ref.items():
            tablo = adaylar[0]
            d = k.degerler.get(alan)
            yakin = d is not None and not isinstance(d.deger, str) and d.deger is not None and abs(float(d.deger) - float(tablo.deger)) <= max(1.0, abs(float(tablo.deger)) * 0.03)
            if yakin:
                continue
            notu = f"Fotoğraf hücresi net okunamadı; s.{tablo.sayfa} tablosundaki aynı kuyu ve derinlik."
            k.degerler[alan] = Deger(
                alan, tablo.deger, tablo.birim, k.sayfa, tablo.ham, 72, False,
                "Presiyometre formu. " + notu,
            )


def _devam_sondaj(sayfalar: list[HamSayfa], kayitlar: list[Kayit]) -> None:
    """Logun arka sayfasında sondaj no yoksa, önceki logun kuyusu yazılır."""
    from verisonuc.log_spt import baslik_oku

    onceki = None
    for s in sayfalar:
        if not (log_mu(s.metin) or s.sinif == "sondaj_log"):
            onceki = None
            continue
        no = baslik_oku(s.metin).get("sondaj")
        if no:
            onceki = no
            continue
        if not onceki:
            continue
        for k in kayitlar:
            if k.sayfa == s.no and not k.sondaj and k.deney in {"spt", "zemin"}:
                k.sondaj = onceki


def rapor_kur(sayfalar: list[HamSayfa], dosya: str, sayfa_sayisi: int, ilk: int, son: int, motor: str) -> Rapor:
    kayitlar: list[Kayit] = []
    taninmayan: list[Taninmayan] = []
    for s in sayfalar:
        k, t = sayfa_cikar(s)
        kayitlar.extend(k)
        taninmayan.extend(t)
    _devam_sondaj(sayfalar, kayitlar)
    _pres_formu_tabloyla(kayitlar)
    n60_ekle(kayitlar)
    return Rapor(
        dosya=dosya,
        sayfa_sayisi=sayfa_sayisi,
        ilk=ilk,
        son=son,
        proje=_proje(sayfalar),
        kayitlar=kayitlar,
        sayfalar=sayfalar,
        taninmayan=taninmayan,
        notlar=[],
        motor=motor,
    )
