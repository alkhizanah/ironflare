"""Corresponding small material patches on the turnaround and the two axial cameras."""

from pathlib import Path
import numpy as np
from PIL import Image
import sys
import json

sheet = np.asarray(
    Image.open("zig-out/environment-review/rebuild323/references/070-precast.png").convert("RGB")
)
folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")


def mean(im, box):
    x, y, r, b = box
    return np.round(im[y:b, x:r].mean(axis=(0, 1))).astype(int)


for key in sys.argv[1:] or ("070", "070-medium", "070-high"):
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
        ("near plank",entry,(216,143,499,172),(214,286,466,307)),
        ("second plank",entry,(216,212,502,232),(214,338,466,352)),
        ("base plank",entry,(215,258,505,282),(214,382,466,395)),
        ("back plank",rear,(1163,145,1446,169),(218,287,461,306)),
        ("cut left",side,(176,551,432,559),(134,321,380,329)),
        ("cut right",right,(1338,585,1580,591),(417,365,654,372)),
        ("deck",side,(215,508,379,538),(154,144,331,236)),
        ("spacer",entry,(144,183,190,193),(145,314,183,322)),
        ("side timber",right,(1134,612,1241,626),(186,353,291,371)),
        ("core",side,(198,572,217,592),(170,343,190,359)),
    ):
        a = mean(sheet, ref)
        b = mean(view, capture)
        print(f"{name:<13} {a} {b} {b - a}")
