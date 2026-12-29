"""Median sRGB in corresponding material regions before and after studio review."""

import json
from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
REF = Path("zig-out/environment-review/rebuild323/references/020-logcabin.png")


def sample(path, **boxes):
    rgb = np.asarray(Image.open(path).convert("RGB"))
    return {
        name: np.rint(
            np.median(
                np.concatenate([rgb[y : y + h, x : x + w].reshape(-1, 3) for x, y, w, h in parts]),
                axis=0,
            )
        )
        .astype(int)
        .tolist()
        for name, parts in boxes.items()
    }


target = sample(
    REF,
    walls=[(141, 353, 84, 192), (419, 344, 65, 199)],
    ends=[
        (x - 8, y - 6, 16, 13)
        for x, ys in [
            (115, [337, 374, 421, 456, 493, 532]),
            (512, [322, 362, 394, 422, 469, 501, 538]),
        ]
        for y in ys
    ],
    door=[(269, 417, 64, 97)],
    gable=[(240, 193, 143, 80)],
    snow=[(137, 739, 350, 132)],
    glass=[(898, 381, 34, 37), (894, 438, 37, 33), (952, 439, 35, 34)],
    stone=[(104, 571, 124, 10)],
)
print(target)
data = {"reference": target}
for stem in ("020", "020-medium", "020-high"):
    row = sample(
        OUT / (stem + "-entry.png"),
        walls=[(214, 365, 95, 205), (485, 357, 102, 213)],
        ends=[
            (x - 8, y - 7, 16, 14) for x in [183, 617] for y in [379, 415, 450, 483, 518, 551, 586]
        ],
        door=[(361, 459, 50, 78)],
        gable=[(340, 233, 116, 70)],
        stone=[(240, 590, 75, 9)],
    )
    row.update(
        sample(
            OUT / (stem + "-right.png"),
            snow=[(154, 105, 499, 216)],
            glass=[(287, 424, 36, 30), (345, 426, 37, 29), (289, 466, 36, 30), (347, 466, 35, 32)],
        )
    )
    data[stem] = row
    print(stem, row)
(OUT / "020.colors.json").write_text(json.dumps(data, indent=2) + "\n")
