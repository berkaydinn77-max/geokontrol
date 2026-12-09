"""Rapor formatı ve sondaj yeterliliği.

Zemin ve Temel Etüdü Uygulama Esasları ve Rapor Formatına Dair Tebliğ
(RG 09.03.2019/30709) EK-12 ve TBDY EK 16A.
"""

from __future__ import annotations

import math

from geokontrol.parse import kod_metin
from geokontrol.sonuc import YONETMELIK, Sonuc

KAYNAK_FORMAT = (
    "Zemin ve Temel Etüdü Uygulama Esasları ve Rapor Formatına Dair Tebliğ, "
    "RG 09.03.2019/30709, EK-12 Geoteknik Rapor formatı."
)
KAYNAK_SONDAJ = (
    "TBDY 2018 EK 16A.1.2 ve Tebliğ (RG 09.03.2019/30709) Kategori 2 sondaj sayısı. "
    "İkisinden büyük olan uygulanır."
)
KAYNAK_DERINLIK = (
    "TBDY 2018 EK 16A.1.4(d). Metin dökümünde DTS listesi '1, 1a, 2 ve 1a' diye yinelenir; "
    "16.6.1 ile uyum için DTS=2a de bu kontrole alındı."
)

# EK-12 asgari başlıklar. kosul: her zaman / iksa / kazikli / iyilestirme
EK12 = [
    ("giris", "1 Giriş", "her"),
    ("saha", "2 İnşaat sahası hakkında bilgiler", "her"),
    ("yapi", "3 Yapı hakkında bilgiler", "her"),
    ("mevcut", "4 Mevcut zemin araştırmaları", "her"),
    ("ilave", "5 İlave zemin araştırmaları", "bilgi"),
    ("profil", "6 İdealize zemin profili ve yeraltı suyu", "her"),
    ("parametre", "7 Geoteknik tasarım parametreleri", "her"),
    ("deprem", "8 Depremsellik", "her"),
    ("tasima", "9.1.1 Taşıma gücü", "yuzeysel"),
    ("oturma", "9.1.1 Oturma", "yuzeysel"),
    ("derin", "9.1.2 Derin temeller", "kazikli"),
    ("iyilestirme", "9.2 Zemin iyileştirme", "iyilestirme"),
    ("temel_oneri", "9.3 Önerilen temel sistemi", "her"),
    ("iksa", "10 İksa sistemi", "iksa"),
    ("sonuc", "11 Sonuç ve öneriler", "her"),
    ("kaynak", "12 Yararlanılan kaynaklar", "her"),
    ("ekler", "13 Ekler", "her"),
]


def min_sondaj(alan_m2: float, bys: int | None) -> dict:
    if alan_m2 <= 300:
        n_teblig = 3
    else:
        n_teblig = 3 + math.ceil((alan_m2 - 300) / 300.0)
    n_tbdy = math.ceil(alan_m2 / 300.0) if alan_m2 > 0 else 0
    if bys is not None and bys <= 3:
        n_tbdy = max(n_tbdy, 3)
    if alan_m2 > 1000:
        n_tbdy = max(n_tbdy, 5)
    return {
        "n": max(n_teblig, n_tbdy),
        "teblig": n_teblig,
        "tbdy": n_tbdy,
    }


def hesapla(g: dict) -> list[Sonuc]:
    out: list[Sonuc] = []
    alan = g.get("oturum_alani_m2")
    n_bilinen = g.get("sondaj_sayisi")
    if n_bilinen is None and g.get("sondajlar"):
        n_bilinen = len({s.get("sondaj") or s.get("no") for s in g["sondajlar"]})
    if alan and n_bilinen is not None:
        bilgi = min_sondaj(float(alan), g.get("BYS"))
        n = g.get("sondaj_sayisi")
        if n is None:
            n = len({s.get("sondaj") or s.get("no") for s in g.get("sondajlar") or []})
        out.append(Sonuc(
            "Tamamlık", "sondaj_sayisi",
            "Sondaj sayısı",
            float(n), "adet",
            "n ≥ max(tebliğ, TBDY EK 16A.1.2)",
            KAYNAK_SONDAJ, YONETMELIK, esas=True,
            ara=bilgi,
            sinir=float(bilgi["n"]), sinir_yon="min",
            sinir_ad=f"En az {bilgi['n']} sondaj (tebliği {bilgi['teblig']}, EK 16A {bilgi['tbdy']})",
            varsayimlar=[
                "Tebliğ: ≤300 m² için 3; üzerindeki her 300 m² dilim (kesir yukarı) için +1. "
                "EK 16A.1.2: tavan alanı / 300 yukarı; BYS≤3 ise ≥3; alan>1000 m² ise ≥5.",
            ],
        ))

    # Derinlik 20 m
    dts = kod_metin(g.get("DTS")).replace(" ", "").lower()
    if dts in {"1", "1a", "2", "2a"} and g.get("gevsek_iri_daneli") and g.get("Df_m") is not None and g.get("yass_m") is not None:
        if float(g["yass_m"]) < float(g["Df_m"]) + 10.0:
            derinlikler = [s.get("derinlik_m") for s in (g.get("sondajlar") or []) if s.get("derinlik_m")]
            en_derin = max(derinlikler) if derinlikler else g.get("sondaj_derinlik_min_m")
            if en_derin is not None:
                out.append(Sonuc(
                    "Tamamlık", "sondaj_derinlik_20",
                    "Sondaj derinliği (gevşek iri daneli, YASS temelden 10 m içinde)",
                    float(en_derin), "m",
                    "Zemin yüzünden en az 20 m (EK 16A.1.4(d))",
                    KAYNAK_DERINLIK, YONETMELIK, esas=True,
                    sinir=20.0, sinir_yon="min",
                    sinir_ad="TBDY EK 16A.1.4(d): sondaj derinliği ≥ 20 m",
                ))

    bolum = { (b.get("kod") or ""): b for b in (g.get("bolumler") or []) }
    if bolum:
        temel = (g.get("temel_tipi") or "yuzeysel").lower()
        bayrak = {
            "her": True,
            "bilgi": False,
            "yuzeysel": temel not in {"kazikli", "kazık", "kazik"},
            "kazikli": temel in {"kazikli", "kazık", "kazik"},
            "iyilestirme": bool(g.get("iyilestirme")),
            "iksa": bool(g.get("iksa")) or (g.get("H_m") or 0) > 1.75,
        }
        for kod, ad, kosul in EK12:
            kayit = bolum.get(kod)
            if kayit is None:
                continue
            var = bool(kayit.get("var"))
            zorunlu = bayrak.get(kosul, False)
            if not zorunlu:
                if not var and kosul == "bilgi":
                    out.append(Sonuc(
                        "Tamamlık", f"bolum_{kod}", ad,
                        "yok", "—", "EK-12",
                        KAYNAK_FORMAT, YONETMELIK, esas=False,
                        not_="İlave araştırma yapılmamış olabilir; bölüm yoksa gerekçe raporda belirtilmelidir.",
                    ))
                continue
            out.append(Sonuc(
                "Tamamlık", f"bolum_{kod}", ad,
                "var" if var else "yok", "—",
                "EK-12 asgari başlık",
                KAYNAK_FORMAT, YONETMELIK, esas=True,
                rapor="var",
                not_="" if var else f"EK-12 başlığı eksik: {ad}",
            ))
    return out
