"""Pencere içine gömülen matplotlib çizimleri. Tarayıcı açılmaz."""

from __future__ import annotations

import math
from dataclasses import dataclass

import matplotlib.colors as mcolors
import mpl_toolkits.mplot3d  # noqa: F401  3B projeksiyonunu kaydeder
import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Patch, Polygon
from mpl_toolkits.mplot3d import proj3d
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from zeminprofil3d.metin import tr_sayi
from zeminprofil3d.schema import (
    Secenek,
    deney_kisa,
    deney_metni,
    deney_rengi,
    deney_sembol,
    katman_rengi,
)
from zeminprofil3d.sahne import Sahne


@dataclass
class Bilgi:
    x: float
    y: float
    z: float | None
    metin: str


def profil_ciz(fig: Figure, sahne: Sahne, secenek: Secenek) -> list[Bilgi]:
    fig.clear()
    fig.patch.set_facecolor("white")
    ax = fig.add_subplot(111, projection="3d")
    bilgi: list[Bilgi] = []
    if secenek.yuzeyler and sahne.zemin is not None:
        _yuzey(ax, sahne.zemin, 0.16)
    if secenek.yuzeyler:
        for yuzey in sahne.yuzeyler:
            _yuzey(ax, yuzey, 0.30)
    if secenek.yass and sahne.yass is not None:
        _yuzey(ax, sahne.yass, 0.42)
    if secenek.jeofizik:
        _jeofizik(ax, fig, sahne, bilgi)
    lejant = []
    if secenek.katmanlar:
        lejant.extend(_kuyular(ax, sahne, bilgi))
    else:
        _eksen(ax, sahne)
    if secenek.yass:
        _yass_isaret(ax, sahne, bilgi)
    gorunen = _deneyler(ax, sahne, secenek, bilgi)
    _adlar(ax, sahne)
    _eksen_yazilari(ax, sahne, secenek.abarti)
    tutacak = lejant + [
        Patch(facecolor=deney_rengi(tur), edgecolor="none", label=deney_kisa(tur)) for tur in gorunen
    ]
    if secenek.yass and sahne.yass is not None:
        tutacak.append(Patch(facecolor="#3D7EA6", alpha=0.6, label="YASS"))
    if tutacak:
        ax.legend(
            handles=tutacak,
            loc="upper left",
            bbox_to_anchor=(1.02, 1),
            borderaxespad=0,
            fontsize=7,
            framealpha=0.92,
        )
    fig.subplots_adjust(left=0.02, right=0.74, bottom=0.04, top=0.90)
    return bilgi


def plan_ciz(fig: Figure, sahne: Sahne, secenek: Secenek) -> list[Bilgi]:
    fig.clear()
    fig.patch.set_facecolor("white")
    ax = fig.add_subplot(111)
    bilgi: list[Bilgi] = []
    if not sahne.konum:
        ax.set_title("Koordinatlı sondaj yok")
        return bilgi
    if secenek.jeofizik:
        for hat in sahne.jeofizik:
            if len(hat.noktalar) >= 2:
                ax.plot(
                    [p[0] for p in hat.noktalar],
                    [p[1] for p in hat.noktalar],
                    marker="o",
                    linewidth=1.5,
                    label=f"{hat.ad} ({hat.yontem})",
                )
    xs = [k.dogu for k in sahne.konum.values()]
    ys = [k.kuzey for k in sahne.konum.values()]
    zs = [k.kot for k in sahne.konum.values()]
    serit = ax.scatter(xs, ys, c=zs, cmap="terrain", s=46, zorder=3, edgecolors="#1F4E79")
    for k in sahne.konum.values():
        sondaj = _sondaj(sahne, k.no)
        ad = ("? " if sondaj is not None and sondaj.supheli else "") + k.no
        ax.annotate(ad, (k.dogu, k.kuzey), textcoords="offset points", xytext=(5, 4), fontsize=9, color="#1F4E79")
        ek = ""
        if sondaj is not None and sondaj.supheli:
            ek = "\n" + "\n".join(
                f"? {alan}" + (f" (güven {tr_sayi(sondaj.guven[alan], 0)})" if alan in sondaj.guven else "")
                for alan in sondaj.supheli_alanlar
            )
            if sondaj.notlar:
                ek += "\n" + sondaj.notlar[0]
        bilgi.append(Bilgi(
            k.dogu, k.kuzey, None,
            f"{ad}\nKot: {tr_sayi(k.kot)} m\nY: {tr_sayi(k.ham_dogu, 2)} m (doğu)\nX: {tr_sayi(k.ham_kuzey, 2)} m (kuzey)\nDerinlik: {tr_sayi(k.derinlik)} m{ek}",
        ))
    fig.colorbar(serit, ax=ax, shrink=0.8, label="Kot (m)")
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_xlabel("Y — Doğu (m)")
    ax.set_ylabel("X — Kuzey (m)")
    ax.set_title(f"{sahne.saha.proje_adi or 'Plan'}\n{sahne.sistem_metni}", fontsize=11)
    ax.grid(True, alpha=0.35)
    if secenek.jeofizik and sahne.jeofizik:
        ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    return bilgi


