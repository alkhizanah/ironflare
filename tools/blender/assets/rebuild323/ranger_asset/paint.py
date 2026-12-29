"""A single grain-aligned sRGB trim atlas for the alpine ranger. All art is synthesized."""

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


def gauss(x, width):
    return np.exp(-((x / width) ** 2))


def frost():
    y = noise(31, 11) * 7 + noise(94, 31) * 6 + noise(W, H) * 15
    return rgb((229, 234, 244), y)


def roof():
    field(2022, 648)
    row = 9 * V + noise(84, 58) * 0.007 + noise(330, 37) * 0.005
    course = row % 1
    ix = np.floor(row).astype(int) % 9
    col = U * 15 + 0.483 * (ix % 2) + noise(34, 8) * 0.081 + noise(49, 43) * 0.009
    j = np.floor(col).astype(int) % 16
    d = np.minimum(col % 1, 1 - col % 1)
    mineral = noise(72, 51) * 11 + noise(280, 142) * 10 + noise(W, H) * 15 + noise(81, 89) * 5
    relief = 11 * np.sin(27 * row + noise(62, 79) * 1.2) + rng.uniform(-19, 17, (9, 16))[ix, j]
    relief -= 92 * gauss(d, 0.018) + 49 * gauss(course, 0.064) + 49 * gauss(1 - course, 0.107)
    relief += 23 * gauss(col % 1 - 0.026, 0.013) + 19 * gauss(course - 0.12, 0.022)
    slate = rgb((106, 104, 109), relief + mineral)
    # Intermittent granular frost where water settles behind the slate lips.
    wet = noise(14, 19) + noise(79, 43) * 0.71 + noise(183, 99) * 0.59 + noise(W, H) * 0.42
    ice = np.clip((wet - 1.57 + 0.54 * gauss(course - 0.188, 0.204) + 1.2 * gauss(V, 0.1)) * 1.9, 0, 1)
    paint("slate", 10, 8, blend(slate, frost(), ice))
    field(1016, 506)
    col = oak((106, 82, 61), 10)
    shade = 1 - 0.33 * gauss(1 - V, 0.19) - 0.15 * gauss(V, 0.066)
    paint("wall", 9, 667, col * shade[..., None])
    field(654, 506)
    c = oak((89, 67, 49), 13)
    paint("boards", 1037, 667, c * (1 - 0.22 * gauss(1 - U, 0.17))[..., None])
    field(327, 506)
    # Blue reflections, frost blooms in the glazing compound and rubbed-off dust.
    q = noise(56, 13) * 3 + noise(W, H) * 6 + noise(8, 8) * 5
    sky = rgb((50, 50, 51), q + 14 * gauss(V - 0.33, 0.22))
    edge = np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))
    cloud = np.clip((noise(15, 21) + noise(114, 76) + noise(W, H) - 1.27) * 0.36, 0, 0.47)
    paint("glass", 1704, 667, blend(sky, frost(), cloud * gauss(edge, 0.15)))


def foundation():
    field(1297, 145)
    row = V * 2 + 0.055 * noise(13, 3) + 0.019 * noise(62, 13) + 0.012 * noise(W, H)
    y = row % 1
    x = U * 10 + 0.39 * (row.astype(int) % 2) + noise(13, 2) * 0.15 + noise(64, 13) * 0.021
    idx = (row.astype(int) % 2, x.astype(int) % 10)
    a = np.abs(x % 1 - 0.5) * 1.93 - 0.699
    b = np.abs(y - 0.5) - 0.232
    d = 0.22 - np.hypot(np.maximum(a, 0), np.maximum(b, 0)) - np.minimum(np.maximum(a, b), 0)
    d += 0.016 * noise(218, 44) + 0.018 * noise(W, H)
    grain = noise(101, 17) * 15 + noise(W, H) * 24 + noise(404, 57) * 16
    grey = rgb((101, 92, 83), grain + rng.uniform(-19, 20, (2, 10))[idx])
    grey = blend(grey, rgb((92, 88, 86), grain), rng.uniform(-0.4, 1.13, (2, 10))[idx])
    lip = 207 * (d - np.roll(d, 4, 0)) + 102 * (d - np.roll(d, 3, 1))
    col = blend(rgb((47, 36, 31), grain * 0.58), grey + np.clip(lip, -31, 35)[..., None], d * 26 + 0.19)
    rime = (V - 0.912 + noise(44, 9) * 0.045 + noise(97, 28) * 0.027 + noise(W, H) * 0.024) * 18
    paint("stone", 9, 1188, blend(col, frost(), rime))
    charts["pier"] = (208, 1189, 171, 143)
    field(341, 145)
    rock = rgb((93, 85, 76), noise(32, 14) * 18 + noise(94, 52) * 18 + noise(W, H) * 30)
    paint("rock", 1318, 1188, rock)
    field(354, 145)
    paint("snow", 1677, 1188, frost())
    field(967, 107)
    for i, (name, tint) in enumerate(
        [
            ("beam", (100, 68, 45)),
            ("gold", (135, 93, 51)),
            ("chestnut", (86, 61, 42)),
            ("paint", (218, 102, 82)),
            ("staff", (84, 62, 41)),
            ("frosted", (117, 78, 43)),
        ]
    ):
        c = oak(tint)
        edge = np.minimum(V, 1 - V)
        c += gauss(edge - 0.044, 0.028)[..., None] * 24
        if name == "paint":
            r = gauss(edge, 0.09) * 0.41 + np.clip(
                noise(56, 16) + noise(254, 74) + noise(W, H) * 0.41 - 2, 0, 1
            )
            c = blend(c, oak((151, 111, 76)), r)
        if name == "frosted":
            c = blend(
                c,
                frost(),
                np.clip(noise(8, 3) + noise(73, 24) + noise(W, H) * 0.68 - 0.55, 0, 1) * 0.86,
            )
        paint(name, 8, 1346 + 115 * i, c)


