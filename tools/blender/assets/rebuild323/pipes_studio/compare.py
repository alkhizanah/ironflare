"""Median RGB in ten paired patches of socket, bore, barrel and timber."""

from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
sheet = Path("zig-out/environment-review/rebuild323/references/069-pipes.png")


def sample(stem=None):
    ref = stem is None

    def view(tag):
        return np.asarray(Image.open(sheet if ref else root / (stem + "-" + tag + ".png")).convert("RGB"))

    def mid(frame, X, Y, w, h):
        return np.median(
            np.concatenate([frame[y - h : y + h, x - w : x + w].reshape((-1, 3)) for x in X for y in Y]),
            axis=0,
        ).astype(int)

    front = view("entry")
    back = view("back")
    cx = [171, 385, 600] if ref else [178, 400, 622]
    rear = [941, 1155, 1373] if ref else cx
    samples = {
        "spigot": mid(front, cx, [227] if ref else [351], 15, 4),
        "socket": mid(back, rear, [227] if ref else [341], 16, 3),
        "inner lip": mid(front, cx, [413] if ref else [519], 17, 3),
        "bore": mid(front, cx, [382] if ref else [472], 21, 8),
        "sleeper": mid(front, [370] if ref else [400], [458] if ref else [550], 210, 8),
        "chocks": mid(front, [71, 700] if ref else [81, 719], [426] if ref else [512], 10, 7),
    }
    for tag, cx in [("left", 380), ("right", 1148)]:
        face = view(tag)
        samples[tag + " barrel"] = mid(face, [cx] if ref else [400], [605] if ref else [204], 132, 37)
        samples[tag + " base"] = mid(face, [cx] if ref else [400], [794] if ref else [411], 139, 42)
    return samples


target = sample()
print("Sheet", {k: v.tolist() for k, v in target.items()})
for stem in ["before/069", "studio/069", "studio/069-medium", "studio/069-high"]:
    if (root / (stem + "-right.png")).exists():
        colors = sample(stem)
        print(stem, {k: v.tolist() for k, v in colors.items()})
        print(
            "Mean absolute difference",
            round(float(np.mean([abs(v - target[k]) for k, v in colors.items()])), 2),
        )
