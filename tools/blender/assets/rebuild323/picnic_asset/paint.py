"""Weathered larch and hand-swept powder, built for exactly nine boards."""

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
    atlas.paste(Image.fromarray(np.pad(tile, ((5, 5), (5, 5), (0, 0)), "edge")), (x - 5, y - 5))


# The masks and the drifts share stations, but the surface hoarfrost always
# extends beyond the piles. Board order is front to rear within each group.
boards = [
    (-0.32, 0.144, 0.84),
    (-0.16, 0.144, 0.84),
    (0.0, 0.144, 0.84),
    (0.16, 0.144, 0.84),
    (0.32, 0.144, 0.84),
    (-0.78, 0.16, 0.50),
    (-0.60, 0.16, 0.50),
    (0.60, 0.16, 0.50),
    (0.78, 0.16, 0.50),
]
# (start, end, axis, radius across plank, packed height)
piles = [
    [(-0.76, -0.288, 0.65, 0.39, 0.026)],
    [(-0.913, -0.083, 0.49, 0.525, 0.046), (0.637, 0.867, 0.71, 0.28, 0.018)],
    [(-0.765, 0.015, 0.47, 0.53, 0.06126), (0.573, 0.912, 0.46, 0.485, 0.029)],
    [(-0.818, 0.094, 0.53, 0.519, 0.054), (0.568, 0.981, 0.55, 0.51, 0.038)],
    [(-0.698, -0.207, 0.32, 0.391, 0.032), (0.652, 1.012, 0.39, 0.443, 0.03)],
    [(-1.021, -0.352, 0.485, 0.514, 0.042)],
    [(-0.974, -0.393, 0.41, 0.483, 0.032)],
    [(-0.387, 0.606, 0.66, 0.31, 0.022)],
    [(-0.517, 0.693, 0.461, 0.37, 0.036)],
]


def g(x, w):
    return np.exp(-((x / w) ** 2))


def wood(base, factor=1.0):
    # Cross-laminated fibres break around knots. The narrow dark trough is
    # paired with a silver strand on the worn edge of each drying split.
    arg = V + noise(6, 5) * 0.022 + noise(11, 8) * 0.009 + noise(23, 7) * 0.003
    knot = np.zeros_like(U)
    for j in range(5):
        x, y = rand.uniform(0.02, 0.98), rand.uniform(0.015, 0.985)
        a, b = (U - x) * rand.uniform(39, 87), (V - y) * rand.uniform(4, 11)
        r = np.hypot(a, b)
        arg += b * 0.123 * np.exp(-r * r * 0.26)
        knot += (-66 + np.sin(16 * r + noise(8, 6)) * 31) * np.exp(-r * r * 0.72)
    iv = (arg * H * 0.74 + H * 0.12).astype(int).clip(0, H - 1)

    def fibre(a, b):
        return noise(a, b)[iv, np.arange(W)[None, :]]

    grain = (
        fibre(17, H) * 13 + fibre(72, H) * 11 + fibre(9, 34) * 10 + fibre(6, 9) * 8 + noise(W, H) * 13
    )
    grain += 7 * np.sin(arg * 143 + noise(9, 15)) + knot + noise(142, 60) * 8
    for i in range(10):
        axis = arg - rand.uniform(0.014, 0.986) + noise(45, 3) * 0.007
        grain += g(U - rand.uniform(-0.04, 1.04), rand.uniform(0.019, 0.178)) * (
            -85 * g(axis, 0.012) + 31 * g(axis + 0.017, 0.012)
        )
    grain -= np.clip(fibre(19, H) - 1.39, 0, 1) * 47
    grain += np.clip(noise(W, H) + noise(114, 60) * 0.54 - 1.45, 0, 1) * 34
    edge = np.minimum(1 - V, V)
    grain += 27 * g(edge - 0.031, 0.021) - 31 * g(edge, 0.014)
    tone = (fibre(17, 38) * 0.41 + noise(120, 82) * 0.13 + noise(6, 3) * 0.27 - 0.38) * 0.58
    return blend(rgb(base, grain * factor), rgb((147, 129, 108), grain * 0.81 * factor), tone * 0.68)


def powder():
    grains = noise(W, H) * 11 + noise(423, 44) * 6 + noise(127, 15) * 8 + noise(37, 7) * 6
    pits = noise(224, 26) + noise(W, H) * 0.61
    grains -= np.clip(pits - 0.86, 0, 1) * 16
    return rgb((235, 241, 252), grains)


