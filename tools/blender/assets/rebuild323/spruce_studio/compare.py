"""Display-space stem, foliage and snow comparison across the two elevations.

The old crown and reference have different intervals between branches. Register
samples by height from the root and use a colour mask within each stratum.
"""

from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
sheet = Path("zig-out/environment-review/rebuild323/references/036-spruce.png")


def measure(image, bounds, x):
    a = np.asarray(image.crop(bounds).convert("RGB"), float)
    h, w = a.shape[:2]
    y, u = np.mgrid[:h, :w]
    z = 1 - y / h
    du = (u - x) / h
    r, g, b = a.transpose(2, 0, 1)
    green = (g > r - 0.8) & (g > b - 0.6) & (g < 152)
    collar = (abs(du) < 0.014) & (z < 0.036) & (z > 0.006) & (r < 122)
    # Isolate bright frost on the upper surfaces, leaving out the backdrop.
    white = (b > r + 6) & (g > 139) & (b > g + 1.5) & (g < 213) & (abs(du) < 0.19) & (z > 0.12) & (z < 0.65)
    masks = {
        "canopy": green & (z > 0.64),
        "middle": green & (z > 0.38) & (z < 0.64),
        "skirts": green & (z < 0.38),
        "snow": white,
        "trunk": collar,
    }
    out = {}
    for name, mask in masks.items():
        out[name] = [np.median(a[mask], axis=0) if mask.any() else np.zeros(3), mask.sum() / h**2]
    return out


ref = Image.open(sheet)
target = [measure(ref, (0, 26, 512, 727), 275), measure(ref, (512, 26, 1024, 727), 236)]
for file in (root / "before/036", root / "studio/036", root / "studio/036-medium", root / "studio/036-high"):
    if not Path(f"{file}-entry.png").exists():
        continue
    observed = [
        measure(Image.open(f"{file}-{view}.png"), (0, 50, 800, 592), x)
        for view, x in (("entry", 406), ("back", 394))
    ]
    print(file)
    errors = []
    for name in target[0]:
        samples = []
        for pair in (target, observed):
            rgb = np.mean([e[name][0] for e in pair], axis=0).round().astype(int)
            area = round(100 * np.mean([e[name][1] for e in pair]), 3)
            samples.append((rgb.tolist(), area))
        print(name, samples)
        errors.extend(abs(np.subtract(samples[0][0], samples[1][0])))
    print("Mean absolute error", round(float(np.mean(errors)), 2))
