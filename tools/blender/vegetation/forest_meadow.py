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
    rng = np.random.default_rng(7)
    grey = color @ WEIGHTS

    clump = soft(rng.normal(size=(side, side)), 17)
    clump = clump / clump.std() + 1.5 * (soft(grey, 9) - grey.mean()) / soft(grey, 9).std()
    clump /= clump.std()
    slope = np.roll(clump, 9, 0) - np.roll(clump, -9, 0)
    slope /= slope.std()
    bed = (0.69 + 0.31 * smooth(-1.1, 0.9, clump)) * (1 + 0.1 * np.clip(slope, -2, 2))
    blade = np.clip(grey / soft(grey, 7), 0.2, 2.6) ** 1.17
    level = blade * bed * (0.55 + 0.45 * cavity)
    level /= level.mean()

    hue = color / np.maximum(grey[..., None], 0.04)
    hue = np.clip(hue, 0, 2.2) * 0.75 + (MEAN / (MEAN @ WEIGHTS)) * 0.25
    tone = level[..., None] * hue * grey.mean()

    y, x = np.mgrid[0:side, 0:side]
    for _ in range(95):
        cx, cy, r = rng.uniform(0, side), rng.uniform(0, side), rng.uniform(1.7, 3.6)
        dx, dy = (x - cx + side / 2) % side - side / 2, (y - cy + side / 2) % side - side / 2
        near = np.sqrt(dx**2 + dy**2)
        petal = r * (0.75 + 0.25 * np.cos(5 * np.arctan2(dy, dx) + rng.uniform(0, 6)))
        cover = (1 - smooth(petal - 0.7, petal + 0.7, near))[..., None]
        bloom = np.array([0.93, 0.93, 0.86]) if rng.random() < 0.8 else np.array([0.93, 0.82, 0.3])
        tone = tone * (1 - cover) + bloom * cover

    for _ in range(6):
        tone = np.clip(tone * MEAN / tone.mean((0, 1)), 0.012, 1)

    Image.fromarray(np.uint8(tone * 255 + 0.5)).save(out / "forest_meadow_a.jpg", quality=86, optimize=True)
    seen = tone @ WEIGHTS
    print(tone.mean((0, 1)).round(4), "contrast", (seen.std() / seen.mean()).round(2))


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else TERRAIN)