def top(i):
    plank = wood((125, 86, 53) + np.asarray([1, 1, 1]) * [3, -9, 0, 8, -5, -2, -5, 5, -9][i])
    x = (U - 0.5) * 2.16
    # Raking a glove down the grain leaves long compressed streaks and
    # a ragged line on either side of the wet patches.
    strokes = noise(5, 39) * 0.189 + noise(13, 104) * 0.121 + noise(32, 22) * 0.104
    crystals = noise(436, 35) * 0.056 + noise(W, H) * 0.067
    crust = noise(71, 9) * 0.074 + noise(168, 23) * 0.044 + crystals
    edge = np.minimum(V, 1 - V)
    ice = powder()
    pile = np.zeros_like(x) - 1
    for l, r, t, v, h in piles[i]:
        f = (x - (l + r) / 2) / ((r - l) / 2)
        k = (V - t) / v
        d = np.hypot(f, k)
        turbulence = crust + noise(34, 4) * 0.099 + noise(9, 4) * 0.123
        pile = np.maximum(pile, 1.089 - d + turbulence)
    u = np.abs(x + 0.456)
    cover = 0.316 * g(u, 0.575) + 0.245 * g(x - 0.737, 0.292)
    if i >= 5:
        damp = (0.31 + 0.25 * np.cos(5 * V + i) + 0.18 * np.sin(8 * V + i * 2)) * 0.72
        cover = (
            0.276 + damp + 0.129 * np.sin(5 * x + i) + 0.247 * g(x + (0.815 if i < 7 else -0.17), 0.55)
        )
        strokes *= 1.17
    # Icy chips at the edges of swept lanes, on end grain and between slats.
    contamination = g(edge, 0.104) * 0.286 + g(np.minimum(U, 1 - U), 0.052) * 0.25
    broken = cover + strokes + contamination + crust * 0.91
    scatter = noise(214, 18) + noise(W, H) * 0.61 + noise(670, 62) * 0.42
    smears = np.clip((broken - 0.688) * 4.2, 0, 0.94)
    dust = np.clip((scatter + broken * 1.99 - 2.64) * 1.14, 0, 0.97)
    mask = np.maximum(np.maximum(smears, dust), np.clip(pile * 8 + 0.34, 0, 1))
    stain = np.clip(0.16 + broken * 0.33 + 0.39 * np.exp(-abs(pile) * 5), 0.05, 0.62)
    plank = plank * (1 - stain[..., None] * 0.59)
    # Subtle holes drilled at the transverse bearers.
    for pos in (-0.78, 0.78):
        for y in (0.239, 0.76):
            d = np.hypot(x - pos, (V - y) * boards[i][1])
            plank -= g(d, 0.009)[..., None] * 58
            plank += g(d - 0.003, 0.0018)[..., None] * 85
    # Compressed lips follow the raked areas. Displaced grainy powder
    # scatters light along the broken edge of a pile.
    micro = np.random.default_rng(889 + i)

    def relief(nx, ny):
        z = micro.normal(size=(ny, nx)).astype("f")
        return np.asarray(Image.fromarray(z).resize((W, H), Image.Resampling.BICUBIC))

    ripple = relief(38, 4) * 0.444 + relief(77, 8) * 0.23 + relief(134, 13) * 0.17
    hollow = np.maximum(0, -ripple - 0.12)
    fold = np.exp(-np.abs(pile - 0.17 + ripple * 0.13) * 9)
    ice += ripple[..., None] * 27 - hollow[..., None] * (30, 25, 19) - fold[..., None] * (25, 22, 15)
    wet = 1 - 0.42 * g(edge, 0.109) - 0.25 * g(edge, 0.039)
    plank *= wet[..., None]
    plank += g(edge - 0.137, 0.024)[..., None] * (19, 17, 12)
    # Keep the unbrushed wood undercuts visible between consecutive boards.
    depth = 0.85 * np.clip(g(edge, 0.052) - 0.28 * g(pile - 0.32, 0.36), 0, 1)
    return blend(plank, ice, mask) * (1 - depth[..., None] * 0.49)


