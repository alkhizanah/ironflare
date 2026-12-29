"""Bake galvanized fittings, painted instruments and wind-scoured snow at their unwrapped scale."""

from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/mast_mif_023")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(2339)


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


def tile(c, label):
    patina = noise(9, 19)
    grain = noise(56, 100)
    zinc = noise(22, 44)
    salt = noise(W, H)
    d = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    wash = 0.07 * patina + 0.062 * grain + 0.075 * zinc + 0.084 * salt
    oxide = np.clip((zinc + 0.37 * grain + 0.37 * salt - 1.6) * 1.5, 0, 1)
    if label == "wood":
        u = x + 0.027 * noise(10, 5)
        fibers = noise(95, 5) + 0.55 * noise(156, 28)
        wash = (
            0.14 * patina
            + 0.11 * wash
            + 0.12 * fibers
            + 0.083 * salt
            + 0.058 * np.sin(148 * u + noise(6))
        )
        wash -= 0.38 * exp((abs(x - 0.5) - 0.004) / 0.009) + 0.24 * exp((x - 0.7) / 0.004)
    if label == "wire":
        wash += (
            0.18 * np.sin(89 * x + 420 * y)
            + 0.24 * exp((x - 0.163) / 0.06)
            - 0.34 * exp((x - 0.84) / 0.11)
        )
    if label in ("graphite", "tie", "brace", "zinc", "cabinet", "pilot", "anchor", "wood", "cup"):
        wash += 0.22 * exp((x - 0.095) / 0.05) - 0.25 * exp((x - 0.97) / 0.044)
        wash += 0.16 * exp((d - 0.04) / 0.023) - 0.24 * exp((d - 0.008) / 0.012)
    if label in ("front", "back", "cabinet"):
        wash *= 0.54
        wash += 0.17 * exp((d - 0.038) / 0.008) - 0.41 * exp((d - 0.022) / 0.012)
        corrosion = np.clip((0.24 - d) * 6, 0.0, 1)
        oxide *= 0.35 + 1.93 * corrosion
        wash -= 0.18 * oxide
    if label == "ice":
        wash = 0.037 * grain + 0.075 * salt + 0.023 * patina + 0.019 * zinc + 0.10 * y
        oxide = 0 * x
    if label == "ivory":
        wash = (
            wash * 0.38
            + 0.118 * exp((y - 0.61) / 0.18)
            - 0.364 * exp((y - 0.016) / 0.17)
            - 0.10 * exp((y - 0.933) / 0.06)
        )
    if label == "stake":
        wash *= 0.68
    if label == "tangerine":
        wash = wash * 0.33 + 0.12 * exp((d - 0.045) / 0.018) - 0.27 * exp(d / 0.026)
    a = tone(c, 1 + wash)
    if label in ("front", "back", "cabinet", "ivory", "graphite", "zinc", "wood", "tie"):
        a = mix(a, (78, 51, 33), oxide * 0.91)
    if label == "stake":
        a = mix(a, (26, 28, 27), ((y > 0.369) & (y < 0.526) | (y > 0.692) & (y < 0.839)).astype("f"))
    if label == "cabinet":
        for h in (0.566, 0.708, 0.85):
            a *= (
                1
                - (0.85 * exp((y - h) / 0.052) * np.clip((np.minimum(x, 1 - x) - 0.102) * 150, 0, 1))[
                    :, :, None
                ]
            )
    if label in ("front", "back", "cabinet", "tie", "anchor", "wood"):
        if label in ("tie", "wood"):
            pos = [(0.5, 0.102), (0.5, 0.898)]
        elif label == "anchor":
            pos = [(0.5, 0.55)]
        else:
            pos = [(i, j) for i in (0.087, 0.913) for j in (0.068, 0.932)]
        for u, v in pos:
            dx, dy = (x - u), (y - v) * (1.4 if len(pos) > 2 else 1)
            r = np.hypot(dx, dy * (3.6 if label == "wood" else 1)) / (0.048 if len(pos) > 2 else 0.079)
            a = mix(a, (41, 36, 34), np.clip(2.7 - r * 1.81, 0, 1))
            a = mix(
                a,
                tone((160, 159, 155), 1 + 0.52 * dy / 0.045 + 0.1 * grain),
                np.clip((0.836 - r) * 12, 0, 1),
            )
            a = mix(a, (39, 38, 36), np.clip((0.31 - r) * 9, 0, 1))
    return a


def sheet(name, palette, w, h):
    canvas(w, h)
    ts = [tile(c, t) for t, c in palette]
    photo(name, np.vstack([np.hstack(ts[i : i + 4]) for i in (4, 0)]))


sheet(
    "Metal",
    [
        ("graphite", (97, 96, 90)),
        ("zinc", (136, 135, 130)),
        ("tie", (133, 135, 130)),
        ("wire", (42, 42, 37)),
        ("brace", (50, 60, 49)),
        ("anchor", (83, 82, 77)),
        ("cup", (43, 45, 43)),
        ("pilot", (26, 26, 24)),
    ],
    128,
    320,
)
sheet(
    "Paint",
    [
        ("front", (93, 152, 196)),
        ("back", (80, 120, 153)),
        ("cabinet", (135, 137, 136)),
        ("tangerine", (189, 77, 5)),
        ("stake", (81, 106, 78)),
        ("wood", (78, 71, 63)),
        ("ice", (230, 235, 249)),
        ("ivory", (240, 231, 211)),
    ],
    224,
    256,
)
