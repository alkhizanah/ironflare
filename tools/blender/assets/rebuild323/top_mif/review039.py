"""Check the six shared camera outputs and compare matched physical sample areas.

Images are opened only for review, after procedural painting and rendering are done.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path.home() / "ssd/ironflare/rebuild323"
TMP = Path("/home/siduck/ssd/tmp/top_mif_039")
OUT = BASE / "mif"
REF = Path("zig-out/environment-review/rebuild323/references/039-top.png")
VIEWS = ["entry", "back", "front", "rear", "left", "right"]
TIERS = ["039", "039-medium", "039-high"]


# Sampling coordinates are independent of albedo-generation inputs.
PATCHES = {
    "Front gable": ("entry", (247, 87, 379, 105), (352, 121, 442, 137)),
    "Jamb": ("entry", (154, 180, 164, 350), (255, 212, 264, 362)),
    "Transom": ("entry", (195, 149, 280, 164), (294, 163, 369, 178)),
    "Shaft": ("entry", (306, 241, 325, 386), (393, 244, 410, 393)),
    "Return": ("entry", (227, 191, 295, 199), (319, 198, 375, 207)),
    "Ramp": ("entry", (225, 435, 401, 468), (320, 447, 477, 462)),
    "Hazard": ("entry", (230, 480, 387, 486), (323, 467, 480, 473)),
    "Pier": ("entry", (115, 585, 164, 599), (224, 585, 258, 595)),
    "Rear green": ("back", (809, 143, 1077, 266), (275, 175, 518, 300)),
    "Rear glazing": ("back", (853, 336, 868, 353), (316, 357, 330, 371)),
    "Rear rim": ("back", (828, 428, 1090, 438), (285, 445, 514, 454)),
    "Side green": ("left", (127, 772, 242, 844), (232, 185, 333, 265)),
    "Side trim": ("left", (261, 757, 270, 1014), (348, 180, 358, 430)),
    "Side glass": ("left", (323, 930, 341, 946), (405, 335, 422, 347)),
    "Upper panel": ("right", (1015, 774, 1121, 842), (465, 183, 560, 257)),
    "Roof": ("left", (124, 671, 414, 716), (237, 69, 473, 143)),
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
        (before / f"039-{view}.png").is_file()
        for view in ("entry", "left", "right", "back")
    ):
        samples["Original"] = {}
        for view in ("entry", "left", "right", "back"):
            with Image.open(before / f"039-{view}.png") as src:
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
