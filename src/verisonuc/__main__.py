"""python -m verisonuc → pencere. python -m verisonuc ozet … → dosya."""

from __future__ import annotations

import sys

from verisonuc import __version__


YARDIM = f"""VeriSonuç {__version__}

Pencere:
  python -m verisonuc

Komut satırı (Excel ve HTML yazar, tarayıcı açmaz):
  python -m verisonuc ozet rapor.pdf -o cikti_klasoru
  python -m verisonuc ozet rapor.pdf --sayfa 10-40

Sonuçlar pencerede görünür. Excel ve HTML yalnız Dışa Aktar ile yazılır.
"""


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        from verisonuc.gui import main as gui_main
        return gui_main()
    if argv[0] in {"-h", "--help", "--yardim"}:
        print(YARDIM)
        return 0
    if argv[0] in {"--surum", "--version", "-V"}:
        print(f"VeriSonuç {__version__}")
        return 0
    if argv[0] == "ozet":
        from verisonuc.cli import ozet_komutu
        return ozet_komutu(argv[1:])
    print(YARDIM)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
