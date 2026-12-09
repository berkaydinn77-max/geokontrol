"""Kazı, iksa ve dayanma yapısı.

Esas: Kazı Destek Yapıları Hakkında Yönetmelik (RG 18.12.2022/32047) eki
Tablo 1.1 ve md. 2.12.7–2.12.10; TBDY 16.12 dayanma yapısı.
Şevli kazı KDYY kapsamı dışındadır; 2018/10 Genelge §2 yalnızca uyarıdır.
"""

from __future__ import annotations

import math

from geokontrol.sonuc import LITERATUR, YONETMELIK, Sonuc

KAYNAK_KAT = (
    "Kazı Destek Yapıları Tasarım ve Uygulama Esasları Tablo 1.1 "
    "(Kazı Destek Yapıları Hakkında Yönetmelik, RG 18.12.2022/32047). "
    "Kalıcı olup Kategori 1 koşullarının tamamını sağlamayan yapılar Kategori 3'tür "
    "notu, 14.07.2026/33310 değişiklik metninin İMO karşılaştırmasından alındı; "
    "bu satır Resmî Gazete sayfası yeniden dizgi edilerek doğrulanmadı."
)
KAYNAK_DEP = (
    "Aynı esaslar md. 2.12.7 ankrajlı δh,lim = 0,003 H; "
    "md. 2.12.8 zemin çivili 0,005 H; md. 2.12.9 konsol 0,010 H; "
    "md. 2.12.10 içten destekli üst sınır 0,005 H."
)
KAYNAK_GENELGE = (
    "2018/10 sayılı Çevre ve Şehircilik Bakanlığı Genelgesi, kazı çukurları bölümü. "
    "Genelge, özel mevzuat çıkana kadar geçerli olduğunu yazar. "
    "Kazı Destek Yapıları Yönetmeliği (2022) destekli kazıyı düzenler ve şevli kazıyı "
    "kapsam dışı bırakır. Bu kalemler KALDI üretmez; yürürlük teyidi kullanıcıdadır."
)
KAYNAK_DEV = (
    "TBDY 2018 Denk. (16.21): Rdev / Edev ≥ γR,dev ve γR,dev ≥ 1,3. "
    "kh = 0,4 SDS / r , kv = 0,5 kh (Denk. 16.22, Tablo 16.7)."
)
KAYNAK_MO = (
    "TBDY 2018 Denk. (16.24) Mononobe-Okabe toplam aktif katsayısı. "
    "Statik Coulomb hali θ=0 için TS EN 1997-1 Ek C ile aynı aileden."
)

_SIKI = {
    "kaya", "sıkı", "siki", "çok sıkı", "cok siki", "katı", "kati", "çok katı",
    "cok kati", "sert", "ayrışmış kaya", "ayrismis kaya",
}


def _kategori_metin(deger) -> str | None:
    if deger is None or deger == "":
        return None
    if isinstance(deger, float) and deger.is_integer():
        return str(int(deger))
    if isinstance(deger, int) and not isinstance(deger, bool):
        return str(deger)
    return str(deger).strip()


def kategori(g: dict) -> tuple[int, list[str]]:
    """En ağır ölçüt. 1, 2 veya 3."""
    H = float(g.get("H_m") or 0.0)
    yass_ust = bool(g.get("yass_taban_ustunde"))
    zemin = (g.get("zemin_cinsi") or "").strip().lower()
    d = g.get("komsu_mesafe_m")
    cephe = g.get("cephe_m")
    omur = (g.get("omur") or "gecici").strip().lower()
    yatay = bool(g.get("yatay_eleman"))
    kotu_dolgu = bool(g.get("kotu_dolgu_2m"))
    gerekceler = []
    kat = 1

    def yukselt(k, mesaj):
        nonlocal kat
        if k > kat:
            kat = k
            gerekceler.append(mesaj)
        elif k == kat and k > 1:
            gerekceler.append(mesaj)

    if H > 25:
        yukselt(3, "Tablo 1.1: H > 25 m → Kategori 3.")
    elif H > 7:
        yukselt(2, "Tablo 1.1: 7 m < H ≤ 25 m → en az Kategori 2.")
    if yass_ust:
        yukselt(2, "Tablo 1.1: kazı tabanı üstünde yeraltı suyu Kategori 1 değildir.")
    zemin_kat1 = any(s in zemin for s in ("kaya", "sik", "sık", "kati", "katı", "sert"))
    if zemin and not zemin_kat1:
        yukselt(2, "Tablo 1.1: zemin, Kategori 1 listesinde değil (kaya; sıkı–çok sıkı kum/çakıl; katı–sert kil).")
    if kotu_dolgu:
        yukselt(3, "Tablo 1.1: 2 m'den kalın kontrolsüz dolgu / bitkisel / organik zemin Kategori 2 kapsamı dışındadır → Kategori 3.")
    if d is not None and H > 0 and float(d) <= H:
        yukselt(2, "Tablo 1.1: komşu yapı uzaklığı d ≤ H, Kategori 1 koşulu d > H sağlanmıyor.")
    if cephe is not None and float(cephe) > 200:
        yukselt(2, "Tablo 1.1: toplam cephe > 200 m, Kategori 1 dışıdır.")
    if yatay:
        yukselt(2, "Tablo 1.1: Kategori 1'de yatay eleman yoktur.")
    kalici = omur in {"kalici", "kalıcı", "permanent"}
    # Kategori 1 koşullarının tamamı
    kat1_tam = (
        H <= 7 and not yass_ust and (not zemin or zemin_kat1) and not kotu_dolgu
        and (d is None or float(d) > H) and (cephe is None or float(cephe) <= 200)
        and not yatay
    )
    if kalici and not kat1_tam:
        yukselt(3, "14.07.2026 değişiklik notu: Kategori 1'e girmeyen kalıcı kazı destek yapısı Kategori 3.")
    if kat == 2 and kalici:
        kat = 3
    if not gerekceler:
        gerekceler.append("Tablo 1.1 ölçütlerinin tamamı Kategori 1 ile uyumlu.")
    return kat, gerekceler


