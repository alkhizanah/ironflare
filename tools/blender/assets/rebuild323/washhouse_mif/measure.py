"""Median sRGB in corresponding material regions before and after studio review."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
REF = Path("zig-out/environment-review/rebuild323/references/041-washhouse.png")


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
    doors=[(x, 216, 76, 94) for x in [126, 308, 489, 668]],
    posts=[(x, 130, 20, 207) for x in [70, 251, 615, 793]],
    rear=[(982, 165, 657, 138)],
    stone=[(101, 374, 101, 7)],
    bench=[(1271, 720, 189, 23)],
    hardware=[(x, 253, 7, 25) for x in [209, 386, 567, 744]],
    vents=[(111, 104, 125, 24)],
    snow=[(1244, 371, 269, 9)],
    tracks=[(205, 386, 416, 9)],
)
print(target)
data = {"reference": target}
for stem in ("041", "041-medium", "041-high"):

    def photo(angle, stem=stem, **kw):
        return sample(OUT / (stem + "-" + angle + ".png"), **kw)

    row = photo(
        "entry",
        doors=[(x, 345, 46, 69) for x in (136, 286, 436, 586)],
        posts=[(x, 245, 11, 154) for x in [79, 231, 532, 682]],
        stone=[(103, 473, 84, 4)],
        hardware=[(x, 376, 6, 20) for x in [184, 335, 485, 635]],
        vents=[(115, 258, 107, 23)],
        tracks=[(191, 480, 450, 7)],
    )
    row.update(photo("back", rear=[(149, 293, 540, 102)], snow=[(209, 441, 353, 9)]))
    row.update(photo("right", bench=[(359, 446, 193, 23)]))
    data[stem] = row
    print(stem, row)
(OUT / "041.colors.json").write_text(json.dumps(data, indent=2) + "\n")
