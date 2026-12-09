"""Kısa, olgusal notlar. Tasarım hükmü değildir.

Türk yönetmeliği sayı vermiyorsa madde uydurulmaz. Eurocode ve TS EN ISO
yalnız deneyin kendi standardı veya Türkiye'de kural boşluğu varsa anılır.
"""

from __future__ import annotations

from collections import defaultdict

import math

from verisonuc.birimler import tr_sayi
from verisonuc.katalog import DENEY_AD
from verisonuc.modeller import Rapor

KAYNAK_SONDAJ = (
    "TBDY 2018 EK 16A.1.2 ve Tebliğ (RG 09.03.2019/30709) Kategori 2 sondaj sayısı. "
    "İkisinden büyük olan uygulanır."
)


def min_sondaj(alan_m2: float, bys: int | None) -> dict:
    """Tebliğ kategori 2 ile TBDY EK 16A sondaj sayısının büyüğü."""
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


def _sayi(d):
    if d is None or isinstance(d.deger, str) or d.deger is None:
        return None
    return float(d.deger)


def yaz(rapor: Rapor) -> list[str]:
    notlar = []
    if rapor.iptal:
        notlar.append(
            f"İşlem yarıda kesildi. {len(rapor.sayfalar)} sayfa işlendi; özet eksik olabilir."
        )
    ocr = sum(1 for s in rapor.sayfalar if s.kaynak == "ocr")
    if ocr:
        notlar.append(
            f"{ocr} sayfa görüntüden okundu (metin katmanı yok). "
            "Düşük çözünürlükte ondalık ayracı kaybolabilir. "
            "'?' işaretli değerler Kontrol Edilmeli listesindedir; sayı değiştirilmedi."
        )
    else:
        notlar.append("Sayfalarda metin katmanı var. Okuyucu çalıştırılmadı.")
    if rapor.motor == "rapid":
        notlar.append(
            "Yedek okuyucu kullanıldı. Türkçe başlıklar zayıf olabilir. "
            "Tesseract ve Turkish (tur) dili kurulursa okuma düzelir."
        )

    alan = rapor.proje.get("oturum_alani_m2")
    sondajlar = rapor.sondajlar()
    if alan and sondajlar:
        bilgi = min_sondaj(float(alan), None)
        n = len(sondajlar)
        notlar.append(
            f"Oturum alanı {tr_sayi(alan, 0)} m² okundu. Sondaj sayısı {n}. "
            f"Tebliğ ve TBDY EK 16A.1.2 birlikte en az {bilgi['n']} sondaj ister "
            f"(tebliği {bilgi['teblig']}, EK 16A {bilgi['tbdy']}). "
            "BYS okunamadı; BYS≤3 ise en az 3 kuralı uygulanmadı. "
            f"Kaynak: {KAYNAK_SONDAJ}"
        )
    elif sondajlar:
        notlar.append(
            f"{len(sondajlar)} sondaj adı okundu. Oturum alanı bulunamadığı için "
            "sondaj adedi alt sınırı karşılaştırılmadı (TBDY EK 16A.1.2, tebliğ)."
        )
    else:
        notlar.append(
            "Sondaj listesi okunamadı. Veri raporunda sondaj no, derinlik, kot ve YASS beklenir."
        )

    # YASS
    yass_var = set()
    yass_yazi = []
    for k in rapor.kayitlar:
        if k.deney != "sondaj_liste" or not k.sondaj:
            continue
        d = k.degerler.get("yass")
        if d is None:
            continue
        if isinstance(d.deger, str):
            yass_yazi.append(f"{k.sondaj}: {d.deger}")
        else:
            yass_var.add(k.sondaj)
    eksik = [s for s in sondajlar if s not in yass_var and not any(s in y for y in yass_yazi)]
    if yass_yazi:
        notlar.append(
            "Yeraltı suyu bazı kuyularda sayı değil, şu yazıyla geçmiş: "
            + "; ".join(yass_yazi)
            + ". Tebliğ sondajda YASS ölçümünü ister; görülmemişse bu yazı gerekçedir."
        )
    if eksik:
        notlar.append(
            "YASS okunamayan sondajlar: " + ", ".join(eksik) + ". "
            "Ölçülmemişse raporda gerekçe aranmalıdır."
        )

    # SPT aralığı
    by_s: dict[str, list[float]] = defaultdict(list)
    for k in rapor.kayitlar:
        if k.deney == "spt" and k.sondaj and k.derinlik_m is not None and "n" in k.degerler:
            by_s[k.sondaj].append(k.derinlik_m)
    aciklar = []
    for s, der in by_s.items():
        der = sorted(set(round(d, 2) for d in der))
        for a, b in zip(der, der[1:]):
            if b - a > 2.0:
                aciklar.append(f"{s}: {tr_sayi(a)} m ile {tr_sayi(b)} m arası {tr_sayi(b - a)} m")
    if aciklar:
        notlar.append(
            "SPT aralığı 2 m'den geniş görünen yerler: " + "; ".join(aciklar) + ". "
            "Zemin ve Temel Etüdü Uygulama Esasları Tebliği (RG 09.03.2019/30709) "
            "uygulamasında SPT yaklaşık 1,50 m aralıkla yapılır. Kaya seviyesinde SPT sürmeyebilir. "
            "Deney yöntemi: TS EN ISO 22476-3."
        )
    if not by_s and any(s.sinif == "spt" for s in rapor.sayfalar):
        notlar.append("SPT başlıklı sayfa var; darbe sayısı satırı ayrılamadı. Sayfayı elle kontrol edin.")

    # Kohezyonlu sınıfta dayanım
    siniflar: dict[str, set[str]] = defaultdict(set)
    for k in rapor.kayitlar:
        if k.deney == "sinif" and k.sondaj:
            u = k.degerler.get("uscs")
            if u and isinstance(u.deger, str):
                siniflar[k.sondaj].add(u.deger.upper())
    dayanım = set()
    for k in rapor.kayitlar:
        if k.deney in {"serbest", "uc_eksenli", "kesme"} and k.sondaj:
            dayanım.add(k.sondaj)
    kohez = []
    for s, simgeler in siniflar.items():
        if any(x in simgeler for x in ("CL", "CH", "CI", "CL-ML", "MH")) and s not in dayanım:
            kohez.append(s)
    if kohez:
        notlar.append(
            "Kohezyonlu sınıf okunan ama serbest basınç, üç eksenli veya kesme görülmeyen sondajlar: "
            + ", ".join(kohez)
            + ". Dayanım deneyi föyde başka bir sayfada olabilir."
        )

    ch_yuksek = []
    for k in rapor.kayitlar:
        if k.deney != "atterberg":
            continue
        pi = _sayi(k.degerler.get("pi"))
        u = None
        if pi is not None and pi >= 30:
            ch_yuksek.append(k.sondaj or "?")
    kons = {k.sondaj for k in rapor.kayitlar if k.deney == "konsolidasyon" and k.sondaj}
    eksik_kons = sorted({s for s in ch_yuksek if s not in kons and s != "?"})
    if eksik_kons:
        notlar.append(
            "PI≥30 okunan sondajlarda konsolidasyon (Cc, e0, σ′p) görülmedi: "
            + ", ".join(eksik_kons)
            + ". Oturma hesabı bu özette yapılmaz. Kaynak boşluğunda TS EN ISO 17892-5 ödometre yöntemidir; "
            "karakteristik değer seçimi (TS EN 1997-1) yapılmadı."
        )

    if not any(k.deney == "jeofizik" for k in rapor.kayitlar):
        notlar.append(
            "Vs profili veya Vs30 okunamadı. TBDY 2018 Tablo 16.1 yerel zemin sınıfında (Vs)30'u esas alır. "
            "Sınıf bu programda hesaplanmaz."
        )
    else:
        notlar.append(
            "Raporda yazılı Vs / Vs30 aktarıldı, yeniden hesaplanmadı. "
            "Yerel zemin sınıfı (TBDY Tablo 16.1) geoteknik rapora aittir."
        )

    if not any(k.deney == "kimyasal" for k in rapor.kayitlar):
        notlar.append(
            "Sülfat, klorür veya pH satırı görülmedi. Tebliğ veri raporunda beton için sülfat ve pH yer alabilir. "
            "Maruziyet sınıfı (TS EN 206) bu özette karşılaştırılmaz."
        )

    if rapor.taninmayan:
        sayfalar = ", ".join(str(t.sayfa) for t in rapor.taninmayan[:12])
        notlar.append(
            f"{len(rapor.taninmayan)} tanınmayan tablo var (sayfa {sayfalar}). "
            "Bunlar düşürülmedi; Excel'de Tanınmayan sayfasındadır."
        )

    sup = rapor.supheli_degerler()
    if sup:
        notlar.append(
            f"{len(sup)} değer şüpheli işaretlendi (aralık, iç tutarlılık veya düşük okuma güveni). "
            "Bu bir deneyin hatalı olduğu hükmü değildir."
        )
    notlar.append(
        "Bu metin deney sayımı ve iç tutarlılık notudur. Taşıma gücü, oturma ve sıvılaşma hesabı yapılmaz. "
        "İmza sorumluluğu raporu düzenleyen mühendistedir."
    )
    return notlar


