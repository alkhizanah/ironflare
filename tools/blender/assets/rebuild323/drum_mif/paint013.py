"""Paired cylindrical and radial maps for a spun-steel alpine fuel tank.

All stations are in metres except normalized coordinates on the small fittings.
Build once with system Python. No photographic source pixels are used.
"""

from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path("/home/siduck/ssd/tmp/drum_mif_013")
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(1306)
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


def zinc(strength=1, age=0):
    """Mottled galvanizing, warm soil, pits and narrow oxide trails."""
    f = (
        1
        + 0.048 * noise(8)
        + 0.079 * noise(55)
        + 0.085 * noise(163)
        + 0.087 * noise(width, height)
    )
    steel = scale([125, 121, 115], f * strength)
    salt = noise(48) + 0.82 * noise(153) + 0.49 * noise(width, height)
    dirt = np.maximum(0, noise(156, 8) - 0.76)
    steel = tint(steel, [83, 51, 27], 0.14 * dirt + 0.2 * age)
    chips = salt + 0.64 * dirt + age
    steel = tint(steel, [162, 100, 57], (chips - 2.11) * 0.89)
    return tint(steel, [59, 34, 23], (chips - 2.67) * 1.75)


def shell():
    grid(896, 1680)
    # Origin of the unwrap is directly under the tank. Keep the label
    # and graduations on the near quarter only.
    u = (x - 0.5) * 0.904
    v = (y - 0.25) * 2.048
    dist = np.minimum(abs(abs(u) - 0.17) - 0.021, 0.43 - abs(u))
    runoff = np.maximum(
        0, 0.52 * noise(155, 14) + 0.29 * noise(301, 28) + 0.35 * noise(52, 8)
    )
    hue = 0.55 * noise(8, 16) + 0.29 * noise(32, 63) + 0.33 * noise(63, 164)
    fleck = 0.072 * noise(332, 667) + 0.091 * noise(width, height)
    base = scale([36, 58, 47], 1 + 0.088 * hue + fleck + 0.069 * runoff)
    base = tint(base, [101, 87, 54], runoff * 0.21)
    # UV bleaching follows the exposed crown, leaving the underside deep green.
    fade = np.clip(-np.cos(y * tau), 0.0, 1.0) ** 0.7
    base = scale(base, 1 + 0.240 * fade) + np.float32([5.1, -2.2, -1.85])
    # Fractured paint, chip rims and iron bleeding through old enamel.
    spots = (
        noise(107, 206)
        + 0.82 * noise(236, 481)
        + 0.72 * noise(width, height)
        + 0.7 * runoff
        + 0.9 * bell(dist / 0.014)
    )
    base = tint(base, [153, 122, 72], (spots - 2.94) * 1.4)
    base = tint(base, [66, 38, 21], (spots - 3.67) * 2.2)
    base = tint(base, [177, 89, 42], (spots - 4.22) * 2.1)
    base = scale(base, 1 - 0.54 * bell(dist / 0.0075) - 0.12 * bell(dist / 0.031))
    # Chime: the steel wraps around onto the edge of the cylinder.
    e = abs(u)
    lip = zinc(1.04, 0.22)
    lip = scale(
        lip,
        0.92
        + 0.32 * bell((e - 0.448) / 0.002)
        - 0.38 * bell((e - 0.433) / 0.002)
        + 0.21 * bell((e - 0.436) / 0.0015)
        - 0.18 * bell((e - 0.452) / 0.002),
    )
    base = tint(base, lip, (e - 0.430) * 1250)
    # Painted dip marks and the old punched inspection tag.
    for j in range(13):
        mark = (
            (abs(v - 0.183 + 0.032 * j) < 0.00345)
            & (u > -0.37)
            & (u < -0.37 + (0.078 if j % 4 == 0 else 0.043))
        )
        base = tint(
            base, [211, 201, 175], mark * np.clip(0.8 + 0.09 * spots - 0.02 * j, 0, 1)
        )
    top = v + 0.036
    d = np.maximum(abs(u) - 0.096, abs(top) - 0.076)
    base = scale(base, 1 - 0.64 * bell((d + 0.001) / 0.006))
    plate = scale([185, 164, 133], 1 + 0.5 * fleck + 0.04 * hue)
    plate = tint(plate, [162, 74, 23], (top > 0.037) * 0.92)
    for j, width_mm in enumerate([143, 120, 135, 84]):
        line = (
            (abs(top - 0.022 + 0.021 * j) < 0.0039)
            & (u > -0.072)
            & (u < -0.072 + width_mm * 0.001)
        )
        plate = tint(plate, [59, 43, 33], 0.84 * line)
    plate = tint(
        plate, [65, 38, 26], (spots + 1.16 * bell((d + 0.005) / 0.007) - 1.66) * 0.74
    )
    nail = np.hypot(abs(u) - 0.085, abs(top) - 0.062)
    plate = tint(plate, [40, 28, 21], (nail < 0.005) * 1.0)
    plate = tint(plate, [185, 171, 150], (nail < 0.0027) * 0.98)
    base = tint(base, plate, (d < -0.003) * 1.0)
    # Small ice flecks trail off down the leeward side of the filler.
    flow = ((u + 0.022) / 0.159) ** 2 + ((v - 0.566) / 0.125) ** 2
    trail = (
        1.04
        - flow
        + 0.14 * noise(79, 135)
        + 0.14 * noise(225, 414)
        + 0.1 * noise(417, 760)
    )
    base = tint(base, [222, 226, 229], trail * 3.7)
    save("Enamel", base)


