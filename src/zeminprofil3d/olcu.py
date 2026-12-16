"""Kuyu boyu, YASS ve sahne ölçeği için ölçülülük.

Tek bir OCR hatası (1800 m, logun çok ötesindeki 90 m, kuyudan derin YASS)
ekseni belirlemez. Atanmamış satırlar sahne ölçeğine girmez.
"""

from __future__ import annotations

import re

from zeminprofil3d.metin import katla, tr_sayi
from zeminprofil3d.schema import ATANMAMIS, MAKS_DERINLIK_M, YEREL_ETIKET, deney_adi

# Ayrışma lejantının klasik sınırları. Log kotu değiller.
_AYRISMA_OLCEGI = {25.0, 35.0, 50.0, 75.0, 90.0, 100.0}


def isaretle(kayit, alan: str, not_: str = "", guven: float | None = None) -> None:
    """Sondaj veya jeofizik seviyesine '?' ve güven yazar. Aynı notu yinelemez.

    Güven, alana ilk yazılan değerindir. Sonraki satır ekrandaki sayının
    güvenini değiştirmez.
    """
    kayit.supheli = True
    if alan and alan not in kayit.supheli_alanlar:
        kayit.supheli_alanlar.append(alan)
    if not_ and not_ not in kayit.notlar:
        kayit.notlar.append(not_)
    if guven is not None and alan and alan not in kayit.guven:
        kayit.guven[alan] = float(guven)


# Türkçe harfler de kelimenin parçasıdır; 'büyük' içindeki y, Y alanı değildir.
_KELIME = "0-9A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû"
_HARF = "A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû"
_N_SINIF = re.compile(
    rf"(?<![{_KELIME}])N\s*\d{{1,3}}\s*[-–]\s*\d{{1,3}}",
    re.IGNORECASE,
)
# OCR tireyi düşürünce "N 0 4 Çok Gevşek" de sıkılık ölçeğidir. "N 14" değildir.
_N_SINIF_BOSLUK = re.compile(
    rf"(?<![{_KELIME}])N\s*\d{{1,3}}\s+\d{{1,3}}(?!\d)",
    re.IGNORECASE,
)


def not_bu_alan(not_: str, alan: str) -> bool:
    """Alan adı bütün kelimedir. 'Y' ne 'YASS' ne de 'büyük' ile eşleşir."""
    if not not_ or not alan:
        return False
    return re.search(
        rf"(?<![{_KELIME}]){re.escape(alan)}(?![{_KELIME}])",
        not_,
        re.IGNORECASE,
    ) is not None


def lejant_turu(metin: str) -> str:
    """'sikilik', 'ayrisma' ya da boş. Lejant satırı kuyu boyu değildir."""
    if not metin:
        return ""
    k = katla(metin)
    n_sinif = _N_SINIF.search(metin) or _N_SINIF_BOSLUK.search(metin)
    if n_sinif and any(s in k for s in ("gevsek", "siki", "kati", "orta")):
        return "sikilik"
    ayris = "ayris" in k or "bozunma" in k
    if ayris and ("lejant" in k or "tamamen" in k or "%" in metin):
        return "ayrisma"
    return ""


def lejant_metni(metin: str) -> bool:
    return bool(lejant_turu(metin))


def parca_mi(metin: str) -> bool:
    """'FA 3', 'g İni', 'i i ; i 7' gibi okuma kırığı. Log derinliği değil."""
    if metin is None:
        return False
    s = str(metin).strip()
    if not s:
        return False
    if re.fullmatch(r"\d{1,4}(?:[.,]\d{1,2})?\s*(?:m|mm)?", s, re.IGNORECASE):
        return False
    if re.search(rf"[{_HARF}]{{4,}}", s):
        return False
    harfler = re.findall(rf"[{_HARF}]+", s)
    tek = [h for h in harfler if len(h) == 1]
    if len(tek) >= 2:
        return True
    if re.search(r"\d", s) and harfler and max(len(h) for h in harfler) <= 2:
        return True
    if (
        harfler
        and any(len(h) == 1 for h in harfler)
        and max(len(h) for h in harfler) <= 3
        and not re.search(r"\d{2,}", s)
    ):
        return True
    return False


