"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""

from pathlib import Path
from PIL import Image
import numpy as np


def rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def median(im, rect):
    x, y, X, Y = rect
    return np.median(im[y:Y, x:X], axis=(0, 1)).round().astype(int)


reference = rgb("zig-out/environment-review/rebuild323/references/053-crane.png")
folder = Path.home() / "ssd/ironflare/rebuild323/studio"


def gold(im, area):
    x, y, X, Y = area
    values = im[y:Y, x:X].astype(int)
    valid = values[values[:, :, 0] - values[:, :, 2] > 95]
    return len(valid), np.median(valid, axis=0).round().astype(int)


areas = [
    ("mast", gold, (414, 220, 460, 516), (527, 223, 565, 530)),
    ("boom", gold, (81, 25, 380, 164), (193, 41, 485, 173)),
    ("cab", median, (477, 151, 490, 157), (582, 161, 594, 166)),
    ("weight", median, (538, 188, 546, 204), (624, 186, 630, 195)),
    ("foot", median, (387, 601, 407, 609), (510, 598, 521, 602)),
]
for tier in ("053", "053-medium", "053-high"):
    frame = rgb(folder / (tier + "-entry.png"))
    for tag, test, a, b in areas:
        print(tier, tag, test(reference, a), test(frame, b))
