"""Granite, wet cleavages, lichen, mica, quartz and crystalline snow."""

from pathlib import Path

import numpy as np
from PIL import Image

from strata035 import CUT

OUT = Path("/home/siduck/ssd/tmp/slab_mif_035")
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(734335)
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
    tex.save(OUT / (name + ".jpg"), quality=87, subsampling=1, optimize=False)


def speckle(w, h, tone, lichen=False):
    grid(w, h)

    def n(freq):
        return noise(max(2, int(freq * w / h)), freq)

    coarse = 0.72 * n(6) + 0.53 * n(14) + 0.42 * n(21)
    flakes = 0.77 * n(58) + 0.6 * n(103) + 0.45 * n(199)
    dust = n(h)
    quartz = 0.48 * n(83) + 0.61 * n(140) + 0.46 * n(296) + 0.45 * dust
    body = np.float32(tone) + scale([1, 1, 1], coarse * 17 + flakes * 27 + dust * 22)
    body += scale([10, 4, -4], n(22) + n(52) * 0.63)
    body = tint(body, [53, 50, 48], (0.657 - flakes - 0.963) * 1.65)
    body = tint(body, [204, 196, 185], (quartz - 0.642) * 1.14)
    body += scale([1, 1, 1], 11 * dust + 7 * n(122))
    # Streaks follow the foliation, with short secondary joints.
    line = y - 0.5 * x * w / h + 0.014 * n(9) + 0.006 * n(19) + 0.003 * n(53)
    joint = bell(np.sin(line * 13) / 0.065) * np.clip(n(8) + 0.36, 0, 1)
    body *= (1 - 0.455 * joint)[..., None]
    coverage = 0.85 * n(9) + 0.45 * n(35) + 0.32 * n(77) + 0.18 * dust
    patch = coverage - (0.61 if lichen else 1.63)
    body = tint(body, [64, 60, 51], (patch + 0.27) * 2.8)
    body = tint(body, [141, 146, 111], patch * 4)
    body = tint(
        body, [215, 152, 54], (patch + 0.29 * n(31) + 0.44 * n(102) - 0.75) * 2.5
    )
    body += scale([1, 1, 1], dust * 14 + n(116) * 8)
    return body


def cliff():
    body = speckle(2304, 448, [132, 123, 116])
    loc = x * len(CUT)

    def interp(j):
        return np.interp(
            loc, np.arange(len(CUT) + 1), [c[j] for c in CUT] + [CUT[0][j]]
        ).astype("f")

    z = y * 0.916 - 0.075
    jitter = noise(52, 9) * 0.008 + noise(133, 23) * 0.004 + noise(387, 62) * 0.003
    f = z - interp(3) + jitter
    upper = z - interp(4) - 0.160 + jitter
    wet = np.zeros_like(x)
    for at, w in [
        (1.6, 0.155),
        (3.19, 0.175),
        (4.24, 0.209),
        (5.72, 0.113),
        (7.15, 0.16),
        (8.31, 0.28),
        (10.72, 0.224),
        (12.56, 0.13),
        (13.46, 0.18),
    ]:
        run = loc - at + (z - 0.337) * (0.7 if at < 6 else -0.36) + jitter * 4.1
        wet += bell(run / (w * (0.53 + np.clip(z, 0, 0.5) * 1.55))) * (
            0.87 + 0.09 * noise(77, 6)
        )
    # The weathering follows the rivulets crossing the lip of the rock.
    rear = bell((loc - 12.1) / 1.44)
    toe = bell((loc - 1.52) / 1.42)
    root = 1 - 0.20 * bell(z / 0.09)
    shade = (1 - 0.64 * wet) * (1 - (0.224 - 0.19 * rear) * bell(f / 0.037))
    shade *= (1 - 0.22 * bell(upper / 0.075)) * root
    shade *= 0.814 + 0.36 * rear + 0.179 * toe + 0.02 * bell((loc - 7.6) / 0.76)
    body = (body * 0.81 + np.float32([21, 19, 17])) * shade[..., None]
    # Close-packed grains cling below the true snow edge, with clear patches
    # where the wind has scoured the shoulder.
    hem = (
        noise(58, 10) * 0.014
        + noise(165, 28) * 0.01
        + noise(542, 90) * 0.006
        + noise(1440, 240) * 0.002
    )
    snowline = upper + hem + 0.021 + 0.032 * noise(18, 4)
    body = tint(
        body,
        np.float32([197, 201, 210]) + scale([1, 1, 1], noise(1370, 232) * 13),
        (snowline + 0.005) * 207,
    )
    save("Granite", body)


def chips():
    a = speckle(624, 496, [119, 110, 100], True)
    save("Lichen", a * 0.727, (480, 384))
    a = speckle(320, 256, [119, 119, 121]) * 0.4 + np.float32([19, 19, 22])
    save("Flint", a, (224, 176))


def snow():
    grid(768, 512)
    a = (
        noise(12, 8) * 4
        + noise(32, 20) * 4.5
        + noise(95, 60) * 5
        + noise(262, 186) * 6
        + noise(768, 512) * 10
    )
    save("Snow", np.float32([214, 222, 238]) + scale([1.27, 1.14, 0.99], a), (544, 368))


cliff()
chips()
snow()