def _sayisal_notu(metin: str) -> bool:
    """«Sayısal seviye yok.» hücrenin sayı olmadığını söyler; gerçek metin sayılmaz."""
    k = katla(metin)
    return "sayisalseviyeyok" in k


def satir_parca(metinler) -> bool:
    """Satırda kırık var ve gerçek zemin/deney kelimesi yoksa derinlik kullanılmaz.

    «Sayısal seviye yok.» dört harfli bir kelime diye kırığı gizlemez.
    """
    parca = False
    gercek = False
    for ham in metinler:
        if ham is None:
            continue
        s = str(ham).strip()
        if not s or _sayisal_notu(s):
            continue
        if parca_mi(s):
            parca = True
        elif re.search(rf"[{_HARF}]{{4,}}", s):
            gercek = True
    return parca and not gercek


def lejant_nedeni(metin: str, derinlik: float) -> str:
    tur = lejant_turu(metin)
    if tur == "sikilik":
        return f"Derinlik {derinlik:g} m sıkılık lejantı (N aralığı); kuyu boyuna yazılmadı."
    if tur == "ayrisma":
        return f"Derinlik {derinlik:g} m ayrışma lejantından; kuyu boyuna yazılmadı."
    return ""


def ocr_koordinatini_birak(sondaj) -> None:
    """Yerel ızgaranın ürettiği Y/X, okuyucunun güvenini taşımaz."""
    for alan in ("Y", "X"):
        sondaj.guven.pop(alan, None)
        if alan in sondaj.supheli_alanlar:
            sondaj.supheli_alanlar.remove(alan)
        sondaj.notlar = [n for n in sondaj.notlar if not not_bu_alan(n, alan)]
    sondaj.supheli = bool(sondaj.supheli_alanlar)


def maks_derinlik(saha) -> float:
    try:
        deger = float(saha.maks_derinlik_m)
    except (TypeError, ValueError):
        return MAKS_DERINLIK_M
    if deger <= 0:
        return MAKS_DERINLIK_M
    return deger


def uzak_mi(deger: float | None, log: float | None, maks: float) -> str:
    """Boşsa sorun yok. Aşırı veya logun çok ötesindeyse Türkçe neden döner."""
    if deger is None:
        return ""
    if deger < 0:
        return f"Derinlik {deger:g} m negatif."
    if deger > maks:
        return f"Derinlik {deger:g} m üst sınırın ({maks:g} m) üzerinde."
    if log is not None and log >= 0 and deger > log + max(15.0, 0.5 * log) and deger > log * 1.5:
        return f"Derinlik {deger:g} m, log derinliği {log:g} m'nin çok ötesinde."
    return ""


def aralik_sorunu(ust: float | None, alt: float | None, log: float | None, maks: float) -> str:
    if ust is not None and alt is not None and alt < ust - 0.01:
        return f"Derinlik aralığı ters: {ust:g}–{alt:g} m."
    for deger in (ust, alt):
        neden = uzak_mi(deger, log, maks)
        if neden:
            return neden
    return ""


