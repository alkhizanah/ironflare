"""Compare the same material patches on the supplied reference and the actual studio renders."""

from pathlib import Path
import json
import numpy as np
from PIL import Image

ROOT = Path.home() / "ssd/ironflare/rebuild323/mif"
PHOTO = Path("zig-out/environment-review/rebuild323/references/012-cordwood.png")


def read(path):
    return np.asarray(Image.open(path).convert("RGB"))


def rectangles(a, *boxes):
    return np.concatenate([a[y : y + h, x : x + w, :].reshape(-1, 3) for x, y, w, h in boxes])


def med(patches):
    return {k: np.rint(np.median(pts, axis=0)).astype(int).tolist() for k, pts in patches.items()}


def wood_patches(image, layout):
    # Use a small centered square per exposed cut. Bark, gaps, snow and cast
    # shadows outside the cuts must not contribute to the end-grain sample.
    return rectangles(image, *[(x - 13, y - 13, 26, 26) for y, xs in layout for x in xs])


REFERENCE_CUTS = [
    (355, [116, 190, 272, 349, 425, 502, 580, 655]),
    (293, [151, 235, 308, 382, 459, 536, 629]),
    (233, [114, 194, 268, 333, 407, 482, 591, 663]),
    (173, [143, 217, 285, 344, 402, 465, 526, 642]),
]
MODEL_CUTS = [
    (433, [123, 196, 267, 331, 402, 478, 543, 606, 675]),
    (371, [148, 215, 278, 354, 430, 498, 572, 648]),
    (308, [118, 188, 260, 327, 398, 475, 536, 607, 676]),
    (247, [147, 222, 304, 378, 443, 506, 572, 651]),
]


def target():
    rgb = read(PHOTO)
    return med(
        dict(
            endgrain=wood_patches(rgb, REFERENCE_CUTS),
            posts=rectangles(rgb, (39, 116, 32, 291), (695, 116, 26, 291)),
            snow=rectangles(rgb, (120, 90, 538, 20)),
            iron=rectangles(rgb, (317, 746, 141, 24), (1071, 746, 149, 24)),
            bark=rectangles(rgb, (338, 864, 71, 41), (1110, 864, 78, 41)),
        )
    )


def render(stem):
    entry = read(ROOT / (stem + "-entry.png"))
    side = read(ROOT / (stem + "-right.png"))
    return med(
        dict(
            endgrain=wood_patches(entry, MODEL_CUTS),
            posts=rectangles(entry, (58, 208, 23, 254), (719, 208, 23, 254)),
            snow=rectangles(entry, (133, 172, 534, 10)),
            iron=rectangles(side, (341, 350, 129, 22)),
            bark=rectangles(side, (375, 479, 76, 36)),
        )
    )


if __name__ == "__main__":
    data = {"reference": target()}
    for name in ("012", "012-medium", "012-high"):
        data[name] = render(name)
    print(data)
    (ROOT / "012.colors.json").write_text(json.dumps(data, indent=2) + "\n")
