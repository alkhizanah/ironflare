"""Independent satin coats, bare steel at the pressed ribs, six sawn planks."""

from charts import *
import numpy as np
from PIL import Image
from pathlib import Path

rng = np.random.default_rng(5404)
atlas = Image.new("RGB", (SIZE, SIZE))


def noise(w, h):
    return np.asarray(
        Image.fromarray(rng.standard_normal((h, w)).astype("f")).resize((W, H), Image.Resampling.BICUBIC)
    )


def fade(x, d):
    return np.exp(-((x / d) ** 2))


def metal(base, lid):
    field = noise(18, 10) * 2 + noise(53, 39) * 2.1 + 2.4 * grit
    attr = noise(W // 2, H // 2)
    r = np.hypot(u - 0.5, v - 0.5)
    if lid:
        dz = 0.49 - r
        field += -35 * fade(dz, 0.025) + 9 * fade(dz - 0.045, 0.013) + 8
        wear = fade(dz, 0.037)
    else:
        z = 0.15 + v * 0.87
        wear = fade(z - 0.161, 0.018) + fade(z - 1.01, 0.021)
        for bead in (0.432, 0.725):
            field += -31 * fade(z - bead + 0.012, 0.008) + 19 * fade(z - bead - 0.006, 0.006)
            wear += fade(z - bead, 0.011)
        field += (
            -49 * fade(z - 0.159, 0.006)
            - 38 * fade(z - 1.00, 0.006)
            + 23 * fade(z - 1.013, 0.005)
            + 12 * fade(z - 0.165, 0.004)
        )
        field += 2 * noise(115, 4) + 2.3 * noise(13, 4)
        for j in range(22):
            x = rng.uniform()
            y = rng.choice([0.99, 0.666, 0.334]) + rng.uniform(-0.013, 0.013)
            length = rng.uniform(0.031, 0.28)
            taper = np.clip((y - v) / length, 0, 1)
            dribble = fade(u - x + 0.0018 * np.sin(13 * v + 6 * x), 0.0018)
            field -= rng.uniform(8, 34) * dribble * (v < y) * (1 - taper)
        seam = rng.uniform(0.16, 0.86)
        field += 8 * fade(u - seam - 0.004, 0.0026) - 16 * fade(u - seam, 0.0022)
    rgb = base + field[:, :, None]
    flake = grit * 0.31 + attr + noise(W // 5, H // 6) * 0.53 + wear * 1.24
    rgb[flake > 2.58] = (99, 65, 46)
    rgb[flake > 2.95] = (135, 120, 104)
    rgb[flake > 3.61] = (168, 160, 151)
    return rgb


def wood(key):
    wav = noise(7, 9)
    if key == "end":
        q = np.hypot(0.79 * u + 0.61, v - 0.31) + 0.013 * wav
        return (130, 95, 62) + (12 * grit + 12 * noise(27, 19) + 11 * np.cos(162 * q) - 21 * edge)[:, :, None]
    k = PINE.index(key) if key in PINE else 6
    dist = v + 0.031 * np.sin(u * 3 + k) + 0.013 * wav
    knot = np.hypot((u - rng.uniform(0.16, 0.84)) * 2.7, (v - rng.uniform(0.17, 0.79)) * 1.3)
    dist += 0.063 * fade(knot, 0.14)
    field = (
        10 * noise(3, 59)
        + 11 * grit
        + 11 * noise(8, 11)
        + 6 * np.sin(94 * dist + wav)
        + 3 * np.sin(241 * dist)
    )
    field += -56 * fade(knot, 0.082) - 21 * fade(knot, 0.171) * np.cos(172 * knot) - 28 * edge
    field += 18 * fade(d - 0.012, 0.006)
    if key in PINE:
        for x in (0.061, 0.496, 0.937):
            for y in (0.18, 0.82):
                r = np.hypot((u - x) * 3.5, v - y)
                field += -59 * fade(r, 0.054) + 16 * fade(r - 0.049, 0.013) - 78 * (r < 0.032)
        for x in (0, 1):
            for i in range(4):
                field -= (
                    46
                    * fade(u - x, rng.uniform(0.07, 0.22))
                    * fade(v - rng.uniform(0.12, 0.88) + 0.01 * wav, 0.005)
                )
    return (132, 98, 66) + (field + [1, -14, -3, 12, 3, -9, -21][k])[:, :, None]


for key, (x, y, W, H) in CHART.items():
    u, v = np.meshgrid(
        np.linspace(-4 / (W - 8), 1 + 4 / (W - 8), W), np.linspace(1 + 4 / (H - 8), -4 / (H - 8), H)
    )
    d = np.minimum.reduce([u, v, 1 - u, 1 - v])
    grit = noise(W, H)
    edge = fade(d, 0.012)
    if key.split()[0] in COATS:
        rgb = metal(COATS[key.split()[0]], "lid" in key)
    elif key in ("plug", "washer"):
        r = np.hypot(u - 0.5, v - 0.5)
        g = (
            grit * 6
            + noise(19, 16) * 5
            - 48 * fade(r - 0.383, 0.03)
            - 25 * edge
            + 19 * fade(r - 0.431, 0.035)
        )
        g -= 39 * ((abs(v - 0.5) < 0.052) & (abs(u - 0.5) < 0.18))
        rgb = ((165, 161, 150) if key == "plug" else (83, 75, 63)) + g[:, :, None]
    else:
        rgb = wood(key)
    atlas.paste(Image.fromarray(np.clip(rgb, 0, 255).astype("uint8")), (x, SIZE - y - H))
folder = Path.home() / "ssd/tmp/drums_studio"
folder.mkdir(parents=True, exist_ok=True)
atlas.save(folder / "054.jpg", quality=91, subsampling=0)