def _log_sec(adaylar: list[float], maks: float) -> tuple[float | None, list[str]]:
    """Log başlığı ya da son log kotu. Ayrışma lejantı kuyu boyu olmaz.

    Adaylar küçükten büyüğe zincirlenmez. 0, 3, 5, 10, 20 m'nin ardından
    gelen 25, 35, 50, 75, 90 lejantı logu 90 m yapmaz. Lejanttan başka
    güvenilir kot yoksa derinlik boş kalır.
    """
    nedenler = []
    makul = []
    for ham in adaylar:
        if ham is None:
            continue
        deger = float(ham)
        if deger < 0 or deger > maks:
            metin = uzak_mi(deger, None, maks)
            if metin:
                nedenler.append(metin + " Kuyu boyuna yazılmadı.")
            continue
        makul.append(round(deger, 2))
    if not makul:
        return None, nedenler
    pozitif = sorted({d for d in makul if d > 0})
    if not pozitif:
        return None, nedenler
    loglar = [d for d in pozitif if d not in _AYRISMA_OLCEGI]
    lejant = [d for d in pozitif if d in _AYRISMA_OLCEGI]
    if loglar and len(lejant) >= 3 and all(d > max(loglar) for d in lejant):
        for deger in lejant:
            nedenler.append(f"Derinlik {deger:g} m ayrışma lejantından; kuyu boyuna yazılmadı.")
        return max(loglar), nedenler
    if not loglar and lejant:
        for deger in lejant:
            nedenler.append(f"Derinlik {deger:g} m ayrışma lejantından; kuyu boyuna yazılmadı.")
        return None, nedenler
    # Tek lejant sayısı logun çok ötesindeyse (21 m yanında 90) boya yazılmaz.
    # Logun hemen sonundaki 50 m ise son log kotu olarak kalır.
    havuz = list(loglar)
    if loglar:
        tavan = max(loglar)
        for deger in lejant:
            if uzak_mi(deger, tavan, maks):
                nedenler.append(f"Derinlik {deger:g} m ayrışma lejantından; kuyu boyuna yazılmadı.")
            else:
                havuz.append(deger)
    else:
        havuz = list(pozitif)
    havuz = sorted(set(havuz))
    sec = havuz[0]
    for deger in havuz[1:]:
        if uzak_mi(deger, sec, maks):
            nedenler.append(
                f"Derinlik {deger:g} m, log derinliği {sec:g} m'nin çok ötesinde. Kuyu boyuna yazılmadı."
            )
            continue
        sec = deger
    return sec, nedenler


def _tabaka_dipleri(saha, no: str, maks: float) -> list[float]:
    dipler = []
    for tabaka in saha.tabakalar:
        if tabaka.sondaj != no or not tabaka.cizilir or tabaka.alt_m <= tabaka.ust_m:
            continue
        if lejant_metni(" ".join((tabaka.tanim, tabaka.not_, tabaka.birim))):
            continue
        if satir_parca((tabaka.tanim, tabaka.not_, tabaka.birim)):
            continue
        if 0 <= tabaka.alt_m <= maks:
            dipler.append(float(tabaka.alt_m))
    return dipler


def _lejantlari_ayir(saha) -> None:
    """Açıklama ve ayrışma lejantı ne kuyu boyu ne de sahne ölçeği olur."""
    for tabaka in saha.tabakalar:
        if not lejant_metni(" ".join((tabaka.tanim, tabaka.not_, tabaka.birim))):
            continue
        tabaka.supheli = True
        tabaka.cizilir = False
        ek = lejant_nedeni(" ".join((tabaka.tanim, tabaka.not_, tabaka.birim)), tabaka.alt_m) or (
            "Lejant kuyu boyuna ve sahneye yazılmadı."
        )
        if ek not in (tabaka.not_ or ""):
            tabaka.not_ = (tabaka.not_ + " " if tabaka.not_ else "") + ek
    for deney in saha.deneyler:
        metin = " ".join(deney.notlar + [str(v) for v in deney.parametreler.values() if isinstance(v, str)])
        if not lejant_metni(metin):
            continue
        deney.supheli = True
        deney.cizilir = False
        der = deney.derinlik_m if deney.derinlik_m is not None else deney.alt_m
        ek = lejant_nedeni(metin, float(der) if der is not None else 0.0) or (
            "Lejant kuyu boyuna ve sahneye yazılmadı."
        )
        if ek not in deney.notlar:
            deney.notlar.append(ek)
    for tabaka in saha.tabakalar:
        if not satir_parca((tabaka.tanim, tabaka.not_, tabaka.birim)):
            continue
        tabaka.supheli = True
        tabaka.cizilir = False
        ek = f"Derinlik {tabaka.alt_m:g} m okuma parçası; kuyu boyuna yazılmadı."
        if ek not in (tabaka.not_ or ""):
            tabaka.not_ = (tabaka.not_ + " " if tabaka.not_ else "") + ek
    for deney in saha.deneyler:
        metinler = [str(v) for v in deney.parametreler.values()] + list(deney.notlar)
        if not satir_parca(metinler):
            continue
        deney.supheli = True
        deney.cizilir = False
        der = deney.derinlik_m if deney.derinlik_m is not None else deney.alt_m
        if der is None:
            continue
        ek = f"Derinlik {float(der):g} m okuma parçası; kuyu boyuna yazılmadı."
        if ek not in deney.notlar:
            deney.notlar.append(ek)


