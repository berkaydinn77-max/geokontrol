"""Dışa aktarılan etkileşimli HTML. Plotly.js dosyanın içindedir; tarayıcı kendiliğinden açılmaz."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import plotly.graph_objects as go

from zeminprofil3d.metin import html_kacis, tr_sayi
from zeminprofil3d.schema import Secenek, deney_adi, deney_metni, deney_rengi, katman_rengi
from zeminprofil3d.sahne import Sahne

_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "toImageButtonOptions": {"format": "png", "filename": "zeminprofil3d"},
}


def html_metin(sahne: Sahne, secenek: Secenek | None = None) -> str:
    secenek = secenek or Secenek()
    uc = _figur_3b(sahne, secenek).to_html(include_plotlyjs=True, full_html=False, config=_CONFIG)
    plan = _figur_plan(sahne, secenek).to_html(include_plotlyjs=False, full_html=False, config=_CONFIG)
    return _sayfa(sahne, uc, plan)


def html_kaydet(sahne: Sahne, yol: str | Path, secenek: Secenek | None = None) -> Path:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(html_metin(sahne, secenek), encoding="utf-8")
    return yol


def _figur_3b(sahne: Sahne, secenek: Secenek) -> go.Figure:
    fig = go.Figure()
    if secenek.yuzeyler and sahne.zemin is not None:
        _yuzey_ekle(fig, sahne.zemin, 0.22)
    if secenek.yuzeyler:
        for yuzey in sahne.yuzeyler:
            _yuzey_ekle(fig, yuzey, 0.38)
    if secenek.yass and sahne.yass is not None:
        _yuzey_ekle(fig, sahne.yass, 0.5)
    if secenek.jeofizik:
        _jeofizik_ekle(fig, sahne)
    if secenek.katmanlar:
        _kuyu_ekle(fig, sahne)
    else:
        _eksen_ekle(fig, sahne)
    _deney_ekle(fig, sahne, secenek)
    _ad_ekle(fig, sahne)
    rx, ry, rz = _aralik(sahne)
    adimlar = []
    secili = 2
    for i, abarti in enumerate((1, 2, 3, 4, 5, 6, 8, 10)):
        if abs(abarti - secenek.abarti) < abs((1, 2, 3, 4, 5, 6, 8, 10)[secili] - secenek.abarti):
            secili = i
        adimlar.append(dict(
            method="relayout",
            label=str(abarti),
            args=[{"scene.aspectmode": "manual", "scene.aspectratio": {"x": rx, "y": ry, "z": rz * abarti}}],
        ))
    fig.update_layout(
        title=f"{sahne.saha.proje_adi or '3B zemin profili'}<br><sup>{html_kacis(sahne.sistem_metni)}</sup>",
        legend=dict(itemsizing="constant", font=dict(size=11)),
        margin=dict(l=0, r=0, t=60, b=40),
        paper_bgcolor="white",
        scene=dict(
            xaxis_title="Y — Doğu (m)",
            yaxis_title="X — Kuzey (m)",
            zaxis_title="Kot (m)",
            aspectmode="manual",
            aspectratio=dict(x=rx, y=ry, z=rz * max(1.0, secenek.abarti)),
            camera=dict(eye=dict(x=1.55, y=-1.75, z=0.85)),
        ),
        sliders=[dict(
            active=secili,
            pad={"t": 20},
            currentvalue={"prefix": "Düşey abartı: "},
            steps=adimlar,
        )],
    )
    return fig


def _figur_plan(sahne: Sahne, secenek: Secenek) -> go.Figure:
    fig = go.Figure()
    if secenek.jeofizik:
        for hat in sahne.jeofizik:
            if not hat.noktalar:
                continue
            fig.add_trace(go.Scatter(
                x=[p[0] for p in hat.noktalar],
                y=[p[1] for p in hat.noktalar],
                mode="lines+markers",
                name=f"{hat.ad} ({hat.yontem})",
            ))
    if sahne.konum:
        xs = [k.dogu for k in sahne.konum.values()]
        ys = [k.kuzey for k in sahne.konum.values()]
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="markers+text",
            text=list(sahne.konum),
            textposition="top right",
            marker=dict(
                size=12,
                color=[k.kot for k in sahne.konum.values()],
                colorscale="Earth",
                colorbar=dict(title="Kot (m)"),
                line=dict(width=1, color="#1F4E79"),
            ),
            name="Sondaj",
            hovertext=[
                f"{k.no}<br>Kot: {tr_sayi(k.kot)} m<br>Y: {tr_sayi(k.ham_dogu)} m<br>X: {tr_sayi(k.ham_kuzey)} m"
                for k in sahne.konum.values()
            ],
            hoverinfo="text",
        ))
    fig.update_layout(
        title="Plan",
        xaxis_title="Y — Doğu (m)",
        yaxis_title="X — Kuzey (m)",
        yaxis_scaleanchor="x",
        paper_bgcolor="white",
        height=520,
    )
    return fig


def _kuyu_ekle(fig: go.Figure, sahne: Sahne) -> None:
    gosterilen = set()
    for s in sahne.saha.sondajlar:
        k = sahne.konum.get(s.no)
        if k is None:
            continue
        katman = sorted(
            (t for t in sahne.saha.tabakalar if t.sondaj == s.no and t.alt_m > t.ust_m),
            key=lambda t: t.ust_m,
        )
        if not katman and k.derinlik > 0:
            _tup(fig, k.dogu, k.kuzey, k.kot, k.kot - k.derinlik, sahne.yaricap, "#C8C8C8", "Sondaj", "Sondaj", False, f"{s.no}")
        for t in katman:
            ad = t.birim or t.sinif or "Tabaka"
            ilk = ad not in gosterilen
            gosterilen.add(ad)
            metin = (
                f"<b>{html_kacis(s.no)} · {html_kacis(ad)}</b><br>"
                f"{html_kacis(t.tanim)}<br>USCS: {html_kacis(t.sinif or '—')}<br>"
                f"{tr_sayi(t.ust_m)}–{tr_sayi(t.alt_m)} m"
            )
            _tup(
                fig, k.dogu, k.kuzey, k.kot - t.ust_m, k.kot - t.alt_m,
                sahne.yaricap, katman_rengi(t), ad, ad, ilk, metin,
            )


def _tup(fig, x, y, z0, z1, r, renk, ad, grup, lejant, metin) -> None:
    if abs(z1 - z0) < 1e-6:
        return
    n = 12
    xs, ys, zs = [], [], []
    for z in (min(z0, z1), max(z0, z1)):
        for i in range(n):
            aci = 2 * math.pi * i / n
            xs.append(x + r * math.cos(aci))
            ys.append(y + r * math.sin(aci))
            zs.append(z)
    ii, jj, kk = [], [], []
    for i in range(n):
        j = (i + 1) % n
        ii += [i, j]
        jj += [j, n + j]
        kk += [n + i, n + i]
    fig.add_trace(go.Mesh3d(
        x=xs, y=ys, z=zs, i=ii, j=jj, k=kk,
        color=renk, opacity=1, flatshading=True, name=ad, legendgroup=grup,
        showlegend=lejant, hovertext=metin, hoverinfo="text",
    ))


def _eksen_ekle(fig, sahne: Sahne) -> None:
    for k in sahne.konum.values():
        fig.add_trace(go.Scatter3d(
            x=[k.dogu, k.dogu], y=[k.kuzey, k.kuzey], z=[k.kot, k.kot - k.derinlik],
            mode="lines", line=dict(color="#1F4E79", width=4), name=k.no, showlegend=False,
            hoverinfo="skip",
        ))


def _deney_ekle(fig, sahne: Sahne, secenek: Secenek) -> None:
    grup: dict[str, list] = {}
    for d in sahne.saha.deneyler:
        if secenek.deneyler is not None and d.tur not in secenek.deneyler:
            continue
        k = sahne.konum.get(d.sondaj)
        der = d.orta_derinlik()
        if k is None or der is None:
            continue
        grup.setdefault(d.tur, []).append((k.dogu, k.kuzey, k.kot - der, deney_metni(d).replace("\n", "<br>")))
    for tur, noktalar in grup.items():
        fig.add_trace(go.Scatter3d(
            x=[p[0] for p in noktalar],
            y=[p[1] for p in noktalar],
            z=[p[2] for p in noktalar],
            mode="markers",
            name=deney_adi(tur),
            legendgroup=tur,
            marker=dict(size=5, color=deney_rengi(tur)),
            hovertext=[html_kacis(p[3]).replace("&lt;br&gt;", "<br>") for p in noktalar],
            hoverinfo="text",
        ))


def _ad_ekle(fig, sahne: Sahne) -> None:
    if not sahne.konum:
        return
    fig.add_trace(go.Scatter3d(
        x=[k.dogu for k in sahne.konum.values()],
        y=[k.kuzey for k in sahne.konum.values()],
        z=[k.kot + sahne.yaricap * 0.35 for k in sahne.konum.values()],
        mode="text",
        text=list(sahne.konum),
        textfont=dict(size=12, color="#1F4E79"),
        showlegend=False,
        hoverinfo="skip",
    ))


def _yuzey_ekle(fig, yuzey, opacity: float) -> None:
    fig.add_trace(go.Surface(
        x=yuzey.x, y=yuzey.y, z=yuzey.z,
        surfacecolor=np.zeros_like(yuzey.z, dtype=float),
        colorscale=[[0, yuzey.renk], [1, yuzey.renk]],
        showscale=False, opacity=opacity, name=yuzey.ad,
        hovertemplate=f"{html_kacis(yuzey.ad)}<br>Kot: %{{z:.2f}} m<extra></extra>",
    ))


def _jeofizik_ekle(fig, sahne: Sahne) -> None:
    for hat in sahne.jeofizik:
        if len(hat.noktalar) >= 2:
            fig.add_trace(go.Scatter3d(
                x=[p[0] for p in hat.noktalar],
                y=[p[1] for p in hat.noktalar],
                z=[p[2] for p in hat.noktalar],
                mode="lines+markers",
                name=f"{hat.ad} ({hat.yontem})",
                line=dict(color="#333333", width=4),
                marker=dict(size=3),
            ))
        if hat.etiket and hat.noktalar:
            p = hat.noktalar[0]
            fig.add_trace(go.Scatter3d(
                x=[p[0]], y=[p[1]], z=[p[2]],
                mode="text",
                text=[hat.etiket.replace("\n", "<br>")],
                name=f"{hat.ad} değer",
                textposition="top center",
                showlegend=False,
            ))


def _aralik(sahne: Sahne) -> tuple[float, float, float]:
    if not sahne.konum:
        return 1, 1, 1
    from zeminprofil3d.olcu import sahne_kutusu

    xs, ys, zs = sahne_kutusu(sahne)
    return max(max(xs) - min(xs), 1), max(max(ys) - min(ys), 1), max(max(zs) - min(zs), 1)


def _sayfa(sahne: Sahne, uc: str, plan: str) -> str:
    uyar = "".join(f"<li>{html_kacis(u)}</li>" for u in sahne.uyarilar[:12])
    uyari_html = f"<ul>{uyar}</ul>" if uyar else ""
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>ZeminProfil3D — {html_kacis(sahne.saha.proje_adi or "profil")}</title>
<style>
body {{ font-family: "Segoe UI", sans-serif; margin: 16px; color: #1a1a1a; }}
h1 {{ color: #1F4E79; font-size: 22px; }}
p {{ max-width: 920px; }}
</style>
</head>
<body>
<h1>ZeminProfil3D — {html_kacis(sahne.saha.proje_adi or "3B profil")}</h1>
<p>Sol tuşla döndürün, tekerlekle yakınlaştırın, lejanttan katmanı gizleyin.
Düşey abartı alttaki kaydırıcıdadır. Y doğudur, X kuzeydir.
PNG için sağ üstteki kamera simgesini kullanın. Bu dosya internetsiz açılır.</p>
{uyari_html}
{uc}
{plan}
</body>
</html>
"""
