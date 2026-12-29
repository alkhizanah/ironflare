from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/lamp_dfkit_063")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(12033)


def canvas(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    y = 0.99999 - y / h
    x /= w


def noise(w, h=None):
    a = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def exp(x):
    return np.exp(-x * x)


def photo(name, a):
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(
        D / (name + ".jpg"), quality=91, subsampling=0
    )


def mix(a, b, f):
    return a + (np.float32(b) - a) * np.clip(f, 0, 1)[:, :, None]


def grime(rgb, weather=0.95):
    grain = noise(W, H)
    a = tone(
        rgb,
        1 + 0.054 * grain + 0.039 * noise(W // 3, H // 3) + 0.035 * noise(51, 27) + 0.017 * noise(8, 3),
    )
    edge = np.minimum.reduce((x, y, 1 - x, 1 - y))
    scars = noise(W // 3, H // 3) + 0.64 * noise(53, 32) + 0.31 * grain
    a = mix(a, (74, 46, 26), np.clip((scars - 2.50 + 1.72 * exp(edge / 0.022)) * weather, 0, 0.86))
    a += (18 * exp((edge - 0.021) / 0.005) - 20 * exp((edge - 0.008) / 0.007))[:, :, None]
    a = mix(a, (79, 66, 52), (0.60 + 0.25 * grain + 0.20 * scars) * exp(y / 0.081) * 0.56 * weather)
    return a


canvas(384, 384)
photo("Yellow", grime((218, 145, 0)))
photo(
    "Zinc",
    grime((121, 119, 115))
    * (1 + 0.07 * noise(131, 158) + 0.21 * exp((x - 0.047) / 0.025) - 0.17 * exp((x - 0.94) / 0.033))[
        :, :, None
    ],
)
photo("Alloy", grime((91, 87, 82)))
photo("Boot", grime((26, 25, 24), 0.22))

canvas(512, 384)
u, v = x - 0.5, y - 0.5
r = np.maximum(abs(u), abs(v))
light = noise(W, H) * 0.035 + 0.05 * noise(117, 69)
facets = np.where(abs(u) > abs(v), v, u)
specular = (np.maximum(0, np.cos(facets * 37 + np.sign(u) * 0.6)) ** 12) * 0.42
specular += 0.43 * exp((abs(u) - abs(v)) / 0.018) + 0.19 * exp((r - 0.466) / 0.008)
# Fluted aluminium under clear, unlit glass with a central halogen tube.
a = tone(
    (159, 158, 155),
    0.88
    + specular
    + light
    + 0.13 * np.sin(r * 31)
    + 0.09 * np.sin(u * 180 + np.sign(v) * 1.9)
    - 0.41 * exp((r - 0.493) / 0.012),
)
a = mix(a, (64, 61, 60), np.clip((0.15 - r) * 13, 0, 0.89))
a += (exp(u / 0.030) * exp(v / 0.11) * 166 + 42 * exp((u + 0.23) / 0.086))[:, :, None]
photo("Mirror", a)
canvas(384, 320)
a = grime((29, 28, 27), 0.4)
gap = np.abs(((x - 0.015) * 11) % 1 - 0.5)
a += (
    (50 * exp((gap - 0.122) / 0.08) - 14 * exp((gap - 0.32) / 0.12))
    * np.clip((0.457 - abs(y - 0.5)) * 25, 0, 1)
)[:, :, None]
photo("Fins", a)
a = grime((35, 34, 33), 0.46)
for i in (0.065, 0.935):
    for j in (0.081, 0.919):
        d = np.hypot((x - i) * 1.3, y - j)
        a += (exp(d / 0.022) * 101 - 26 * exp((d - 0.028) / 0.008))[:, :, None]
photo("Bezel", a)
a = grime((91, 83, 76))
p = (y * 7) % 1
a *= np.where(
    (abs(x - 0.5) < 0.455) & (abs(y - 0.5) < 0.45),
    0.35 + 0.36 * p + 1.08 * exp((p - 0.925) / 0.087) + 0.3 * exp((p - 0.76) / 0.17),
    1,
)[:, :, None]
photo("Vent", a)
