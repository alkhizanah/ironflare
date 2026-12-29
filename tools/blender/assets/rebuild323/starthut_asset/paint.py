"""Procedural starthut albedos for #037, all procedural. No source pixels."""

import os
from math import tau
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-starthut037-asset"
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
    image = Image.fromarray(np.clip(c, 0, 255).astype("uint8"))
    if image.width == 1024 and name not in ("clapboard", "leeward", "packed"):
        image = image.resize((512, 512), Image.Resampling.LANCZOS)
    image.save(OUT / (name + ".jpg"), quality=94, subsampling=0)


def bolt(c, u, v, r, w, h):
    # Actual 6-flat head, dark washer, stamped recess and pitted highlight.
    a, b = (x - u) * (w / r), (y - v) * (h / r)
    dist = np.hypot(a, b)
    edge = np.maximum(np.abs(a), np.maximum(np.abs(0.5 * a + 0.866 * b), np.abs(0.5 * a - 0.866 * b)))
    c = mix(c, rgb([38, 31, 27], noise(39) * 8), sat((1.56 - dist) * 12))
    c = mix(c, rgb([130, 123, 108], b * 25 - a * 21 + noise(118) * 17), sat((1.34 - dist) * 16))
    c = mix(c, rgb([51, 45, 40], a * 12), sat((1.12 - dist) * 12))
    return mix(c, rgb([147, 144, 139], b * 28 - a * 18 + noise(79) * 16), sat((0.87 - edge) * 18))


def timber():
    space(1024, 1024)
    wave = y + noise(6, 20) * 0.0025 + noise(9, 60) * 0.001
    knot = 0
    for i in range(17):
        a, b = rng.uniform(0.04, 0.96, 2)
        t = (x - a) * 19
        v = (y - b) * 55
        r = np.hypot(t, v)
        wave += v * np.exp(-r * r) * 0.023
        knot += np.exp(-r * r) * (-60 + 27 * np.sin(20 * r))
    grit = noise(W)
    grain = (
        np.sin(wave * 1250 + noise(4, 22) * 2) * 8
        + noise(7, 280) * 12
        + noise(19, 457) * 6
        + noise(6, 73) * 8
    )
    deep = fbm(6, 5) * 6 + noise(10, 90) * 6
    grain += deep + knot + grit * 8 - 55 * sat(noise(9, 316) - 1.5)
    wear = (
        noise(11, 99) * 0.64
        + noise(24, 235) * 0.51
        + noise(6, 56) * 0.74
        + noise(6, 40) * 0.31
        + noise(98) * 0.28
        + grit * 0.21
    )
    flake = sat((wear - 0.71) * 1.9) * sat(0.8 + deep * 0.05 + noise(4, 20) * 0.35)
    raw = rgb([171, 111, 61], grain * 0.95)
    save("chestnut", mix(rgb([74, 51, 40], grain * 0.46), raw, flake * 0.54))
    # Align one texture row to each physical board. The underside of the
    # overlapping board collects soot and moisture near the nail line.
    t = y * 10
    v = t % 1
    wear2 = 0.41 * wear + 0.37 * noise(17, 340) + 0.34 * grit + 0.31 * noise(95, 166)
    breaks = sat((wear2 - 0.48) * 3.1) * sat(0.62 + 0.34 * noise(9, 40) + 0.28 * noise(9, 156))
    c = mix(rgb([81, 56, 45], grain * 0.42), rgb([190, 111, 52], grain * 0.44), breaks)
    line = -0.45 * np.exp(-v * 85) - 0.58 * np.exp(-(1 - v) * 9) + 0.19 * np.exp(-(((v - 0.056) * 37) ** 2))
    c *= 1 + line[..., None]
    for u in [0.095, 0.898]:
        dist = np.hypot(x - u, (v - 0.28) * 0.123)
        c += (-54 * sat((0.0044 - dist) * 830) + 24 * sat((0.007 - dist) * 580))[..., None]
    save("clapboard", c)
    save("leeward", c * [0.666, 0.683, 0.688])
    save("oak", mix(rgb([108, 71, 46], grain * 0.8), raw, flake))
    save("heart", rgb([148, 96, 54], grain))
    red = mix(rgb([175, 39, 39], grain * 0.74), rgb([116, 42, 35], grain), sat((wear - 1.14) * 2.4))
    save("red", mix(red, rgb([207, 166, 118], grain), sat((wear - 1.76) * 2)))
    # The back of the start box has wider horizontal boards than the lining.
    for name, shade, n in [("lining", [36, 56, 63], 11), ("wall", [90, 67, 54], 10)]:
        k = (y + noise(6, 19) * 0.0004) * n
        e = np.minimum(k % 1, 1 - k % 1)
        profile = (
            -41 * np.exp(-e * 37) + 22 * np.exp(-(((e - 0.05) * 42) ** 2)) - 17 * np.exp(-(1 - k % 1) * 6)
        )
        value = rng.uniform(-5, 5, n)[np.int32(k) % n]
        save(name, rgb(shade, grain * 0.43 + profile + value + flake * 24))
    # Irregular hard pack in the grooves and two pairs of abraded runner paths.
    powder = sat(0.76 + noise(15, 173) * 0.16 + grit * 0.10 + fbm(6, 5) * 0.08)
    deck = mix(rgb([146, 100, 67], grain * 0.8), rgb([226, 229, 231], grain * 0.36), powder)
    k = y * 9 + noise(12, 32) * 0.003
    e = np.minimum(k % 1, 1 - k % 1)
    for center in (0.24, 0.34, 0.65, 0.76):
        a = (x - center + 0.03 * (y - 0.5) + 0.003 * noise(2, 3)) / 0.04
        mask = np.exp(-a * a) * sat(0.61 + 0.28 * noise(80, 6))
        deck += mask[..., None] * noise(421, 3)[..., None] * 48
        deck -= mask[..., None] * 15
    deck += (-119 * np.exp(-e * 22) + 31 * np.exp(-(((e - 0.055) * 35) ** 2)))[..., None]
    save("packed", deck)
    save("snow", rgb([239, 243, 251], fbm(8, 6) * 4 + grit * 5)[::2, ::2])


