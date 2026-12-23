import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
TERRAIN = ROOT / "src/client/assets/textures/terrain"
SIZE = 1024
MEAN = np.array([0.302, 0.299, 0.290])
WEIGHTS = np.array([0.3, 0.59, 0.11])
MOSS = np.array([1.02, 1.05, 0.72])
HUE = 0.16


def load(path, mode):
    return np.asarray(Image.open(path).convert(mode).resize((SIZE, SIZE), Image.LANCZOS), np.float32) / 255


def soft(level, radius):
    wide = Image.fromarray(np.uint8(np.clip(np.tile(level, (3, 3)), 0, 1) * 255)).filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(wide, np.float32)[SIZE:2 * SIZE, SIZE:2 * SIZE] / 255


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def folded(a):
    row, column = np.mgrid[0:SIZE, 0:SIZE]
    x, y = column * 2 * np.pi / SIZE, row * 2 * np.pi / SIZE
    down = 38 * np.sin(x + 0.7) + 11 * np.sin(2 * x + y + 2.1)
    across = 24 * np.sin(y + 1.9)
    return a[np.int32(row + down) % SIZE, np.int32(column + across) % SIZE]


def build(cliff, out):
    color, ao = load(cliff / "diff.jpg", "RGB"), load(cliff / "ao.jpg", "L")
    height = load(cliff / "displacement.jpg", "L")
    normal = load(cliff / "nor_gl.jpg", "RGB") * 2 - 1
    color, ao, height, normal = (folded(a) for a in (color, ao, height, normal))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    grain = color @ WEIGHTS
    grain = grain / np.maximum(soft(grain, 60), 0.05)
    wide = np.dstack([soft(normal[..., k] * 0.5 + 0.5, 3) * 2 - 1 for k in range(3)])
    facing = 1 + 0.62 * wide[..., 1] + 0.26 * np.abs(wide[..., 0]) * np.sign(wide[..., 0])
    raised = 1 + 0.9 * (height - soft(height, 90))
    level = grain ** 0.62 * np.clip(facing, 0.35, 1.8) * raised * (0.42 + 0.58 * ao)
    level /= level.mean()
    level = np.where(level < 0.8, 0.8 - 0.52 * np.tanh((0.8 - level) / 0.6), level)
    hue = color / np.maximum((color @ WEIGHTS)[..., None], 0.02)
    hue = 1 + (hue / hue.mean((0, 1)) - 1) * HUE
    ledge = smooth(0.16, 0.42, soft(np.clip(normal[..., 1], 0, 1), 5) + (grain - 1) * 0.16)[..., None]
    tone = level[..., None] * hue * (1 + (MOSS - 1) * ledge * 0.55)

    for _ in range(4):
        tone = np.clip(tone * MEAN / tone.mean((0, 1)), 0.02, 0.9)

    tilt = -normal[..., 1::-1] / np.maximum(normal[..., 2:], 0.3) * 0.85
    bent = np.dstack([tilt, np.ones(tilt.shape[:2])])
    bent /= np.linalg.norm(bent, axis=2, keepdims=True)
    relief = np.dstack([bent[..., :2] * 0.5 + 0.5, 0.3 + 0.7 * ao]).transpose(1, 0, 2)
    tone = tone.transpose(1, 0, 2)
    Image.fromarray(np.uint8(tone * 255 + 0.5)).save(out / "forest_race_rock_a.jpg", quality=78, optimize=True)
    Image.fromarray(np.uint8(np.clip(relief, 0, 1) * 255 + 0.5)).save(out / "forest_race_rock_n.jpg", quality=68, optimize=True)
    print(tone.mean((0, 1)).round(4))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else TERRAIN)
