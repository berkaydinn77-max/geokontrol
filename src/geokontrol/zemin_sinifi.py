"""TBDY 2018 yerel zemin sınıfı. Denk. (16.2), Tablo 16.1, Madde 16.4."""

from __future__ import annotations

from geokontrol.sonuc import YONETMELIK, Sonuc

KAYNAK = (
    "TBDY 2018 Tablo 16.1, Denk. (16.2), Madde 16.4.2 ve 16.4.3. "
    "Vs jeofizik olarak esastır (Madde 16.2). "
    "Sınırda daha elverişsiz (daha yumuşak) sınıf seçilir: "
    "Vs=760 → ZC, Vs=360 → ZD, Vs=180 → ZD (ZE tanımı <180)."
)


def harmonik(ciftler: list[tuple[float, float]], hedef_m: float = 30.0) -> tuple[float | None, float, str]:
    """(kalınlık, değer) listesinden hedef_m / Σ(h/değer).

    Profil 30 m'den kısaysa uzatılmaz; None ve uyarı döner.
    Uzunsa son tabaka kesilir.
    """
    kalan = hedef_m
    kullanilan = 0.0
    toplam = 0.0
    notlar = []
    for h, v in ciftler:
        if kalan <= 1e-9:
            break
        if v is None or v <= 0 or h is None or h <= 0:
            continue
        al = min(h, kalan)
        toplam += al / v
        kullanilan += al
        kalan -= al
    if kullanilan <= 0 or toplam <= 0:
        return None, 0.0, "Hesaplanacak tabaka yok."
    if abs(kullanilan - hedef_m) > 0.05:
        return None, kullanilan, (
            f"Profil kalınlığı {kullanilan:.2f} m; Denk. (16.2) üst 30 m içindir. "
            "Eksik kısım son tabaka ile uzatılmadı."
        )
    return hedef_m / toplam, kullanilan, "Üst 30 m kullanıldı."


def sinif_vs(vs: float) -> str:
    if vs > 1500:
        return "ZA"
    if vs > 760:
        return "ZB"
    if vs > 360:
        return "ZC"
    if vs >= 180:
        return "ZD"
    return "ZE"


def sinif_n(n: float) -> str:
    if n > 50:
        return "ZC"
    if n >= 15:
        return "ZD"
    return "ZE"


def sinif_cu(cu: float) -> str:
    if cu > 250:
        return "ZC"
    if cu >= 70:
        return "ZD"
    return "ZE"


def zf_gerekce(g: dict) -> str | None:
    if g.get("sivilsabilir"):
        return "Tablo 16.1 ZF: depremde çökme / sıvılaşabilir zemin."
    if g.get("hassas_kil") or g.get("gocmeli"):
        return "Tablo 16.1 ZF: yüksek derecede hassas kil veya göçebilir zemin."
    turba = g.get("turba_kalinlik_m") or 0
    if turba > 3:
        return "Tablo 16.1 ZF: turba veya yüksek organik kil toplam kalınlığı > 3 m."
    pi50 = g.get("yuksek_plastisiteli_kil_m") or 0
    if pi50 > 8:
        return "Tablo 16.1 ZF: PI>50 kil toplam kalınlığı > 8 m."
    yumusak = g.get("yumusak_orta_kil_m") or 0
    if yumusak > 35:
        return "Tablo 16.1 ZF: yumuşak veya orta katı kil > 35 m."
    return None


def ze_ozel(g: dict) -> bool:
    """PI>20, w>%40, cu<25 kPa ve toplam kalınlık > 3 m."""
    return bool(
        (g.get("yumusak_kil_kalinlik_m") or 0) > 3
        and (g.get("yumusak_kil_PI") or 0) > 20
        and (g.get("yumusak_kil_w_yuzde") or 0) > 40
        and (g.get("yumusak_kil_cu_kPa") is not None)
        and float(g["yumusak_kil_cu_kPa"]) < 25
    )


