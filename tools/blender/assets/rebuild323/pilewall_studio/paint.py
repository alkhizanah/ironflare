import numpy as np
from numpy import exp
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


PILES = "Rolled steel and soil"
BEAM = "Oxidized flanges"
SEAT = "Bearing plate"
POST = "Upright splice"


def shoring():
    # World-registered maps keep the tide line continuous across the folds.
    u, v, n, _r = field(1300, 1280, 245109)
    q = (u - 0.005) / 0.99 * 13
    course = (v - 0.006) / 0.988
    grit = n(1300, 1280)
    scab = n(370, 344)
    patina = n(124, 111)
    runs = n(290, 11)
    grain = n(41, 15)
    height = 0.114 + 0.029 * n(15, 3) + 0.026 * n(131, 9) + 0.012 * scab
    wear = np.clip(0.5 + (0.13 + height - course) * 3.2, 0, 1)
    chamfer = abs(q % 1 - 0.5)
    folds = bell(chamfer - 0.168, 0.019) + bell(chamfer - 0.333, 0.018)
    lock = bell(0.5 - chamfer, 0.031)
    shade = (
        1
        + 0.048 * grain
        + 0.055 * scab
        + 0.09 * grit
        + 0.073 * runs
        + 0.052 * patina
        + 0.225 * folds
        - 0.12 * lock
    )
    steel = shade[..., None] * np.array([78, 77, 77], dtype="f")
    oxide = (
        0.29 * scab
        + 0.28 * runs
        + 0.47 * patina
        + 0.36 * n(62, 51)
        + 0.29 * grit
        + 0.39 * folds
        - 0.9
        + 0.79 * wear
        + 0.40 * bell(course - 1, 0.21)
    )
    steel = mix(
        steel,
        (1 + 0.17 * grit + 0.15 * grain + 0.17 * scab)[..., None] * [126, 98, 76],
        np.clip(oxide * 1.3, 0, 0.88),
    )
    mud = np.clip((height - course + 0.025 * patina + 0.021 * grain + 0.06) * 7.0, 0, 1)
    crust = (0.96 + 0.193 * scab + 0.17 * grit + 0.15 * patina)[..., None] * [126, 102, 83]
    steel = mix(steel, crust, mud)
    steel *= (1 - 0.23 * bell(course, 0.079) - 0.16 * bell(course - 1, 0.021))[..., None]
    # Scraped webs show more exposed metal than the protected crowns.
    steel *= (1 + 0.177 * np.clip((chamfer - 0.157) * 6.1, 0, 1))[..., None]
    return steel


def rust(w, h, seed):
    _u, _v, n, _r = field(w, h, seed)
    a = n(w, h)
    b = n(w // 4, h // 4)
    d = n(w // 15, h // 15)
    e = n(w // 38, h // 44)
    steel = (1 + 0.11 * a + 0.07 * b + 0.027 * d + 0.031 * e)[..., None] * [122, 86, 65]
    steel = mix(
        steel,
        (1 + 0.195 * a + 0.072 * e)[..., None] * [160, 106, 69],
        np.clip(0.7 * b + 0.61 * d + 0.44 * e + 0.22 * a - 0.49, 0, 0.92),
    )
    return mix(
        steel,
        (1 + 0.16 * a)[..., None] * [84, 65, 48],
        np.clip(0.48 * b - 0.67 * d - 0.49 * e - 0.72, 0, 0.9),
    )


def bars():
    st = rust(1536, 512, 44811)
    _u, v, n, _r = field(1536, 512, 2457)
    f = abs((v * 4) % 1 - 0.5)
    trim = np.where(
        (v > 0.75)[..., None], np.float32([1.005, 1.127, 1.205]), np.float32([1.065, 1.107, 1.163])
    )
    trim *= (
        1
        + 0.17 * bell(f, 0.297)
        + 0.209 * bell(f - 0.405, 0.034)
        - 0.133 * bell(f - 0.318, 0.049)
        + 0.044 * n(312, 7)
    )[..., None]
    return st * trim


def heads(c, x, y, positions, rad):
    for px, py in positions:
        u = x - px
        v = y - py
        d = np.hypot(u, v) / rad
        c *= (1 - 0.64 * bell(np.hypot(u - 0.008, v + 0.014) / rad, 1.38))[..., None]
        c = mix(c, (1 - 0.36 * (u - v) / rad)[..., None] * [133, 102, 83], np.clip((1 - d) * 13, 0, 1))
        c += (43 * bell(d - 0.85, 0.105) * np.clip((v - u) / rad, 0, 1))[..., None]
    return c


def plate():
    a = rust(192, 192, 359)
    u, v, _n, _ = field(192, 192, 213)
    x, y = 0.41 * (u - 0.5), 0.435 * (v - 0.5)
    a *= (1.07 + 0.26 * bell(abs(x) - 0.187, 0.007) - 0.2 * bell(y + 0.19, 0.02))[..., None]
    return heads(a, x, y, [(x, z) for x in (-0.096, 0.096) for z in (-0.093, 0.093)], 0.045)


def posts():
    a = rust(256, 1152, 1519)
    u, v, _n, _ = field(256, 1152, 121)
    x, y = 0.344 * (u - 0.5), 2.68 * (v - 0.5)
    a *= (1.049 + 0.21 * bell(abs(x) - 0.155, 0.005) - 0.13 * bell(abs(x) - 0.134, 0.012))[..., None]
    return heads(a, x, y, [(x, z) for x in (-0.083, 0.083) for z in (-1.185, 1.075)], 0.039)


maps = {
    PILES: (shoring, 0.74, 0.135),
    BEAM: (bars, 0.84, 0.14),
    SEAT: (plate, 0.72, 0.19),
    POST: (posts, 0.78, 0.128),
}
