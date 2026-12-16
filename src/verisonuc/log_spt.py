"""Sondaj logundaki SPT ve başlık.

Kuyu derinliği yalnız başlıktaki 'Sondaj derinliği' veya 'kuyu sonu' satırından gelir.
YASS, yeraltı suyu hücresinden veya yeraltı suyu simgesinden okunur. Koordinat ve
yan sütundaki derinlik kutusu YASS olmaz. Okunamazsa boş kalır. Ret için N ve
eşdeğer N uydurulmaz. N60 ayrı, türetilmiş bir sütundur.
"""

from __future__ import annotations

import re

from verisonuc.ayarlar import spt_ayar
from verisonuc.birimler import norm_sondaj, sayi, yass_denetle, yumusat
from verisonuc.katalog import USCS_RE
from verisonuc.modeller import Deger, HamSayfa, Kayit
from verisonuc.spt_duzelt import cb_cap, cn_tbdy, cr_tij

_SPT = re.compile(r"\b(?:spt|spte|spit|spls|spts|spa|spi|spl|spe)\w*", re.IGNORECASE)
_RET_CM = re.compile(r"(\d+(?:[.,]\d+)?)\s*/\s*(\d+(?:[.,]\d+)?)\s*cm\b|\b(\d{2,3})\s*/\s*(\d+(?:[.,]\d+)?)\b", re.IGNORECASE)
_RET_HARF = re.compile(r"\b(r|ref\.?|red\.?|ret)\b", re.IGNORECASE)
_LEJANT = re.compile(r"k[ıi]vam\s+durum|ayr[ıi][sş]ma\s+derece|dayan[ıi]ml", re.IGNORECASE)
_ZEMIN = re.compile(r"(kil|kum|çak|cak|silt|dolgu|kireç|kirec|çakıl|cakil)", re.IGNORECASE)


def _duz(metin: str) -> str:
    return yumusat(re.sub(r"(\d)\s*,\s*(\d)", r"\1.\2", metin or "")).replace("'", "")


def log_mu(metin: str) -> bool:
    y = _duz(metin)
    if "sondaj logu" in y or "temel sondaj log" in y:
        return True
    if ("sondaj derin" in y or "sonda derin" in y) and "spt" in y and ("yeralti suyu" in y or re.search(r"\byass\b", y)):
        return True
    return False


def _ust_metin(metin: str) -> str:
    """Lejanttan önceki satırlar. 90–100 % ayrışma kuyu derinliği değildir."""
    satirlar = []
    for satir in (metin or "").splitlines():
        if _LEJANT.search(satir):
            break
        satirlar.append(satir)
    return "\n".join(satirlar)


def _sondaj_no(metin: str) -> str | None:
    m = re.search(r"sondaj\s*no\s*[:\-]?\s*([A-Za-z]{0,4}\s*[-–]?\s*\d{1,3})", metin, re.IGNORECASE)
    if m:
        no = norm_sondaj(m.group(1))
        if no and int(no.split("-")[-1]) <= 40:
            return no
    m2 = re.search(r"\bS\s*K\s*[-–]?\s*(\d{1,2})\b", metin, re.IGNORECASE)
    if m2 and int(m2.group(1)) <= 40:
        return f"SK-{int(m2.group(1))}"
    return None


def _baslik_derinlik(ust: str) -> float | None:
    """Başlık veya 'kuyu sonu'. Lejanttaki 90–100 okunmaz."""
    hazir = _duz(ust)
    m = re.search(
        r"(?:sondaj|sonda)\s*derinli\w*\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)",
        hazir,
    )
    if m:
        deger = sayi(m.group(1))
        if deger is not None and 1 <= deger <= 80:
            return deger
    m = re.search(r"kuyu\s*sonu\s*([0-9]+(?:\.[0-9]+)?)", hazir)
    if m:
        deger = sayi(m.group(1))
        if deger is not None and 1 <= deger <= 80:
            return deger
    return None


