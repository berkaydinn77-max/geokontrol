"""Sondajlar arasında katman yüzeyi: doğrusal, IDW ve sade kriging.

Yüzey yalnız sondajların dışbükey kabuğunun içinde hesaplanır.
Üçten az sondajda veya noktalar bir doğru üzerindeyse yüzey üretilmez.
"""

from __future__ import annotations

import numpy as np

YONTEM_AD = {
    "dogrusal": "Doğrusal",
    "idw": "IDW",
    "kriging": "Kriging",
}


def yuzey_hesapla(
    noktalar: list[tuple[float, float, float]],
    yontem: str = "idw",
    n: int = 28,
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """(x, y, z) noktalarından düzenli ızgara döndürür. z içinde kabuk dışı NaN'dir."""
    if yontem not in YONTEM_AD:
        raise ValueError(f"Bilinmeyen enterpolasyon: {yontem}")
    xs, ys, zs = _tekillestir(noktalar)
    if xs is None or len(xs) < 3:
        return None
    izgara = _izgara(xs, ys, n)
    if izgara is None:
        return None
    gx, gy = izgara
    if yontem == "dogrusal":
        z = _dogrusal(xs, ys, zs, gx, gy)
    elif yontem == "kriging":
        z = _kriging(xs, ys, zs, gx, gy)
        maske = _maske(xs, ys, gx, gy)
        if maske is None:
            return None
        z = np.where(maske, z, np.nan)
    else:
        z = _idw(xs, ys, zs, gx, gy)
        maske = _maske(xs, ys, gx, gy)
        if maske is None:
            return None
        z = np.where(maske, z, np.nan)
    if z is None or not np.isfinite(z).any():
        return None
    return gx, gy, z


def _tekillestir(noktalar: list[tuple[float, float, float]]):
    grup: dict[tuple[float, float], list[float]] = {}
    for x, y, z in noktalar:
        if not (np.isfinite(x) and np.isfinite(y) and np.isfinite(z)):
            continue
        grup.setdefault((round(float(x), 3), round(float(y), 3)), []).append(float(z))
    if len(grup) < 3:
        return None, None, None
    xs = np.array([k[0] for k in grup], dtype=float)
    ys = np.array([k[1] for k in grup], dtype=float)
    zs = np.array([sum(v) / len(v) for v in grup.values()], dtype=float)
    return xs, ys, zs


def _izgara(xs: np.ndarray, ys: np.ndarray, n: int):
    n = max(4, int(n))
    if float(xs.max() - xs.min()) < 1e-6 or float(ys.max() - ys.min()) < 1e-6:
        return None
    return np.linspace(xs.min(), xs.max(), n), np.linspace(ys.min(), ys.max(), n)


def _ucgenler(xs: np.ndarray, ys: np.ndarray):
    from matplotlib.tri import Triangulation

    try:
        tri = Triangulation(xs, ys)
    except RuntimeError:
        return None
    if tri.triangles is None or len(tri.triangles) == 0:
        return None
    return tri.triangles


def _bary(x, y, ax, ay, bx, by, cx, cy):
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-14:
        bos = np.full(np.shape(x), -1.0)
        return bos, bos, bos
    w0 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den
    w1 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den
    return w0, w1, 1.0 - w0 - w1


def _maske(xs, ys, gx, gy):
    ucgen = _ucgenler(xs, ys)
    if ucgen is None:
        return None
    x, y = np.meshgrid(gx, gy)
    maske = np.zeros(x.shape, dtype=bool)
    for a, b, c in ucgen:
        w0, w1, w2 = _bary(x, y, xs[a], ys[a], xs[b], ys[b], xs[c], ys[c])
        maske |= (w0 >= -1e-8) & (w1 >= -1e-8) & (w2 >= -1e-8)
    return maske


def _dogrusal(xs, ys, zs, gx, gy):
    ucgen = _ucgenler(xs, ys)
    if ucgen is None:
        return None
    x, y = np.meshgrid(gx, gy)
    z = np.full(x.shape, np.nan)
    for a, b, c in ucgen:
        w0, w1, w2 = _bary(x, y, xs[a], ys[a], xs[b], ys[b], xs[c], ys[c])
        ic = (w0 >= -1e-8) & (w1 >= -1e-8) & (w2 >= -1e-8)
        z[ic] = (w0 * zs[a] + w1 * zs[b] + w2 * zs[c])[ic]
    return z


def _idw(xs, ys, zs, gx, gy, guc: float = 2.0):
    x, y = np.meshgrid(gx, gy)
    toplam = np.zeros(x.shape)
    agirlik = np.zeros(x.shape)
    tam = np.zeros(x.shape, dtype=bool)
    tam_z = np.zeros(x.shape)
    for px, py, pz in zip(xs, ys, zs):
        d = np.hypot(x - px, y - py)
        yakin = d < 1e-6
        tam |= yakin
        tam_z = np.where(yakin, pz, tam_z)
        uzak = ~yakin
        w = np.zeros(d.shape)
        w[uzak] = 1.0 / np.power(d[uzak], guc)
        toplam += w * pz
        agirlik += w
    z = np.full(x.shape, np.nan)
    var = agirlik > 0
    z[var] = toplam[var] / agirlik[var]
    z[tam] = tam_z[tam]
    return z


def _kriging(xs, ys, zs, gx, gy):
    if float(np.std(zs)) < 1e-9:
        x, _y = np.meshgrid(gx, gy)
        return np.full(x.shape, float(zs[0]))
    n = len(zs)
    mesafe = np.hypot(xs[:, None] - xs[None, :], ys[:, None] - ys[None, :])
    aralik = max(float(mesafe.max()) * 0.5, 1.0)
    sill = float(np.var(zs))
    nugget = 0.02 * sill

    def kov(h):
        return sill * np.exp(-h / aralik)

    kmat = np.zeros((n + 1, n + 1))
    kmat[:n, :n] = kov(mesafe)
    kmat[np.arange(n), np.arange(n)] = sill + nugget
    kmat[n, :n] = 1.0
    kmat[:n, n] = 1.0
    try:
        kinv = np.linalg.inv(kmat)
    except np.linalg.LinAlgError:
        return _idw(xs, ys, zs, gx, gy)
    x, y = np.meshgrid(gx, gy)
    d = np.hypot(x[None, :, :] - xs[:, None, None], y[None, :, :] - ys[:, None, None])
    k = kov(d)
    lam = np.zeros((n + 1,) + x.shape)
    for j in range(n):
        lam += kinv[:, j][:, None, None] * k[j]
    lam += kinv[:, n][:, None, None]
    return np.einsum("iny,i->ny", lam[:n], zs)