def end_grain(i):
    x = (U - rand.uniform(0.04, 0.94)) * 1.6
    y = V - rand.uniform(-0.45, 1.32)
    rad = np.hypot(x, y) + noise(8, 11) * 0.011 + noise(43, 21) * 0.004
    g0 = noise(W, H) * 18 + noise(28, 12) * 10 + noise(3, 4) * 7
    g0 += 15 * np.sin(rad * 94) - np.clip(np.sin(145 * rad) - 0.4, 0, 0.55) * 49
    for _ in range(3):
        x = rand.uniform(0.10, 0.93) + noise(7, 9) * 0.008 + V * rand.uniform(-0.16, 0.16)
        k = V - rand.choice([0.0, 1.0])
        g0 -= g(U - x, 0.009) * g(k, 0.54) * 102
        g0 += g(U - x + 0.012, 0.006) * g(k, 0.43) * 33
    edge = np.minimum(np.minimum(U, 1 - U) * 1.8, np.minimum(1 - V, V))
    g0 += 31 * g(edge - 0.061, 0.021) - 48 * g(edge, 0.033)
    color = rgb((100, 72, 43), g0)
    crust = noise(23, 23) + 0.87 * noise(W, H) + noise(6, 7) * 0.72
    frost = np.clip((crust - 1.52 + V * 1.33), 0, 1) * g(1 - V, 0.163 if i % 2 else 0.102)
    return blend(color, powder(), frost)


def generate(folder):
    global charts, atlas
    charts = {}
    atlas = Image.new("RGB", (2048, 2048), (104, 71, 47))
    for i in range(9):
        field(1804, 124)
        paint("surface" + str(i), 7, 7 + 136 * i, top(i))
        field(204, 124)
        paint("cut" + str(i), 1827, 7 + 136 * i, end_grain(i))
    field(2026, 82)
    for i, base in enumerate([(106, 73, 42), (116, 77, 40), (112, 79, 42), (106, 75, 43)]):
        face = wood(base)
        rime = noise(789, 52) + noise(W, H) * 0.56 + noise(18, 4) * 0.88
        frost = np.clip((rime - 1.27) * 1.25, 0, 1) * g(V - 1, 0.108)
        paint("edge" + str(i), 9, 1235 + i * 94, blend(face, powder(), frost))
    field(984, 129)
    for i, (key, hue) in enumerate(
        [
            ("leg", (63, 50, 40)),
            ("brace", (63, 50, 38)),
            ("stringer", (72, 57, 40)),
            ("cleat", (75, 57, 40)),
        ]
    ):
        col = wood(hue, 0.655)
        if key == "leg":
            crust = noise(266, 41) * 0.42 + noise(W, H) * 0.45 + noise(144, 19) * 0.33
            snow = np.clip((0.41 + crust - 12 * U) * 1.61, 0, 1)
            col = blend(col, powder(), snow)
        if key in ("cleat", "stringer"):
            col -= (19 * g(1 - V, 0.217) + 11 * g(V, 0.217))[..., None]
        paint(key, 9 + i % 2 * 1003, 1616 + i // 2 * 143, col)
    field(894, 126)
    paint("powder", 9, 1902, powder())
    field(533, 126)
    catch = np.clip(noise(76, 23) + noise(17, 6) * 0.91 + noise(W, H) * 0.88 + 0.29, 0, 1) * 0.77
    paint("ledge", 918, 1902, blend(wood((74, 55, 43), 0.68), powder(), catch))
    field(133, 126)
    x, y = (U - 0.5) * 2, (V - 0.5) * 2
    d = np.hypot(x, y)
    ring = 64 + 18 * y - 22 * x + noise(W, H) * 11 + noise(17, 18) * 7
    ring += (
        73 * g(d - 0.814, 0.077)
        - 54 * g(d - 0.617, 0.072)
        + 70 * g(np.hypot(x + 0.18, y - 0.21), 0.49)
        - 46 * g(d - 0.98, 0.065)
    )
    paint("washer", 1466, 1902, rgb((0, 2, 4), ring))
    paint("metal", 1618, 1902, rgb((62, 56, 49), noise(16, 9) * 10 + noise(W, H) * 12))
    paint("shadow", 1770, 1902, rgb((33, 26, 21), noise(32, 12) * 6 + noise(W, H) * 8))
    atlas.save(folder / "026.jpg", quality=91, subsampling=1)
    return charts
