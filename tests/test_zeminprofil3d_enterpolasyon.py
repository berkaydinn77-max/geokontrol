"""Doğrusal, IDW ve kriging yüzeyleri."""

import numpy as np

from zeminprofil3d.enterpolasyon import yuzey_hesapla


def _deger(gx, gy, z, x, y):
    i = int(np.argmin(np.abs(gx - x)))
    j = int(np.argmin(np.abs(gy - y)))
    return float(z[j, i])


def test_dogrusal_duzlem():
    # z = 1 + x + 2y ; (0.5, 0.5) üçgenin içinde
    noktalar = [(0, 0, 1), (2, 0, 3), (0, 2, 5)]
    gx, gy, z = yuzey_hesapla(noktalar, "dogrusal", n=5)
    assert abs(_deger(gx, gy, z, 0.5, 0.5) - 2.5) < 1e-6
    assert np.isnan(_deger(gx, gy, z, 2, 2))


def test_idw_noktada_aynen():
    noktalar = [(0, 0, 4), (10, 0, 8), (0, 10, 1)]
    gx, gy, z = yuzey_hesapla(noktalar, "idw", n=5)
    assert abs(_deger(gx, gy, z, 0, 0) - 4) < 1e-6


def test_kriging_sabit_alan():
    noktalar = [(0, 0, 5), (8, 1, 5), (2, 9, 5), (7, 6, 5)]
    _gx, _gy, z = yuzey_hesapla(noktalar, "kriging", n=8)
    assert np.nanmax(np.abs(z[np.isfinite(z)] - 5)) < 1e-6


def test_uc_noktadan_az_yuzey_yok():
    assert yuzey_hesapla([(0, 0, 1), (1, 0, 2)], "idw") is None


def test_bilinmeyen_yontem():
    try:
        yuzey_hesapla([(0, 0, 1), (1, 0, 2), (0, 1, 3)], "yok")
    except ValueError:
        return
    raise AssertionError("hatalı yöntem kabul edildi")
