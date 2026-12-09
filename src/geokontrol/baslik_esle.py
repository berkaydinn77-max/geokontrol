"""Başlığı Bakanlık bölümüne ve hesap modülüne bağlar.

Eşleşme Türkçe köklerledir; firma başlıklarındaki küçük söz farkları aynı kata düşer.
"""

from __future__ import annotations

import re

from geokontrol.baslik import norm_tr

# (modul, kaliplar). Daha özel kalıplar önce denenir.
_KURALLAR: list[tuple[str, tuple[str, ...]]] = [
    ("yatak", ("yatak katsay", "yatak katsayi", "ks hesap", "ks (")),
    ("sisme", ("sisme", "sisme potansiy", "swelling")),
    ("sivilasma", ("sivilasma", "sivi lasma", "liquef")),
    ("zemin_sinifi", ("zemin sinif", "yerel zemin", "vs30", "(vs)30", "n60", "cu30")),
    ("deprem", ("depremsellik", "deprem yer", "spektr", "tdth", "tasarim spektr")),
    ("sev", ("sev stabil", "sev duray", "sevli kaz", "sevin duray")),
    ("kazi", ("iksa", "kazı destek", "kazi destek", "iksa sistem", "kazi hesab", "hafriyat")),
    ("oturma", ("oturma",)),
    ("tasima", ("tasima gucu", "tasima guc", "emniyet geril", "zemin emniyet", "tasiyici guc")),
    ("yass", ("yeralti su", "yer alti su", "yass", "yeralti suyu", "yeralti", "yerustu su")),
    ("yuzeysel", ("yuzeysel temel",)),
    ("derin", ("derin temel", "kazik", "baret")),
    ("iyilestirme", ("iyilestirme", "zemin iyilest")),
    ("profil", ("idealize zemin", "zemin profil")),
    ("parametre", ("tasarim parametre", "zemin parametre", "geoteknik parametre")),
    ("saha", ("inceleme alani", "insaat sahasi", "yapi yeri")),
    ("yapi", ("yapi hakkinda", "yapi bilg")),
    ("giris", ("giris",)),
    ("sonuc", ("sonuc ve oneri",)),
    ("kaynak", ("yararlanilan kaynak", "kaynaklar")),
    ("ekler", ("ekler",)),
]

_BAKANLIK = [
    ("giris", ("giris",)),
    ("saha", ("inceleme alani", "insaat sahasi")),
    ("yapi", ("yapi hakkinda", "yapi bilg")),
    ("mevcut", ("zemin arastirma", "mevcut zemin", "arazi deney", "sondaj")),
    ("ilave", ("ilave zemin",)),
    ("profil", ("idealize", "yeralti su")),
    ("parametre", ("tasarim parametre", "zemin parametre", "laboratuvar")),
    ("deprem", ("depremsellik", "zemin sinif")),
    ("tasima", ("tasima gucu", "yuzeysel temel")),
    ("oturma", ("oturma",)),
    ("derin", ("derin temel",)),
    ("iyilestirme", ("iyilestirme",)),
    ("temel_oneri", ("onerilen temel",)),
    ("iksa", ("iksa", "sev duray", "sev stabil")),
    ("sonuc", ("sonuc",)),
    ("kaynak", ("kaynak",)),
    ("ekler", ("ekler",)),
]


def modulleri_bul(baslik: str) -> list[str]:
    n = norm_tr(baslik)
    bulunan: list[str] = []
    for kod, kaliplar in _KURALLAR:
        if any(k in n for k in kaliplar):
            bulunan.append(kod)
    if "yuzeysel" in bulunan:
        for ek in ("tasima", "oturma", "yatak"):
            if ek not in bulunan:
                bulunan.append(ek)
    # «Sonuçlar» bölüm başlığı. «sonuçlarının değerlendirilmesi» ayrı bir hesap bölümü değildir.
    if "sonuc" not in bulunan and re.search(r"(?:^|\d\s+)sonuclar?\b", n):
        bulunan.append("sonuc")
    return bulunan


def bakanlik_kodu(baslik: str) -> str:
    n = norm_tr(baslik)
    for kod, kaliplar in _BAKANLIK:
        if any(k in n for k in kaliplar):
            return kod
    return ""
