"""Procedural, original Alpine surface studies. Run once with system Python before build039.py."""

import random
from pathlib import Path

import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/top_mif_039")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(30239)
random.seed(30239)
u = random.uniform


def canvas(n):
    global N, x, y
    N = n
    y, x = np.mgrid[0:n, 0:n].astype("f") / n


def noise(w, h=None):
    a = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((N, N), Image.Resampling.BICUBIC))


def photo(name, rgb):
    im = Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))
    im.save(D / (name + ".jpg"), quality=87, subsampling=1)


def mix(a, b, k):
    return a + (np.float32(b) - a) * np.clip(k, 0, 1)[:, :, None]


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def exp(a):
    return np.exp(-a * a)


def grain():
    # Spruce knots deflect grain locally. Heartwood under UV-bleached fibres.
    t = x + 0.0022 * noise(9, 5) + 0.00087 * noise(28, 17) + 0.00047 * noise(65, 32)
    spots = 0
    for i in range(28):
        a, b = u(0.025, 0.975), u(0.01, 0.99)
        dx, dy = (x - a) / u(0.005, 0.013), (y - b) / u(0.008, 0.024)
        r2 = dx**2 + dy**2
        t += 0.006 * dx * np.exp(-0.19 * r2)
        spots = spots + np.exp(-0.52 * r2) * (-0.38 - 0.15 * np.cos(11 * np.sqrt(r2)))
    base = noise(142, 9)
    rings = np.sin(t * 1120 + 0.65 * base + 0.7 * noise(6, 10))
    g = (
        0.103 * rings
        + 0.046 * np.sin(t * 2920 + 0.7 * base)
        + 0.064 * noise(315, 25)
        + 0.116 * base
        + 0.056 * noise(32, 6)
        + 0.055 * noise(N)
        + 0.046 * noise(494, 83)
        + spots
    )
    g -= np.maximum(0, noise(302, 12) - 1.36) * 0.26
    base = 1 + g
    wood = mix(
        tone((137, 89, 52), base),
        tone((140, 119, 106), base),
        0.39 + 0.35 * noise(19, 7) + noise(70, 12) * 0.15,
    )
    # Bleached splinters, hairline shakes and pockets of exposed resin.
    fissure = noise(387, 19) + 0.41 * noise(246, 9) + 0.24 * noise(N)
    wood *= np.clip(1 - 0.43 * np.maximum(fissure - 1.48, 0), 0.37, 1)[:, :, None]
    wood = mix(
        wood,
        (195, 170, 140),
        noise(144, 32) * 0.41 + noise(308, 96) * 0.31 + 0.21 * noise(N) - 0.75,
    )
    # Blend along the timber grain across repeat boundaries.
    band = int(N * 0.052)
    other = wood[N - band : N].copy()
    wood[:band] = mix(wood[:band], other, (1 - y[:band] * N / band) ** 2)
    return wood


def planks(w):
    i = (x * 22).astype(int)
    t = (x * 22 + 0.009 * noise(34, 13) + 0.003 * noise(125, 136)) % 1
    nc = rng.uniform(0.78, 1.15, 22)[i]
    a = (
        1
        - 0.79 * exp((t - 0.016) / 0.036)
        + 0.35 * exp((t - 0.076) / 0.029)
        - 0.42 * exp((t - 0.978) / 0.037)
    )
    a *= 1 - 0.17 * exp((t - 0.03) / 0.12)
    for v in [0.055, 0.52, 0.94]:
        r = np.hypot(
            ((t - 0.18 + 0.023 * noise(10, 4)) % 0.67 - 0.012) / 0.031,
            (y - v + 0.002 * noise(15, 6)) / 0.0033,
        )
        a *= 1 - 0.69 * exp(r)
    return w * (nc * a)[:, :, None]


