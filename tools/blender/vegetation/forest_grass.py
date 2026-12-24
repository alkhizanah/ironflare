"""Paint the Forest Camp turf: layered blades in clumps, moss gaps, clover and tiny flowers.

Usage: python forest_grass.py texture_directory
Writes forest_grass_a.jpg and forest_grass_n.jpg, 1024 px over one 3.3 m tile. Both wrap.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIDE = 1024
OVER = 2
FULL = SIDE * OVER
MEAN = np.array([.3775, .4282, .1893])


def wrapped_noise(cells, seed):
    rng = np.random.default_rng(seed)
    grid = rng.uniform(0, 1, (cells, cells))
    at = np.arange(FULL) / FULL * cells
    i = at.astype(int)
    f = at - i
    f = f * f * (3 - 2 * f)
    j = (i + 1) % cells
    rows = grid[i] * (1 - f)[:, None] + grid[j] * f[:, None]

    return rows[:, i] * (1 - f) + rows[:, j] * f


def stroke(draws, points, width, color, height):
    points = np.asarray(points)
    low, high = points.min(0) - width, points.max(0) + width

    for ox in (-FULL, 0, FULL):
        for oy in (-FULL, 0, FULL):
            if high[0] + ox < 0 or low[0] + ox > FULL or high[1] + oy < 0 or low[1] + oy > FULL:
                continue

            moved = [tuple(p + (ox, oy)) for p in points]
            draws[0].polygon(moved, fill=color)
            draws[1].polygon(moved, fill=height)


def blade(x, y, angle, length, width, bend):
    t = np.linspace(0, 1, 5)
    turn = angle + bend * t
    step = length / 4
    cx = x + np.concatenate([[0], np.cumsum(np.cos(turn[:-1]) * step)])
    cy = y + np.concatenate([[0], np.cumsum(np.sin(turn[:-1]) * step)])
    half = width * .5 * np.array([.8, 1, .92, .62, .08])
    nx, ny = -np.sin(turn) * half, np.cos(turn) * half

    return np.concatenate([np.stack([cx + nx, cy + ny], 1), np.stack([cx - nx, cy - ny], 1)[::-1]]), np.stack([cx, cy], 1), np.stack([nx, ny], 1)


def paint():
    rng = np.random.default_rng(77)
    base = wrapped_noise(9, 1)
    fine = wrapped_noise(90, 2)
    soil = np.array([52, 58, 27]) * (.62 + .5 * fine)[..., None] * (.85 + .3 * base)[..., None]
    color = Image.fromarray(np.uint8(np.clip(soil, 0, 255)))
    depth = Image.fromarray(np.uint8(18 + 22 * fine))
    draws = ImageDraw.Draw(color), ImageDraw.Draw(depth)
    lush = wrapped_noise(6, 3) * .6 + wrapped_noise(14, 4) * .4
    lush = (lush - lush.min()) / np.ptp(lush)
    flow = wrapped_noise(5, 5) * 9
    clumps = [(rng.uniform(0, FULL), rng.uniform(0, FULL), rng.uniform(.5, 1.5), rng.uniform(-1, 1)) for _ in range(620)]
    strokes = []

    for _ in range(26000):
        x, y = rng.uniform(0, FULL, 2)
        strokes.append((rng.uniform(.05, .5), x, y, rng.uniform(0, 6.283), rng.uniform(30, 74), rng.uniform(3.2, 5.6), 0))

    for cx, cy, size, hue in clumps:
        lean = flow[int(cy), int(cx)] + rng.normal(0, .7)

        for _ in range(int(48 * size)):
            dx, dy = rng.normal(0, 40 * size, 2)
            near = np.exp(-np.hypot(dx, dy) / (46 * size))
            fan = lean + rng.normal(0, .55) + .5 * np.sin(np.arctan2(dy, dx) - lean) * (1 - near)
            strokes.append((.34 + .6 * near + rng.uniform(-.2, .2), cx + dx, cy + dy, fan, rng.uniform(44, 118) * size ** .5, rng.uniform(3.6, 7.0), hue))

    strokes.sort(key=lambda s: s[0])

    for level, x, y, angle, length, width, hue in strokes:
        rich = lush[int(y) % FULL, int(x) % FULL]
        tone = (.50 + .62 * level) * rng.uniform(.80, 1.20) * (.92 + .16 * rich)
        dry = rng.random()
        tint = np.array([78, 112, 42]) * tone + np.array([10, 4, -2]) * (hue * .6 + (.5 - rich) * .5)

        if dry < .045:
            tint = np.array([116, 124, 52]) * (.65 + .4 * level)
        elif dry < .16:
            tint = np.array([100, 126, 50]) * tone

        outline, spine, side = blade(x, y, angle, length, width, rng.normal(0, .55))
        top = int(np.clip(40 + 190 * level, 0, 255))
        stroke(draws, outline, width, tuple(int(v) for v in np.clip(tint * .74, 0, 255)), max(top - 26, 0))
        lit = np.concatenate([spine + side * .85, (spine - side * .1)[::-1]])
        stroke(draws, lit, width, tuple(int(v) for v in np.clip(tint * 1.18 + 5, 0, 255)), top)

    for _ in range(150):
        x, y = rng.uniform(0, FULL, 2)
        radius = rng.uniform(6, 9)

        for k in range(3):
            a = k * 2.094 + rng.uniform(-.2, .2)
            at = np.array([x + np.cos(a) * radius, y + np.sin(a) * radius])
            ring = np.linspace(0, 6.283, 10)[:-1]
            leaf = at + np.stack([np.cos(ring), np.sin(ring)], 1) * radius * .92
            tone = rng.uniform(.8, 1.15)
            stroke(draws, leaf, radius, tuple(int(v) for v in np.array([72, 112, 50]) * tone), 215)

    for k in range(9):
        cx, cy = rng.uniform(0, FULL, 2)

        for _ in range(rng.integers(1, 4)):
            x, y = cx + rng.normal(0, 130), cy + rng.normal(0, 130)
            size = rng.uniform(6, 9)
            petal = (236, 234, 222) if k % 4 else (226, 200, 92)

            for q in range(6):
                a = q * 1.0472 + rng.uniform(-.1, .1)
                at = np.array([x + np.cos(a) * size * .62, y + np.sin(a) * size * .62])
                ring = np.linspace(0, 6.283, 8)[:-1]
                stroke(draws, at + np.stack([np.cos(ring), np.sin(ring)], 1) * size * .46, size, petal, 235)

            ring = np.linspace(0, 6.283, 8)[:-1]
            stroke(draws, np.array([x, y]) + np.stack([np.cos(ring), np.sin(ring)], 1) * size * .34, size, (214, 168, 52), 250)

    return color, depth


def main(folder):
    color, depth = paint()
    rgb = np.asarray(color, float) / 255
    tall = np.asarray(depth, float) / 255
    pad = 64

    def blur(values, radius):
        wide = np.pad(values, pad, mode='wrap')
        image = Image.fromarray(np.uint8(np.clip(wide, 0, 1) * 255))

        return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), float)[pad:-pad, pad:-pad] / 255

    near = np.clip((tall - blur(tall, 7)) * 1.5, -.42, .22)
    broad = np.clip((tall - blur(tall, 28)) * .7, -.24, .2)
    rgb = rgb * (1 + near + broad)[..., None]
    small = np.asarray(Image.fromarray(np.uint8(np.clip(rgb, 0, 1) * 255)).resize((SIDE, SIDE), Image.Resampling.LANCZOS), float) / 255

    for _ in range(4):
        small = np.clip(small * MEAN / small.mean((0, 1)), 0, 1)

    soft = np.asarray(Image.fromarray(np.uint8(np.clip(blur(tall, 1.6), 0, 1) * 255)).resize((SIDE, SIDE), Image.Resampling.LANCZOS), float) / 255
    dx = (np.roll(soft, -1, 1) - np.roll(soft, 1, 1)) * 2.1
    dy = (np.roll(soft, -1, 0) - np.roll(soft, 1, 0)) * 2.1
    size = np.sqrt(1 + dx * dx + dy * dy)
    cavity = np.asarray(Image.fromarray(np.uint8(np.clip(.82 + near * .9 + broad * .7, 0, 1) * 255)).resize((SIDE, SIDE), Image.Resampling.LANCZOS), float) / 255
    normal = np.stack([.5 - .5 * dx / size, .5 + .5 * dy / size, cavity], -1)
    print('mean', small.mean((0, 1)).round(4), 'spread', small.std((0, 1)).round(3), 'normal', normal.mean((0, 1)).round(3), normal.std((0, 1)).round(3))
    Image.fromarray(np.uint8(small * 255 + .5)).save(folder / 'forest_grass_a.jpg', quality=84, subsampling=2)
    Image.fromarray(np.uint8(np.clip(normal, 0, 1) * 255 + .5)).save(folder / 'forest_grass_n.jpg', quality=80, subsampling=0)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
