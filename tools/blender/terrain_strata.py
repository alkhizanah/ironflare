"""Paint the combat rock sheets for Frontier Town and Forest.

    python3 terrain_strata.py <textures directory at commit 18d40df1> <output directory>

Writes terrain/forest_rock_a/n.jpg, terrain/forest_lawn_a.jpg, terrain/frontier_cliff_a.jpg, terrain/frontier_town_a.jpg
and strata.jpg, the 512 x 384 pillar cell that is dropped at 0, 768 into frontier.jpg.
The first texture axis runs down the wall. All terrain sheets tile.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SIZE = 1024
LUMA = np.array([0.3, 0.59, 0.11])
V, U = np.meshgrid((np.arange(SIZE) + 0.5) / SIZE, (np.arange(SIZE) + 0.5) / SIZE, indexing="ij")


def smooth(low, high, value):
    t = np.clip((value - low) / (high - low), 0, 1)

    return t * t * (3 - 2 * t)


def blur(field, across, down=None):
    down = across if down is None else down
    fx = np.fft.rfftfreq(field.shape[1])[None] * 2 * np.pi
    fy = np.fft.fftfreq(field.shape[0])[:, None] * 2 * np.pi

    return np.fft.irfft2(np.fft.rfft2(field) * np.exp(-0.5 * ((fx * across) ** 2 + (fy * down) ** 2)), field.shape)


def noise(seed, across, down=None):
    field = blur(np.random.default_rng(seed).normal(size=(SIZE, SIZE)), across, down)

    return field / field.std()


def grained(seed, along, across):
    fx = np.fft.fftfreq(SIZE)[None] * 2 * np.pi
    fy = np.fft.fftfreq(SIZE)[:, None] * 2 * np.pi
    line = (2 * fx - fy) / 5**0.5
    over = (fx + 2 * fy) / 5**0.5
    kernel = np.exp(-0.5 * ((line * along) ** 2 + (over * across) ** 2))
    field = np.fft.ifft2(np.fft.fft2(np.random.default_rng(seed).normal(size=(SIZE, SIZE))) * kernel).real

    return field / field.std()


def load(path):
    return np.asarray(Image.open(path).convert("RGB"), float) / 255


def save(path, colour, quality):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.uint8(np.clip(colour, 0, 1) * 255 + 0.5)).save(path, quality=quality, optimize=True)


def layers(count, slabs, seed, warp, skew):
    phase = (U + 2 * V) * count + warp
    index = np.floor(phase).astype(int) % count
    part = phase - np.floor(phase)
    rng = np.random.default_rng(seed)
    run = (2 * U - V) * slabs + rng.random(count)[index] * slabs + skew + 0.22 * (part - 0.5)
    piece = np.floor(run).astype(int) % slabs
    reach = (run - np.floor(run)) * count / slabs

    return part, reach, rng.normal(size=count)[index], rng.normal(size=(count, slabs))[index, piece]


def slates():
    wide = grained(1, 150, 34)
    fine = grained(2, 60, 9)
    ragged = noise(6, 4) * 0.05 + noise(7, 12) * 0.08
    height = np.zeros((SIZE, SIZE))
    tone = np.ones((SIZE, SIZE))
    edge = np.zeros((SIZE, SIZE))
    chip = np.zeros((SIZE, SIZE))

    for count, slabs, seed, weight, bend in ((5, 2, 3, 0.85, 0.45), (13, 3, 4, 0.85, 0.6), (31, 7, 5, 0.42, 0.7)):
        part, reach, shade, own = layers(count, slabs, seed, wide * bend * 0.4 + fine * bend * 0.13 + ragged, noise(seed + 60, 50) * 0.1 + ragged)
        broken = smooth(-1.6, 0.0, grained(seed + 9, 110, 12))
        groove = (1 - smooth(0.0, 0.13, part)) * broken
        gap = (1 - smooth(0.0, 0.16, reach)) * smooth(-0.9, 0.2, own)
        lip = smooth(0.1, 0.17, part) * (1 - smooth(0.17, 0.42, part))
        end = smooth(0.12, 0.2, reach) * (1 - smooth(0.2, 0.55, reach))
        height += weight * ((smooth(0.0, 0.14, part) - 0.75 * part) * (0.35 + 0.65 * broken) + 0.3 * (smooth(0.0, 0.16, reach) - 1) + 0.12 * own)
        tone *= 1 - weight * np.maximum(0.9 * groove, 0.6 * gap)
        tone *= 1 + weight * (0.42 * lip + 0.22 * end - 0.3 * (part - 0.5) + 0.11 * np.clip(shade, -1.6, 1.6) + 0.17 * np.clip(own, -1.6, 1.6))
        edge = np.maximum(edge, lip * weight * broken)
        chip = np.maximum(chip, lip * end)

    return height, tone, edge, chip


def forest(source, out):
    photo = load(source / "terrain/forest_rock_a.jpg") @ LUMA
    relief = load(source / "terrain/forest_rock_n.jpg")
    crisp = np.clip(photo / np.maximum(blur(photo, 9), 0.02), 0.5, 1.6)
    height, tone, edge, chip = slates()
    grit = 1 + 0.09 * noise(74, 1.0) + 0.07 * grained(75, 14, 1.3)
    level = tone * crisp**0.8 * grit * (1 + 0.12 * noise(76, 60))
    fleck = np.clip(smooth(2.1, 2.7, noise(77, 1.8)) * smooth(0.0, 0.2, edge) + smooth(0.45, 0.8, chip) * smooth(0.2, 1.2, noise(81, 7)), 0, 1)
    level = np.maximum(level / level.mean(), 0.1)
    level = level / (1 + (level / 2.6) ** 4) ** 0.25
    stain = np.clip(0.34 * smooth(0.3, 1.7, grained(78, 90, 16)) + 0.6 * edge, 0, 1)[..., None]
    lichen = (smooth(1.1, 2.1, noise(79, 14) + 0.5 * noise(80, 3)) * 0.35)[..., None]
    pigment = np.array([0.93, 1.0, 1.08]) * (1 - stain) + np.array([1.2, 1.0, 0.74]) * stain
    pigment = pigment * (1 - lichen) + np.array([0.93, 1.06, 0.66]) * lichen
    colour = level[..., None] * pigment
    colour *= 0.146 / (colour @ LUMA).mean()
    colour = colour * (1 - 0.55 * fleck[..., None]) + np.array([0.4, 0.38, 0.32]) * 0.55 * fleck[..., None]
    slope = np.stack([np.roll(height, 1, 1) - np.roll(height, -1, 1), np.roll(height, -1, 0) - np.roll(height, 1, 0)], -1)
    slope = np.clip(slope * 5.5, -0.62, 0.62)
    old = relief[..., :2] * 2 - 1
    detail = old - np.stack([blur(old[..., k], 9) for k in range(2)], -1)
    normal = np.clip(slope + detail * 0.7, -0.9, 0.9)
    cavity = np.clip(relief[..., 2] ** 0.45 * np.clip(tone, 0.2, 1.05) ** 0.6, 0, 1)
    save(out / "terrain/forest_rock_a.jpg", colour, 86)
    save(out / "terrain/forest_rock_n.jpg", np.dstack((normal * 0.5 + 0.5, cavity)), 76)


def lawn(source, out):
    base = load(source / "terrain/forest_turf_a.jpg")
    mean = base.reshape(-1, 3).mean(0)
    level = base @ LUMA / (mean @ LUMA)
    colour = mean * np.maximum(level, 0.05)[..., None] ** 1.12 * (base / np.maximum(base @ LUMA, 0.02)[..., None]) / (mean / (mean @ LUMA))
    rng = np.random.default_rng(91)

    for kind, amount in ((0, 420), (1, 84)):
        for _ in range(amount):
            row, column = rng.random(2) * SIZE
            turn = rng.random() * np.pi
            long, wide = (rng.uniform(5, 12), rng.uniform(0.9, 1.7)) if kind == 0 else (rng.uniform(3.6, 6.2), rng.uniform(3, 4.8))
            rows, columns = np.arange(int(row) - 14, int(row) + 15), np.arange(int(column) - 14, int(column) + 15)
            dy, dx = np.meshgrid(rows + 0.5 - row, columns + 0.5 - column, indexing="ij")
            a, b = dx * np.cos(turn) + dy * np.sin(turn), dy * np.cos(turn) - dx * np.sin(turn)
            body = (1 - smooth(0.7, 1.15, np.hypot(a / long, b / wide)))[..., None]
            paint = mean * np.array([1.7, 1.55, 1.1]) if kind == 0 else np.array([0.86, 0.86, 0.72]) * rng.uniform(0.85, 1)
            at = np.ix_(rows % SIZE, columns % SIZE)
            colour[at] = colour[at] * (1 - body) + paint * body * (0.55 if kind == 0 else 0.9) + colour[at] * body * (0.45 if kind == 0 else 0.1)

    colour *= mean / colour.reshape(-1, 3).mean(0)
    save(out / "terrain/forest_lawn_a.jpg", colour, 82)


def cliff(source, out):
    photo = load(source / "terrain/rock_sandstone_a.jpg") @ LUMA
    relief = load(source / "terrain/frontier_cliff_n.jpg")
    mean = load(source / "terrain/frontier_cliff_a.jpg").reshape(-1, 3).mean(0)
    slope = relief[..., :2] * 2 - 1
    slope -= slope.reshape(-1, 2).mean(0)
    grain = np.clip(photo / np.maximum(blur(photo, 14), 0.05), 0.5, 1.6)
    crisp = np.clip(photo / np.maximum(blur(photo, 3), 0.05), 0.6, 1.5)
    lit = np.clip(slope @ np.array([-0.5, 0.85]), -0.8, 0.8)
    worn = relief[..., 2] / relief[..., 2].mean()
    joint = np.exp(-((noise(21, 7, 26) + 0.4 * noise(22, 4)) / 0.06) ** 2) * smooth(-0.2, 0.9, noise(23, 60, 30))
    column = noise(24, 120, 15)
    course = np.exp(-((noise(28, 11, 46) + 0.3 * noise(29, 4)) / 0.05) ** 2) * smooth(-0.6, 0.5, noise(30, 50, 50))
    level = grain**0.75 * crisp**0.6 * (1 + 0.5 * lit) * np.clip(worn, 0.25, 1.25) ** 0.95 * (1 - 0.62 * joint) * (1 - 0.5 * course)
    level *= 1 + 0.11 * column
    level = np.maximum(level / level.mean(), 0.1)
    level = level / (1 + (level / 1.62) ** 4) ** 0.25
    amber = smooth(-0.1, 1.2, column + 0.7 * noise(25, 60, 20))[..., None]
    plum = smooth(0.35, 1.5, noise(26, 120, 15) + 0.6 * noise(27, 26, 10))[..., None]
    pigment = np.array([0.96, 0.82, 0.76]) * (1 - amber) + np.array([1.12, 0.96, 0.72]) * amber
    pigment = pigment * (1 - plum) + np.array([0.7, 0.5, 0.52]) * plum
    colour = level[..., None] * pigment * mean
    colour *= mean * np.array([0.98, 0.875, 0.785]) / colour.reshape(-1, 3).mean(0)
    save(out / "terrain/frontier_cliff_a.jpg", colour, 86)


def town(source, out):
    base = load(source / "terrain/frontier_town_a.jpg")
    mean = base.reshape(-1, 3).mean(0)
    rng = np.random.default_rng(61)
    level = base @ LUMA
    colour = base * (level.mean() / blur(level, 70) * (1 + 0.05 * noise(63, 16)))[..., None]

    for _ in range(300):
        row, column = rng.random(2) * SIZE
        radius = 3.0 + 8 * rng.random() ** 3.4
        turn, squash = rng.random() * np.pi, rng.uniform(0.6, 0.95)
        reach = int(radius * 2.4) + 3
        rows, columns = np.arange(int(row) - reach, int(row) + reach + 1), np.arange(int(column) - reach, int(column) + reach + 1)
        dy, dx = np.meshgrid(rows + 0.5 - row, columns + 0.5 - column, indexing="ij")
        a, b = dx * np.cos(turn) + dy * np.sin(turn), (dy * np.cos(turn) - dx * np.sin(turn)) / squash
        angle = np.arctan2(b, a)
        rim = radius * (1 + 0.11 * np.sin(3 * angle + row) + 0.07 * np.sin(5 * angle + column))
        far = np.hypot(a, b)
        body = 1 - smooth(-0.9, 0.9, far - rim)
        shift = radius * 0.42
        cast = 1 - smooth(-radius * 0.35, radius * 0.5, np.hypot(dx - shift, dy - shift) - radius)
        dome = np.clip(-(dx + dy) / (1.42 * radius), -1, 1)
        stone = mean * rng.choice([0.72, 0.9, 1.12, 1.25]) * rng.uniform([0.96, 0.94, 0.9], [1.04, 1.02, 1.05])
        at = np.ix_(rows % SIZE, columns % SIZE)
        patch = colour[at]
        texture = np.clip(patch @ LUMA / (mean @ LUMA), 0.75, 1.25)[..., None] ** 0.6
        patch = patch * (1 - 0.5 * cast * (1 - body))[..., None]
        colour[at] = patch * (1 - body[..., None]) + stone * texture * (1 + 0.42 * dome)[..., None] * body[..., None]

    colour *= mean / colour.reshape(-1, 3).mean(0)
    save(out / "terrain/frontier_town_a.jpg", colour, 87)


def strata(source, out):
    page = load(source / "frontier.jpg")[768:1152, 0:512]
    level = page @ LUMA
    rows, columns = np.mgrid[0:384, 0:512].astype(float)
    rng = np.random.default_rng(90)
    wave = sum(rng.uniform(2, 5) * np.sin(2 * np.pi * columns * k / 512 + rng.random() * 6.3) for k in (1, 2, 3, 5))
    lines = np.cumsum(rng.uniform(16, 62, 14))
    lines = lines / lines[-1] * 384
    down = (rows + wave) % 384
    index = np.searchsorted(lines, down.ravel()).reshape(down.shape) % len(lines)
    tops = np.concatenate(([0], lines[:-1]))[index]
    inside = down - tops
    palette = np.array([[1.02, 0.86, 0.7], [0.84, 0.6, 0.5], [0.96, 0.76, 0.62], [0.62, 0.43, 0.39], [1.08, 0.96, 0.78]])
    pick = rng.choice(5, len(lines), p=[0.27, 0.24, 0.22, 0.13, 0.14])
    tone = palette[pick][index]
    under = 1 - 0.55 * np.exp(-inside / 5.5)
    rel = 0.92 * np.maximum(level / level.mean(), 0.2) ** 1.2
    rel = rel / (1 + (rel / 1.5) ** 8) ** 0.125
    colour = page / np.maximum(level, 0.02)[..., None] * (level.mean() * rel * under)[..., None] * tone
    inner = colour[14:370, 14:498]
    colour = np.pad(inner, ((14, 14), (14, 14), (0, 0)), "edge")
    save(out / "strata.jpg", colour, 95)


def main():
    source, out = Path(sys.argv[1]), Path(sys.argv[2])

    for paint in (forest, lawn, cliff, town, strata):
        paint(source, out)


main()