def patinated():
    # Lengthwise rolled mill finish with galvanic freckles, oxide pits and a
    # machined edge. Rivet heads are registered to the strap UV layout.
    canvas(384)
    pores = noise(235, 198) + noise(108, 76) * 0.43 + noise(N) * 0.55
    cloud = (
        noise(13, 11) * 0.078
        + noise(89, 16) * 0.058
        + noise(142, 68) * 0.052
        + noise(N) * 0.092
    )
    streak = 1 + cloud + 0.069 * noise(213, 17)
    pits = np.maximum(0, pores - 1.55) + np.maximum(
        0, noise(39, 41) + pores * 0.51 - 1.79
    )
    for name, c in [
        ("Iron", (54, 55, 61)),
        ("Spun", (131, 133, 134)),
        ("Marine", (98, 136, 164)),
        ("Coal", (27, 32, 36)),
    ]:
        albedo = mix(tone(c, streak), tone((133, 83, 46), streak), 0.72 * pits)
        albedo = mix(albedo, (195, 195, 191), -pores - 2.17)
        photo(name, albedo)
    # The rim receives bright machined edges and a dull groove shadow. Keep this
    # palette separate from the exterior sheaves, which are in full daylight.
    collar = (0.26 + 0.74 * streak) * (
        1 + 0.021 * noise(30, 59) + 0.034 * noise(58, 86)
    )
    photo(
        "Bearing",
        mix(tone((83, 85, 90), collar), tone((131, 94, 69), streak), 0.41 * pits),
    )
    f = (
        streak
        + 0.32 * exp((y - 0.943) / 0.032)
        - 0.33 * exp((y - 0.854) / 0.059)
        - 0.18 * exp((y - 0.079) / 0.077)
    )
    enamel = mix(tone((67, 161, 231), f), tone((142, 115, 93), f), 0.49 * pits)
    lip = exp((y - 0.941) / 0.023) + 0.38 * exp((y - 0.059) / 0.019)
    flange = mix(enamel, tone((183, 186, 181), f), lip)
    for i in range(3):
        dx = (x - (i + 0.5) / 3) * 18
        dy = y - 0.53
        r = np.hypot(dx, dy)
        flange *= 1 - 0.49 * exp(r / 0.173)[:, :, None]
        flange = mix(
            flange,
            tone((191, 188, 176), streak - 0.33 * np.sin(np.arctan2(dy, dx))),
            (r < 0.083),
        )
    photo("Flange", flange)
    # Bolt plates placed above the post shoes and bolted to the trestle.
    k = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    sheet = tone(
        (87, 87, 92), streak - 0.56 * exp(k / 0.017) + 0.44 * exp((k - 0.025) / 0.009)
    )
    sheet = mix(sheet, tone((128, 83, 50), streak), 0.67 * pits)
    for i in [0.178, 0.822]:
        for j in [0.148, 0.852]:
            r = np.hypot(x - i, y - j)
            sheet *= 1 - 0.47 * exp(r / 0.139)[:, :, None]
            q = np.arctan2(y - j, x - i)
            hexagon = r * np.cos((q + np.pi / 6) % (np.pi / 3) - np.pi / 6)
            sheet = mix(
                sheet,
                tone(
                    (153, 151, 145),
                    streak - 0.37 * np.sin(q) - 0.23 * exp((r - 0.076) / 0.019),
                ),
                (r < 0.099),
            )
            sheet = mix(
                sheet,
                tone(
                    (129, 126, 121),
                    streak - 0.26 * np.sin(q) - 0.35 * exp((hexagon - 0.052) / 0.007),
                ),
                hexagon < 0.061,
            )
    photo("Plate", sheet)
    # Twisted haul rope, transverse to the direction of the U coordinate.
    strand = (x * 10 + y * 7) % 1
    rope = (
        streak
        - 0.52 * exp((strand - 0.092) / 0.086)
        + 0.33 * exp((strand - 0.408) / 0.14)
    )
    photo("Rope", tone((81, 84, 86), rope))


def masonry():
    canvas(448)
    light = (
        noise(11) * 0.095
        + noise(38) * 0.084
        + noise(107) * 0.089
        + noise(222) * 0.064
        + noise(N) * 0.076
    )
    f = 1 + light
    photo("Footing", tone((104, 97, 92), f + 0.06 * noise(202, 8)))


