from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/bag_dfkit_044")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(8404)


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


def textile():
    canvas(896, 768)
    frost = noise(W, H)
    u = x + 0.0014 * noise(13, 9) + 0.0006 * noise(88, 73)
    v = y + 0.0021 * noise(9, 12) + 0.0008 * noise(86, 94)
    d = abs(u - 0.5)
    seam = abs(d - 0.126)
    warp = np.sin(u * 2 * np.pi * 176)
    weft = np.sin(v * 2 * np.pi * 165)
    f = (
        1
        + 0.141 * warp
        + 0.102 * weft
        + 0.119 * warp * weft
        + 0.062 * frost
        + 0.025 * noise(57, 62)
        + 0.03 * noise(10, 11)
    )
    for fold in (0.064, 0.17, 0.27):
        dist = v - fold - abs(seam) * (0.35 + fold * 2) + 0.013 * noise(6, 9)
        f += exp(seam / 0.18) * (-0.19 * exp(dist / 0.018) + 0.101 * exp((dist - 0.023) / 0.023))
    for k in (0.28, 0.59, 1.08):
        dist = d - 0.126 - (1 - v) * k + 0.009 * noise(8, 5)
        f += exp((v - 0.97) / 0.29) * (-0.19 * exp(dist / 0.014) + 0.105 * exp((dist + 0.018) / 0.016))
    f -= 0.31 * exp(seam / 0.0025)
    f += 0.15 * exp((seam - 0.004) / 0.003) - 0.067 * exp((seam - 0.011) / 0.008)
    f += 0.12 * exp((seam - 0.004) / 0.0015) * np.sin(v * 788)
    f -= 0.106 * exp((v - 0.942) / 0.004) + 0.14 * exp((v - 0.989) / 0.003)
    f += 0.083 * exp((v - 0.95) / 0.007)
    f += 0.105 * exp((v - 0.966) / 0.046)
    dust = np.clip((0.303 - v) * 2.3 + 0.121 * noise(23, 17), 0, 1)
    mask = np.maximum(0, np.minimum(1, (0.015 - abs(abs(v - 0.797) - 0.032)) * 354))
    base = mix(tone((128, 117, 105), np.ones_like(d)), (100, 92, 83), mask)
    photo("canvas", mix(base, (89, 68, 47), dust) * f[:, :, None])
    photo("liner", tone((140, 125, 105), f * (0.68 + 0.32 * y)))
    canvas(128, 768)
    g = 1 + 0.135 * np.sin(x * 124) + 0.069 * np.sin(y * 844) + 0.093 * noise(W, H) + 0.076 * noise(54, 8)
    g += 0.17 * exp((abs(x - 0.5) - 0.462) / 0.018) - 0.28 * exp((abs(x - 0.5) - 0.493) / 0.01)
    h = np.minimum(y, 1 - y)
    g += (
        0.56
        * (np.cos(y * 366) > 0)
        * (
            (exp((h - 0.018) / 0.003) + exp((h - 0.135) / 0.003) + exp((abs(x - 0.5) - 0.408) / 0.016))
            * (h < 0.14)
            + exp((abs(x - 0.5) - abs(h - 0.077) * 7) / 0.022) * (h < 0.14)
        )
    )
    photo("webbing", tone((71, 60, 45), g))
    canvas(512, 512)
    grains = noise(217) + noise(W) * 0.76
    grit = np.maximum(0, noise(106) + noise(47) * 0.44 - 1.24)
    f = 1 + 0.17 * grains + 0.045 * noise(29) + 0.26 * np.roll(grit, 2, 1) - 0.46 * grit
    f -= 0.39 * np.clip((np.maximum(abs(x - 0.5), abs(y - 0.5)) - 0.249) * 6, 0, 1)
    photo("grit", tone((155, 114, 72), f))


textile()
