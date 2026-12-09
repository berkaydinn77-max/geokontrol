"""Sondaj koordinatlarını ortak bir metre çerçevesine alır ve yüzeyleri hesaplar."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from zeminprofil3d.enterpolasyon import yuzey_hesapla
from zeminprofil3d.koordinat import elipsoit, tm_dilim, tm_ileri
from zeminprofil3d.schema import JeofizikHat, Saha, Secenek, katman_anahtar, katman_rengi


@dataclass
class Konum:
    no: str
    dogu: float
    kuzey: float
    kot: float
    ham_dogu: float
    ham_kuzey: float
    derinlik: float


@dataclass
class Yuzey:
    ad: str
    renk: str
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray


@dataclass
class JeoDilimi:
    ust: float
    alt: float
    vs: float | None
    vp: float | None
    ozdirenc: float | None
    istasyon: float | None


@dataclass
class JeoCiz:
    ad: str
    yontem: str
    noktalar: list[tuple[float, float, float]]
    dilimler: list[JeoDilimi]


@dataclass
class Sahne:
    saha: Saha
    konum: dict[str, Konum]
    ofset_dogu: float
    ofset_kuzey: float
    sistem_metni: str
    yaricap: float
    yuzeyler: list[Yuzey] = field(default_factory=list)
    zemin: Yuzey | None = None
    yass: Yuzey | None = None
    jeofizik: list[JeoCiz] = field(default_factory=list)
    uyarilar: list[str] = field(default_factory=list)


def sahne_hazirla(saha: Saha, secenek: Secenek | None = None, n: int = 26) -> Sahne:
    secenek = secenek or Secenek()
    konum, ofset_d, ofset_k, sistem, uyarilar = _konumlar(saha)
    sahne = Sahne(
        saha=saha,
        konum=konum,
        ofset_dogu=ofset_d,
        ofset_kuzey=ofset_k,
        sistem_metni=sistem,
        yaricap=_yaricap(konum),
        uyarilar=list(saha.uyarilar) + uyarilar,
    )
    sahne.yuzeyler = _katman_yuzeyleri(saha, konum, secenek.esleme, secenek.yontem, n, sahne.uyarilar)
    sahne.zemin = _nokta_yuzeyi(
        [(k.dogu, k.kuzey, k.kot) for k in konum.values()],
        "Zemin yüzeyi",
        "#8FA88B",
        secenek.yontem,
        n,
    )
    yass = []
    for s in saha.sondajlar:
        k = konum.get(s.no)
        if k and s.yass_m is not None:
            yass.append((k.dogu, k.kuzey, k.kot - float(s.yass_m)))
    sahne.yass = _nokta_yuzeyi(yass, "YASS", "#3D7EA6", secenek.yontem, n)
    sahne.jeofizik = _jeofizik(saha, ofset_d, ofset_k, sahne.uyarilar, konum)
    return sahne


def metrik(y, x, enlem, boylam, sistem: str, dilim) -> tuple[float, float] | None:
    if y is not None and x is not None:
        return float(y), float(x)
    if enlem is None or boylam is None:
        return None
    try:
        mer = float(dilim) if dilim is not None and 20 <= float(dilim) <= 50 else tm_dilim(float(boylam))
    except (TypeError, ValueError):
        mer = tm_dilim(float(boylam))
    return tm_ileri(float(enlem), float(boylam), mer, elipsoit(sistem))


def _konumlar(saha: Saha):
    ham: list[tuple[str, float, float, float, float]] = []
    uyarilar: list[str] = []
    for s in saha.sondajlar:
        sistem = s.koordinat_sistemi or saha.koordinat_sistemi
        dilim = s.dilim if s.dilim is not None else saha.dilim
        xy = metrik(s.y_dogu, s.x_kuzey, s.enlem, s.boylam, sistem, dilim)
        if xy is None:
            uyarilar.append(f"{s.no}: koordinat yok, 3B görünümde atlandı.")
            continue
        if s.y_dogu is not None and s.enlem is not None and s.boylam is not None:
            proje = metrik(None, None, s.enlem, s.boylam, sistem, dilim)
            if proje is not None:
                fark = math.hypot(proje[0] - xy[0], proje[1] - xy[1])
                if fark > 200:
                    uyarilar.append(
                        f"{s.no}: enlem/boylam ile Y/X yaklaşık {fark:.0f} m ayrı. Y/X kullanıldı."
                    )
        kot = 0.0 if s.kot_m is None else float(s.kot_m)
        der = 0.0 if s.derinlik_m is None else float(s.derinlik_m)
        ham.append((s.no, xy[0], xy[1], kot, der))
    if not ham:
        return {}, 0.0, 0.0, "Koordinat yok", uyarilar
    ofset_d = min(p[1] for p in ham)
    ofset_k = min(p[2] for p in ham)
    konum = {
        no: Konum(no, dogu - ofset_d, kuzey - ofset_k, kot, dogu, kuzey, der)
        for no, dogu, kuzey, kot, der in ham
    }
    sistem = saha.koordinat_sistemi or next(
        (s.koordinat_sistemi for s in saha.sondajlar if s.koordinat_sistemi), "lokal"
    )
    metin = f"{sistem} · Y doğu, X kuzey"
    if saha.dilim:
        metin += f" · dilim {saha.dilim:g}°"
    if max(abs(ofset_d), abs(ofset_k)) > 1000:
        metin += f" · başlangıç Y {ofset_d:.0f} m, X {ofset_k:.0f} m"
    return konum, ofset_d, ofset_k, metin, uyarilar


def _yaricap(konum: dict[str, Konum]) -> float:
    if len(konum) < 2:
        return 0.6
    dogu = [k.dogu for k in konum.values()]
    kuzey = [k.kuzey for k in konum.values()]
    diag = math.hypot(max(dogu) - min(dogu), max(kuzey) - min(kuzey))
    if diag < 1:
        return 0.6
    return min(2.4, max(0.7, 0.04 * diag))


def _katman_yuzeyleri(saha, konum, esleme, yontem, n, uyarilar) -> list[Yuzey]:
    grup: dict[str, list[tuple[float, float, float]]] = {}
    renk: dict[str, str] = {}
    for s in saha.sondajlar:
        k = konum.get(s.no)
        if k is None:
            continue
        katman = sorted(
            (t for t in saha.tabakalar if t.sondaj == s.no and t.alt_m > t.ust_m),
            key=lambda t: (t.ust_m, t.alt_m),
        )
        sayac: dict[str, int] = {}
        for sira, t in enumerate(katman):
            ana = katman_anahtar(t, esleme, sira)
            # Aynı birim yinelenirse sırayı ayır.
            sayac[ana] = sayac.get(ana, 0) + 1
            ad = ana if sayac[ana] == 1 else f"{ana} ({sayac[ana]})"
            grup.setdefault(ad, []).append((k.dogu, k.kuzey, k.kot - float(t.alt_m)))
            renk.setdefault(ad, katman_rengi(t))
    yuzeyler = []
    for ad, noktalar in grup.items():
        yuzey = _nokta_yuzeyi(noktalar, f"{ad} tabanı", renk.get(ad, "#B0B0B0"), yontem, n)
        if yuzey is None:
            if len({(round(p[0], 2), round(p[1], 2)) for p in noktalar}) < 3:
                uyarilar.append(f"{ad} yüzeyi için en az 3 sondaj gerekir; yüzey çizilmedi.")
            continue
        yuzeyler.append(yuzey)
    return yuzeyler


def _nokta_yuzeyi(noktalar, ad, renk, yontem, n) -> Yuzey | None:
    sonuc = yuzey_hesapla(noktalar, yontem, n)
    if sonuc is None:
        return None
    x, y, z = sonuc
    return Yuzey(ad, renk, x, y, z)


def _jeofizik(saha: Saha, ofset_d: float, ofset_k: float, uyarilar: list[str], konum: dict) -> list[JeoCiz]:
    cizimler = []
    for hat in saha.jeofizik:
        noktalar = []
        for n in hat.noktalar:
            sistem = saha.koordinat_sistemi
            xy = metrik(n.y_dogu, n.x_kuzey, n.enlem, n.boylam, sistem, saha.dilim)
            if xy is None:
                continue
            kot = 0.0 if n.kot_m is None else float(n.kot_m)
            noktalar.append((xy[0] - ofset_d, xy[1] - ofset_k, kot))
        if not noktalar and hat.seviyeler and konum:
            xs = [k.dogu for k in konum.values()]
            ys = [k.kuzey for k in konum.values()]
            kot = sum(k.kot for k in konum.values()) / len(konum)
            guney = min(ys) - 8.0
            noktalar = [(min(xs), guney, kot), (max(xs), guney, kot)]
            uyarilar.append(f"{hat.ad}: plan koordinatı yok; profil sondajların güneyine kondu.")
        elif not noktalar:
            uyarilar.append(f"{hat.ad}: jeofizik koordinatı yok, çizilmedi.")
            continue
        dilimler = [
            JeoDilimi(s.ust_m, s.alt_m, s.vs_m_s, s.vp_m_s, s.ozdirenc_ohm_m, s.istasyon_m)
            for s in hat.seviyeler
            if s.alt_m > s.ust_m
        ]
        cizimler.append(JeoCiz(hat.ad, hat.yontem or _yontem(hat), noktalar, dilimler))
    return cizimler


def _yontem(hat: JeofizikHat) -> str:
    return hat.yontem or "Jeofizik"
