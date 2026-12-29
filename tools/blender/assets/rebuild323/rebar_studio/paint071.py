"""Alternating embossed ribs, scale spalls, weather-split dunnage and zinc strapping."""

import numpy as np
from pathlib import Path
from PIL import Image
from charts import SIZE, CHART

atlas = Image.new("RGB", (SIZE, SIZE))
rng = np.random.default_rng(71)


def noise(w, h):
    return np.array(
        Image.fromarray(rng.standard_normal((h, w)).astype("f")).resize((W, H), Image.Resampling.BICUBIC)
    )


def blur(t):
    return np.exp(-t * t)


for tag, (x, y, W, H) in CHART.items():
    u, v = np.meshgrid(
        np.linspace(-4 / (W - 8), 1 + 4 / (W - 8), W), np.linspace(1 + 4 / (H - 8), -4 / (H - 8), H)
    )
    grit = noise(W, H)
    flake = noise(W // 3, H // 3)
    patch = noise(W // 12, H // 8)
    d = np.minimum.reduce([u, v, 1 - u, 1 - v])
    field = grit * 11 + flake * 9 + patch * 8
    if tag in ("mill", "stock", "rod", "stirrup"):
        # Twin runs of diagonal ribs, reversed on the opposite half cylinder.
        base = {"mill": (91, 63, 48), "rod": (89, 57, 40), "stock": (83, 59, 47), "stirrup": (102, 71, 50)}[
            tag
        ]
        freq = {"mill": 57, "rod": 53, "stock": 40, "stirrup": 26}[tag]
        phase = (freq * u + 0.045 * patch + np.abs((2 * v) % 1 - 0.5) * 2.68) % 1
        rib = blur((phase - 0.39) / 0.16)
        streak = blur((phase - 0.30) / 0.083)
        field += 32 * rib + 15 * streak - 25 * blur((phase - 0.61) / 0.13) + noise(W // 9, 8) * 4
        field += np.clip((flake + grit * 0.43 - 1.10) * 17, 0, 26)
        if tag == "stirrup":
            for a in (0.047, 0.50, 0.953):
                field -= 37 * blur((u - a) / 0.019) + 19 * blur((u - a - 0.027) / 0.01)
        if tag == "stock":
            field -= 12 * blur((u - 0.28) / 0.018) + 14 * blur((u - 0.716) / 0.019)
    elif tag == "wire":
        base = (51, 43, 39)
        field *= 0.5
    elif tag == "turn":
        base = (81, 56, 42)
        field -= 26 * blur((u - 0.5) / 0.12)
    elif tag == "plug":
        base = (124, 100, 82)
        field = 16 * grit + 8 * flake + 8 * patch - 53 * blur((np.hypot(u - 0.5, v - 0.5) - 0.476) / 0.055)
    elif tag == "strap":
        base = (139, 136, 132)
        field = (
            5 * grit
            + 5 * flake
            + 6 * noise(55, 5)
            + 6 * noise(3, 25)
            - 20 * blur(np.minimum(v, 1 - v) / 0.08)
        )
    else:
        base = (112, 83, 62)
        if tag == "end":
            r = np.hypot(0.88 * u + 0.37, v - 0.065) + 0.008 * patch
            field += (
                12 * np.sin(135 * r)
                - 29 * blur(d / 0.065)
                - 68 * blur((u - 0.533 - 0.011 * patch - 0.046 * v) / 0.015)
            )
        else:
            field += 11 * noise(6, 52) + 5 * np.cos(129 * v + 3 * noise(5, 8))
            for a in (0, 1):
                for b in (0.31, 0.58, 0.675):
                    field -= 47 * blur((u - a) / 0.15) * blur((v - b + 0.012 * patch) / 0.01)
            field -= 16 * blur(np.minimum(v, 1 - v) / 0.036)
            field -= 14 * blur((u - 0.29) / 0.14)
    atlas.paste(Image.fromarray(np.clip(base + field[:, :, None], 0, 255).astype("uint8")), (x, SIZE - y - H))
folder = Path.home() / "ssd/tmp/rebar_studio"
folder.mkdir(parents=True, exist_ok=True)
atlas.save(folder / "071.jpg", quality=94, subsampling=0)