def _baslik_yass(ust: str, kuyu: float | None) -> tuple[float | None, bool, str]:
    """Yeraltı suyu hücresi. Koordinatla aynı satırdaki sayı yan derinlik kutusudur."""
    for satir in ust.splitlines():
        y = _duz(satir)
        m = re.search(r"(?:yeralti\s*suyu|yass)\s*(?:\(m\)|m)?\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)", y)
        if not m:
            continue
        # '27091770 Yeraltı suyu (m) : 2,50' satırında 2,50 derinlik sütunudur.
        if re.search(r"\d{6,}", satir):
            continue
        # Sayının ardından ad soyadı gibi başka bir hücre geliyorsa sütunlar karışıktır.
        sonra = y[m.end():]
        if re.search(r"[a-z]{3,}", sonra):
            continue
        deger = sayi(m.group(1))
        if deger is None:
            continue
        sup, neden = yass_denetle(deger, kuyu)
        if sup:
            continue
        return deger, False, "Yeraltı suyu etiketi."
    return None, False, ""


def _koord(ust: str) -> tuple[float | None, float | None]:
    y = yumusat(ust)
    x = None
    mx = re.search(r"\bx\s*[:=]?\s*(\d{6,8})\b", y)
    if mx:
        x = sayi(mx.group(1))
    yy = None
    my = re.search(r"(?:koordinat\s*)?y\s*[:=]?\s*(\d{6,8})\b", y)
    if my:
        yy = sayi(my.group(1))
    return yy, x


def baslik_oku(metin: str) -> dict:
    ust = _ust_metin(metin)
    der = _baslik_derinlik(ust)
    yass, yass_sup, yass_neden = _baslik_yass(ust, der)
    koord_y, koord_x = _koord(ust)
    return {
        "sondaj": _sondaj_no(ust) or _sondaj_no(metin[:400]),
        "derinlik_m": der,
        "yass_m": yass,
        "yass_sup": yass_sup,
        "yass_neden": yass_neden,
        "koord_y": koord_y,
        "koord_x": koord_x,
    }


def _ondalik(token: str) -> float | None:
    token = token.strip()
    if re.fullmatch(r"\d+[.,]\d+", token):
        deger = sayi(token)
        if deger is not None and 0.3 <= deger <= 80:
            return deger
        return None
    if re.fullmatch(r"\d{3,4}", token):
        n = int(token)
        if 100 <= n <= 4000 and n % 50 == 0:
            metre = n / 100.0
            if 0.5 <= metre <= 40:
                return metre
    return None


def _govde(metin: str) -> str:
    parca = []
    for satir in (metin or "").splitlines():
        if _LEJANT.search(satir):
            break
        parca.append(satir)
    return "\n".join(parca)


def satir_spt(metin: str) -> dict | None:
    """Tek satır. Ret ise N yoktur."""
    if not _SPT.search(metin or ""):
        return None
    spt = _SPT.search(metin)
    assert spt is not None
    once, sonra = metin[: spt.start()], metin[spt.end() :]
    derinlik = None
    for token in re.findall(r"\d+[.,]\d+|\d{3,4}", once):
        deger = _ondalik(token)
        if deger is not None:
            derinlik = deger
    ek = re.search(r"(\d+)$", spt.group(0))
    tire = re.match(r"\s*[-–]\s*(\d+)", sonra)
    if ek:
        numune = f"SPT-{ek.group(1)}"
    elif tire:
        numune = f"SPT-{tire.group(1)}"
        sonra = sonra[tire.end():]
    else:
        numune = "SPT"
    # 5, OCR'de sık S olur. Yalnız darbe bölgesinde.
    darbeler = re.sub(r"(?<=\d)\s*[Ss]\s*(?=\d)", " 5 ", sonra)
    darbeler = re.sub(r"(?<=\d)\s*[Ss](?=\d)", " 5", darbeler)
    ret = re.search(r"\b(\d{2,3})\s*/\s*(\d+(?:[.,]\d+)?)\b", darbeler)
    harf = _RET_HARF.search(darbeler)
    if ret and (int(ret.group(1)) >= 40 or harf):
        darbe = int(ret.group(1))
        cm = sayi(ret.group(2))
        onceki = [int(x) for x in re.findall(r"\d+", darbeler[: ret.start()]) if 0 <= int(x) <= 80]
        return {
            "derinlik_m": derinlik,
            "numune": numune,
            "ret": True,
            "ret_darbe": darbe,
            "ret_cm": cm,
            "n15_1": onceki[0] if onceki else None,
            "tanim": _tanim(sonra),
            "ham": " ".join(metin.split()),
        }
    sayilar = [int(x) for x in re.findall(r"\d+", re.sub(r"\d+\s*/\s*\d+", " ", darbeler)) if 0 <= int(x) <= 80]
    if len(sayilar) < 3:
        return None
    n15 = [None, None, None]
    n = None
    eksik = ""
    if len(sayilar) >= 4 and abs((sayilar[1] + sayilar[2]) - sayilar[3]) <= 1:
        n15 = sayilar[:3]
        n = sayilar[3]
    elif len(sayilar) >= 3:
        n15 = sayilar[:3]
        n = n15[1] + n15[2]
        eksik = "N, 2. ve 3. darbenin toplamı."
    return {
        "derinlik_m": derinlik,
        "numune": numune,
        "ret": False,
        "n15": n15,
        "n": n,
        "eksik": eksik,
        "tanim": _tanim(sonra),
        "ham": " ".join(metin.split()),
    }