def hardware():
    field(592, 304)
    # Hoist seam, folded stitched hem and faded orange signal stripe.
    cloth = noise(W, H) * 14 + noise(42, 29) * 5 + noise(14, 7) * 7
    cloth += 10 * np.sin(24 * U + 5 * V) + 9 * np.sin(29 * U - 8 * V)
    pennant = blend(
        rgb((27, 25, 25), cloth), rgb((229, 68, 3), cloth), (0.12 - np.abs(U - 0.355)) * 511
    )
    edge = np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))
    hem = gauss(edge - 0.049, 0.007) * (-27) + gauss(edge - 0.039, 0.006) * 31
    hem += gauss(edge - 0.036, 0.004) * np.clip(np.cos(430 * U + 163 * V), 0, 1) * 66
    paint("signal", 989, 1346, pennant + hem[..., None])
    field(430, 210)
    col = oak((132, 101, 76), 6)
    paint("door", 1597, 1346, col)
    field(430, 84)
    paint("sill", 1597, 1566, oak((205, 132, 39)))
    field(1022, 144)
    moss = noise(93, 22) * 8 + noise(W, H) * 12 + noise(21, 15) * 8 + noise(71, 33) * 8
    t = V * 5
    slat = rgb(
        (140, 140, 140),
        moss + 27 * np.sin(6.28 * t) - 36 * gauss(t % 1, 0.099) - 36 * gauss(1 - t % 1, 0.076),
    )
    paint("shutter", 995, 1665, slat)
    field(589, 113)
    zinc = rgb((136, 138, 141), noise(53, 20) * 8 + noise(W, H) * 17 + noise(33, 7) * 11)
    paint("zinc", 990, 1822, zinc)
    field(435, 114)
    iron = rgb((39, 36, 36), noise(W, H) * 11 + noise(71, 28) * 8 + noise(19, 6) * 6)
    paint("iron", 1593, 1822, iron)
    field(381, 90)
    paint(
        "rail", 990, 1948, rgb((92, 91, 94), noise(W, H) * 14 + noise(27, 4) * 11 - 26 * gauss(V, 0.12))
    )
    field(642, 90)
    frostline = V - 0.58 + noise(26, 7) * 0.23 + noise(112, 26) * 0.185 + noise(W, H) * 0.12
    paint(
        "coping",
        1384,
        1948,
        blend(rgb((88, 84, 81), noise(W, H) * 18 + noise(18, 6) * 11), frost(), frostline * 8),
    )


def generate(tmp):
    global atlas, charts
    atlas = Image.new("RGB", (2048, 2048), (83, 58, 39))
    charts = {}
    roof()
    foundation()
    hardware()
    # Give the powder on the sill its own narrow strip above the post grain.
    x, y, w, _ = charts["frosted"]
    charts["frosted"] = (x, y, w, 45)
    field(967, 58)
    paint("strut", 8, 1979, oak((116, 78, 42)))
    atlas.save(tmp / "030.jpg", quality=90, subsampling=1)
    return charts
