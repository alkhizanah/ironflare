"""Check ten physical surface samples, keeping steep and flat lands separate."""

from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
sheet = Path("zig-out/environment-review/rebuild323/references/068-pilewall.png")


def sample(stem=None):
    ref = stem is None

    def load(tag):
        return np.asarray(Image.open(sheet if ref else root / (stem + "-" + tag + ".png")).convert("RGB"))

    frame = load("entry")

    def panel(im, x, y, w, h):
        return im[round(y - h) : round(y + h), round(x - w) : round(x + w)].reshape((-1, 3))

    def med(samples):
        return np.median(np.concatenate(samples), axis=0).astype(int)

    def avg(x, y, w, h):
        return med([panel(frame, a, b, w, h) for b in y for a in x])

    cols = [80 + 38.35 * k if ref else 125.35 + 45.76 * k for k in (0, 1, 4, 5, 6, 7, 10, 11)]
    gaps = [x + (19 if ref else 22.9) for x in cols]
    faces = [106, 224, 350] if ref else [102, 240, 409]
    beams = [146, 285, 420] if ref else [144, 323, 501]
    empty = [86, 186, 281, 349, 465] if ref else [141, 230, 301, 427, 491]
    result = {
        "crown": avg(cols, faces, 5, 18),
        "return": avg(gaps, faces, 4, 18),
        "earth": avg(cols, [484 if ref else 571], 5, 17),
        "channel soil": avg(gaps, [484 if ref else 571], 4, 17),
        "beam web": avg(empty, beams, 11, 5),
        "upright": avg([148, 415] if ref else [216, 513], [226 if ref else 233], 7, 43),
        "top edge": avg([136, 198, 269, 418] if ref else [161, 243, 358, 569], [49 if ref else 40], 18, 2),
        "bolt plate": avg([114, 250, 379, 514] if ref else [162, 355, 549, 660], beams, 9, 8),
    }
    back = load("back")
    result["reverse"] = med(
        [
            panel(back, 941 if ref else 400, y, 222 if ref else 266, 75)
            for y in ([169, 325] if ref else [177, 352])
        ]
    )
    result["reverse foot"] = med(
        [panel(back, 941 if ref else 400, 482 if ref else 571, 222 if ref else 266, 18)]
    )
    return result


target = sample()
print("Sheet", {k: v.tolist() for k, v in target.items()})
for stem in ["before/068", "studio/068", "studio/068-medium", "studio/068-high"]:
    if (root / (stem + "-back.png")).exists():
        colors = sample(stem)
        print(stem, {k: v.tolist() for k, v in colors.items()})
        print(
            "Mean absolute difference",
            round(float(np.mean([abs(v - target[k]) for k, v in colors.items()])), 2),
        )
