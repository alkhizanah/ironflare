"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""

from pathlib import Path
from PIL import Image
import numpy as np


def rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def median(im, rect):
    x, y, X, Y = rect
    return np.median(im[y:Y, x:X], axis=(0, 1)).round().astype(int)


reference = rgb("zig-out/environment-review/rebuild323/references/072-sand.png")
folder = Path.home() / "ssd/ironflare/rebuild323/studio"

areas = [
    ("dry bank", "entry", (213, 290, 350, 347), (217, 351, 341, 423)),
    ("cut", "entry", (506, 244, 562, 304), (503, 289, 548, 373)),
    ("rear", "back", (1099, 244, 1238, 317), (353, 317, 480, 402)),
    ("crest", "entry", (473, 153, 540, 183), (470, 183, 506, 216)),
]
for tier in ("072", "072-medium", "072-high"):
    images = {view: rgb(folder / (tier + "-" + view + ".png")) for view in ("entry", "back")}
    for tag, view, a, b in areas:
        print(tier, tag, median(reference, a), median(images[view], b))
