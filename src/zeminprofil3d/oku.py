"""Excel dosyasını sözleşmeye okur."""

from __future__ import annotations

from pathlib import Path
import zipfile

from openpyxl.utils.exceptions import InvalidFileException

from zeminprofil3d.schema import Saha, VeriHatasi, dogrula
from zeminprofil3d.verisonuc import koordinatlari_kaydet, sablon_mu, verisonuc_mu, verisonuc_oku, workbook_oku


def saha_oku(yol: str | Path) -> Saha:
    yol = Path(yol)
    if not yol.is_file():
        raise VeriHatasi(f"Dosya bulunamadı:\n{yol}")
    try:
        from openpyxl import load_workbook

        wb = load_workbook(yol, data_only=False)
    except PermissionError as exc:
        raise VeriHatasi("Dosya okunamadı. Excel'de açıksa kapatıp yeniden deneyin.") from exc
    except (InvalidFileException, zipfile.BadZipFile, OSError) as exc:
        raise VeriHatasi("Bu dosya Excel olarak açılamadı. .xlsx dosyası seçin.") from exc
    try:
        if verisonuc_mu(wb):
            saha = verisonuc_oku(wb)
        else:
            saha = workbook_oku(wb)
    except VeriHatasi:
        raise
    except Exception as exc:
        raise VeriHatasi(f"Dosya okunurken hata oluştu.\n\n{exc}") from exc
    saha.kaynak = str(yol)
    if verisonuc_mu(wb):
        saha.kaynak_turu = "verisonuc"
    elif sablon_mu(wb):
        saha.kaynak_turu = "sablon"
    else:
        saha.kaynak_turu = "verisonuc"
    saha.uyarilar.extend(dogrula(saha))
    return saha


def koordinat_kaydet(saha: Saha) -> None:
    if not saha.kaynak:
        raise VeriHatasi("Önce dosyayı kaydedin. Boş şablon veya örnek veri bir .xlsx yoluna yazılmalıdır.")
    koordinatlari_kaydet(saha.kaynak, saha)