def metal():
    grid(720)
    r = np.hypot(x - 0.5, y - 0.5) * 0.69
    s = zinc(0.86, 0.12)
    shade = (
        1
        - 0.12 * (r / 0.3) ** 2
        + 0.14 * bell((r - 0.291) / 0.003)
        - 0.39 * bell((r - 0.303) / 0.005)
        + 0.31 * bell((r - 0.309) / 0.0025)
        + 0.48 * bell((r - 0.320) / 0.003)
        - 0.24 * bell((r - 0.329) / 0.002)
    )
    # Thin stamped bead just inside the rim, drawn oxide from the seam.
    seams = bell((r - 0.303) / 0.014) + bell((r - 0.33) / 0.005)
    s = tint(s, [120, 67, 37], seams * (0.34 + 0.32 * noise(181)))
    s = scale(s, shade * (1 + 0.019 * np.sin(r * 2023)))
    save("Dish", s * np.float32([0.834, 0.872, 0.91]))
    grid(128, 1280)
    q = np.minimum(x, 1 - x)
    hoop = zinc(1.21, 0.12)
    hoop = scale(hoop, 1 - 0.37 * bell(q / 0.061) + 0.25 * bell((q - 0.093) / 0.038))
    hoop *= np.float32([1.063, 1.101, 1.144])
    pitting = noise(10, 401) + 0.54 * noise(30, 800) + 0.42 * noise(width, height)
    hoop = tint(hoop, [89, 51, 29], (pitting - 1.63) * 0.88)
    save("Hoop", hoop, (64, 1024))
    grid(448)
    s = zinc(1, 0.19)
    save("Iron", s * 0.86)
    grid(512, 128)
    # Folded over edge, a blackened heel and four corner rivets in the catch pan.
    z = zinc(0.90, 0.36)
    z = scale(
        z,
        1
        - 0.48 * bell((y - 0.057) / 0.066)
        - 0.3 * bell((y - 0.911) / 0.024)
        + 0.25 * bell((y - 0.963) / 0.017),
    )
    for px in (0.043, 0.957):
        for py in (0.204, 0.786):
            d = np.hypot((x - px) * 5.1, y - py)
            z = scale(z, 1 - 0.66 * bell(d / 0.078) + 0.98 * bell(d / 0.033))
    save("Pan", z)
    grid(256)
    leather = scale([46, 40, 35], 1 + 0.052 * noise(34) + 0.109 * noise(256))
    ribs = (x * 16) % 1
    leather = scale(
        leather,
        1
        + (y > 0.5)
        * (0.52 * bell((ribs - 0.17) / 0.068) - 0.53 * bell((ribs - 0.34) / 0.081)),
    )
    save("Rubber", leather)
    save(
        "Frost",
        scale(
            [235, 240, 250],
            1 + 0.03 * noise(13) + 0.04 * noise(53) + 0.046 * noise(256),
        ),
    )