def olculeri_denetle(saha) -> None:
    """Log boyunu seçer, aşırı derinlik ve YASS'ı şüpheliye alır, sahneden çıkarır."""
    maks = maks_derinlik(saha)
    _lejantlari_ayir(saha)
    for sondaj in saha.sondajlar:
        if sondaj.no == ATANMAMIS:
            for ham in sondaj.derinlik_adaylari:
                neden = uzak_mi(ham, None, maks)
                if neden:
                    isaretle(sondaj, "Derinlik", neden + " Atanmamış satır sahne ölçeğine yazılmadı.")
            sondaj.derinlik_m = None
            sondaj.derinlik_log_m = None
            continue
        aday = list(sondaj.derinlik_adaylari)
        if not aday and sondaj.derinlik_m is not None:
            aday = [float(sondaj.derinlik_m)]
        sec, nedenler = _log_sec(aday, maks)
        dipler = _tabaka_dipleri(saha, sondaj.no, maks)
        tabaka_log, _tabaka_neden = _log_sec(dipler, maks)
        if sec is not None and tabaka_log is not None and uzak_mi(sec, tabaka_log, maks):
            nedenler.append(
                f"Derinlik {sec:g} m, log tabanı {tabaka_log:g} m'nin çok ötesinde. Log derinliği kullanıldı."
            )
            sec = tabaka_log
        elif sec is None and tabaka_log is not None:
            sec = tabaka_log
        if sec is not None:
            sondaj.derinlik_log_m = sec
            sondaj.derinlik_m = sec
        elif sondaj.derinlik_m is not None and uzak_mi(sondaj.derinlik_m, None, maks):
            isaretle(
                sondaj,
                "Derinlik",
                uzak_mi(sondaj.derinlik_m, None, maks) + " Kuyu boyuna yazılmadı.",
            )
            sondaj.derinlik_m = None
            sondaj.derinlik_log_m = None
        for neden in nedenler:
            isaretle(sondaj, "Derinlik", neden)

    loglar = {s.no: s.derinlik_log_m if s.derinlik_log_m is not None else s.derinlik_m for s in saha.sondajlar}

    for deney in saha.deneyler:
        log = None if deney.sondaj == ATANMAMIS else loglar.get(deney.sondaj)
        neden = aralik_sorunu(deney.ust_m, deney.alt_m if deney.alt_m is not None else deney.derinlik_m, log, maks)
        if not neden and deney.derinlik_m is not None and deney.ust_m is None and deney.alt_m is None:
            neden = uzak_mi(deney.derinlik_m, log, maks)
        if neden:
            deney.supheli = True
            deney.cizilir = False
            if "Derinlik" not in deney.supheli_alanlar:
                deney.supheli_alanlar.append("Derinlik")
            tam = neden + " Sahne ölçeğine ve kuyu boyuna yazılmadı."
            if tam not in deney.notlar:
                deney.notlar.append(tam)

    for tabaka in saha.tabakalar:
        log = None if tabaka.sondaj == ATANMAMIS else loglar.get(tabaka.sondaj)
        neden = aralik_sorunu(tabaka.ust_m, tabaka.alt_m, log, maks)
        if neden and neden not in (tabaka.not_ or ""):
            tabaka.supheli = True
            tabaka.cizilir = False
            ek = neden + " Tabaka sahneye çizilmedi."
            tabaka.not_ = (tabaka.not_ + " " if tabaka.not_ else "") + ek

    for hat in saha.jeofizik:
        for seviye in hat.seviyeler:
            neden = aralik_sorunu(seviye.ust_m, seviye.alt_m, None, maks)
            if neden:
                seviye.supheli = True
                seviye.cizilir = False
                if "Derinlik" not in seviye.supheli_alanlar:
                    seviye.supheli_alanlar.append("Derinlik")
                tam = neden + " Jeofizik dilimi sahneye çizilmedi."
                if tam not in seviye.notlar:
                    seviye.notlar.append(tam)

    for sondaj in saha.sondajlar:
        if sondaj.no == ATANMAMIS or sondaj.derinlik_log_m is not None or sondaj.derinlik_m is not None:
            continue
        aday = []
        for tabaka in saha.tabakalar:
            if tabaka.sondaj == sondaj.no and tabaka.cizilir and tabaka.alt_m > tabaka.ust_m:
                aday.append(float(tabaka.alt_m))
        for deney in saha.deneyler:
            if deney.sondaj != sondaj.no or not deney.cizilir:
                continue
            for deger in (deney.alt_m, deney.derinlik_m, deney.ust_m):
                if deger is not None and not uzak_mi(float(deger), None, maks):
                    aday.append(float(deger))
        if aday:
            sec, deney_neden = _log_sec(aday, maks)
            for neden in deney_neden:
                isaretle(sondaj, "Derinlik", neden)
            if sec is not None:
                sondaj.derinlik_m = sec
                isaretle(
                    sondaj,
                    "Derinlik",
                    f"Log başlığı okunamadı. Kuyu boyu son deney kotu {sec:g} m olarak alındı.",
                )

    for sondaj in saha.sondajlar:
        if sondaj.yass_m is None:
            continue
        tavan = sondaj.derinlik_m if sondaj.derinlik_m is not None else sondaj.derinlik_log_m
        if tavan is not None and sondaj.yass_m > tavan + 0.05:
            isaretle(
                sondaj,
                "YASS",
                f"YASS {tr_sayi(sondaj.yass_m, 0)} m kuyudan derin (kuyu {tr_sayi(tavan)} m'den büyük), sahneye çizilmedi.",
            )
            sondaj.yass_haric = True
        elif uzak_mi(sondaj.yass_m, None, maks):
            isaretle(sondaj, "YASS", uzak_mi(sondaj.yass_m, None, maks) + " Sahneye çizilmedi.")
            sondaj.yass_haric = True


