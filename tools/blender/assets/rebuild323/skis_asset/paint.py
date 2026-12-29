"""A single grain-aligned sRGB trim atlas for the alpine skis. All art is synthesized."""

from random import Random
from PIL import Image
import numpy as np

rand = Random(526)
rng = np.random.default_rng(152030)


def field(w, h):
    global U, V, W, H
    W, H = w, h
    U, V = np.meshgrid(np.linspace(0, 1, w, dtype="f"), np.linspace(1, 0, h, dtype="f"))


def noise(x, y=None):
    n = rng.standard_normal((y or x, x), dtype=np.float32)
    return np.asarray(Image.fromarray(n).resize((W, H), Image.Resampling.BICUBIC))


def rgb(color, delta):
    return np.asarray(color, dtype="f") + delta[..., None]


def blend(a, b, alpha):
    t = np.clip(alpha, 0, 1)[..., None]
    return a * (1 - t) + b * t


def paint(name, x, y, col):
    tile = np.clip(col, 3, 253).astype("uint8")
    charts[name] = (x + 1, y + 1, W - 2, H - 2)
    atlas.paste(Image.fromarray(np.pad(tile, ((4, 4), (4, 4), (0, 0)), "edge")), (x - 4, y - 4))


def oak(base, boards=0):
    """Grain flows along U. Warp latewood around small knots and resin seams."""
    v = V + noise(5, 7) * 0.012 + noise(13, 18) * 0.003
    knots = np.zeros_like(V)
    for _ in range(10):
        x = rand.uniform(0.03, 0.98)
        y = rand.uniform(0.048, 0.948)
        a = (U - x) * rand.uniform(23, 60)
        b = (V - y) * (20 if boards else 11)
        d = np.hypot(a, b)
        knots += (-64 + np.cos(18 * d) * 31) * np.exp(-d * d * 2.4)
        v += b * np.exp(-d * d * 0.64) * (0.028 if boards else 0.071)
    splinters = noise(17, H) * 8 + noise(8, 64) * 9 + noise(4, 14) * 8 + noise(44, H) * 7
    waves = 8 * np.sin(v * H * 1.55 + noise(5, 19) * 3) + 4 * np.sin(v * H * 2 + noise(3, 17))
    grain = 0.9 * splinters + waves + knots + noise(W, H) * 12 + noise(19, 26) * 6
    splits = noise(22, 46) * 0.51 + noise(65, 82) * 0.63 + noise(W, H) * 0.47
    grain -= np.clip(splits - 1.13, 0, 1) * 45
    grain -= np.clip(noise(10, H) - 1.6, 0, 1) * 43
    if boards:
        t = (V + noise(12, 21) * 0.0009) * boards
        seam = np.minimum(t % 1, 1 - t % 1)
        grain += rng.uniform(-20, 20, boards)[np.floor(t).astype(int) % boards]
        grain += -88 * np.exp(-seam * 21) + 29 * np.exp(-(((t % 1 - 0.065) / 0.034) ** 2))
    return blend(rgb(base, grain), rgb((157, 146, 132), grain * 0.8), (noise(7, 31) - 0.28) * 0.28)


def g(x, w):
    return np.exp(-((x / w) ** 2))


def frost():
    drifts = noise(42, 14) * 9 + noise(103, 58) * 7 + noise(W, H) * 17
    return rgb((228, 234, 243), drifts)


def snowstrip(width, level):
    clump = noise(96, 8) * 0.68 + noise(230, 19) * 0.76 + noise(W, H) * 0.66 + noise(733, 51) * 0.29
    return np.clip((clump + level - 2.37) * 2.44, 0, 1) * width