def hesapla(g: dict) -> list[Sonuc]:
    katmanlar = g.get("katmanlar") or []
    vs_c = [(k.get("kalinlik_m"), k.get("vs_m_s")) for k in katmanlar]
    n_c = [(k.get("kalinlik_m"), k.get("N60")) for k in katmanlar]
    cu_c = [(k.get("kalinlik_m"), k.get("cu_kPa")) for k in katmanlar]
    vs30, hv, not_vs = harmonik(vs_c)
    n30, hn, not_n = harmonik(n_c)
    cu30, hc, not_cu = harmonik(cu_c)

    out: list[Sonuc] = []
    adaylar = []
    if vs30 is not None:
        adaylar.append(("Vs", sinif_vs(vs30)))
        out.append(Sonuc(
            "Zemin sınıfı", "Vs30", "(Vs)30",
            vs30, "m/s", "(Vs)30 = 30 / Σ(hi / Vs,i)",
            KAYNAK, YONETMELIK, esas=True, ara={"not": not_vs},
            rapor=g.get("rapor_vs30"),
        ))
    elif any(v for _, v in vs_c):
        out.append(Sonuc(
            "Zemin sınıfı", "Vs30", "(Vs)30",
            None, "m/s", "(Vs)30 = 30 / Σ(hi / Vs,i)",
            KAYNAK, YONETMELIK, esas=True, not_=not_vs,
        ))
    if n30 is not None:
        adaylar.append(("N60", sinif_n(n30)))
        out.append(Sonuc(
            "Zemin sınıfı", "N60_30", "(N60)30",
            n30, "darbe/30 cm", "(N60)30 = 30 / Σ(hi / N60,i)",
            KAYNAK, YONETMELIK, esas=True, rapor=g.get("rapor_n60_30"),
        ))
    if cu30 is not None:
        adaylar.append(("cu", sinif_cu(cu30)))
        out.append(Sonuc(
            "Zemin sınıfı", "cu30", "(cu)30",
            cu30, "kPa", "(cu)30 = 30 / Σ(hi / cu,i)",
            KAYNAK, YONETMELIK, esas=True, rapor=g.get("rapor_cu30"),
        ))

    zf = zf_gerekce(g)
    sinif = None
    gerekce = []
    if zf:
        sinif = "ZF"
        gerekce.append(zf)
    elif ze_ozel(g):
        sinif = "ZE"
        gerekce.append(
            "Tablo 16.1 ZE özel koşulu: PI>20, w>%40, cu<25 kPa ve kalınlık > 3 m."
        )
    elif vs30 is not None:
        sinif = sinif_vs(vs30)
        gerekce.append(f"Vs esastır (Madde 16.2): (Vs)30={vs30:.1f} m/s → {sinif}.")
        diger = [f"{ad}→{sn}" for ad, sn in adaylar if ad != "Vs" and sn != sinif]
        if diger:
            gerekce.append("Diğer parametreler farklı sınıf veriyor: " + ", ".join(diger) + ". Vs sonucu esas alındı.")
    elif adaylar:
        # Vs yok: verilen parametrelerin en yumuşak sınıfı
        sira = ["ZE", "ZD", "ZC", "ZB", "ZA"]
        sinif = sorted((sn for _, sn in adaylar), key=lambda s: sira.index(s))[0]
        gerekce.append(
            "Vs profili yok. Tablo 16.1 diğer sütunları kullanıldı; "
            "birden fazla sütun varsa daha yumuşak sınıf seçildi. "
            + ", ".join(f"{a}→{s}" for a, s in adaylar)
        )
    else:
        out.append(Sonuc(
            "Zemin sınıfı", "sinif", "Yerel zemin sınıfı",
            None, "—", "Tablo 16.1", KAYNAK, YONETMELIK, esas=True,
            not_="Vs, N60 veya cu profili yok.",
        ))
        return out

    kaya_ustu = g.get("kaya_ustu_zemin_m")
    if sinif in {"ZA", "ZB"} and kaya_ustu is not None and float(kaya_ustu) > 3:
        gerekce.append(
            f"Madde 16.4.3: temel tabanı ile kaya arasında {kaya_ustu} m > 3 m zemin var; "
            "ZA/ZB atanamaz. Sınıf ZC olarak düzeltildi."
        )
        sinif = "ZC"

    out.append(Sonuc(
        "Zemin sınıfı", "sinif", "Yerel zemin sınıfı",
        sinif, "—", "Tablo 16.1 ve Denk. (16.2)",
        KAYNAK, YONETMELIK, esas=True,
        ara={"adaylar": adaylar, "gerekce": gerekce},
        rapor=(g.get("rapor_sinif") or "").upper() or None,
        not_=" ".join(gerekce),
        varsayimlar=[
            "Ortalama, temel veya kazık başlığı alt kotundan itibaren 30 m için istenir (16.4.2). "
            "Katmanlar bu kottan itibaren girilmelidir.",
        ],
    ))
    return out
