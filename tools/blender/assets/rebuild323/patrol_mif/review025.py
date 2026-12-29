"""Check the six shared camera outputs and compare matched physical sample areas.

Images are opened only for review, after procedural painting and rendering are done.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path.home() / "ssd/ironflare/rebuild323"
TMP = Path("/home/siduck/ssd/tmp/patrol_mif_025")
OUT = BASE / "mif"
REF = Path("zig-out/environment-review/rebuild323/references/025-patrol.png")
VIEWS = ["entry", "back", "front", "rear", "left", "right"]
TIERS = ["025", "025-medium", "025-high"]


# Sampling coordinates are independent of albedo-generation inputs.
PATCHES = {
    "Rear upper": ("back", (753, 227, 1136, 326), (235, 330, 563, 397)),
    "Rear lower": ("back", (761, 405, 1136, 532), (239, 469, 562, 559)),
    "Left lower": ("left", (128, 1044, 480, 1156), (241, 493, 553, 571)),
    "Right mid": ("right", (776, 870, 839, 1069), (241, 357, 305, 485)),
    "Fascia": ("entry", (231, 174, 356, 182), (239, 269, 362, 278)),
    "Rafter": ("entry", (390, 186, 403, 196), (466, 284, 474, 292)),
    "Snow": ("entry", (133, 147, 508, 160), (211, 242, 534, 253)),
    "Jamb": ("entry", (356, 275, 366, 508), (445, 365, 452, 552)),
    "Lintel": ("entry", (364, 250, 497, 263), (456, 344, 548, 353)),
    "Blind": ("entry", (153, 251, 290, 318), (267, 334, 366, 395)),
    "Door": ("entry", (379, 346, 452, 481), (468, 425, 516, 528)),
    "Door upper": ("entry", (375, 204, 494, 243), (456, 296, 549, 332)),
    "Door rail": ("entry", (381, 330, 472, 338), (468, 407, 528, 414)),
    "Front wall": ("entry", (123, 410, 337, 525), (236, 471, 424, 561)),
    "Front corner": ("entry", (94, 236, 109, 531), (207, 320, 219, 554)),
    "Front glass": ("entry", (155, 327, 214, 373), (269, 403, 310, 433)),
    "Front sill": ("entry", (144, 382, 298, 387), (263, 442, 377, 446)),
    "Side glass high": ("left", (256, 891, 308, 939), (344, 351, 383, 392)),
    "Side glass low": ("left", (255, 956, 308, 1009), (340, 414, 385, 462)),
    "Step": ("entry", (362, 556, 495, 569), (448, 591, 554, 600)),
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
    def snow_sample(img, rect):
        rgb = np.asarray(img.crop(rect), dtype=float)[:, :, :3]
        mean = rgb.mean(axis=(0, 1)).round().astype(int).tolist()
        return mean, round(float(rgb.mean(axis=2).std()), 1)

    samples = {}
    with Image.open(REF) as ref:
        print("Sheet roof RGB and tonal deviation", snow_sample(ref, (120, 144, 501, 162)))
        samples["Sheet"] = {k: med(ref, r) for k, (v, r, s) in PATCHES.items()}
    before = BASE / "before"
    if all(
        (before / f"025-{view}.png").is_file()
        for view in ("entry", "left", "right", "back")
    ):
        samples["Original"] = {}
        for view in ("entry", "left", "right", "back"):
            with Image.open(before / f"025-{view}.png") as src:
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
                stem = OUT / tier
                latest = max(stem.with_suffix(ext).stat().st_mtime_ns for ext in (".glb", ".blend"))
                assert Path(src.filename).stat().st_mtime_ns >= latest
                if view == "entry":
                    print(tier, "roof RGB and tonal deviation", snow_sample(src, (200, 232, 500, 260)))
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
