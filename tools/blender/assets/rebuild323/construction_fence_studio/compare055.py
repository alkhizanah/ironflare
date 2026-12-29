"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""

from pathlib import Path
from PIL import Image
import numpy as np


def rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def median(im, rect):
    x, y, X, Y = rect
    return np.median(im[y:Y, x:X], axis=(0, 1)).round().astype(int)


reference = rgb("zig-out/environment-review/rebuild323/references/055-fence.png")
folder = Path.home() / "ssd/ironflare/rebuild323/studio"

areas = [
    ("outer post", "entry", (51, 198, 59, 289), (45, 229, 51, 328)),
    ("top bar", "entry", (83, 100, 328, 111), (77, 139, 367, 148)),
    ("bottom bar", "entry", (83, 400, 339, 407), (77, 456, 367, 462)),
    ("bridge", "entry", (367, 164, 401, 178), (385, 217, 415, 231)),
    ("rubber", "left", (368, 949, 399, 963), (358, 579, 383, 588)),
    ("amber", "left", (304, 956, 327, 960), (320, 585, 337, 590)),
]
for tier in ("055", "055-medium", "055-high"):
    frames = {key: rgb(folder / (tier + "-" + key + ".png")) for key in ("entry", "left")}
    for tag, view, a, b in areas:
        print(tier, tag, median(reference, a), median(frames[view], b))
