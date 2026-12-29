"""Procedural wayfinder albedos for #042. No source pixels."""

import os
from math import sin
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-wayfinder042-asset"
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


def timber(rgb0, knots, length):
    grit = noise(W, H)
    bend = y + 0.024 * noise(4, 5) + 0.004 * noise(13, 8) + 0.002 * noise(38, 12)
    eye = 0
    for a, b, r in knots:
        u = (x - a) * length / (0.030 * r)
        v = (y - b) * 0.22 / (0.022 * r)
        d = np.hypot(u, v + 0.21 * np.sin(u * 1.15)) + 0.034 * noise(58, 14)
        bend += 0.161 * r * v * np.exp(-d * d * 0.40)
        eye += np.exp(-d * d * 0.39) * (47 * np.sin(14 * d) - 52) - 57 * np.exp(-(((d - 1.41) / 0.17) ** 2))
        eye -= 54 * np.exp(-((u / 2.3) ** 2) - ((v + 0.17 * np.sin(u * 1.15)) / 0.084) ** 2)
    broad = noise(9, 17) * 9 + noise(8, 39) * 7 + noise(6, 11) * 8
    latewood = np.cos(bend * 167 + noise(4, 7) + noise(7, 11) * 0.53)
    fibres = latewood * 14 + noise(17, 104) * 13 + noise(32, 107) * 7 + grit * 9
    fibres -= sat((noise(6, 88) - 1.33) * 1.8) * 38
    raised = sat(noise(19, 87) * 0.6 + grit * 0.42 + noise(10, 54) * 0.62 - 1.14)
    return rgb(rgb0, broad + fibres * 0.80 + eye * 0.84 + raised * 59)


def faces():
    from layout import BOARDS

    planks = []
    backs = []
    ends = []
    for i, (a, b, z, direction, (u, v)) in enumerate(BOARDS):
        space(1024, 208)
        X = x * (b - a) + a
        Z = (y - 0.5) * 0.22
        p = timber(
            [[108, 74, 35], [111, 76, 36], [109, 76, 36]][i],
            [((u - a) / (b - a), v, [0.57, 0.86, 0.8][i]), (0.835 - 0.372 * i, 0.15, 0.37)],
            b - a,
        )
        edge = np.minimum.reduce([x * (b - a), (1 - x) * (b - a), y * 0.22, (1 - y) * 0.22])
        clip = (b - X if direction == 1 else X - a) * 0.8 + (0.11 - Z) - 0.053
        e = np.minimum(edge, clip * 0.72)
        wear = -61 * np.exp(-((e / 0.004) ** 2)) + 24 * np.exp(-(((e - 0.007) / 0.003) ** 2))
        # Grain splits and the little grey stains under the two bolt heads.
        check = 0
        for j in range(4):
            f = rng.uniform(0.08, 0.91)
            dist = x if j % 2 else 1 - x
            check += (
                69
                * np.exp(-(((y - f + 0.004 * noise(19, 2) + 0.014 * noise(5, 3)) / 0.004) ** 2))
                * sat(1 - dist / rng.uniform(0.15, 0.4))
            )
        # Fine tangential shakes cross the softer growth rings.
        flecks = np.sin(y * 1430 + x * 9) * 6
        fine = np.random.default_rng(6047 + i)
        for line in range(17):
            yc = fine.uniform(0.01, 0.99)
            u = fine.uniform(0.03, 0.94)
            w = fine.uniform(0.048, 0.299)
            ht = yc + 0.009 * np.sin(x * 13 + line) + 0.003 * np.sin(x * 71 + line * 3)
            check += fine.uniform(23, 66) * np.exp(-(((y - ht) / 0.006) ** 2) - ((x - u) / w) ** 4)
        front = p + (wear - check + flecks)[..., None]
        rear = p * [0.77, 0.80, 0.97] + (wear - check * 0.8)[..., None]
        for side in (-1, 1):
            a1 = np.maximum(abs(X - side * 0.109) - 0.030, abs(Z) - 0.034)
            a2 = np.maximum(abs(X - side * 0.137) - 0.037, abs(Z) - 0.043)
            leak = sat(1 - abs(X - side * 0.109 + 0.004 * noise(4, 6)) / 0.039) * sat(-Z / 0.06)
            front -= (56 * np.exp(-np.maximum(0, a1) * 93) + 28 * leak)[..., None]
            rear -= (49 * np.exp(-np.maximum(0, a2) * 75))[..., None]
        rear -= (39 * np.exp(-np.maximum(0, abs(X) - 0.085) * 21))[..., None]
        # Ice grains stay just below the upper arris.
        ice = (
            sat((noise(136, 32) * 0.41 + noise(48, 17) * 0.19 + noise(W, H) * 0.24 - 0.43) * 5)
            * sat((y - 0.86) * 12)
            * sat((clip - 0.001) * 80)
        )
        planks.append(mix(front, rgb([222, 228, 242], noise(W, H) * 7), ice))
        backs.append(mix(rear, rgb([218, 224, 238], noise(W, H) * 7), ice))
        space(96, 256)
        u = x - rng.uniform(-0.95, 1.69)
        v = y - rng.uniform(0.28, 0.68)
        radius = np.hypot(u * 0.32, v) + noise(7, 7) * 0.009 + noise(16, 58) * 0.003
        grain = (
            np.sin(radius * 141) * 18
            + noise(62, 119) * 9
            + noise(W, H) * 11
            - 56 * sat((noise(7, 39) - 1.66) * 2.6)
        )
        grain -= 62 * np.exp(-(((v + 0.012 * noise(13, 2) + u * 0.11) / 0.009) ** 2))
        ends.append(rgb([141, 96, 56], grain))
    for name, rows in [("face", planks), ("back", backs), ("cut", ends)]:
        save(name, np.concatenate(rows))


