"""Sayısal tutarlılık. Uymayan değer silinmez; '?' ile işaretlenir.

Su muhtevası, kap ağırlıklarından yeniden hesaplanır (TS EN ISO 17892-1).
OCR ondalık virgülü yutmuşsa, ağırlıklarla tutan tek aday onarılır.
"""

from __future__ import annotations

import itertools

from verisonuc.birimler import tr_sayi
from verisonuc.katalog import ARALIK, USCS_RE
from verisonuc.modeller import Deger, Kayit


def _sayi(d: Deger | None) -> float | None:
    if d is None or isinstance(d.deger, str) or d.deger is None:
        return None
    return float(d.deger)


def _aday(deger: float | None, alt: float, ust: float) -> list[float]:
    if deger is None:
        return []
    cikti = []
    for v in (deger, deger / 10.0, deger / 100.0, deger * 10.0):
        if alt <= v <= ust and all(abs(v - e) > 1e-6 for e in cikti):
            cikti.append(v)
    return cikti


def _isaret(d: Deger, neden: str, guven: float | None = None) -> None:
    d.supheli = True
    if neden and neden not in d.neden:
        d.neden = (d.neden + " " + neden).strip()
    if guven is not None:
        d.guven = min(d.guven, guven)


def dogrula_su(kayit: Kayit) -> None:
    kap_d = kayit.degerler.get("kap_g")
    yas_d = kayit.degerler.get("kap_yas")
    kuru_d = kayit.degerler.get("kap_kuru")
    w_d = kayit.degerler.get("w")
    if not all((kap_d, yas_d, kuru_d, w_d)):
        return
    kap, yas, kuru, w = _sayi(kap_d), _sayi(yas_d), _sayi(kuru_d), _sayi(w_d)
    if None in (kap, yas, kuru, w):
        return
    en_iyi = None
    kap_a = _aday(kap, 15, 250) or [kap]
    yas_a = _aday(yas, 30, 600) or [yas]
    kuru_a = _aday(kuru, 20, 550) or [kuru]
    for a, b, c in itertools.product(kap_a, yas_a, kuru_a):
        if not (b > c > a):
            continue
        hesap = (b - c) / (c - a) * 100.0
        if hesap < -1 or hesap > 200:
            continue
        fark = abs(hesap - w)
        if en_iyi is None or fark < en_iyi[0]:
            en_iyi = (fark, a, b, c, hesap)
    if en_iyi is None:
        _isaret(w_d, "Kap ağırlıkları su muhtevasını vermiyor.", 40)
        return
    fark, a, b, c, hesap = en_iyi
    degisti = abs(a - kap) > 0.05 or abs(b - yas) > 0.05 or abs(c - kuru) > 0.05
    if fark <= 0.8:
        if degisti:
            kap_d.deger, yas_d.deger, kuru_d.deger = a, b, c
            notu = (
                f"Ondalık ayracı onarıldı; ağırlıklardan w={tr_sayi(hesap)} % "
                "(TS EN ISO 17892-1)."
            )
            for d in (kap_d, yas_d, kuru_d, w_d):
                d.neden = (d.neden + " " + notu).strip()
                d.supheli = True
                d.guven = min(d.guven, 75)
        else:
            w_d.neden = (
                w_d.neden + f" Ağırlıklardan doğrulandı ({tr_sayi(hesap)} %, TS EN ISO 17892-1)."
            ).strip()
            w_d.guven = max(w_d.guven, 90)
        return
    _isaret(
        w_d,
        f"Okunan w={tr_sayi(w)} %, ağırlıklardan {tr_sayi(hesap)} %. "
        "Fark var; kontrol edin (TS EN ISO 17892-1).",
        45,
    )


def dogrula_atterberg(kayit: Kayit) -> None:
    ll, pl, pi = _sayi(kayit.degerler.get("ll")), _sayi(kayit.degerler.get("pl")), _sayi(kayit.degerler.get("pi"))
    if ll is None or pl is None or pi is None:
        return
    if pl > ll + 0.5:
        _isaret(kayit.degerler["pl"], "PL, LL'den büyük.", 40)
    beklenen = ll - pl
    if abs(beklenen - pi) > 1.5:
        _isaret(
            kayit.degerler["pi"],
            f"PI, LL−PL={tr_sayi(beklenen)} ile uyuşmuyor.",
            50,
        )