def details():
    space(256, 256)
    grit = fbm(10, 5) * 6 + noise(W) * 9
    for name, shade in [
        ("iron", [62, 58, 54]),
        ("tin", [174, 177, 179]),
        ("amber", [232, 134, 9]),
        ("white", [215, 207, 201]),
    ]:
        c = rgb(shade, grit + noise(6, 115) * 5)
        save(name, mix(c, rgb([75, 51, 34], grit), sat((noise(33) + noise(W) * 0.6 - 1.93) * 0.65)))
    c = rgb([150, 152, 156], grit + noise(7, 110) * 6)
    c += (-57 * sat((abs(y - 0.5) - 0.41) * 30) - 41 * sat((abs(x - 0.5) - 0.41) * 30))[..., None]
    for a in [0.16, 0.84]:
        for b in [0.13, 0.87]:
            c = bolt(c, a, b, 0.015, 0.205, 0.264)
    save("timer", c)
    space(768, 48)
    c = rgb([151, 146, 140], noise(W) * 11 + noise(70) * 6 + noise(6, 40) * 6 + fbm(9, 5) * 4)
    c += (-45 * sat((0.11 - y) * 20) + 55 * sat((y - 0.81) * 22))[..., None]
    for a in np.linspace(0.04, 0.96, 8):
        c = bolt(c, a, 0.49, 0.023, 2.20, 0.089)
    save("kick", c)
    space(384, 384)
    a = x - 0.5
    b = y - 0.5
    r = np.hypot(a, b)
    phi = np.arctan2(b, a)
    c = rgb([191, 190, 185], noise(W) * 4 + fbm(5, 4) * 3 - 67 * sat((r - 0.34) * 12))
    c = mix(c, rgb([84, 51, 30], noise(W) * 9 + 68 * sat((r - 0.45) * 32)), sat((r - 0.42) * 120))
    ticks = (
        sat((0.036 - abs((phi * 12 / tau + 0.5) % 1 - 0.5)) * 130)
        * sat((r - 0.327) * 250)
        * sat((0.398 - r) * 250)
    )
    for angle, w, h in [(-0.57, 0.018, 0.30), (0.83, 0.011, 0.27)]:
        u = a * np.cos(angle) + b * np.sin(angle)
        v = b * np.cos(angle) - a * np.sin(angle)
        ticks += sat((w - abs(v)) * 330) * sat((h - u) * 300) * sat((u + 0.12) * 330)
    save("dial", mix(c, rgb([28, 25, 25], noise(W) * 4), ticks + sat((0.041 - r) * 240)))
    space(320, 512)
    glass = rgb([50, 59, 65], noise(W) * 2 + fbm(6, 5) * 3 + y * 11)
    for j in range(20):
        a, h = rng.random(), rng.uniform(0.20, 0.86)
        u = x - a
        v = h - y
        width = v * (0.28 + noise(7, 90) * 0.051) + noise(44, 72) * 0.018
        glass = mix(
            glass,
            rgb([13, 19, 25], sat((noise(13, 125) + noise(65) * 0.5 - 0.21)) * 52),
            sat((width - abs(u)) * 60),
        )
    save(
        "glass", mix(glass, rgb([157, 175, 186], noise(W) * 12), sat((0.055 - y + 0.017 * noise(35)) * 17))
    )


timber()
details()
