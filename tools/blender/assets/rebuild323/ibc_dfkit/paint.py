from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/ibc_dfkit_062")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(11842)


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


canvas(768, 704)
z = y * 1.08 + 0.073
spots = noise(W, H)
stain = noise(180, 9) + 0.6 * noise(82, 6) + 0.42 * noise(291, 28)
field = noise(44, 41)
a = tone((211, 188, 157), 1 + 0.018 * spots + 0.018 * field + 0.013 * noise(8) + 0.016 * stain)
a *= 1 - (0.11 * exp((z - 0.165) / 0.105) + 0.047 * exp((z - 0.99) / 0.06))[:, :, None]
runs = np.clip(0.47 * stain + 0.22 * field + 0.24 * noise(142) - 0.51, 0, 1)
rust = 0.63 * exp((z - 0.980) / 0.22) + 0.58 * exp((z - 0.17) / 0.19)
dirt = np.clip(0.42 * spots + 0.4 * noise(387, 355) + 0.08 * field - 1.0, 0, 1)
a = mix(a, (129, 88, 48), runs * (rust + 0.16) + dirt)
a = mix(a, (113, 79, 48), exp((z - 0.166) / 0.095) * (0.41 + 0.23 * noise(436) + 0.14 * field))
for h in (0.46, 0.747, 1.04):
    a *= 1 - (0.112 * exp((z - h + 0.011) / 0.026))[:, :, None]
photo("Blowmould", a)
canvas(512, 96)
patina = noise(512, 96) * 0.089 + noise(206, 38) * 0.136 + 0.08 * noise(33, 7)
a = tone((126, 123, 117), 1 + patina + 0.15 * np.cos((y - 0.61) * 6.28) + 0.15 * exp((y - 0.675) / 0.08))
a = mix(a, (126, 65, 18), np.clip(0.58 * noise(72, 11) + 0.49 * noise(202, 32) - 1.25, 0, 0.93))
photo("Zinc", np.vstack((a * 1.18, a * 0.79)))
canvas(384, 224)
grit = noise(W, H) + 0.52 * noise(124, 73)


def battered(rgb):
    a = tone(rgb, 1 + 0.13 * grit + 0.075 * noise(43, 24))
    d = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    return mix(a, (141, 112, 77), np.clip((grit - 1.87) * 0.74 + 0.66 * exp(d / 0.041), 0, 0.82))


a = battered((60, 58, 57))
a += ((exp((y - 0.07) / 0.014) + exp((y - 0.93) / 0.014)) * 25)[:, :, None]
photo("Graphite", a)
a = battered((193, 135, 57))
a = mix(a, battered((59, 53, 46)), (x > 0.129) & (x < 0.872) & (y > 0.53) & (y < 0.715))
for u in (0.16, 0.84):
    a += ((exp((x - u) / 0.013) * exp((y - 0.63) / 0.027)) * 80)[:, :, None]
photo("Placard", a)
a = battered((36, 35, 34))
phase = np.abs((x * 13) % 1 - 0.5)
a += (
    (0.7 + 0.28 * grit)
    * (46 * exp((phase - 0.079) / 0.037) - 21 * exp(phase / 0.075))
    * np.clip((y - 0.2) * 20, 0, 1)
)[:, :, None]
a += (27 * exp((y - 0.158) / 0.017) - 13 * exp((y - 0.225) / 0.023))[:, :, None]
photo("Cap", a)
a = battered((111, 66, 49))
r = np.hypot(x - 0.5, y - 0.5)
a += (31 * exp((r - 0.372) / 0.02) - 29 * exp((r - 0.416) / 0.021) + 37 * exp((r - 0.355) / 0.007))[
    :, :, None
]
a = mix(a, (32, 23, 19), (r > 0.38) & (np.cos(np.arctan2(y - 0.5, x - 0.5) * 8) > 0.88))
photo("Oxide", a)
