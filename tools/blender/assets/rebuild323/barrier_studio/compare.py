"""Medians in corresponding broad faces, reflective films and foot wells."""

from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
sheet = Path("zig-out/environment-review/rebuild323/references/045-barrier.png")


def sample(p, ref=False):
    px = np.array(Image.open(p).convert("RGB"))
    centers = [149, 354, 554, 750] if ref else [128, 309, 491, 672]

    def get(parts, y0, y1, dx, hw):
        Y = (y0, y1) if ref else (round(435 - (358 - y0) * 0.857), round(435 - (358 - y1) * 0.857))
        s = 1 if ref else 0.88
        rows = [
            px[Y[0] : Y[1], round(c + s * (dx - hw)) : round(c + s * (dx + hw))].reshape((-1, 3))
            for c in centers[parts::2]
        ]
        return np.median(np.concatenate(rows), axis=0).astype(int)

    return {
        "red shell": get(0, 143, 166, 0, 48),
        "white shell": get(1, 143, 166, 0, 48),
        "red film": get(1, 184, 209, 0, 57),
        "white film": get(0, 184, 209, 0, 57),
        "red grip": get(0, 239, 252, 44, 22),
        "white grip": get(1, 239, 252, 44, 22),
        "red foot": get(0, 276, 298, 0, 63),
        "white foot": get(1, 276, 298, 0, 63),
        "pocket": get(0, 317, 335, 48, 15),
        "beacon": get(0, 99, 109, 0, 8),
    }


target = sample(sheet, True)
print("Sheet", {k: v.tolist() for k, v in target.items()})
for name in ("before/045", "studio/045", "studio/045-medium", "studio/045-high"):
    path = root / (name + "-entry.png")
    if path.exists():
        groups = sample(path)
        print(name, {k: v.tolist() for k, v in groups.items()})
        print(
            "Mean absolute error", round(float(np.mean([abs(v - target[k]) for k, v in groups.items()])), 2)
        )


def repeat_score(path):
    # Compare high-frequency weather marks after matching the width, light
    # gradient and module centers. Keep molded joins and cutouts outside.
    from PIL import ImageFilter

    im = Image.open(path).convert("L")
    a = np.asarray(im, dtype=float) - np.asarray(im.filter(ImageFilter.GaussianBlur(2.1)), dtype=float)

    def score(centers, y, span):
        c, d = centers
        p = a[y[0] : y[1], c - span : c + span].ravel()
        return max(
            np.corrcoef(p, a[y[0] : y[1], d - span + shift : d + span + shift].ravel())[0, 1]
            for shift in [-1, 0, 1]
        )

    return {
        label + color: round(float(score(centers, y, span)), 3)
        for label, y, span in [("mud", (398, 432), 15), ("shell", (365, 390), 70), ("film", (286, 313), 63)]
        for color, centers in [(" red", (129, 490)), (" white", (310, 671))]
    }


for stem in ("045", "045-medium", "045-high"):
    print(stem, "paired surface correlation", repeat_score(root / "studio" / (stem + "-entry.png")))
