"""Embedded material charts for the construction gravel."""

from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw

DEST = Path(os.environ["TMPDIR"]) / "gravel_asset"
DEST.mkdir(exist_ok=True)
rng = np.random.default_rng(297042)


def grid(w, h):
    global U, V, W, H
    W, H = w, h
    V, U = np.mgrid[:h, :w].astype("f")
    V = 1 - (V + 0.5) / h
    U = (U + 0.5) / w


def noise(w, h):
    g = rng.standard_normal((h, w)).astype("f")
    return np.asarray(
        Image.fromarray(np.pad(g, 2, mode="wrap")).transform(
            (W, H), Image.Transform.AFFINE, (w / W, 0, 2, 0, h / H, 2), Image.Resampling.BICUBIC
        )
    )


def fbm(w, h, n=5):
    return sum(noise(w * 2**i, h * 2**i) * 0.67**i for i in range(n))


def paint(c, t):
    return np.asarray(c, dtype="f") + t[..., None]


def mix(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[..., None]


def image(rgb):
    return Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))


def write(name, im):
    im.save(DEST / (name + ".jpg"), quality=95, subsampling=0)


def sat(v):
    return np.clip(v, 0, 1)


def mineral(c):
    grid(256, 256)
    matrix = fbm(11, 13)
    grit = fbm(53, 58, 4)
    powder = noise(W, H)
    strata = fbm(3, 44, 3)
    seam = abs(fbm(5, 4, 3) + 0.046 * grit + 0.06 * powder)
    mica = sat((grit + 0.59 * matrix + 0.4 * powder - 1.61) * 2.8)
    vein = np.exp(-seam * 31)
    ink = 7 * matrix + 9 * grit + 17 * powder + 5 * strata + 42 * mica + 31 * vein
    rgb = paint(c, ink)
    # The lower strip is a separate fracture face. A pale upper arris
    # gives way to brown dust at the buried base.
    t = V * 2.72
    rgb += np.where(V < 0.392, -58 * np.exp(-t * 1.16) + 68 * np.exp(-abs(t - 0.938) * 18), 0)[
        ..., None
    ]
    rgb += np.exp(-abs(np.hypot(U - 0.5, (V - 0.68) * 1.61) - 0.393) * 40)[..., None] * 21
    return image(rgb)


def fines(k):
    grid(256, 256)
    grit = fbm(56, 56, 3)
    n = fbm(7, 8)
    grain = noise(W, H)
    r = np.hypot((U - 0.5) * 2, (V - 0.5) * 2)
    dust = sat((0.417 - r + 0.070 * n + 0.052 * grit + 0.092 * grain) * 14)
    rgb = paint([103, 85, 67], 17 * grit + 7 * n + 29 * grain)
    rgb += np.exp(-abs(r - 0.46) * 14)[..., None] * 31
    rgba = image(rgb).convert("RGBA")
    rgba.putalpha(Image.fromarray((dust * 255).astype("uint8")))
    p = ImageDraw.Draw(rgba)
    # Broken chips fall off rapidly into pin grains at each patch margin.
    for j in range(567):
        a = rng.uniform(0, 6.2832)
        d = rng.uniform(0.09, 0.95)
        x, y = 128 + 124 * np.cos(a) * d, 128 + 124 * np.sin(a) * d
        size = 0.44 + 5.0 * rng.uniform() ** 6 * (1.16 - d)
        coords = [
            (
                x + np.cos(a + t) * size * rng.uniform(0.6, 1.7),
                y + np.sin(a + t) * size * rng.uniform(0.53, 1.27),
            )
            for t in [0, 1.4, 2.6, 4.6]
        ]
        value = int(rng.uniform(54, 170))
        p.polygon([(a + 0.6, b + 1.1) for a, b in coords], (47, 30, 16))
        p.polygon(coords, (value + 12, value, value - 16))
        if size > 2:
            p.line(coords[:2], (197, 182, 161), width=1)
    return rgba


palette = [
    (124, 109, 91),
    (99, 94, 88),
    (101, 96, 91),
    (162, 150, 135),
    (90, 77, 64),
    (122, 115, 107),
    (76, 70, 63),
    (109, 92, 76),
]
atlas = Image.new("RGB", (1024, 512))
for k, c in enumerate(palette):
    atlas.paste(mineral(c), (k % 4 * 256, (1 - k // 4) * 256))
write("Spalls", atlas)
atlas = Image.new("RGBA", (512, 512))
for k in range(4):
    atlas.paste(fines(k), (k % 2 * 256, k // 2 * 256))
atlas.save(DEST / "Fines.png")
