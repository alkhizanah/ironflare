"""Corresponding small material patches on the turnaround and the two axial cameras."""

from pathlib import Path
import numpy as np
from PIL import Image
import sys
import json

sheet = np.asarray(
    Image.open("zig-out/environment-review/rebuild323/references/050-cabins.png").convert("RGB")
)
folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")


def mean(im, box):
    x, y, r, b = box
    return np.round(im[y:b, x:r].mean(axis=(0, 1))).astype(int)


for key in sys.argv[1:] or ("050", "050-medium", "050-high"):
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
        ("end sheet", side, (242,570,491,656),(186,156,452,231)),
        ("end dado", side, (235,688,499,711),(185,266,453,295)),
        ("door", entry, (332,322,367,374),(379,400,393,429)),
        ("front pane", entry, (272,288,289,325),(329,375,341,395)),
        ("rear pane", rear, (948,141,977,170),(297,252,320,274)),
        ("edge channel", entry, (358,237,401,241),(442,334,486,337)),
        ("roof apron", entry, (354,92,483,96),(409,203,510,207)),
        ("top cladding", entry, (357,109,487,124),(403,218,530,235)),
        ("toe plate",entry,(388,226,410,230),(469,323,494,326)),
    ):
        a = mean(sheet, ref)
        b = mean(view, capture)
        print(f"{name:<13} {a} {b} {b - a}")