def yerel_basligi_duzelt(saha) -> None:
    """Bütün kuyular yerel ızgaradaysa proje datumu eksen başlığına sızmasın."""
    if not saha.sondajlar:
        return
    yerel = {YEREL_ETIKET, "lokal"}
    if all((s.koordinat_sistemi or "") in yerel for s in saha.sondajlar):
        saha.koordinat_sistemi = YEREL_ETIKET
        saha.dilim = None


def supheli_listesi(saha) -> list[str]:
    """Şüpheli paneli: kuyu alanları, deneyler, tabakalar ve jeofizik."""
    satirlar: list[str] = []
    for sondaj in saha.sondajlar:
        if not sondaj.supheli:
            continue
        notlar = list(sondaj.notlar)
        alanlar = sondaj.supheli_alanlar or ["değer"]
        for alan in alanlar:
            bagli = [n for n in notlar if not_bu_alan(n, alan)]
            for not_ in bagli:
                notlar.remove(not_)
            if not bagli and len(alanlar) == 1 and notlar:
                bagli = notlar
                notlar = []
            if not bagli:
                bagli = [""]
            deger = {
                "Y": sondaj.y_dogu,
                "X": sondaj.x_kuzey,
                "Kot": sondaj.kot_m,
                "Derinlik": sondaj.derinlik_m,
                "YASS": sondaj.yass_m,
            }.get(alan)
            guven = sondaj.guven.get(alan)
            for not_ in bagli:
                satirlar.append(_satir(sondaj.no, alan, deger, guven, not_))
        for not_ in notlar:
            satirlar.append(f"? {sondaj.no} · {not_}")
    for deney in saha.deneyler:
        if not deney.supheli and deney.cizilir:
            continue
        der = deney.orta_derinlik()
        neden = deney.notlar[0] if deney.notlar else ", ".join(deney.supheli_alanlar)
        guven = deney.guven.get(deney.supheli_alanlar[0]) if deney.supheli_alanlar else None
        metin = f"? {deney.sondaj} · {deney_adi(deney.tur)} · {tr_sayi(der) if der is not None else '—'} m · {neden}"
        if guven is not None:
            metin += f" · güven {tr_sayi(guven, 0)}"
        satirlar.append(metin)
    for tabaka in saha.tabakalar:
        if not tabaka.supheli and tabaka.cizilir:
            continue
        satirlar.append(
            f"? {tabaka.sondaj} · Tabaka · {tr_sayi(tabaka.ust_m)}–{tr_sayi(tabaka.alt_m)} m · {tabaka.not_ or tabaka.tanim}"
        )
    for hat in saha.jeofizik:
        for seviye in hat.seviyeler:
            if not seviye.supheli and seviye.cizilir:
                continue
            alan = ", ".join(seviye.supheli_alanlar) or "Jeofizik"
            deger = seviye.vs_m_s if seviye.vs_m_s is not None else seviye.vp_m_s
            if deger is None:
                deger = seviye.ozdirenc_ohm_m
            guven = next(iter(seviye.guven.values()), None) if seviye.guven else None
            neden = seviye.notlar[0] if seviye.notlar else ""
            satirlar.append(_satir(hat.ad, alan, deger, guven, neden or f"{tr_sayi(seviye.ust_m)}–{tr_sayi(seviye.alt_m)} m"))
        for etiket in hat.etiketler:
            if not etiket.supheli:
                continue
            satirlar.append(_satir(etiket.hat or hat.ad, etiket.alan, etiket.deger, etiket.guven, etiket.not_))
    return satirlar