def glazing():
    canvas(448)
    haze = noise(16) * 0.061 + noise(85) * 0.046 + noise(N) * 0.038
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    fir = 0.49 + 0.044 * noise(9, 1) + 0.025 * noise(51, 2) + 0.067 * noise(105, 3)
    sky = mix(
        tone((42, 65, 95), 0.91 + haze),
        tone((27, 44, 65), 1 + haze * 1.5),
        (y - fir) * 26,
    )
    # Faint workshop reflections, a partial dusty sill, winter condensation.
    frost = noise(22, 17) * 0.23 + noise(104) * 0.209 + noise(433) * 0.18
    sky = mix(
        sky, (108, 119, 129), haze + 0.04 + frost * 0.17 + exp((y - 0.93) / 0.08) * 0.28
    )
    sky *= 1 - 0.49 * exp(edge / 0.042)[:, :, None]
    m = np.minimum(abs(x - 0.5), abs(y - 0.5))
    trim = tone((84, 62, 43), 1 + haze + 0.28 * exp((m - 0.018) / 0.003))
    sky = mix(sky, trim, (0.022 - m) * 340)
    sky = mix(sky, (205, 219, 229), (y - 0.951 + frost * 0.024) * 85)
    photo("Glazing", sky)


def walkway():
    canvas(384)
    f = 1 + 0.06 * noise(12) + 0.07 * noise(146) + 0.11 * noise(N)
    u = (x * 19 + y * 19) % 1
    v = (x * 19 - y * 19) % 1
    r = np.minimum(u, 1 - u)
    q = np.minimum(v, 1 - v)
    f *= (
        1
        - 0.43 * exp(r / 0.12)
        - 0.39 * exp(q / 0.115)
        + 0.28 * exp((u - 0.153) / 0.064)
        + 0.27 * exp((v - 0.159) / 0.065)
    )
    f *= 1 + 0.27 * exp((x - 0.035) / 0.009) + 0.27 * exp((x - 0.962) / 0.009)
    frost = (
        noise(9) * 0.23
        + noise(39) * 0.12
        + noise(201) * 0.15
        + 0.61 * exp(np.minimum(x, 1 - x) / 0.107)
        - 0.37
    )
    photo("Grating", mix(tone((133, 131, 140), f), tone((190, 204, 214), f), frost))


def shed():
    canvas(1024)
    w = grain()
    photo("Fir", w * np.float32([0.871, 0.828, 0.777]))
    photo("Dark", planks(w) * np.float32([0.735, 0.887, 0.98]))
    # Juniper enamel has chipped down to silvered wood at wet joints.
    t = x * 24 + 0.011 * noise(64, 8) + 0.004 * noise(384, 57)
    q = t % 1
    split = (
        1
        - 0.73 * exp((q - 0.022) / 0.041)
        + 0.24 * exp((q - 0.093) / 0.037)
        - 0.26 * exp((q - 0.946) / 0.074)
    )
    grey = w.mean(axis=2)
    core = tone(
        (53, 66, 61),
        0.47 + grey * 0.0048 + 0.105 * noise(92, 9) + 0.062 * noise(420, 55),
    )
    core *= rng.uniform(0.78, 1.14, 24)[(x * 24).astype(int)][:, :, None]
    scuff = (
        noise(315, 42) + 0.52 * noise(72, 12) + 0.35 * noise(811, 217) + 0.22 * noise(N)
    )
    scuff += 0.89 * exp((q - 0.084) / 0.088) + 0.89 * exp((1 - y) / 0.13)
    graincoat = mix(core, w * 1.03, (scuff - 2.15) * 1.77)
    graincoat *= split[:, :, None]
    for row in [0.054, 0.525, 0.951]:
        r = np.hypot((q - 0.16) / 0.04, (y - row) / 0.0019)
        graincoat *= 1 - 0.88 * exp(r)[:, :, None]
    photo("Pine", graincoat)
    canvas(480)
    scale = 1 + noise(14, 16) * 0.085 + 0.06 * noise(204, 70) + noise(N) * 0.097
    wear = noise(82, 57) + 0.63 * noise(338, 201) + 0.53 * noise(17, 8)
    for name, col in [("Frame", (72, 91, 78)), ("Yellow", (255, 199, 19))]:
        field = mix(tone(col, scale), tone([104, 72, 49], scale), (wear - 1.66) * 1.61)
        photo(name, field)
    canvas(768)
    drift = (
        1
        + 0.029 * noise(17)
        + 0.034 * noise(34)
        + 0.037 * noise(94)
        + 0.032 * noise(194)
        + 0.04 * noise(530)
    )
    photo("Snow", tone((238, 244, 255), drift))


shed()
masonry()
patinated()
glazing()
walkway()
