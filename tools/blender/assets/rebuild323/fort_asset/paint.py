"""Packed and windblown snow albedos for #018, all procedural. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-fort018-asset"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(90919)


def space(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    x = (x + 0.5) / w
    y = 1 - (y + 0.5) / h


def noise(u, v=None):
    v = v or max(1, round(u * H / W))
    arr = np.pad(rng.standard_normal((v, u)).astype("f"), 2, mode="wrap")
    image = Image.fromarray(arr).transform(
        (W, H), Image.Transform.AFFINE, (u / W, 0, 2, 0, v / H, 2), Image.Resampling.BICUBIC
    )
    return np.asarray(image)


def fbm(n, count):
    return sum(noise(n * 2**i) * 0.68**i for i in range(count))


def sat(f):
    return np.clip(f, 0, 1)


def rgb(col, v):
    return np.array(col, dtype="f") + v[..., None]


def mix(a, b, m):
    return a + (b - a) * sat(m)[..., None]


def save(name, c):
    Image.fromarray(np.clip(c, 0, 255).astype("uint8")).save(
        OUT / (name + ".jpg"), quality=96, subsampling=0
    )


def relief():
    # Packed crystals catch light at several sizes. Leave sparse scoops and
    # fracture lips from hand tools in the underlying harder snow.
    powder = fbm(29, 5)
    granules = noise(155) + noise(282) * 0.73 + noise(510) * 0.56
    pores = fbm(95, 4)
    ridges = noise(76, 16) + noise(154, 38) * 0.63
    wave = fbm(9, 5)
    grit = noise(W, H)
    h = powder * 0.7 + granules * 0.29 + sat(ridges - 0.5) * 0.64 + wave * 0.6
    dx = np.roll(h, 3, 1) - np.roll(h, -3, 1)
    dy = np.roll(h, 3, 0) - np.roll(h, -3, 0)
    return 4 * wave + powder * 5 + granules * 4 + grit * 7 - 8 * (dx + dy) - sat(-pores - 1.4) * 36


def brick(name, base):
    space(896, 416)
    inside = name.startswith("inner")
    value = relief() * (0.63 if inside else 0.85)
    noise1 = fbm(24, 6)
    noise2 = fbm(12, 6)
    crumbs = fbm(86, 4)
    # Slightly irregular edge run at the lateral and horizontal contacts.
    u = 0.5 - abs(x - 0.5)
    v = 0.5 - abs(y - 0.5)
    # Broad rounding at a compressed corner fades into the contact snow.
    radius = 0.24
    dx, dy = radius - u * 2.27, radius - v
    edge = radius - np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - np.minimum(np.maximum(dx, dy), 0)
    dist = edge + 0.014 * noise1 + 0.012 * noise2 + 0.006 * crumbs
    ice = rgb(base, value)
    grout = sat((0.043 - dist) * 24) * (0.78 if inside else 1)
    ice -= grout[..., None] * [41, 40, 39]
    ice -= np.exp(-np.maximum(edge, 0) * 15)[..., None] * [24, 23, 22]
    # Scattered powder along the upper edge breaks up the tool marks and
    # masks individual chunks of the deeper compressed seam.
    rim = sat((y - 0.87 + noise1 * 0.031) * 8)
    ice += rim[..., None] * [30, 29, 27]
    pockets = sat((0.18 - u + noise2 * 0.018) * 6) * sat(0.75 + 0.24 * noise1)
    ice -= pockets[..., None] * [29, 28, 25]
    ice += (
        sat((0.058 - abs(dist - 0.068)) * 18)[..., None]
        * sat(crumbs * 0.86 + 0.42)[..., None]
        * [25, 25, 25]
    )
    # Frost accumulated in the crease rather than a regular bevel.
    flecks = sat((noise1 * 0.7 + crumbs - 1.39) * 1.8) * sat((0.19 - edge) * 12)
    ice = mix(ice, rgb([231, 237, 251], value * 0.62), flecks * (0.20 if inside else 0.60))
    ice *= 1 - 0.092 * np.exp(-y * 7)[..., None]
    save(name, ice)


def exposed():
    space(768, 768)
    relief1 = relief()
    snow = rgb([221, 230, 249], relief1 + fbm(8, 5) * 5)
    save("powder", snow)
    frost = fbm(8, 6)
    floor = rgb([149, 160, 184], relief1 * 0.91 + frost * 10)
    save("tread", floor)
    save("bank", rgb([140, 151, 175], relief1 + frost * 6))


if __name__ == "__main__":
    for i, base in enumerate([[166, 174, 189], [163, 172, 187], [168, 175, 192], [167, 174, 190]]):
        brick("snow" + str(i), base)
    brick("inner0", [147, 154, 169])
    brick("inner1", [134, 142, 157])
    brick("inner2", [151, 158, 172])
    exposed()
