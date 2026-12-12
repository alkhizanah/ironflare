import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


def _filt1(a, r, axis, fn):
    pad = [(0, 0), (0, 0)]
    pad[axis] = (r, r)
    edge = np.pad(a, pad, mode="edge")
    out = np.empty_like(a)
    step = 256

    if axis == 0:
        for j in range(0, a.shape[1], step):
            out[:, j:j + step] = fn(sliding_window_view(edge[:, j:j + step], 2 * r + 1, axis=0), axis=-1)
    else:
        for i in range(0, a.shape[0], step):
            out[i:i + step] = fn(sliding_window_view(edge[i:i + step], 2 * r + 1, axis=1), axis=-1)

    return out


def minfilt(a, r):
    return _filt1(_filt1(a, r, 0, np.min), r, 1, np.min)


def maxfilt(a, r):
    return _filt1(_filt1(a, r, 0, np.max), r, 1, np.max)


def boxblur(a, r):
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
        if axis == 0:
            a = ((c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1)).astype(np.float32)
        else:
            a = ((c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)).astype(np.float32)

    return a


def gauss(a, sigma_cells):
    r = max(1, int(round(sigma_cells * 0.9)))

    for _ in range(3):
        a = boxblur(a, r)

    return a


def fill(values, known, iters=60):
    h, w = values.shape

    if h <= 8 or w <= 8:
        v = values.copy()
        mean = values[known].mean() if known.any() else 0.0
        v[~known] = mean
        return v

    sh = (h + 1) // 2 * 2, (w + 1) // 2 * 2
    pv = np.zeros(sh, np.float64)
    pk = np.zeros(sh, np.float64)
    pv[:h, :w] = np.where(known, values, 0)
    pk[:h, :w] = known
    sv = pv.reshape(sh[0] // 2, 2, sh[1] // 2, 2).sum((1, 3))
    sk = pk.reshape(sh[0] // 2, 2, sh[1] // 2, 2).sum((1, 3))
    coarse_known = sk > 0
    coarse = fill(np.where(coarse_known, sv / np.maximum(sk, 1), 0), coarse_known, iters)
    up = np.repeat(np.repeat(coarse, 2, 0), 2, 1)[:h, :w]
    v = np.where(known, values, up).astype(np.float64)

    for _ in range(iters):
        p = np.pad(v, 1, mode="edge")
        avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) * 0.25
        v = np.where(known, values, avg)

    return v.astype(np.float32)


def sample(grid, x0, z0, cell, x, z):
    gx = np.clip((np.asarray(x) - x0) / cell - 0.5, 0, grid.shape[1] - 1.001)
    gz = np.clip((np.asarray(z) - z0) / cell - 0.5, 0, grid.shape[0] - 1.001)
    i = gx.astype(np.int64)
    j = gz.astype(np.int64)
    fx = gx - i
    fz = gz - j
    return (grid[j, i] * (1 - fx) * (1 - fz) + grid[j, i + 1] * fx * (1 - fz) + grid[j + 1, i] * (1 - fx) * fz + grid[j + 1, i + 1] * fx * fz)


def hillshade(h, cell):
    gz, gx = np.gradient(h, cell)
    n = np.stack([-gx, np.ones_like(h), -gz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    light = np.array([0.5, 0.75, -0.4])
    light /= np.linalg.norm(light)
    return np.clip(n @ light, 0, 1)