def nut(im, u, v, radius):
    a, b = (x - u) / radius, (y - v) / radius
    d = np.hypot(a, b)
    q = np.maximum(abs(a), 0.5 * abs(a) + 0.866025 * abs(b))
    fade = np.clip((1.36 - d) * 4, 0, 1)
    raised = 1 + 0.29 * b - 0.11 * a
    washer = scale(
        [135, 129, 119],
        raised * (1 - 0.57 * bell((d - 1.25) / 0.06) - 0.57 * bell((d - 0.91) / 0.105)),
    )
    washer = tint(washer, [36, 26, 18], (q < 0.9) * 0.79)
    cap = scale(
        [142, 137, 131],
        (1 + 0.14 * noise(127))
        * (1 + 0.36 * b - 0.26 * a)
        * (0.7 + 0.54 * bell((q - 0.67) / 0.089)),
    )
    washer = tint(washer, cap, (q < 0.82) * 1.0)
    return tint(im, washer, fade)


def hardware():
    grid(320)
    q = np.maximum(abs(x - 0.5), abs(y - 0.5))
    s = zinc(0.92, 0.41)
    s = scale(s, 1 - 0.4 * bell((q - 0.472) / 0.02) + 0.22 * bell((q - 0.449) / 0.013))
    save("Clamp", nut(s, 0.5, 0.5, 0.248), (160, 160))
    q = np.maximum(q, (abs(x - 0.5) + abs(y - 0.5)) * 0.7071)
    plate = zinc(0.96, 0.33)
    plate = scale(
        plate, 1 - 0.44 * bell((q - 0.468) / 0.015) + 0.35 * bell((q - 0.452) / 0.009)
    )
    for j in range(8):
        a = tau * (j + 0.5) / 8
        plate = nut(plate, 0.5 + 0.388 * np.cos(a), 0.5 + 0.388 * np.sin(a), 0.036)
    save("Cover", plate, (256, 256))


def timber():
    grid(864, 688)
    # Four actual faces of a checked spruce post, chosen separately for
    # each leg. The forged binding and wet end are kept at the same height.
    w = x + 0.0023 * noise(13, 6) + 0.00072 * noise(71, 33)
    knots = np.zeros_like(w)
    for a, b in rng.uniform(0.04, 0.94, (12, 2)):
        dx, dy = (x - a) / 0.015, (y - b) / 0.029
        d = np.hypot(dx, dy)
        w += 0.015 * dx * bell(d * 0.64)
        knots += (0.56 + 0.18 * np.sin(d * 18)) * bell(d * 1.3)
    f = (
        1
        + 0.098 * np.sin(w * 748 + 0.4 * noise(12))
        + 0.069 * np.sin(w * 1780)
        + 0.088 * noise(226, 13)
        + 0.075 * noise(55, 4)
        + 0.075 * noise(503, 101)
        + 0.083 * noise(width, height)
        - knots
    )
    wood = scale([117, 85, 56], f)
    wood = tint(wood, [161, 139, 111], 0.29 + 0.17 * noise(79, 9))
    cracks = np.maximum(0, noise(275, 14) + 0.39 * noise(468, 65) - 1.11)
    wood = scale(wood, np.clip(1 - 0.49 * cracks, 0.18, 1.0))
    for j in range(36):
        a, b = rng.uniform(0.004, 0.996, 2)
        t = x - a + 0.0012 * np.sin(29 * y + j) + 0.00058 * np.sin(84 * y + 2 * j)
        thick = 0.0014 * bell((y - b) / rng.uniform(0.055, 0.36))
        wood = scale(
            wood,
            1
            - 0.75 * bell(t / (thick + 0.00011))
            + 0.26 * bell((t - 0.002) / (thick + 0.00023)),
        )
    u = (x * 4) % 1
    edge = np.minimum(u, 1 - u)
    wood = scale(
        wood, 1 - 0.29 * bell(edge / 0.026) + 0.17 * bell((edge - 0.048) / 0.024)
    )
    wood *= np.float32([0.702, 0.728, 0.77])
    save("Rails", wood, (640, 512))
    post = scale(
        wood,
        1
        - 0.41 * bell((y - 0.005 + 0.026 * noise(48, 8)) / 0.20)
        - 0.24 * bell((y - 1) / 0.063),
    )
    h = abs(y - 0.507)
    post = scale(post, 1 - 0.43 * bell((h - 0.065) / 0.018))
    strap = scale(
        zinc(0.83, 0.47),
        1 - 0.43 * bell((h - 0.064) / 0.006) + 0.27 * bell((h - 0.055) / 0.004),
    )
    for j in range(4):
        strap = nut(strap, (j + 0.5) * 0.25, 0.507, 0.025)
    save("Posts", tint(post, strap, (h < 0.065) * 1.0))


if __name__ == "__main__":
    shell()
    metal()
    hardware()
    timber()
