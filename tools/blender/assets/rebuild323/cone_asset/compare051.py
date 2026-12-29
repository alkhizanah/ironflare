"""Corresponding small material patches on the turnaround and the two axial cameras."""

from pathlib import Path
import numpy as np
from PIL import Image
import sys
import json

sheet = np.asarray(
    Image.open("zig-out/environment-review/rebuild323/references/051-cone.png").convert("RGB")
)
folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")


def mean(im, box):
    x, y, r, b = box
    return np.round(im[y:b, x:r].mean(axis=(0, 1))).astype(int)


for key in sys.argv[1:] or ("051", "051-medium", "051-high"):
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
        ("PVC shoulder",entry,(228,120,285,221),(377,126,422,196)),
        ("foot skirt", entry,(165,490,337,559),(343,422,462,498)),
        ("white wrap", entry,(187,300,321,409),(349,249,447,358)),
        ("rear tape",rear,(730,276,815,418),(369,255,428,369)),
        ("base",entry,(115,679,360,699),(286,593,519,601)),
        ("dust", entry,(185,592,329,625),(329,526,470,547)),
        ("right PVC",right,(744,859,794,979),(380,119,420,193)),
        ("left PVC",side,(223,866,280,990),(381,122,422,185)),
    ):
        a = mean(sheet, ref)
        b = mean(view, capture)
        print(f"{name:<13} {a} {b} {b - a}")
