import sys
from pathlib import Path

import numpy as np
from PIL import Image

import sky
import skyline

NAME = "forest_range"
ZENITH = np.array([0.20, 0.42, 0.72])
HORIZON = np.array([0.50, 0.70, 0.91])
LIFT = 0.88


def grade(rgb):
    high, low = rgb.max(-1), rgb.min(-1)
    clear = np.clip(((high - low) / np.maximum(high, 1e-3) - 0.12) / 0.34, 0, 1)
    clear = clear * clear * (3 - 2 * clear)
    drop = np.clip(np.linspace(0, 1, rgb.shape[0]) / 0.9, 0, 1)[:, None, None] ** 1.35
    goal = ZENITH * (1 - drop) + HORIZON * drop
    goal = goal * np.clip(high / np.median(high[clear > 0.8]), 0.75, 1.2)[..., None] ** 0.25
    weight = (clear * LIFT)[..., None]
    grey = rgb @ sky.LUMA
    cloud = grey[..., None] ** 0.92 * np.array([1.0, 0.995, 0.985])
    rgb = rgb * clear[..., None] + cloud * (1 - clear[..., None])

    return np.clip(rgb * (1 - weight) + goal * weight, 0, 1)


def main(source):
    original = sky.neutral
    sky.neutral = lambda c: grade(np.clip(original(c), 0, 1) ** (1 / 2.2)) ** 2.2
    entry = sky.bake(NAME, Path(source), 0.5)
    lines = [f"    .sun_u = {entry['sun_u']:.4f},", f"    .sun_elevation = {entry['sun_elev']:.4f},", f"    .zenith = {sky.vec(entry['zenith'])},"]
    lines += [f"        {sky.vec(c)}," for c in entry["ring"]]
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1])
