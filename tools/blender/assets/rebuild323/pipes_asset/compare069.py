"""Corresponding small material patches on the turnaround and the two axial cameras."""

from pathlib import Path
import numpy as np
from PIL import Image
import sys
import json

sheet = np.asarray(
    Image.open("zig-out/environment-review/rebuild323/references/069-pipes.png").convert("RGB")
)
folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")


def mean(im, box):
    x, y, r, b = box
    return np.round(im[y:b, x:r].mean(axis=(0, 1))).astype(int)


for key in sys.argv[1:] or ("069", "069-medium", "069-high"):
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
        ("barrel top",side,(244,563,370,619),(258,156,380,202)),
        ("barrel base",side,(254,847,359,887),(265,488,369,530)),
        ("bell",side,(121,566,152,638),(171,135,205,218)),
        ("spigot",entry,(258,44,299,56),(264,167,310,176)),
        ("bore depth",entry,(261,94,294,125),(273,288,309,308)),
        ("socket",rear,(957,118,971,151),(190,244,205,269)),
        ("timber",entry,(434,451,570,470),(445,543,541,554)),
        ("end grain",side,(201,918,228,965),(236,535,261,593)),
    ):
        a = mean(sheet, ref)
        b = mean(view, capture)
        print(f"{name:<13} {a} {b} {b - a}")
