"""Enamel, timber, galvanized steel and snow albedos for #013, all procedural. No source pixels."""

import os
from math import tau
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-drum013-asset"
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


def enamel():
    space(1024, 2048)
    q = noise(910)
    age = fbm(9, 5)
    pit = fbm(80, 4)
    runs = noise(99, 15) + noise(186, 31) * 0.65
    film = rgb([44, 64, 52], q * 8 + age * 2.9 + pit * 4 + runs * 2.9)
    # Rolled tank seam is underneath. The two broad faces differ.
    panel = (x - 0.535) / 0.222
    height = (y - 0.247) / 0.078
    outside = np.maximum(abs(panel), abs(height))
    for threshold, col in [(0.55, [22, 22, 17]), (0.526, [85, 70, 51]), (0.49, [202, 183, 150])]:
        film = mix(film, rgb(col, age * 11 + q * 16 + pit * 11), sat((threshold - outside) * 420))
    film = mix(
        film, rgb([173, 78, 23], pit * 14 + q * 11), ((height > 0.258) & (outside < 0.48)).astype("f")
    )
    for j, endpoint in enumerate([0.34, 0.19, 0.29, 0.32, 0.12]):
        stroke = (abs(height - (0.151 - j * 0.134)) < 0.021) & (panel > -0.36) & (panel < endpoint)
        film = mix(film, rgb([62, 49, 38], q * 9 + pit * 12), stroke * 0.88)
    for u in [0.437, 0.634]:
        for v in [0.2145, 0.28]:
            film = bolt(film, u, v, 0.0045, 0.91, 2.07)
    for i in range(12):
        tick = (
            (abs(y - (0.16 + i * 0.0165)) < 0.00192) & (x > 0.094) & (x < (0.18 if i % 4 == 3 else 0.139))
        )
        film = mix(film, rgb([222, 218, 195], q * 13), tick * sat(1.36 + pit * 0.56))
    d = np.minimum(abs(abs(x - 0.5) - 0.187), 0.5 - abs(x - 0.5))
    corroded = sat(1 - d * 32)
    patch = fbm(31, 6)
    rust = patch * 0.63 + pit * 0.38 + q * 0.25 + corroded * 0.96
    film = mix(film, rgb([178, 144, 94], q * 16), sat((rust - 2.25) * 5))
    film = oxide(film, (rust - 2.47) * 6, q)
    film = oxide(film, sat(0.513 - outside) * 70 * sat((patch + q * 0.56 - 1.5) * 2), q)
    film = mix(film, rgb([132, 71, 31], q * 9), sat(runs - 1.72) * sat(noise(20, 22) + 0.25) * 0.49)
    shade = 0.72 + 0.28 * np.cos(tau * (y - 0.5))
    film *= ((0.90 + 0.10 * shade) * (1 - 0.29 * corroded))[:, :, None]
    film *= 1 - 0.12 * sat((0.19 - y) * 22)[..., None]
    save("pine", film)


