"""Compare the medians of matched surface regions across the sheet and Blender views."""

from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
sheet = Path("zig-out/environment-review/rebuild323/references/046-blocks.png")


def sample(stem=None):
    ref = stem is None

    def load(tag):
        return np.asarray(Image.open(sheet if ref else root / (stem + "-" + tag + ".png")).convert("RGB"))

    px = load("entry")
    lower = [182, 449, 715] if ref else [160, 400, 640]
    upper = [317, 583] if ref else [280, 520]

    def patch(frame, centers, y, offsets):
        return np.median(
            np.concatenate(
                [frame[y[0] : y[1], c + x : c + t].reshape((-1, 3)) for c in centers for x, t in offsets]
            ),
            axis=0,
        ).astype(int)

    cheeks = [(-88, -32), (32, 88)]
    groups = {
        "upper face": patch(px, upper, (131, 188) if ref else (260, 308), cheeks),
        "lower face": patch(px, lower, (270, 319) if ref else (376, 418), cheeks),
        "foot": patch(px, lower, (336, 348) if ref else (432, 443), [(-97, 97)]),
        "seam": patch(px, upper, (115, 120) if ref else (243, 248), [(-86, 86)]),
        "mouth": patch(px, lower, (302, 313) if ref else (405, 415), [(-9, 9)]),
        "boss": patch(
            px,
            [265, 387, 520, 642] if ref else [226, 334, 466, 574],
            (62, 71) if ref else (200, 208),
            [(-17, 17)],
        ),
    }
    for tag, center in [("left", 443), ("right", 1330)]:
        frame = load(tag)
        groups[tag + " end"] = patch(
            frame, [center] if ref else [400], (543, 641) if ref else (194, 327), [(-63, 63)]
        )
        groups[tag + " base"] = patch(
            frame, [center] if ref else [400], (710, 821) if ref else (430, 571), [(-63, 63)]
        )
    return groups


target = sample()
print("Sheet", {k: v.tolist() for k, v in target.items()})
for stem in ("before/046", "studio/046", "studio/046-medium", "studio/046-high"):
    if (root / (stem + "-right.png")).exists():
        groups = sample(stem)
        print(stem, {k: v.tolist() for k, v in groups.items()})
        print(
            "Mean absolute error", round(float(np.mean([abs(v - target[k]) for k, v in groups.items()])), 2)
        )


def joint_samples(path):
    frame = np.asarray(Image.open(path).convert("L"))
    data = [frame[a:b, x - 1 : x + 1] for a, b, x in [(224, 319, 400), (342, 437, 280), (342, 437, 520)]]
    return [(int(np.median(seg)), int(np.quantile(seg, 0.95)), int(np.max(seg))) for seg in data]


for suffix in ("", "-medium", "-high"):
    for view in ("entry", "back"):
        name = f"046{suffix}-{view}.png"
        path = root / "studio" / name
        if path.is_file():
            print(name, "joint median, 95th and max", joint_samples(path))
