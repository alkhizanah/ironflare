"""Paint the loose slope ground: photographed soil under scattered sandstone rubble.

    python3 rubble.py <dry_ground_a.jpg> <output directory>

Writes frontier_sand_a.jpg and frontier_sand_n.jpg. The sheet tiles, and one
tile covers 8 m of ground. The source photograph is CC0 (Poly Haven).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from sandstone import spectrum

SIZE = 1024
STRENGTH = 0.85
SUN = np.array([0.20, 0.80, 0.56])
SUN /= np.linalg.norm(SUN)


def soft(low, high, value):
    k = np.clip((value - low) / (high - low), 0, 1)

    return k * k * (3 - 2 * k)


def scatter(rng, cover):
    warp = [spectrum(seed, 9, 70, 1.0, 1.3, (SIZE, SIZE)) for seed in (33, 34)]
    height = np.zeros((SIZE, SIZE))
    tone = np.ones((SIZE, SIZE))
    solid = np.zeros((SIZE, SIZE))
    sizes = np.concatenate([rng.uniform(58, 80, 9), rng.uniform(34, 56, 34), rng.uniform(20, 34, 120), rng.uniform(11, 22, 560), rng.uniform(5, 11, 3400), rng.uniform(2.2, 5, 5200)])

    for radius in sizes:
        cx, cy = rng.uniform(0, SIZE, 2)

        if cover[int(cy), int(cx)] < rng.uniform(0.08, 0.92):
            continue

        reach = int(radius * 1.6) + 2
        ys = np.arange(int(cy) - reach, int(cy) + reach + 1)
        xs = np.arange(int(cx) - reach, int(cx) + reach + 1)
        dx, dy = np.meshgrid(xs - cx, ys - cy)
        turn = rng.uniform(0, np.pi)
        squash = rng.uniform(0.42, 0.92)
        px = (dx * np.cos(turn) + dy * np.sin(turn)) / radius
        py = (-dx * np.sin(turn) + dy * np.cos(turn)) / (radius * squash)
        at = np.ix_(ys % SIZE, xs % SIZE)
        px, py = px + warp[0][at] * 0.075, py + warp[1][at] * 0.075
        sides = rng.integers(5, 9)
        angles = (np.arange(sides) + rng.uniform(-0.32, 0.32, sides)) * 2 * np.pi / sides
        thick = 0.50 if radius < 11 else rng.uniform(0.16, 0.24) if radius > 34 else rng.uniform(0.20, 0.32)
        lift = np.full(px.shape, rng.uniform(0.85, 1.2) * thick)
        lift += (px * rng.uniform(-0.3, 0.3) - py * rng.uniform(0.05, 0.40)) * thick

        for angle in angles:
            plane = (rng.uniform(0.80, 1.05) - px * np.cos(angle) - py * np.sin(angle)) * rng.uniform(1.0, 3.2)
            lift = np.minimum(lift, plane)

        lift *= radius
        body = lift > 0
        above = body & (lift + 0.55 * height[at] > height[at])
        height[at] = np.where(above, lift + 0.55 * height[at], height[at])
        tone[at] = np.where(above, rng.uniform(0.92, 1.18), tone[at])
        solid[at] = np.where(above, 1, solid[at])

    return height, tone, solid


def shadowed(height):
    drop = SUN[2] / np.hypot(SUN[0], SUN[1])
    step = SUN[:2] / np.hypot(SUN[0], SUN[1])
    dark = np.zeros_like(height)

    for travel in range(1, 46):
        moved = np.roll(height, (-round(step[1] * travel), -round(step[0] * travel)), (0, 1))
        dark = np.maximum(dark, np.clip((moved - travel * drop - height) / 1.6, 0, 1))

    return dark


def blur(field, radius):
    freq = np.fft.fftfreq(SIZE)
    kernel = np.exp(-2 * (np.pi * radius) ** 2 * (freq[None] ** 2 + freq[:, None] ** 2))

    return np.fft.ifft2(np.fft.fft2(field) * kernel).real


def paint(photo):
    rng = np.random.default_rng(613)
    noise = lambda seed, low, high, slope=1.4: spectrum(seed, low, high, 1.0, slope, (SIZE, SIZE))
    half = np.asarray(photo.resize((SIZE // 2, SIZE // 2), Image.LANCZOS), np.float32)
    soil = np.tile(half, (2, 2, 1))
    turned = np.roll(np.tile(np.rot90(half, 2), (2, 2, 1)), (211, 137), (0, 1))
    pick = soft(-0.2, 0.2, noise(7, 1, 7))[..., None]
    soil = soil * pick + turned * (1 - pick)
    drift = noise(11, 1, 9, 1.8)
    cover = np.clip(0.52 + 0.34 * drift + 0.18 * noise(12, 6, 30), 0.03, 1)
    height, tone, solid = scatter(rng, cover)
    crust = noise(21, 90, 460, 0.5)
    split = np.exp(-((noise(31, 6, 44, 1.2) / 0.05) ** 2)) * solid * soft(9, 16, blur(height, 5) * 2.2)
    course = height / 5.2 + 0.35 * noise(41, 2, 14)
    ledge = np.exp(-(((course % 1) - 0.5) / 0.10) ** 2) * solid * soft(3, 7, height)
    height = height + solid * (crust * 0.24 + spectrum(32, 12, 150, 2.6, 1.1, (SIZE, SIZE)) * 0.50) - split * 0.5
    gy, gx = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / 2, (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / 2
    normal = np.dstack([-gx, -gy, np.ones_like(gx)])
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    light = np.clip(normal @ SUN, 0, 1) / 0.62
    shade = shadowed(height)
    foot = np.clip(blur(solid, 4.0) * 1.7, 0, 1) * (1 - solid)
    mean = soil.reshape(-1, 3).mean(0)
    grit = soft(0.0, 1.1, drift + 0.45 * noise(13, 8, 60))[..., None]
    soil = soil * (1.07 - 0.20 * grit) + (soil - mean) * 0.32 * grit
    luma = (soil @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    soil = luma + (soil - luma) * STRENGTH
    soil *= (1 - 0.40 * foot)[..., None]
    stone = np.array([176, 128, 98.0]) * (tone * (1 + 0.13 * crust + 0.10 * noise(42, 10, 60)) * (0.30 + 0.72 * light) * (1 - 0.42 * ledge))[..., None]
    rgb = soil + (stone - soil) * np.clip(blur(solid, 0.55), 0, 1)[..., None]
    rgb *= ((1 - 0.72 * shade) * (1 - 0.22 * np.clip(split, 0, 1)))[..., None]
    level = rgb @ np.array([0.2126, 0.7152, 0.0722])
    mean = level.mean()
    rgb *= np.clip((np.clip(level / mean, 0.02, 3) ** 0.35), 0.4, 1.2)[..., None]
    normal_page = np.dstack([normal[..., 0] * 0.5 + 0.5, 0.5 - normal[..., 1] * 0.5, 1 - 0.55 * np.maximum(foot, shade * 0.7)])

    return np.uint8(np.clip(rgb, 0, 255)), np.uint8(np.clip(normal_page * 255, 0, 255))


def main():
    out = Path(sys.argv[2])
    colour, normal = paint(Image.open(sys.argv[1]).convert("RGB"))
    Image.fromarray(colour, "RGB").save(out / "frontier_sand_a.jpg", quality=92)
    Image.fromarray(normal, "RGB").save(out / "frontier_sand_n.jpg", quality=92)
    print([round(float(c), 4) for c in colour.reshape(-1, 3).mean(0) / 255])


if __name__ == "__main__":
    main()
