"""Corresponding small material patches on the turnaround and the two axial cameras."""

from pathlib import Path
import numpy as np
from PIL import Image
import sys
import json

sheet = np.asarray(
    Image.open("zig-out/environment-review/rebuild323/references/026-picnic.png").convert("RGB")
)
folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")


def mean(im, box):
    x, y, r, b = box
    return np.round(im[y:b, x:r].mean(axis=(0, 1))).astype(int)


for key in sys.argv[1:] or ("026", "026-medium", "026-high"):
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
    for name, view, ref, capture in (
        ("front edge", entry, (99, 181, 561, 193), (100, 239, 706, 253)),
        ("seat edge", entry, (42, 328, 606, 342), (75, 393, 728, 407)),
        ("leg", entry, (113, 379, 136, 415), (131, 458, 154, 491)),
        ("brace", entry, (231, 244, 261, 256), (237, 295, 257, 308)),
        ("end grain", side, (280, 635, 336, 652), (443, 239, 490, 257)),
        ("cleat", side, (293, 660, 443, 678), (319, 266, 480, 281)),
        ("seat rail", side, (282, 799, 450, 821), (300, 393, 490, 416)),
        ("table snow", entry, (174, 120, 270, 146), (200, 164, 268, 189)),
        ("seat snow", entry, (75, 304, 187, 315), (125, 364, 190, 376)),
    ):
        x = mean(sheet, ref)
        y = mean(view, capture)
        print(f"{name:<13} {x}  {y}   {y - x}")
