"""Measure median sRGB patches of the same materials, in the frontal elevation."""

from pathlib import Path
import json
import numpy as np
from PIL import Image

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
REF = Path("zig-out/environment-review/rebuild323/references/015-finger.png")


def inventory(path, boxes):
    rgb = np.asarray(Image.open(path).convert("RGB"))
    result = {}
    for name, box in boxes.items():
        pts = np.concatenate([rgb[y : y + h, x : x + w].reshape(-1, 3) for x, y, w, h in box])
        result[name] = np.rint(np.median(pts, axis=0)).astype(int).tolist()
    return result


reference = inventory(
    REF,
    dict(
        larch=[(300, 362, 37, 140), (302, 111, 33, 80)],
        paint=[(198, 68, 74, 24), (366, 147, 80, 24), (187, 217, 80, 19), (365, 273, 74, 21)],
        iron=[(295, 78, 25, 9), (316, 154, 27, 9), (294, 217, 25, 10), (316, 277, 27, 9)],
        enamel=[(297, 331, 43, 20)],
        powder=[(254, 545, 112, 30)],
    ),
)
data = {"reference": reference}
for name in ("015", "015-medium", "015-high"):
    data[name] = inventory(
        OUT / (name + "-entry.png"),
        dict(
            larch=[(385, 393, 30, 141), (385, 127, 27, 35)],
            paint=[(254, 96, 85, 23), (458, 157, 75, 24), (293, 233, 67, 21), (448, 287, 56, 20)],
            iron=[(366, 105, 25, 8), (400, 165, 23, 8), (388, 241, 13, 8), (400, 297, 20, 8)],
            enamel=[(383, 361, 34, 20)],
            powder=[(355, 566, 92, 28)],
        ),
    )
print(data)
(OUT / "015.colors.json").write_text(json.dumps(data, indent=2) + "\n")
