import numpy as np
from numpy import cos, exp, pi, sin
from PIL import Image


def field(w, h, seed):
    rng = np.random.default_rng(seed)

    def noise(nx, ny=None):
        a = rng.standard_normal((ny or nx, nx)).astype("f")
        return np.asarray(Image.fromarray(a).resize((w, h), Image.Resampling.BICUBIC))

    v, u = np.mgrid[:h, :w].astype("f")
    return (u + 0.5) / w, (v + 0.5) / h, noise, rng


def mix(a, b, w):
    t = np.clip(w, 0, 1)[..., None]
    return a * (1 - t) + np.asarray(b, np.float32) * t


def bell(x, span):
    return exp(-((x / span) ** 2))


CANVAS, WEB, SAND = "Dusty canvas", "Olive webbing", "Settled grit"


def cloth():
    w, h = 1024, 1024
    u, v, n, _rng = field(w, h, 441)
    grit = n(w, h)
    m = n(30, 31)
    dirt = n(8, 7)
    dx = n(71, 83)
    warp = u + 0.0013 * m + 0.0006 * dx
    y = (v - 0.014) / 0.831
    t = (u - 0.5) / 0.39
    edge = abs(t)
    x = warp + 0.0018 * sin(26 * v)
    yy = y + 0.0013 * n(31, 28) + 0.00053 * grit
    # Alternating bundles and crossing weft under a few slubs.
    a = pi * 2 * (x * 143 + 0.046 * sin(48 * yy))
    b = pi * 2 * (yy * 109 + 0.044 * cos(54 * x))
    weave = 0.082 * cos(a) + 0.079 * cos(b) + 0.059 * cos(a / 2) * sin(b / 2) + 0.064 * grit
    tone = 1 + 0.026 * m + 0.022 * dx + 0.022 * dirt + 0.016 * n(121, 4) + weave
    # Diagonal folds radiate from each lifting point. Alternating ridges
    # and compressed troughs lean down into the full body.
    for j, run in enumerate((0.18, 0.39, 0.66, 1.09, 1.77)):
        l = 1 - edge - run * (1 - y) + 0.009 * sin(22 * y + j * 5 + 0.77 * np.sign(t))
        fade = bell(1 - y, 0.36 - 0.05 * j) * np.clip(1.18 - edge, 0, 1) * 3
        tone += fade * (0.145 * bell(l + 0.027, 0.031) - 0.277 * bell(l, 0.019))
    for j in range(7):
        loc = 0.024 + j * 0.044 + 0.17 * (1 - edge) + 0.007 * sin(19 * x + 3 * j) + 0.004 * m
        f = bell(1 - edge, 0.34) * (0.74 + 0.26 * cos(28 * x + 7 * j))
        tone += f * (0.086 * bell(y - loc + 0.011, 0.011) - 0.179 * bell(y - loc, 0.010))
    for j in range(3):
        crease = 1 - edge - 0.032 * j - 0.008 * sin(15 * yy + 1.7 * j) - 0.12 * (0.13 - y)
        tone += bell(y - 0.045, 0.1) * (0.17 * bell(crease + 0.017, 0.022) - 0.29 * bell(crease, 0.012))
    # Ground-in sand and sparse mottled stains.
    tone -= 0.32 * bell(y, 0.14) + 0.131 * bell(y - 0.097, 0.14) * np.clip(n(20) + 0.74 * m, 0, 1)
    tone -= 0.13 * np.clip(n(31, 22) + 0.52 * dirt + 0.48 * grit - 1.57, 0, 1)
    base = mix(np.float32([122, 106, 88]), [163, 148, 131], np.clip(0.82 * y + 0.22 + 0.11 * dirt, 0, 1))
    stripe = np.maximum(bell(yy - 0.725, 0.017) ** 2, bell(yy - 0.789, 0.017) ** 2)
    stripe = np.maximum(stripe, np.clip((0.017 - np.minimum(abs(yy - 0.725), abs(yy - 0.789))) * 390, 0, 1))
    base = mix(base, [83, 75, 67], stripe * (0.79 + 0.085 * dx))
    # Folded hem, running stitch and doubled side seams.
    tone -= 0.18 * bell(y - 0.952, 0.005) + 0.12 * bell(y - 0.995, 0.004)
    tone += 0.09 * bell(y - 0.961, 0.006)
    seam = abs(x - 0.5) - 0.389
    tone += 0.19 * bell(seam + 0.005, 0.0028) - 0.28 * bell(seam, 0.0024) - 0.136 * bell(seam - 0.009, 0.002)
    tone += 0.19 * bell(seam - 0.005, 0.0018) * (sin(yy * 709) > -0.08)
    tone += 0.15 * bell(y - 0.959, 0.0023) * (cos(x * 731) > -0.05)
    inside = (v - 0.863) / 0.132
    inner = (
        0.72
        + 0.29 * inside
        + 0.047 * m
        + 0.045 * dirt
        + 0.1 * grit
        + weave
        - 0.21 * bell(inside - 0.78, 0.025)
    )
    fabric = base * tone[..., None]
    fabric[v > 0.854] = (inner[..., None] * [151, 129, 107])[v > 0.854]
    return fabric


def tape():
    u, v, n, _r = field(128, 1024, 385)
    x = u + n(8, 17) * 0.002
    b = sin(2 * pi * 14 * x)
    t = (
        1
        + 0.142 * b
        + 0.077 * cos(2 * pi * 26 * x)
        + 0.065 * n(128, 1024)
        + 0.093 * cos(2 * pi * 201 * v)
        + 0.086 * n(18, 6)
    )
    t += 0.143 * bell(abs(x - 0.5) - 0.438, 0.026) - 0.21 * bell(abs(x - 0.5) - 0.404, 0.018)
    v = np.minimum(v, 1 - v)
    f = (v - 0.013) / 0.152
    stitch = bell(abs(x - 0.5) - 0.389, 0.011) + bell(v - 0.014, 0.0021) + bell(v - 0.165, 0.0021)
    stitch += bell(abs(x - 0.5) - abs(f - 0.5) * 0.79, 0.019)
    stitch = np.clip(
        stitch * (v < 0.167) * (v > 0.010) * (0.84 + 0.35 * sin(2 * pi * (124 * v + 8 * x))), 0, 1
    )
    return mix(t[..., None] * [81, 72, 62], [168, 147, 111], stitch)


def grit():
    u, v, n, r = field(512, 512, 127)
    t = 1 + 0.042 * n(16) + 0.074 * n(140) + 0.105 * n(512) + 0.034 * n(6)
    for _ in range(440):
        x, y = r.uniform(0.038, 0.96, 2)
        rad = r.uniform(0.002, 0.011)
        i, j = int(x * 512), int(y * 512)
        q = np.s_[j - 8 : j + 9, i - 8 : i + 9]
        a = (u[q] - x) / rad
        b = (v[q] - y) / (rad * 0.68)
        t[q] -= 0.242 * bell((a + 0.5) ** 2 + (b - 0.65) ** 2, 1.56)
        t[q] += np.where(a * a + b * b < 1, r.uniform(-0.25, 0.32) + 0.175 * b, 0)
    return t[..., None] * [143, 110, 77]


maps = {CANVAS: (cloth, 0.87, 0.12), WEB: (tape, 0.91, 0.115), SAND: (grit, 0.99, 0.11)}
