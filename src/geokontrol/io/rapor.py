"""HTML, Excel ve PDF kontrol raporu. Metinler Türkçedir."""

from __future__ import annotations

import html
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from geokontrol import __version__
from geokontrol.sonuc import DURUM_GECTI, DURUM_KALDI, DURUM_UYARI, Kalem, tr_sayi
from geokontrol.yazi import font_yolu

_RENK = {
    DURUM_GECTI: "#1B7F4E",
    DURUM_UYARI: "#8A6D1B",
    DURUM_KALDI: "#A32020",
    "BİLGİ": "#1F4E79",
}


def _h(deger) -> str:
    if deger is None or deger == "":
        return "—"
    if isinstance(deger, float):
        return html.escape(tr_sayi(deger))
    return html.escape(str(deger))


def _kalem_satiri(k: Kalem, rozet) -> str:
    ara = ", ".join(f"{a}={tr_sayi(b) if isinstance(b, float) else b}" for a, b in list(k.ara.items())[:8])
    varsay = " ".join(v for v in k.varsayimlar if v)
    sayfa = f"s. {k.sayfa}" if getattr(k, "sayfa", None) else "—"
    girdi = getattr(k, "girdi_notu", "") or ""
    return (
        "<tr>"
        f"<td>{rozet(k.durum)}</td>"
        f"<td><strong>{_h(k.ad)}</strong><div class='kod'>{_h(k.kod)}</div></td>"
        f"<td>{_h(k.hesap)} {_h(k.birim) if k.birim and k.birim != '—' else ''}</td>"
        f"<td>{_h(k.rapor)}</td>"
        f"<td>{_h(k.fark_yuzde) if k.fark_yuzde is not None else '—'}</td>"
        f"<td>{_h(sayfa)}</td>"
        f"<td class='kaynak'>{_h(k.kaynak)}<div class='formul'>{_h(k.formul)}</div>"
        f"<div class='not'>{_h(k.not_)} {html.escape(varsay)} {html.escape(girdi)}</div>"
        f"<div class='not'>{html.escape(ara)}</div></td>"
        "</tr>"
    )


def _html_basliklar(agac, rozet) -> str:
    from geokontrol.baslik import duz_liste

    def blok(baslik, derinlik: int) -> str:
        satirlar = "".join(_kalem_satiri(k, rozet) for k in baslik.kalemler)
        ic = "".join(blok(c, derinlik + 1) for c in baslik.cocuklar)
        tablo = ""
        if satirlar:
            tablo = (
                "<table><thead><tr>"
                "<th>Durum</th><th>Kontrol</th><th>GeoKontrol</th><th>Raporda</th>"
                "<th>Fark %</th><th>Sayfa</th><th>Yönetmelik ve formül</th>"
                "</tr></thead><tbody>"
                + satirlar
                + "</tbody></table>"
            )
        bas = html.escape(baslik.tam_ad if baslik.numara else baslik.ad)
        sayfa = f" · s. {baslik.sayfa}" if baslik.sayfa else ""
        return (
            f"<details {'open' if derinlik < 2 else ''}>"
            f"<summary><h2 style='display:inline'>{bas}</h2>{html.escape(sayfa)}</summary>"
            f"{tablo}{ic}</details>"
        )

    parca = [blok(b, 1) for b in agac.kokler]
    parca.append(blok(agac.eksik, 1))
    parca.append(blok(agac.disari, 1))
    # duz_liste imported so export HTML still mentions every durum via rows
    _ = duz_liste
    return "".join(parca)


def html_yaz(yol: str | Path, kalemler: list[Kalem], proje: dict | None = None, agac=None) -> Path:
    yol = Path(yol)
    proje = proje or {}
    say = {}
    for k in kalemler:
        say[k.durum] = say.get(k.durum, 0) + 1
    grup: dict[str, list[Kalem]] = {}
    for k in kalemler:
        grup.setdefault(k.modul, []).append(k)

    def rozet(durum: str) -> str:
        renk = _RENK.get(durum, "#333")
        return f'<span class="rozet" style="background:{renk}">{html.escape(durum)}</span>'

    if agac is not None and getattr(agac, "kokler", None):
        govde = _html_basliklar(agac, rozet)
        ozet = " · ".join(f"{d}: {n}" for d, n in say.items())
        baslik = html.escape(str(proje.get("proje_adi") or "Geoteknik rapor kontrolü"))
        belge = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8"/>
