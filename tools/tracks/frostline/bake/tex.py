import glob
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path.home() / "ssd/frostline"
OUT = ROOT / "pack/tex"
LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)


def load(name, key):
    f = glob.glob(str(ROOT / f"dl/tex/{name}/{name}_{key}_1k.jpg"))

    return np.asarray(Image.open(f[0]).convert("RGB"), np.float32) / 255


def save(a, path):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path)


def grade(rgb, tint, sat, mean, lift=0.0):
    lum = rgb @ LUM
    grey = lum[..., None]
    out = grey + (rgb - grey) * sat
    out = out * np.array(tint)
    out = out * (mean / max((out @ LUM).mean(), 1e-4))

    return out + (1 - out) * lift


def flatten(rgb, keep):
    lum = rgb @ LUM
    f = np.fft.fft2(lum)
    n = lum.shape[0]
    k = np.fft.fftfreq(n)
    g = np.exp(-2 * (np.pi * 48) ** 2 * (k[:, None] ** 2 + k[None, :] ** 2))
    low = np.real(np.fft.ifft2(f * g))

    return rgb * ((low.mean() + (low - low.mean()) * keep) / np.maximum(low, 1e-3))[..., None]


def blur(a, radius):
    n = a.shape[0]
    k = np.fft.fftfreq(n)
    g = np.exp(-2 * (np.pi * radius) ** 2 * (k[:, None] ** 2 + k[None, :] ** 2))

    return np.real(np.fft.ifft2(np.fft.fft2(a, axes=(0, 1)) * g[..., None], axes=(0, 1)))


def heal(rgb, drop):
    soft = blur(rgb, 10)

    for _ in range(3):
        lum = rgb @ LUM
        dark = np.clip(((soft @ LUM) - lum - drop) / drop, 0, 1)
        dark = np.clip(blur(dark[..., None], 2)[..., 0] * 2.5, 0, 1)
        rgb = rgb * (1 - dark[..., None]) + soft * dark[..., None]
        soft = blur(rgb, 10)

    return rgb


def set_(name, src, tint, sat, mean, colour="diff", lift=0.0, keep=0.5, rough=None, heal_drop=None):
    rgb = load(src, colour)

    if heal_drop:
        rgb = heal(rgb, heal_drop)
    rgb = flatten(rgb, keep)
    save(grade(rgb, tint, sat, mean, lift), OUT / f"{name}_albedo.png")
    save(load(src, "nor_gl"), OUT / f"{name}_normal.png")
    r = load(src, "rough")[..., 0]

    if rough:
        r = np.clip(rough[0] + (r - r.mean()) * rough[1], 0, 1)

    save(np.repeat(r[..., None], 3, -1), OUT / f"{name}_rough.png")


set_("ruts", "snow_04", (0.96, 0.98, 1.03), 0.6, 0.55, keep=0.6, rough=(0.55, 0.6))
set_("snow_field", "snow_field_aerial", (0.95, 0.98, 1.04), 0.5, 0.82, colour="col", keep=0.5, rough=(0.6, 0.6))
set_("slush", "asphalt_snow", (0.97, 0.99, 1.03), 0.5, 0.42, keep=0.4, rough=(0.45, 0.7))
set_("rock", "rock_face_03", (0.90, 0.95, 1.05), 0.25, 0.36, keep=0.6)
set_("cliff", "cliff_side", (0.88, 0.94, 1.06), 0.18, 0.34, keep=0.6)
set_("gravel", "rocky_gravel", (0.92, 0.95, 1.02), 0.25, 0.34, keep=0.4)
set_("bark", "knotted_pine_bark", (1.0, 0.95, 0.90), 0.9, 0.22, keep=0.6)
set_("planks", "brown_planks_05", (1.05, 0.92, 0.78), 1.6, 0.34, keep=0.7)
set_("planks_dark", "stained_pine", (1.0, 1.0, 1.0), 1.0, 0.16, keep=0.7)
set_("roof", "grey_roof_tiles", (0.95, 0.97, 1.0), 0.6, 0.24, keep=0.7)
print("ok")
