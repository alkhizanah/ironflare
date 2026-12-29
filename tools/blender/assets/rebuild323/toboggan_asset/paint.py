"""A single grain-aligned sRGB trim atlas for the alpine toboggan. All art is synthesized."""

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
    bits = noise(321, 47) * 12 + noise(117, 22) * 11 + noise(W, H) * 16
    return rgb((237, 241, 250), bits)


def powder(col, mask):
    noisebank = (
        noise(162, 14) * 0.14 + noise(476, 27) * 0.127 + noise(W, H) * 0.215 + noise(37, 6) * 0.13
    )
    return blend(
        col, frost(), np.clip((mask + noisebank - 0.724) * 4, 0, 1) * np.clip(mask * 3 + 0.052, 0, 1)
    )


def worn(hue, scale=1):
    wood = oak(hue)
    edge = np.minimum(V, 1 - V)
    wear = g(edge, 0.108) + 0.73 * g(np.minimum(U, 1 - U), 0.014)
    step = noise(11, 12) * 0.35 + noise(59, 19) * 0.63 + noise(182, 46) * 0.59 + noise(W, H) * 0.88
    streak = np.clip(noise(13, H) + noise(93, 36) * 0.49 - 1.32, 0, 1)
    wood -= streak[..., None] * 56
    rubbed = np.clip((wear + step * 0.3 - 0.48) * 1.09, 0, 1)
    splinters = np.clip(noise(103, 27) + noise(47, 11) + noise(W, H) * 0.42 - 2.5, 0, 1)
    wood = blend(wood, wood + (65, 41, 15), np.maximum(rubbed, splinters) * 0.92 * scale)
    wood += g(edge - 0.061, 0.021)[..., None] * 15
    wood -= g(edge, 0.017)[..., None] * 54
    # Greyed sapwood only breaks through high wear. The underlying
    # orange shellac stays saturated even in a cool studio.
    wood[..., 2] *= 0.57
    wood[..., 1] *= 0.96
    return wood


def pin(c, x, y, w, h):
    q, v = (U - x) / w, (V - y) / h
    d = np.hypot(q, v)
    head = rgb(
        (53, 47, 45),
        34 * v
        - 16 * q
        + noise(W, H) * 18
        + noise(93, 39) * 12
        - 53 * g(v - q * 0.19, 0.092) * g(d, 0.78)
        + 65 * g(d - 0.76, 0.105),
    )
    return blend(
        c * (1 - 0.8 * g(d, 0.937))[..., None] + 39 * g(d - 1.15, 0.12)[..., None], head, (1 - d) * 13
    )


