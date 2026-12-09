"""Geoteknik raporun kendi tabloları arasındaki tutarlılık.

Ayrı veri raporu yokken SPT, laboratuvar özeti, Vs ve hesap tabloları
birbiriyle karşılaştırılır. Bu, veri raporu çapraz kontrolünün yerine geçmez.
"""

from __future__ import annotations

import math

from geokontrol.sonuc import LITERATUR, TUTARLILIK, YONETMELIK, Sonuc
from geokontrol.sivilasma import rd_tbdy, tbdy_nokta
from geokontrol.zemin_sinifi import harmonik, sinif_cu, sinif_n, sinif_vs

KAYNAK = (
    "Geoteknik raporun kendi tabloları arasındaki tutarlılık "
    "(SPT özeti, Vs, laboratuvar ortalaması ve hesap tablosu)."
)


def _ort(degerler: list[float]) -> float | None:
    if not degerler:
        return None
    return sum(degerler) / len(degerler)


def hesapla(veri: dict) -> list[Sonuc]:
    ic = veri.get("icinde") or {}
    out: list[Sonuc] = []
    if not ic:
        return out

    def ekle(kod, ad, hesap, rapor, birim, formul, kaynak, tur=TUTARLILIK, not_="", esas=False, ara=None):
        out.append(Sonuc(
            "İç tutarlılık", kod, ad, hesap, birim, formul, kaynak, tur,
            esas=esas, rapor=rapor, not_=not_, ara=ara or {},
        ))

    olcum = [float(x) for x in ic.get("vs30_olcumler") or []]
    if olcum and ic.get("vs30_ortalama_tablo") is not None:
        ekle(
            "vs30_ortalama_tablo",
            "Tablodaki (Vs)30 ortalaması, ölçümlerin aritmetik ortalaması",
            _ort(olcum), float(ic["vs30_ortalama_tablo"]), "m/s",
            "ortalama = Σ (Vs)30 / n",
            KAYNAK + " Ölçüm listesi rapordaki MASW özet tablosudur.",
            ara={"olcumler": olcum},
        )
    if olcum and ic.get("vs30_ortalama_metin") is not None:
        ekle(
            "vs30_ortalama_metin",
            "Metindeki Vs30 ortalaması, ölçümlerin aritmetik ortalaması",
            _ort(olcum), float(ic["vs30_ortalama_metin"]), "m/s",
            "ortalama = Σ (Vs)30 / n",
            KAYNAK,
        )

    tabakalar = ic.get("masw_tabakalar") or []
    if tabakalar and ic.get("masw_vs30_rapor") is not None:
        cift = [(float(h), float(vs)) for h, vs in tabakalar]
        vs30, _kal, notu = harmonik(cift)
        ekle(
            "masw_vs30",
            "MASW tabaka hesabı (Vs)30",
            vs30, float(ic["masw_vs30_rapor"]), "m/s",
            "(Vs)30 = 30 / Σ(hi/Vs,i)",
            "TBDY 2018 Denk. (16.2). Raporun kendi tabaka tablosu ile karşılaştırılır.",
            YONETMELIK, not_=notu, esas=True,
        )

    nlist = [float(x) for x in ic.get("n60_30_liste") or []]
    if nlist and ic.get("n60_30_rapor") is not None:
        ekle(
            "n60_ortalama",
            "(N60)30 listesinin aritmetik ortalaması",
            _ort(nlist), float(ic["n60_30_rapor"]), "darbe/30 cm",
            "ortalama = Σ (N60)30 / n  (rapor aritmetik ortalama yazıyorsa)",
            KAYNAK + " TBDY Denk. (16.2) harmonik ortalamadır; tabloda sondaj sondaj verilen "
            "temsilî değerlerin aritmetik ortalaması ayrı bir tutarlılık kontrolüdür.",
            not_=f"Bu sayılarla parametre sınıfı {sinif_n(_ort(nlist))}.",
        )
    culist = [float(x) for x in ic.get("cu30_liste") or []]
    if culist and ic.get("cu30_rapor") is not None:
        ekle(
            "cu30_ortalama",
            "(cu)30 listesinin aritmetik ortalaması",
            _ort(culist), float(ic["cu30_rapor"]), "kPa",
            "ortalama = Σ (cu)30 / n",
            KAYNAK,
            not_=f"Bu sayılarla parametre sınıfı {sinif_cu(_ort(culist))}.",
        )
    if ic.get("vs30_sinif_icin") is not None:
        vs = float(ic["vs30_sinif_icin"])
        ekle(
            "sinif_parametre",
            "Sıvılaşma bayrağı olmadan parametre sınıfı",
            sinif_vs(vs), ic.get("dogal_sinif_rapor") or "ZD", "—",
            "Tablo 16.1, (Vs)30",
            "TBDY 2018 Tablo 16.1. Sıvılaşabilir zemin ayrıca ZF koşuludur.",
            YONETMELIK, esas=True,
            not_=f"(Vs)30={vs:.0f} m/s → {sinif_vs(vs)}.",
        )

    if ic.get("rd_yazim_hatali"):
        out.append(Sonuc(
            "İç tutarlılık", "rd_yazim",
            "rd formülünün metindeki katsayısı",
            "0,0765", "1/m",
            "TBDY Denk. (16B.6): rd = 1 − 0,00765 z  (z ≤ 9,15 m)",
            "TBDY 2018 Denk. (16B.6). Metinde 0,0765 yazılması katsayının 10 katıdır.",
            YONETMELIK, esas=True, rapor="0,00765",
            not_=(
                "Hesap tablosundaki rd değerleri doğru katsayı ile uyumludur "
                "(örneğin z=18 m için rd≈0,69). Hatalı olan anlatım denklemidir."
            ),
        ))

    if ic.get("Df_m") and ic.get("B_m") and ic.get("k_rapor") is not None:
        dfb = float(ic["Df_m"]) / float(ic["B_m"])
        atan = math.atan(dfb)
        ekle(
            "k_derinlik",
            "Derinlik katsayısı k, Df/B",
            dfb, float(ic["k_rapor"]), "—",
            "Tablodaki k, Df/B ile karşılaştırılır.",
            KAYNAK + " Vesic/Hansen derinlik katsayısı Ek D'de yoktur.",
            LITERATUR,
            not_=f"Metin k = arctan(Df/B) diyor. arctan radyan = {atan:.3f}.",
        )
        ekle(
            "k_arctan",
            "Derinlik katsayısı k, arctan(Df/B)",
            atan, float(ic["k_rapor"]), "rad",
            "k ?= arctan(Df/B)  (rapor metnindeki tanım)",
            KAYNAK,
            not_="Tablodaki k, arctan değil Df/B'dir. Metin ile sayı çelişir.",
        )

    if ic.get("qk_kPa") and ic.get("qt_kPa") is not None:
        qt = float(ic["qk_kPa"]) / 1.4
        ekle(
            "qt_bolu_gammar",
            "qt = qk / 1,4",
            qt, float(ic["qt_kPa"]), "kPa",
            "qt = qk / γRv , γRv = 1,4",
            "TBDY 2018 Denk. (16.7) ve Tablo 16.2",
            YONETMELIK, esas=True,
        )
    if ic.get("sigma_d_kPa") is not None and ic.get("gamma_kN_m3") and ic.get("Df_m"):
        ekle(
            "sigma_d_gamma_df",
            "Rapordaki σD, γ·Df",
            float(ic["gamma_kN_m3"]) * float(ic["Df_m"]),
            float(ic["sigma_d_kPa"]), "kPa",
            "σD ?= γ · Df",
            KAYNAK,
            not_="Yeraltı suyu varsa toplam gerilme γ ve γsat ile dilim dilim kurulmalıdır.",
        )

    if ic.get("ks_sf") and ic.get("qt_kPa") is not None and ic.get("ks_kN_m3") is not None:
        hesap = 40.0 * float(ic["ks_sf"]) * float(ic["qt_kPa"])
        ekle(
            "ks_bowles_sf",
            "Bowles ifadesi 40·SF·qt",
            hesap, float(ic["ks_kN_m3"]), "kN/m³",
            "ks = 40 · SF · qt",
            "Bowles (1996) yaklaşımı, raporun yazdığı biçim. Yönetmelik hükmü değildir. "
            "qt zaten qk/γR ise SF'nin tekrar çarpılması çifte azaltma/artırma tartışması doğurur.",
            LITERATUR,
        )
    if ic.get("ks_ton_m3") is not None and ic.get("ks_kN_m3") is not None:
        ekle(
            "ks_birim",
            "Yatak katsayısı ton/m³ karşılığı (1 t/m³ = 10 kN/m³)",
            float(ic["ks_kN_m3"]) / 10.0, float(ic["ks_ton_m3"]), "t/m³",
            "ks(t/m³) = ks(kN/m³) / 10",
            KAYNAK + " Birim çevrimi mühendislik ton-kuvvet kabulüdür.",
        )

    for blok in ic.get("bloklar") or []:
        qt = float(blok["qt_kPa"])
        ad = blok.get("ad") or "Blok"
        adli = blok.get("gerilmeler_adli") or {}
        if adli:
            ciftler = [(str(adg), float(deger)) for adg, deger in adli.items()]
        else:
            ciftler = [
                (f"gerilme {i + 1}", float(x))
                for i, x in enumerate(blok.get("gerilmeler") or [])
                if x is not None
            ]
        # kv (ton/m³) taban basıncı değildir; karşılaştırma ciftler'de yoktur.
        if not ciftler:
            continue
        for adg, qo in ciftler:
            out.append(Sonuc(
                "İç tutarlılık", f"qo_{ad}_{adg}",
                f"{ad}: {adg} taban gerilmesi ≤ qt",
                qo, "kPa", "qo ≤ qt  (TBDY Denk. 16.6)",
                "TBDY 2018 Denk. (16.6), Tablo 16.2 ile bulunan qt. "
                "Kolonlar: qt, oturma (cm), yük birleşimleri, yatak katsayısı. "
                "Yatak katsayısı bu karşılaştırmaya girmez.",
                YONETMELIK, esas=True,
                sinir=qt, sinir_yon="max",
                sinir_ad=f"{ad}: {adg} ≤ qt = {qt:.0f} kPa",
                not_=(
                    f"Tablodaki {adg} = {qo:.0f} kPa, qt = {qt:.0f} kPa. "
                    + (blok.get("degerlendirme") or "")
                ),
            ))
        metin = (blok.get("degerlendirme") or "").lower()
        tasiyor_sorun = "taşıma" in metin or "tasima" in metin
        hesap_sorun = any(qo > qt + 1e-6 for _adg, qo in ciftler)
        if metin:
            ekle(
                f"anlatim_{ad}",
                f"{ad}: taşıma gücü anlatımı ile qo≤qt",
                "sorun" if hesap_sorun else "yeterli",
                "sorun" if tasiyor_sorun else "yeterli",
                "—",
                "Anlatım, sayısal karşılaşmayla aynı yönde olmalı.",
                KAYNAK,
            )
        if blok.get("oturma_cm") is not None:
            s_cm = float(blok["oturma_cm"])
            s_mm = s_cm * 10.0
            out.append(Sonuc(
                "İç tutarlılık", f"oturma_sinir_{ad}",
                f"{ad}: oturma, 50 mm örneğine karşı",
                s_mm, "mm", "s ≤ 50 mm",
                "TS EN 1997-1 hizmet görebilirlik örneği (50 mm). TBDY sayı vermez; ulusal ek doğrulanmadı.",
                "ts_en", esas=False,
                sinir=50.0, sinir_yon="max",
                sinir_ad=f"{ad}: oturma ≤ 50 mm",
                not_=(
                    f"Tablodaki oturma {s_cm:.2f} cm ({s_mm:.0f} mm). "
                    "Birim cm'dir; 150–350 mm okuması santimetrenin 10 katıdır, kolon kayması değildir."
                ),
            ))

    for i, satir in enumerate(ic.get("sivilasma_satirlari") or [], start=1):
        try:
            tb = tbdy_nokta(
                float(satir["N"]), float(satir["sigma_eff"]), float(satir["sigma_v"]),
                float(satir.get("FC") or 0), float(satir.get("CR") or 1),
                float(satir.get("CS") or 1), float(satir.get("CB") or 1),
                float(satir.get("CE") or 1), float(satir.get("Mw") or 7.5),
                float(satir["SDS"]), float(satir["z"]),
            )
        except (KeyError, ValueError, ZeroDivisionError):
            continue
        fs = None if math.isinf(tb["FS"]) else tb["FS"]
        out.append(Sonuc(
            "İç tutarlılık", f"liq_FS_{i}",
            f"Sıvılaşma satırı z={satir['z']} m FS",
            fs if fs is not None else "sıvılaşma beklenmez", "—",
            "TBDY EK 16B",
            "TBDY 2018 EK 16B. Rapor tablosundaki girdilerle yeniden hesap.",
            YONETMELIK, esas=True, rapor=satir.get("FS"),
            ara={"CN": tb["CN"], "rd": tb["rd"], "N1_60f": tb["N1_60f"]},
            not_="" if float(satir["z"]) <= 20 else "Derinlik 20 m'den büyük; TBDY 16.6.2 tanımı 20 m'ye kadardır.",
        ))
        out.append(Sonuc(
            "İç tutarlılık", f"liq_rd_{i}",
            f"rd, z={satir['z']} m",
            rd_tbdy(float(satir["z"])), "—",
            "Denk. (16B.6)",
            "TBDY 2018 Denk. (16B.6)",
            YONETMELIK, rapor=satir.get("rd"),
        ))

    for i, satir in enumerate(ic.get("iyilestirme_satirlari") or [], start=1):
        sr = float(satir["SR"])
        once = float(satir["FS_once"])
        if sr <= 0:
            continue
        ekle(
            f"iyilestirme_{i}",
            f"İyileştirme sonrası FS, z={satir.get('z')} m",
            once / sr, float(satir["FS_sonra"]), "—",
            "FS_sonra = FS_önce / SR  (raporun yazdığı bağıntı)",
            "Rapor iç tutarlılığı. SR yöntemi TBDY EK 16B'de yoktur; DSM/jet literatür adımıdır.",
            LITERATUR,
        )

    if ic.get("kazi_derinlik_m") and ic.get("kazi_hesap_yok"):
        out.append(Sonuc(
            "İç tutarlılık", "kazi_eksik_hesap",
            "İksa bölümünde hesap",
            "yok", "—",
            "KDYY Tablo 1.1 kategori, deplasman sınırı ve stabilite hesabı",
            "Kazı Destek Yapıları Hakkında Yönetmelik (RG 18.12.2022/32047). "
            f"Raporda kazı derinliği {ic['kazi_derinlik_m']} m ve yönetmelik adı var; "
            "kategori, güvenlik sayısı ve deplasman hesabı görülmedi.",
            YONETMELIK, esas=True, rapor="var",
        ))

    if ic.get("dusuk_metin_sayfa", 0):
        out.append(Sonuc(
            "İç tutarlılık", "grafik_sayfalar",
            "Metni az, görseli olan sayfalar",
            int(ic["dusuk_metin_sayfa"]), "sayfa",
            "Şekil sayfaları",
            "Bu sayfalar grafik/kesit görselidir. Türkçe Tesseract ile denenen OCR eksen değerlerini "
            "güvenilir vermez; bu yüzden hesaplara katılmadı.",
            TUTARLILIK, esas=False,
            not_="İsteğe bağlı OCR `geokontrol pdf --ocr` ile açılır; grafik sayfalarda sonuç yine güvensizdir.",
        ))
    return out
