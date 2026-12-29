"""Registered wood grain, iron marks, snow crystals and end grain for the drift fence."""

from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/fence_mif_014")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(1411)


def canvas(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    y = 0.99999 - y / h
    x /= w


def noise(w, h=None):
    a = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))


def mix(a, b, f):
    return a + (np.float32(b) - a) * np.clip(f, 0, 1)[:, :, None]


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def exp(x):
    return np.exp(-x * x)


def photo(name, a):
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(
        D / (name + ".jpg"), quality=91, subsampling=0
    )


def grain():
    # Saw marks, heartwood contoured around knots, drought checks, and short splinters.
    skew = x + 0.009 * noise(5, 6) + 0.011 * noise(2, 4) + 0.003 * noise(15, 41)
    knots = 0
    for k in range(4):
        u, v = rng.uniform(-0.18, 1.18), rng.uniform(0.04, 0.98)
        dx, dy = (x - u) / rng.uniform(0.057, 0.142), (y - v) / rng.uniform(0.006, 0.014)
        r = np.hypot(dx, dy)
        skew += 0.051 * dx * np.exp(-r * r * 0.23)
        knots += -0.43 * exp(r * 1.52) - 0.21 * exp((r - 1.06) / 0.15) + 0.13 * exp((r - 0.83) / 0.16)
    dry = noise(44, 24)
    wave = np.sin(147 * skew + noise(5, 17) * 1.1 + 0.75 * dry)
    pith = (
        1
        + 0.097 * wave
        + 0.041 * np.sin(skew * 333)
        + 0.109 * dry
        + 0.09 * noise(15, 6)
        + 0.067 * noise(32, 139)
        + 0.064 * noise(W, H)
        + knots
    )
    split = noise(83, 11) + 0.46 * noise(37, 5) + 0.32 * noise(61, 158)
    pith *= 1 - 0.60 * np.clip((split - 1.44) * 0.92, 0, 1)
    pith += 0.21 * np.clip((-split - 1.67), 0, 1)
    return pith


def timber(i):
    p = grain()
    patina = 0.56 + 0.16 * noise(8, 5) + 0.11 * noise(43, 14) + 0.15 * noise(30, 176)
    # The same UV sheet keeps checks and colour changes anchored to the same stave across tiers.
    if i < 11:
        p *= [0.902, 1.065, 0.912, 1.027, 0.978, 1.022, 0.943, 1.043, 0.974, 1.069, 0.93][i]
        a = mix(tone((106, 88, 68), p), tone((111, 111, 109), p), patina + 0.025)
    elif i < 13:
        a = mix(tone((116, 100, 88), p), tone((123, 121, 119), p), patina + 0.227)
    else:
        a = mix(tone((109, 79, 55), p), tone((131, 116, 103), p), patina - 0.16)
    d = np.minimum(x, 1 - x)
    checks = noise(28, 4) + noise(47, 39) * 0.32 + noise(100, 160) * 0.32
    a *= (
        1
        - 0.33 * exp((d - 0.025) / 0.026)
        + 0.115 * exp((d - 0.064) / 0.026)
        - 0.43 * exp(y / 0.099)
        - 0.11 * exp((y - 0.98) / 0.025)
    )[:, :, None]
    a *= np.maximum(
        0.35, 1 - np.clip(checks - 1.16, 0, 1) * 0.63 * (exp((y - 1) / 0.107) + exp((y - 0.04) / 0.167))
    )[:, :, None]
    if i < 13:
        for z in [0.62, 1.14]:
            t = (z - 0.114) / (1.49 - 0.114) if i < 11 else z / 1.6
            # Old wet fibres darken at the underside of a cross rail.
            a *= (1 - 0.19 * exp((y - t + 0.052) / 0.025))[:, :, None]
            r = np.hypot((x - 0.50) * 0.092, (y - t) * 1.38)
            a *= (1 - 0.34 * exp(r / 0.015))[:, :, None]
            a = mix(a, tone((59, 57, 53), p), (0.0077 - r) * 1130)
    # Long, irregular hairline checks and exposed silver fibres running across old knots.
    rand = np.random.default_rng(3478 + i)
    for _ in range(6):
        x0, y0 = rand.uniform(0.061, 0.939), rand.uniform(0.04, 0.97)
        length = rand.uniform(0.036, 0.25)
        slope = rand.uniform(-0.108, 0.116)
        run = (y - y0) / length
        path = (
            x0 + slope * (y - y0) + 0.006 * np.sin(32 * y + x0 * 35) + 0.0023 * np.sin(114 * y - 31 * x0)
        )
        scale = rand.uniform(0.011, 0.028)
        broken = np.clip(1.3 - run**2, 0, 1)
        a *= (1 + broken * (-0.55 * exp((x - path) / scale) + 0.19 * exp((x - path - 0.024) / 0.013)))[
            :, :, None
        ]
    if i < 11:
        return a * np.float32([0.959, 0.969, 0.987])
    if i < 13:
        return a * np.float32([0.895, 0.884, 0.873])
    return a * np.float32([0.97, 0.932, 0.914])


