import sys
from pathlib import Path

import numpy as np
from PIL import Image

from forest_rock import TERRAIN, WEIGHTS, smooth, soft

MEAN = np.array([0.3775, 0.4282, 0.1893])


def build(out):
    color = np.asarray(Image.open(TERRAIN / "forest_grass_a.jpg").convert("RGB"), np.float32) / 255
    cavity = np.asarray(Image.open(TERRAIN / "forest_grass_n.jpg").convert("RGB"), np.float32)[..., 2] / 255
    side = color.shape[0]
    rng = np.random.default_rng(12)
    grey = color @ WEIGHTS

    drift = np.zeros_like(grey)

    for radius, weight in ((8, 0.6), (15, 0.6), (40, 0.35)):
        layer = soft(rng.normal(size=(side, side)), radius)
        drift += layer / layer.std() * weight

    drift /= drift.std()
    blade = np.clip(grey / soft(grey, 12), 0.18, 2.6)
    root = smooth(0.35, 1.0, blade)
    level = blade**1.3 * (0.6 + 0.4 * root) * (0.5 + 0.5 * cavity) * np.clip(1 + 0.2 * drift, 0.45, 1.6)
    level /= level.mean()

    tip = smooth(1.15, 2.2, level)[..., None]
    hue = color / np.maximum(grey[..., None], 0.04)
    hue = np.clip(hue, 0, 2.2) * 0.7 + (MEAN / (MEAN @ WEIGHTS)) * 0.3
    hue = hue * (1 - tip) + hue * np.array([1.13, 1.02, 0.72]) * tip
    tone = level[..., None] * hue * grey.mean()

    y, x = np.mgrid[0:side, 0:side]

    for _ in range(46):
        cx, cy, r = rng.uniform(0, side), rng.uniform(0, side), rng.uniform(1.8, 3.8)
        dx, dy = (x - cx + side / 2) % side - side / 2, (y - cy + side / 2) % side - side / 2
        near = np.sqrt(dx**2 + dy**2)
        petal = r * (0.75 + 0.25 * np.cos(5 * np.arctan2(dy, dx) + rng.uniform(0, 6)))
        cover = (1 - smooth(petal - 0.7, petal + 0.7, near))[..., None]
        bloom = np.array([0.94, 0.94, 0.88]) if rng.random() < 0.55 else np.array([0.95, 0.8, 0.16])
        tone = tone * (1 - cover) + bloom * cover

    for _ in range(6):
        tone = np.clip(tone * MEAN / tone.mean((0, 1)), 0.01, 1)

    Image.fromarray(np.uint8(tone * 255 + 0.5)).save(out / "forest_turf_a.jpg", quality=86, optimize=True)
    seen = tone @ WEIGHTS
    print(tone.mean((0, 1)).round(4), "contrast", (seen.std() / seen.mean()).round(2))


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else TERRAIN)
