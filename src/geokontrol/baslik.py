"""Rapor başlık ağacı.

Sıra: PDF yer imi, yoksa içindekiler sayfası, yoksa numaralı satır sezgisi.
Harfli alt maddeler (a), b)) yer iminde yoksa metinden eklenir.
İçindekilerdeki sayfa numarası yer imiyle karşılaştırılır.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_NUMARA = re.compile(r"^\s*(?P<num>\d+(?:\.\d+)*)\.?\s+(?P<ad>.+?)\s*$")
_HARF = re.compile(r"^\s*(?P<harf>[A-Za-z])\)\s*(?P<ad>.*?)\s*$")
_SADECE_NUM = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s*$")
_SADECE_HARF = re.compile(r"^\s*([A-Za-z])\)\s*$")
_SAYFA_SON = re.compile(r"(?:\.{2,}|…{1,}|\s{2,})\s*(\d{1,4})\s*$")
_ICINDEKILER = re.compile(r"i[cç]indekiler", re.I)


def norm_tr(metin: str) -> str:
    """İ/ı farkını tek i'ye indirir. Python'un İ.lower() birleşik nokta üretir."""
    tab = str.maketrans({
        "İ": "i", "I": "i", "ı": "i", "Ş": "s", "ş": "s",
        "Ğ": "g", "ğ": "g", "Ü": "u", "ü": "u", "Ö": "o", "ö": "o",
        "Ç": "c", "ç": "c",
    })
    return metin.translate(tab).lower()


@dataclass
class Baslik:
    kimlik: str
    duzey: int
    numara: str
    ad: str
    sayfa: int
    sayfa_bit: int = 0
    kaynak: str = ""
    moduller: list[str] = field(default_factory=list)
    bakanlik: str = ""
    cocuklar: list["Baslik"] = field(default_factory=list)
    kalemler: list = field(default_factory=list)
    metin: str = ""
    bos: bool = False

    @property
    def tam_ad(self) -> str:
        if self.numara:
            return f"{self.numara} {self.ad}".strip()
        return self.ad


@dataclass
class BaslikAgaci:
    kokler: list[Baslik]
    kaynak: str
    sayfa_sayisi: int
    eksik: Baslik
    disari: Baslik
    uyarilar: list[str] = field(default_factory=list)


@dataclass
class _Ham:
    duzey: int
    numara: str
    ad: str
    sayfa: int
    kaynak: str


def _temiz_ad(ad: str) -> tuple[str, int | None]:
    ad = " ".join(ad.replace("\u00a0", " ").split())
    ad = ad.strip(" .\t")
    es = _SAYFA_SON.search(ad)
    sayfa = None
    if es and (".." in ad or "…" in ad or "  " in ad):
        sayfa = int(es.group(1))
        ad = ad[: es.start()].strip(" .\t")
    return ad, sayfa


def _ayir(satir: str) -> tuple[str, str, bool] | None:
    """(numara, ad, harf_mi) veya None."""
    satir = satir.strip()
    if not satir or len(satir) > 180:
        return None
    if set(satir) <= set(".·… \t"):
        return None
    m = _HARF.match(satir)
    if m and m.group("ad"):
        ad, _sayfa = _temiz_ad(m.group("ad"))
        if ad:
            return m.group("harf").lower() + ")", ad, True
    m = _NUMARA.match(satir)
    if m:
        ad, _sayfa = _temiz_ad(m.group("ad"))
        if ad and not ad.isdigit():
            return m.group("num"), ad, False
    return None


def _duzey(numara: str, harf: bool, ust_sayi: int) -> int:
    if harf:
        return ust_sayi + 1
    return numara.count(".") + 1


def toc_satirlari(metin: str) -> list[_Ham]:
    """İçindekiler metninden düz başlık listesi. Sayfa, satır sonundaki numaradır."""
    ham: list[_Ham] = []
    bekleyen: tuple[str, bool] | None = None
    ust_sayi = 1
    for satir in metin.splitlines():
        s = satir.strip()
        if not s:
            continue
        if _SADECE_NUM.match(s):
            bekleyen = (_SADECE_NUM.match(s).group(1), False)
            continue
        if _SADECE_HARF.match(s):
            bekleyen = (_SADECE_HARF.match(s).group(1).lower() + ")", True)
            continue
        ayr = _ayir(s)
        sayfa = None
        if ayr is None and bekleyen is not None:
            ad, sayfa = _temiz_ad(s)
            if not ad or len(ad) < 3:
                continue
            numara, harf = bekleyen
            bekleyen = None
        elif ayr is not None:
            numara, ad, harf = ayr
            _ad2, sayfa = _temiz_ad(s)
            bekleyen = None
        else:
            continue
        if sayfa is None:
            es = _SAYFA_SON.search(s)
            if es:
                sayfa = int(es.group(1))
        if sayfa is None:
            continue
        duzey = _duzey(numara, harf, ust_sayi)
        if not harf:
            ust_sayi = numara.count(".") + 1
        ham.append(_Ham(duzey, numara, ad, sayfa, "toc"))
    return ham


def _agac_kur(hamlar: list[_Ham], sayfa_sayisi: int, kaynak: str) -> list[Baslik]:
    kokler: list[Baslik] = []
    yigin: list[Baslik] = []
    for i, h in enumerate(hamlar, start=1):
        dugum = Baslik(
            kimlik=f"b{i}",
            duzey=h.duzey,
            numara=h.numara,
            ad=h.ad,
            sayfa=max(1, h.sayfa),
            kaynak=h.kaynak or kaynak,
        )
        while yigin and yigin[-1].duzey >= dugum.duzey:
            yigin.pop()
        if yigin:
            yigin[-1].cocuklar.append(dugum)
        else:
            kokler.append(dugum)
        yigin.append(dugum)
    duz = duz_liste_kok(kokler)
    for i, n in enumerate(duz):
        if i + 1 < len(duz):
            n.sayfa_bit = max(n.sayfa, duz[i + 1].sayfa)
        else:
            n.sayfa_bit = max(n.sayfa, sayfa_sayisi)
    return kokler


def duz_liste_kok(kokler: list[Baslik]) -> list[Baslik]:
    out: list[Baslik] = []

    def gez(ns: list[Baslik]) -> None:
        for n in ns:
            out.append(n)
            gez(n.cocuklar)

    gez(kokler)
    return out


def duz_liste(agac: BaslikAgaci) -> list[Baslik]:
    return duz_liste_kok(agac.kokler) + [agac.eksik, agac.disari]


def _anahtar(n: _Ham | Baslik) -> str:
    return norm_tr(f"{n.numara} {n.ad}")


def _yer_imleri(doc) -> list[_Ham]:
    ham: list[_Ham] = []
    ust_sayi = 1
    for _seviye, baslik, sayfa in doc.get_toc() or []:
        ayr = _ayir(baslik)
        if ayr is None:
            continue
        numara, ad, harf = ayr
        duzey = _duzey(numara, harf, ust_sayi)
        if not harf:
            ust_sayi = numara.count(".") + 1
        ham.append(_Ham(duzey, numara, ad, int(sayfa or 1), "yerimi"))
    return ham


def _toc_metni(doc) -> str:
    parca = []
    son = min(6, doc.page_count)
    for i in range(son):
        parca.append(doc[i].get_text("text") or "")
    return "\n".join(parca)


def _govde_harfleri(doc) -> list[_Ham]:
    """Yalnız hesap başlığı olan harfli maddeler. Şekil altı ve kuyu etiketi alınmaz."""
    from geokontrol.baslik_esle import modulleri_bul

    bulunan: list[_Ham] = []
    for i in range(doc.page_count):
        for satir in (doc[i].get_text("text") or "").splitlines():
            s = satir.strip()
            if not _HARF.match(s):
                continue
            if len(s) > 140 or "...." in s or "…" in s:
                continue
            ayr = _ayir(s)
            if not ayr or not ayr[2]:
                continue
            numara, ad, _harf = ayr
            if len(ad) < 8 or ad[0].isdigit() or ad.lower().startswith("0"):
                continue
            if any(k in norm_tr(ad) for k in ("gorunum", "deformasyon deger", "yukleri altinda", "mesh")):
                continue
            if not modulleri_bul(numara + " " + ad):
                continue
            bulunan.append(_Ham(0, numara, ad, i + 1, "metin"))
    return bulunan


def _govde_numarali(doc) -> list[_Ham]:
    bulunan: list[_Ham] = []
    ust_sayi = 1
    for i in range(doc.page_count):
        for satir in (doc[i].get_text("text") or "").splitlines():
            s = satir.strip()
            if len(s) > 120 or "...." in s:
                continue
            ayr = _ayir(s)
            if not ayr or ayr[2]:
                continue
            numara, ad, harf = ayr
            if len(ad) < 3:
                continue
            duzey = _duzey(numara, harf, ust_sayi)
            ust_sayi = numara.count(".") + 1
            bulunan.append(_Ham(duzey, numara, ad, i + 1, "sezgi"))
    # Aynı başlık art arda sayfalarda yinelenmesin.
    tek: list[_Ham] = []
    gorulen: set[str] = set()
    for h in bulunan:
        k = _anahtar(h)
        if k in gorulen:
            continue
        gorulen.add(k)
        tek.append(h)
    return tek


def _harf_ekle(ana: list[_Ham], harfler: list[_Ham]) -> list[_Ham]:
    var = {_anahtar(h) for h in ana}
    ust_sayi = 1
    for h in ana:
        if not h.numara.endswith(")"):
            ust_sayi = h.numara.count(".") + 1
    ek = []
    for h in harfler:
        if _anahtar(h) in var:
            continue
        # Aynı harf ve yakın sayfa varsa atla.
        if any(x.numara == h.numara and abs(x.sayfa - h.sayfa) <= 1 and norm_tr(x.ad)[:24] == norm_tr(h.ad)[:24] for x in ana):
            continue
        h.duzey = ust_sayi + 1
        # Derinliği, kendinden önceki numaralı başlığa göre kur.
        once = [a for a in ana if a.sayfa <= h.sayfa and not a.numara.endswith(")")]
        if once:
            h.duzey = once[-1].numara.count(".") + 2
        ek.append(h)
        var.add(_anahtar(h))
    birlesik = ana + ek
    birlesik.sort(key=lambda h: (h.sayfa, 1 if h.numara.endswith(")") else 0, h.duzey))
    return birlesik


def _capraz(yer: list[_Ham], toc: list[_Ham]) -> list[str]:
    uyarilar = []
    yer_anahtar = {_anahtar(h): h for h in yer}
    for t in toc:
        k = _anahtar(t)
        es = yer_anahtar.get(k)
        if es is None:
            # Yakın ad
            ad = norm_tr(t.ad)[:40]
            es = next((h for h in yer if ad and ad in norm_tr(h.ad)), None)
        if es is None:
            continue
        if abs(es.sayfa - t.sayfa) > 2:
            uyarilar.append(
                f"İçindekiler «{t.ad}» sayfa {t.sayfa}, yer imi sayfa {es.sayfa}."
            )
    return uyarilar


def _ozel(kimlik: str, ad: str) -> Baslik:
    return Baslik(kimlik=kimlik, duzey=1, numara="", ad=ad, sayfa=0, sayfa_bit=0, kaynak="ozel")


def _metinleri_yaz(doc, kokler: list[Baslik]) -> None:
    duz = duz_liste_kok(kokler)
    for i, n in enumerate(duz):
        parca = []
        bas = max(1, n.sayfa)
        bit = min(doc.page_count, max(bas, n.sayfa_bit))
        for p in range(bas, bit + 1):
            parca.append(doc[p - 1].get_text("text") or "")
        metin = "\n".join(parca)
        if i + 1 < len(duz):
            sonraki = duz[i + 1].ad
            idx = metin.find(sonraki)
            if idx > 80:
                metin = metin[:idx]
        n.metin = metin


def pdf_baslik_agaci(yol: str | Path) -> BaslikAgaci:
    import pymupdf

    from geokontrol.baslik_esle import modulleri_bul

    doc = pymupdf.open(str(yol))
    try:
        yer = _yer_imleri(doc)
        toc_metin = _toc_metni(doc)
        if _ICINDEKILER.search(toc_metin):
            toc_ham = toc_satirlari(toc_metin)
        else:
            toc_ham = []
        numarali_toc = [h for h in toc_ham if not h.numara.endswith(")")]
        if len(numarali_toc) < 4:
            toc_ham = []
        harfler = _govde_harfleri(doc)
        uyarilar: list[str] = []
        if len([h for h in yer if not h.numara.endswith(")")]) >= 4:
            kaynak = "yerimi"
            ham = _harf_ekle(yer, [h for h in toc_ham if h.numara.endswith(")")] + harfler)
            uyarilar = _capraz(yer, toc_ham)
        elif len(numarali_toc) >= 4:
            kaynak = "toc"
            ham = _harf_ekle(toc_ham, harfler)
        else:
            kaynak = "sezgi"
            ham = _harf_ekle(_govde_numarali(doc), harfler)
        kokler = _agac_kur(ham, doc.page_count, kaynak)
        for n in duz_liste_kok(kokler):
            n.moduller = modulleri_bul(n.tam_ad)
            from geokontrol.baslik_esle import bakanlik_kodu

            n.bakanlik = bakanlik_kodu(n.tam_ad)
        _metinleri_yaz(doc, kokler)
        return BaslikAgaci(
            kokler=kokler,
            kaynak=kaynak,
            sayfa_sayisi=doc.page_count,
            eksik=_ozel("eksik", "Eksik / Boş Başlıklar"),
            disari=_ozel("disari", "Başlık dışı hesaplar"),
            uyarilar=uyarilar,
        )
    finally:
        doc.close()


def durum_yig(baslik: Baslik) -> tuple[str, dict[str, int]]:
    """Alt başlıklarla birlikte en ağır durum ve sayılar."""
    from geokontrol.sonuc import DURUM_BILGI, DURUM_GECTI, DURUM_KALDI, DURUM_UYARI

    sira = {DURUM_KALDI: 3, DURUM_UYARI: 2, DURUM_BILGI: 1, DURUM_GECTI: 0}
    say = {DURUM_GECTI: 0, DURUM_UYARI: 0, DURUM_KALDI: 0, DURUM_BILGI: 0}
    for k in baslik.kalemler:
        say[k.durum] = say.get(k.durum, 0) + 1
    for c in baslik.cocuklar:
        _d, alt = durum_yig(c)
        for ad, n in alt.items():
            say[ad] = say.get(ad, 0) + n
    if sum(say.values()) == 0:
        return "", say
    en = max(say, key=lambda d: (sira.get(d, 0) if say[d] else -1, say[d]))
    # max by severity only if count > 0
    aday = [d for d, n in say.items() if n]
    en = max(aday, key=lambda d: sira.get(d, 0))
    return en, say
