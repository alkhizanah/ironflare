"""Corresponding small material patches on the turnaround and the two axial cameras."""

from pathlib import Path
import numpy as np
from PIL import Image
import sys
import json

sheet = np.asarray(
    Image.open("zig-out/environment-review/rebuild323/references/038-toboggan.png").convert("RGB")
)
folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")


def mean(im, box):
    x, y, r, b = box
    return np.round(im[y:b, x:r].mean(axis=(0, 1))).astype(int)


for key in sys.argv[1:] or ("038", "038-medium", "038-high"):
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
    rear, right = [
        np.asarray(Image.open(folder / f"{key}-{t}.png").convert("RGB")) for t in ["back", "right"]
    ]
    for name, view, ref, capture in (
        ("seat", entry, (369, 91, 398, 192), (369, 194, 430, 278)),
        ("rear ash", rear, (1060, 117, 1094, 223), (186, 215, 246, 301)),
        ("batten", entry, (292, 205, 468, 214), (207, 277, 594, 289)),
        ("post", side, (122, 748, 152, 828), (149, 328, 181, 399)),
        ("tread", side, (201, 845, 452, 869), (213, 408, 443, 426)),
        ("rail", side, (195, 722, 479, 739), (233, 294, 467, 311)),
        ("end grain", rear, (1198, 293, 1231, 308), (368, 364, 433, 384)),
        ("tow bar", entry, (272, 316, 450, 331), (267, 320, 539, 342)),
        ("hemp", entry, (372, 452, 391, 458), (391, 519, 408, 527)),
    ):
        a = mean(sheet, ref)
        b = mean(view, capture)
        print(f"{name:<13} {a} {b} {b - a}")
