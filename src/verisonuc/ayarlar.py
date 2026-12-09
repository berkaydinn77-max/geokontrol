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