def fir():
    p = grain()
    d = np.minimum(x, 1 - x)
    base = mix(
        tone((107, 67, 31), p), tone((124, 92, 65), p), 0.24 + 0.16 * noise(9, 12) + 0.11 * noise(11, 91)
    )
    base *= (1 + 0.19 * exp((d - 0.087) / 0.026) - 0.45 * exp((d - 0.031) / 0.035) - 0.1 * exp(d / 0.14))[
        :, :, None
    ]
    for x0 in [-0.93] + [0.152 * k for k in range(-5, 6)] + [0.93]:
        dx = (y - 0.5) * 2.00242 - x0
        dy = (x - 0.5) * 0.13
        r = np.hypot(dx, dy)
        r0 = 0.024 if abs(x0) > 0.85 else 0.011
        stain = exp((dx + 0.002) / r0) * exp((dy + 0.013) / 0.038)
        base = mix(base, tone((75, 43, 22), p), 0.39 * stain)
        base *= (1 - 0.66 * exp(r / (1.41 * r0)))[:, :, None]
        base = mix(base, (51, 45, 39), (r0 - r) * 800)
    ice = noise(13, 143) + noise(39, 429) * 0.42
    return mix(base, (216, 227, 237), (x - 0.938 + 0.029 * ice) * 57)


canvas(104, 1024)
photo("Cedar", np.concatenate([timber(i) for i in range(15)], axis=1))
canvas(134, 1696)
# The texture's positive transverse direction points up after the quarter-turn.
photo("Fir", np.concatenate([np.rot90(fir()) for _ in range(2)], axis=0))
canvas(256, 256)
g = noise(W, H)
rad = np.hypot(x + 0.18, y - 0.14) + 0.013 * noise(9) + 0.006 * noise(27)
a = 1 + 0.112 * np.sin(157 * rad) + 0.047 * np.sin(426 * rad) + 0.08 * g + 0.055 * noise(91, 18)
a -= 0.51 * exp((y - 0.45 - 0.084 * x - 0.008 * noise(13)) / 0.012) * np.clip(0.5 - x, 0, 1) * 2
photo("Sawcut", tone((117, 99, 80), a))
r = np.hypot(x - 0.5, y - 0.5)
f = 1 + 0.053 * noise(37) + 0.078 * g + 0.075 * noise(14) + 0.59 * (y - 0.5)
f += 0.41 * exp((r - 0.427) / 0.026) - 0.6 * exp((r - 0.349) / 0.048) + 0.42 * exp((r - 0.287) / 0.032)
photo("Zinc", mix(tone((103, 100, 93), f), tone((124, 72, 39), f), noise(23) * 0.51 + g * 0.18 - 0.53))
canvas(512, 512)
crystals = noise(391)
hard = noise(31)
low = noise(11)
slush = 0.039 * noise(67) + 0.079 * crystals + 0.035 * low + 0.043 * hard
f = (
    1.031
    + slush
    - 0.154 * exp((y + 0.023 * low + 0.044 * hard - 0.022) / 0.116)
    - 0.075 * exp((y - 0.91) / 0.088)
)
photo("Rime", tone((236, 242, 255), f - 0.092 * np.maximum(-crystals - 1.56, 0)))
