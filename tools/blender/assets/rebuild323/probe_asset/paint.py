from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/probe_asset_028")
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


def metal(name, c):
    salt = noise(W, H)
    oxidation = noise(47, 53)
    wear = noise(20, 52) + 0.43 * salt + 0.41 * oxidation
    pits = np.clip(wear - 1.83, 0, 1)
    a = 1 + 0.084 * salt + 0.09 * oxidation + 0.044 * noise(15)
    a += 0.19 * exp((x - 0.183) / 0.034) - 0.158 * exp((x - 0.861) / 0.081)
    a -= 0.36 * pits
    if name == "handle":
        emboss = np.maximum(0, np.sin(y * 139)) ** 3
        a -= 0.19 * emboss * np.clip((y - 0.51) * 14, 0, 1)
    if name == "iron":
        a += 0.068 * noise(86, 7) + 0.08 * noise(17)
        for i in (0.21, 0.326, 0.674, 0.79):
            mask = np.clip((0.738 + 0.046 * noise(6) - y) * 39, 0, 1)
            a += mask * (-0.32 * exp((x - i - 0.016) / 0.014) + 0.56 * exp((x - i) / 0.017))
        saltline = np.clip((0.26 + 0.06 * noise(25) + 0.03 * salt + 0.014 * oxidation - y) * 38, 0, 1)
        a += saltline * 1.31
        a += 0.85 * exp((y - 0.992) / 0.012) + 0.51 * exp((np.minimum(x, 1 - x) - 0.014) / 0.009)
    img = tone(c, a)
    if name in ("handle", "grip", "red", "black", "tin"):
        img = mix(img, (163, 160, 147), np.clip((wear - 1.78) * 0.8, 0, 1))
    photo(name, img)


canvas(128, 320)
for name, c in [
    ("tin", (200, 200, 201)),
    ("red", (195, 48, 9)),
    ("black", (35, 32, 28)),
    ("handle", (195, 91, 17)),
    ("grip", (204, 98, 22)),
]:
    metal(name, c)
canvas(320, 320)
metal("iron", (47, 46, 46))


def snow(cut):
    pressure = noise(23, 14)
    crushed = noise(73, 51)
    frost = noise(W, H)
    pebbles = np.maximum(0.0, noise(52, 41) + 0.34 * crushed - 0.32)
    alt = 0.74 * pebbles + 0.48 * crushed + 0.38 * noise(179, 124) + 0.24 * noise(271, 189) + 0.11 * frost
    relief = np.roll(alt, -1, 0) - np.roll(alt, 1, 0) + np.roll(alt, -2, 1) - np.roll(alt, 2, 1)
    a = 1 + 0.122 * relief + 0.051 * pressure + 0.037 * frost + 0.021 * alt
    if cut:
        # Packed face shadows, crumbling shoulders, and dirt in the blade's shallow scrape.
        a -= 0.335 * exp((x - 0.485) / 0.16) * exp((y - 0.327) / 0.152)
        a -= 0.232 * exp((x - 0.674) / 0.121) * exp((y - 0.399) / 0.158)
        a += 0.126 * exp((y + 0.025 * crushed - 0.54) / 0.071)
        a -= 0.134 * exp((y - 0.032) / 0.073)
    photo("bank" if cut else "snow", tone((192, 200, 219), a))


canvas(768, 640)
snow(True)
canvas(256, 256)
snow(False)