def _tanim(sonra: str) -> str:
    parca = re.sub(r"\d+[.,]?\d*", " ", sonra)
    parca = " ".join(parca.split())
    if len(parca) < 8 or not _ZEMIN.search(parca):
        return ""
    return parca[:160]


def _deger(alan, deger, sayfa, ham, guven, neden="", supheli=False) -> Deger:
    from verisonuc.katalog import BIRIM
    return Deger(alan, deger, BIRIM.get(alan, ""), sayfa, ham, guven, supheli, neden)


def _kayit_yap(satir: dict, sayfa: HamSayfa, sondaj: str | None, guven: float) -> list[Kayit]:
    if satir.get("derinlik_m") is None:
        return []
    ham = satir.get("ham") or ""
    degerler: dict[str, Deger] = {}
    if satir.get("ret"):
        degerler["ret"] = _deger("ret", "evet", sayfa.no, ham, guven, "İlerleme tamamlanmadan ret.")
        if satir.get("n15_1") is not None:
            degerler["n15_1"] = _deger("n15_1", satir["n15_1"], sayfa.no, ham, guven)
        if satir.get("ret_darbe") is not None:
            degerler["ret_darbe"] = _deger("ret_darbe", satir["ret_darbe"], sayfa.no, ham, guven)
        if satir.get("ret_cm") is not None:
            degerler["ret_cm"] = _deger("ret_cm", satir["ret_cm"], sayfa.no, ham, guven)
    else:
        n15 = satir.get("n15") or [None, None, None]
        for alan, deger in zip(("n15_1", "n15_2", "n15_3"), n15):
            if deger is None:
                continue
            degerler[alan] = _deger(alan, deger, sayfa.no, ham, guven, satir.get("eksik") or "")
        if satir.get("n") is not None:
            degerler["n"] = _deger("n", satir["n"], sayfa.no, ham, guven, satir.get("eksik") or "")
    if not degerler:
        return []
    cikti = [Kayit("spt", sondaj, satir["derinlik_m"], None, satir.get("numune"), sayfa.no, degerler, sayfa.kaynak)]
    if satir.get("tanim"):
        tanim = {"tanim": _deger("tanim", satir["tanim"], sayfa.no, satir["tanim"], guven)}
        us = USCS_RE.search(satir["tanim"].upper())
        if us:
            tanim["uscs"] = _deger("uscs", us.group(1).upper(), sayfa.no, us.group(0), guven)
        cikti.append(Kayit("zemin", sondaj, satir["derinlik_m"], None, satir.get("numune"), sayfa.no, tanim, sayfa.kaynak))
    return cikti


def logdan(sayfa: HamSayfa) -> list[Kayit]:
    if not log_mu(sayfa.metin) and sayfa.sinif != "sondaj_log":
        return []
    baslik = baslik_oku(sayfa.metin)
    sondaj = baslik.get("sondaj")
    guven = 78 if sayfa.kaynak == "ocr" else 96
    cikti: list[Kayit] = []
    if sondaj and (baslik.get("derinlik_m") is not None or baslik.get("yass_m") is not None or baslik.get("koord_y") or baslik.get("koord_x")):
        degerler = {}
        if baslik.get("derinlik_m") is not None:
            degerler["derinlik"] = Deger("derinlik", baslik["derinlik_m"], "m", sayfa.no, "", 92, neden="Sondaj logu başlığı veya kuyu sonu.")
        if baslik.get("yass_m") is not None:
            degerler["yass"] = Deger(
                "yass", baslik["yass_m"], "m", sayfa.no, "", 90 if not baslik.get("yass_sup") else 55,
                bool(baslik.get("yass_sup")), baslik.get("yass_neden") or "Yeraltı suyu etiketi.",
            )
        for alan, anahtar in (("koord_y", "koord_y"), ("koord_x", "koord_x")):
            if baslik.get(anahtar) is not None:
                degerler[alan] = Deger(alan, baslik[anahtar], "m", sayfa.no, "", 80, neden="Log başlığı koordinatı.")
        if degerler:
            cikti.append(Kayit("sondaj_liste", sondaj, baslik.get("derinlik_m"), None, None, sayfa.no, degerler, sayfa.kaynak))
    for satir in sayfa.metin.splitlines():
        if _LEJANT.search(satir) and "50/" not in satir:
            continue
        cozulen = satir_spt(satir)
        if not cozulen:
            continue
        cikti.extend(_kayit_yap(cozulen, sayfa, sondaj, guven))
    return _ret_sadelestir(cikti)


