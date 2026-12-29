"""Check the six shared camera outputs and compare matched physical sample areas.

Images are opened only for review, after procedural painting and rendering are done.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path.home() / "ssd/ironflare/rebuild323"
TMP = Path("/home/siduck/ssd/tmp/slab_mif_035")
OUT = BASE / "mif"
REF = Path("zig-out/environment-review/rebuild323/references/035-slab.png")
VIEWS = ["entry", "back", "front", "rear", "left", "right"]
TIERS = ["035", "035-medium", "035-high"]


# Sampling coordinates are independent of albedo-generation inputs.
PATCHES = {
    "Snow": ("entry", (310, 181, 407, 207), (297, 263, 392, 279)),
    "High point": ("entry", (654, 149, 747, 163), (585, 234, 658, 246)),
    "Left bevel": ("entry", (207, 266, 269, 289), (201, 325, 266, 345)),
    "Toe": ("entry", (126, 331, 202, 354), (126, 392, 199, 414)),
    "Stone": ("entry", (585, 205, 686, 242), (538, 288, 628, 316)),
    "Runoff": ("entry", (486, 215, 520, 256), (468, 301, 495, 334)),
    "Joint": ("entry", (315, 288, 365, 302), (296, 352, 344, 365)),
    "Fragment": ("entry", (592, 302, 676, 346), (530, 370, 602, 399)),
    "Chip": ("entry", (251, 342, 302, 360), (241, 401, 287, 418)),
    "Rear snow": ("back", (1085, 151, 1155, 166), (243, 244, 312, 258)),
    "Rear stone": ("back", (1377, 262, 1520, 311), (542, 370, 664, 395)),
    "Low snow": ("left", (238, 560, 365, 600), (244, 194, 386, 240)),
    "Low stone": ("left", (177, 730, 325, 776), (151, 426, 314, 472)),
    "High stone": ("right", (1100, 644, 1242, 696), (161, 239, 306, 282)),
}


def med(image, rect):
    return (
        np.median(np.asarray(image.crop(rect))[:, :, :3], axis=(0, 1))
        .round()
        .astype(int)
        .tolist()
    )


if __name__ == "__main__":
    TMP.mkdir(exist_ok=True)
    samples = {}
    with Image.open(REF) as ref:
        samples["Sheet"] = {k: med(ref, r) for k, (v, r, s) in PATCHES.items()}
    before = BASE / "before"
    if all(
        (before / f"035-{view}.png").is_file()
        for view in ("entry", "left", "right", "back")
    ):
        samples["Original"] = {}
        for view in ("entry", "left", "right", "back"):
            with Image.open(before / f"035-{view}.png") as src:
                for key, (tag, _, rect) in PATCHES.items():
                    if tag == view:
                        samples["Original"][key] = med(src, rect)
    for tier in TIERS:
        stats = json.loads((OUT / (tier + ".stats.json")).read_text())
        assert stats["triangles"] <= stats["cap"]
        samples[tier] = {}
        montage = Image.new("RGB", (1200, 640))
        for j, view in enumerate(VIEWS):
            with Image.open(OUT / (tier + "-" + view + ".png")) as src:
                assert src.size == (800, 640)
                montage.paste(
                    src.resize((400, 320), Image.Resampling.LANCZOS),
                    (400 * (j % 3), 320 * (j // 3)),
                )
                for key, (tag, _, rect) in PATCHES.items():
                    if view == tag:
                        samples[tier][key] = med(src, rect)
        montage.save(TMP / (tier + "-review.jpg"), quality=94)
    print("Median sRGB", *samples)
    for label in PATCHES:
        print(label, *[s[label] for s in samples.values()])

    for label, data in samples.items():
        diffs = [np.abs(np.array(data[p]) - samples["Sheet"][p]) for p in PATCHES]
        print(label, "mean absolute channel deviation", round(np.mean(diffs), 2))