def sayim_satirlari(rapor: Rapor) -> list[tuple[str, str, int, int, int]]:
    """(kod, ad, kayıt, sondaj sayısı, şüpheli kayıt)."""
    from verisonuc.katalog import DENEYLER
    cikti = []
    for kod, ad, _s in DENEYLER:
        grup = [k for k in rapor.kayitlar if k.deney == kod]
        if not grup and kod not in {s.sinif for s in rapor.sayfalar}:
            # boş türler sayım tablosunda yine dursun
            pass
        sondaj = {k.sondaj for k in grup if k.sondaj}
        sup = sum(1 for k in grup if k.supheli)
        cikti.append((kod, ad, len(grup), len(sondaj), sup))
    return cikti


def istatistik(rapor: Rapor) -> list[dict]:
    """Parametre için n, min, max, ortalama. Aynı değer bir kez sayılır."""
    kovalar: dict[tuple, list[float]] = defaultdict(list)
    gorulen = set()
    for k in rapor.kayitlar:
        for alan, d in k.degerler.items():
            if isinstance(d.deger, str) or d.deger is None:
                continue
            der = round(k.derinlik_m, 2) if k.derinlik_m is not None else None
            ana = (k.deney, k.sondaj, der, alan, round(float(d.deger), 3))
            if ana in gorulen:
                continue
            gorulen.add(ana)
            kovalar[(alan, k.sondaj or "tümü")].append(float(d.deger))
            kovalar[(alan, "tümü")].append(float(d.deger))
    satirlar = []
    for (alan, sondaj), degerler in sorted(kovalar.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if sondaj != "tümü" and (alan, "tümü") in kovalar and len(kovalar) > 0:
            pass
        n = len(degerler)
        satirlar.append({
            "alan": alan,
            "etiket": DENEY_AD.get(alan, alan),
            "sondaj": sondaj,
            "n": n,
            "min": min(degerler),
            "max": max(degerler),
            "ort": sum(degerler) / n,
            "birim": rapor and "",
        })
    # birim
    from verisonuc.katalog import BIRIM, ETIKET
    for s in satirlar:
        s["etiket"] = ETIKET.get(s["alan"], s["alan"])
        s["birim"] = BIRIM.get(s["alan"], "")
    return satirlar
