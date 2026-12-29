from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/lights_dfkit_064")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(12224)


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
        1 + 0.040 * grain + 0.039 * noise(W // 3, H // 3) + 0.035 * noise(51, 27) + 0.017 * noise(8, 3),
    )
    edge = np.minimum.reduce((x, y, 1 - x, 1 - y))
    scars = noise(W // 3, H // 3) + 0.64 * noise(53, 32) + 0.31 * grain
    a = mix(a, (74, 46, 26), np.clip((scars - 2.21 + 1.72 * exp(edge / 0.022)) * weather, 0, 0.86))
    a += (18 * exp((edge - 0.021) / 0.005) - 20 * exp((edge - 0.008) / 0.007))[:, :, None]
    a = mix(a, (79, 66, 52), (0.60 + 0.25 * grain + 0.20 * scars) * exp(y / 0.081) * 0.56 * weather)
    return a


canvas(384, 384)
body = grime((215, 140, 0))
photo("Yellow", body)
# The door has its own rolled seam. The low mesh carries the seal in the bake.
edge = np.maximum(abs(x - 0.5) - 0.443, (abs(y - 0.5) - 0.417) * 0.39)
body *= 1 + (0.11 * exp((edge - 0.006) / 0.004) - 0.55 * exp(edge / 0.004))[:, :, None]
for u in (0.079, 0.921):
    for v in (0.143, 0.857):
        bolt = np.hypot(x - u, (y - v) * 0.414)
        body = mix(body, (85, 78, 64), np.clip(1.65 - bolt * 140, 0, 1))
        body += (45 * exp((bolt - 0.007) / 0.0028))[:, :, None]
photo("Hatch", body)
photo(
    "Zinc",
    grime((151, 150, 147))
    * (1 + 0.07 * noise(131, 158) + 0.21 * exp((x - 0.047) / 0.025) - 0.17 * exp((x - 0.94) / 0.033))[
        :, :, None
    ],
)
photo("Alloy", grime((91, 87, 82)))
photo("Boot", grime((41, 39, 38), 0.22))

canvas(384, 384)
r = np.hypot(x - 0.5, y - 0.5)
# Pressed glass has a shallow concentric bullseye and fine prismatic facets.
for name, color in [("Red", (216, 51, 54)), ("Caution", (255, 156, 2)), ("Emerald", (40, 135, 85))]:
    dots = 0.24 * np.sin(159 * x) * np.cos(158 * y) + 0.039 * np.cos(165 * r)
    scale = 0.91 + dots - 0.38 * exp((r - 0.5) / 0.078) + 0.13 * exp((y - 0.34) / 0.09)
    glass = tone(color, scale)
    arc = (
        exp((np.hypot(x - 0.469, 1.25 * (y - 0.40)) - 0.257) / 0.109)
        * exp((x - 0.42) / 0.31)
        * np.clip((y - 0.45) * 10, 0, 1)
    )
    glass += (115 * arc + 89 * exp((x - 0.296) / 0.041) * exp((y - 0.597) / 0.017))[:, :, None]
    photo(name, glass)
canvas(384, 768)
a = grime((66, 65, 63), 0.52)
for v in (0.086, 0.34, 0.641, 0.919):
    for u in (0.093, 0.907):
        r = np.hypot((x - u) * 0.422, y - v)
        a += (98 * exp(r / 0.013) - 55 * exp((r - 0.017) / 0.003) + 49 * exp((r - 0.012) / 0.004))[
            :, :, None
        ]
d = np.minimum(abs(x - 0.043), abs(x - 0.957))
a += (38 * exp(d / 0.005) - 18 * exp((d - 0.009) / 0.007))[:, :, None]
photo("Housing", a)
canvas(384, 384)
r = np.hypot(x - 0.5, y - 0.5)
theta = np.arctan2(y - 0.5, x - 0.5)
a = grime((37, 35, 32), 0.58)
a += (
    10 * exp((r - 0.392) / 0.044)
    - 14 * exp((r - 0.34) / 0.008)
    + 8 * np.cos(theta * 31) * exp((r - 0.451) / 0.031)
)[:, :, None]
cap = grime((131, 119, 106))
cap *= (
    1
    + (
        -0.44 * exp((r - 0.255) / 0.014)
        + 0.25 * exp((r - 0.279) / 0.009)
        - 0.29 * exp((r - 0.139) / 0.009)
        + 0.21 * exp((r - 0.121) / 0.012)
        - 0.108 * np.sin(theta * 2)
    )[:, :, None]
)
for j in range(4):
    d = np.hypot(x - 0.50 - 0.193 * np.cos(j * np.pi / 2), y - 0.5 - 0.193 * np.sin(j * np.pi / 2))
    cap += (47 * exp((d - 0.020) / 0.006) - 101 * exp(d / 0.02))[:, :, None]
a = mix(a, cap, np.clip((0.297 - r) * 350, 0, 1))
photo("Rim", a)
canvas(192, 768)
a = grime((38, 37, 36), 0.35)
cut = np.abs((y * 24 + 0.22 * np.cos(4 * np.pi * x)) % 1 - 0.5)
a += (10 * exp((cut - 0.07) / 0.035) - 18 * exp(cut / 0.057) - 21 * exp((abs(x - 0.50) - 0.235) / 0.030))[
    :, :, None
]
photo("Tread", a)