def deck():
    field(1801, 133)
    for i, h in enumerate([(152, 74, 24), (168, 79, 17), (159, 74, 12), (172, 83, 19), (152, 72, 17)]):
        c = worn(h, 0.74)
        c *= 1 - (0.24 * g(U - 0.089, 0.028) + 0.26 * g(U - 0.81, 0.03))[..., None]
        mask = 0.22 * g(1 - U, 0.044) + 0.085 * g(U - 0.3, 0.06) * g(V, 0.17)
        if i == 0:
            mask += 1.15 * g(U - 0.974, 0.036) * g(V - 0.16, 0.413)
        if i == 4:
            mask += 0.95 * g(U - 0.873, 0.032) * g(V - 0.904, 0.244)
        paint("seat" + str(i), 8, 9 + i * 144, powder(c, mask))
    for i in range(5):
        field(208, 133)
        d = np.hypot(U * 1.8 - rand.uniform(0.31, 1.47), V - rand.uniform(-0.43, 0.21))
        d += noise(7, 5) * 0.012 + noise(43, 21) * 0.004
        rings = 13 * np.sin(d * 84) + 12 * np.sin(d * 127) + noise(W, H) * 18 + noise(19, 19) * 12
        for _ in range(3):
            rings -= (
                g(U - rand.random() + 0.088 * V + noise(5, 4) * 0.01, 0.009)
                * g(V - rand.choice([0.0, 1.0]), 0.477)
                * 61
            )
        edge = np.minimum(np.minimum(U, 1 - U) * 2, np.minimum(V, 1 - V))
        rings += 41 * g(edge - 0.067, 0.027) - 60 * g(edge, 0.044)
        paint("end" + str(i), 1827, 9 + i * 144, rgb((105, 48, 11), rings))
    field(2019, 123)
    for j in range(2):
        c = worn((72, 41, 22), 1.33)
        if j:
            bank = (
                1.29 * g(U - 0.302, 0.047) * g(V - 0.669, 0.66)
                + 0.86 * g(U - 0.188, 0.034) * g(V - 0.31, 0.38)
                + 0.84 * g(U - 0.884, 0.036) * g(V - 0.19, 0.448)
            )
        else:
            bank = 1.72 * g(U - 0.942, 0.062) * g(V - 0.459, 0.67) + 1.09 * g(U - 0.516, 0.036) * g(
                V - 0.10, 0.46
            )
        if j:
            bank += 1.13 * g(U - 0.604, 0.041) * g(V - 0.47, 0.71) + 0.88 * g(U - 0.537, 0.015) * g(
                V - 0.622, 0.33
            )
        else:
            bank += 1.42 * g(U - 0.771, 0.047) * g(V - 0.42, 0.68) + 1.10 * g(U - 0.92, 0.032) * g(
                V - 0.37, 0.50
            )
        paint("lip" + str(j), 10, 738 + 133 * j, powder(c, bank))
    c = worn((67, 34, 15), 1.58)
    for x in (0.08974, 0.80769):
        c = pin(c, x, 0.519, 0.0102, 0.186)
    paint("rail", 10, 1004, c)
    field(2019, 109)
    c = worn((41, 16, 7), 1.57)
    c += g(U - 0.868, 0.089)[..., None] * (57, 30, 9)
    track = rgb(
        (119, 121, 127),
        noise(W, H) * 15 + noise(52, 13) * 16 - 74 * g(V - 0.093, 0.015) + 92 * g(V - 0.052, 0.018),
    )
    c = blend(c, track, (0.098 - V) * 230 * np.clip((0.733 - U) * 42, 0, 1))
    paint("runner", 10, 1138, c)
    c = worn((69, 36, 22), 1.43)
    paint("crown", 10, 1258, c)
    field(1218, 127)
    c = worn((123, 60, 21), 1.06)
    for x in [-0.202, -0.148, -0.074, 0, 0.074, 0.148, 0.202]:
        c = pin(c, 0.5 + x / 0.444, 0.52, 0.0176, 0.187)
    paint("batten", 11, 1378, c)
    field(784, 127)
    paint("bar", 1246, 1378, worn((119, 64, 19), 1.6))
    field(2018, 108)
    # Spiralling strands with rim highlights and short raised fibres.
    phase = U * 54 + V + noise(73, 12) * 0.021
    core = 32 * np.sin(phase * 6.283) - 36 * g(phase % 1 - 0.734, 0.119)
    core += 9 * np.sin(phase * 61) + noise(W, H) * 17 + noise(117, 13) * 11
    core += 8 * np.sin(phase * 20.85) - 19 * g(V - 0.13, 0.17)
    paint("hemp", 10, 1519, rgb((165, 121, 72), core))
    field(412, 183)
    paint(
        "tie",
        10,
        1641,
        rgb(
            (151, 104, 58),
            28 * np.sin(6.28 * (U * 3.2 + V * 1.34))
            + noise(W, H) * 19
            + noise(54, 34) * 13
            + 21 * np.sin(V * 17)
            - 45 * g(V - 0.52, 0.088),
        ),
    )
    field(596, 181)
    paint("support", 438, 1641, worn((82, 35, 7), 1.15))
    field(981, 181)
    paint("edge", 1050, 1641, worn((100, 50, 22), 1.28))
    field(1127, 196)
    steel = rgb((97, 95, 95), noise(W, H) * 19 + noise(134, 34) * 9 + noise(28, 12) * 15)
    paint("steel", 10, 1838, steel)
    field(510, 196)
    paint("ice", 1154, 1838, frost())
    field(348, 196)
    paint("iron", 1680, 1838, rgb((48, 44, 40), noise(W, H) * 14 + noise(27, 17) * 15))


def generate(tmp):
    global charts, atlas
    charts = {}
    atlas = Image.new("RGB", (2048, 2048), (93, 53, 27))
    deck()
    atlas.save(tmp / "038.jpg", quality=90, subsampling=1)
    return charts
