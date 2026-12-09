"""PDF karmasına göre okuyucu önbelleği. Depoya yazılmaz."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from verisonuc.modeller import Kelime

SURUM = 1


def kok() -> Path:
    ortam = os.environ.get("VERISONUC_ONBELLEK", "").strip()
    if ortam:
        yol = Path(ortam)
    elif os.name == "nt":
        taban = os.environ.get("LOCALAPPDATA") or str(Path.home())
        yol = Path(taban) / "VeriSonuc" / "onbellek"
    else:
        yol = Path.home() / ".cache" / "verisonuc"
    yol.mkdir(parents=True, exist_ok=True)
    return yol


def dosya_karma(yol: Path) -> str:
    ozet = hashlib.sha256()
    with yol.open("rb") as f:
        for parca in iter(lambda: f.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()[:24]


def _yol(karma: str, motor: str, sayfa: int) -> Path:
    klasor = kok() / karma
    klasor.mkdir(parents=True, exist_ok=True)
    return klasor / f"{motor}_p{sayfa:04d}.json"


def yukle(karma: str, motor: str, sayfa: int) -> tuple[str, list[Kelime], int] | None:
    yol = _yol(karma, motor, sayfa)
    if not yol.is_file():
        return None
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if veri.get("surum") != SURUM:
        return None
    kelimeler = [
        Kelime(k["metin"], k["x0"], k["y0"], k["x1"], k["y1"], k.get("guven", 100))
        for k in veri.get("kelimeler") or []
    ]
    return veri.get("metin") or "", kelimeler, int(veri.get("aci") or 0)


def kaydet(karma: str, motor: str, sayfa: int, metin: str, kelimeler: list[Kelime], aci: int) -> None:
    yol = _yol(karma, motor, sayfa)
    veri = {
        "surum": SURUM,
        "metin": metin,
        "aci": aci,
        "kelimeler": [
            {"metin": k.metin, "x0": k.x0, "y0": k.y0, "x1": k.x1, "y1": k.y1, "guven": k.guven}
            for k in kelimeler
        ],
    }
    yol.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
