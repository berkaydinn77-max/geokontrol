"""Üç temel grafik. Figure nesnesi döner; pencere ve HTML aynı şekli kullanır."""

from __future__ import annotations

from matplotlib.figure import Figure

from verisonuc.modeller import Rapor

_RENK = ["#1F4E79", "#B45309", "#047857", "#7C3AED", "#BE123C", "#0F766E", "#92400E"]


def _grup(rapor: Rapor, deney: str, alan: str):
    seri: dict[str, list[tuple[float, float]]] = {}
    for k in rapor.kayitlar:
        if k.deney != deney or k.sondaj is None:
            continue
        d = k.degerler.get(alan)
        z = k.grafik_derinlik()
        if d is None or z is None or isinstance(d.deger, str) or d.deger is None:
            continue
        seri.setdefault(k.sondaj, []).append((z, float(d.deger)))
    return seri


def _derinlik_eksen(ax, baslik: str, x_ad: str) -> None:
    ax.set_title(baslik)
    ax.set_ylabel("Derinlik (m)")
    ax.set_xlabel(x_ad)
    ax.invert_yaxis()
    ax.grid(True, linestyle=":", alpha=0.6)


def _bos(fig: Figure, mesaj: str) -> Figure:
    ax = fig.add_subplot(111)
    ax.axis("off")
    ax.text(0.5, 0.5, mesaj, ha="center", va="center", fontsize=11, wrap=True)
    return fig


def spt_figur(rapor: Rapor) -> Figure:
    fig = Figure(figsize=(6.2, 4.4), dpi=100)
    seri = _grup(rapor, "spt", "n")
    if not seri:
        return _bos(fig, "SPT-N için yeterli sayı okunmadı.")
    ax = fig.add_subplot(111)
    for i, (sondaj, noktalar) in enumerate(seri.items()):
        noktalar.sort()
        ax.plot(
            [n for _z, n in noktalar], [z for z, _n in noktalar],
            marker="o", color=_RENK[i % len(_RENK)], label=f"{sondaj} N",
        )
    n60 = _grup(rapor, "spt", "n60")
    for i, (sondaj, noktalar) in enumerate(n60.items()):
        noktalar.sort()
        ax.plot(
            [n for _z, n in noktalar], [z for z, _n in noktalar],
            marker="x", linestyle="--", color=_RENK[i % len(_RENK)], label=f"{sondaj} N60",
        )
    _derinlik_eksen(ax, "SPT N — derinlik", "N (darbe)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig


def kivam_figur(rapor: Rapor) -> Figure:
    fig = Figure(figsize=(6.2, 4.4), dpi=100)
    var = False
    ax = fig.add_subplot(111)
    for alan, isaret, ad in (("w", "o", "w"), ("ll", "s", "LL"), ("pl", "^", "PL")):
        deney = "su" if alan == "w" else "atterberg"
        seri = _grup(rapor, deney, alan)
        for i, (sondaj, noktalar) in enumerate(seri.items()):
            var = True
            noktalar.sort()
            ax.plot(
                [v for _z, v in noktalar], [z for z, _v in noktalar],
                marker=isaret, color=_RENK[i % len(_RENK)], label=f"{sondaj} {ad}",
            )
    if not var:
        return _bos(fig, "Su muhtevası veya LL/PL için yeterli sayı okunmadı.")
    _derinlik_eksen(ax, "w, LL, PL — derinlik", "%")
    ax.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    return fig


def casagrande_figur(rapor: Rapor) -> Figure:
    fig = Figure(figsize=(6.2, 4.6), dpi=100)
    noktalar: dict[str, list[tuple[float, float]]] = {}
    for k in rapor.kayitlar:
        if k.deney != "atterberg":
            continue
        ll = k.degerler.get("ll")
        pi = k.degerler.get("pi")
        if not ll or not pi or isinstance(ll.deger, str) or isinstance(pi.deger, str):
            continue
        if ll.deger is None or pi.deger is None:
            continue
        noktalar.setdefault(k.sondaj or "?", []).append((float(ll.deger), float(pi.deger)))
    if not noktalar:
        return _bos(fig, "Casagrande grafiği için LL ve PI okunmadı.")
    ax = fig.add_subplot(111)
    ll_x = list(range(0, 101, 2))
    ax.plot(ll_x, [0.73 * (x - 20) for x in ll_x], color="#111827", label="A çizgisi")
    ax.plot(ll_x, [0.9 * (x - 8) for x in ll_x], color="#6B7280", linestyle="--", label="U çizgisi")
    ax.axvline(50, color="#9CA3AF", linestyle=":")
    ax.axhline(4, color="#D1D5DB", linestyle=":", linewidth=0.8)
    ax.axhline(7, color="#D1D5DB", linestyle=":", linewidth=0.8)
    for i, (sondaj, cift) in enumerate(noktalar.items()):
        ax.scatter(
            [a for a, _b in cift], [b for _a, b in cift],
            color=_RENK[i % len(_RENK)], label=sondaj, zorder=3,
        )
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 70)
    ax.set_xlabel("LL (%)")
    ax.set_ylabel("PI (%)")
    ax.set_title("Casagrande plastisite grafiği")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig
