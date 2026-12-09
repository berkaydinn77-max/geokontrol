"""Hesap kalemi, tolerans ve GEÇTİ / UYARI / KALDI kararı."""

from __future__ import annotations

from dataclasses import dataclass, field

DURUM_GECTI = "GEÇTİ (PASS)"
DURUM_UYARI = "UYARI (WARNING)"
DURUM_KALDI = "KALDI (FAIL)"
DURUM_BILGI = "BİLGİ"

# kaynak_turu
YONETMELIK = "yonetmelik"
TS_EN = "ts_en"
LITERATUR = "literatur"
TUTARLILIK = "tutarlilik"


@dataclass
class Sonuc:
    """Bir hesap çıktısı. Rapor değeri ve yönetmelik sınırı ayrı değerlendirilir."""

    modul: str
    kod: str
    ad: str
    deger: float | str | None
    birim: str
    formul: str
    kaynak: str
    kaynak_turu: str
    esas: bool = False
    ara: dict = field(default_factory=dict)
    varsayimlar: list[str] = field(default_factory=list)
    not_: str = ""
    rapor: float | str | None = None
    sinir: float | None = None
    sinir_yon: str | None = None  # "min" hesap >= sinir; "max" hesap <= sinir
    sinir_ad: str = ""
    durum: str | None = None


@dataclass
class Kalem:
    modul: str
    kod: str
    ad: str
    hesap: float | str | None
    rapor: float | str | None
    fark: float | None
    fark_yuzde: float | None
    tolerans: str
    durum: str
    formul: str
    kaynak: str
    kaynak_turu: str
    esas: bool
    ara: dict
    varsayimlar: list[str]
    not_: str
    birim: str
    baslik_id: str = ""
    sayfa: int | None = None
    girdi_notu: str = ""


def tr_sayi(deger, nd: int = 3) -> str:
    if deger is None:
        return "—"
    if isinstance(deger, str):
        return deger
    try:
        if abs(deger) >= 1000 or (abs(deger) > 0 and abs(deger) < 0.01):
            nd = nd
        metin = f"{float(deger):,.{nd}f}"
    except (TypeError, ValueError):
        return str(deger)
    return metin.replace(",", "X").replace(".", ",").replace("X", ".")


def _yuzde(hesap: float, rapor: float) -> float | None:
    if rapor == 0:
        if hesap == 0:
            return 0.0
        return None
    return 100.0 * (hesap - rapor) / rapor


def _tolerans_metni(yuzde: float | None, mutlak: float | None, birim: str) -> str:
    parcalar = []
    if yuzde is not None:
        parcalar.append(f"%{tr_sayi(yuzde, 1)}")
    if mutlak is not None:
        parcalar.append(f"±{tr_sayi(mutlak, 3)} {birim}".strip())
    return " veya ".join(parcalar) if parcalar else "—"


def _durum_sayi(fark: float, fark_yuzde: float | None, yuzde, mutlak) -> str:
    def icinde(carpan: float) -> bool:
        yuzde_ok = (
            yuzde is not None
            and fark_yuzde is not None
            and abs(fark_yuzde) <= carpan * yuzde
        )
        mutlak_ok = mutlak is not None and abs(fark) <= carpan * mutlak
        if yuzde is None and mutlak is None:
            return abs(fark) <= 1e-9
        return yuzde_ok or mutlak_ok

    if icinde(1.0):
        return DURUM_GECTI
    if icinde(2.0):
        return DURUM_UYARI
    return DURUM_KALDI


def degerlendir(
    s: Sonuc,
    tolerans_yuzde: float | None = 5.0,
    tolerans_mutlak: float | None = None,
) -> list[Kalem]:
    """Rapor karşılaştırması ve, esas kalemse, yönetmelik sınır kontrolü."""
    kalemler: list[Kalem] = []
    ortak = dict(
        modul=s.modul,
        formul=s.formul,
        kaynak=s.kaynak,
        kaynak_turu=s.kaynak_turu,
        esas=s.esas,
        ara=s.ara,
        varsayimlar=list(s.varsayimlar),
        birim=s.birim,
    )

    if s.rapor is not None and s.deger is not None:
        if isinstance(s.deger, str) or isinstance(s.rapor, str):
            a = str(s.deger).strip().upper()
            b = str(s.rapor).strip().upper()
            durum = DURUM_GECTI if a == b else DURUM_KALDI
            kalemler.append(
                Kalem(
                    kod=s.kod,
                    ad=s.ad,
                    hesap=s.deger,
                    rapor=s.rapor,
                    fark=None,
                    fark_yuzde=None,
                    tolerans="birebir",
                    durum=durum,
                    not_=s.not_,
                    **ortak,
                )
            )
        else:
            fark = float(s.deger) - float(s.rapor)
            fy = _yuzde(float(s.deger), float(s.rapor))
            kalemler.append(
                Kalem(
                    kod=s.kod,
                    ad=s.ad,
                    hesap=float(s.deger),
                    rapor=float(s.rapor),
                    fark=fark,
                    fark_yuzde=fy,
                    tolerans=_tolerans_metni(tolerans_yuzde, tolerans_mutlak, s.birim),
                    durum=_durum_sayi(fark, fy, tolerans_yuzde, tolerans_mutlak),
                    not_=s.not_,
                    **ortak,
                )
            )

    if s.sinir is not None and s.deger is not None and not isinstance(s.deger, str):
        deger = float(s.deger)
        if s.sinir_yon == "min":
            ok = deger + 1e-9 >= s.sinir
            fark = deger - s.sinir
        else:
            ok = deger <= s.sinir + 1e-9
            fark = deger - s.sinir
        ad = s.sinir_ad or f"{s.ad} — sınır"
        kalemler.append(
            Kalem(
                kod=s.kod + "_sinir",
                ad=ad,
                hesap=deger,
                rapor=s.sinir,
                fark=fark,
                fark_yuzde=_yuzde(deger, s.sinir),
                tolerans="yönetmelik sınırı",
                durum=DURUM_GECTI if ok else DURUM_KALDI,
                not_=s.not_,
                **ortak,
            )
        )

    if not kalemler:
        kalemler.append(
            Kalem(
                kod=s.kod,
                ad=s.ad,
                hesap=s.deger,
                rapor=s.rapor,
                fark=None,
                fark_yuzde=None,
                tolerans="—",
                durum=s.durum or DURUM_BILGI,
                not_=s.not_,
                **ortak,
            )
        )
    return kalemler
