"""Median sRGB in corresponding material regions before and after studio review."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
REF = Path("zig-out/environment-review/rebuild323/references/040-trough.png")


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
    timber=[(165, 702, 369, 90)],
    upper=[(159, 704, 357, 37)],
    lower=[(187, 777, 335, 32)],
    end=[(1032, 234, 212, 81)],
    support=[(116, 898, 121, 53), (116, 842, 106, 29)],
    post=[(366, 109, 61, 323)],
    steel=[(106, 706, 27, 90), (582, 709, 25, 93)],
    snow=[(378, 34, 35, 10)],
    cavern=[(1095, 121, 28, 37)],
)
data = {"reference": target}
print(target)
for stem in ("040", "040-medium", "040-high"):

    def photo(angle, stem=stem, **kw):
        return sample(OUT / (stem + "-" + angle + ".png"), **kw)

    row = photo(
        "left",
        timber=[(256, 270, 263, 83)],
        upper=[(256, 271, 263, 31)],
        lower=[(256, 349, 263, 25)],
        support=[(138, 449, 103, 28), (566, 449, 109, 28)],
        steel=[(124, 276, 24, 73), (606, 276, 21, 73)],
    )
    row.update(photo("entry", post=[(378, 299, 44, 246)], snow=[(386, 273, 27, 8)]))
    row.update(photo("back", end=[(307, 368, 181, 67)], cavern=[(341, 203, 30, 37)]))
    data[stem] = row
    print(stem, row)
(OUT / "040.colors.json").write_text(json.dumps(data, indent=2) + "\n")
