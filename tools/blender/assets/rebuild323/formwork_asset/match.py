"""Mean sRGB values in corresponding reference and model patches at full resolution."""

from pathlib import Path

import numpy as np
from PIL import Image

stage = Path.home() / "ssd/ironflare/rebuild323"
ref = Path("zig-out/environment-review/rebuild323/references/056-formwork.png")
samples = [
    ["Plywood", "entry", [67, 260, 89, 54], [129, 274, 85, 60]],
    ["Plywood 2", "entry", [206, 251, 83, 70], [281, 279, 85, 67]],
    ["Panel reverse", "back", [848, 358, 78, 31], [304, 325, 72, 33]],
    ["Yellow edge", "entry", [49, 234, 8, 121], [107, 235, 6, 116]],
    ["Top rail", "entry", [243, 38, 155, 5], [329, 37, 87, 6]],
    ["Profile", "left", [336, 808, 22, 137], [396, 226, 17, 119]],
    ["Jack", "entry", [151, 426, 9, 42], [248, 490, 9, 70]],
    ["Platform", "back", [883, 149, 120, 17], [312, 163, 77, 12]],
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
        for variant in ("before/056", "asset/056", "asset/056-medium", "asset/056-high"):
            p = stage / (variant + "-" + angle + ".png")
            if p.exists():
                print(value(p, b), end=" ")
        print()
