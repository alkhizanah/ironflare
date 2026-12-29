"""Excavated fines and mineral inclusions. Color is generated in the mound's unfolded coordinates."""

from pathlib import Path
import numpy as np
from PIL import Image

rng = np.random.default_rng(720)
folder = Path.home() / "ssd/tmp/sand_studio"
folder.mkdir(parents=True, exist_ok=True)


def noise(a, b=None):
    return np.array(
        Image.fromarray(rng.standard_normal((b or a, a)).astype("f")).resize((w, h), Image.Resampling.BICUBIC)
    )


def gaussian(t):
    return np.exp(-t * t)


w = h = 896
u, v = np.meshgrid(np.linspace(-1.03, 1.03, w), np.linspace(1.03, -1.03, h))
r = np.hypot(u, v)
x = 0.424 * (1 - r) + 1.653 * u
z = 1.642 * (1 - r) + 0.041 * np.sin(r * 8)
t = np.hypot((x - 0.603 - 0.08 * (z - 0.78)) / 0.257, (z - 0.773) / 0.453)
rough = noise(192)
fleck = noise(410)
stain = noise(17)
seam = noise(65)
grit = noise(w)
cut = t + 0.03 * rough + 0.023 * seam
packed = np.clip((1.01 - cut) * 7, 0, 1) * (v < -0.08)
macro = 5.1 * stain + 4.4 * seam + 4 * noise(6) + 5 * rough
grain = 21 * grit + 14 * fleck + 9 * rough + 12 * noise(692)
shade = macro + (1 - 0.61 * packed) * grain - 20 * packed - 16 * packed * gaussian((z - 1.022) / 0.16)
shade += 10 * gaussian((t - 1.06) / 0.088) * (v < -0.08)
color = (
    np.array([106, 81, 60])
    + np.clip(v * 3 + 0.16, 0, 1)[:, :, None] * [22, 20, 19]
    + shade[:, :, None]
    + stain[:, :, None] * [2, -0.5, -2]
)
color += packed[:, :, None] * [7, 12, 14]
# Gravel and flat grit with broken silhouettes, occlusion and a sun-facing shoulder.
for k in range(5000):
    a, b = rng.integers(14, w - 14, size=2)
    if packed[b, a] > 0.5 and rng.random() < 0.88:
        continue
    mag = min(8.3, 1.14 + rng.exponential(0.9))
    sx, sy = mag * rng.uniform(0.72, 1.26, size=2)
    d = int(np.ceil(max(sx, sy) * 1.5))
    yq, xq = np.mgrid[-d : d + 1, -d : d + 1]
    p = slice(b - d, b + d + 1), slice(a - d, a + d + 1)
    tx = xq / sx
    ty = yq / sy
    length = np.hypot(tx, ty) + 0.094 * grit[p]
    stone = length <= 1
    patch = color[p]
    patch -= 39 * gaussian((np.hypot(tx - 0.22, ty - 0.31) - 0.96) / 0.34)[:, :, None]
    tone = rng.choice([-16, 8, 23, 38, 65], p=[0.14, 0.15, 0.33, 0.24, 0.14])
    pigment = np.array([115, 89, 67]) + tone + np.maximum(tone, 0) * np.array([-0.17, 0, 0.136])
    patch[stone] = pigment + (-20 * tx - 32 * ty + 11 * grit[p])[stone, None]
# Three stone swatches are in unused corners of the square.
for k, tint in enumerate([(123, 97, 76), (151, 128, 104), (99, 79, 65)]):
    area = np.s_[0:72, k * 72 : (k + 1) * 72]
    color[area] = tint + (12 * grit[area] + 11 * rough[area] + 9 * fleck[area])[:, :, None]
Image.fromarray(np.clip(color, 0, 255).astype("uint8")).save(folder / "072.jpg", quality=86, subsampling=0)
# Four banks of fines. Each apron face selects a different subdivision of the strip.
w = 384
h = 96
u, v = np.meshgrid(np.linspace(0, 1, w), np.linspace(1, 0, h))
slope = noise(28, 7)
grit = noise(w, h)
grains = noise(273, 64)
clumps = noise(85, 17)
cross = 0.85 - v * 1.4 + 0.20 * slope + 0.17 * clumps + 0.26 * grains + 0.32 * grit
alpha = (cross > 0.44) | (v < 0.03)
alpha[v > 0.968] = False
col = np.array([116, 89, 67]) + (19 * grit + 16 * grains + 8 * clumps)[:, :, None]
Image.fromarray(np.dstack([np.clip(col, 0, 255), 255 * alpha]).astype("uint8")).save(folder / "072-apron.png")
