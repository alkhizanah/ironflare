"""Warp and weft, ground dirt, double-stitched turned hems, tuck shadows and tension folds."""

from pathlib import Path
from charts import SIZE, CHART, TONES
import numpy as np
from PIL import Image

rng = np.random.default_rng(730)
page = Image.new("RGB", (SIZE, SIZE))


def noise(a, b):
    return np.asarray(
        Image.fromarray(rng.standard_normal((b, a)).astype("f")).resize((W, H), Image.Resampling.BICUBIC)
    )


def fade(x):
    return np.exp(-x * x)


for tag, (x, y, W, H) in CHART.items():
    i = int(tag[3:] if tag.startswith("top") else tag[4:])
    top = tag.startswith("top")
    u, v = np.meshgrid(
        np.linspace(-4 / (W - 8), 1 + 4 / (W - 8), W), np.linspace(1 + 4 / (H - 8), -4 / (H - 8), H)
    )
    d = np.minimum(u, 1 - u)
    du = np.minimum(v, 1 - v)
    warp = noise(7, 8)
    dust = noise(19, 13)
    tex = noise(W, H)
    dye = noise(5, 4)
    s = 3.4 * dye + 4.9 * dust + 7.8 * tex + 4 * noise(92, 60)
    # Two yarn directions bow subtly at the crowded ends.
    s += 6 * np.sin(618 * u + 2 * warp) * np.cos(277 * v + 1.3 * dye)
    s -= 18 * fade(d / 0.075) + 8 * fade(du / 0.069)
    if not top:
        s -= 14 * fade(v / 0.19)
        if i < 4:
            s -= np.clip(0.49 - v + 0.111 * dye + 0.037 * warp, 0, 0.65) * 55
            s += (9 * noise(55, 39) + 11 * tex) * np.clip(1.45 - 1.54 * v, 0, 1)
    # The creases radiate out of the gathered corners and flatten at mid-panel.
    for edge in (u, 1 - u):
        center = rng.uniform(0.32, 0.67)
        origin = edge + 0.012 * warp + 0.003 * dust
        for side in (-1, 1):
            for j in range(3):
                intensity = rng.uniform(0.65, 1.1)
                reach = rng.uniform(0.063, 0.204)
                k = rng.uniform(1.03, 3.86)
                line = center + side * (k * origin + 0.038 * j) + 0.019 * warp
                t = (v - line) / (0.033 + np.maximum(0, origin) * 0.14)
                s += fade(origin / reach) * intensity * (-56 * fade(t) + 34 * fade(t + side * 1.17))
        s += fade((v - center) / 0.19) * (
            -52 * fade((origin - 0.019) / 0.016) + 29 * fade((origin - 0.042) / 0.009)
        )
    for j in range(6):
        a = rng.uniform(0.1, 0.95)
        b = rng.uniform(0.1, 0.96)
        line = u - a + 0.015 * warp + (v - b) * rng.uniform(-0.49, 0.42)
        s += fade((v - b) / 0.31) * (-19 * fade(line / 0.018) + 14 * fade((line + 0.014) / 0.016))
    # Follow a wavy doubled fold with a dull thread and a line of needle holes.
    if (not top and i % 4 != 2) or (top and i % 3 != 1):
        if top:
            line = (
                v - (0.15 if i % 2 else 0.86) - (0.042 + 0.135 * (i % 4)) * ((u - 0.5) * 0.65) - 0.018 * warp
            )
        else:
            line = (
                v
                - (0.36 + 0.059 * (i % 4))
                - 0.035 * np.sin(7 * u + i)
                - 0.012 * warp
                + (u - 0.5) * (0.29 * np.cos(i * 5.78))
            )
        stitch = (np.sin(2 * np.pi * 36 * u + 0.45 * dye) > 0.28).astype("f")
        gather = np.clip((d - 0.07) / 0.094, 0, 1)
        s += gather * (-55 * fade(line / 0.018) + 29 * fade((line - 0.022) / 0.024) - 16 * fade((line - 0.056) / 0.012))
        s += gather * stitch * (23 * fade((line - 0.026) / 0.011) - 29 * fade((line - 0.005) / 0.009))
    if top:
        s -= 4
    rgb = TONES[i] + s[:, :, None]
    page.paste(Image.fromarray(np.clip(rgb, 0, 255).astype("uint8")), (x, SIZE - y - H))
folder = Path.home() / "ssd/tmp/sandbags_studio"
folder.mkdir(parents=True, exist_ok=True)
page.save(folder / "073.jpg", quality=92, subsampling=0)