def _satir(yer: str, alan: str, deger, guven, not_: str) -> str:
    parca = [f"? {yer}", alan]
    metin_not = not_ or ""
    if deger is not None and not _notta(deger, metin_not):
        parca.append(tr_sayi(deger))
    if guven is not None and "güven" not in metin_not:
        parca.append(f"güven {tr_sayi(guven, 0)}")
    if metin_not:
        parca.append(metin_not)
    return " · ".join(parca)


def _notta(deger, not_: str) -> bool:
    if not not_:
        return False
    try:
        sayi = float(deger)
    except (TypeError, ValueError):
        return str(deger) in not_
    return f"{sayi:g}" in not_ or str(int(sayi)) in not_


def sahne_kutusu(sahne) -> tuple[list[float], list[float], list[float]]:
    """Adı belli kuyuların kotu ve kabul edilen boyu. Atanmamış ve aşırı dilim dışarıda."""
    maks = maks_derinlik(sahne.saha)
    named = [k for k in sahne.konum.values() if k.no != ATANMAMIS] or list(sahne.konum.values())
    if not named:
        return [0.0], [0.0], [0.0]
    xs = [k.dogu for k in named]
    ys = [k.kuzey for k in named]
    zs = []
    boylar = []
    for k in named:
        der = k.derinlik if 0 <= k.derinlik <= maks else 0.0
        boylar.append(der)
        zs.append(k.kot)
        zs.append(k.kot - der)
    tavan = max(boylar) if boylar else 0.0
    if xs:
        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)
        pad = max(30.0, 0.5 * max(xmax - xmin, ymax - ymin, 1.0))
        for hat in sahne.jeofizik:
            for dogu, kuzey, kot in hat.noktalar:
                if not (xmin - pad <= dogu <= xmax + pad and ymin - pad <= kuzey <= ymax + pad):
                    continue
                xs.append(dogu)
                ys.append(kuzey)
                zs.append(kot)
                for dil in hat.dilimler:
                    if dil.alt < dil.ust or dil.alt > maks:
                        continue
                    if tavan and dil.alt > tavan + max(15.0, 0.5 * tavan):
                        continue
                    zs.append(kot - dil.alt)
    return _dayanikli(xs, [k.dogu for k in named]), _dayanikli(ys, [k.kuzey for k in named]), _dayanikli(zs, zs[: len(named) * 2])


def _dayanikli(degerler: list[float], cekirdek: list[float]) -> list[float]:
    if len(degerler) < 4:
        return list(degerler)
    sirali = sorted(degerler)
    med = sirali[len(sirali) // 2]
    sapma = sorted(abs(v - med) for v in degerler)
    mad = sapma[len(sapma) // 2]
    esik = max(25.0, 8.0 * mad)
    secilen = [v for v in degerler if abs(v - med) <= esik]
    for deger in cekirdek:
        if deger not in secilen:
            secilen.append(deger)
    return secilen or list(cekirdek)