def _spt_kat(ad: str) -> str:
    from zeminprofil3d.metin import katla

    return katla(ad)


def _spt_tam(deger) -> str | None:
    from zeminprofil3d.metin import sayi

    n = sayi(deger)
    if n is None:
        return None
    if abs(n - round(n)) < 1e-6:
        return str(int(round(n)))
    return tr_sayi(n, 1)


def spt_n_yazisi(deney) -> tuple[str, bool] | None:
    """Logdaki SPT-N veya ret. Ret, darbe ve ilerlemeden 50/2 olur; N üretilmez."""
    if deney.tur != "SPT" or not deney.cizilir:
        return None
    alan = {
        _spt_kat(ad): (ad, deger)
        for ad, deger in deney.parametreler.items()
        if deger not in (None, "")
    }
    if any(k in {"red", "ret", "refusal", "nred"} for k in alan):
        return _ret_yazisi(deney, alan)
    for kod in ("n", "sptn"):
        if kod not in alan:
            continue
        ad, deger = alan[kod]
        supheli = ad in deney.supheli_alanlar
        metin = _spt_tam(deger) or str(deger).strip()
        if supheli:
            metin = "? " + metin
        return metin, supheli
    return None


def _ret_yazisi(deney, alan: dict) -> tuple[str, bool]:
    """«evet» yazılmaz. 50 ve 2 cm kayıtlıysa logdaki 50/2 kurulur."""
    darbe = _alan_deger(alan, ("retdarbe", "retdarbesi"))
    cm = _alan_deger(alan, ("retcm", "retilerleme", "retilerlemesi"))
    supheli = False
    for cift in (darbe, cm):
        if cift and cift[0] in deney.supheli_alanlar:
            supheli = True
    d_sayi = _spt_tam(darbe[1]) if darbe else None
    c_sayi = _spt_tam(cm[1]) if cm else None
    if d_sayi and c_sayi:
        return f"{d_sayi}/{c_sayi}", supheli
    if d_sayi:
        return f"{d_sayi}/?", True
    if c_sayi:
        return f"?/{c_sayi}", True
    hazir = None
    for kod in ("red", "ret", "refusal", "nred"):
        if kod in alan:
            hazir = str(alan[kod][1]).strip()
            break
    if hazir and "/" in hazir and hazir.lower() not in {"evet", "hayir", "hayır"}:
        return hazir, True
    return "R", True


def _alan_deger(alan: dict, kodlar: tuple[str, ...]):
    for kod in kodlar:
        if kod in alan:
            return alan[kod]
    return None