<title>GEOKONTROL — {baslik}</title>
<style>
body {{ font-family: "Segoe UI", sans-serif; margin: 2rem; color: #1a1a1a; }}
h1 {{ color: #1F4E79; margin-bottom: 0.2rem; }}
table {{ border-collapse: collapse; width: 100%; margin: 0.5rem 0 1.5rem; }}
th, td {{ border: 1px solid #d0d7e2; padding: 0.45rem 0.5rem; vertical-align: top; font-size: 0.92rem; }}
th {{ background: #1F4E79; color: white; text-align: left; }}
.rozet {{ color: white; padding: 0.15rem 0.4rem; border-radius: 4px; font-size: 0.78rem; white-space: nowrap; }}
.kod, .formul, .not {{ color: #555; font-size: 0.8rem; margin-top: 0.2rem; }}
.kaynak {{ max-width: 36rem; }}
.uyari {{ background: #fff8e8; border-left: 4px solid #8A6D1B; padding: 0.6rem 0.8rem; }}
details {{ margin: 0.4rem 0 0.4rem 0.6rem; }}
summary {{ cursor: pointer; }}
</style>
</head>
<body>
<h1>GEOKONTROL</h1>
<p>Geoteknik etüt raporu hesap kontrolü · sürüm {html.escape(__version__)} · rapor başlık sırası</p>
<p><strong>{baslik}</strong></p>
<p>{html.escape(ozet)}</p>
<p class="uyari">Bu çıktı bir hesap kontrolüdür; zemin etüdünün veya temel tasarımının yerine geçmez.
Sorumluluk raporu imzalayan mühendistedir. Esas kaynak TBDY 2018 ve Bakanlık düzenlemeleridir.
Sayı verilmeyen adımlarda TS EN 1997-1 (Eurocode 7) kullanılmıştır.</p>
{govde}
</body>
</html>
"""
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(belge, encoding="utf-8")
        return yol

    bloklar = []
    for modul, liste in grup.items():
        satirlar = []
        for k in liste:
            ara = ", ".join(f"{a}={tr_sayi(b) if isinstance(b, float) else b}" for a, b in list(k.ara.items())[:8])
            varsay = " ".join(v for v in k.varsayimlar if v)
            satirlar.append(
                "<tr>"
                f"<td>{rozet(k.durum)}</td>"
                f"<td><strong>{_h(k.ad)}</strong><div class='kod'>{_h(k.kod)}</div></td>"
                f"<td>{_h(k.hesap)} {_h(k.birim) if k.birim and k.birim != '—' else ''}</td>"
                f"<td>{_h(k.rapor)}</td>"
                f"<td>{_h(k.fark_yuzde) if k.fark_yuzde is not None else '—'}</td>"
                f"<td>{_h(k.tolerans)}</td>"
                f"<td class='kaynak'>{_h(k.kaynak)}<div class='formul'>{_h(k.formul)}</div>"
                f"<div class='not'>{_h(k.not_)} {html.escape(varsay)}</div>"
                f"<div class='not'>{html.escape(ara)}</div></td>"
                "</tr>"
            )
        bloklar.append(
            f"<section><h2>{html.escape(modul)}</h2>"
            "<table><thead><tr>"
            "<th>Durum</th><th>Kontrol</th><th>Hesap</th><th>Rapor / sınır</th>"
            "<th>Fark %</th><th>Tolerans</th><th>Kaynak ve formül</th>"
            "</tr></thead><tbody>"
            + "".join(satirlar)
            + "</tbody></table></section>"
        )
    ozet = " · ".join(f"{d}: {n}" for d, n in say.items())
    baslik = html.escape(str(proje.get("proje_adi") or "Geoteknik rapor kontrolü"))
    belge = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8"/>
<title>GEOKONTROL — {baslik}</title>
<style>
body {{ font-family: "Segoe UI", sans-serif; margin: 2rem; color: #1a1a1a; }}
h1 {{ color: #1F4E79; margin-bottom: 0.2rem; }}
table {{ border-collapse: collapse; width: 100%; margin: 0.5rem 0 1.5rem; }}
th, td {{ border: 1px solid #d0d7e2; padding: 0.45rem 0.5rem; vertical-align: top; font-size: 0.92rem; }}
th {{ background: #1F4E79; color: white; text-align: left; }}
.rozet {{ color: white; padding: 0.15rem 0.4rem; border-radius: 4px; font-size: 0.78rem; white-space: nowrap; }}
.kod, .formul, .not {{ color: #555; font-size: 0.8rem; margin-top: 0.2rem; }}
.kaynak {{ max-width: 36rem; }}
.uyari {{ background: #fff8e8; border-left: 4px solid #8A6D1B; padding: 0.6rem 0.8rem; }}
</style>
</head>
<body>
<h1>GEOKONTROL</h1>
<p>Geoteknik etüt raporu hesap kontrolü · sürüm {html.escape(__version__)}</p>
<p><strong>{baslik}</strong></p>
<p>{html.escape(ozet)}</p>
<p class="uyari">Bu çıktı bir hesap kontrolüdür; zemin etüdünün veya temel tasarımının yerine geçmez.
Sorumluluk raporu imzalayan mühendistedir. Esas kaynak TBDY 2018 ve Bakanlık düzenlemeleridir.
Sayı verilmeyen adımlarda TS EN 1997-1 (Eurocode 7) kullanılmıştır. Ders kitabı yöntemleri
karşılaştırma kalemidir ve her satırda kaynak yazılıdır.</p>
{''.join(bloklar)}
</body>
</html>
"""
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(belge, encoding="utf-8")
    return yol


def excel_yaz(yol: str | Path, kalemler: list[Kalem]) -> Path:
    yol = Path(yol)
    wb = Workbook()
    ws = wb.active
    ws.title = "Kontrol"
    baslik = ["Durum", "Modül", "Kod", "Kontrol", "Hesap", "Birim", "Rapor / sınır",
              "Fark %", "Tolerans", "Esas mı", "Kaynak türü", "Kaynak", "Formül", "Not"]
    for c, ad in enumerate(baslik, 1):
        hucre = ws.cell(1, c, ad)
        hucre.font = Font(color="FFFFFF", bold=True)
        hucre.fill = PatternFill("solid", fgColor="1F4E79")
    renk = {
        DURUM_GECTI: "C6EFCE",
        DURUM_UYARI: "FFF2CC",
        DURUM_KALDI: "F8CBAD",
        "BİLGİ": "D6E3F0",
    }
    for r, k in enumerate(kalemler, start=2):
        degerler = [
            k.durum, k.modul, k.kod, k.ad, k.hesap, k.birim, k.rapor, k.fark_yuzde,
            k.tolerans, "evet" if k.esas else "hayir", k.kaynak_turu, k.kaynak,
            k.formul, k.not_,
        ]
        for c, deger in enumerate(degerler, 1):
            hucre = ws.cell(r, c, deger)
            hucre.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 1).fill = PatternFill("solid", fgColor=renk.get(k.durum, "FFFFFF"))
    ws.auto_filter.ref = f"A1:N{1 + len(kalemler)}"
    ws.freeze_panes = "A2"
    genislikler = [22, 16, 22, 42, 14, 12, 16, 12, 18, 12, 14, 70, 55, 40]
    for i, g in enumerate(genislikler, 1):
        ws.column_dimensions[get_column_letter(i)].width = g
    yol.parent.mkdir(parents=True, exist_ok=True)
    wb.save(yol)
    return yol


def pdf_yaz(yol: str | Path, kalemler: list[Kalem], proje: dict | None = None) -> Path:
    from fpdf import FPDF

    yol = Path(yol)
    proje = proje or {}
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_font("DejaVu", "", str(font_yolu(False)))
    pdf.add_font("DejaVu", "B", str(font_yolu(True)))
    pdf.add_page()
    def satir(yukseklik, yazi, boyut=9, kalin=False):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("DejaVu", "B" if kalin else "", boyut)
        pdf.multi_cell(pdf.epw, yukseklik, yazi)

    satir(8, "GEOKONTROL — hesap kontrol raporu", 16, True)
    satir(6, str(proje.get("proje_adi") or ""), 10, False)
    pdf.ln(2)
    satir(
        5,
        "Bu belge hesap kontrolüdür; etüt raporunun yerine geçmez. "
        "Her satırın kaynağı ayrıca HTML raporda tam formülle verilir.",
    )
    pdf.ln(2)
    for k in kalemler:
        hesap = tr_sayi(k.hesap) if isinstance(k.hesap, float) else (k.hesap if k.hesap is not None else "—")
        rapor = tr_sayi(k.rapor) if isinstance(k.rapor, float) else (k.rapor if k.rapor is not None else "—")
        satir(5, f"{k.durum}  {k.ad}", 9, True)
        satir(4, f"Hesap: {hesap} {k.birim or ''}    Rapor/sınır: {rapor}", 8, False)
        kaynak = k.kaynak or ""
        if len(kaynak) > 500:
            kaynak = kaynak[:500] + "…"
        satir(4, f"Kaynak: {kaynak}", 8, False)
        pdf.ln(1)
    yol.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(yol))
    return yol