def faces():
    for i in range(9):
        field(2024, 126)
        pair = i // 2 if i < 6 else i - 6
        tone = [(145, 97, 44), (202, 137, 58), (187, 130, 59)][pair]
        wood = oak(tone)
        edge = np.minimum(V, 1 - V)
        worn = 27 * g(edge - 0.087, 0.018) - 104 * g(edge, 0.066) + g(edge - 0.1, 0.013) * 16
        wood += worn[..., None]
        # Steamed ends and hand-rubbed varnish are darker at both extremities.
        wood -= g(1 - U, 0.025)[..., None] * (43, 37, 29)
        wood -= g(U, 0.35)[..., None] * (19, 14, 11)
        fibres = noise(16, 112) * 10 + noise(35, 42) * 11 + noise(69, 43) * 9 + noise(W, H) * 8
        wood += fibres[..., None]
        wood += g(U - 0.725, 0.176)[..., None] * (6, 4, 0)
        wood -= g(1 - U, 0.011)[..., None] * 57
        wood *= 1 - (0.16 * g(U, 0.59) + 0.14 * g(U, 0.13))[..., None]
        # Compressed damp patches and windblown powder around bindings.
        if i < 6:
            debris = (
                g(U - 0.819 + np.sin(V * 6 + i) * 0.034, 0.069) * 1.685 + g(U - 0.493, 0.076) * 1.63
            )
            debris += g(U - 0.995, 0.018) * 1.39 + g(U - 0.366, 0.08) * 0.65 + g(edge, 0.06) * 0.423
            wave = 1 - 0.62 * g(U - 0.458, 0.018) * g(V - 0.5, 0.57)
            wood *= wave[..., None]
            wood = blend(wood, frost(), snowstrip(0.97, debris))
            wood += g(U - 0.985, 0.002)[..., None] * 28
        else:
            groove = -95 * g(V - 0.5, 0.026) + 44 * g(V - 0.532, 0.017)
            wood += groove[..., None]
            wood = blend(wood, frost(), snowstrip(0.73, g(1 - U, 0.088) * 0.83 + g(edge, 0.052) * 0.79))
        paint("ash" + str(i), 11, 10 + 136 * i, wood)
    field(2024, 68)
    edge = oak((94, 58, 32))
    edge += (-38 * g(V - 0.19, 0.048) + 42 * g(V - 0.77, 0.086) + 76 * g(V - 0.1, 0.026))[..., None]
    paint("edge", 11, 1236, blend(edge, frost(), snowstrip(0.75, g(1 - U, 0.091) * 1.05)))
    field(1222, 193)
    grit = noise(43, 17) * 10 + noise(W, H) * 14 + noise(117, 49) * 9
    form = noise(16, 10) * 8 + noise(96, 41) * 9 + noise(9, 6) * 8
    form += noise(W, H) * 7
    form += np.clip(np.roll(grit, 3, 1) - grit, -39, 24) * 0.32
    paint("snow", 10, 1318, rgb((212, 219, 237), form + grit * 0.39))
    field(792, 194)
    shaft = noise(50, 9) * 12 + noise(137, 24) * 17 + noise(W, H) * 23 + noise(19, 6) * 12
    shaft += 24 * g(V - 0.23, 0.133) - 28 * g(V - 0.822, 0.13)
    paint("shaft", 1245, 1318, rgb((139, 128, 121), shaft))


def rivet(img, x, y, w, h):
    u, v = (U - x) / w, (V - y) / h
    d = np.hypot(u, v)
    col = rgb(
        (140, 136, 132),
        24 * u
        + 52 * v
        + noise(W, H) * 21
        - 64 * g(d - 0.8, 0.125)
        + 52 * g(d - 0.625, 0.08)
        - 77 * g(u - 0.37 * v, 0.088) * g(d, 0.49),
    )
    return blend(img - 49 * g(d - 1, 0.17)[..., None], col, (0.986 - d) * 18)


