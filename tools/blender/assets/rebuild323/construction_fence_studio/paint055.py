"""Zinc spangle and vulcanised crumb texture with rubbed edges and two amber strips."""

from pathlib import Path
import numpy as np
from PIL import Image
from charts import *

rng = np.random.default_rng(1055)
page = Image.new("RGB", (SIZE, SIZE))


def texture(w, h, nearest=False):
    filt = Image.Resampling.NEAREST if nearest else Image.Resampling.BICUBIC
    return np.array(Image.fromarray(rng.standard_normal((h, w)).astype("f")).resize((W, H), filt))


def blur(x, r):
    return np.exp(-((x / r) ** 2))


for tag, (x, y, W, H) in CHART.items():
    u, v = np.meshgrid(
        np.linspace(-4 / (W - 8), 1 + 4 / (W - 8), W), np.linspace(1 + 4 / (H - 8), -4 / (H - 8), H)
    )
    du, dv = np.minimum(u, 1 - u), np.minimum(v, 1 - v)
    grit = texture(W, H)
    spangle = texture(W // 3, H // 3, True)
    stain = texture(W // 8, H // 12)
    noise = texture(W // 2, H // 2)
    rgb = (137, 142, 145)
    field = 9 * grit + 8 * spangle + 7 * noise + 7 * stain + 4 * texture(W // 8, H // 3)
    if tag.startswith(("column", "rail")):
        field += -36 * blur(du, 0.035) + 22 * blur(du - 0.062, 0.028) - 30 * blur(dv, 0.009)
        if tag.startswith("column"):
            field += 5
            field += -51 * blur(v - 0.977, 0.0028) + 17 * blur(v - 0.985, 0.004)
            field -= np.maximum(0, 1 - v / 0.108) * np.maximum(0, 26 + stain * 15)
        else:
            field -= 11 * blur(dv, 0.028)
            if tag == "rail2":
                field += 9
        field -= 48 * ((grit + 0.95 * spangle > 2.8) & (du < 0.22))
    elif tag in ("foot", "crown", "edge"):
        rgb = (53, 49, 45) if tag != "crown" else (55, 51, 48)
        field = 11 * grit + 6 * spangle + 6 * noise + 4 * stain
        field += 7 * blur(dv - 0.044, 0.021) - 8 * blur(du, 0.024)
        if tag == "foot":
            field += 17 * blur(v - 0.95, 0.021) - 11 * blur(v - 0.86, 0.017) + 11 * blur(v, 0.10)
            for s in (-1, 1):
                field -= 16 * blur(abs(u - 0.50) - s * 0.28, 0.066) * blur(v - 0.43, 0.11)
    elif tag == "strip":
        rgb = (137, 83, 16)
        field = (
            8 * grit
            + 6 * np.sin(77 * u) * np.cos(22 * v)
            - 33 * blur(np.minimum(du, dv), 0.064)
            + 14 * blur(v - 0.84, 0.07)
        )
    elif tag == "wire":
        rgb = (99, 105, 107)
        field *= 0.28
    elif tag in ("socket", "plate"):
        field += -38 * blur(np.minimum(du, dv), 0.054) + 23 * blur(dv - 0.091, 0.032)
        if tag == "plate":
            rgb = (168, 174, 175)
            for c in (0.224, 0.776):
                r = np.hypot((u - c) * 2, v - 0.5)
                field -= 55 * blur(r, 0.288)
        else:
            field -= 24 * blur(v - 0.84, 0.054)
    elif tag == "bolt":
        rgb = (115, 116, 109)
        r = np.hypot(u - 0.5, v - 0.5)
        field += 27 * blur(r - 0.30, 0.071) - 17 * blur(r, 0.23)
    elif tag == "collar":
        rgb = (74, 76, 73)
    else:
        rgb = (152, 155, 157)
        field -= 31 * blur(np.minimum(du, dv), 0.064)
    color = np.clip(rgb + field[:, :, None], 0, 255).astype("uint8")
    page.paste(Image.fromarray(color), (x, SIZE - y - H))
path = Path.home() / "ssd/tmp/construction_fence_studio"
path.mkdir(parents=True, exist_ok=True)
page.save(path / "055.jpg", quality=93, subsampling=0)
