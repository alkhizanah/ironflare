"""Mean sRGB values in corresponding reference and model patches at full resolution."""

from pathlib import Path

import numpy as np
from PIL import Image

stage = Path.home() / "ssd/ironflare/rebuild323"
ref = Path("zig-out/environment-review/rebuild323/references/057-frame.png")
samples = [
    ["Outer support", "entry", [35, 329, 8, 73], [50, 404, 6, 76]],
    ["Inner support", "entry", [196, 332, 8, 79], [188, 409, 6, 73]],
    ["Upper floor", "entry", [232, 105, 84, 33], [352, 173, 90, 24]],
    ["Lower floor", "entry", [592, 239, 62, 35], [511, 322, 70, 24]],
    ["Left support", "left", [130, 798, 11, 100], [54, 447, 11, 123]],
    ["Right support", "right", [1218, 785, 9, 90], [505, 457, 11, 100]],
    ["Railing", "entry", [262, 60, 121, 2], [362, 130, 107, 2]],
    ["Rear beam", "back", [1111, 297, 71, 8], [373, 396, 54, 6]],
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
        for variant in ("before/057", "asset/057", "asset/057-medium", "asset/057-high"):
            p = stage / (variant + "-" + angle + ".png")
            if p.exists():
                print(value(p, b), end=" ")
        print()
