"""Procedural alpine clapboard, sawn patches, shutter metal and a reflected ridgeline."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

OUT = Path("/home/siduck/ssd/tmp/patrol_mif_025")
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
    silver = tint(
        scale([108, 108, 95], f), scale([185, 145, 96], f), 0.48 * noise(36, 117) + 0.12
    )
    base = tint(
        scale([44, 63, 55], f), scale([58, 64, 58], f), 0.51 + 0.31 * noise(14, 51)
    )
    wood = tint(base, silver, (wear - 1.475) * 1.53)
    # Nail rows. Sparse salty blooms, chipped rims, rust bleeds below.
    for j in range(7):
        d = (
            (x - 0.049 - 0.15 * j)
            + 0.001 * grain
            + rng.uniform(-0.003, 0.003, 24)[board]
        ) / 0.00219
        e = (row - 0.295 + rng.uniform(-0.089, 0.09, 24)[board]) / 0.047
        r = np.hypot(d, e)
        wood = tint(wood, scale([114, 87, 60], f), bell((r - 0.82) / 0.616) * 0.48)
        wood = scale(
            wood,
            1
            - 0.52 * bell(r / 0.7)
            + 0.42 * bell((r - 0.965) / 0.255) * np.clip(e, 0, 1),
        )
    # Sawn edges and the contact line at the lap.
    edge = row + 0.014 * torn + 0.009 * fine
    rim = (
        1
        - 0.43 * bell((edge - 0.909) / 0.123)
        - 0.28 * bell((edge - 0.045) / 0.045)
        + 0.162 * bell((edge - 0.131) / 0.045)
    )
    trim = tint(wood, scale([116, 126, 106], f), 0.46 * bell((edge - 0.12) / 0.069))
    # Greater silvery wear on the north/east faces and near grade.
    # Leave long horizontal chips and intermittent fragments of undercoat.
    scars = (
        noise(19, 420) * 0.85
        + noise(7, 119) * 0.32
        + noise(174, 402) * 0.37
        + 0.32 * fine
    )
    scar = np.clip((scars - 1.548) * 1.88, 0, 0.88)
    dry = tint(trim, scale([153, 146, 128], f), scar)
    south = scale(dry, rim)
    north = scale(dry * np.float32([1.272, 1.21, 1.18]), rim)
    save("Siding", np.vstack([south, north]), (1024, 2016))

    # The door planks, posts and fascia share the sawmill's tooth spacing.
    # Grain runs horizontally in all generated strips, then follows each beam.
    def swatch(name, colour, bleach, rate=1, dim=(800, 272)):
        panel = scale(colour, f[:399])
        if name == "Vermilion":
            t = y[:399] / y[398, 0]
            edge = np.minimum(t, 1 - t)
            reveal = 1 - 0.48 * bell(edge / 0.073) + 0.105 * bell((edge - 0.119) / 0.032)
            panel = scale(colour, reveal * (0.395 + 0.605 * f[:399]))
        panel = tint(panel, scale(bleach, f[:399]), (wear[:399] - 1.45) * rate)
        if name == "Vermilion":
            # Separate light exposure for the deeply set uprights and lintel.
            # Both keep the contact strip of the recessed opening.
            jamb = panel * np.float32([1.157, 1.185, 1.196])
            panel = np.vstack([panel * np.float32([1.044, 1.009, 1.016]), jamb])
        if name == "Tread":
            # Three brushed lengths in the second strip of this same atlas.
            # Windrows fade into wet wood and a scuff at the nosing.
            u = x[:399]
            v = y[:399] / y[398, 0]
            scatter = fine[:399] * 0.016 + 0.018 * torn[:399] + 0.013 * grain[:399]
            margin = 0.029 + 0.096 * v + 0.023 * np.sin(21 * v + 4 * u)
            spill = np.clip((margin - np.minimum(u, 1 - u) + scatter) * 19, 0, 1)
            slush = np.clip(
                (0.044 - np.abs((v * 3 + 0.5) % 1 - 0.5) + scatter) * 8, 0, 0.41
            )
            heel = bell((u - 0.518) / 0.31) * bell((v - 0.21) / 0.276)
            powder = scale([214, 222, 228], 1 + 0.097 * fine[:399] + 0.084 * torn[:399])
            wet = scale(panel, 0.956 + heel * 0.346)
            swept = tint(wet, powder, spill + slush * 0.77)
            panel = np.vstack([panel, swept])
            dim = (672, 512)
        save(name, panel, dim)

    swatch("Fir", [57, 68, 60], [141, 122, 95], 1.32)
    swatch("Spruce", [59, 71, 58], [174, 157, 120], 1.36)
    swatch("Sash", [101, 104, 90], [180, 164, 142], 1)
    swatch("Vermilion", [178, 75, 69], [217, 169, 112], 0.91, (672, 182))
    swatch("Tread", [66, 58, 52], [147, 119, 83], 1.18, (672, 288))
    swatch("Door", [48, 57, 51], [105, 112, 92], 0.84)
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
                w = h * (0.025 + 0.119 * v) * rng.uniform(0.56, 1.18)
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
    save("Glass", tint(scale(rgb, f), [195, 209, 225], frost))


def iron():
    grid(384, 288)
    pits = noise(101) + noise(width, height) * 0.52
    iron = 1 + 0.17 * noise(23) + 0.092 * pits + 0.063 * noise(49, 5)
    save("Iron", scale([46, 49, 55], iron))
    bare = scale(
        [119, 122, 126], 1 + 0.099 * pits + 0.058 * noise(8, 46) + 0.042 * noise(54)
    )
    rust = 0.26 * noise(21, 12) + 0.19 * pits + 0.15 * noise(45) - 0.584
    save("Zinc", tint(bare, [112, 61, 34], rust * 2.1))
    save(
        "Ice",
        scale([165, 186, 204], 1 + 0.21 * noise(36, 8) + 0.053 * pits),
        (112, 112),
    )
    grid(512)
    # Raked crust on the windward edge. Pale, less broken snow remains
    # farther up the roof. The lower 30% is unwrapped around the fascia.
    grain = noise(499)
    ridges = noise(31, 47) + 0.62 * noise(79, 161) + 0.39 * noise(182, 302)
    gy, gx = np.gradient(np.abs(ridges))
    rough = 0.12 * noise(19, 29) + 0.16 * noise(68) + 0.19 * grain + 0.32 * (gy - 0.51 * gx)
    weathering = np.clip((0.25 - y) * 6, 0, 1)
    f = 1.088 + (0.68 + 0.64 * weathering) * rough
    f -= 0.57 * np.clip(0.64 - abs(ridges) + 0.24 * grain, 0, 1) * (0.46 + weathering)
    f -= 0.228 * bell((y - 0.035 + 0.017 * ridges) / 0.034)
    save("Snow", scale([235, 241, 255], f))


if __name__ == "__main__":
    lumber()
    reflection()
    iron()
