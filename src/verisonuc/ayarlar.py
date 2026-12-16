"""Kullanıcı ayarı. Windows'ta %APPDATA%\\verisonuc\\ayarlar.json."""

from __future__ import annotations

import json
import os
from pathlib import Path


def ayar_dosyasi(ortam: dict | None = None) -> Path:
    env = os.environ if ortam is None else ortam
    appdata = env.get("APPDATA")
    if appdata:
        return Path(appdata) / "verisonuc" / "ayarlar.json"
    ev = env.get("HOME") or str(Path.home())
    return Path(ev) / ".config" / "verisonuc" / "ayarlar.json"


def oku(ortam: dict | None = None) -> dict:
    yol = ayar_dosyasi(ortam)
    if not yol.is_file():
        return {}
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return veri if isinstance(veri, dict) else {}


def yaz(ayar: dict, ortam: dict | None = None) -> Path:
    yol = ayar_dosyasi(ortam)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(ayar, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


def tesseract_kayitli(ortam: dict | None = None) -> str:
    deger = oku(ortam).get("tesseract")
    return str(deger).strip() if isinstance(deger, str) else ""


def tesseract_kaydet(yol: str, ortam: dict | None = None) -> Path:
    ayar = oku(ortam)
    ayar["tesseract"] = yol
    return yaz(ayar, ortam)


# TBDY 2018 Tablo 16B.1 varsayılanları. Ham N bunlarla değiştirilmez.
SPT_VARSAYILAN = {
    "enerji_orani_yuzde": 60.0,
    "delgi_cap_mm": 76.0,
    "cs": 1.0,
    "gamma_kN_m3": 18.0,
}


def spt_ayar(ortam: dict | None = None) -> dict:
    ham = oku(ortam)
    cikti = dict(SPT_VARSAYILAN)
    for anahtar, _varsayilan in SPT_VARSAYILAN.items():
        if anahtar not in ham:
            continue
        try:
            cikti[anahtar] = float(ham[anahtar])
        except (TypeError, ValueError):
            continue
    return cikti


def spt_kaydet(degerler: dict, ortam: dict | None = None) -> Path:
    ayar = oku(ortam)
    for anahtar in SPT_VARSAYILAN:
        if anahtar in degerler:
            ayar[anahtar] = degerler[anahtar]
    return yaz(ayar, ortam)
