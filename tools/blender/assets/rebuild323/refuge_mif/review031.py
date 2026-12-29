"""Check the six shared camera outputs and compare matched physical sample areas.

Images are opened only for review, after procedural painting and rendering are done.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path.home() / "ssd/ironflare/rebuild323"
TMP = Path("/home/siduck/ssd/tmp/refuge_mif_031")
OUT = BASE / "mif"
REF = Path("zig-out/environment-review/rebuild323/references/031-refuge.png")
VIEWS = ["entry", "back", "front", "rear", "left", "right"]
TIERS = ["031", "031-medium", "031-high"]


# Sampling coordinates are independent of albedo-generation inputs.
PATCHES = {
    "West larch": ("entry", (228, 263, 320, 375), (232, 280, 338, 466)),
    "East larch": ("entry", (500, 239, 584, 382), (549, 282, 632, 471)),
    "Door": ("entry", (389, 339, 431, 418), (417, 425, 463, 517)),
    "Lintel": ("entry", (367, 235, 461, 249), (390, 315, 500, 330)),
    "Stone": ("entry", (491, 415, 587, 435), (539, 508, 642, 531)),
    "Flue": ("entry", (472, 49, 493, 95), (504, 81, 517, 117)),
    "Rear siding": ("back", (889, 267, 1270, 403), (189, 342, 602, 485)),
    "Rear granite": ("back", (1100, 417, 1282, 437), (443, 511, 628, 532)),
    "Rear gable": ("back", (972, 190, 1182, 241), (303, 237, 488, 313)),
    "West siding": ("left", (163, 823, 304, 952), (177, 379, 358, 497)),
    "East siding": ("right", (1063, 826, 1272, 941), (389, 371, 610, 475)),
    "Left glass": ("left", (338, 830, 363, 857), (393, 383, 416, 401)),
    "Roof": ("right", (861, 665, 1030, 772), (157, 177, 346, 295)),
    "Drift": ("right", (1093, 982, 1214, 1021), (420, 541, 514, 579)),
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
        (before / f"031-{view}.png").is_file()
        for view in ("entry", "left", "right", "back")
    ):
        samples["Original"] = {}
        for view in ("entry", "left", "right", "back"):
            with Image.open(before / f"031-{view}.png") as src:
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
