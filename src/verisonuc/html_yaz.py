"""Yazdırılabilir HTML. Pencere bunu kendiliğinden açmaz."""

from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg

from verisonuc.grafik import casagrande_figur, kivam_figur, spt_figur
from verisonuc.katalog import ETIKET
from verisonuc.modeller import Rapor
from verisonuc.degerlendir import sayim_satirlari


def _png(fig) -> str:
    FigureCanvasAgg(fig)
    buf = BytesIO()
    fig.savefig(buf, format="png")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _hucre(metin) -> str:
    s = "" if metin is None else str(metin)
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def html_yaz(yol: str | Path, rapor: Rapor) -> Path:
    yol = Path(yol)
    sayim = "".join(
        f"<tr><td>{_hucre(ad)}</td><td>{n}</td><td>{ns}</td><td>{sup}</td></tr>"
        for _k, ad, n, ns, sup in sayim_satirlari(rapor)
    )
    notlar = "".join(f"<p>{_hucre(n)}</p>" for n in rapor.notlar)
    kontrol = []
    for k, d in rapor.supheli_degerler():
        kontrol.append(
            "<tr class='supheli'>"
            f"<td>{d.sayfa}</td><td>{_hucre(k.deney_adi)}</td><td>{_hucre(k.sondaj)}</td>"
            f"<td>{_hucre(k.derinlik_yazi())}</td><td>{_hucre(d.etiket)}</td>"
            f"<td>? {_hucre(d.gorunen().lstrip('? '))}</td><td>{_hucre(d.neden)}</td></tr>"
        )
    if not kontrol:
        kontrol.append("<tr><td colspan='7'>Şüpheli değer yok.</td></tr>")
    sondaj_blok = []
    for s in rapor.sondajlar() or ["(sondaj adı yok)"]:
        satirlar = []
        for k in rapor.kayitlar:
            if s != "(sondaj adı yok)" and k.sondaj != s:
                continue
            if s == "(sondaj adı yok)" and k.sondaj:
                continue
            ozet = ", ".join(
                f"{ETIKET.get(a, a)}={d.gorunen()} {d.birim}".strip()
                for a, d in k.degerler.items()
            )
            cls = " class='supheli'" if k.supheli else ""
            satirlar.append(
                f"<tr{cls}><td>{_hucre(k.deney_adi)}</td><td>{_hucre(k.derinlik_yazi())}</td>"
                f"<td>{_hucre(ozet)}</td><td>{k.sayfa}</td></tr>"
            )
        sondaj_blok.append(
            f"<h2>{_hucre(s)}</h2><table><tr><th>Deney</th><th>Derinlik</th><th>Değerler</th><th>Sayfa</th></tr>"
            + "".join(satirlar) + "</table>"
        )
    tanin = "".join(
        f"<tr><td>{t.sayfa}</td><td>{_hucre(t.baslik)}</td><td>{_hucre(t.onizleme)}</td></tr>"
        for t in rapor.taninmayan
    ) or "<tr><td colspan='3'>Yok.</td></tr>"
    grafikler = []
    for baslik, fig in (
        ("SPT N — derinlik", spt_figur(rapor)),
        ("w, LL, PL — derinlik", kivam_figur(rapor)),
        ("Casagrande", casagrande_figur(rapor)),
    ):
        grafikler.append(f"<h2>{baslik}</h2><img alt='{baslik}' src='data:image/png;base64,{_png(fig)}'/>")
    proje = _hucre(rapor.proje.get("ad") or rapor.dosya)
    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8"/>
<title>VeriSonuç — {_hucre(rapor.dosya)}</title>
<style>
body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 16px; color: #1f2937; }}
h1 {{ font-size: 20px; color: #1F4E79; }}
table {{ border-collapse: collapse; width: 100%; margin: 8px 0 16px; font-size: 12px; }}
th, td {{ border: 1px solid #d0d7de; padding: 4px 6px; vertical-align: top; }}
th {{ background: #1F4E79; color: white; }}
tr.supheli {{ background: #FDE68A; }}
img {{ max-width: 100%; }}
@page {{ size: A4; margin: 14mm; }}
</style>
</head>
<body>
<h1>VeriSonuç</h1>
<p>{proje}<br/>Dosya: {_hucre(rapor.dosya)} — sayfa {rapor.ilk}–{rapor.son} / {rapor.sayfa_sayisi}</p>
<h2>Değerlendirme</h2>
{notlar}
<h2>Deney sayıları</h2>
<table><tr><th>Deney</th><th>Kayıt</th><th>Sondaj</th><th>Şüpheli</th></tr>{sayim}</table>
<h2>Kontrol edilmeli</h2>
<table><tr><th>Sayfa</th><th>Deney</th><th>Sondaj</th><th>Derinlik</th><th>Parametre</th><th>Değer</th><th>Neden</th></tr>
{''.join(kontrol)}</table>
<h2>Grafikler</h2>
{''.join(grafikler)}
<h2>Sondaj profili</h2>
{''.join(sondaj_blok)}
<h2>Tanınmayan tablolar</h2>
<table><tr><th>Sayfa</th><th>Başlık</th><th>Önizleme</th></tr>{tanin}</table>
</body>
</html>
"""
    yol.write_text(html, encoding="utf-8")
    return yol
