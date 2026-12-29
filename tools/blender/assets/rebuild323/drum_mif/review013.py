"""Check the six shared camera outputs and compare matched physical sample areas.

Images are opened only for review, after procedural painting and rendering are done.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path.home() / "ssd/ironflare/rebuild323"
TMP = Path("/home/siduck/ssd/tmp/drum_mif_013")
OUT = BASE / "mif"
REF = Path("zig-out/environment-review/rebuild323/references/013-drum.png")
VIEWS = ["entry", "back", "front", "rear", "left", "right"]
TIERS = ["013", "013-medium", "013-high"]

# The reference turns on the top left cell and the lower left cell.
# Sample fixed image rectangles away from lettering, seams and cast shadows.
PATCHES = {
    "Pine upper": ("entry", (287, 126, 379, 173), (347, 182, 432, 224)),
    "Pine side": ("entry", (451, 220, 506, 253), (513, 276, 574, 310)),
    "Pine lower": ("entry", (293, 310, 375, 342), (365, 373, 431, 401)),
    "Strap": ("entry", (235, 137, 249, 212), (304, 197, 316, 266)),
    "Leg": ("entry", (94, 363, 146, 436), (172, 403, 223, 473)),
    "Snow": ("entry", (106, 337, 141, 350), (186, 372, 213, 382)),
    "Steel head": ("left", (206, 778, 356, 938), (326, 206, 474, 355)),
    "Pan": ("entry", (215, 535, 416, 554), (316, 566, 473, 591)),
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
    if all((before / f"013-{view}.png").is_file() for view in ("entry", "left")):
        samples["Original"] = {}
        for view in ("entry", "left"):
            with Image.open(before / f"013-{view}.png") as src:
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
