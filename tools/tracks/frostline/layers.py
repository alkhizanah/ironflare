import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "near"))

import numpy as np
from PIL import Image

import textures

PACK = Path(os.environ.get("FROST_PACK", os.path.expanduser("~/ssd/frostline/pack")))
textures.out = HERE.parents[2] / "src/client/assets/tracks/frostline"
LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)


def rgb(name):
    return np.asarray(Image.open(PACK / name).convert("RGB"), np.float32) / 255


def grey_layer(src, keep_colour, contrast):
    a = rgb(src)
    mean = a.reshape(-1, 3).mean(0)
    lum = a @ LUM
    detail = (lum / lum.mean() - 1) * contrast + 1
    hue = a / np.maximum(lum[..., None], 1e-3) / (mean / max(mean @ LUM, 1e-3))
    out = 0.5 * detail[..., None] * (1 + (hue - 1) * keep_colour)

    return np.clip(out, 0, 1)


def tree_layer(src, target):
    im = Image.open(PACK / src).convert("RGBA")
    w, h = im.size
    view = im.crop((0, 0, w // 2, h)).resize((1024, 1024), Image.LANCZOS)
    a = np.asarray(view, np.float32) / 255
    m = a[..., 3] > 0.5
    scale = target / max((a[m][:, :3] @ LUM).mean(), 1e-3)
    rgb = a[..., :3] * scale
    lum = (rgb @ LUM)[..., None]
    rgb = lum + (rgb - lum) * 0.55
    a[..., :3] = np.clip(rgb * np.array([1.0, 0.9, 1.08]), 0, 1)

    return a


textures.out.mkdir(parents=True, exist_ok=True)
textures.write("g11", grey_layer("tex/snow_albedo.png", 0.6, 1.0))
textures.write("g6", grey_layer("tex/rock_albedo.png", 0.3, 0.9))
textures.write("g4", grey_layer("tex/gravel_albedo.png", 0.3, 0.8))
textures.write("a1", tree_layer("props/fir_a_albedo.png", 0.19), cover=True)
print("frostline layers", sorted(p.name for p in textures.out.glob("[gas]*")))
