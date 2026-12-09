"""ZeminProfil3D komutları. Argümansız çağrı pencereyi açar."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from zeminprofil3d import __version__
from zeminprofil3d.schema import Secenek, VeriHatasi


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        from zeminprofil3d.gui import main as pencere

        return pencere([])

    parser = argparse.ArgumentParser(prog="zeminprofil3d", description="3B zemin profili")
    parser.add_argument("--surum", action="store_true")
    alt = parser.add_subparsers(dest="komut")

    sablon = alt.add_parser("sablon", help="Boş Excel şablonu")
    sablon.add_argument("-o", "--cikti", default="zeminprofil3d_sablon.xlsx")

    profil = alt.add_parser("profil", help="Etkileşimli HTML dosyası yazar, tarayıcı açmaz")
    profil.add_argument("excel")
    profil.add_argument("-o", "--cikti", default="zeminprofil3d.html")
    profil.add_argument("--yontem", choices=["dogrusal", "idw", "kriging"], default="idw")
    profil.add_argument("--abarti", type=float, default=3)

    kesit = alt.add_parser("kesit", help="Kesit PNG dosyası yazar")
    kesit.add_argument("excel")
    kesit.add_argument("-o", "--cikti", default="zeminprofil3d_kesit.png")
    kesit.add_argument("--sondaj", required=True, help="SK-1,SK-2,SK-3")

    matris = alt.add_parser("matris", help="Derinlik-deney matrisi PNG dosyası yazar")
    matris.add_argument("excel")
    matris.add_argument("-o", "--cikti", default="zeminprofil3d_matris.png")

    ornek = alt.add_parser("ornek", help="Örnek saha Excel dosyası")
    ornek.add_argument("-o", "--cikti", default="ornek_saha.xlsx")

    args = parser.parse_args(argv)
    if args.surum or args.komut is None:
        print(f"ZeminProfil3D {__version__}")
        return 0
    try:
        if args.komut == "sablon":
            from zeminprofil3d.sablon import sablon_yaz

            print(sablon_yaz(args.cikti))
        elif args.komut == "ornek":
            from zeminprofil3d.ornek import ornek_yaz

            print(ornek_yaz(args.cikti))
        elif args.komut == "profil":
            from zeminprofil3d.gorsel import html_kaydet
            from zeminprofil3d.oku import saha_oku
            from zeminprofil3d.sahne import sahne_hazirla

            saha = saha_oku(args.excel)
            secenek = Secenek(yontem=args.yontem, abarti=args.abarti)
            print(html_kaydet(sahne_hazirla(saha, secenek), args.cikti, secenek))
        elif args.komut == "kesit":
            import matplotlib
            matplotlib.use("Agg")
            from matplotlib.figure import Figure

            from zeminprofil3d.cizim import kesit_ciz, png_kaydet
            from zeminprofil3d.oku import saha_oku
            from zeminprofil3d.sahne import sahne_hazirla

            saha = saha_oku(args.excel)
            sahne = sahne_hazirla(saha, Secenek())
            fig = Figure()
            kesit_ciz(fig, sahne, [p.strip() for p in args.sondaj.split(",") if p.strip()], Secenek())
            png_kaydet(fig, args.cikti)
            print(Path(args.cikti).resolve())
        elif args.komut == "matris":
            import matplotlib
            matplotlib.use("Agg")
            from matplotlib.figure import Figure

            from zeminprofil3d.cizim import matris_ciz, png_kaydet
            from zeminprofil3d.oku import saha_oku
            from zeminprofil3d.sahne import sahne_hazirla

            saha = saha_oku(args.excel)
            fig = Figure()
            matris_ciz(fig, sahne_hazirla(saha, Secenek()), Secenek())
            png_kaydet(fig, args.cikti)
            print(Path(args.cikti).resolve())
    except VeriHatasi as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
