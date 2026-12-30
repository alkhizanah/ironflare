import pathlib
import sys

import numpy as np
from PIL import Image

N = 1024
SIZE = 512
rng = np.random.default_rng(41)


def noise(fx, fy, seed, octaves=5, fall=0.5):
    r = np.random.default_rng(seed)
    out = np.zeros((N, N))
    amp = 1.0
    total = 0.0

    for _ in range(octaves):
        if max(fx, fy) > N // 2:
            break

        grid = r.random((fy, fx))
        x = np.arange(N) * fx / N
        y = np.arange(N) * fy / N
        xi, yi = x.astype(int), y.astype(int)
        tx, ty = x - xi, y - yi
        tx = tx * tx * (3 - 2 * tx)
        ty = (ty * ty * (3 - 2 * ty))[:, None]
        a = grid[yi % fy][:, xi % fx] * (1 - tx) + grid[yi % fy][:, (xi + 1) % fx] * tx
        b = grid[(yi + 1) % fy][:, xi % fx] * (1 - tx) + grid[(yi + 1) % fy][:, (xi + 1) % fx] * tx
        out += amp * (a * (1 - ty) + b * ty)
        total += amp
        amp *= fall
        fx, fy = fx * 2, fy * 2

    return out / total - 0.5


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def blur(v, radius):
    f = np.fft.fftfreq(N)
    k = np.exp(-2 * (np.pi * radius) ** 2 * (f[:, None] ** 2 + f[None, :] ** 2))

    return np.fft.ifft2(np.fft.fft2(v) * k).real


def cuts(count, spread, seed):
    r = np.random.default_rng(seed)
    at = (np.arange(count) + r.uniform(-spread, spread, count)) / count

    return np.sort(at % 1.0)


def cells(v, at):
    v = v % 1.0
    i = np.searchsorted(at, v, side="right") - 1
    lo = np.where(i < 0, at[-1] - 1, at[np.maximum(i, 0)])
    hi = np.where(i == len(at) - 1, at[0] + 1, at[np.minimum(i + 1, len(at) - 1)])

    return i % len(at), v - lo, hi - v


Y, X = np.mgrid[0:N, 0:N] / N
low = noise(3, 2, 1, 3)
mid = noise(12, 5, 2, 4)
fine = noise(48, 40, 3, 5, 0.6)


def ridged(fx, fy, seed, octaves=4):
    return sum((1 - np.abs(2 * noise(fx * 2**k, fy * 2**k, seed + k, 2)) * 3.2) * 0.5**k for k in range(octaves)) / 2


def columns():
    warp = X + 0.060 * low + 0.034 * mid + 0.010 * fine
    big, left, right = cells(warp, cuts(8, 0.40, 5))
    small, sl, sr = cells(warp + 0.016 * noise(20, 9, 6, 4), cuts(21, 0.46, 7))
    tall = np.random.default_rng(8).random(8)
    each = np.random.default_rng(9).random(21)
    gap = np.minimum(left, right)
    gap2 = np.minimum(sl, sr)
    open1 = 0.55 + 1.1 * smooth(-0.12, 0.16, noise(6, 7, 60, 3))
    open2 = smooth(-0.10, 0.14, noise(14, 9, 61, 3))
    body = np.sqrt(smooth(0, 0.042, gap / open1)) * (0.6 + 0.4 * tall[big])
    ribs = np.sqrt(smooth(0, 0.020, gap2)) * (0.10 + 0.34 * each[small]) * (0.35 + 0.65 * open2)
    height = body + ribs
    level = Y + each[small] * 0.83 + 0.060 * noise(26, 5, 62, 4) + 0.014 * fine + 0.05 * tall[big] * (sl - sr) / 0.05
    shelf, up, down = cells(level, cuts(5, 0.40, 20))
    pick = np.random.default_rng(30).random((21, 5))[small, shelf]
    height += (pick - 0.5) * 0.34 * smooth(0, 0.05, np.minimum(up, down))
    height -= 0.30 * (1 - smooth(0.0, 0.012, down)) * smooth(0.02, 0.14, noise(18, 8, 63, 3)) * (pick > 0.4)
    height += 0.26 * ridged(26, 5, 64) + 0.20 * ridged(18, 14, 70) + 0.42 * mid + 0.34 * fine + 0.20 * noise(120, 90, 75, 3, 0.7)
    pale = smooth(0.62, 0.86, np.random.default_rng(12).random(8)[big] + 0.4 * (np.random.default_rng(13).random(21)[small] - 0.5) + 1.3 * noise(5, 3, 14, 5, 0.65) + 0.5 * fine)

    return height, pale


def ledges():
    warp = Y + 0.030 * noise(2, 2, 15, 3) + 0.020 * mid + 0.008 * fine
    big, up, down = cells(warp, cuts(7, 0.42, 16))
    thin, tu, td = cells(warp + 0.012 * noise(9, 12, 17, 4), cuts(22, 0.46, 18))
    out = np.random.default_rng(19).random(7)
    each = np.random.default_rng(21).random(22)
    jut = noise(7, 5, 80, 4)
    height = (0.85 * out[big] + 0.30 * each[thin]) * (0.75 + 1.2 * jut)
    height -= 0.62 * (1 - smooth(0, 0.020, down)) + 0.34 * (1 - smooth(0, 0.009, td)) * smooth(-0.08, 0.10, noise(9, 16, 81, 3))
    block, bl, br = cells(X + each[thin] * 0.71 + 0.05 * noise(8, 22, 82, 4) + 0.012 * fine, cuts(6, 0.46, 22))
    pick = np.random.default_rng(23).random((22, 6))[thin, block]
    height += (pick - 0.5) * 0.16 - 0.26 * (1 - smooth(0, 0.007, np.minimum(bl, br))) * (pick > 0.66)
    height += 0.24 * ridged(6, 26, 84) + 0.20 * ridged(20, 16, 90) + 0.36 * mid + 0.30 * fine + 0.18 * noise(120, 90, 76, 3, 0.7)
    pale = smooth(0.58, 0.84, np.random.default_rng(25).random(22)[thin] + 1.2 * noise(4, 6, 26, 5, 0.65) + 0.4 * fine)

    return height, pale


def lit(height):
    h = blur(height, 0.8)
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 9
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 9
    sun = np.array([-0.50, -0.62, 0.60])
    size = np.sqrt(dx * dx + dy * dy + 1)
    light = np.clip((-dx * sun[0] - dy * sun[1] + sun[2]) / size, 0, 1.2)
    hollow = sum(np.clip(blur(h, r) - h, 0, None) * w for r, w in ((3, 1.2), (9, 1.1), (26, 0.7)))
    shade = (0.34 + 0.95 * light) * np.exp(-2.1 * hollow)

    return shade


def pack(v):
    img = Image.fromarray(np.clip(v * 255, 0, 255).astype(np.uint8)).resize((SIZE, SIZE), Image.LANCZOS)

    return np.asarray(img)


out = pathlib.Path(sys.argv[1])

for name, make in (("columns", columns), ("ledges", ledges)):
    height, pale = make()
    shade = lit(height)
    shade = shade * 0.5 / shade.mean()
    tone = 0.62 * (noise(4, 4, 31, 5)) + 1.0
    pack(shade * tone).tofile(out / f"frontier_{name}.r8")
    pack(pale).tofile(out / f"frontier_{name}_pale.r8")
