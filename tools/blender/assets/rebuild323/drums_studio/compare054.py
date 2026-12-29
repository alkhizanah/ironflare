"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""

from pathlib import Path
from PIL import Image
import numpy as np


def rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def median(im, rect):
    x, y, X, Y = rect
    return np.median(im[y:Y, x:X], axis=(0, 1)).round().astype(int)


reference = rgb("zig-out/environment-review/rebuild323/references/054-drums.png")
folder = Path.home() / "ssd/ironflare/rebuild323/studio"

areas = {
    "oxide": (214, 217, 290, 264),
    "gold": (482, 217, 558, 264),
    "neutral": (980, 217, 1056, 264),
    "slate": (1248, 217, 1324, 264),
}
patch = [(193, 304, 269, 351), (531, 304, 607, 351)]
for tag, ref in areas.items():
    print(tag, "sheet", median(reference, ref))
for tier in ("054", "054-medium", "054-high"):
    for view, names in [
        ("entry", ["oxide", "gold"]),
        ("back", ["neutral", "slate"]),
        ("left", ["slate", "oxide"]),
        ("right", ["gold", "neutral"]),
    ]:
        frame = rgb(folder / (tier + "-" + view + ".png"))
        print(tier, view, [(tag, median(frame, rect).tolist()) for tag, rect in zip(names, patch)])
    print(
        "timber ends",
        median(reference, (142, 405, 186, 413)),
        median(rgb(folder / (tier + "-entry.png")), (171, 494, 205, 503)),
    )