def deplasman_sinir_m(sistem: str, H: float) -> tuple[float, str]:
    s = (sistem or "").lower()
    if "konsol" in s:
        return 0.010 * H, "md. 2.12.9 konsol: δh ≤ 0,010 H"
    if "civi" in s or "çivi" in s or "nail" in s:
        return 0.005 * H, "md. 2.12.8 zemin çivisi: δh ≤ 0,005 H"
    if "icten" in s or "içten" in s or "strut" in s or "destekli" in s:
        return 0.005 * H, "md. 2.12.10 içten destek: üst sınır 0,005 H (aralık 0,0025H–0,005H)."
    return 0.003 * H, "md. 2.12.7 ankrajlı: δh ≤ 0,003 H (sistem belirtilmezse ankrajlı varsayıldı)."


def kh_istinat(sds: float, r: float) -> tuple[float, float]:
    kh = 0.4 * sds / r
    kv = 0.5 * kh
    return kh, kv


def mononobe_okabe_ka(phi: float, delta: float, beta: float, psi: float, theta: float) -> float | None:
    """Denk. (16.24). Açılar derece. ψ duvarın yatayla yaptığı açı (düşey duvar 90).

    β > φ − θ ise Denk. (16.24b). Geçersiz karekökte None.
    """
    p, d, b, ps, th = map(math.radians, (phi, delta, beta, psi, theta))
    if beta > phi - theta and abs(beta - (phi - theta)) > 1e-6:
        # 16.24b sadeleşmiş hali, sürtünme terimi yok
        pay = math.sin(ps + p - th) ** 2
        payda = math.cos(th) * math.sin(ps) ** 2 * math.sin(ps - th - d)
        if abs(payda) < 1e-12:
            return None
        return pay / payda
    ic = math.sin(p + d) * math.sin(p - b - th)
    dis = math.sin(ps - th - d) * math.sin(ps + b)
    if dis <= 0 or ic < 0:
        return None
    kok = math.sqrt(ic / dis)
    pay = math.sin(ps + p - th) ** 2
    payda = (
        math.cos(th) * math.sin(ps) ** 2 * math.sin(ps - th - d) * (1.0 + kok) ** 2
    )
    if abs(payda) < 1e-12:
        return None
    return pay / payda


def rankine_ka(phi: float) -> float:
    return math.tan(math.radians(45.0 - phi / 2.0)) ** 2


