"""VeriSonuç: veri raporu PDF'inden deney özeti.

Geoteknik hesap kontrolü değildir. GEOKONTROL ile aynı depoda durur;
onun modüllerini bozmaz. Taranmış sayfalarda okuyucu (tercihen Tesseract
Türkçe) kullanılır. Metin katmanı varsa okuyucu çalıştırılmaz.
"""

from __future__ import annotations

__version__ = "1.0.0"

class VeriSonucHatasi(Exception):
    """Kullanıcıya olduğu gibi gösterilecek Türkçe hata."""
