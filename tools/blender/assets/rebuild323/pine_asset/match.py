"""Color and projected cover in corresponding height bands in entry elevation."""

from pathlib import Path

import numpy as np
from PIL import Image


def sample(path, ref=False):
    data = np.array(Image.open(path).convert("RGB")).astype("f")
    if ref:
        data = data[23:671, 72:525]
        axis = 217
    else:
        data = data[45:595, 192:578]
        axis = 198
    y, x = np.mgrid[: len(data), : data.shape[1]]
    r, g, b = data.transpose(2, 0, 1)
    shade = (g < 168) & (r < 169)
    needle = (g >= r - 4) & (g > b + 7) & (g < 152) & (r > 12)
    wood = (r > g + 6) & (r > b + 10) & (r < 132) & (abs(x - axis) < 13) & (y > 0.72 * len(y))
    # Only sample white caps within the canopy, excluding the sweep using
    # adjacency to dark needles and pale-blue highlights.
    near = np.zeros_like(shade)
    for rad in range(-9, 10):
        near |= np.roll(shade, rad, axis=0)
    frost = (b > 172) & (b > r + 9) & (g > 149) & near
    print(path.name)
    print(f"Dark area, bottom third {100 * shade[2 * len(y) // 3 :].mean():.2f}%")
    for name, lo, hi in (("leader", 0, 0.20), ("middle", 0.20, 0.55), ("lower", 0.55, 0.94)):
        band = (y >= lo * len(y)) & (y < hi * len(y))
        cols = data[band & needle]
        snow = data[band & frost]
        print(
            name,
            f"fill {100 * shade[band].mean():.2f}% snow {100 * frost[band].mean():.2f}%",
            "green",
            np.rint(cols.mean(0)).astype(int) if len(cols) else "-",
            "snow",
            np.rint(snow.mean(0)).astype(int) if len(snow) else "-",
        )
    if wood.any():
        print("wood", np.rint(data[wood].mean(0)).astype(int))


if __name__ == "__main__":
    sample(Path("zig-out/environment-review/rebuild323/references/027-pine.png"), True)
    root = Path.home() / "ssd/ironflare/rebuild323"
    for stem in ("before/027", "asset/027", "asset/027-medium", "asset/027-high"):
        f = root / (stem + "-entry.png")
        if f.exists():
            sample(f)


def patch_means():
    # Sample snowy bough interiors. A color cutoff alone misses the bright
    # white patches that have less blue in the light of the shared rig.
    ref = Path("zig-out/environment-review/rebuild323/references/027-pine.png")
    root = Path.home() / "ssd/ironflare/rebuild323/asset"
    targets = [(ref, [(285, 258, 319, 289), (306, 359, 348, 396), (306, 453, 387, 495)])]
    for stem in ("027", "027-medium", "027-high"):
        targets.append(
            (root / f"{stem}-entry.png", [(372, 294, 401, 318), (386, 351, 435, 378), (360, 415, 406, 450)])
        )
    for path, boxes in targets:
        if not path.exists():
            continue
        image = Image.open(path).convert("RGB")
        print(path.name, "central crown snow from upper to lower boughs")
        for box in boxes:
            colors = np.asarray(image.crop(box)).reshape(-1, 3).astype("f")
            sample = colors[colors.min(axis=1) > 152]
            if len(sample):
                print(box, len(sample), np.rint(sample.mean(axis=0)).astype(int))


if __name__ == "__main__":
    patch_means()
