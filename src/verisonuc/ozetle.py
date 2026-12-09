"""PDF → rapor. Dosya yazımı ayrıdır; pencere önce raporu gösterir."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from verisonuc.degerlendir import yaz
from verisonuc.cikar import rapor_kur
from verisonuc.excel_yaz import excel_yaz
from verisonuc.html_yaz import html_yaz
from verisonuc.modeller import Rapor
from verisonuc.pdf_oku import oku_pdf

Ilerleme = Callable[[int, int, str], None]


def ozetle(
    pdf: str | Path,
    ilerleme: Ilerleme | None = None,
    iptal: threading.Event | None = None,
    ilk: int | None = None,
    son: int | None = None,
    motor: str = "otomatik",
    onbellek: bool = True,
    workers: int = 2,
) -> tuple[Rapor, str]:
    pdf = Path(pdf)
    if not pdf.is_file():
        from verisonuc import VeriSonucHatasi
        raise VeriSonucHatasi(f"Dosya bulunamadı:\n{pdf}")
    sayfalar, toplam, motor_ad, uyari = oku_pdf(
        pdf, ilk=ilk, son=son, ilerleme=ilerleme, iptal=iptal,
        motor_tercih=motor, onbellek_acik=onbellek, workers=workers,
    )
    if not sayfalar:
        from verisonuc import VeriSonucHatasi
        raise VeriSonucHatasi("İşlenecek sayfa kalmadı.")
    rapor = rapor_kur(
        sayfalar, pdf.name, toplam,
        sayfalar[0].no, sayfalar[-1].no, motor_ad,
    )
    if iptal is not None and iptal.is_set():
        rapor.iptal = True
    rapor.notlar = yaz(rapor)
    if uyari and rapor.motor == "rapid":
        rapor.notlar.insert(0, uyari.split("\n")[0])
    return rapor, uyari


def disa_aktar(rapor: Rapor, klasor: str | Path) -> tuple[Path, Path]:
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    excel = excel_yaz(klasor / "verisonuc_ozet.xlsx", rapor)
    html = html_yaz(klasor / "verisonuc_rapor.html", rapor)
    return excel, html
