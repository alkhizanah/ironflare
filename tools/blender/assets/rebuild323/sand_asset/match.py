"""Mean sRGB values in corresponding reference and model patches at full resolution."""

from pathlib import Path

import numpy as np
from PIL import Image

stage = Path.home() / "ssd/ironflare/rebuild323"
ref = Path("zig-out/environment-review/rebuild323/references/072-sand.png")
samples = [
    ["Bank", "entry", [258, 266, 135, 73], [250, 330, 140, 69]],
    ["Crest", "entry", [432, 165, 105, 23], [442, 179, 82, 30]],
    ["Shovel cut", "entry", [516, 241, 46, 54], [509, 318, 36, 58]],
    ["Lip", "entry", [522, 206, 23, 27], [510, 275, 28, 19]],
    ["Apron deposit", "entry", [567, 350, 65, 32], [502, 429, 57, 29]],
    ["Back", "back", [971, 239, 142, 47], [310, 277, 125, 51]],
    ["West shoulder", "left", [293, 698, 131, 117], [310, 247, 110, 128]],
    ["East shoulder", "right", [1187, 686, 55, 86], [438, 246, 67, 87]],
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
        for variant in ("before/072", "asset/072", "asset/072-medium", "asset/072-high"):
            p = stage / (variant + "-" + angle + ".png")
            if p.exists():
                print(value(p, b), end=" ")
        print()
