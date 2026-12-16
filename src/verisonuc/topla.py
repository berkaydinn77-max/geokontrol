"""Kuyu ve derinliğe göre deneyleri tek satırda toplar."""

from __future__ import annotations

from verisonuc.birimler import tr_sayi
from verisonuc.modeller import Kayit, Rapor

_ALAN = (
    ("n15_1", "0–15"), ("n15_2", "15–30"), ("n15_3", "30–45"), ("n", "N"),
    ("ret", "Ret"), ("ret_darbe", "Ret darbe"), ("ret_cm", "Ret cm"),
    ("n_esdeger", "Eşdeğer N"), ("n60_tur", "N60 türetilmiş"), ("n160_tur", "(N1)60 türetilmiş"),
    ("w", "w %"), ("cakil", "Çakıl %"), ("kum", "Kum %"), ("ince", "İnce %"),
    ("ll", "LL"), ("pl", "PL"), ("pi", "PI"), ("uscs", "USCS"),
    ("gamma_n", "γn"), ("qu", "qu"), ("cu", "cu"), ("c", "c"), ("phi", "φ"),
    ("plimit", "Limit basınç"), ("emodul", "Em"), ("ucs", "UCS"), ("is50", "Is(50)"),
    ("rqd", "RQD"), ("tanim", "Tanım"),
)


def _anahtar(k: Kayit) -> tuple:
    z = None if k.derinlik_m is None else round(k.derinlik_m * 2) / 2
    return (k.sondaj or "", z)


def tum_sonuclar(rapor: Rapor) -> tuple[list[str], list[list]]:
    baslik = ["Sondaj no", "Derinlik (m)", "Numune"] + [ad for _a, ad in _ALAN] + ["Sayfalar", "Şüpheli"]
    kova: dict[tuple, dict] = {}
    for k in rapor.kayitlar:
        if k.deney == "sondaj_liste":
            continue
        ana = _anahtar(k)
        if ana[1] is None:
            continue
        satir = kova.setdefault(ana, {
            "sondaj": k.sondaj or "",
            "derinlik": k.derinlik_yazi(),
            "numune": k.numune or "",
            "hucre": {},
            "sayfa": set(),
            "supheli": False,
            "z": k.derinlik_m if k.derinlik_m is not None else 1e9,
        })
        if k.numune and not satir["numune"]:
            satir["numune"] = k.numune
        for alan, ad in _ALAN:
            d = k.degerler.get(alan)
            if d is None:
                continue
            yazi = d.gorunen()
            once = satir["hucre"].get(ad)
            satir["hucre"][ad] = yazi if not once or once == yazi else f"{once}; {yazi}"
            satir["sayfa"].add(str(k.sayfa))
            if d.supheli or d.guven < 70:
                satir["supheli"] = True
    sirali = sorted(kova, key=lambda a: (a[0], kova[a]["z"]))
    satirlar = []
    for ana in sirali:
        s = kova[ana]
        if not s["hucre"]:
            continue
        satirlar.append(
            [s["sondaj"], s["derinlik"], s["numune"]]
            + [s["hucre"].get(ad, "") for _alan, ad in _ALAN]
            + [", ".join(sorted(s["sayfa"], key=lambda x: int(x) if str(x).isdigit() else 0)), "evet" if s["supheli"] else ""]
        )
    return baslik, satirlar


def sondaj_ozeti(rapor: Rapor) -> tuple[list[str], list[list]]:
    baslik = [
        "Sondaj", "Derinlik (m)", "YASS (m)", "Kot (m)",
        "SPT", "N min", "N max", "Ret", "Su muhtevası", "Elek", "Atterberg",
        "Dayanım", "Kaya", "Presiyometre", "Sondaj adı eksik",
    ]
    kimlik: dict[str, dict] = {}
    for k in rapor.kayitlar:
        if k.deney != "sondaj_liste" or not k.sondaj:
            continue
        bilgi = kimlik.setdefault(k.sondaj, {})
        d = k.degerler.get("derinlik")
        if d is not None and not isinstance(d.deger, str) and d.deger is not None and not d.supheli:
            bilgi["derinlik"] = float(d.deger)
        y = k.degerler.get("yass")
        if y is not None and not y.supheli and not isinstance(y.deger, str):
            bilgi["yass"] = y.gorunen()
        kot = k.degerler.get("kot")
        if kot is not None and not isinstance(kot.deger, str):
            bilgi["kot"] = kot.gorunen()
    adlar = list(dict.fromkeys([k.sondaj for k in rapor.kayitlar if k.sondaj] + list(kimlik)))
    satirlar = []
    for ad in adlar:
        if not ad:
            continue
        ilgili = [k for k in rapor.kayitlar if k.sondaj == ad]
        nler = []
        for k in ilgili:
            if k.deney != "spt" or "ret" in k.degerler:
                continue
            d = k.degerler.get("n")
            if d is None or isinstance(d.deger, str) or d.deger is None or d.supheli:
                continue
            if 0 <= float(d.deger) <= 100:
                nler.append(float(d.deger))

        def say(kodlar):
            return sum(1 for k in ilgili if k.deney in kodlar)

        bilgi = kimlik.get(ad, {})
        satirlar.append([
            ad,
            tr_sayi(bilgi.get("derinlik")) if bilgi.get("derinlik") is not None else "",
            bilgi.get("yass", ""),
            bilgi.get("kot", ""),
            say({"spt"}),
            tr_sayi(min(nler)) if nler else "",
            tr_sayi(max(nler)) if nler else "",
            sum(1 for k in ilgili if k.deney == "spt" and "ret" in k.degerler),
            say({"su"}), say({"elek"}), say({"atterberg"}),
            say({"serbest", "uc_eksenli", "kesme"}),
            say({"kaya"}), say({"presiyometre"}), "",
        ])
    eksik = [k for k in rapor.kayitlar if k.deney == "spt" and not k.sondaj]
    if eksik:
        satirlar.append(["", "", "", "", len(eksik), "", "", "", "", "", "", "", "", "", "evet"])
    return baslik, satirlar
