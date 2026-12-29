"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""

from pathlib import Path
from PIL import Image
import numpy as np


def rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def median(im, rect):
    x, y, X, Y = rect
    return np.median(im[y:Y, x:X], axis=(0, 1)).round().astype(int)


reference = rgb("zig-out/environment-review/rebuild323/references/071-rebar.png")
folder = Path.home() / "ssd/ironflare/rebuild323/studio"

areas = [
    ("upright", "entry", (115, 43, 122, 75), (187, 71, 193, 94)),
    ("bundle", "entry", (211, 515, 393, 543), (314, 535, 492, 567)),
    ("strap", "entry", (197, 459, 209, 532), (288, 517, 298, 561)),
    ("timber", "entry", (70, 571, 119, 599), (174, 590, 218, 601)),
    ("cut bar", "left", (413, 1149, 424, 1164), (578, 558, 589, 566)),
]
for tier in ("071", "071-medium", "071-high"):
    images = {view: rgb(folder / (tier + "-" + view + ".png")) for view in ("entry", "left")}
    for tag, view, a, b in areas:
        print(tier, tag, median(reference, a), median(images[view], b))