def kesit_ciz(fig: Figure, sahne: Sahne, siralar: list[str], secenek: Secenek) -> list[Bilgi]:
    fig.clear()
    fig.patch.set_facecolor("white")
    ax = fig.add_subplot(111)
    bilgi: list[Bilgi] = []
    secili = [n for n in siralar if n in sahne.konum and n != "Atanmamış"]
    if len(secili) < 2:
        ax.set_title("Kesit için en az iki sondaj seçin")
        ax.text(
            0.5, 0.5, "Kesit hattını soldaki listeden seçin.\nSıra, hattın yönüdür.",
            transform=ax.transAxes, ha="center", va="center", fontsize=11, color="#1F4E79",
        )
        return bilgi
    ch = [0.0]
    for a, b in zip(secili, secili[1:]):
        pa, pb = sahne.konum[a], sahne.konum[b]
        ch.append(ch[-1] + math.hypot(pb.dogu - pa.dogu, pb.kuzey - pa.kuzey))
    yarim = max(0.7, (ch[-1] or 1) * 0.012)
    ax.plot(ch, [sahne.konum[n].kot for n in secili], color="#5C6B4A", linewidth=1.3, zorder=3)
    katmanlar = {no: _katmanlar(sahne, no) for no in secili}
    for i, no in enumerate(secili):
        k = sahne.konum[no]
        if not katmanlar[no] and k.derinlik > 0:
            ax.add_patch(Polygon(
                [
                    (ch[i] - yarim, k.kot),
                    (ch[i] + yarim, k.kot),
                    (ch[i] + yarim, k.kot - k.derinlik),
                    (ch[i] - yarim, k.kot - k.derinlik),
                ],
                closed=True, facecolor="#D9D9D9", edgecolor="#333333", linewidth=0.4, zorder=2,
            ))
        for t in katmanlar[no]:
            ax.add_patch(Polygon(
                [
                    (ch[i] - yarim, k.kot - t.ust_m),
                    (ch[i] + yarim, k.kot - t.ust_m),
                    (ch[i] + yarim, k.kot - t.alt_m),
                    (ch[i] - yarim, k.kot - t.alt_m),
                ],
                closed=True, facecolor=katman_rengi(t), edgecolor="#333333", linewidth=0.4, zorder=2,
            ))
            bilgi.append(Bilgi(
                ch[i], k.kot - (t.ust_m + t.alt_m) / 2, None,
                f"{no} · {t.birim or t.sinif or 'Tabaka'}\n{t.tanim}\nUSCS: {t.sinif or '—'}\n"
                f"{tr_sayi(t.ust_m)}–{tr_sayi(t.alt_m)} m",
            ))
        ax.annotate(no, (ch[i], k.kot), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=9, color="#1F4E79")
        _kesit_spt(ax, sahne, no, ch[i], yarim, bilgi)
        if secenek.yass and (s := _sondaj(sahne, no)) and s.yass_m is not None and not s.yass_haric:
            isaret = "? " if "YASS" in s.supheli_alanlar else ""
            bilgi.append(Bilgi(ch[i], k.kot - s.yass_m, None, f"{isaret}{no} · YASS\nDerinlik: {tr_sayi(s.yass_m)} m\nKot: {tr_sayi(k.kot - s.yass_m)} m"))
    if secenek.yass:
        xs, ys = [], []
        for i, no in enumerate(secili):
            s = _sondaj(sahne, no)
            if s and s.yass_m is not None and not s.yass_haric:
                xs.append(ch[i])
                ys.append(sahne.konum[no].kot - s.yass_m)
        if len(xs) >= 2:
            ax.plot(xs, ys, color="#1D6A96", linewidth=1.6, linestyle="--", label="YASS", zorder=4)
    if secenek.deneyler is None or secenek.deneyler:
        for i, no in enumerate(secili):
            for d in sahne.saha.deneyler:
                if d.sondaj != no or not d.cizilir or not _deney_acik(d.tur, secenek):
                    continue
                der = d.orta_derinlik()
                if der is None:
                    continue
                ax.scatter(
                    [ch[i]], [sahne.konum[no].kot - der],
                    c=deney_rengi(d.tur), marker=deney_sembol(d.tur), s=36, zorder=5,
                    edgecolors="white", linewidths=0.4,
                )
                bilgi.append(Bilgi(ch[i], sahne.konum[no].kot - der, None, deney_metni(d)))
    ax.set_xlabel("Kesit boyunca mesafe (m)  ·  SPT-N, TBDY 2018")
    ax.set_ylabel("Kot (m)")
    ax.set_title("Kesit: " + " — ".join(secili), fontsize=11)
    ax.grid(True, alpha=0.3)
    if secenek.yass and any(line.get_label() and not line.get_label().startswith("_") for line in ax.get_lines()):
        ax.legend(fontsize=8)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.84, bottom=0.12)
    return bilgi


