"""Rapor özeti. İlk ekran ve Excel'in ilk sayfası.

Cümleler yalnız okunan sayılardan kurulur. Olmayan deney 'yok' diye durur.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field

from verisonuc.birimler import tr_sayi, yumusat
from verisonuc.katalog import ARALIK, USCS_RE
from verisonuc.modeller import Kayit, Rapor


@dataclass
class OzetSatir:
    kod: str
    ad: str
    grup: str
    sayi: int
    sondajlar: str
    derinlik: str
    aralik: str
    supheli: int
    sayfalar: list[int] = field(default_factory=list)
    hedef: str = "deney"
    deney_adi: str = ""


@dataclass
class RaporOzeti:
    proje: str
    firma: str
    tarih: str
    sondaj_sayisi: int
    toplam_metre: float | None
    kuyular: list[list[str]]
    yass: str
    satirlar: list[OzetSatir]
    cumleler: list[tuple[str, list[int]]]
    matris_baslik: list[str]
    matris: list[list[str]]


def _sayi(k: Kayit, alan: str) -> float | None:
    d = k.degerler.get(alan)
    if d is None or d.supheli or isinstance(d.deger, str) or d.deger is None:
        return None
    deger = float(d.deger)
    ar = ARALIK.get(alan)
    if ar and (deger < ar[0] or deger > ar[1]):
        return None
    return deger


def _yontem(k: Kayit) -> str:
    d = k.degerler.get("yontem")
    return yumusat(str(d.deger)) if d and d.deger is not None else ""


def _derinlik(kayitlar: list[Kayit]) -> str:
    uclar = []
    for k in kayitlar:
        if k.derinlik_m is not None and 0 <= k.derinlik_m <= 80:
            uclar.append(k.derinlik_m)
        if k.derinlik_bit_m is not None and 0 <= k.derinlik_bit_m <= 80:
            uclar.append(k.derinlik_bit_m)
    if not uclar:
        return ""
    return f"{tr_sayi(min(uclar))}–{tr_sayi(max(uclar))} m"


def _aralik(kayitlar: list[Kayit], alan: str, birim: str) -> str:
    degerler = [v for v in (_sayi(k, alan) for k in kayitlar) if v is not None]
    yazilar = [
        str(k.degerler[alan].deger) for k in kayitlar
        if k.degerler.get(alan) and isinstance(k.degerler[alan].deger, str)
    ]
    if not degerler:
        for k in kayitlar:
            g = k.degerler.get("grafik")
            if g is not None and isinstance(g.deger, str) and g.deger:
                return str(g.deger)
    if not degerler and yazilar:
        return yazilar[0]
    if not degerler:
        return ""
    degerler.sort()
    metin = f"{tr_sayi(degerler[0])} – {tr_sayi(statistics.median(degerler))} – {tr_sayi(degerler[-1])}"
    return f"{metin} {birim}".strip()


def _satir(kod, ad, grup, kayitlar, alan, birim, hedef, deney_adi) -> OzetSatir:
    sondaj = []
    for k in kayitlar:
        if k.sondaj and k.sondaj not in sondaj:
            sondaj.append(k.sondaj)
    return OzetSatir(
        kod, ad, grup, len(kayitlar), ", ".join(sondaj[:8]),
        _derinlik(kayitlar), _aralik(kayitlar, alan, birim),
        sum(1 for k in kayitlar if k.supheli),
        sorted({k.sayfa for k in kayitlar}), hedef, deney_adi or ad,
    )


def _jeo(k: Kayit, *parca: str) -> bool:
    """Yöntem adı tutuyorsa grafik sayfası da sayılır. Sayı yoksa aralık metni grafiği yazar."""
    if k.deney != "jeofizik":
        return False
    y = _yontem(k)
    return any(p in y for p in parca)


def satirlar_kur(rapor: Rapor) -> list[OzetSatir]:
    def sec(fn):
        return [k for k in rapor.kayitlar if fn(k)]

    tanim = [
        ("spt", "SPT", "Saha", lambda k: k.deney == "spt", "n", "darbe", "deney", "SPT"),
        ("presiyometre", "Presiyometre", "Saha", lambda k: k.deney == "presiyometre", "emodul", "kPa", "deney", "Presiyometre"),
        ("cpt", "CPT", "Saha", lambda k: k.deney == "cpt", "qc", "MPa", "deney", "CPT"),
        ("permeabilite", "Permeabilite", "Saha", lambda k: k.deney == "permeabilite", "k", "cm/s", "deney", "Permeabilite"),
        ("karot", "Karot / RQD", "Saha", lambda k: k.deney == "kaya" and any(a in k.degerler for a in ("rqd", "tcr")), "rqd", "%", "deney", "Kaya"),
        ("masw", "MASW", "Jeofizik", lambda k: _jeo(k, "masw"), "vs", "m/s", "jeofizik", "Jeofizik"),
        ("kirilma", "Sismik kırılma", "Jeofizik", lambda k: _jeo(k, "kiril"), "vp", "m/s", "jeofizik", "Jeofizik"),
        ("remi", "ReMi", "Jeofizik", lambda k: _jeo(k, "remi"), "vs", "m/s", "jeofizik", "Jeofizik"),
        ("spac", "SPAC", "Jeofizik", lambda k: _jeo(k, "spac"), "vs", "m/s", "jeofizik", "Jeofizik"),
        ("ozdirenc", "Özdirenç", "Jeofizik", lambda k: k.deney == "jeofizik" and "ozdirenc" in k.degerler, "ozdirenc", "ohm.m", "jeofizik", "Jeofizik"),
        ("mikrotremor", "Mikrotremor", "Jeofizik", lambda k: k.deney == "jeofizik" and any(a in k.degerler for a in ("f0", "t0", "hv")), "f0", "Hz", "jeofizik", "Jeofizik"),
        ("vs30", "Vs30", "Jeofizik", lambda k: k.deney == "jeofizik" and "vs30" in k.degerler, "vs30", "m/s", "jeofizik", "Jeofizik"),
        ("su", "Su muhtevası", "Laboratuvar", lambda k: k.deney == "su", "w", "%", "deney", "Su muhtevası"),
        ("elek", "Elek / hidrometre", "Laboratuvar", lambda k: k.deney in {"elek", "hidrometre"}, "ince", "%", "deney", "Elek analizi"),
        ("atterberg", "Atterberg", "Laboratuvar", lambda k: k.deney == "atterberg", "ll", "%", "deney", "Atterberg"),
        ("birim", "Birim hacim ağırlık", "Laboratuvar", lambda k: k.deney == "birim_hacim", "gamma_n", "kN/m³", "deney", "Birim hacim ağırlık"),
        ("gs", "Özgül ağırlık", "Laboratuvar", lambda k: k.deney == "ozgul", "gs", "", "deney", "Özgül ağırlık"),
        ("kesme", "Kesme kutusu", "Laboratuvar", lambda k: k.deney == "kesme", "c", "kPa", "deney", "Kesme kutusu"),
        ("serbest", "Serbest basınç", "Laboratuvar", lambda k: k.deney == "serbest", "qu", "kPa", "deney", "Serbest basınç"),
        ("uu", "Üç eksenli UU", "Laboratuvar", lambda k: k.deney == "uc_eksenli" and k.degerler.get("deney_turu") and "uu" in yumusat(str(k.degerler["deney_turu"].deger)), "cu", "kPa", "deney", "Üç eksenli"),
        ("cu", "Üç eksenli CU", "Laboratuvar", lambda k: k.deney == "uc_eksenli" and k.degerler.get("deney_turu") and "cu" in yumusat(str(k.degerler["deney_turu"].deger)), "c", "kPa", "deney", "Üç eksenli"),
        ("kons", "Konsolidasyon", "Laboratuvar", lambda k: k.deney == "konsolidasyon", "cc", "", "deney", "Konsolidasyon"),
        ("sisme", "Şişme", "Laboratuvar", lambda k: k.deney == "sisme", "sisme_basinc", "kPa", "deney", "Şişme"),
        ("is50", "Nokta yükleme", "Laboratuvar", lambda k: k.deney == "kaya" and "is50" in k.degerler, "is50", "MPa", "deney", "Kaya"),
        ("ucs", "Kaya tek eksenli", "Laboratuvar", lambda k: k.deney == "kaya" and "ucs" in k.degerler, "ucs", "MPa", "deney", "Kaya"),
        ("kimyasal", "Kimyasal", "Laboratuvar", lambda k: k.deney == "kimyasal", "ph", "", "deney", "Kimyasal"),
        ("grafik", "Jeofizik grafik", "Jeofizik", lambda k: k.deney == "jeofizik" and "grafik" in k.degerler, "grafik", "", "jeofizik", "Jeofizik"),
    ]
    return [_satir(kod, ad, grup, sec(fn), alan, birim, hedef, deney) for kod, ad, grup, fn, alan, birim, hedef, deney in tanim]


def _meta(rapor: Rapor) -> tuple[str, str, str]:
    metin = "\n".join((s.metin or "")[:700] for s in rapor.sayfalar[:6])
    proje = str(rapor.proje.get("ad") or "")
    firma = str(rapor.proje.get("firma") or "")
    tarih = str(rapor.proje.get("tarih") or "")
    if not proje:
        m = re.search(r"proje(?:\s*ad[ıi])?\s*[:：]\s*(.+)", metin, re.IGNORECASE)
        if m:
            proje = " ".join(m.group(1).split())[:140]
    if not firma:
        m = re.search(r"(?:firma|laboratuvar)\s*[:：]\s*(.+)", metin, re.IGNORECASE)
        if m:
            firma = " ".join(m.group(1).split())[:100]
    if not tarih:
        m = re.search(r"\b(\d{1,2}[./]\d{1,2}[./]\d{4})\b", metin)
        if m:
            tarih = m.group(1)
    return proje, firma, tarih


def _kuyular(rapor: Rapor):
    bilgi: dict[str, dict] = {}
    sayfalar = []
    for ad in rapor.sondajlar():
        if ad and not str(ad).upper().startswith("NO-"):
            bilgi.setdefault(ad, {"derinlik": None, "yass": "", "sayfa": ""})
    for k in rapor.kayitlar:
        if k.deney != "sondaj_liste" or not k.sondaj or str(k.sondaj).upper().startswith("NO-"):
            continue
        satir = bilgi.setdefault(k.sondaj, {"derinlik": None, "yass": "", "sayfa": k.sayfa})
        sayfalar.append(k.sayfa)
        d = k.degerler.get("derinlik")
        if d is not None and not d.supheli and not isinstance(d.deger, str) and d.deger is not None:
            satir["derinlik"] = float(d.deger)
        y = k.degerler.get("yass")
        if y is not None and not y.supheli and not isinstance(y.deger, str):
            satir["yass"] = y.gorunen()
    satirlar = []
    toplam = 0.0
    var = False
    yass_sayi = []
    for ad, s in bilgi.items():
        if s["derinlik"] is not None:
            toplam += s["derinlik"]
            var = True
        if s["yass"]:
            try:
                yass_sayi.append(float(str(s["yass"]).replace(",", ".")))
            except ValueError:
                pass
        satirlar.append([ad, tr_sayi(s["derinlik"]) if s["derinlik"] is not None else "", s["yass"], str(s["sayfa"] or "")])
    if yass_sayi:
        yass = f"{tr_sayi(min(yass_sayi))}–{tr_sayi(max(yass_sayi))} m"
    else:
        yass = ""
    return satirlar, (toplam if var else None), yass, sorted(set(sayfalar))


def _cumleler(rapor, kuyular, toplam, yass, kuyu_sayfa, satirlar) -> list[tuple[str, list[int]]]:
    cumle = []
    if kuyular and kuyu_sayfa:
        der = []
        for _ad, d, _y, _s in kuyular:
            if d:
                try:
                    der.append(float(str(d).replace(",", ".")))
                except ValueError:
                    pass
        metin = f"{len(kuyular)} sondaj okundu"
        if toplam is not None:
            metin += f". Toplam sondaj boyu {tr_sayi(toplam)} m"
        if der:
            metin += f". Kuyu derinlikleri {tr_sayi(min(der))}–{tr_sayi(max(der))} m"
        cumle.append((metin + ".", kuyu_sayfa))
    if yass and kuyu_sayfa:
        cumle.append((f"YASS {yass}.", kuyu_sayfa))
    uscs: dict[str, list[int]] = {}
    for k in rapor.kayitlar:
        d = k.degerler.get("uscs")
        if d and isinstance(d.deger, str) and USCS_RE.fullmatch(d.deger.strip()):
            uscs.setdefault(d.deger.upper(), []).append(k.sayfa)
    if uscs:
        kod = max(uscs, key=lambda a: len(uscs[a]))
        cumle.append((f"Zemin tanımlarında en sık {kod} geçiyor ({len(uscs[kod])} kayıt).", sorted(set(uscs[kod]))))
    nler = [(k, _sayi(k, "n")) for k in rapor.kayitlar if k.deney == "spt" and "ret" not in k.degerler]
    nler = [(k, n) for k, n in nler if n is not None]
    ret = [k for k in rapor.kayitlar if k.deney == "spt" and "ret" in k.degerler]
    if nler:
        degerler = [n for _k, n in nler]
        sayfa = sorted({k.sayfa for k, _n in nler} | {k.sayfa for k in ret})
        metin = f"SPT N {tr_sayi(min(degerler))}–{tr_sayi(max(degerler))} (ölçülen; ret hariç)."
        if ret:
            metin += f" Ret {len(ret)} adet. Ret için N yazılmadı."
        cumle.append((metin, sayfa))
    vs = next((s for s in satirlar if s.kod == "vs30" and s.sayi), None)
    if vs and len(cumle) < 6:
        cumle.append((f"Raporda yazılı Vs30: {vs.aralik}. Yeniden hesaplanmadı.", vs.sayfalar))
    grafik = next((s for s in satirlar if s.kod == "grafik" and s.sayi), None)
    if grafik and len(cumle) < 6:
        cumle.append((
            f"Jeofizik eğrisi {grafik.sayi} sayfada var; tablo yoksa sayısallaştırılmadı.",
            grafik.sayfalar,
        ))
    return [c for c in cumle if c[1]][:6]


_MATRIS = (
    ("SPT", lambda k: k.deney == "spt"),
    ("w", lambda k: k.deney == "su"),
    ("Elek", lambda k: k.deney in {"elek", "hidrometre"}),
    ("LL", lambda k: k.deney == "atterberg"),
    ("Pres.", lambda k: k.deney == "presiyometre"),
    ("Kaya", lambda k: k.deney == "kaya"),
    ("Jeofizik", lambda k: k.deney == "jeofizik" and "grafik" not in k.degerler),
)


def _matris(rapor: Rapor):
    baslik = ["Sondaj"] + [ad for ad, _fn in _MATRIS]
    satirlar = []
    for ad in rapor.sondajlar():
        hucre = [ad]
        for _ad, fn in _MATRIS:
            ilgili = [k for k in rapor.kayitlar if k.sondaj == ad and fn(k)]
            hucre.append(_derinlik(ilgili) or ("var" if ilgili else "—"))
        satirlar.append(hucre)
    return baslik, satirlar


def rapor_ozeti(rapor: Rapor) -> RaporOzeti:
    proje, firma, tarih = _meta(rapor)
    kuyular, toplam, yass, sayfa = _kuyular(rapor)
    satir = satirlar_kur(rapor)
    baslik, matris = _matris(rapor)
    return RaporOzeti(proje, firma, tarih, len(kuyular), toplam, kuyular, yass, satir, _cumleler(rapor, kuyular, toplam, yass, sayfa, satir), baslik, matris)


def metin_yaz(ozet: RaporOzeti) -> str:
    satirlar = []
    if ozet.proje:
        satirlar.append(f"Proje: {ozet.proje}")
    if ozet.firma:
        satirlar.append(f"Firma: {ozet.firma}")
    if ozet.tarih:
        satirlar.append(f"Tarih: {ozet.tarih}")
    if ozet.toplam_metre is not None:
        satirlar.append(f"Sondaj: {ozet.sondaj_sayisi} kuyu, toplam {tr_sayi(ozet.toplam_metre)} m")
    else:
        satirlar.append(f"Sondaj: {ozet.sondaj_sayisi} kuyu")
    if ozet.yass:
        satirlar.append(f"YASS: {ozet.yass}")
    satirlar.append("")
    for cumle, sayfa in ozet.cumleler:
        ek = " (s. " + ", ".join(str(s) for s in sayfa[:8]) + ")"
        satirlar.append(cumle + ek)
    satirlar.append("")
    satirlar.append("Aşağıdaki satıra tıklayınca ilgili tablo açılır. 'yok' olan deney raporda görülmedi.")
    return "\n".join(satirlar)
