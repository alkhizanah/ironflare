"""Paint the two seamless lava sheets of the volcano, entirely from noise.

    python3 tools/blender/terrain_lava.py src/client/assets/textures/terrain

lava_rope covers 5 m of cooled ropy crust with cracks and loose clinker.
lava_wall covers 11 m of jointed basalt cliff, its first axis points down the wall.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SIDE = 2048
V, U = np.meshgrid((np.arange(SIDE) + 0.5) / SIDE, (np.arange(SIDE) + 0.5) / SIDE, indexing="ij")


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def soft(field, radius, stretch=(1, 1)):
    f = np.fft.rfft2(field)
    v = np.fft.fftfreq(SIDE)[:, None] * radius * stretch[0]
    u = np.fft.rfftfreq(SIDE)[None, :] * radius * stretch[1]

    return np.fft.irfft2(f * np.exp(-19.74 * (v * v + u * u)), s=field.shape)


def noise(seed, radius, stretch=(1, 1)):
    field = soft(np.random.default_rng(seed).standard_normal((SIDE, SIDE)), radius, stretch)

    return (field - field.mean()) / field.std()


def cloud(seed, radius, octaves=5, stretch=(1, 1)):
    total = sum(noise(seed + i, radius / 2**i, stretch) * 0.55**i for i in range(octaves))

    return total / total.std()


def cells(u, v, across, down, seed):
    rng = np.random.default_rng(seed)
    seat = rng.uniform(0.08, 0.92, (down, across, 2))
    mark = rng.uniform(size=(down, across, 4))
    x = u * across
    y = v * down
    cx = np.floor(x).astype(int)
    cy = np.floor(y).astype(int)
    near = np.full(u.shape, 9.0)
    best = [np.zeros(u.shape) for _ in range(2)]
    own = [np.zeros(u.shape, int) for _ in range(2)]

    for j in range(-1, 2):
        for i in range(-1, 2):
            s = seat[(cy + j) % down, (cx + i) % across]
            dx = cx + i + s[..., 0] - x
            dy = cy + j + s[..., 1] - y
            d = dx * dx + dy * dy
            take = d < near
            near = np.where(take, d, near)
            best = [np.where(take, dx, best[0]), np.where(take, dy, best[1])]
            own = [np.where(take, i, own[0]), np.where(take, j, own[1])]

    edge = np.full(u.shape, 9.0)

    for j in range(-2, 3):
        for i in range(-2, 3):
            s = seat[(cy + own[1] + j) % down, (cx + own[0] + i) % across]
            dx = cx + own[0] + i + s[..., 0] - x
            dy = cy + own[1] + j + s[..., 1] - y
            wx = dx - best[0]
            wy = dy - best[1]
            long = np.sqrt(wx * wx + wy * wy)
            gap = np.where(long > 1e-4, (0.5 * (best[0] + dx) * wx + 0.5 * (best[1] + dy) * wy) / np.maximum(long, 1e-4), 9.0)
            edge = np.minimum(edge, gap)

    return edge, best[0], best[1], mark[(cy + own[1]) % down, (cx + own[0]) % across]


def staves(at, count, seed):
    rng = np.random.default_rng(seed)
    seat = rng.uniform(0.12, 0.88, count)
    mark = rng.uniform(size=(count, 4))
    y = at * count
    c = np.floor(y).astype(int)
    off = np.stack([c + j + seat[(c + j) % count] - y for j in (-2, -1, 0, 1, 2)])
    rank = np.argsort(np.abs(off), axis=0)[:2]
    a = np.take_along_axis(off, rank[:1], 0)[0]
    b = np.take_along_axis(off, rank[1:], 0)[0]

    return np.abs(a + b) * 0.5, a, mark[(c + rank[0] - 2) % count]


def finish(out, name, height, tone, tint, span, deep, bump):
    texel = span / SIDE
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * texel)
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * texel)
    n = np.dstack((-dx * bump, dy * bump, np.ones_like(dx)))
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    shade = np.ones_like(height)

    for metres, share in deep:
        hollow = np.maximum(soft(height, metres / texel) - height, 0)
        shade *= 1 - share * np.clip(hollow / (metres * 0.55), 0, 1)

    colour = np.clip(tint * (tone * (0.30 + 0.70 * shade))[..., None], 0, 1)
    sheets = {"a": colour, "n": np.dstack((n[..., 0] * 0.5 + 0.5, n[..., 1] * 0.5 + 0.5, shade))}

    for key, sheet in sheets.items():
        small = sheet.reshape(SIDE // 2, 2, SIDE // 2, 2, 3).mean((1, 3))
        Image.fromarray(np.uint8(np.clip(small, 0, 1) * 255 + 0.5)).save(out / f"{name}_{key}.jpg", quality=88, subsampling=0, optimize=True)

    print(name, "mean", (colour.reshape(-1, 3).mean(0)).round(4), "spread", colour.mean(2).std().round(3))


def rope(out):
    span = 5.0
    bend = [cloud(s, 210) * 0.036 for s in (1, 11)]
    fray = [cloud(s, 26, 4) * 0.0032 for s in (21, 31)]
    u = U + bend[0] + fray[0]
    v = V + bend[1] + fray[1]
    gap, bx, by, mark = cells(u, v, 4, 4, 4)
    gap *= span / 4
    dome = 1 - np.exp(-gap / 0.13)
    away = (mark[..., :2] - 0.5) * 1.5
    fx = bx + away[..., 0]
    fy = by + away[..., 1]
    far = np.sqrt(fx * fx * (0.7 + 0.9 * mark[..., 2]) + fy * fy)
    turn = far * (74 + 34 * mark[..., 3]) + cloud(41, 150, 2) * 3.4 + cloud(47, 40, 2) * 0.42
    fold = np.abs(np.sin(turn * 0.5)) ** 0.62
    ropy = smooth(-0.3, 0.3, cloud(51, 240, 4) + (mark[..., 2] - 0.42) * 1.2)
    ropy *= smooth(0.02, 0.14, gap)
    height = 0.07 * dome + (mark[..., 3] - 0.5) * 0.09 + bx * (mark[..., 0] - 0.5) * 0.16 + by * (mark[..., 1] - 0.5) * 0.16
    height += ropy * (fold - 0.55) * (0.026 + 0.010 * cloud(57, 160, 2))
    height += (1 - ropy) * (cloud(61, 34, 5) * 0.011 + np.abs(cloud(67, 60, 4)) * -0.016)
    split, _, _, _ = cells(u + cloud(71, 60, 4) * 0.006, v + cloud(75, 60, 4) * 0.006, 13, 13, 9)
    hair = np.exp(-(split * span / 13) / 0.007) * smooth(-0.1, 0.7, cloud(81, 200, 2))
    height -= hair * 0.026
    crack = np.exp(-gap / (0.008 + 0.024 * smooth(-0.4, 1.6, cloud(91, 150, 3)))) * smooth(-0.9, 0.3, cloud(95, 190, 3))
    height -= crack * 0.085
    loose = np.zeros((SIDE, SIDE))
    warmth = np.zeros((SIDE, SIDE))
    spread = smooth(-0.15, 0.9, cloud(101, 210, 4)) * (1 - 0.75 * ropy)

    for count, seed, lift, share in ((22, 111, 0.050, 0.34), (46, 121, 0.028, 0.46), (96, 131, 0.014, 0.52), (190, 141, 0.007, 0.5)):
        wob = noise(seed + 3, 9) * 0.0011
        e, sx, sy, m = cells(U + wob, V + np.roll(wob, 400, 0), count, count, seed)
        on = m[..., 0] < share * (0.10 + 0.9 * spread)
        size = span / count
        body = smooth(0.0, 0.17, e - 0.10 * m[..., 1]) * on
        chip = body * (lift * (0.55 + 0.45 * m[..., 2]) + (sx * (m[..., 1] - 0.5) + sy * (m[..., 3] - 0.5)) * lift * 0.9)
        height = np.where(body > 0.02, np.maximum(height, soft(height, size / span * SIDE * 0.3) + chip), height)
        loose = np.where(body > 0.4, 0.80 + 0.55 * m[..., 2], loose)
        warmth = np.where(body > 0.4, m[..., 1], warmth)

    grain = noise(151, 1.7) * 0.55 + noise(153, 4.2) * 0.45
    pits = smooth(1.0, 2.0, noise(157, 3.2)) * (1 - 0.4 * ropy)
    height += grain * 0.0011 - pits * 0.0042
    lifted = np.clip((height - soft(height, 34)) / 0.026, -1, 1)
    tone = 0.28 * (1 + 0.17 * cloud(161, 240, 4) + 0.30 * lifted + 0.10 * grain - 0.22 * pits)
    tone *= np.where(loose > 0, loose, 1.0) * (1 - 0.62 * crack) * (1 - 0.45 * hair)
    tone *= 1 + (mark[..., 2] - 0.5) * 0.34
    rusty = 0.8 * smooth(1.0, 2.3, cloud(171, 150, 5) + 0.35 * grain - 0.4 * lifted) * (1 - 0.35 * ropy)
    rusty = np.maximum(rusty, 0.7 * smooth(0.90, 0.96, warmth))
    tint = np.array([1.02, 1.0, 0.985]) + rusty[..., None] * np.array([0.24, 0.0, -0.17])
    finish(out, "lava_rope", height, np.clip(tone, 0.02, 1), tint, span, ((0.05, 0.5), (0.16, 0.6), (0.5, 0.35)), 1.25)


def wall(out):
    span = 11.0
    down = U
    side = V
    sway = cloud(201, 420, 3, (1, 0.6)) * 0.0036 + noise(207, 60, (0.3, 1)) * 0.0012
    gap, sy, mark = staves(side + sway, 19, 14)
    column = mark[..., 0]
    joint = np.exp(-gap * (span / 19) / 0.040)
    rib, ry, own = staves(side + sway * 1.15 + cloud(211, 120, 3, (0.4, 1)) * 0.0010, 47, 18)
    block = (down + cloud(221, 60, 3) * 0.004 + (sy * 0.05 + own[..., 3]) * 0.12) * np.floor(4 + 5 * mark[..., 1]) + mark[..., 2]
    chunk = np.floor(block)
    cut = np.minimum(block - chunk, chunk + 1 - block) / np.floor(4 + 5 * mark[..., 1]) * span
    split = np.maximum(np.exp(-rib * (span / 47) / 0.014) * 0.8, np.exp(-cut / 0.030) * smooth(0.25, 0.6, own[..., 0]))
    pick = np.modf(np.sin(chunk * 12.9 + mark[..., 3] * 78.2) * 437.5)[0]
    height = (column - 0.5) * 0.66 + (own[..., 1] - 0.5) * 0.16 + pick * 0.10
    height += (0.5 - np.abs(sy)) * 0.26 + (0.5 - np.abs(ry)) * 0.05
    height -= joint * 0.30 + split * 0.09
    broken = smooth(-0.3, 0.9, cloud(231, 300, 4))
    height += broken * (cloud(241, 60, 5) * 0.12 - np.abs(cloud(251, 90, 4)) * 0.17)
    height += cloud(261, 40, 5, (0.35, 1.5)) * 0.018 + noise(271, 5) * 0.004
    lifted = np.clip((height - soft(height, 40)) / 0.16, -1, 1)
    run = cloud(281, 190, 4, (0.4, 1.4))
    tone = 0.235 * (1 + 0.16 * cloud(291, 260, 4) + 0.34 * lifted + 0.07 * run + 0.07 * noise(297, 2.4) + (column - 0.5) * 0.42)
    tone *= (1 - 0.66 * joint) * (1 - 0.42 * split)
    rusty = smooth(0.9, 1.9, cloud(301, 170, 5, (0.3, 1.5)) - 0.4 * lifted)
    pale = smooth(1.0, 2.0, cloud(311, 110, 5, (0.3, 1.4)) + 0.5 * lifted)
    tint = np.array([1.01, 1.0, 0.99]) + rusty[..., None] * np.array([0.16, 0.0, -0.10])
    finish(out, "lava_wall", height, np.clip(tone * (1 + 0.42 * pale), 0.02, 1), tint, span, ((0.15, 0.4), (0.5, 0.6), (1.4, 0.4)), 0.85)


if __name__ == "__main__":
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    rope(target)
    wall(target)