def matris_ciz(fig: Figure, sahne: Sahne, secenek: Secenek) -> list[Bilgi]:
    fig.clear()
    fig.patch.set_facecolor("white")
    ax = fig.add_subplot(111)
    bilgi: list[Bilgi] = []
    nolar = [s.no for s in sahne.saha.sondajlar]
    if not nolar:
        ax.set_title("Sondaj yok")
        return bilgi
    derinlikler = []
    for s in sahne.saha.sondajlar:
        if s.derinlik_m:
            derinlikler.append(float(s.derinlik_m))
    hucre_deney: dict[tuple[int, int], list] = {}
    for d in sahne.saha.deneyler:
        if d.sondaj not in nolar or not d.cizilir or not _deney_acik(d.tur, secenek):
            continue
        orta = d.orta_derinlik()
        if orta is None:
            continue
        derinlikler.append(orta)
        if d.ust_m is not None and d.alt_m is not None and d.alt_m > d.ust_m:
            bas, bit = d.ust_m, d.alt_m
        else:
            bas = bit = orta
        i0 = max(0, int(math.floor(bas)))
        i1 = max(i0, int(math.floor(bit - 1e-6)))
        kolon = nolar.index(d.sondaj)
        for i in range(i0, i1 + 1):
            hucre_deney.setdefault((i, kolon), []).append(d)
    tavan = max(derinlikler) if derinlikler else 1
    satir = max(1, int(math.ceil(tavan)))
    z = np.zeros((satir, len(nolar)))
    for (i, j), deneyler in hucre_deney.items():
        if 0 <= i < satir:
            z[i, j] = len(deneyler)
    izgara = ax.pcolormesh(
        np.arange(len(nolar) + 1),
        np.arange(satir + 1),
        z,
        cmap="YlOrRd",
        shading="flat",
        vmin=0,
    )
    ax.invert_yaxis()
    esik = max(1, z.max() * 0.65)
    for (i, j), deneyler in hucre_deney.items():
        if not (0 <= i < satir):
            continue
        kisa = ", ".join(dict.fromkeys(deney_kisa(d.tur) for d in deneyler))
        ax.text(j + 0.5, i + 0.5, kisa, ha="center", va="center", fontsize=6.5,
                color="white" if z[i, j] >= esik else "#1A1A1A")
        metin = f"{nolar[j]} · {i:g}–{i + 1:g} m\n" + "\n\n".join(deney_metni(d) for d in deneyler)
        bilgi.append(Bilgi(j + 0.5, i + 0.5, None, metin))
    ax.set_xticks(np.arange(len(nolar)) + 0.5)
    ax.set_xticklabels(nolar, rotation=30, ha="right")
    ax.set_ylabel("Derinlik (m)")
    ax.set_xlabel("Sondaj")
    ax.set_title("Derinlik–deney matrisi", fontsize=12)
    fig.colorbar(izgara, ax=ax, shrink=0.85, label="Deney sayısı")
    fig.tight_layout()
    return bilgi


def _kesit_spt(ax, sahne: Sahne, no: str, mesafe: float, yarim: float, bilgi: list[Bilgi]) -> None:
    """SPT-N, kuyu kolonunun sağında. Sayı yoksa yazılmaz."""
    k = sahne.konum[no]
    for deney in sahne.saha.deneyler:
        if deney.sondaj != no:
            continue
        yazilan = spt_n_yazisi(deney)
        der = deney.orta_derinlik()
        if yazilan is None or der is None:
            continue
        metin, _sup = yazilan
        kot = k.kot - der
        ax.annotate(
            metin, (mesafe + yarim, kot),
            textcoords="offset points", xytext=(3, 0),
            fontsize=7, color="#1F4E79", va="center",
        )
        sayi = None
        ham = metin[2:] if metin.startswith("? ") else metin
        if ham.replace(",", ".").replace(".", "", 1).isdigit():
            sayi = float(ham.replace(",", "."))
        if sayi is not None and sayi >= 0:
            boy = yarim * 3.2 * min(sayi, 50.0) / 50.0
            ax.plot([mesafe + yarim, mesafe + yarim + boy], [kot, kot], color="#1F4E79", linewidth=1.1, zorder=6)
        bilgi.append(Bilgi(mesafe + yarim, kot, None, f"{no} · SPT-N\n{metin}\nDerinlik: {tr_sayi(der)} m"))


