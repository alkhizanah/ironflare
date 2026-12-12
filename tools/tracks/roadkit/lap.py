import math
import sys
from pathlib import Path

import numpy as np

import path

SCALE = 1.12
BASE = [
    (-430.0, -330.0, 150.0),
    (170.0, -350.0, 230.0),
    (470.0, -170.0, 140.0),
    (380.0, 60.0, 190.0),
    (560.0, 250.0, 90.0),
    (420.0, 380.0, 170.0),
    (-60.0, 330.0, 32.0),
    (90.0, 140.0, 110.0),
    (-150.0, 60.0, 200.0),
    (-540.0, 230.0, 130.0),
    (-600.0, -100.0, 160.0),
]
CORNERS = [(x * SCALE, z * SCALE, r * SCALE) for x, z, r in BASE]
SPACING = 2.0
START_ALONG = 120.0


def centre():
    pts, kinds = path.centreline(CORNERS)
    pts, kinds, spacing = path.resample_closed(pts, kinds, SPACING)

    return pts, kinds, spacing


if __name__ == "__main__":
    f = path.fillets(CORNERS)

    for i, c in enumerate(f):
        nxt = f[(i + 1) % len(f)]
        print(i, "turn", round(math.degrees(c["turn"]), 1), "R", c["radius"], "straight after", round(float((nxt["a"] - c["b"]) @ c["d1"]), 1))

    p, k, sp = centre()
    print("length", round(len(p) * sp), "x", p[:, 0].min(), p[:, 0].max(), "z", p[:, 1].min(), p[:, 1].max())

    if len(sys.argv) > 1:
        from PIL import Image, ImageDraw

        im = Image.new("RGB", (1400, 1000), (30, 30, 30))
        d = ImageDraw.Draw(im)
        q = [(700 + x, 500 - z) for x, z in p]
        d.line(q + q[:1], fill=(220, 220, 220), width=16)
        d.ellipse([q[0][0] - 8, q[0][1] - 8, q[0][0] + 8, q[0][1] + 8], fill=(255, 0, 0))

        for i, c in enumerate(CORNERS):
            d.text((700 + c[0], 500 - c[1]), str(i), fill=(255, 255, 0))

        im.save(sys.argv[1])