def metal():
    space(768, 768)
    q = noise(761)
    age = fbm(5, 6)
    flake = fbm(60, 4)
    run = noise(87, 7) + noise(176, 19) * 0.81
    rust = flake * 0.58 + age * 0.32 + run * 0.24 + q * 0.41
    zinc = rgb([126, 125, 123], age * 7 + flake * 9 + q * 11 + run * 3)
    raw = oxide(zinc, (rust - 2.01) * 4, q)
    save("zinc", raw)
    rr = np.hypot(x - 0.5, y - 0.5)
    seam = 0.47 - rr
    dish = (raw * 0.733) * (1 - 0.34 * np.exp(-abs(seam) * 59))[:, :, None]
    dish += np.exp(-abs(seam - 0.021) * 186)[:, :, None] * 79
    dish += np.exp(-abs(seam + 0.012) * 207)[:, :, None] * 91
    dish = oxide(dish, (rust + sat(1 - abs(seam) * 46) * 0.89 - 2.06) * 4, q)
    dish *= 1 - (sat(run - 1.7) * sat(0.64 - y) * 0.28)[:, :, None]
    save("head", dish)
    boltplate = raw * 0.93 * (1 - 0.38 * sat((rr - 0.4) * 12))[:, :, None]
    for i in range(8):
        a = (i + 0.5) * tau / 8
        boltplate = bolt(boltplate, 0.5 + 0.405 * np.cos(a), 0.5 + 0.405 * np.sin(a), 0.034, 1, 1)
    save("hatch", boltplate)
    save("snow", rgb([224, 230, 242], q * 11 + flake * 9 + age * 5))
    space(320, 320)
    q = noise(318)
    g = fbm(27, 4)
    edge = np.maximum(abs(x - 0.5), abs(y - 0.5))
    steel = rgb([113, 109, 101], g * 10 + q * 11 + noise(5) * 7)
    steel += sat((edge - 0.395) * 12)[..., None] * 47
    steel = oxide(steel, (g + q * 0.43 - 1.47 + sat((edge - 0.41) * 11) * 0.85) * 2, q)
    save("clasp", bolt(steel, 0.5, 0.5, 0.186, 1, 1))
    save("rubber", rgb([35, 31, 28], g * 3 + q * 6))
    rib = (x * 17) % 1
    c = rgb([38, 36, 33], q * 4 + g * 4 + sat(2 - rib * 10) * 23 - sat(rib * 11 - 9) * 12)
    c += sat((abs(y - 0.5) - 0.40) * 22)[..., None] * 29
    c = mix(c, rgb([99, 95, 91], q * 13 + g * 12), sat((y - 0.76) * 87))
    save("ribbed", c)
    space(160, 1024)
    grain = noise(140, 905)
    age = fbm(12, 4)
    edge = np.minimum(x, 1 - x)
    strap = rgb([145, 142, 136], age * 14 + grain * 20 + noise(45, 281) * 14)
    strap *= 1 - (sat((0.075 - edge) * 24) * 0.56)[..., None]
    strap += sat((0.046 - abs(edge - 0.103)) * 28)[..., None] * 41
    save("band", oxide(strap, (age + grain * 0.65 + sat((0.123 - edge) * 8) - 1.69) * 2, grain))
    space(512, 120)
    edge = np.minimum(y, 1 - y)
    grain = noise(486, 110)
    rusty = fbm(46, 4)
    tray = rgb([116, 111, 103], rusty * 9 + grain * 13 + noise(12, 3) * 9)
    tray += sat((0.054 - edge) * 24)[..., None] * 62
    tray -= sat((0.04 - abs(edge - 0.095)) * 28)[..., None] * 46
    save("tray", oxide(tray, (rusty + grain * 0.58 + sat((0.26 - edge) * 4) - 1.49) * 2, grain))


def timber():
    space(384, 1024)
    grain = noise(291, 34)
    q = noise(350)
    f = fbm(31, 4)
    warp = x + 0.004 * noise(8, 19) + 0.0024 * noise(14, 51)
    knot = np.zeros_like(x)
    for _ in range(7):
        u, v = rng.uniform(0.04, 0.96, 2)
        dx = (x - u) * 27
        dy = (y - v) * 52
        d2 = dx * dx + dy * dy
        warp += dx * 0.029 * np.exp(-d2 * 0.56)
        knot += np.exp(-d2 * 0.8) * (np.sin(np.sqrt(d2) * 19) * 38 - 41)
    cracks = sat((noise(112, 8) + f * 0.27 - 1.29) * 3)
    wood = rgb(
        [117, 88, 62],
        grain * 11 + q * 12 + f * 7 + noise(31, 4) * 14 + np.sin(345 * warp) * 10 + knot - cracks * 59,
    )
    wood += sat((noise(25, 4) + grain * 0.4 - 1.12) * 2)[..., None] * [23, 25, 24]
    wood = wood * 0.78 - 7
    save("oak", wood)
    wood *= 1 - (0.48 * np.exp(-y * 11) + 0.15 * np.exp(-(1 - y) * 10))[..., None]
    hy = (y - 0.52) * 3.23 + 0.5
    edge = abs(hy - 0.5)
    metal = rgb([78, 73, 68], q * 13 + f * 11 + noise(14, 24) * 6)
    metal += sat((edge - 0.16) * 66)[..., None] * 54
    rivet = bolt(metal, 0.5, 0.52, 0.101, 1, 3.2)
    save("post", mix(wood, rivet, sat((0.213 - edge) * 200)))


if __name__ == "__main__":
    enamel()
    metal()
    timber()
