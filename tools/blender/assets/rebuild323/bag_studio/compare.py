"""Display sRGB of corresponding cloth, tape, hem and fill in frontal elevation."""

from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
target = Path("zig-out/environment-review/rebuild323/references/044-bag.png")


def sample(path, reference=False):
    data = np.array(Image.open(path).convert("RGB"), float)
    rects = (
        [
            (201, 295, 437, 455),
            (219, 479, 389, 539),
            (250, 232, 373, 283),
            (112, 24, 183, 126),
            (258, 148, 366, 168),
        ]
        if reference
        else [
            (289, 360, 511, 499),
            (316, 510, 478, 568),
            (337, 291, 461, 347),
            (193, 45, 300, 152),
            (360, 211, 445, 230),
        ]
    )
    out = {}
    for name, (a, b, c, d) in zip(("canvas", "foot", "stripe", "tape", "sand"), rects):
        q = data[b:d, a:c].reshape(-1, 3)
        if name == "stripe":
            q = q[q[:, 1] <= np.quantile(q[:, 1], 0.38)]
        if name == "tape":
            q = q[q[:, 1] < 138]
        if name == "sand":
            q = q[(q[:, 0] - q[:, 2]) > 27]
        if not len(q):
            continue
        out[name] = np.median(q, axis=0).astype(int)
    return out


ref = sample(target, True)
print("Reference", {k: v.tolist() for k, v in ref.items()})
for name in ("before/044", "studio/044", "studio/044-medium", "studio/044-high"):
    p = root / (name + "-entry.png")
    if p.exists():
        test = sample(p)
        print(name, {k: v.tolist() for k, v in test.items()})
        print("Mean absolute error", round(float(np.abs([v - ref[k] for k, v in test.items()]).mean()), 2))
