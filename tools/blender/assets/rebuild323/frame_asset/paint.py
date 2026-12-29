"""Weathered construction surfaces. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-frame057-asset"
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


def steel(bay=False):
    space(1024, 128)
    grit = noise(W, H)
    roll = fbm(8, 6) * 6 + noise(37, 57) * 7 + noise(185, 14) * 6 + grit * 13
    patina = fbm(4, 5)
    pits = sat((noise(193, 37) * 0.53 + noise(111) * 0.55 + grit * 0.48 - 1.53) * 4)
    d = np.minimum(y, 1 - y)
    chip = sat((0.034 - d) * 29 + noise(97, 7) * 0.2) * sat(noise(48, 9) * 0.85 + grit * 0.15 + 0.5)
    for m, col in {
        "primer": (101, 52, 40),
        "fillet": (100, 60, 45),
        "edge": (173, 101, 77),
        "web": (112, 64, 47),
    }.items():
        if bay:
            col = (col[0] * 0.87, col[1] * 0.965, col[2] * 0.919)
        dark = 35 * np.exp(-d * 14) if m in ("web", "fillet") else 9 * np.exp(-d * 30)
        coat = rgb(col, 0.82 * roll + patina * 3 - dark) + np.array([6, -3, -5]) * patina[..., None]
        coat = mix(coat, rgb([54, 41, 32], grit * 12), pits)
        coat = mix(coat, rgb([189, 158, 125], grit * 24), chip * 0.84)
        save(m, coat)
    save(
        "yellow",
        mix(rgb([193, 124, 10], roll + patina * 7), rgb([70, 55, 41], grit * 14), pits + chip * 0.82),
    )
    space(512, 512)
    grit = noise(512)
    stones = noise(118) * 12 + grit * 18 + fbm(8, 3) * 10
    save("concrete", rgb([163, 150, 137], stones - 57 * sat((grit + noise(112) - 2) * 3)))
    save("iron", rgb([92, 88, 86], 14 * fbm(9, 5) + grit * 19))
    c = rgb([92, 54, 44] if not bay else [83, 57, 43], stones * 0.77)
    for u in (0.102, 0.898):
        for v in (0.102, 0.898):
            c = bolt(c, u, v, 0.062, 1, 1)
    save("socket", c)
    for name, base in [("cap", [97, 54, 43] if not bay else [90, 58, 42]), ("splice", [117, 108, 100])]:
        c = rgb(base, stones * 0.7 - 32 * np.exp(-np.minimum.reduce((x, 1 - x, y, 1 - y)) * 39))
        for u in (0.235, 0.765):
            for v in (0.231, 0.769):
                c = bolt(c, u, v, 0.073, 1, 1)
        save(name, c)
    brushed = noise(13, 174) * 8 + fbm(8, 5) * 7 + grit * 14
    for m, col in [("deck", [119, 124, 128]), ("ridge", [132, 137, 144]), ("return", [108, 112, 118])]:
        k = 1 if not bay else 0.62
        c = rgb(np.array(col) * k, brushed + noise(6, 60) * 6)
        save(m, c)
    save(
        "grip",
        rgb(
            [131, 132, 134],
            grit * 19
            + 17
            * np.sign(np.sin(25 * np.pi * x + 12 * np.pi * y) * np.sin(25 * np.pi * x - 12 * np.pi * y)),
        ),
    )
    space(512, 64)
    # Distinct return faces of the roll-formed edge at the cut ends.
    q = x % 1
    state = np.where(q < 0.28, 1, np.where(q < 0.375, 0.56, np.where(q < 0.875, 1.24, 0.69)))
    save("ribcut", rgb([109, 115, 120], noise(512) * 17) * state[..., None])


if __name__ == "__main__":
    steel()
