import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from core import fbm, noise

BOXES = {"board": (8, 10, 114, 119), "kanji": (127, 9, 177, 246), "noren": (7, 136, 115, 245), "vending": (188, 5, 247, 107), "panel": (188, 109, 247, 202)}


def lerp(a, b, k):
    return a + (np.asarray(b, float) - a) * np.clip(k, 0, 1)[..., None]


def drips(w, h, seed, gap, reach):
    x = np.arange(w)
    y = np.arange(h)[:, None]
    amp = np.clip((noise(x / gap, x * 0 + 2.2, seed) - 0.45) * 3, 0, 1)
    long = reach * (0.25 + noise(x / (gap * 1.7), x * 0 + 6.1, seed + 1))

    return amp * np.exp(-y / np.maximum(long, 1))


def scratches(w, h, seed, count, size):
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))

    for _ in range(count):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        a = rng.normal(0.2, 0.7)
        for t in np.arange(0, rng.uniform(2, size), 0.4):
            i, j = int(y + np.sin(a) * t), int(x + np.cos(a) * t)

            if 0 <= i < h and 0 <= j < w:
                out[i, j] = max(out[i, j], rng.uniform(0.4, 1))

    return out


def weather(name, px, seed):
    h, w = px.shape[:2]
    y, x = np.indices((h, w)).astype(float)
    rim = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    big = fbm(x / 26, y / 26, seed)
    mid = fbm(x / 9, y / 9, seed + 3)
    dots = fbm(x / 3.2, y / 3.2, seed + 7)
    low = np.clip((y / h - 0.62) / 0.38, 0, 1)
    lum = px.mean(-1, keepdims=True)

    if name == "kanji":
        joint = np.minimum(x % 17, 17 - x % 17)
        grain = noise(x / 0.9, y / 24, seed + 11) - 0.5
        ink = np.clip((86 - lum[..., 0]) / 40, 0, 1)
        px = px * (1 + 0.42 * grain * (1 - 0.5 * ink) + 0.30 * (big - 0.5))[..., None]
        px = lerp(px, lum * np.array([1.04, 1.0, 0.93]), 0.42 * (1 - ink) * (0.6 + 0.8 * big))
        px = lerp(px, [118, 98, 76], ink * np.clip((mid * 0.6 + dots * 0.4 - 0.55) * 5, 0, 0.75))
        px = lerp(px, px * 0.42, np.exp(-(joint / 0.9) ** 2) * 0.8)
        px = lerp(px, px * 0.45, 0.8 * low ** 1.5 + 0.55 * drips(w, h, seed + 20, 5, 60))
        crack = (np.abs(x - (12 + 1.6 * np.sin(y / 13))) < 0.6) & (y > h * 0.55) | (np.abs(x - (39 + 1.2 * np.sin(y / 9))) < 0.6) & (y < h * 0.3)
        px = lerp(px, px * 0.32, crack * 0.6)
    elif name == "noren":
        fold = np.cos(x * 0.23 + 0.5 * np.sin(y / 31)) + 0.45 * np.cos(x * 0.51 + 1.1)
        px = px * (1 + 0.19 * fold * (0.35 + 0.65 * y / h))[..., None]
        px = lerp(px, lum * np.array([1.02, 1.03, 1.05]) + 14, 0.34 * np.clip(1.1 - y / h * 1.5, 0, 1) + 0.25 * np.clip(big - 0.45, 0, 1))
        px = lerp(px, [104, 96, 84], 0.42 * low ** 2 * (0.4 + mid) + 0.45 * np.clip((mid - 0.66) * 5, 0, 1))
        px = px * (1 + 0.07 * np.sin(x * 2.9) * np.sin(y * 2.6) + 0.10 * (dots - 0.5))[..., None]
        px = px * (1 - 0.35 * np.exp(-((y - h * 0.045) / 2) ** 2))[..., None]
    elif name == "board":
        wipe = fbm(x / 34 + y / 60, y / 7, seed + 9)
        px = lerp(px, [150, 152, 142], 0.34 * np.clip((wipe - 0.42) * 2.4, 0, 1))
        px = lerp(px, [70, 64, 55], 0.6 * np.exp(-rim / 3.0) + 0.40 * low ** 2)
        px = lerp(px, [156, 140, 112], 0.75 * ((rim < 2.2) & (dots > 0.56)))
        px = lerp(px, [128, 134, 126], 0.55 * scratches(w, h, seed, 26, 14))
        px = px * (1 + 0.12 * (dots - 0.5))[..., None]
    else:
        pale = name != "vending"
        px = lerp(px, lum * np.array([1.05, 0.99, 0.95]) + (0 if pale else 16), (0.10 if pale else 0.22) * np.clip(1.2 - y / h * 1.3, 0, 1) + 0.2 * np.clip(big - 0.5, 0, 1))
        px = lerp(px, px * [0.55, 0.51, 0.44], 0.65 * low ** 2.2 * (0.5 + mid) + 0.5 * drips(w, h, seed + 20, 4, 34) + 0.35 * np.exp(-rim / 1.8))
        chip = ((rim < 2.6) & (dots > 0.6)) | ((low > 0.55) & (dots + 0.25 * mid > 0.86))
        px = lerp(px, [112, 66, 40], 0.8 * chip)
        px = lerp(px, [176, 168, 158] if not pale else [120, 116, 110], 0.5 * scratches(w, h, seed, 20, 11))
        px = px * (1 + 0.09 * (dots - 0.5) + 0.12 * (big - 0.5))[..., None]

    return np.clip(px, 6, 250)


def main(source, target):
    px = np.asarray(Image.open(source).convert("RGB")).astype(float).copy()

    for i, (name, (x0, y0, x1, y1)) in enumerate(BOXES.items()):
        at = (slice(y0, y1 + 1), slice(x0, x1 + 1))
        px[at] = weather(name, px[at], 300 + 40 * i)

    sheet = Image.fromarray(np.uint8(np.round(px)))
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    sheet.save(target / "japan_shopfront.jpg", quality=90, subsampling=0)
    sys.path.insert(0, str(HERE.parents[2] / "tracks/scan"))
    from pack import write_etc

    write_etc(target / "japan_shopfront.etc", sheet)

    return sheet, target


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
