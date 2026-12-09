"""Komut satırı. Kullanıcıya görünen bütün metinler Türkçedir."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from geokontrol import __version__
from geokontrol.io.excel import oku, sablon_yaz
from geokontrol.io.pdf_oku import oku_geoteknik, oku_veri_raporu


def _pdf_veri(geoteknik: str, veri_pdf: str | None, ocr: bool) -> dict:
    veri = oku_geoteknik(geoteknik, ocr=ocr)
    if veri_pdf:
        ham = oku_veri_raporu(veri_pdf, ocr=ocr)
        for anahtar in ("veri_spt", "veri_lab", "veri_vs", "veri_yass"):
            veri[anahtar] = ham.get(anahtar) or []
    return veri
from geokontrol.io.rapor import excel_yaz, html_yaz, pdf_yaz
from geokontrol.motor import kontrol_et, ozet
from geokontrol.ornek import ornek_veri
from geokontrol.sonuc import DURUM_KALDI


def _yazdir(kalemler):
    say = ozet(kalemler)
    print("GEOKONTROL özeti")
    for durum, adet in say.items():
        print(f"  {durum}: {adet}")
    kalan = [k for k in kalemler if k.durum == DURUM_KALDI]
    if kalan:
        print("Kalan maddeler:")
        for k in kalan[:20]:
            print(f"  - {k.modul}: {k.ad}")
        if len(kalan) > 20:
            print(f"  … ve {len(kalan) - 20} madde daha (rapora bakın).")


def _raporla(veri: dict, html: Path | None, excel: Path | None, pdf: Path | None) -> int:
    kalemler = kontrol_et(veri)
    if not kalemler:
        print("Kontrol edilecek dolu bir hesap satırı bulunamadı. Şablonu doldurun.")
        return 1
    proje = veri.get("proje") or {}
    if html:
        html_yaz(html, kalemler, proje)
        print(f"HTML rapor: {html}")
    if excel:
        excel_yaz(excel, kalemler)
        print(f"Excel rapor: {excel}")
    if pdf:
        pdf_yaz(pdf, kalemler, proje)
        print(f"PDF rapor: {pdf}")
    _yazdir(kalemler)
    return 2 if any(k.durum == DURUM_KALDI for k in kalemler) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="geokontrol",
        description="Türk geoteknik etüt raporu hesap kontrolü (TBDY 2018, tebliğ, kazı yönetmeliği, TS EN 1997-1).",
    )
    parser.add_argument("--surum", action="version", version=f"geokontrol {__version__}")
    alt = parser.add_subparsers(dest="komut", required=True)

    p_sablon = alt.add_parser("sablon", help="Boş Excel şablonu üretir")
    p_sablon.add_argument("-o", "--cikti", default="sablon.xlsx")

    p_pdf = alt.add_parser("pdf", help="PDF raporundan şablon doldurur (tahmin, sarı hücre)")
    p_pdf.add_argument("rapor", nargs="?", help="Yalnızca geoteknik PDF (eski kullanım)")
    p_pdf.add_argument("--geoteknik", help="Geoteknik rapor PDF")
    p_pdf.add_argument("--veri", dest="veri_pdf", help="Veri raporu PDF")
    p_pdf.add_argument("--ocr", action="store_true", help="Metni az sayfalarda Türkçe Tesseract OCR")
    p_pdf.add_argument("-o", "--cikti", default="pdf_sablon.xlsx")

    p_kon = alt.add_parser("kontrol", help="Excel veya PDF çiftini kontrol eder")
    p_kon.add_argument("veri", nargs="?", help="Doldurulmuş Excel")
    p_kon.add_argument("--geoteknik", help="Geoteknik rapor PDF")
    p_kon.add_argument("--veri", dest="veri_pdf", help="Veri raporu PDF")
    p_kon.add_argument("--ocr", action="store_true")
    p_kon.add_argument("-o", "--html", default="kontrol.html")
    p_kon.add_argument("--excel", default=None, help="Excel kontrol raporu")
    p_kon.add_argument("--pdf", default=None, help="PDF özet rapor")
    p_kon.add_argument("--sablon", default=None, help="PDF'den doldurulan Excel şablonu")

    p_ornek = alt.add_parser("ornek", help="Dolu örnek Excel ve kontrol raporu üretir")
    p_ornek.add_argument("-o", "--klasor", default="ornek")

    args = parser.parse_args(argv)
    try:
        if args.komut == "sablon":
            yol = sablon_yaz(args.cikti)
            print(f"Şablon yazıldı: {yol}")
            print("C sütununu doldurun. A sütunundaki anahtarları değiştirmeyin.")
            return 0
        if args.komut == "pdf":
            geo = args.geoteknik or args.rapor
            if not geo:
                print("Geoteknik PDF gerekli: geokontrol pdf --geoteknik rapor.pdf", file=sys.stderr)
                return 1
            veri = _pdf_veri(geo, args.veri_pdf, args.ocr)
            sablon_yaz(args.cikti, veri, sarilar=set())
            print(f"PDF tahmini şablona yazıldı: {args.cikti}")
            if not args.veri_pdf:
                print("Veri raporu verilmedi. Ham veri kontrolleri bu şablonda boştur.")
            print("Sarı değilse de PDF değerlerini gözden geçirin, sonra `geokontrol kontrol` çalıştırın.")
            return 0
        if args.komut == "kontrol":
            if args.geoteknik:
                veri = _pdf_veri(args.geoteknik, args.veri_pdf, args.ocr)
                if args.sablon:
                    sablon_yaz(args.sablon, veri)
                    print(f"Doldurulan şablon: {args.sablon}")
                kok = Path(args.html).with_suffix("")
                excel = Path(args.excel) if args.excel else Path(str(kok) + ".xlsx")
                pdf = Path(args.pdf) if args.pdf else Path(str(kok) + ".pdf")
                return _raporla(veri, Path(args.html), excel, pdf)
            if not args.veri:
                print("Excel dosyası veya --geoteknik PDF verin.", file=sys.stderr)
                return 1
            veri_yol = Path(args.veri)
            kok = veri_yol.with_suffix("")
            excel = Path(args.excel) if args.excel else kok.parent / (kok.name + "_kontrol.xlsx")
            pdf = Path(args.pdf) if args.pdf else kok.parent / (kok.name + "_kontrol.pdf")
            return _raporla(oku(veri_yol), Path(args.html), excel, pdf)
        if args.komut == "ornek":
            klasor = Path(args.klasor)
            klasor.mkdir(parents=True, exist_ok=True)
            xlsx = klasor / "ornek_veri.xlsx"
            sablon_yaz(xlsx, ornek_veri())
            print(f"Örnek veri: {xlsx}")
            return _raporla(
                ornek_veri(),
                klasor / "ornek_kontrol.html",
                klasor / "ornek_kontrol.xlsx",
                klasor / "ornek_kontrol.pdf",
            )
    except (OSError, ValueError, KeyError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
