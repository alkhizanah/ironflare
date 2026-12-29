"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""

from pathlib import Path
from PIL import Image
import numpy as np


def rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def median(im, rect):
    x, y, X, Y = rect
    return np.median(im[y:Y, x:X], axis=(0, 1)).round().astype(int)


reference = rgb("zig-out/environment-review/rebuild323/references/073-sandbags.png")
folder = Path.home() / "ssd/ironflare/rebuild323/studio"

for tier in ("073", "073-medium", "073-high"):
    frame = rgb(folder / (tier + "-entry.png"))
    for tag, ref_y, out_y in [
        ("foot", 333, 410),
        ("second", 293, 376),
        ("middle", 253, 337),
        ("fourth", 208, 292),
        ("top", 152, 247),
    ]:
        a = median(reference, (62, ref_y - 10, 761, ref_y + 10))
        b = median(frame, (69, out_y - 10, 732, out_y + 10))
        print(tier, tag, a, b)
