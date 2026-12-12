"""Bake surface wear under the existing paint and light sources."""

import numpy as np
from PIL import Image, ImageDraw


def noise(rng, size, cells):
    coarse = Image.fromarray(rng.integers(0, 256, cells[::-1], dtype=np.uint8))
    return (
        np.asarray(coarse.resize(size, Image.Resampling.BICUBIC), dtype=np.float32)
        / 255
        - 0.5
    )


def enamel(source, seed, vertical=True):
    # Scale all marks in atlas space, so screws and scratches stay small on a wall.
    rng = np.random.default_rng(seed)
    w, h = source.size
    base = np.asarray(source, dtype=np.float32)
    y, x = np.mgrid[:h, :w]
    grain = noise(rng, (w, h), (max(w // 29, 3), max(h // 21, 3)))
    brush = noise(rng, (w, h), (max(w // 3, 4), max(h // 37, 4)))
    scratches = Image.new("L", (w, h), 128)
    d = ImageDraw.Draw(scratches)
    for _ in range(max(w * h // 170, 3)):
        px, py = int(rng.integers(w)), int(rng.integers(h))
        length = int(rng.integers(1, max(3, w // 40)))
        d.line(
            (px, py, px + length, py + int(rng.integers(-1, 2))),
            fill=int(rng.choice((117, 122, 133, 141, 148))),
        )
    marks = np.asarray(scratches, dtype=np.float32) - 128
    mix = grain * 13 + brush * 5 + marks
    if vertical:
        # Faint drain tracks below fasteners, with wider soot accumulation under lips.
        tracks = np.maximum(
            0, noise(rng, (w, h), (max(4, w // 6), max(2, h // 60))) - 0.1
        )
        mix -= tracks * 19 * np.exp(-y / (h * 0.7))
        mix -= np.exp(-y / max(2, h * 0.05)) * 9
    luminance = base.mean(axis=2)
    painted = np.clip((185 - luminance) / 90, 0, 1)
    arr = base + (mix * painted)[:, :, None]
    # A restrained grazing highlight in the brushed clear coat. Dark recesses stay matte.
    angle = x / w + 0.17 * y / h
    stripe = np.exp(-(((angle - 0.41) / 0.085) ** 2)) + 0.4 * np.exp(
        -(((angle - 0.79) / 0.045) ** 2)
    )
    smooth = np.clip((luminance - 35) / 43, 0, 1)
    arr += (stripe * smooth * (0.64 + 0.36 * (grain + 0.5)))[:, :, None] * np.array(
        (4.0, 5.6, 6.7)
    )

    arr[:, :, 0] += grain * 2
    arr[:, :, 2] -= grain * 2
    return Image.fromarray(np.uint8(np.clip(arr, 0, 255)))


def glazing(source, seed):
    rng = np.random.default_rng(seed)
    w, h = source.size
    arr = np.asarray(source, dtype=np.float32)
    y, x = np.mgrid[:h, :w]
    # Soft reflections cross the glass; backlit interior panes retain their warmth.
    cloudy = noise(rng, (w, h), (7, 11))
    spec = np.exp(-(((x / w - 0.69 - y / h * 0.24) / 0.075) ** 2)) * 0.8
    value = arr.mean(axis=2)
    glass = np.clip((value - 34) / 42, 0, 1)
    shadow = np.clip((165 - value) / 95, 0, 1)
    arr *= 1 + ((cloudy * 0.20 - 0.035) * glass)[:, :, None]
    arr += (spec * glass * shadow)[:, :, None] * np.array((12, 24, 31))
    return Image.fromarray(np.uint8(np.clip(arr, 0, 255)))


def concrete(source):
    w, h = source.size
    rng = np.random.default_rng(63)
    broad = noise(rng, (w, h), (14, 16))
    pores = noise(rng, (w, h), (w // 2, h // 2))
    stains = noise(rng, (w, h), (23, 27))
    arr = np.asarray(source, dtype=np.float32)
    grit = 9 * broad + 7 * pores - 18 * np.maximum(0, 0.03 - stains) ** 1.55
    arr += grit[:, :, None]
    arr[:, :, 0] += 2 * broad
    return Image.fromarray(np.uint8(np.clip(arr, 0, 255)))


def finish_patch(atlas, bounds, fn, seed):
    atlas.paste(fn(atlas.crop(bounds), seed), bounds[:2])


def alloy(image, dark, light, pivot=59):
    """Set dark recesses and bright machined edges independently for each substrate."""
    a = np.asarray(image, dtype=np.float32)
    y = a @ np.array((0.213, 0.715, 0.072))
    t = np.clip((y - 15) / (pivot + 29), 0, 1) ** 1.55
    result = np.asarray(dark) + (np.asarray(light) - np.asarray(dark)) * t[:, :, None]
    return Image.fromarray(np.uint8(np.clip(result, 0, 255)))


def room_light(image):
    """Bake a warm lamp above each lit pane while leaving the glass frame in shadow."""
    a = np.asarray(image, dtype=np.float32).copy()
    r, g, b = np.moveaxis(a, -1, 0)
    lit = np.clip((r - b - 12) / 44, 0, 1) * np.clip((r - 70) / 49, 0, 1)
    a[:, :, 0] += lit * (255 - r) * 0.87
    a[:, :, 1] += lit * (227 - g) * 0.47
    a[:, :, 2] += lit * (128 - b) * 0.17
    # Unlit glass takes its colour from the open night sky.
    dark = np.clip((84 - r) / 48, 0, 1)
    a *= (1 - 0.16 * dark)[:, :, None]
    a[:, :, 0] -= 6 * dark
    a[:, :, 1] += 6 * dark
    a[:, :, 2] += 2 * dark
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))
