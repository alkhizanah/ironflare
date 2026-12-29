"""Mean sRGB values in corresponding reference and model patches at full resolution."""

from pathlib import Path

import numpy as np
from PIL import Image

stage = Path.home() / "ssd/ironflare/rebuild323"
ref = Path("zig-out/environment-review/rebuild323/references/058-framebay.png")
samples = [
    ["Front support", "entry", [79, 221, 24, 205], [123, 255, 23, 217]],
    ["Rear support", "back", [1271, 235, 21, 185], [653, 282, 22, 207]],
    ["Left web", "left", [82, 752, 21, 210], [82, 237, 23, 225]],
    ["Right web", "right", [1272, 748, 22, 217], [696, 239, 22, 213]],
    ["Plate", "entry", [78, 128, 21, 34], [125, 176, 22, 29]],
    ["Crossbeam", "entry", [183, 128, 303, 18], [223, 182, 322, 17]],
    ["Deck", "entry", [153, 41, 229, 61], [179, 66, 281, 79]],
    ["Gusset", "entry", [112, 158, 28, 26], [157, 212, 36, 30]],
    ["Pad", "entry", [57, 505, 63, 12], [114, 596, 39, 8]],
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
        for variant in ("before/058", "asset/058", "asset/058-medium", "asset/058-high"):
            p = stage / (variant + "-" + angle + ".png")
            if p.exists():
                print(value(p, b), end=" ")
        print()
