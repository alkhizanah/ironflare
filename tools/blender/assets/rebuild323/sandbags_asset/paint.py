"""Weathered construction surfaces. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-sandbags073-asset"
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


def sack(index, face):
    # One cell for each individual panel. U follows the weft.
    space(256, 128)
    row = sum(index >= k for k in (6, 13, 19, 26))
    light = [(137, 116, 91), (142, 118, 90), (151, 128, 99), (157, 132, 103), (184, 152, 108)][row]
    variability = [
        1,
        -11,
        7,
        -5,
        9,
        -9,
        0,
        13,
        -6,
        5,
        -8,
        3,
        2,
        9,
        -7,
        1,
        6,
        -9,
        7,
        4,
        10,
        -9,
        -2,
        8,
        -7,
        4,
        13,
        -17,
        6,
        -10,
        4,
        0,
    ][index]
    rough = fbm(11, 4)
    nap = noise(256, 128)
    vec = x + 0.0017 * noise(5, 8)
    warp = np.cos(2 * np.pi * 93 * vec)
    weft = np.cos(2 * np.pi * (44 * y + 0.05 * rough))
    dirt = sat((noise(24, 13) + 1.22 * rough - 1.4) * 0.76)
    value = variability + nap * 20 + rough * 5 + fbm(4, 3) * 3 + warp * 5 + weft * 4 + warp * weft * 14
    if row == 0:
        value -= sat((0.46 - y) * 4) * (0.35 + dirt) * 24
    # Tight folded cloth fans out from a pinched corner. Cast paired
    # narrow shadow and worn lip along each crease, not a radial print.
    e = np.minimum(x, 1 - x)
    value -= 72 * np.exp(-16 * e)
    if face != 2:
        # The lower roll turns under the body. Shade the occluded cloth
        # along shared bearing surfaces while leaving the crown sun-bleached.
        value -= 65 * np.exp(-8 * np.maximum(y - 0.025, 0)) + 27 * sat((0.48 - y) * 2.2)
        if row < 4:
            value -= 59 * np.exp(-10 * (1 - y))
    if face == 0:
        value -= (4, 13, 15, 19, 6)[row]
    if face == 1:
        value += (20, 17, 21, 17, 5)[row]
    if index == 27 and face != 1:
        value -= 22
    if index == 29:
        value -= 4
    if face == 3 and index == 26:
        value -= 32
    for hand in [0, 1]:
        a = x if hand == 0 else 1 - x
        z = rng.uniform(0.39, 0.56)
        for k in (-1, 1):
            for j in range(2):
                slope = k * rng.uniform(1.31, 3.99)
                w = 0.021 + a * rng.uniform(0.03, 0.10)
                t = (y - z - slope * (a - 0.024) * (0.80 + 0.34 * np.cos(6 * a)) + 0.012 * rough) / w
                extent = np.exp(-a * rng.uniform(6, 11))
                value += extent * (62 * np.exp(-((t - 1.10) ** 2)) - 106 * np.exp(-(t**2)))
    for _ in range(3):
        u = rng.uniform(0.06, 0.88)
        a = x - u - y * rng.uniform(-0.28, 0.28)
        t = (a + 0.015 * np.sin(6 * y + u * 9) + 0.003 * rough) / rng.uniform(0.016, 0.037)
        fall = np.exp(-(((y - rng.random()) / 0.44) ** 2))
        value += fall * (16 * np.exp(-((t + 1.1) ** 2)) - 21 * np.exp(-t * t))
    # A mix of seams on the visible side and seams facing away.
    if (index * 7 + face * 3) % 9 in (0, 1, 3, 5, 6):
        z = (
            0.5
            + rng.uniform(-0.153, 0.103)
            + rng.uniform(-0.22, 0.22) * (x - 0.5)
            + 0.017 * np.sin(x * 7 + index)
        )
        t = (y - z + 0.004 * rough) * 128
        stitch = sat(1.3 * np.cos((x * 33 + 0.2 * y) * 6.28) + 0.56)
        value += -50 * np.exp(-(((t + 2) / 2.0) ** 2)) + 45 * np.exp(-((t / 1.3) ** 2))
        for j in (1.1, 4.8):
            value += stitch * (
                53 * np.exp(-(((t - j) / 0.72) ** 2)) - 36 * np.exp(-(((t - j - 1.0) / 0.86) ** 2))
            )
    colour = rgb(light, value)
    # Older crown panels are faded drab cloth and lack the strong
    # yellow of the remaining undyed jute.
    if index in (27, 29):
        colour += [-13, 6, 24] if face != 1 else [-16, -6, 4]
    elif row == 4:
        colour += [-4, 0, 4]
    if face == 1 and row == 2:
        colour += [4, 1, -5]
    colour -= dirt[..., None] * [10, 11, 14]
    return np.clip(colour, 0, 255).astype("uint8")


atlas = Image.new("RGB", (2048, 2048))
for side in range(4):
    for i in range(32):
        k = i + side * 32
        atlas.paste(Image.fromarray(sack(i, side)), (256 * (k % 8), 128 * (k // 8)))
atlas.save(OUT / "burlap.jpg", quality=94, subsampling=0)
