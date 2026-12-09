"""Okuyucu kelimelerinden satır ve sütun kurar."""

from __future__ import annotations

import statistics

from verisonuc.katalog import sutun_alani
from verisonuc.modeller import HucreHam, Kelime


def satirlara_bol(kelimeler: list[Kelime]) -> list[list[Kelime]]:
    if not kelimeler:
        return []
    sirali = sorted(kelimeler, key=lambda k: ((k.y0 + k.y1) / 2, k.x0))
    yukseklikler = [max(4.0, k.y1 - k.y0) for k in sirali]
    esik = statistics.median(yukseklikler) * 0.65
    satirlar: list[list[Kelime]] = []
    aktif: list[Kelime] = []
    y_ref = None
    for k in sirali:
        cy = (k.y0 + k.y1) / 2
        if y_ref is None or abs(cy - y_ref) <= esik:
            aktif.append(k)
            y_ref = sum((a.y0 + a.y1) / 2 for a in aktif) / len(aktif)
        else:
            satirlar.append(sorted(aktif, key=lambda a: a.x0))
            aktif = [k]
            y_ref = cy
    if aktif:
        satirlar.append(sorted(aktif, key=lambda a: a.x0))
    return satirlar


def _hucreler(satir: list[Kelime], bosluk: float) -> list[tuple[HucreHam, float, float]]:
    if not satir:
        return []
    gruplar: list[list[Kelime]] = [[satir[0]]]
    for k in satir[1:]:
        if k.x0 - gruplar[-1][-1].x1 <= bosluk:
            gruplar[-1].append(k)
        else:
            gruplar.append([k])
    cikti = []
    for g in gruplar:
        metin = " ".join(x.metin for x in g).strip()
        if not metin:
            continue
        guven = min(x.guven for x in g)
        x0 = min(x.x0 for x in g)
        x1 = max(x.x1 for x in g)
        cikti.append((HucreHam(metin, guven), x0, x1))
    return cikti


def kelimeden_tablolar(kelimeler: list[Kelime], sayfa_sinif: str = "") -> list[list[list[HucreHam]]]:
    """Başlığı tanınan bir tablo varsa satırlara böler. Yoksa boş liste."""
    satirlar = satirlara_bol(kelimeler)
    if len(satirlar) < 2:
        return []
    genislikler = [max(6.0, k.x1 - k.x0) for s in satirlar for k in s]
    bosluk = statistics.median(genislikler) * 0.85

    def hucre_listesi(satir):
        return _hucreler(satir, bosluk)

    en_iyi_i = None
    en_iyi_n = 0
    hazir = [hucre_listesi(s) for s in satirlar]
    for i, hucreler in enumerate(hazir[:25]):
        n = 0
        for h, _x0, _x1 in hucreler:
            if sutun_alani(h.metin, sayfa_sinif):
                n += 1
        # İki satırlık başlık
        if i + 1 < len(hazir):
            for h, _a, _b in hazir[i + 1]:
                if sutun_alani(h.metin, sayfa_sinif):
                    n += 1
        if n > en_iyi_n:
            en_iyi_n = n
            en_iyi_i = i
    if en_iyi_i is None or en_iyi_n < 2:
        return []

    baslik_satirlari = [hazir[en_iyi_i]]
    govde_basi = en_iyi_i + 1
    if en_iyi_i + 1 < len(hazir):
        ikinci = hazir[en_iyi_i + 1]
        # Birim satırı: az sayıda saf sayı, ek başlık kelimesi var
        sayisal = 0
        for h, _a, _b in ikinci:
            from verisonuc.birimler import sayi
            if sayi(h.metin) is not None:
                sayisal += 1
        if sayisal <= max(1, len(ikinci) // 3):
            baslik_satirlari.append(ikinci)
            govde_basi = en_iyi_i + 2

    # Sütun merkezleri: başlık hücreleri
    merkezler = []
    for satir in baslik_satirlari:
        for h, x0, x1 in satir:
            merkezler.append(((x0 + x1) / 2, h.metin))
    merkezler.sort()
    if len(merkezler) < 2:
        return []
    # Yakın merkezleri birleştir
    birlesik = [merkezler[0]]
    for cx, metin in merkezler[1:]:
        if cx - birlesik[-1][0] < bosluk:
            birlesik[-1] = ((birlesik[-1][0] + cx) / 2, (birlesik[-1][1] + " " + metin).strip())
        else:
            birlesik.append((cx, metin))
    xs = [c[0] for c in birlesik]
    baslik_metin = [c[1] for c in birlesik]

    def sutun_ata(x):
        return min(range(len(xs)), key=lambda i: abs(xs[i] - x))

    tablo: list[list[HucreHam]] = []
    baslik_h = [HucreHam(m, 90) for m in baslik_metin]
    tablo.append(baslik_h)
    for satir in hazir[govde_basi:]:
        if not satir:
            continue
        kovalar: dict[int, list] = {}
        for h, x0, x1 in satir:
            kovalar.setdefault(sutun_ata((x0 + x1) / 2), []).append(h)
        satir_h = []
        for i in range(len(xs)):
            grup = kovalar.get(i) or []
            if not grup:
                satir_h.append(HucreHam("", 100))
            else:
                satir_h.append(HucreHam(
                    " ".join(g.metin for g in grup).strip(),
                    min(g.guven for g in grup),
                ))
        if any(h.metin for h in satir_h):
            tablo.append(satir_h)
    if len(tablo) < 2:
        return []
    return [tablo]
