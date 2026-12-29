"""Paint narrow rails lengthwise and weather their end connections independently."""

from charts import *
from pathlib import Path
from PIL import Image
import numpy as np

rng = np.random.default_rng(53)
atlas = Image.new("RGB", (SIZE, SIZE))
for tag, base in PAINT.items():
    x, y, w, h = CHART[tag]
    u, v = np.meshgrid(np.linspace(0, 1, w), np.linspace(1, 0, h))

    def noise(a, b):
        return np.array(
            Image.fromarray(rng.standard_normal((b, a)).astype("f")).resize((w, h), Image.Resampling.BICUBIC)
        )

    f = noise(30, 20)
    d = np.minimum.reduce((u, v, 1 - u, 1 - v))
    edge = np.exp(-(((d - 0.032) / 0.028) ** 2))
    spot = noise(70, 70)
    wear = spot + noise(15, 20) * 0.7
    shade = 4 * f + 2 * spot + 5 * noise(6, 7)
    if tag in ("pad", "weight"):
        shade += (
            10 * spot
            + 7 * noise(46, 6)
            - 27 * (spot > 2.1)
            - 23 * edge
            + 14 * np.exp(-(((d - 0.056) / 0.023) ** 2))
        )
    elif tag == "window":
        shade += 19 * v - 12 + 13 * ((u + 0.62 * v) > 0.85) - 48 * edge
    elif tag == "grille":
        shade += 33 * np.sin(v * 67) - 16 * edge
    elif tag == "node":
        for a in (0.23, 0.77):
            for b in (0.26, 0.74):
                r = ((u - a) ** 2 + (v - b) ** 2) ** 0.5
                shade += -91 * (r < 0.103) + 37 * (r < 0.064) + 12 * (r < 0.032)
        shade -= 24 * edge
    else:
        shade += -21 * edge - 11 * np.exp(-np.minimum(v, 1 - v) * 7) + 6 * noise(20, 3)
        shade -= 68 * ((wear > 2.3) & (d < 0.168)) + 42 * (wear > 2.9)
    rgb = base + shade[:, :, None]
    atlas.paste(Image.fromarray(np.clip(rgb, 0, 255).astype("uint8")), (x, SIZE - y - h))
folder = Path.home() / "ssd/tmp/crane_studio"
folder.mkdir(parents=True, exist_ok=True)
atlas.save(folder / "053.jpg", quality=93, subsampling=0)
