"""Procedural skirack albedos for #033, all procedural. No source pixels."""

import os
from math import cos, sin
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-skirack033-asset"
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


def oxide(c, f, grit):
    return mix(c, rgb([128, 76, 42], grit * 11 + f * 3), sat(f) * 0.9)


def bolt(c, u, v, r, w, h):
    # Actual 6-flat head, dark washer, stamped recess and pitted highlight.
    a, b = (x - u) * (w / r), (y - v) * (h / r)
    dist = np.hypot(a, b)
    edge = np.maximum(np.abs(a), np.maximum(np.abs(0.5 * a + 0.866 * b), np.abs(0.5 * a - 0.866 * b)))
    c = mix(c, rgb([38, 31, 27], noise(39) * 8), sat((1.56 - dist) * 12))
    c = mix(c, rgb([130, 123, 108], b * 25 - a * 21 + noise(118) * 17), sat((1.34 - dist) * 16))
    c = mix(c, rgb([51, 45, 40], a * 12), sat((1.12 - dist) * 12))
    return mix(c, rgb([147, 144, 139], b * 28 - a * 18 + noise(79) * 16), sat((0.87 - edge) * 18))


def larch(name, L, H, color):
    space(1408, 256)
    warp = y + 0.008 * noise(14, 5) + 0.004 * noise(39, 13)
    eyes = np.zeros_like(x)
    for _ in range(4 if name != "finger" else 2):
        u, v = rng.uniform(0.025, 0.975, 2)
        dx = (x - u) * L / 0.051
        dy = (y - v) * H / 0.015
        t = np.hypot(dx, dy)
        warp += dy * 0.078 * np.exp(-t * t * 0.33)
        eyes += np.exp(-t * t * 1.36) * (np.cos(14 * t) * 25 - 48)
    grit = noise(1408, 256)
    ridges = warp * 280 + noise(5, 26) * 0.94
    fine = np.sin(ridges) * 11 + np.sin(2.13 * ridges + noise(18, 94)) * 8
    grain = noise(13, 86) * 14 + noise(43, 179) * 11 + noise(7, 25) * 15
    split = sat((noise(11, 135) + 0.42 * noise(82, 203) - 1.47) * 3) * 56
    f = grain + fine + eyes + grit * 21 - split + fbm(22, 4) * 3
    wood = rgb(color, f)
    wood = mix(wood, rgb([151, 136, 118], f * 0.92), sat((noise(7, 26) + 0.47 * grit - 0.69) * 0.49))
    wood += np.exp(-np.minimum(y, 1 - y) * 42)[..., None] * [26, 27, 28]
    if name.startswith("post"):
        wood *= 1 - (np.exp(-x * 11) * 0.81 + 0.15 * np.exp(-(1 - x) * 32))[..., None]
        wood = bolt(wood, 0.4, 0.5, 0.009, L, H)
    if name == "rail":
        wood *= 1 - 0.455 * np.exp(-np.minimum(x, 1 - x) * 27)[..., None]
        for u in [0.02, 0.98]:
            wood = bolt(wood, u, 0.52, 0.008, L, H)
    if name == "ridge":
        # A nearly black lip and a gradually fading water stain around
        # the two mouths of each through mortise.
        for k in range(8):
            dx = abs((x - 0.5) * 1.98 + 0.66 - 0.19 * k) - 0.042
            dy = abs((y - 0.5) * 0.126 + 0.023) - 0.042
            d = np.maximum(dx, dy)
            wood *= 1 - (0.41 * np.exp(-np.maximum(d, 0) * 57) + 0.39 * sat((0.008 - d) * 420))[..., None]
    if name == "finger":
        wood *= 1 - 0.55 * np.exp(-np.maximum(abs(x - 0.5) - 0.192, 0) * 31)[..., None]
        wood += np.exp(-np.minimum(x, 1 - x) * 82)[..., None] * [31, 34, 38]
    save(name, wood)


for name, L, H, c in [
    ("post1", 1.5, 0.119, [129, 96, 60]),
    ("post2", 1.5, 0.119, [131, 96, 61]),
    ("rail", 1.57, 0.098, [145, 109, 74]),
    ("ridge", 1.98, 0.126, [144, 103, 61]),
    ("finger", 0.64, 0.085, [73, 54, 37]),
]:
    larch(name, L, H, c)
space(448, 448)
dx = x - 0.55
dy = y - 0.34
r = np.hypot(dx, dy)
g = noise(439)
d = r + 0.005 * fbm(14, 5) + 0.012 * noise(4)
plate = rgb([91, 92, 91], fbm(14, 4) * 13 + g * 14 + (y - x) * 17)
plate += sat((0.046 - np.minimum(0.5 - abs(x - 0.5), 0.5 - abs(y - 0.5))) * 48)[..., None] * 52
save("iron", bolt(plate, 0.51, 0.48, 0.115, 1, 1))
wood = rgb([126, 89, 56], np.sin(d * 156) * 13 + np.sin(d * 270) * 9 + g * 15 + fbm(28, 5) * 6)
for angle in (0.53, 2.18, 3.98, 5.31):
    gap = abs(dx * sin(angle) - dy * cos(angle) + 0.003 * fbm(15, 5))
    wood -= (
        sat((0.008 - gap) * 340)[..., None]
        * sat((dx * cos(angle) + dy * sin(angle) - 0.056) * 10)[..., None]
        * 84
    )
save("cut", wood)
save("end", wood * [0.45, 0.50, 0.59])
save("snow", rgb([231, 237, 251], fbm(14, 5) * 4 + fbm(56, 4) * 5 + g * 6))
save("zinc", rgb([131, 125, 116], g * 13 + noise(76) * 16))
