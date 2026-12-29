"""Corresponding small material patches on the turnaround and the two axial cameras."""

from pathlib import Path
import numpy as np
from PIL import Image
import sys
import json

sheet = np.asarray(
    Image.open("zig-out/environment-review/rebuild323/references/030-ranger.png").convert("RGB")
)
folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")


def mean(im, box):
    x, y, r, b = box
    return np.round(im[y:b, x:r].mean(axis=(0, 1))).astype(int)


for key in sys.argv[1:] or ("030", "030-medium", "030-high"):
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
        ("slate", entry, (339, 181, 544, 238), (371, 286, 603, 351)),
        ("fascia", entry, (292, 252, 556, 261), (356, 364, 642, 370)),
        ("passage post", entry, (215, 337, 226, 436), (264, 452, 274, 551)),
        ("shutter", entry, (397, 315, 600, 348), (453, 426, 634, 457)),
        ("glass", entry, (398, 357, 449, 398), (445, 468, 502, 498)),
        ("front sill", entry, (410, 410, 537, 418), (441, 510, 638, 516)),
        ("fieldstone", entry, (363, 470, 657, 494), (378, 573, 704, 595)),
        ("pennant", entry, (95, 69, 114, 98), (100, 96, 111, 127)),
        ("staff", entry, (142, 143, 151, 366), (139, 224, 146, 451)),
        ("red jamb", right, (1104, 845, 1113, 1002), (460, 441, 469, 523)),
        ("door", right, (1016, 881, 1081, 976), (390, 468, 435, 525)),
        ("rear wall", rear, (829, 308, 1081, 447), (114, 401, 393, 546)),
    ):
        a = mean(sheet, ref)
        b = mean(view, capture)
        print(f"{name:<13} {a} {b} {b - a}")