def kesit_sirasi(sahne: Sahne) -> list[str]:
    kalan = set(sahne.konum)
    if not kalan:
        return [s.no for s in sahne.saha.sondajlar]
    bas = min(kalan, key=lambda n: (sahne.konum[n].dogu, sahne.konum[n].kuzey))
    yol = [bas]
    kalan.remove(bas)
    while kalan:
        son = sahne.konum[yol[-1]]
        sonraki = min(
            kalan,
            key=lambda n: (sahne.konum[n].dogu - son.dogu) ** 2 + (sahne.konum[n].kuzey - son.kuzey) ** 2,
        )
        yol.append(sonraki)
        kalan.remove(sonraki)
    return yol


def en_yakin(ax, xpix, ypix, noktalar: list[Bilgi], piksel: float = 18) -> Bilgi | None:
    if xpix is None or ypix is None or not noktalar:
        return None
    uc = getattr(ax, "name", "") == "3d"
    en_iyi = None
    en_d = piksel * piksel
    for n in noktalar:
        try:
            if uc:
                if n.z is None:
                    continue
                xs, ys, _ = proj3d.proj_transform(n.x, n.y, n.z, ax.get_proj())
                px, py = ax.transData.transform((xs, ys))
            else:
                px, py = ax.transData.transform((n.x, n.y))
        except Exception:
            continue
        d = (px - xpix) ** 2 + (py - ypix) ** 2
        if d <= en_d:
            en_d = d
            en_iyi = n
    return en_iyi


def png_kaydet(fig: Figure, yol, dpi: int = 140) -> None:
    fig.savefig(yol, dpi=dpi, bbox_inches="tight", facecolor="white")


# A4 yatay. Bakanlık zemin etüdü raporuna konacak sayfa.
_A4_YATAY = (11.69, 8.27)


def rapor_figurleri(sahne: Sahne, secenek: Secenek, kesit_sira: list[str] | None = None):
    """Ekrandaki sahnenin 3B ve kesit kopyası. Yeni sayı üretilmez."""
    sira = [n for n in (kesit_sira or kesit_sirasi(sahne)) if n in sahne.konum and n != "Atanmamış"]
    fig3 = Figure(figsize=_A4_YATAY, dpi=110)
    profil_ciz(fig3, sahne, secenek)
    figk = Figure(figsize=_A4_YATAY, dpi=110)
    kesit_ciz(figk, sahne, sira, secenek)
    return fig3, figk


def rapor_png_yaz(sahne: Sahne, secenek: Secenek, kesit_sira, yol_3b, yol_kesit) -> None:
    fig3, figk = rapor_figurleri(sahne, secenek, kesit_sira)
    png_kaydet(fig3, yol_3b, dpi=160)
    png_kaydet(figk, yol_kesit, dpi=160)


def rapor_pdf_yaz(sahne: Sahne, secenek: Secenek, kesit_sira, yol) -> None:
    """İki sayfa: 3B profil, sonra kesit. Tarayıcı açılmaz."""
    from matplotlib.backends.backend_pdf import PdfPages

    from matplotlib.backends.backend_pdf import FigureCanvasPdf

    fig3, figk = rapor_figurleri(sahne, secenek, kesit_sira)
    with PdfPages(yol) as pdf:
        for fig in (fig3, figk):
            fig.set_canvas(FigureCanvasPdf(fig))
            fig.savefig(pdf, dpi=160, facecolor="white")
        bilgi = pdf.infodict()
        baslik = sahne.saha.proje_adi or "ZeminProfil3D"
        bilgi["Title"] = f"{baslik} — 3B profil ve kesit"
        bilgi["Creator"] = "ZeminProfil3D"