def _ret_sadelestir(kayitlar: list[Kayit]) -> list[Kayit]:
    """Aynı 50/x ret'i iki derinlikte duruyorsa sığ olan kalır.

    Tam sayfa OCR 1,50'yi 4,50 okuyabiliyor; şerit okuması 1,50'yi verir.
    """
    grup: dict[tuple, list[Kayit]] = {}
    diger = []
    for k in kayitlar:
        if k.deney != "spt" or "ret" not in k.degerler:
            diger.append(k)
            continue
        darbe = k.degerler.get("ret_darbe")
        cm = k.degerler.get("ret_cm")
        if darbe is None or cm is None or k.derinlik_m is None:
            diger.append(k)
            continue
        ana = (k.sondaj, darbe.deger, cm.deger)
        grup.setdefault(ana, []).append(k)
    for aday in grup.values():
        aday.sort(key=lambda k: k.derinlik_m or 0)
        diger.append(aday[0])
    return diger


def n60_ekle(kayitlar: list[Kayit], ayar: dict | None = None) -> None:
    """Ham N durur. N60 ve (N1)60 ayrı, türetilmiş sütunlardır. Ret için üretilmez."""
    ayar = ayar or spt_ayar()
    enerji = float(ayar["enerji_orani_yuzde"])
    cap = float(ayar["delgi_cap_mm"])
    cs = float(ayar["cs"])
    gamma = float(ayar["gamma_kN_m3"])
    ce = enerji / 60.0
    cb, cb_not = cb_cap(cap)
    yass: dict[str, float] = {}
    for k in kayitlar:
        if k.deney != "sondaj_liste" or not k.sondaj:
            continue
        d = k.degerler.get("yass")
        if d is None or d.supheli or isinstance(d.deger, str) or d.deger is None:
            continue
        yass[k.sondaj] = float(d.deger)
    for k in kayitlar:
        if k.deney != "spt" or k.derinlik_m is None or "ret" in k.degerler or "n60_tur" in k.degerler:
            continue
        n = k.degerler.get("n")
        if n is None or isinstance(n.deger, str) or n.deger is None or n.supheli:
            continue
        if not (0 <= float(n.deger) <= 100):
            continue
        cr, cr_not = cr_tij(None, float(k.derinlik_m))
        n60 = float(n.deger) * ce * cr * cs * cb
        k.degerler["n60_tur"] = Deger(
            "n60_tur", round(n60, 2), "darbe", k.sayfa, "", n.guven, False,
            f"Türetilmiş N60 = N·CE·CR·CS·CB. CE={ce:.2f} (enerji %{enerji:g}). {cr_not} {cb_not} CS={cs:.2f}. Ham N ayrıdır. TBDY 2018 Tablo 16B.1.",
        )
        su = yass.get(k.sondaj or "")
        if su is None:
            continue
        z = float(k.derinlik_m)
        sigma = gamma * z
        if z > su:
            sigma = gamma * su + (gamma - 9.81) * (z - su)
        if sigma <= 0:
            continue
        try:
            cn = cn_tbdy(sigma)
        except ValueError:
            continue
        k.degerler["n160_tur"] = Deger(
            "n160_tur", round(n60 * cn, 2), "darbe", k.sayfa, "", n.guven, False,
            f"Türetilmiş (N1)60 = N60·CN. CN={cn:.2f}. Ölçülen gerilme değildir. TBDY 2018 Denk. (16B.1).",
        )
