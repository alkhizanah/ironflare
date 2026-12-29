"""Packed crystalline snow, shoulder crusts and tamped joints."""

from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/fort_mif_018")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(18058)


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


def bed(color, mode="wall"):
    # Subtractive scoops from a shovel, coarse granules, and a dusting of finer snow.
    pressure = noise(9, 5)
    ripple = noise(24, 17) + 0.61 * noise(47, 35)
    grain = noise(115, 65)
    powder = noise(244, 136)
    crumbs = np.maximum(0.0, noise(58, 34) + 0.43 * grain + 0.2 * powder - 0.43)
    surface = 0.15 * ripple + 0.41 * crumbs + 0.22 * grain + 0.14 * powder + 0.095 * noise(W, H)
    for i in range(11):
        u, v = rng.uniform(0, 1, 2)
        s = rng.uniform(-1.1, 1.1)
        q = (y - v - s * (x - u) + 0.006 * ripple) / rng.uniform(0.009, 0.031)
        surface -= rng.uniform(0.12, 0.49) * exp(q) * exp((x - u) / rng.uniform(0.025, 0.15))
    # Directional relief is baked at several scales; neither an emissive shader nor a photo.
    dx = np.roll(surface, -1, 1) - np.roll(surface, 1, 1)
    dy = np.roll(surface, -1, 0) - np.roll(surface, 1, 0)
    a = 0.025 * pressure + 0.019 * ripple + 0.026 * noise(W, H) + 0.151 * (dx + dy) + 0.033 * surface
    if mode == "bank":
        radius = np.hypot(x - 0.5, y - 0.5) + 0.016 * ripple
        a += 0.18 * exp(radius / 0.24) - 0.151 * exp((radius - 0.428) / 0.06) + 0.018 * pressure
        return tone(color, 1 + a)
    # Distort the crease on both sidewalls. Clots rise up at the feet of the tamped blocks.
    d = np.minimum(x, 1 - x)
    track = 0.009 * noise(8, 6) + 0.004 * ripple + 0.003 * grain
    dist = np.abs(d + track)
    clay = np.clip(0.55 + 0.19 * pressure + 0.2 * grain + 0.15 * ripple + 0.09 * powder, 0, 1)
    lip = -0.27 * exp(dist / 0.014) - 0.113 * exp(dist / 0.039) + 0.08 * exp((dist - 0.037) / 0.019)
    if mode == "cap":
        crown = np.minimum(y, 1 - y) + 0.015 * ripple
        return tone(color, 1 + a + lip * (0.98 - 0.5 * clay) - 0.15 * exp((crown - 0.015) / 0.116))
    foot = y + 0.012 * ripple + 0.025 * noise(9, 4) + 0.009 * grain
    dark = -0.315 * exp((foot - 0.074) / 0.065) - 0.091 * exp(foot / 0.265)
    frost = 0.16 * np.clip((0.228 - foot) * 9, 0, 1) * clay + 0.073 * exp((foot - 0.16) / 0.039)
    a += lip * (1.19 - 0.69 * clay) + dark + frost + 0.057 * y
    a -= 0.148 * exp((dist / 0.05)) * exp((y - 0.11) / 0.14)
    return tone(color, 1 + a + 0.09 * exp((foot - 0.961) / 0.099))


canvas(448, 224)

# Calibrated for the soft bounce on the inside faces and diffuse skylight on the outer faces.
slots = [(138, 146, 162)] * 4 + [(124, 132, 149)] * 3 + [(137, 146, 163)]
atlas = np.vstack([np.hstack([bed(c) for c in slots[i : i + 2]]) for i in (6, 4, 2, 0)])
photo("Tamped", atlas)
canvas(512, 256)
exposed = bed((183, 194, 211), "cap")
shadowed = bed((136, 146, 163), "cap")
canvas(512, 512)
banks = bed((135, 145, 164), "bank")
photo("Powder", np.vstack([exposed, shadowed, banks]))
