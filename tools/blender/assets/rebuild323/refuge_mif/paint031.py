"""Weathered larch, hammer-dressed granite and snow for the refuge."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

OUT = Path("/home/siduck/ssd/tmp/refuge_mif_031")
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(82665)
tau = 2 * np.pi


def grid(w, h=None):
    global x, y, width, height
    width, height = w, h or w
    y, x = np.mgrid[0:height, 0:width].astype("f")
    x = (x + 0.5) / width
    y = (y + 0.5) / height


def noise(w, h=None):
    v = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(
        Image.fromarray(v).resize((width, height), Image.Resampling.BICUBIC)
    )


def bell(t):
    return np.exp(-t * t)


def scale(rgb, s):
    return np.float32(rgb) * s[..., None]


def tint(a, b, t):
    return a + (np.float32(b) - a) * np.clip(t, 0, 1)[..., None]


def save(name, data, size=None):
    tex = Image.fromarray(np.uint8(np.clip(data[::-1], 0, 255)))
    if size:
        tex = tex.resize(size, Image.Resampling.LANCZOS)
    tex.save(OUT / (name + ".jpg"), quality=89, subsampling=0, optimize=True)


def lumber():
    # Twenty-four individually sawn lengths below the eaves. Longitudinal
    # strands kink around knots, painted grain opens at raised edges.
    grid(1152, 24 * 56)
    fine = noise(width, height)
    grain = noise(77, 996)
    torn = noise(285, 1035)
    n = noise(45, 132)
    row = (y * 24) % 1
    board = np.floor(y * 24).astype("i")
    annual = (
        y + 0.0015 * noise(5, 46) + 0.00072 * noise(21, 77) + 0.00029 * noise(80, 146)
    )
    shade = np.ones_like(y)
    for i in range(24):
        sl = slice(56 * i, 56 * (i + 1))
        for j in range(3):
            tx, ty = rng.uniform(0.04, 0.96), (0.5 + i + rng.uniform(-0.25, 0.25)) / 24
            r = rng.uniform(0.007, 0.021)
            dx = (x[sl] - tx) / r
            dy = (y[sl] - ty) / (0.49 * r)
            d = np.hypot(dx, dy) + 0.059 * torn[sl]
            annual[sl] += 0.009 * dy * bell(d / 1.62)
            shade[sl] *= (
                1
                - 0.36 * bell(d / 0.46)
                + (0.177 * np.sin(d * 10) - 0.104) * bell((d - 0.9) / 0.55)
            )
    wave = np.sin(annual * 2 * np.pi * 281 + grain * 0.21 + 2 * noise(5, 31))
    f = shade * (
        1
        + 0.079 * wave
        + 0.088 * grain
        + 0.104 * fine
        + 0.074 * torn
        + 0.071 * n
        + 0.069 * noise(7, 19)
    )
    f *= rng.uniform(0.903, 1.097, 24).astype("f")[board]
    wear = (
        0.67 * grain
        + 0.42 * torn
        + 0.357 * fine
        + 0.56 * noise(40, 388)
        + 0.393 * n
        + 0.25 * noise(25, 686)
    )
    # Crown shadows, hairline checks and nail rows along the sloping cuts.
    shrink = 0.091 * fine + 0.58 * noise(30, 677) + 0.715 * noise(12, 538)
    f *= 1 - np.clip(shrink - 1.54, 0, 0.95) * 0.72
    f *= (
        1
        - 0.63 * bell((row - 0.042) / 0.035)
        - 0.31 * bell((row - 0.948) / 0.057)
        + 0.254 * bell((row - 0.09) / 0.024)
    )
    for col in (0.025, 0.2, 0.72, 0.945):
        r = np.hypot(
            (x - col + 0.002 * torn) / 0.003, ((row - 0.228) % 0.57 - 0.12) / 0.068
        )
        f *= 1 - 0.59 * bell(r / 0.66) + 0.28 * bell((r - 0.93) / 0.25)
    for name, col, bleed, size in [
        ("Gable", [139, 102, 83], [202, 162, 129], (896, 1152)),
        ("Siding", [99, 74, 67], [158, 111, 81], (896, 960)),
        ("Door", [133, 102, 78], [188, 145, 105], (624, 528)),
    ]:
        data = tint(
            scale(col, f),
            scale(bleed, f),
            0.17 * noise(8, 27) + np.clip(wear - 1.21, 0, 1),
        )
        if name == "Gable":
            # Warm the sheltered upper gable and leave the broad western
            # boards silver where prevailing winds have scoured them.
            boost = np.clip((x - 0.52) * 8, 0, 1)
            data *= (1 + 0.214 * boost - 0.103 * bell((y - 0.23) / 0.149))[..., None]
        save(name, data[:672] if name == "Door" else data, size)
    for name, col in [
        ("Larch", [158, 121, 95]),
        ("Trim", [94, 66, 49]),
        ("Fascia", [68, 54, 51]),
    ]:
        flat = (
            1
            + 0.096 * noise(77, 644)
            + 0.055 * noise(8, 52)
            + 0.086 * torn
            + 0.084 * grain
            + 0.09 * wave
        ) * shade
        wood = tint(
            scale(col, flat),
            scale(np.array(col) * 1.54, flat),
            0.2 * noise(45, 188) + np.clip(wear - 1.31, 0, 0.83),
        )
        save(name, wood[:500], (736, 288))
    # Growth rings on the projecting ends of the sawn purlins.
    grid(173)
    radius = np.hypot(x - 0.4, y - 0.57) + 0.018 * noise(5) + 0.0063 * noise(27)
    f = 1 + 0.126 * np.sin(196 * radius) + 0.139 * noise(136) + 0.059 * noise(11)
    crack = x - 0.4 + 0.53 * (y - 0.57) + 0.008 * noise(23)
    f *= 1 - 0.71 * bell(crack / 0.013) * np.clip((y - 0.481) * 8, 0, 1)
    save("Heart", [189, 131, 66] * f[..., None])


def reflection():
    # Hand-built ridge profile with a shaded ravine, snow patches, several
    # layers of pines and the highlights of frost collecting by the putty.
    grid(640, 496)
    t = x[0]
    hill = np.interp(
        t,
        [
            0,
            0.06,
            0.125,
            0.176,
            0.21,
            0.304,
            0.37,
            0.44,
            0.52,
            0.58,
            0.634,
            0.72,
            0.746,
            0.817,
            0.84,
            0.92,
            1,
        ],
        [
            0.48,
            0.53,
            0.47,
            0.5,
            0.466,
            0.57,
            0.596,
            0.535,
            0.61,
            0.45,
            0.48,
            0.54,
            0.605,
            0.57,
            0.55,
            0.62,
            0.51,
        ],
    )
    hill = (
        hill[None, :]
        + 0.02
        + 0.009 * noise(35, 1)
        + 0.005 * noise(154, 1)
        + 0.003 * noise(287, 1)
    )
    atmosphere = tint([71, 79, 96], [33, 41, 53], y)
    cloud = np.clip(
        0.44 * noise(4, 7)
        + 0.3 * noise(8, 12)
        + 0.12 * noise(18, 35)
        + 0.05 * noise(57)
        - 0.35,
        0,
        1,
    )
    atmosphere = tint(atmosphere, [158, 169, 178], cloud * 0.31)
    depth = hill - y
    ridge = noise(20, 13) * 0.33 + noise(61, 23) * 0.23 + noise(188, 123) * 0.19
    peaks = tint([47, 55, 65], [102, 113, 123], 0.81 - 6.35 * depth + ridge)
    rgb = tint(atmosphere, peaks, (depth + 0.003) * 170)
    for j in range(2):
        tree = Image.new("L", (width, height))
        draw = ImageDraw.Draw(tree)
        line = (
            (0.269 if not j else 0.186)
            + 0.080 * np.sin((x[0] * 1.27 + 0.23 * j) * tau)
            + 0.04 * noise(6, 1)[0]
        )
        draw.polygon(
            [(0, 0), (width, 0)]
            + [(i, line[i] * height) for i in range(width - 1, -1, -1)],
            fill=254,
        )
        for i in range(142 if not j else 37):
            xi = rng.integers(0, width)
            root = line[xi] * height
            h = rng.uniform(0.022, 0.119) * height * (1 if not j else 1.94)
            draw.line((xi, root + h, xi, root - h), fill=255, width=2)
            draw.line((xi, root - 0.068 * height, xi, root), fill=255, width=2)
            for v in np.linspace(0.016, 1.33, 22):
                w = h * (0.031 + 0.119 * v) * rng.uniform(0.56, 1.18)
                z = root + h - v * h
                draw.polygon(
                    [
                        (xi, z + 4),
                        (xi - w, z - w * 0.56),
                        (xi, z - 4),
                        (xi + w, z - w * 0.49),
                    ],
                    fill=255,
                )
        rgb = tint(rgb, ([28, 33, 39], [21, 23, 27])[j], np.asarray(tree) / 255 * 0.88)
    f = 1 + 0.043 * noise(193) + 0.046 * noise(width, height) + 0.024 * noise(171, 10)
    frost = (0.003 / (y + 0.01) + 0.002 / (x + 0.01) + 0.002 / (1.01 - x)) * (
        1 + noise(70) * 0.44
    )
    save(
        "Glass",
        tint(scale(rgb * np.float32([1.21, 1.399, 1.556]), f), [195, 209, 225], frost),
    )


def iron():
    grid(384, 288)
    pits = noise(101) + noise(width, height) * 0.52
    iron = 1 + 0.091 * noise(23) + 0.092 * pits + 0.063 * noise(49, 5)
    save("Iron", scale([64, 58, 58], iron))
    bare = scale(
        [92, 96, 103], 1 + 0.099 * pits + 0.058 * noise(8, 46) + 0.042 * noise(54)
    )
    rust = 0.26 * noise(21, 12) + 0.19 * pits + 0.15 * noise(45) - 0.584
    save("Zinc", tint(bare, [112, 61, 34], rust * 2.1))
    save(
        "Ice",
        scale([165, 186, 204], 1 + 0.21 * noise(36, 8) + 0.053 * pits),
        (112, 112),
    )
    grid(512)
    f = (
        1
        + 0.018 * noise(13, 9)
        + 0.026 * noise(38)
        + 0.033 * noise(118)
        + 0.069 * noise(399)
    )
    f -= 0.126 * np.clip(noise(82) + noise(183) * 0.55 - 1.26, 0, 1)
    save("Snow", scale([232, 238, 255], f))


def granite():
    grid(768, 512)
    fault = (
        x
        + 0.414 * y
        + 0.043 * noise(4)
        + 0.015 * noise(12)
        + 0.007 * noise(37)
        + 0.003 * noise(107)
    )
    fine = noise(width, height)
    grit = noise(241, 181)
    q = (
        1
        + 0.114 * noise(15, 11)
        + 0.11 * noise(34, 27)
        + 0.129 * noise(128, 88)
        + 0.263 * grit
        + 0.273 * fine
    )
    q += 0.194 * bell((fault - 0.73) / 0.015) - 0.32 * bell((fault - 0.697) / 0.006)
    q += 0.16 * bell((fault - 0.241) / 0.009) - 0.26 * bell((fault - 0.262) / 0.006)
    q *= 1 - 0.49 * np.clip(grit + 0.446 * fine - 1.12, 0, 1)
    save(
        "Granite",
        tint(
            scale([148, 139, 126], q),
            scale([106, 90, 78], q),
            0.442 + 0.34 * noise(7, 8),
        ),
    )
    save("Mortar", scale([48, 39, 36], q), (224, 164))


if __name__ == "__main__":
    lumber()
    reflection()
    iron()
    granite()
