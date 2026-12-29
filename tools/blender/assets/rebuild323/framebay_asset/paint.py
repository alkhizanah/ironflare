"""Weathered construction surfaces. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-framebay058-asset"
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


def bolt(c, u, v, r, w, h):
    # Actual 6-flat head, dark washer, stamped recess and pitted highlight.
    a, b = (x - u) * (w / r), (y - v) * (h / r)
    dist = np.hypot(a, b)
    edge = np.maximum(np.abs(a), np.maximum(np.abs(0.5 * a + 0.866 * b), np.abs(0.5 * a - 0.866 * b)))
    c = mix(c, rgb([38, 31, 27], noise(39) * 8), sat((1.56 - dist) * 12))
    c = mix(c, rgb([80, 83, 84], b * 25 - a * 21 + noise(118) * 17), sat((1.34 - dist) * 16))
    c = mix(c, rgb([51, 45, 40], a * 12), sat((1.12 - dist) * 12))
    return mix(c, rgb([98, 104, 109], b * 28 - a * 18 + noise(79) * 16), sat((0.87 - edge) * 18))


def steel():
    space(1024, 128)
    grit = noise(W, H)
    roll = fbm(8, 6) * 6 + noise(37, 57) * 7 + noise(185, 14) * 6 + grit * 13
    patina = fbm(4, 5)
    pits = sat((noise(193, 37) * 0.53 + noise(111) * 0.55 + grit * 0.48 - 1.53) * 4)
    d = np.minimum(y, 1 - y)
    chip = sat((0.034 - d) * 29 + noise(97, 7) * 0.2) * sat(noise(48, 9) * 0.85 + grit * 0.15 + 0.5)
    for m, col in {
        "primer": (80, 49, 35),
        "fillet": (78, 49, 34),
        "edge": (141, 89, 63),
        "post": (121, 74, 53),
        "web": (93, 60, 45),
    }.items():
        dark = 25 * np.exp(-d * 14) if m in ("web", "post", "fillet") else 14 * np.exp(-d * 30)
        coat = rgb(col, 0.63 * roll + patina * 1.4 - dark) + np.array([2, -0.8, -1]) * patina[..., None]
        coat = mix(coat, rgb([54, 41, 32], grit * 12), pits)
        coat = mix(coat, rgb([189, 158, 125], grit * 24), chip * 0.84)
        save(m, coat)
    space(512, 512)
    grit = noise(512)
    stones = noise(118) * 12 + grit * 18 + fbm(8, 3) * 10
    save("concrete", rgb([118, 105, 94], stones - 57 * sat((grit + noise(112) - 2) * 3)))
    save("iron", rgb([92, 88, 86], 14 * fbm(9, 5) + grit * 19))
    c = rgb([83, 57, 43], stones * 0.77)
    for u in (0.102, 0.898):
        for v in (0.102, 0.898):
            c = bolt(c, u, v, 0.062, 1, 1)
    save("socket", c)
    brushed = noise(13, 174) * 8 + fbm(8, 5) * 7 + grit * 14
    for m, col in [("deck", [123, 120, 117]), ("ridge", [148, 145, 142]), ("return", [80, 77, 73])]:
        k = 0.49
        c = rgb(np.array(col) * k, 0.64 * brushed + noise(6, 60) * 3)
        save(m, c)


def connections():
    space(384, 384)
    grit = noise(384)
    c = rgb([102, 70, 50], fbm(8, 6) * 4 + grit * 17)
    c += np.exp(-np.abs(x + y - 1) * 37)[..., None] * 41
    for a, b in ((0.225, 0.18), (0.62, 0.16), (0.225, 0.59), (0.393, 0.372)):
        c = bolt(c, a, b, 0.043, 1, 1)
    save("gusset", c)
    v = np.minimum.reduce((x, 1 - x, y, 1 - y))
    c = rgb(
        [66, 60, 55],
        fbm(8, 5) * 11 + grit * 14 - 45 * np.exp(-v * 27) + 35 * np.exp(-(((v - 0.055) * 49) ** 2)),
    )
    for b in (0.27, 0.73):
        c = bolt(c, 0.5, b, 0.078, 0.73, 1)
    save("joint", c)


if __name__ == "__main__":
    steel()
    connections()
