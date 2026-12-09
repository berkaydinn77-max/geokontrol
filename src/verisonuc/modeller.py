"""Okunan değerlerin modeli. Her değerde sayfa numarası durur."""

from __future__ import annotations

from dataclasses import dataclass, field

from verisonuc.birimler import tr_sayi
from verisonuc.katalog import BIRIM, DENEY_AD, ETIKET


@dataclass
class Kelime:
    metin: str
    x0: float
    y0: float
    x1: float
    y1: float
    guven: float = 100.0


@dataclass
class HucreHam:
    metin: str
    guven: float = 100.0


@dataclass
class HamSayfa:
    no: int
    metin: str
    kelimeler: list[Kelime] = field(default_factory=list)
    tablolar: list[list[list[HucreHam]]] = field(default_factory=list)
    kaynak: str = "metin"  # metin | ocr
    motor: str = "metin"
    aci: int = 0
    sinif: str = ""
    sinif_adi: str = ""
    etiketler: set[str] = field(default_factory=set)


@dataclass
class Deger:
    alan: str
    deger: float | str | None
    birim: str
    sayfa: int
    ham: str = ""
    guven: float = 100.0
    supheli: bool = False
    neden: str = ""

    @property
    def etiket(self) -> str:
        return ETIKET.get(self.alan, self.alan)

    @property
    def isaret(self) -> str:
        return "?" if self.supheli or self.guven < 70 else ""

    def gorunen(self) -> str:
        if isinstance(self.deger, str):
            metin = self.deger
        else:
            metin = tr_sayi(self.deger)
        if self.isaret:
            return f"? {metin}".strip()
        return metin


@dataclass
class Kayit:
    deney: str
    sondaj: str | None
    derinlik_m: float | None
    derinlik_bit_m: float | None
    numune: str | None
    sayfa: int
    degerler: dict[str, Deger] = field(default_factory=dict)
    kaynak: str = "metin"

    @property
    def deney_adi(self) -> str:
        return DENEY_AD.get(self.deney, self.deney)

    @property
    def supheli(self) -> bool:
        return any(d.supheli or d.guven < 70 for d in self.degerler.values())

    def derinlik_yazi(self) -> str:
        if self.derinlik_m is None:
            return ""
        a = tr_sayi(self.derinlik_m)
        if self.derinlik_bit_m is not None:
            return f"{a}–{tr_sayi(self.derinlik_bit_m)}"
        return a

    def grafik_derinlik(self) -> float | None:
        if self.derinlik_m is None:
            return None
        if self.derinlik_bit_m is not None:
            return (self.derinlik_m + self.derinlik_bit_m) / 2.0
        return self.derinlik_m


@dataclass
class Taninmayan:
    sayfa: int
    baslik: str
    onizleme: str


@dataclass
class Rapor:
    dosya: str
    sayfa_sayisi: int
    ilk: int
    son: int
    proje: dict
    kayitlar: list[Kayit]
    sayfalar: list[HamSayfa]
    taninmayan: list[Taninmayan]
    notlar: list[str]
    motor: str
    iptal: bool = False

    def deney_kayitlari(self, kod: str) -> list[Kayit]:
        return [k for k in self.kayitlar if k.deney == kod]

    def sondajlar(self) -> list[str]:
        gorulen = []
        for k in self.kayitlar:
            if k.sondaj and k.sondaj not in gorulen:
                gorulen.append(k.sondaj)
        return gorulen

    def supheli_degerler(self) -> list[tuple[Kayit, Deger]]:
        cikti = []
        for k in self.kayitlar:
            for d in k.degerler.values():
                if d.supheli or d.guven < 70:
                    cikti.append((k, d))
        return cikti


def bos_birim(alan: str) -> str:
    return BIRIM.get(alan, "")
