"""Mean sRGB values in corresponding reference and model patches at full resolution."""

from pathlib import Path

import numpy as np
from PIL import Image

stage = Path.home() / "ssd/ironflare/rebuild323"
ref = Path("zig-out/environment-review/rebuild323/references/073-sandbags.png")
samples = [
    ["Front top left", "entry", [69, 137, 84, 36], [70, 223, 72, 29]],
    ["Front top darker", "entry", [198, 137, 77, 37], [188, 223, 72, 29]],
    ["Front top third", "entry", [311, 137, 84, 37], [306, 223, 76, 29]],
    ["Upper course", "entry", [115, 193, 109, 28], [130, 275, 71, 24]],
    ["Centre course", "entry", [62, 239, 84, 28], [68, 324, 68, 21]],
    ["Second course", "entry", [136, 282, 66, 23], [132, 363, 68, 22]],
    ["Base", "entry", [62, 322, 91, 18], [68, 400, 77, 19]],
    ["Back top", "back", [1354, 139, 92, 36], [537, 225, 76, 29]],
    ["Back middle", "back", [1118, 238, 73, 26], [311, 325, 74, 20]],
    ["Back lowest", "back", [879, 320, 89, 19], [64, 402, 83, 19]],
    ["Left end", "left", [351, 557, 90, 45], [352, 177, 96, 57]],
    ["Right end", "right", [1176, 643, 96, 37], [341, 279, 115, 37]],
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
        for variant in ("before/073", "asset/073", "asset/073-medium", "asset/073-high"):
            p = stage / (variant + "-" + angle + ".png")
            if p.exists():
                print(value(p, b), end=" ")
        print()
