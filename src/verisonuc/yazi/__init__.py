"""Sentetik PDF ve raporlar için gömülü DejaVu yazı tipleri."""

from pathlib import Path

_KLASOR = Path(__file__).resolve().parent


def font_yolu(kalin: bool = False) -> Path:
    ad = "DejaVuSans-Bold.ttf" if kalin else "DejaVuSans.ttf"
    yol = _KLASOR / ad
    if not yol.is_file():
        raise FileNotFoundError(f"Yazı tipi bulunamadı: {yol}")
    return yol
