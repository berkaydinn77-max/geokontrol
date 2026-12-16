"""SPT enerji düzeltmesi. Ham N değiştirilmez.

TBDY 2018 Tablo 16B.1 (CR, CB) ve Denk. (16B.1) (CN).
CE = enerji oranı / 60. Varsayılan enerji %60 ise CE = 1.
"""

from __future__ import annotations

import math


def cr_tij(tij_boyu_m: float | None, derinlik_m: float) -> tuple[float, str]:
    z = tij_boyu_m if tij_boyu_m is not None else derinlik_m
    if z < 3:
        return 0.75, "Tij < 3 m: CR=0,75 (Tablo 16B.1)."
    if z < 4:
        return 0.75, "Tablo 16B.1: 3–4 m, CR=0,75."
    if z < 6:
        return 0.85, "Tablo 16B.1: 4–6 m, CR=0,85."
    if z < 10:
        return 0.95, "Tablo 16B.1: 6–10 m, CR=0,95."
    return 1.00, "Tablo 16B.1: 10 m'den derin, CR=1,00."


def cb_cap(cap_mm: float | None) -> tuple[float, str]:
    if cap_mm is None or cap_mm <= 115:
        return 1.00, "Tablo 16B.1: çap 65–115 mm, CB=1,00."
    if cap_mm <= 150:
        return 1.05, "Tablo 16B.1: çap 150 mm, CB=1,05."
    return 1.15, "Tablo 16B.1: çap 200 mm, CB=1,15."


def cn_tbdy(sigma_eff: float) -> float:
    if sigma_eff <= 0:
        raise ValueError("Efektif gerilme pozitif olmalı.")
    return min(1.70, 9.78 / math.sqrt(sigma_eff))
