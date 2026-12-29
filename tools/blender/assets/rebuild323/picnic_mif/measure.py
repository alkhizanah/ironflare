"""Reproduce the picnic table color measurements from the final studio views."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
REF = Path("zig-out/environment-review/rebuild323/references/026-picnic.png")
# Rectangles in the original full-size images, exclusive right and bottom.
REGIONS = {
    "Tops": ("entry", [430, 128, 504, 159], [436, 177, 549, 213]),
    "Front edge": ("entry", [50, 180, 720, 197], [50, 239, 750, 258]),
    "Snow": ("entry", [192, 120, 267, 145], [215, 172, 269, 191]),
    "Seat lip": ("entry", [270, 329, 518, 340], [174, 393, 427, 410]),
    "Leg": ("left", [193, 877, 222, 911], [173, 476, 199, 512]),
    "Front leg": ("entry", [114, 381, 139, 424], [130, 452, 154, 506]),
    "End check": ("left", [349, 635, 402, 653], [375, 239, 421, 258]),
    "Beam": ("left", [259, 800, 334, 819], [269, 387, 355, 419]),
}


def sample(path, rectangle):
    with Image.open(path) as img:
        values = np.asarray(img.crop(rectangle).convert("RGB"))
        return np.rint(values.mean(axis=(0, 1))).astype(int).tolist()


data = {}
for title, (view, ref, test) in REGIONS.items():
    row = {"reference": sample(REF, ref), "ref_rect": ref, "view": view, "output_rect": test}
    for tier in ("026", "026-medium", "026-high"):
        row[tier] = sample(OUT / f"{tier}-{view}.png", test)
    print(title, row)
    data[title] = row
(OUT / "026.rgb.json").write_text(json.dumps(data, indent=2) + "\n")
