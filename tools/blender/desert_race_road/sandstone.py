"""Paint the tileable sandstone sheet shared by the Frontier circuit rocks.

    python3 sandstone.py <output.jpg>

The relief comes from irregular beds, block joints and wind-worn faces. The
fine grain comes from the CC0 Poly Haven scans in frontier/photo_surfaces.jpg.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "frontier")]

from fr_photo_sources import photo

SIZE = 1024
LUMA = np.array([0.24, 0.63, 0.13])
BEDS = np.array([
    [0.88, 0.40, 0.23],
    [0.74, 0.27, 0.18],
    [0.97, 0.52, 0.29],
    [0.80, 0.32, 0.20],
    [0.66, 0.24, 0.17],
    [0.98, 0.62, 0.38],
    [0.84, 0.36, 0.21],
    [0.72, 0.27, 0.18],
    [0.93, 0.47, 0.26],
    [0.78, 0.31, 0.19],
    [0.92, 0.53, 0.31],
])
LAYERS = np.array([
    [0.60, 0.21, 0.15],
    [0.96, 0.54, 0.30],
    [0.80, 0.31, 0.19],
    [0.98, 0.66, 0.42],
    [0.70, 0.25, 0.17],
])


def spectrum(seed, low, high, stretch=1.0, slope=1.6, shape=(SIZE, SIZE)):
    """Tileable noise. Stretch above one draws the features out along x."""
    rng = np.random.default_rng(seed)
    rows, columns = shape
    fy = np.fft.fftfreq(rows)[:, None] * rows
    fx = np.fft.rfftfreq(columns)[None] * columns
    f = np.sqrt((fx * stretch) ** 2 + fy**2)
    band = np.exp(-((low / np.maximum(f, 1e-6)) ** 4)) * np.exp(-((f / high) ** 4))
    level = np.where(f > 0, np.maximum(f, 1) ** -slope, 0) * band
    phase = np.exp(1j * rng.uniform(0, 2 * np.pi, level.shape))
    out = np.fft.irfft2(level * phase, shape)

    return out / out.std()


def blur(a, sigma):
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.rfftfreq(a.shape[1])[None]

    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * sigma) ** 2 * (fx**2 + fy**2)), a.shape)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def scan(name, repeat, shift):
    tile = photo(name).resize((SIZE // repeat, SIZE // repeat), Image.Resampling.LANCZOS)
    level = np.tile(np.asarray(tile, float) @ LUMA, (repeat, repeat))
    level = np.roll(level, shift, (0, 1))
    level = level / np.maximum(blur(level, 26), 1) - 1

    return np.clip(level / level.std(), -3, 2.4)


def bedding(rng, y, wander, count):
    """Distance below each bed top in pixels, with the bed index and height."""
    spans = rng.uniform(0.35, 1.0, count) ** 1.5
    tops = np.cumsum(spans) / spans.sum()
    v = (y + wander) % 1
    index = np.searchsorted(tops, v, side="right") % count
    top = np.concatenate([[0], tops[:-1]])[index]
    height = (spans / spans.sum())[index]

    return (v - top) * SIZE, index, height * SIZE


def joints(rng, x, index, down, height, count):
    """Pixel distance to the nearest steep joint in the same bed."""
    gap = np.full((SIZE, SIZE), 1e3)
    block = np.zeros((SIZE, SIZE))

    for bed in range(count):
        mask = index == bed
        tall = float(height[mask].flat[0]) if mask.any() else 0

        if tall == 0:
            continue

        wide = max(1, round(SIZE / (tall * rng.uniform(1.3, 2.9))))
        cuts = np.sort((np.arange(wide) + rng.uniform(-0.38, 0.38, wide)) / wide % 1)
        lean = rng.uniform(-0.5, 0.5, wide)
        weight = rng.uniform(0.0, 1.0, wide)
        tone = rng.uniform(-1, 1, wide)
        near = np.full(mask.sum(), 1e3)
        side = np.full(mask.sum(), -1e3)
        value = np.zeros(mask.sum())

        for cut, tilt, soft, shade in zip(cuts, lean, weight, tone):
            d = ((x[mask] + tilt * down[mask] / SIZE - cut + 0.5) % 1 - 0.5) * SIZE
            near = np.minimum(near, np.abs(d) + (3.5 if soft < 0.3 else 0))
            ahead = np.where(d >= 0, d, d + SIZE)
            pick = (side < 0) | (ahead < side)
            value = np.where(pick, shade, value)
            side = np.where(pick, ahead, side)

        gap[mask] = near
        block[mask] = value

    return gap, block


def oxide(seed, y, wander, index, block, wear):
    """Iron colour: crimson and rust beds split into thin orange and pale layers."""
    rng = np.random.default_rng(seed)
    down, thin, height = bedding(rng, y, wander * 1.15 + 0.0012 * spectrum(seed + 1, 20, 160, 2.0), 38)
    pick = rng.integers(0, len(LAYERS), 38)[thin]
    weight = rng.uniform(0.10, 0.85, 38)[thin] * smooth(-1.3, 0.9, spectrum(seed + 2, 1, 9, 2.2))
    weight = weight * smooth(0, 5, np.minimum(down, height - down))
    rgb = BEDS[index % len(BEDS)]
    rgb = rgb + (LAYERS[pick] - rgb) * weight[..., None]
    rgb = rgb * (1 + rng.uniform(-0.24, 0.16, 38)[thin] * smooth(0, 4, np.minimum(down, height - down)))[..., None]
    rust = (0.30 * smooth(0.1, 1.8, spectrum(seed + 3, 2, 24, 0.8)))[..., None]
    rgb = rgb + (np.array([0.70, 0.26, 0.17]) - rgb) * rust
    bleach = np.clip(0.045 * block + 0.040 * wear, -0.10, 0.12)[..., None]

    return np.clip(rgb * (1 + bleach * [0.4, 1.0, 1.1]), 0, 1)


def sandstone(seed=61, iron=True):
    rng = np.random.default_rng(seed)
    y, x = (np.indices((SIZE, SIZE)) + 0.5) / SIZE
    sweep = spectrum(seed + 1, 1, 5, 1.6)
    ripple = spectrum(seed + 2, 5, 60, 1.6)
    chip = spectrum(seed + 3, 30, 330, 1.0, 1.0)
    scour = spectrum(seed + 4, 3, 40, 3.0, 1.3)
    wear = spectrum(seed + 5, 2, 14, 1.2)
    wander = 0.013 * sweep + 0.0038 * ripple + 0.0010 * chip
    count = 11
    down, index, height = bedding(rng, y, wander, count)
    gap, block = joints(rng, x + 0.010 * ripple + 0.0013 * chip + 0.006 * sweep, index, down, height, count)
    up = height - down
    lip = np.minimum(down, up)
    bold = np.clip(0.62 + 0.42 * wear, 0.12, 1)
    round_top = 1 - np.exp(-lip / 15)
    round_side = 1 - np.exp(-gap / 12)
    proud = rng.uniform(-1, 1, count)[index]
    lamina = np.sin(2 * np.pi * (down / np.maximum(height, 1) * np.round(height / 17) + 0.5 * ripple))
    rough = scan("cliff_side", 2, (190, 77))
    face = scan("rock_face_03", 2, (31, 300))
    grain = spectrum(seed + 6, 110, 512, 1.0, 0.2)
    flake = np.floor(1.9 * (scour + 0.45 * ripple)) / 1.9
    relief = (
        9.5 * round_top * bold
        + 6.5 * round_side * bold
        + 3.0 * proud
        + 2.2 * block
        + 1.5 * blur(flake, 1.1)
        + 0.75 * lamina * smooth(-0.4, 1.0, scour)
        + 0.85 * rough
        + 0.75 * face
        + 0.6 * chip
    )
    dy = (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) / 2
    dx = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) / 2
    slope = np.clip(dy * 0.86 + dx * 0.34, -2.2, 2.2)
    cavity = np.clip(blur(relief, 3) - relief, 0, 6) * 0.060 + np.clip(blur(relief, 13) - relief, 0, 14) * 0.036
    seam = np.exp(-((lip / 3.3) ** 2)) * smooth(0.15, 0.75, bold + 0.22 * ripple)
    crack = np.exp(-((gap / 2.3) ** 2)) * smooth(0.0, 0.5, bold - 0.20 * ripple)
    split = np.exp(-((np.abs(spectrum(seed + 7, 3, 22, 0.75)) / 0.017) ** 2)) * smooth(0.75, 1.5, spectrum(seed + 8, 2, 7))
    dark = np.maximum(np.maximum(seam * 0.92, crack * 0.90), split * 0.55)
    thin = np.exp(-(((lamina - 1) / 0.055) ** 2)) * smooth(0.1, 0.9, scour + 0.5 * proud) * smooth(24, 60, height)
    dark = np.maximum(dark, thin * 0.34)
    tone = 0.885 + 0.075 * proud + 0.046 * block + 0.030 * wear + 0.020 * scour + 0.010 * grain
    tone += 0.036 * rough + 0.030 * face + 0.092 * slope - cavity
    tone *= 1 - 0.80 * dark
    warm = np.clip(0.5 * proud + 0.34 * wear + 0.2 * scour, -1, 1)[..., None]
    hue = 1 + np.maximum(warm, 0) * [0.010, 0.002, -0.030] - np.minimum(warm, 0) * [0.012, -0.016, -0.050]
    drip = spectrum(seed + 9, 5, 90, 0.14, 0.9)
    stain = smooth(0.7, 2.0, drip) * smooth(-0.2, 1.2, wear) * 0.17
    rgb = (tone * (1 - stain))[..., None] * hue

    if iron:
        rgb *= oxide(seed + 20, y, wander, index, block, wear) * [1.15, 1.35, 1.40]

    return np.uint8(np.clip(rgb * 255, 8, 255))


def main():
    sheet = Image.fromarray(sandstone())
    sheet.save(sys.argv[1], quality=93, optimize=True)
    a = np.asarray(sheet, float)
    print(f"{sys.argv[1]} mean {a.mean((0, 1)).round(1)} deviation {a.std():.1f}")


if __name__ == "__main__":
    main()
