"""Mean sRGB values in corresponding reference and model patches at full resolution."""

from pathlib import Path

import numpy as np
from PIL import Image

stage = Path.home() / "ssd/ironflare/rebuild323"
ref = Path("zig-out/environment-review/rebuild323/references/071-rebar.png")
samples = [
    ["Front left steel", "entry", [114, 103, 8, 49], [186, 120, 8, 46]],
    ["Front right steel", "entry", [504, 100, 8, 52], [610, 120, 8, 47]],
    ["Intermediate", "entry", [193, 110, 7, 45], [263, 120, 6, 48]],
    ["Rear steel", "back", [974, 108, 9, 46], [454, 123, 7, 41]],
    ["Stirrup", "entry", [135, 163, 48, 5], [220, 184, 34, 4]],
    ["Rolled front", "entry", [260, 485, 130, 10], [327, 499, 140, 10]],
    ["Rolled bottom", "entry", [235, 534, 155, 10], [330, 553, 138, 11]],
    ["Front band", "entry", [196, 470, 13, 50], [287, 504, 12, 44]],
    ["Rear band", "back", [805, 433, 10, 30], [287, 518, 10, 30]],
    ["Skid end", "entry", [72, 574, 48, 26], [177, 581, 42, 21]],
    ["Skid left", "left", [110, 1186, 290, 20], [170, 579, 246, 18]],
    ["Skid right", "right", [750, 1172, 310, 20], [174, 576, 239, 20]],
    ["Cut steel", "left", [421, 1095, 11, 11], [452, 510, 11, 11]],
]


def value(path, rect):
    x, y, w, h = rect
    with Image.open(path) as img:
        patch = np.array(img.convert("RGB").crop((x, y, x + w, y + h)), float)
        return "/".join(str(round(x)) for x in np.mean(patch, axis=(0, 1)))


if __name__ == "__main__":
    print("Reference, baseline, Low, Medium and High average RGB")
    for label, angle, a, b in samples:
        print(label, value(ref, a), end=" ")
        for variant in ("before/071", "asset/071", "asset/071-medium", "asset/071-high"):
            p = stage / (variant + "-" + angle + ".png")
            if p.exists():
                print(value(p, b), end=" ")
        print()
