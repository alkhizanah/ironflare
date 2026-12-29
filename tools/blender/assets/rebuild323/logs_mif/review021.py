"""Check the six shared camera outputs and compare matched physical sample areas.

Images are opened only for review, after procedural painting and rendering are done.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path.home() / "ssd/ironflare/rebuild323"
TMP = Path("/home/siduck/ssd/tmp/logs_mif_021")
OUT = BASE / "mif"
REF = Path("zig-out/environment-review/rebuild323/references/021-logs.png")
VIEWS = ["entry", "back", "front", "rear", "left", "right"]
TIERS = ["021", "021-medium", "021-high"]


# Matched regions in the front and left elevations. Use all 15 cuts to
# distinguish genuine material colour from a single stem's weathering.
def square(cx, cy, r=23):
    return (cx - r, cy - r, cx + r, cy + r)


PATCHES = {}
for rank, srcx, srcy, dstx, dsty in [
    ("lower", [104, 222, 332, 445, 555, 675], 359, [104, 223, 341, 458, 574, 691], 410),
    ("mid", [162, 283, 390, 508, 621], 266, [165, 283, 399, 515, 633], 312),
    ("upper", [231, 345, 451, 563], 165, [225, 341, 457, 575], 211),
]:
    for i, (sx, dx) in enumerate(zip(srcx, dstx)):
        PATCHES[f"{rank} {i + 1}"] = ("entry", square(sx, srcy), square(dx, dsty))
PATCHES.update(
    {
        "Bark upper": ("left", (159, 616, 540, 668), (169, 172, 586, 206)),
        "Bark middle": ("left", (155, 735, 585, 779), (175, 300, 593, 340)),
        "Bark lower": ("left", (155, 841, 580, 892), (180, 425, 590, 469)),
        "Bark lit": ("left", (141, 598, 600, 628), (169, 148, 590, 173)),
        "Bark shade": ("left", (190, 653, 634, 679), (169, 216, 590, 234)),
        "Skids": ("entry", (101, 419, 584, 432), (100, 483, 670, 494)),
        "Channel snow": ("entry", (278, 97, 299, 116), (270, 145, 290, 157)),
    }
)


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
    if all((before / f"021-{view}.png").is_file() for view in ("entry", "left")):
        samples["Original"] = {}
        for view in ("entry", "left"):
            with Image.open(before / f"021-{view}.png") as src:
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