def _kuyular(ax, sahne: Sahne, bilgi: list[Bilgi]) -> list[Patch]:
    gorulen: dict[str, str] = {}
    for s in sahne.saha.sondajlar:
        k = sahne.konum.get(s.no)
        if k is None:
            continue
        katman = _katmanlar(sahne, s.no)
        if k.derinlik > 0 and not katman:
            _silindir(ax, k.dogu, k.kuzey, k.kot, k.kot - k.derinlik, sahne.yaricap, "#C8C8C8")
            gorulen.setdefault("Katmansız", "#C8C8C8")
        imlec = 0.0
        for t in katman:
            if t.ust_m > imlec + 0.05:
                _silindir(ax, k.dogu, k.kuzey, k.kot - imlec, k.kot - t.ust_m, sahne.yaricap, "#C8C8C8")
                gorulen.setdefault("Katmansız", "#C8C8C8")
            imlec = max(imlec, t.alt_m)
        if katman and k.derinlik > imlec + 0.05:
            _silindir(ax, k.dogu, k.kuzey, k.kot - imlec, k.kot - k.derinlik, sahne.yaricap, "#C8C8C8")
            gorulen.setdefault("Katmansız", "#C8C8C8")
        for t in katman:
            ust = min(k.kot - t.ust_m, k.kot)
            alt = k.kot - t.alt_m
            renk = katman_rengi(t)
            _silindir(ax, k.dogu, k.kuzey, ust, alt, sahne.yaricap, renk)
            ad = t.birim or t.sinif or t.tanim or "Tabaka"
            gorulen.setdefault(ad, renk)
            bilgi.append(Bilgi(
                k.dogu, k.kuzey, (ust + alt) / 2,
                f"{s.no} · {ad}\n{t.tanim}\nUSCS: {t.sinif or '—'}\n"
                f"{tr_sayi(t.ust_m)}–{tr_sayi(t.alt_m)} m\n"
                f"Kot {tr_sayi(ust)}–{tr_sayi(alt)} m\n"
                f"Y {tr_sayi(k.ham_dogu)} m · X {tr_sayi(k.ham_kuzey)} m",
            ))
    return [Patch(facecolor=renk, edgecolor="#333333", label=ad) for ad, renk in gorulen.items()]


def _eksen(ax, sahne: Sahne) -> None:
    for k in sahne.konum.values():
        ax.plot([k.dogu, k.dogu], [k.kuzey, k.kuzey], [k.kot, k.kot - k.derinlik], color="#1F4E79", linewidth=1.2)


def _deneyler(ax, sahne: Sahne, secenek: Secenek, bilgi: list[Bilgi]) -> list[str]:
    grup: dict[str, list[tuple[float, float, float, str]]] = {}
    for d in sahne.saha.deneyler:
        if not d.cizilir or not _deney_acik(d.tur, secenek):
            continue
        k = sahne.konum.get(d.sondaj)
        der = d.orta_derinlik()
        if k is None or der is None:
            continue
        grup.setdefault(d.tur, []).append((k.dogu, k.kuzey, k.kot - der, deney_metni(d), d.supheli))
    for tur, noktalar in grup.items():
        ax.scatter(
            [p[0] for p in noktalar],
            [p[1] for p in noktalar],
            [p[2] for p in noktalar],
            c=deney_rengi(tur),
            marker=deney_sembol(tur),
            s=42,
            depthshade=False,
            edgecolors=["#A32020" if p[4] else "white" for p in noktalar],
            linewidths=[1.3 if p[4] else 0.4 for p in noktalar],
        )
        for x, y, z, metin, _sup in noktalar:
            bilgi.append(Bilgi(x, y, z, metin))
    return list(grup)


def _yass_isaret(ax, sahne: Sahne, bilgi: list[Bilgi]) -> None:
    xs, ys, zs = [], [], []
    for s in sahne.saha.sondajlar:
        k = sahne.konum.get(s.no)
        if k is None or s.yass_m is None or s.yass_haric:
            continue
        z = k.kot - float(s.yass_m)
        xs.append(k.dogu)
        ys.append(k.kuzey)
        zs.append(z)
        isaret = "? " if "YASS" in s.supheli_alanlar else ""
        guven = s.guven.get("YASS")
        guven_yazi = f"\nGüven: {tr_sayi(guven, 0)}" if guven is not None and isaret else ""
        bilgi.append(Bilgi(
            k.dogu, k.kuzey, z,
            f"{isaret}{s.no} · YASS\nDerinlik: {tr_sayi(s.yass_m)} m\nKot: {tr_sayi(z)} m{guven_yazi}",
        ))
    if xs:
        ax.scatter(xs, ys, zs, c="#1D6A96", marker="_", s=80, depthshade=False)


