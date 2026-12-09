"""Komut satırı. Pencere açılmaz; dosyalar klasöre yazılır."""

from __future__ import annotations

import argparse
from pathlib import Path

from verisonuc import __version__
from verisonuc.degerlendir import sayim_satirlari
from verisonuc.ozetle import disa_aktar, ozetle


def _aralik(metin: str) -> tuple[int, int]:
    if "-" not in metin:
        n = int(metin)
        return n, n
    a, b = metin.split("-", 1)
    return int(a), int(b)


def ozet_komutu(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="verisonuc ozet", description="Veri raporu özeti")
    p.add_argument("pdf", type=Path)
    p.add_argument("-o", "--cikti", type=Path, default=None)
    p.add_argument("--sayfa", default="", help="Örnek: 10-40")
    p.add_argument("--motor", default="otomatik", choices=["otomatik", "tesseract", "rapid"])
    p.add_argument("--onbellek-yok", action="store_true")
    ns = p.parse_args(argv)
    ilk = son = None
    if ns.sayfa.strip():
        try:
            ilk, son = _aralik(ns.sayfa.strip())
        except ValueError:
            print("Sayfa aralığı sayı olmalıdır. Örnek: --sayfa 10-40")
            return 1
    klasor = ns.cikti or (ns.pdf.parent / "verisonuc_cikti")

    def ilerleme(bitti, toplam, mesaj):
        print(f"[{bitti}/{toplam}] {mesaj}", flush=True)

    try:
        rapor, uyari = ozetle(
            ns.pdf, ilerleme=ilerleme, ilk=ilk, son=son,
            motor=ns.motor, onbellek=not ns.onbellek_yok,
        )
    except Exception as e:
        print(str(e))
        return 1
    if uyari and rapor.motor != "metin":
        print(uyari.split("\n")[0])
    excel, html = disa_aktar(rapor, klasor)
    print(f"Excel: {excel}")
    print(f"HTML: {html}")
    print("Deney sayıları:")
    for _k, ad, n, nsondaj, sup in sayim_satirlari(rapor):
        if n or sup:
            print(f"  {ad}: {n} kayıt, {nsondaj} sondaj, şüpheli {sup}")
    print(f"Şüpheli değer: {len(rapor.supheli_degerler())}")
    print(f"Tanınmayan tablo: {len(rapor.taninmayan)}")
    for not_ in rapor.notlar[:8]:
        print("-", not_)
    return 0


def main(argv: list[str] | None = None) -> int:
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "ozet":
        return ozet_komutu(argv[1:])
    print(f"VeriSonuç {__version__}")
    print("Kullanım: python -m verisonuc ozet rapor.pdf -o cikti_klasoru")
    return 0
