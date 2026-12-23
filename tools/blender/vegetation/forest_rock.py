import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
TERRAIN = ROOT / "src/client/assets/textures/terrain"
WEIGHTS = np.array([0.3, 0.59, 0.11])
SIDE = 1024
OVER = 3
MEAN = 0.158
ANGLE = np.arctan2(1, -2) - np.pi
SLATE = np.array([0.93, 1.0, 1.1])
TAN = np.array([1.05, 1.0, 0.88])


def soft(level, radius):
    wave = np.fft.fftfreq(level.shape[0])
    fall = np.exp(-2 * (np.pi * radius * wave) ** 2)

    return np.fft.ifft2(np.fft.fft2(level) * fall[:, None] * fall[None, :]).real


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)

    return t * t * (3 - 2 * t)


def sample(level, x, y):
    side = level.shape[0]
    x, y = x * side - 0.5, y * side - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    x0, y0 = x0 % side, y0 % side
    x1, y1 = (x0 + 1) % side, (y0 + 1) % side
    top = level[y0, x0] * (1 - fx) + level[y0, x1] * fx
    low = level[y1, x0] * (1 - fx) + level[y1, x1] * fx

    return top * (1 - fy) + low * fy


def turned(level, turn, shift):
    at = (np.arange(SIDE * OVER) + 0.5) / (SIDE * OVER)
    v, u = np.meshgrid(at, at, indexing="ij")
    seen = sample(level, turn[0][0] * u + turn[0][1] * v + shift[0], turn[1][0] * u + turn[1][1] * v + shift[1])

    return seen.reshape(SIDE, OVER, SIDE, OVER).mean((1, 3))


def scan(folder, name, turn, shift):
    color = np.asarray(Image.open(folder / f"{name}_Diffuse.jpg").convert("RGB"), np.float32) / 255
    height = np.asarray(Image.open(folder / f"{name}_Displacement.jpg").convert("L"), np.float32) / 255
    cavity = np.asarray(Image.open(folder / f"{name}_AO.jpg").convert("L"), np.float32) / 255
    grey = color @ WEIGHTS
    grey /= soft(grey, 160)
    warm = color[..., 0] - color[..., 2]
    height -= soft(height, 260)
    parts = [turned(x, turn, shift) for x in (grey, warm, height, cavity)]
    parts[2] /= parts[2].std()
    parts[1] = (parts[1] - parts[1].mean()) / parts[1].std()

    return parts


def slabs(seed, count, stretch, angle, bend, rough):
    rng = np.random.default_rng(seed)
    at = (np.arange(SIDE) + 0.5) / SIDE
    v, u = np.meshgrid(at, at, indexing="ij")
    u = u + rough[0]
    v = v + rough[1]
    points = rng.random((count, 2))
    turn = angle + bend * np.sin(2 * np.pi * (points[:, 0] + points[:, 1])) + rng.normal(0, 0.1, count)
    near = np.full((SIDE, SIDE), 9.0, np.float32)
    second = near.copy()
    pick = np.zeros((SIDE, SIDE), np.int32)
    reach = np.sqrt(1 / count)

    for k, (x, y) in enumerate(points):
        dx = (u - x + 0.5) % 1 - 0.5
        dy = (v - y + 0.5) % 1 - 0.5
        c, d = np.cos(turn[k]), np.sin(turn[k])
        along = (dx * c + dy * d) / (stretch * reach)
        across = (-dx * d + dy * c) * stretch / reach
        far = (np.abs(along) ** 2.6 + np.abs(across) ** 2.6) ** (1 / 2.6)
        closer = far < near
        second = np.where(closer, near, np.minimum(second, far))
        pick = np.where(closer, k, pick)
        near = np.minimum(near, far)

    tilt = rng.normal(size=(count, 2))
    rise = rng.normal(size=count)
    shade = rng.normal(size=count)

    return second - near, tilt[pick], rise[pick], shade[pick]