def dogrula_sinif(kayit: Kayit, ll: float | None, pi: float | None) -> None:
    uscs = kayit.degerler.get("uscs")
    if uscs is None or not isinstance(uscs.deger, str) or ll is None or pi is None:
        return
    m = USCS_RE.search(uscs.deger.upper())
    if not m or ll <= 20:
        return
    sembol = m.group(1).upper()
    a = 0.73 * (ll - 20)
    if sembol in {"CL", "CH", "CL-ML"} and pi < a - 2 and ll >= 30:
        _isaret(
            uscs,
            f"Casagrande A çizgisinin altında (PI={tr_sayi(pi)}, A={tr_sayi(a)}) "
            f"ama sınıf {sembol}. TS 1500 / USCS yeniden atanmadı.",
            55,
        )
    if sembol in {"ML", "MH"} and pi > a + 2:
        _isaret(
            uscs,
            f"A çizgisinin üstünde (PI={tr_sayi(pi)}, A={tr_sayi(a)}) ama sınıf {sembol}.",
            55,
        )


def dogrula_elek(kayit: Kayit) -> None:
    c, k, i = _sayi(kayit.degerler.get("cakil")), _sayi(kayit.degerler.get("kum")), _sayi(kayit.degerler.get("ince"))
    if None in (c, k, i):
        return
    toplam = c + k + i
    if abs(toplam - 100) > 5:
        notu = f"Çakıl+kum+ince={tr_sayi(toplam)} % (100 beklenir)."
        for alan in ("cakil", "kum", "ince"):
            _isaret(kayit.degerler[alan], notu, 50)


def dogrula_aralik(kayit: Kayit) -> None:
    for alan, d in kayit.degerler.items():
        ar = ARALIK.get(alan)
        if not ar or isinstance(d.deger, str) or d.deger is None:
            continue
        alt, ust = ar
        if d.deger < alt or d.deger > ust:
            _isaret(
                d,
                f"Beklenen aralık {tr_sayi(alt)}–{tr_sayi(ust)} {d.birim} dışında.",
                50,
            )


def dogrula_w_olasilik(kayit: Kayit) -> None:
    """1–3 arası değer birim hacim ağırlığıdır; su muhtevası diye kullanılmaz."""
    w = kayit.degerler.get("w")
    if w is None or isinstance(w.deger, str) or w.deger is None:
        return
    if 0.4 <= float(w.deger) <= 4.5:
        _isaret(w, "Birim hacim ağırlığı mertebesinde; su muhtevası olarak kullanılmadı.", 40)


def dogrula_kayit(kayit: Kayit, ll: float | None = None, pi: float | None = None) -> None:
    if kayit.deney == "su":
        dogrula_su(kayit)
        dogrula_w_olasilik(kayit)
    if kayit.deney == "atterberg":
        dogrula_atterberg(kayit)
    if kayit.deney == "elek":
        dogrula_elek(kayit)
    if kayit.deney == "sinif":
        dogrula_sinif(kayit, ll, pi)
    dogrula_aralik(kayit)
    if kayit.deney == "spt":
        n2 = _sayi(kayit.degerler.get("n15_2"))
        n3 = _sayi(kayit.degerler.get("n15_3"))
        n = kayit.degerler.get("n")
        if n2 is not None and n3 is not None and n is not None and not isinstance(n.deger, str):
            toplam = n2 + n3
            if n.deger is not None and abs(float(n.deger) - toplam) > 1.5:
                _isaret(n, f"N, 2. ve 3. 15 cm toplamı ({tr_sayi(toplam)}) değil.", 55)


def spt_n_tamamla(kayit: Kayit) -> None:
    if "n" in kayit.degerler:
        return
    n2 = _sayi(kayit.degerler.get("n15_2"))
    n3 = _sayi(kayit.degerler.get("n15_3"))
    if n2 is None or n3 is None:
        return
    kayit.degerler["n"] = Deger(
        "n", n2 + n3, "darbe", kayit.sayfa,
        ham=f"{tr_sayi(n2)}+{tr_sayi(n3)}",
        guven=min(
            kayit.degerler["n15_2"].guven,
            kayit.degerler["n15_3"].guven,
        ),
        neden="N, 2. ve 3. 15 cm darbelerinin toplamı olarak alındı.",
    )