def buckles():
    field(748, 240)
    c = noise(16, 8) * 10 + noise(W, H) * 16 + noise(68, 21) * 8 + noise(173, 77) * 9
    t = np.minimum(V, 1 - V)
    c += 41 * g(t - 0.076, 0.034) - 42 * g(t, 0.058)
    c += g(t - 0.125, 0.017) * (np.sin(327 * U) > 0) * 36
    leather = rgb((101, 59, 40), c)
    gloss = noise(63, 24) + noise(W, H) * 0.77 + noise(17, 5) * 0.83
    leather = blend(leather, rgb((171, 130, 83), c), np.clip(gloss - 1.83, 0, 1) * 0.65)
    # Buckle frame follows the outer thigh of the strap, with a forged tongue.
    hardware = rgb((138, 136, 137), c + 43 * np.cos(V * 12))
    d = np.maximum(np.abs(U - 0.153) / 0.126, np.abs(V - 0.493) / 0.465)
    b = g(d - 0.8, 0.175) + g(V - 0.50, 0.054) * g(U - 0.163, 0.14)
    leather = blend(leather, hardware, b)
    for x in [0.304, 0.736, 0.868]:
        leather = rivet(leather, x, 0.51, 0.021, 0.082)
    snow = np.clip((gloss - (1.66 - V * 0.42) + 0.16 * noise(13, 6)) * 1.23, 0, 1) * g(1 - V, 0.173)
    paint("hide", 10, 1524, blend(leather, frost(), snow))
    field(232, 238)
    heel = noise(7, 7) * 8 + noise(W, H) * 21 + noise(42, 33) * 14 + noise(4, 3) * 9
    r = np.maximum(np.abs(U - 0.5), np.abs(V - 0.5))
    heel += 63 * g(r - 0.456, 0.024) - 52 * g(r - 0.497, 0.015)
    shoe = rgb((66, 59, 54), heel)
    for x in (0.203, 0.797):
        shoe = rivet(shoe, x, 0.525, 0.122, 0.134)
    paint("heel", 773, 1524, shoe)
    field(280, 499)
    mottled = noise(44, 33) * 14 + noise(21, 14) * 10 + noise(W, H) * 23
    toe = rgb((63, 52, 46), mottled)
    d = np.maximum(np.abs(U - 0.5), np.abs(V - 0.5))
    toe += 51 * g(d - 0.423, 0.024)[..., None]
    toe = rivet(toe, 0.5, 0.826, 0.139, 0.047)
    toe = rivet(toe, 0.51, 0.159, 0.134, 0.055)
    ice = np.clip((noise(14, 12) + noise(56, 69) + noise(W, H) - 1.155) * 1.78, 0, 1)
    paint("toe", 1020, 1524, blend(toe, frost(), ice * (g(V - 0.351, 0.078) + g(V - 1, 0.052))))
    field(719, 238)
    metal = noise(W, H) * 12 + noise(62, 19) * 16 + noise(28, 7) * 7
    paint("metal", 1316, 1524, rgb((45, 42, 39), metal + 15 * g(V - 0.6, 0.25)))
    field(1000, 248)
    grip = noise(W, H) * 11 + noise(74, 27) * 8 + noise(27, 9) * 8
    grip += 27 * g(U - 0.972, 0.022) + 22 * g(U - 0.046, 0.016) - 22 * g(U - 0.084, 0.009)
    grip += 8 * np.sin(U * 153)
    paint("grip", 9, 1776, rgb((55, 43, 34), grip))
    field(719, 248)
    steel = rgb((101, 97, 91), noise(W, H) * 22 + noise(57, 17) * 17 + noise(18, 9) * 9)
    steel += (-53 * g(V - 0.49, 0.31) + 61 * g(V - 0.144, 0.079))[..., None]
    paint("chrome", 1316, 1776, steel)


def generate(tmp):
    global charts, atlas
    charts = {}
    atlas = Image.new("RGB", (2048, 2048), (124, 87, 54))
    faces()
    buckles()
    atlas.save(tmp / "034.jpg", quality=89, subsampling=1)
    return charts
