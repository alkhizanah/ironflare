from pathlib import Path

import numpy as np
from PIL import Image

N = 1024
OUT = Path.home() / "ssd/frostline/pack/tex"
rng = np.random.default_rng(11)


def noise(scale, seed):
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.normal(size=(N, N)))
    k = np.fft.fftfreq(N)
    kk = np.sqrt(k[:, None] ** 2 + k[None, :] ** 2) + 1e-6
    a = np.real(np.fft.ifft2(f * kk ** -scale))
    a -= a.min()

    return a / a.max()


def cracks(cells, seed, width):
    r = np.random.default_rng(seed)
    pts = r.uniform(0, N, (cells, 2))
    tiled = np.concatenate([pts + np.array([dx, dy]) * N for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    wx = (noise(1.6, seed + 1) - 0.5) * N / np.sqrt(cells) * 0.6
    wy = (noise(1.6, seed + 2) - 0.5) * N / np.sqrt(cells) * 0.6
    px, py = xx + wx, yy + wy
    best = np.full((N, N), 1e9, np.float32)
    second = np.full((N, N), 1e9, np.float32)

    for cx, cy in tiled:
        d = np.hypot(px - cx, py - cy)
        second = np.minimum(second, np.maximum(best, d))
        best = np.minimum(best, d)

    return np.exp(-((second - best) / width) ** 2)


big = cracks(18, 3, 3.0)
small = cracks(70, 5, 1.4) * (noise(2.0, 9) > 0.45)
cloud = noise(2.2, 7)
fine = noise(1.2, 8)
depth = np.array([0.10, 0.20, 0.27])
surface = np.array([0.42, 0.56, 0.64])
frost = np.array([0.86, 0.91, 0.96])
t = np.clip(cloud * 1.4 - 0.3, 0, 1)
col = depth * (1 - t[..., None]) + surface * t[..., None]
col = col * (0.9 + 0.2 * fine[..., None])
crack = np.clip(big * 0.9 + small * 0.6, 0, 1)
col = col * (1 - crack[..., None] * 0.7) + frost * crack[..., None] * 0.7
bub = (noise(0.6, 12) > 0.93) * (cloud > 0.5)
col = col + bub[..., None] * 0.12
Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).save(OUT / "ice_albedo.png")
h = fine * 0.15 - crack * 0.8
gy, gx = np.gradient(h)
n = np.dstack([-gx * 6, gy * 6, np.ones_like(h)])
n /= np.linalg.norm(n, axis=-1, keepdims=True)
Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(OUT / "ice_normal.png")
r = np.clip(0.08 + crack * 0.5 + fine * 0.06, 0, 1)
Image.fromarray((np.repeat(r[..., None], 3, -1) * 255).astype(np.uint8)).save(OUT / "ice_rough.png")
print("ok")
