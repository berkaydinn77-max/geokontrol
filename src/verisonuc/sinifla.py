"""Sayfa metnini form başlığına göre sınıflar."""

from __future__ import annotations

from verisonuc.birimler import yumusat
from verisonuc.katalog import SAYFA_SINIF
from verisonuc.log_spt import log_mu


def sinif_bul(metin: str) -> tuple[str, str, set[str]]:
    """(birincil kod, ad, eşleşen kodlar)."""
    y = yumusat(metin or "")
    if not y or sum(c.isalnum() for c in y) < 12:
        return "fotograf", "Fotoğraf / boş", set()
    bas = y[:500]
    if "icindekiler" in bas:
        return "icindekiler", "İçindekiler", set()
    deney_iz = any(k in y for k in ("elek", "dane cap", "dane boyu", "atterberg", "muhteva", "spt", "presiyometre", "masw"))
    if not deney_iz and (y.count("....") >= 3 or metin.count("…") >= 8):
        return "icindekiler", "İçindekiler", set()
    if log_mu(metin):
        return "sondaj_log", "Sondaj logu", {"sondaj_log"}
    puanlar: dict[str, int] = {}
    adlar = {}
    for kod, ad, agirlik, kaliplar in SAYFA_SINIF:
        adlar[kod] = ad
        for k in kaliplar:
            kk = yumusat(k)
            if kk and kk in y:
                ekstra = agirlik
                if kk in bas:
                    ekstra += 4
                puanlar[kod] = max(puanlar.get(kod, 0), ekstra)
    if not puanlar:
        if "kroki" in y or "aplikasyon" in y:
            return "kroki", "Aplikasyon / kroki", {"kroki"}
        return "metin", "Metin", set()
    # Kroki, üzerindeki koordinatları sondaj diye aldırmasın.
    if puanlar.get("kroki", 0) >= 8:
        return "kroki", "Aplikasyon / kroki", set(puanlar)
    sirali = sorted(puanlar.items(), key=lambda kv: kv[1], reverse=True)
    birincil = sirali[0][0]
    etiket = {k for k, p in puanlar.items() if p >= 6}
    etiket.add(birincil)
    return birincil, adlar.get(birincil, birincil), etiket
