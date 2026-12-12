import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
d = Path(sys.argv[1])
meta = json.loads((d / "tiles.json").read_text())
t = meta["tile"]
out = np.zeros((meta["nz"] * t, meta["nx"] * t, 4), np.uint8)

for tz in range(meta["nz"]):
    for tx in range(meta["nx"]):
        out[tz * t:(tz + 1) * t, tx * t:(tx + 1) * t] = np.asarray(Image.open(d / f"tile_{tz}_{tx}.png").convert("RGBA"))

np.save(d.parent / "ortho.npy", out)
Image.fromarray(out).resize((out.shape[1] // 8, out.shape[0] // 8), Image.LANCZOS).save(d.parent / "ortho_small.png")