def _jeofizik(ax, fig, sahne: Sahne, bilgi: list[Bilgi]) -> None:
    degerler = []
    parcalar = []
    for hat in sahne.jeofizik:
        pts = list(hat.noktalar)
        if len(pts) == 1:
            e, n, kot = pts[0]
            pts = [pts[0], (e + sahne.yaricap * 1.4, n, kot)]
        if len(pts) >= 2:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], [p[2] for p in pts], color="#333333", linewidth=1)
        dilimler = [d for d in hat.dilimler if d.istasyon is None] or hat.dilimler
        kayma = sahne.yaricap * 2.6
        for i in range(len(pts) - 1):
            p1, p2 = pts[i], pts[i + 1]
            dx, dy = p2[0] - p1[0], p2[1] - p1[1]
            uzun = math.hypot(dx, dy) or 1.0
            ox, oy = -dy / uzun * kayma, dx / uzun * kayma
            q1 = (p1[0] + ox, p1[1] + oy, p1[2])
            q2 = (p2[0] + ox, p2[1] + oy, p2[2])
            for dil in dilimler:
                deger = dil.vs if dil.vs is not None else dil.vp if dil.vp is not None else dil.ozdirenc
                if deger is None:
                    continue
                quad = [
                    (q1[0], q1[1], q1[2] - dil.ust),
                    (q2[0], q2[1], q2[2] - dil.ust),
                    (q2[0], q2[1], q2[2] - dil.alt),
                    (q1[0], q1[1], q1[2] - dil.alt),
                ]
                degerler.append(deger)
                parcalar.append((quad, deger, hat, dil))
    _jeo_etiket(ax, sahne, bilgi)
    if not parcalar:
        return
    vmin, vmax = min(degerler), max(degerler)
    if abs(vmax - vmin) < 1e-9:
        vmax = vmin + 1
    vs_var = any(d.vs is not None for h in sahne.jeofizik for d in h.dilimler)
    cmap = "viridis" if vs_var else "plasma"
    norm = Normalize(vmin=vmin, vmax=vmax)
    harita = ScalarMappable(norm=norm, cmap=cmap)
    yuzler, renkler = [], []
    for quad, deger, hat, dil in parcalar:
        yuzler.append(quad)
        renkler.append(harita.to_rgba(deger, alpha=0.42))
        orta = (
            (quad[0][0] + quad[1][0]) / 2,
            (quad[0][1] + quad[1][1]) / 2,
            (quad[0][2] + quad[3][2]) / 2,
        )
        baslik = f"{hat.ad} · {hat.yontem}"
        if dil.supheli:
            baslik = "? " + baslik
        satir = [baslik, f"{tr_sayi(dil.ust)}–{tr_sayi(dil.alt)} m"]
        if dil.guven:
            satir.append(dil.guven)
        if dil.notlar:
            satir.append(dil.notlar)
        if dil.vs is not None:
            satir.append(f"Vs: {tr_sayi(dil.vs, 0)} m/s")
        if dil.vp is not None:
            satir.append(f"Vp: {tr_sayi(dil.vp, 0)} m/s")
        if dil.ozdirenc is not None:
            satir.append(f"Özdirenç: {tr_sayi(dil.ozdirenc, 1)} ohm·m")
        bilgi.append(Bilgi(orta[0], orta[1], orta[2], "\n".join(satir)))
    ax.add_collection3d(Poly3DCollection(yuzler, facecolors=renkler, edgecolors="none"))
    harita.set_array([])
    fig.colorbar(harita, ax=ax, shrink=0.55, pad=0.02, label="Vs (m/s)" if vs_var else "Özdirenç (ohm·m)")


def _jeo_etiket(ax, sahne: Sahne, bilgi: list[Bilgi]) -> None:
    """Vs30 ve derinliği olmayan değerler katman değil; eksenin köşesinde yazılır."""
    satirlar = []
    for hat in sahne.jeofizik:
        if not hat.etiket:
            continue
        satirlar.append(hat.etiket)
        if hat.noktalar:
            x, y, z = hat.noktalar[0]
            bilgi.append(Bilgi(x, y, z, f"{hat.ad}\n{hat.etiket}"))
    if not satirlar:
        return
    ax.text2D(
        0.01, 0.01, "\n".join(satirlar),
        transform=ax.transAxes, fontsize=8, color="#5C3D8F", va="bottom", ha="left",
    )