def stock():
    space(1280, 128)
    post = []
    for i in range(4):
        c = timber(
            [[74, 45, 20], [79, 51, 28], [76, 49, 25], [54, 33, 14]][i],
            [(0.38 + 0.066 * sin(i), 0.42, 0.86), (0.715, 0.778, 0.48), (0.095, 0.3, 0.43)],
            2.17,
        )
        e = np.minimum(y, 1 - y)
        crack = y - 0.53 - 0.016 * noise(5, 1) + 0.003 * noise(39, 2)
        shadow = 54 * np.exp(-((crack / 0.009) ** 2)) * sat(1.47 - x * 3.0)
        stain = sat(0.15 + noise(25, 84) * 0.41 + noise(W, H) * 0.54 + noise(15, 43) * 0.35 - 1.045)
        c += (-24 * np.exp(-((e / 0.052) ** 2)) - shadow + stain * 71)[..., None]
        c *= (1 - 0.22 * np.exp(-((x / 0.048) ** 2)) - 0.31 * np.exp(-(((1 - x) / 0.022) ** 2)))[..., None]
        post.append(c)
    save("pole", np.concatenate(post))


def hardware():
    space(256, 256)
    patina = fbm(9, 5) * 9 + noise(W) * 9
    edge = np.minimum.reduce([x, 1 - x, y, 1 - y])
    steel = rgb(
        [60, 63, 68],
        patina - 41 * np.exp(-((edge / 0.031) ** 2)) + 29 * np.exp(-(((edge - 0.05) / 0.023) ** 2)),
    )
    save("iron", steel)
    save("plate", bolt(steel * 0.71, 0.5, 0.5, 0.015, 0.068, 0.071))
    save("keeper", bolt(steel * 1.12, 0.5, 0.5, 0.019, 0.094, 0.092))
    save("socket", bolt(steel * 0.96, 0.50, 0.509, 0.020, 0.218, 0.226))
    d = np.hypot(x - 0.5, y - 0.5)
    save(
        "head",
        rgb(
            [100, 106, 115],
            patina + 77 * (y - x) - 42 * sat((d - 0.405) * 15) + 67 * np.exp(-(((d - 0.363) / 0.042) ** 2)),
        ),
    )
    space(512, 512)
    save("snow", rgb([235, 241, 258], fbm(41, 4) * 22 + noise(161) * 12 + noise(W) * 11 + noise(31) * 8))


faces()
stock()
hardware()
