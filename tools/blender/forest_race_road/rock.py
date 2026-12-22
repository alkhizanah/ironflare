import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
TERRAIN = ROOT / "src/client/assets/textures/terrain"


def turned(name):
    return np.asarray(Image.open(TERRAIN / name).convert("RGB")).astype(float).transpose(1, 0, 2)


def wrapped(a, size):
    pad = size * 2
    img = Image.fromarray(np.clip(np.pad(a, ((pad, pad), (pad, pad), (0, 0)), mode="wrap"), 0, 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.MedianFilter(size))).astype(float)[pad:-pad, pad:-pad]


def build(out):
    color, slope = turned("rock_quarry_a.jpg"), turned("rock_quarry_n.jpg")
    relief = wrapped(np.dstack([255 - slope[..., 1], 255 - slope[..., 0], slope[..., 2]]), 7)
    tone = wrapped(color, 5)
    mean = tone.reshape(-1, 3).mean(0)
    crack = np.clip((relief[..., 2:] / relief[..., 2].mean() - 0.72) / 0.24, 0, 1)
    tone = (mean + (tone - mean) * 1.35) * (0.62 + 0.38 * crack)
    Image.fromarray(np.clip(tone, 0, 255).astype(np.uint8)).save(out / "forest_race_rock_a.jpg", quality=72, optimize=True)
    Image.fromarray(np.clip(relief, 0, 255).astype(np.uint8)).save(out / "forest_race_rock_n.jpg", quality=72, optimize=True)
    small = Image.open(out / "forest_race_rock_a.jpg").resize((64, 64), Image.BOX)
    print([round(float(v) / 255, 4) for v in np.asarray(small).reshape(-1, 3).mean(0)])


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else TERRAIN)