def build(folder, out):
    long = scan(folder, "marble_cliff_06", [[1, 1], [-1, 1]], (0.0, 0.0))
    broad = scan(folder, "marble_cliff_06", [[1, 1], [0, 1]], (0.37, 0.2))
    noise = soft(np.random.default_rng(11).normal(size=(SIDE, SIDE)), 70)
    noise /= noise.std()
    pick = smooth(-0.3, 0.3, noise - 0.25 + (broad[2] - long[2]) * 0.4)
    grey, warm, height, cavity = [a * (1 - pick) + b * pick for a, b in zip(long, broad)]

    rng = np.random.default_rng(5)
    warp = []

    for _ in range(2):
        wide, fine = soft(rng.normal(size=(SIDE, SIDE)), 40), soft(rng.normal(size=(SIDE, SIDE)), 7)
        warp.append(wide / wide.std() * 0.008 + fine / fine.std() * 0.0022)

    warp[0] += np.clip(height, -2, 2) * 0.003
    warp[1] -= np.clip(height, -2, 2) * 0.003
    gap, tilt, rise, shade = slabs(4, 34, 2.1, ANGLE, 0.16, warp)
    gap2, tilt2, rise2, shade2 = slabs(9, 230, 2.0, ANGLE, 0.24, [w * 0.7 for w in warp])
    step = np.clip(np.clip(gap, 0, 0.35) * 2.2 + rise * 0.3, -2, 2) + 0.35 * np.clip(gap2, 0, 0.25) * 3 + rise2 * 0.16

    fall = 3.2
    along = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * fall
    across = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * fall
    along += (np.roll(grey, -1, 1) - np.roll(grey, 1, 1)) * 0.3
    across += (np.roll(grey, -1, 0) - np.roll(grey, 1, 0)) * 0.3
    round_off = soft(step, 1.6)
    along += np.clip((np.roll(round_off, -2, 1) - np.roll(round_off, 2, 1)) * 4.5, -1.2, 1.2) + tilt[..., 0] * 0.2 + tilt2[..., 0] * 0.13
    across += np.clip((np.roll(round_off, -2, 0) - np.roll(round_off, 2, 0)) * 4.5, -1.2, 1.2) + tilt[..., 1] * 0.2 + tilt2[..., 1] * 0.13
    size = np.sqrt(1 + along**2 + across**2)
    nx, ny = -along / size, across / size

    lit = np.clip(1 - 0.6 * nx + 0.4 * ny, 0.45, 1.7)
    crack = smooth(0.35, 0.85, grey)
    deep = (0.42 + 0.58 * smooth(0.0, 0.07, gap)) * (0.74 + 0.26 * smooth(0.0, 0.08, gap2))
    under = 0.55 + 0.45 * smooth(-1.1, 0.5, step - soft(step, 22))
    grain = np.random.default_rng(23).normal(size=(SIDE, SIDE))
    noise_fine = 0.5 + 0.5 * (soft(grain, 1.1) / soft(grain, 1.1).std() * 0.6 + soft(grain, 5) / soft(grain, 5).std() * 0.6)
    level = np.clip(grey, 0.3, 1.7) ** 0.85 * (0.5 + 0.5 * crack) * (0.5 + 0.5 * cavity) * lit * under * (0.36 + 0.64 * deep)
    level *= 1 + 0.13 * np.clip(shade, -1.5, 1.5) + 0.09 * np.clip(shade2, -1.5, 1.5)
    edge = smooth(0.04, 0.12, gap) * (1 - smooth(0.12, 0.3, gap)) * smooth(0.95, 1.4, lit)
    level = np.clip(level / level.mean(), 0.06, 4) * (1 + 0.55 * edge)
    level = level / (1 + (level / 2.0) ** 3) ** (1 / 3)
    level *= np.clip(grey / soft(grey, 4), 0.6, 1.35) ** 0.9 * np.clip(1 + (noise_fine - 0.5) * 0.2, 0.7, 1.3)

    stain = smooth(-0.3, 1.8, warm + shade * 0.5 + soft(np.random.default_rng(3).normal(size=(SIDE, SIDE)), 45) * 60)
    tone = level[..., None] * (SLATE * (1 - stain[..., None] * 0.18) + TAN * stain[..., None] * 0.18)
    peak = MEAN * 1.6

    for _ in range(6):
        tone = np.maximum(tone * MEAN / (tone @ WEIGHTS).mean(), 0.014)
        seen = tone @ WEIGHTS
        tone *= np.minimum(1, peak / seen)[..., None]

    hollow = np.clip(0.42 + 0.55 * cavity * (0.4 + 0.6 * crack) * (0.25 + 0.75 * deep), 0, 1)
    normal = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, hollow], -1)
    Image.fromarray(np.uint8(tone * 255 + 0.5)).save(out / "forest_rock_a.jpg", quality=86, optimize=True)
    Image.fromarray(np.uint8(np.clip(normal, 0, 1) * 255 + 0.5)).save(out / "forest_rock_n.jpg", quality=84, optimize=True)
    seen = tone @ WEIGHTS
    print(tone.mean((0, 1)).round(4), "contrast", (seen.std() / seen.mean()).round(2), "normal", normal.mean((0, 1)).round(3), normal.std((0, 1)).round(3))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else TERRAIN)