def _adlar(ax, sahne: Sahne) -> None:
    for k in sahne.konum.values():
        sondaj = _sondaj(sahne, k.no)
        ad = ("? " if sondaj is not None and sondaj.supheli else "") + k.no
        ax.text(k.dogu, k.kuzey, k.kot + sahne.yaricap * 0.4, ad, fontsize=9, color="#1F4E79", ha="center")


def _eksen_yazilari(ax, sahne: Sahne, abarti: float) -> None:
    if not sahne.konum:
        ax.set_title("Koordinatlı sondaj yok")
        return
    from zeminprofil3d.olcu import sahne_kutusu

    xs, ys, zs = sahne_kutusu(sahne)
    pad_x = max(1.0, 0.08 * (max(xs) - min(xs) + 1))
    pad_y = max(1.0, 0.08 * (max(ys) - min(ys) + 1))
    ax.set_xlim(min(xs) - pad_x, max(xs) + pad_x)
    ax.set_ylim(min(ys) - pad_y, max(ys) + pad_y)
    ax.set_zlim(min(zs) - 0.5, max(zs) + 1.2)
    rx = max(max(xs) - min(xs), 1)
    ry = max(max(ys) - min(ys), 1)
    rz = max(max(zs) - min(zs), 1)
    ax.set_box_aspect((rx, ry, rz * max(1.0, abarti)), zoom=1.1)
    ax.set_xlabel("Y — Doğu (m)", labelpad=6)
    ax.set_ylabel("X — Kuzey (m)", labelpad=6)
    ax.set_zlabel("Kot (m)", labelpad=6)
    baslik = sahne.saha.proje_adi or "3B zemin profili"
    ax.set_title(f"{baslik}\n{sahne.sistem_metni}", fontsize=11, pad=8)
    ax.view_init(elev=24, azim=-58)
    ax.tick_params(labelsize=8)
    for eksen in (ax.xaxis, ax.yaxis, ax.zaxis):
        try:
            eksen.pane.set_facecolor((0.96, 0.97, 0.98, 1))
        except Exception:
            pass


def _yuzey(ax, yuzey, alpha: float) -> None:
    x, y, z = yuzey.x, yuzey.y, yuzey.z
    yuzler = []
    for j in range(len(y) - 1):
        for i in range(len(x) - 1):
            kose = [
                (x[i], y[j], z[j, i]),
                (x[i + 1], y[j], z[j, i + 1]),
                (x[i + 1], y[j + 1], z[j + 1, i + 1]),
                (x[i], y[j + 1], z[j + 1, i]),
            ]
            if any(not np.isfinite(p[2]) for p in kose):
                continue
            yuzler.append(kose)
    if not yuzler:
        return
    renk = mcolors.to_rgba(yuzey.renk, alpha)
    ax.add_collection3d(Poly3DCollection(yuzler, facecolors=renk, edgecolors="none"))


def _silindir(ax, x, y, z0, z1, r, renk: str) -> None:
    if abs(z1 - z0) < 1e-6:
        return
    theta = np.linspace(0, 2 * np.pi, 14)
    zz = np.array([min(z0, z1), max(z0, z1)])
    t, z = np.meshgrid(theta, zz)
    ax.plot_surface(
        x + r * np.cos(t),
        y + r * np.sin(t),
        z,
        color=renk,
        shade=True,
        linewidth=0,
        antialiased=True,
    )


def _katmanlar(sahne: Sahne, no: str):
    return sorted(
        (t for t in sahne.saha.tabakalar if t.sondaj == no and t.cizilir and t.alt_m > t.ust_m),
        key=lambda t: (t.ust_m, t.alt_m),
    )


def _sondaj(sahne: Sahne, no: str):
    for s in sahne.saha.sondajlar:
        if s.no == no:
            return s
    return None


def _deney_acik(tur: str, secenek: Secenek) -> bool:
    return secenek.deneyler is None or tur in secenek.deneyler
