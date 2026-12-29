from pathlib import Path

import numpy as np
from PIL import Image

from layout021 import EXPOSED, FAR, NEAR, SHELVES

OUT = Path("/home/siduck/ssd/tmp/logs_mif_021")
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(2179)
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


def rounds():
    # One crosscut for each end of the fifteen stems and two runners.
    grid(208)
    mosaic = np.zeros((6 * height, 6 * width, 3), "f")
    for i in range(36):
        a, b = (x - 0.5) / 0.47, (y - 0.5) / 0.47
        u = rng.uniform
        px, py = u(-0.133, 0.133, 2)
        dx, dy = a - px, b - py
        theta = np.arctan2(dy, dx)
        rho = np.hypot(dx, dy)
        fine = noise(width, height)
        grain = noise(89)
        eccentric = rho * (
            1
            + 0.016 * np.sin(theta * 3 + 1.32 * i)
            + 0.011 * np.cos(5 * theta + 0.94 * i)
        )
        eccentric += 0.009 * noise(6) + 0.004 * noise(23) + 0.0035 * fine
        phase = (
            eccentric * u(13.5, 18.8) + 0.18 * np.sin(13 * rho) + 0.28 * noise(5)
        ) % 1
        early = bell((phase - 0.28) / 0.119)
        dark = bell((phase - 0.083) / 0.114)
        # Medullary rays and arcs of tooth scoring cross the annual rings.
        direction = u(0, tau)
        saw = dx * np.cos(direction) + dy * np.sin(direction) + 0.136 * rho * rho
        rays = np.sin(124 * theta + 0.5 * noise(34))
        marks = np.sin(saw * 231 + 0.56 * noise(6))
        f = (
            1
            + 0.126 * early
            - 0.295 * dark
            + 0.052 * marks
            + 0.029 * rays
            + 0.099 * fine
            + 0.052 * grain
        )
        f += 0.042 * noise(6) + 0.029 * noise(19)
        wet = noise(5) * 0.33 + 0.32 * noise(24) + 0.16 * fine
        brightness = [
            0.961,
            1.023,
            1.0,
            0.936,
            1.005,
            1.038,
            0.982,
            1.115,
            1.024,
            1.052,
            1.025,
            0.962,
            0.989,
            1.014,
            1.049,
            0.932,
            0.916,
        ]
        value = brightness[(i // 2) % 17] * u(0.997, 1.015)
        colour = tint(
            scale([177, 111, 62], f),
            scale([200, 141, 87], f),
            0.238 + 0.37 * rho + 0.092 * wet + 0.13 * noise(4),
        )
        # The wash on this particular cut changes with exposure to moisture.
        colour = tint(colour, scale([138, 87, 51], f), np.maximum(0.9 * wet - 0.555, 0))
        colour *= np.float32([value, value**1.46, value**1.95])
        # Rain darkens the lowest cut, while the protected central
        # crosscuts retain the honey colour of dry wood.
        grade = [
            (0.936, 0.95, 0.946),
            (0.966, 1.025, 1.095),
            (0.978, 0.992, 0.96),
            (0.991, 1.115, 1.31),
            (0.978, 0.98, 0.954),
            (0.996, 1.012, 1.0),
            (0.942, 0.98, 1.0),
            (0.997, 1.025, 0.987),
            (1.028, 1.09, 1.147),
            (0.973, 0.986, 0.946),
            (0.969, 0.98, 0.928),
            (0.951, 0.957, 0.925),
            (0.972, 1.043, 1.13),
            (0.964, 0.992, 0.979),
            (0.993, 1.02, 0.98),
            (0.91, 0.86, 0.79),
            (0.92, 0.87, 0.79),
        ]
        colour *= np.float32(grade[(i // 2) % 17])
        radial = np.zeros_like(x)
        for j in range(rng.integers(7, 14)):
            angle = u(0, tau)
            reach = dx * np.cos(angle) + dy * np.sin(angle)
            cross = dy * np.cos(angle) - dx * np.sin(angle)
            start, end = (
                (u(-0.004, 0.04), u(0.38, 1.12)) if j < 4 else (u(0.29, 0.814), 1.21)
            )
            broad = u(0.005, 0.012) if j < 5 else u(0.003, 0.008)
            widthfield = np.clip((reach - start) * 7, 0.1, 1.0) * np.clip(
                (end - reach) * 11, 0.15, 1.0
            )
            track = (
                cross
                + 0.004 * noise(13)
                + 0.0027 * noise(75)
                + 0.011 * np.sin(10 * reach + j) * np.maximum(reach, 0)
            )
            depth = np.clip((reach - start) * 36, 0, 1) * np.clip(
                (end - reach) * 32, 0, 1
            )
            radial = np.maximum(radial, bell(track / (widthfield * broad)) * depth)
        colour = scale(colour, 1 - 0.684 * radial - 0.41 * bell(rho / 0.024))
        # A narrow torn cambium band separates the exposed sapwood from
        # the rough, dark bark. The UV boundary lies at a unit radius.
        r = np.hypot(a, b) + 0.011 * noise(29) + 0.009 * noise(79) + 0.006 * fine
        colour = scale(
            colour,
            1 + 0.086 * bell((r - 0.821) / 0.081) - 0.31 * bell((r - 0.9) / 0.023),
        )
        rim = scale([72, 42, 24], 1 + 0.27 * noise(32) + 0.3 * noise(156) + 0.14 * fine)
        rim = tint(
            rim, [155, 94, 48], np.clip(0.5 * noise(35) + 0.32 * grain, 0, 1) * 0.65
        )
        colour = tint(colour, rim, (r - 0.902) * 92)
        v, h = divmod(i, 6)
        mosaic[v * height : (v + 1) * height, h * width : (h + 1) * width] = colour
    save("Sapwood", mosaic, (1056, 1056))


def scales(xx, yy, w, h):
    seeds = rng.uniform(0.048, 0.952, (w + 8, h + 8, 3)).astype("f")
    nearest = second = np.full(x.shape, 322, "f")
    variation = np.zeros_like(x)
    gx = np.floor(xx).astype("i")
    gy = np.floor(yy).astype("i")
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            p, q, t = seeds[(gx + a) % (w + 8), (gy + b) % (h + 8)].transpose(2, 0, 1)
            d = np.hypot(xx - gx - a - p, yy - gy - b - q)
            variation = np.where(d < nearest, t, variation)
            second = np.minimum(second, np.maximum(d, nearest))
            nearest = np.minimum(nearest, d)
    return second - nearest, variation


def wrapped_scales(body):
    # Reserve a unique UV strip for each of the six exposed stems. Build
    # frost grains into the bark near the footprints of the sculpted snow.
    grid(528, 800)
    mosaic = np.zeros((2 * height, 4 * width, 3), "f")
    for tile in range(8):
        u, v = (x - 0.01) / 0.98, (y - 0.01) / 0.98
        if tile in (1, 3, 4, 7):
            v = 1 - v
        if tile in (2, 3, 5, 7):
            u = 1 - u
        a = [0.052, 0.27, 0.003, 0.156, 0.259, 0.069, 0.23, 0.04][tile]
        b = [0.116, 0.029, 0.048, 0.01, 0.185, 0.069, 0.059, 0.098][tile]
        px = (
            a + u * 0.725 + 0.0037 * noise(9, 12) + 0.001 * noise(42, 53)
        ) * body.shape[1]
        py = (b + v * 0.797 + 0.0038 * noise(9, 14)) * body.shape[0]
        timber = body[py.astype("i") % body.shape[0], px.astype("i") % body.shape[1]]
        timber = scale(
            timber, 0.903 + 0.041 * noise(34, 42) + 0.073 * noise(width, height)
        )
        timber *= np.float32([0.98, 0.988, 0.956])
        # Broad, silvered scales on the most exposed crowns.
        if tile in (4, 5):
            az = (
                tau
                * ((x - 0.01) / 0.98 - (0.25 if tile % 2 else 0.75))
                * (1 if tile % 2 else -1)
            )
            winter = bell((az - 1.24) / 0.389) * 0.165 + 0.073
            timber = scale(timber, (1 + winter))
        if tile < 6:
            i = EXPOSED[tile]
            y_metres = NEAR[i] + ((y - 0.01) / 0.98) * (FAR[i] - NEAR[i])
            azimuth = (
                tau
                * ((x - 0.01) / 0.98 - (0.25 if tile % 2 else 0.75))
                * (1 if tile % 2 else -1)
            )
            # Positive angles face outwards from the pile. Snow settles
            # in the sheltered side of the joint and melts on the outside.
            centre = 0.208 if i > 10 else -0.174
            footing = np.full(x.shape, -4, "f")
            for log, y0, y1 in SHELVES:
                if log != i:
                    continue
                length = (y_metres - (y1 + y0) * 0.5) / ((y1 - y0) * 0.58)
                widthrad = 0.54 if i > 10 else 0.474
                layer = 1.0 - np.hypot(length, (azimuth - centre) / widthrad)
                footing = np.maximum(footing, layer)
            sparkle = noise(width, height)
            melt = (
                footing
                + 0.115 * noise(36, 24)
                + 0.083 * noise(119, 71)
                + 0.068 * noise(229, 198)
                + 0.122 * sparkle
            )
            fog = bell((azimuth + 0.08) / 0.73) * (0.134 + 0.079 * noise(31, 19))
            timber = tint(timber, [157, 154, 155], fog)
            ice = scale([210, 220, 235], 0.97 + 0.085 * sparkle + 0.028 * noise(143))
            timber = tint(timber, ice, (melt + 0.045) * 6.64)
            timber = tint(timber, ice, (footing + 0.26) * np.clip(sparkle - 1.15, 0, 1))
        else:
            # Snow crystals spilled from the two valleys framing each of
            # the interior crown logs. Vary melt along their saw-cut length.
            az = tau * ((x - 0.01) / 0.98 - (0.25 if tile % 2 else 0.75))
            rad = np.abs(az)
            drift = 1.0 - np.abs(rad - 0.707) / 0.326
            drift -= np.clip(np.abs(y - 0.5) - 0.378, 0, 1) * 10.0
            sparkle = noise(width, height)
            texture = 0.22 * noise(34, 15) + 0.16 * noise(101, 87) + 0.12 * sparkle
            ice = scale([210, 218, 234], 0.974 + 0.071 * sparkle)
            timber = tint(timber, ice, (drift + texture) * 4.75)
        a, b = divmod(tile, 4)
        mosaic[a * height : (a + 1) * height, b * width : (b + 1) * width] = timber
    save("Scales", mosaic, (1792, 1408))


def bark():
    # A continuous rolled bark map. Almost horizontal shelves on the side
    # elevations are interrupted by flakes, curled lips and exposed resin.
    grid(1024, 1408)
    fine = noise(width, height)
    xx = (
        x
        + 0.007 * noise(12, 7)
        + 0.0026 * noise(47, 38)
        + 0.0016 * noise(154, 102)
        + 0.0006 * noise(377, 251)
    )
    yy = y + 0.003 * noise(11, 9) + 0.0019 * noise(63, 42) + 0.001 * noise(110, 160)
    knots = []
    for j in range(17):
        u, v = rng.uniform(0.027, 0.974, 2)
        s = rng.uniform(0.007, 0.018)
        dx, dy = (x - u) / s, (y - v) / (s * 0.833)
        r = np.hypot(dx, dy)
        xx += 0.011 * dx * bell(r / 1.61)
        yy += 0.006 * dy * bell(r / 1.81)
        knots.append((u, v, s))
    split, shade = scales(xx * 28, yy * 14, 28, 14)
    grain, detail = scales(xx * 53 + 0.04 * noise(158), yy * 31, 53, 31)
    light = (
        1
        + 0.115 * noise(17, 9)
        + 0.087 * noise(76, 54)
        + 0.158 * noise(323, 313)
        + 0.183 * fine
        + 0.088 * noise(123, 156)
    )
    light *= 0.713 + 0.401 * shade + 0.19 * detail
    light *= 1 - 0.622 * bell(split / 0.063) + 0.255 * bell((split - 0.098) / 0.036)
    light *= 1 - 0.36 * bell(grain / 0.049) + 0.107 * bell((grain - 0.094) / 0.047)
    # Alternating silver weathered and exposed cinnamon-coloured scales.
    body = tint(
        scale([75, 56, 45], light),
        scale([110, 104, 102], light),
        0.59 + 0.31 * noise(28, 17) + 0.38 * (detail - 0.4),
    )
    resin = (
        0.49 * noise(62, 28) + 0.34 * noise(163, 82) + 0.14 * fine + 0.31 * shade - 0.65
    )
    body = tint(body, scale([141, 92, 58], light), resin * 0.775)
    rough = noise(507, 412)
    body = tint(
        body,
        [190, 150, 125],
        (rough + 0.61 * noise(243) + 0.37 * noise(88) - 2.16) * 0.92,
    )
    for u, v, s in knots:
        dx, dy = (x - u) / s, (y - v) / (s * 0.833)
        r = np.hypot(dx, dy) + 0.137 * noise(102, 132)
        angle = np.arctan2(dy, dx)
        knot = scale([103, 66, 38], 1 + 0.22 * np.sin(16 * r) + 0.22 * fine)
        knot = scale(
            knot,
            1
            - 0.71 * bell(r / 0.49)
            - 0.61 * bell((r - 0.818) / 0.12)
            + 0.41 * bell((r - 0.978) / 0.097),
        )
        knot = scale(knot, 1 - 0.46 * bell(np.sin(2 * angle) / 0.09))
        body = tint(body, knot, np.clip((1.18 - r) * 3.7, 0, 1) * 0.79)
    wrapped_scales(body)
    # Slightly darker smaller timber exposed to ground moisture.
    save("Skids", body[:, :400] * np.float32([0.986, 1.009, 1.006]), (320, 1024))
    grid(192)
    save(
        "Drift",
        scale(
            [246, 250, 255],
            1 + 0.018 * noise(10) + 0.031 * noise(33) + 0.042 * noise(179),
        ),
    )


if __name__ == "__main__":
    rounds()
    bark()
