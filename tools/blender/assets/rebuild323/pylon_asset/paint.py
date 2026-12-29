"""Procedural pylon albedos for #029, all procedural. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-pylon029-asset"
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


def paint():
    space(768, 768)
    g = noise(747)
    grit = fbm(64, 4)
    stain = fbm(9, 5)
    flake = grit * 0.82 + g * 0.36 + stain * 0.25
    haze = stain * 2.6 + grit * 4 + g * 7 + noise(87, 12) * 2
    c = rgb([36, 43, 36], haze)
    c = mix(c, rgb([118, 119, 107], haze), sat((flake - 2.58) * 2))
    c = oxide(c, sat((flake - 2.89) * 4), g)
    save("enamel", c)
    save("zinc", rgb([112, 111, 102], haze * 1.8 + g * 7))
    save("tire", rgb([31, 35, 36], haze * 0.72))
    save("snow", rgb([224, 232, 248], stain * 3 + g * 7 + grit * 5))
    save(
        "pier",
        rgb([73, 66, 57], haze * 0.84 + fbm(17, 5) * 7 + sat(grit - 1.27) * 27 - sat(-grit - 1.46) * 33),
    )
    save("ochre", rgb([137, 104, 33], haze))
    slats = np.minimum(abs((x * 18) % 1 - 0.5), abs((y * 8) % 1 - 0.5))
    save("grate", mix(rgb([27, 26, 24], haze), rgb([114, 119, 114], haze), sat((0.115 - slats) * 59)))
    r = np.hypot(x - 0.5, y - 0.5) * 2
    shade = ((y - 0.5) * 0.81 - (x - 0.5) * 0.42) * 57
    disc = rgb([72, 89, 106], haze + shade - 32 * np.exp(-(((r - 0.32) / 0.18) ** 2)))
    for d, col in [(0.835, [104, 124, 143]), (0.878, [49, 75, 92]), (0.93, [27, 32, 35])]:
        disc = mix(disc, rgb(col, haze - shade * 0.48), sat((r - d) * 260))
    save("sheave", bolt(disc, 0.5, 0.5, 0.078, 1, 1))
    space(896, 128)
    g = noise(885)
    grain = fbm(69, 4)
    stain = fbm(16, 4)
    steel = rgb(
        [48, 58, 50],
        grain * 4
        + g * 9
        + stain * 3
        + np.exp(-(((y - 0.86) / 0.03) ** 2)) * 22
        - np.exp(-(((y - 0.15) / 0.03) ** 2)) * 18,
    )
    for i in range(10):
        steel = bolt(steel, (i + 0.5) / 10, 0.54, 0.024, 2.18, 0.14)
    save("splice", steel)


paint()
