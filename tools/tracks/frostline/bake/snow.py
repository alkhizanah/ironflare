from pathlib import Path

import numpy as np
from PIL import Image

N = 1024
ROOT = Path.home() / "ssd/frostline"
OUT = ROOT / "pack/tex"


def noise(beta, seed):
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.normal(size=(N, N)))
    k = np.fft.fftfreq(N)
    kk = np.sqrt(k[:, None] ** 2 + k[None, :] ** 2)
    kk[0, 0] = 1
    a = np.real(np.fft.ifft2(f * kk ** -beta))

    return (a - a.mean()) / a.std()


low = noise(1.8, 1)
mid = noise(1.2, 2)
fine = noise(0.4, 3)
base = np.array([0.84, 0.875, 0.94])
shade = np.array([0.74, 0.80, 0.90])
t = np.clip(0.5 + low * 0.18 + mid * 0.08, 0, 1)
col = shade * (1 - t[..., None]) + base * t[..., None]
col = col * (1 + fine[..., None] * 0.012)
r = np.random.default_rng(5)
sparkle = (r.random((N, N)) > 0.9985).astype(np.float32)
col = np.clip(col + sparkle[..., None] * 0.12, 0, 1)
Image.fromarray((col * 255 + 0.5).astype(np.uint8)).save(OUT / "snow_albedo.png")
aerial = np.asarray(Image.open(ROOT / "dl/tex/snow_field_aerial/snow_field_aerial_nor_gl_1k.jpg").convert("RGB"), np.float32) / 255 * 2 - 1
h = low * 0.6 + mid * 0.25 + fine * 0.05
gy, gx = np.gradient(h)
proc = np.dstack([-gx * 3, gy * 3, np.ones_like(h)])
n = aerial * np.array([0.8, 0.8, 1.0]) + proc * np.array([1, 1, 0])
n /= np.linalg.norm(n, axis=-1, keepdims=True)
Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)).save(OUT / "snow_normal.png")
rough = np.clip(0.62 + mid * 0.05 - sparkle * 0.4, 0, 1)
Image.fromarray((np.repeat(rough[..., None], 3, -1) * 255).astype(np.uint8)).save(OUT / "snow_rough.png")
print("snow ok")