def hesapla(g: dict) -> list[Sonuc]:
    out: list[Sonuc] = []
    if g.get("H_m") is None and g.get("iksa") is None and g.get("W_kN") is None:
        return out

    if g.get("H_m") is not None and (g.get("iksa") or g.get("kategori_hesapla", True)):
        kat, gerek = kategori(g)
        out.append(Sonuc(
            "Kazı", "kazi_kategori",
            "Kazı destek yapısı kategorisi",
            str(kat), "—",
            "Tablo 1.1 ölçütlerinin en ağır olanı",
            KAYNAK_KAT, YONETMELIK, esas=True,
            ara={"gerekceler": gerek},
            rapor=_kategori_metin(g.get("rapor_kategori")),
            not_=" ".join(gerek),
            varsayimlar=[
                "Kategori, tüm satırların aynı anda sağlandığı en düşük numaradır; "
                "bir satır daha yüksek kategori istiyorsa o alınır.",
            ],
        ))
        sistem = g.get("sistem") or ""
        if g.get("deplasman_mm") is not None:
            sinir_m, acik = deplasman_sinir_m(sistem, float(g["H_m"]))
            out.append(Sonuc(
                "Kazı", "kazi_deplasman",
                "Yanal deplasman",
                float(g["deplasman_mm"]), "mm",
                acik,
                KAYNAK_DEP, YONETMELIK, esas=True,
                sinir=sinir_m * 1000.0, sinir_yon="max",
                sinir_ad=f"KDYY {acik}",
            ))

    # Şevli kazı — genelge, KALDI yok
    if g.get("sevli"):
        notlar = []
        H = float(g.get("H_m") or 0)
        if g.get("yass_taban_ustunde"):
            notlar.append("Genelge §2.1: yeraltı suyu altında şevli kazıya izin vermez.")
        zemin = (g.get("zemin_cinsi") or "").lower()
        uygun = any(s in zemin for s in ("katı", "kati", "sert", "kaya", "kumtaşı", "kirectaşı", "kiltaşı"))
        kohezyonsuz = any(s in zemin for s in ("kum", "çakıl", "cakil", "kohezyonsuz"))
        if zemin and not uygun and not g.get("sev_koruma"):
            notlar.append("Genelge §2.1: katı–sert kohezyonlu zemin veya sayılan kayalar dışında korumasız şevli kazıya izin vermez.")
        if kohezyonsuz and H > 6:
            notlar.append("Genelge §2.2: kohezyonsuz zeminde toplam şev yüksekliği 6 m'yi aşmamalıdır.")
        if kohezyonsuz and H > 3 and not g.get("palye"):
            notlar.append("Genelge §2.2: şev yüksekliği 3 m'yi geçiyorsa en az 1,50 m palye.")
        if notlar:
            out.append(Sonuc(
                "Kazı", "sevli_kazi_genelge",
                "Şevli kazı — 2018/10 Genelge kontrolleri",
                "uyarı", "—", "Genelge §2",
                KAYNAK_GENELGE, YONETMELIK, esas=False,
                not_=" ".join(notlar),
            ))

    if g.get("H_m") and float(g["H_m"]) > 1.75 and not g.get("iksa") and not g.get("sevli"):
        out.append(Sonuc(
            "Kazı", "kazi_onlem_genelge",
            "1,75 m'den derin kazıda şev veya iksa",
            "belirtilmedi", "—",
            "Genelge giriş: 1,75 m'den derin kazı ya şevli ya da kazıdan önce iksa ile yapılır.",
            KAYNAK_GENELGE, YONETMELIK, esas=False,
            not_=(
                "Planlı Alanlar İmar Yönetmeliği md. 5/32, destek yapısı tasarlanırsa "
                "Kazı Destek Yapıları Yönetmeliği'ne uyulmasını ister; her kazıda iksa şartı koymaz. "
                "Bu kalem bilgi/uyarıdır."
            ),
        ))

    # Dayanma / devrilme
    if g.get("W_kN") and g.get("x_m") and g.get("Pa_kN") and g.get("y_m"):
        W = float(g["W_kN"])
        x = float(g["x_m"])
        Pa = float(g["Pa_kN"])
        y = float(g["y_m"])
        fs = (W * x) / (Pa * y) if Pa * y else math.inf
        deprem = bool(g.get("depremli_duvar", True))
        out.append(Sonuc(
            "Kazı", "devrilme",
            "Devrilme güvenlik sayısı",
            fs, "—", "FS = (W · x) / (Pa · y)",
            KAYNAK_DEV, YONETMELIK, esas=True,
            rapor=g.get("rapor_FS_devrilme"),
            sinir=1.3 if deprem else None, sinir_yon="min",
            sinir_ad="TBDY Denk. (16.21): depremli devrilmede γR,dev ≥ 1,3",
            varsayimlar=["Statik durum için TBDY sayısal alt sınır vermez; yalnızca depremli durumda 1,3 aranır."],
        ))

    if g.get("SDS") and g.get("r") is not None:
        kh, kv = kh_istinat(float(g["SDS"]), float(g["r"]))
        out.append(Sonuc(
            "Kazı", "kh_istinat", "Dayanma yapısı kh",
            kh, "—", "kh = 0,4 SDS / r ; kv = 0,5 kh",
            KAYNAK_DEV, YONETMELIK, esas=True,
            ara={"kv": kv, "r": g["r"]},
            rapor=g.get("rapor_kh"),
            varsayimlar=["r Tablo 16.7: yer değiştiren ağırlık duvarı 2 veya 1,5; ankrajlı / yer değiştirmeyen 1,0."],
        ))
        if g.get("phi_derece") is not None:
            phi = float(g["phi_derece"])
            delta = float(g["delta_derece"]) if g.get("delta_derece") is not None else phi / 2.0
            beta = float(g.get("beta_derece") or 0.0)
            psi = float(g.get("psi_derece") or 90.0)
            theta = math.degrees(math.atan(kh / (1.0 - kv)))
            ka = mononobe_okabe_ka(phi, delta, beta, psi, theta)
            out.append(Sonuc(
                "Kazı", "Ka_mo",
                "Toplam aktif toprak basıncı katsayısı Kae",
                ka, "—",
                "Denk. (16.24a); θ = arctan( kh / (1−kv) ) (Denk. 16.26a, kv yukarı, su tablası taban altında)",
                KAYNAK_MO, YONETMELIK, esas=True,
                ara={"theta_derece": theta, "delta": delta, "psi": psi},
                rapor=g.get("rapor_Ka"),
                varsayimlar=[
                    "Su tablası temel tabanının altındaysa Denk. (16.26a). "
                    "Su tablası tabanın üstündeyse 16.26b/c ayrıca seçilmelidir; bu kalem 16.26a kullanır.",
                ],
            ))
    return out
