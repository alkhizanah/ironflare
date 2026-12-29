"""Compare samples on the four elevations, accounting for the original three-core pattern."""

from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
sheet = Path("zig-out/environment-review/rebuild323/references/070-precast.png")


def sample(stem=None):
    ref = stem is None

    def view(tag):
        return np.asarray(Image.open(sheet if ref else root / (stem + "-" + tag + ".png")).convert("RGB"))

    def mid(frame, X, Y, w, h):
        return np.median(
            np.concatenate([frame[y - h : y + h, x - w : x + w].reshape((-1, 3)) for x in X for y in Y]),
            axis=0,
        ).astype(int)

    front, back, left, right = map(view, ("entry", "back", "left", "right"))
    courses = [159, 214, 269] if ref else [295, 341, 386]
    ends = [582, 687, 787] if ref else [352, 441, 542]
    shafts = [207, 267, 327, 388, 499, 559, 619, 680] if ref else [180, 258, 336, 464, 542, 620]
    webs = [237, 297, 358, 529, 589, 650] if ref else [219, 297, 503, 581]
    return {
        "front": mid(front, [350] if ref else [313], courses, 224, 8),
        "back": mid(back, [1318] if ref else [415], courses, 252, 8),
        "batten end": mid(
            front, [171, 739] if ref else [164, 636], [187, 242, 297] if ref else [319, 364, 410], 16, 5
        ),
        "deck": mid(left, [286, 599] if ref else [193, 475], [524] if ref else [198], 48, 14),
        "section": mid(left, webs, ends, 6, 21),
        "cores": mid(left, shafts, ends, 11, 10),
        "stepped cut": mid(
            right,
            [1118, 1178, 1238, 1418, 1478, 1538] if ref else webs,
            [681, 782] if ref else [447, 542],
            6,
            18,
        ),
        "batten face": mid(right, [1179] if ref else [251], [618] if ref else [363], 90, 8),
    }


target = sample()
print("Sheet", {k: v.tolist() for k, v in target.items()})
for stem in ["before/070", "studio/070", "studio/070-medium", "studio/070-high"]:
    if (root / (stem + "-right.png")).exists():
        colors = sample(stem)
        print(stem, {k: v.tolist() for k, v in colors.items()})
        print(
            "Mean absolute difference",
            round(float(np.mean([abs(v - target[k]) for k, v in colors.items()])), 2),
        )
