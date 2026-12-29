"""Check the six shared camera outputs and compare matched physical sample areas.

Images are opened only for review, after procedural painting and rendering are done.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path.home() / "ssd/ironflare/rebuild323"
TMP = Path("/home/siduck/ssd/tmp/firepit_mif_016")
OUT = BASE / "mif"
REF = Path("zig-out/environment-review/rebuild323/references/016-firepit.png")
VIEWS = ["entry", "back", "front", "rear", "left", "right"]
TIERS = ["016", "016-medium", "016-high"]

# Matched areas of the same material. The source view looks down
# into the hearth from an 18 degree angle, the entry camera from 3 degrees.
PATCHES = {
    "Front slab": ("entry", (151, 366, 191, 398), (208, 471, 246, 505)),
    "Quartz": ("entry", (218, 376, 227, 384), (267, 489, 274, 501)),
    "Warm granite": ("entry", (591, 338, 647, 376), (594, 476, 640, 508)),
    "Granite bed": ("entry", (416, 398, 481, 434), (433, 496, 523, 519)),
    "Pointed rock": ("back", (1011, 347, 1091, 400), (112, 458, 173, 495)),
    "Snow ledge": ("entry", (133, 311, 175, 321), (223, 451, 263, 460)),
    "Outer snow": ("entry", (76, 391, 102, 405), (165, 521, 187, 528)),
    "Split face": ("entry", (286, 264, 301, 278), (320, 425, 336, 441)),
    "Coal": ("entry", (449, 256, 463, 270), (452, 429, 469, 443)),
    "Flame base": ("entry", (430, 211, 438, 223), (394, 416, 403, 431)),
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
