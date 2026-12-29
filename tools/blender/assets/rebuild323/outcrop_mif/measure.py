"""Median sRGB in corresponding material regions before and after studio review."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
REF = Path("zig-out/environment-review/rebuild323/references/024-outcrop.png")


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
    core=[(305, 165, 160, 130), (343, 118, 112, 47)],
    buttress=[(92, 215, 156, 211)],
    rib=[(558, 173, 64, 113)],
    shelf=[(483, 397, 180, 53)],
    snow=[(529, 333, 95, 19), (573, 314, 35, 16)],
)
print(target)
data = {"reference": target}
for stem in ("024", "024-medium", "024-high"):
    row = sample(
        OUT / (stem + "-entry.png"),
        core=[(321, 227, 183, 126), (373, 162, 114, 56)],
        buttress=[(105, 318, 130, 208)],
        rib=[(586, 232, 54, 137)],
        shelf=[(520, 495, 184, 55)],
        snow=[(555, 438, 113, 21), (576, 427, 43, 9)],
    )
    data[stem] = row
    print(stem, row)
(OUT / "024.colors.json").write_text(json.dumps(data, indent=2) + "\n")
