"""Corresponding small material patches on the turnaround and the two axial cameras."""

from pathlib import Path
import numpy as np
from PIL import Image
import sys
import json

sheet = np.asarray(
    Image.open("zig-out/environment-review/rebuild323/references/034-skis.png").convert("RGB")
)
folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")


def mean(im, box):
    x, y, r, b = box
    return np.round(im[y:b, x:r].mean(axis=(0, 1))).astype(int)


for key in sys.argv[1:] or ("034", "034-medium", "034-high"):
    packed = folder / f"{key}.blend"
    stats = json.loads((folder / f"{key}.stats.json").read_text())
    report = json.loads((folder / f"{key}.blend.audit.json").read_text())
    assert stats["triangles"] == report["counts"]["triangles_with_instances"]
    for tag in ("front", "rear", "entry", "back", "left", "right"):
        camera = folder / f"{key}-{tag}.png"
        assert camera.stat().st_mtime_ns >= packed.stat().st_mtime_ns
        with Image.open(camera) as im:
            assert im.size == (800, 640) and im.mode == "RGB"
            im.verify()
    entry, side = [
        np.asarray(Image.open(folder / (key + "-" + t + ".png")).convert("RGB"))
        for t in ("entry", "left")
    ]
    print(key, "       Sheet RGB | Axial render RGB | Difference")
    rear = np.asarray(Image.open(folder / f"{key}-back.png").convert("RGB"))
    for name, view, ref, capture in (
        ("left ash", entry, (98, 171, 123, 246), (192, 183, 211, 265)),
        ("middle ash", entry, (289, 162, 314, 241), (413, 180, 431, 240)),
        ("pale ash", entry, (478, 132, 496, 244), (555, 187, 570, 254)),
        ("rear honey", rear, (924, 98, 942, 202), (366, 201, 382, 256)),
        ("tail", entry, (110, 431, 132, 551), (211, 458, 221, 539)),
        ("handle", entry, (55, 209, 64, 248), (156, 227, 164, 270)),
        ("shaft", entry, (62, 329, 66, 356), (169, 394, 171, 421)),
        ("toe strap", entry, (97, 298, 127, 308), (198, 341, 219, 348)),
        ("heel", entry, (109, 388, 125, 402), (202, 418, 217, 429)),
        ("snow", entry, (103, 575, 171, 587), (218, 582, 261, 593)),
    ):
        a = mean(sheet, ref)
        b = mean(view, capture)
        print(f"{name:<13} {a} {b} {b - a}")
