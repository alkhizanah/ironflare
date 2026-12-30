import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

N = 1024
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../src/client/assets/props/neon")
Y, X = np.mgrid[0:N, 0:N] / N
FREQ = np.hypot(np.fft.fftfreq(N)[:, None] * N, np.fft.rfftfreq(N)[None] * N)


def noise(seed, lo, hi, slope=1.0, stretch=(1, 1)):
    rng = np.random.default_rng(seed)
    fy, fx = np.fft.fftfreq(N)[:, None] * N * stretch[1], np.fft.rfftfreq(N)[None] * N * stretch[0]
    f = np.hypot(fy, fx)
    k = np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1) ** slope, 0)
    a = np.fft.irfft2(np.fft.rfft2(rng.standard_normal((N, N))) * k, (N, N))

    return a / a.std()


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def blur(a, r):
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (math.pi * FREQ / N * r) ** 2), (N, N))


def rgb(v, tone):
    return v[..., None] * np.asarray(tone, float)


def mixin(col, tone, k):
    return col * (1 - k[..., None]) + np.asarray(tone, float) * k[..., None]


def seams(xs, ys, w):
    d = np.full((N, N), 9.0)

    for x in xs:
        d = np.minimum(d, np.abs((X - x + 0.5) % 1 - 0.5))

    for y in ys:
        d = np.minimum(d, np.abs((Y - y + 0.5) % 1 - 0.5))

    return d * N / w


def cells(nx, ny, shift=0.0, seed=1):
    row = np.floor(Y * ny).astype(int)
    fx = (X * nx + (row % 2) * shift) % nx
    col = np.floor(fx).astype(int)
    rng = np.random.default_rng(seed)
    rnd = rng.random((3, ny, nx))[:, row, col]
    u, v = fx - col, Y * ny - row

    return u, v, rnd, np.minimum(np.minimum(u, 1 - u) * N / nx, np.minimum(v, 1 - v) * N / ny)


def dots(pts, r):
    d = np.full((N, N), 99.0)

    for x, y in pts:
        d = np.minimum(d, np.hypot((X - x + 0.5) % 1 - 0.5, (Y - y + 0.5) % 1 - 0.5) * N / r)

    return d


def streaks(seed, tops, length, width=1.0):
    rng = np.random.default_rng(seed)
    a = np.zeros((N, N))

    for x, y in tops:
        n = rng.integers(2, 5)

        for _ in range(n):
            cx = x + rng.normal(0, 0.012)
            run = length * rng.uniform(0.4, 1.2)
            t = ((Y - y) % 1) / run
            w = width * rng.uniform(1.5, 5) / N
            wob = 0.0012 * noise(int(rng.integers(1e6)), 1, 6)[:, :1]
            d = np.abs((X + wob - cx + 0.5) % 1 - 0.5) / w
            a = np.maximum(a, np.exp(-d * d) * np.clip(1 - t, 0, 1) ** 1.2 * (t < 1) * rng.uniform(0.4, 1))

    return a


def finish(col, h, rough, relief=6.0, glow=None, cavity=None, height=None):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * relief
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * relief
    k = 1 / np.sqrt(1 + gx * gx + gy * gy)
    lit = np.clip(1 + (gx * 0.20 + gy * 0.60) * 0.35, 0.74, 1.32)
    cav = np.clip(0.5 + (h - blur(h, 6)) * 0.5, 0, 1) if cavity is None else cavity
    col = np.clip(col * lit[..., None] * (0.72 + 0.56 * np.clip(cav, 0, 1))[..., None], 0, 1)
    a = np.zeros((N, N)) if glow is None else glow
    base = np.dstack([col, a])
    rel = np.dstack([0.5 - 0.5 * gx * k, 0.5 + 0.5 * gy * k, np.clip(rough, 0, 1), np.clip(cav if height is None else height, 0, 1)])

    return [np.uint8(np.clip(i, 0, 1) * 255 + 0.5) for i in (base, rel)]


def grain(seed, amount=1.0):
    return amount * (0.020 * noise(seed, 60, 512, 0.2) + 0.022 * noise(seed + 1, 14, 90, 0.8) + 0.035 * noise(seed + 2, 1, 14, 1.0))


def concrete():
    joints = [(0.0, 0.0, 0.62), (0.62, 0.0, 0.62), (0.0, 0.62, 1.0), (0.31, 0.62, 1.0)]
    d = np.full((N, N), 99.0)

    for y in (0.0, 0.62):
        d = np.minimum(d, np.abs((Y - y + 0.5) % 1 - 0.5) * N)

    for x, y0, y1 in joints:
        inside = (Y >= y0) & (Y < y1)
        d = np.where(inside, np.minimum(d, np.abs((X - x + 0.5) % 1 - 0.5) * N), d)

    row = (Y >= 0.62).astype(int)
    panel = np.where(row == 0, (X >= 0.62).astype(int), 2 + (X >= 0.31).astype(int))
    h = -1.1 * (1 - step(2, 6, d)) + 0.20 * step(6, 9, d) * (1 - step(14, 22, d))
    boards = 0.10 * np.sin(Y * 2 * math.pi * 13) * (panel == 3)
    h += boards + 0.04 * noise(12, 60, 512, 0.3)
    pits = noise(11, 30, 160, 0.5) - 1.5 * (1 - step(-0.4, 0.9, noise(10, 1, 6, 1.0)))
    h -= 0.45 * step(2.5, 3.2, pits)
    ties = dots([(0.07, 0.08), (0.55, 0.08), (0.07, 0.54), (0.55, 0.54), (0.69, 0.08), (0.93, 0.08), (0.69, 0.54), (0.93, 0.54)], 8)
    h -= 0.8 * (1 - step(0.7, 1.05, ties))
    v = 0.60 + np.array([0.020, -0.045, -0.015, 0.045])[panel] + 0.010 * noise(13, 60, 420, 0.2) + 0.010 * noise(14, 2, 14, 1.0)
    rng = np.random.default_rng(5)
    tops = [(rng.random(), 0.004) for _ in range(9)] + [(rng.random(), 0.624) for _ in range(8)] + [(0.07, 0.085), (0.93, 0.085), (0.55, 0.545)]
    run = streaks(14, tops, 0.42, 2.6)
    thin = streaks(19, tops[::2], 0.60, 1.0)
    col = rgb(v, (1.0, 1.0, 1.02))
    damp = step(0.6, 2.0, noise(15, 1, 6, 1.3) + 0.6 * noise(16, 5, 40, 1.0))
    col = mixin(col, (0.40, 0.41, 0.44), damp * 0.16)
    col = mixin(col, (0.31, 0.30, 0.30), np.maximum(run * 0.60, thin * 0.45))
    rust = streaks(9, [(0.07, 0.085), (0.69, 0.545), (0.55, 0.085)], 0.20, 1.3)
    col = mixin(col, (0.50, 0.34, 0.25), rust * 0.55)
    lip = step(0.4, 1.7, noise(17, 14, 110, 0.7) + 0.9 * (1 - step(4, 26, d))) * step(30, 6, d)
    col = mixin(col, (0.80, 0.79, 0.77), lip * 0.28)
    crack = np.abs(noise(8, 2, 26, 1.3))
    line = (1 - step(0.004, 0.020, crack)) * step(0.7, 1.6, noise(7, 1, 5, 1.0))
    h -= 0.6 * line
    col = mixin(col, (0.30, 0.29, 0.29), line * 0.6)
    patch = (np.abs(X - 0.80) < 0.085) & (np.abs(Y - 0.33) < 0.060)
    col = np.where(patch[..., None], col * 0.86 + 0.02, col)
    h = np.where(patch, h - 0.10, h)

    return finish(col, h, 0.86 - 0.14 * damp + 0.05 * noise(18, 30, 300, 0.4), 1.6)


def plaster():
    h = 0.10 * noise(21, 6, 60, 0.9) + 0.09 * noise(22, 60, 512, 0.25)
    chip = noise(23, 2, 60, 1.0) + 0.25 * noise(24, 60, 300, 0.4)
    off = step(3.05, 3.12, chip)
    rim = step(2.92, 3.05, chip) * (1 - off)
    h = h * (1 - 0.6 * off) - 0.9 * off + 0.25 * rim
    v = 0.64 + 0.012 * noise(25, 50, 420, 0.2) + 0.012 * noise(26, 1, 5, 1.0)
    col = rgb(v, (1.02, 1.0, 0.99))
    trowel = noise(27, 4, 200, 0.6, (0.25, 1.6))
    col *= (1 + 0.016 * trowel)[..., None]
    col = mixin(col, (0.47, 0.45, 0.43), off * 0.9)
    col = mixin(col, (0.80, 0.79, 0.76), rim * 0.6)
    rng = np.random.default_rng(6)
    run = streaks(28, [(rng.random(), rng.random()) for _ in range(20)], 0.45, 2.4)
    col = mixin(col, (0.36, 0.33, 0.33), run * 0.42)
    crack = np.abs(noise(29, 2, 24, 1.3))
    line = (1 - step(0.004, 0.022, crack)) * step(0.4, 1.4, noise(30, 1, 5, 1.0))
    h -= 0.7 * line
    col = mixin(col, (0.30, 0.28, 0.28), line * 0.6)

    return finish(col, h, 0.9 - 0.06 * off, 1.5)


def rivets():
    u, v, rnd, d = cells(2, 2, 0, 31)
    ring = step(3, 5, d) * (1 - step(9, 13, d))
    h = -1.2 * (1 - step(1.5, 5, d)) + 0.12 * ring + 0.03 * noise(31, 100, 512, 0.2)
    pts = [(cx / 2 + a, cy / 2 + b) for cx in (0, 1) for cy in (0, 1) for a in (0.035, 0.25, 0.465) for b in (0.035, 0.18, 0.32, 0.465)]
    pts = [p for p in pts if min(p[0] % 0.5, 0.5 - p[0] % 0.5) < 0.05 or min(p[1] % 0.5, 0.5 - p[1] % 0.5) < 0.05]
    bolt = dots(pts, 8.5)
    h += 1.1 * np.sqrt(np.clip(1 - bolt * bolt, 0, 1)) - 0.35 * step(1.0, 1.15, bolt) * (1 - step(1.15, 1.6, bolt))
    v = 0.60 + (rnd[0] - 0.5) * 0.10 + 0.010 * noise(32, 50, 420, 0.2) + 0.008 * noise(39, 2, 12, 1.0) + 0.018 * noise(33, 10, 400, 0.4, (0.1, 1.5))
    col = rgb(v, (1.0, 0.995, 0.99))
    wear = step(0.55, 1.5, noise(34, 4, 90, 0.8) + 1.0 * (1 - step(4, 34, d)))
    col = mixin(col, (0.80, 0.79, 0.77), wear * step(12, 5, d) * 0.35)
    field = noise(35, 3, 80, 0.9) + 0.75 * (1 - step(1, 26, d))
    halo, rust = step(0.7, 2.2, field), step(1.75, 2.5, field)
    col = mixin(col, (0.52, 0.42, 0.36), halo * 0.16)
    col = mixin(col, (0.40, 0.27, 0.20), rust * 0.45)
    run = streaks(36, [p for i, p in enumerate(pts) if i % 3 == 0], 0.16, 1.2)
    col = mixin(col, (0.36, 0.27, 0.22), run * 0.55)
    scr = step(2.5, 3.2, noise(37, 30, 500, 0.3, (0.12, 1.0)))
    col = mixin(col, (0.80, 0.80, 0.79), scr * 0.2)

    return finish(col, h, 0.60 + 0.25 * rust + 0.06 * noise(38, 10, 200, 0.5), 1.6)


def brick():
    u, v, rnd, d = cells(8, 26, 0.5, 41)
    d = d + 1.2 * noise(41, 10, 90, 0.6)
    face = step(3.0, 6.5, d)
    h = face * (1 + (rnd[1] - 0.5) * 0.3) + 0.12 * noise(42, 30, 512, 0.4) * face
    val = 0.58 + (rnd[0] - 0.5) * 0.20 + grain(43, 1.2)
    col = rgb(val, (1.03, 0.98, 0.95))
    col = mixin(col, (0.40, 0.385, 0.385), 1 - face)
    dark = (rnd[2] > 0.88).astype(float) * face
    col = mixin(col, (0.33, 0.31, 0.33), dark * 0.65)
    salt = step(0.8, 2.0, noise(44, 2, 40, 1.0))
    col = mixin(col, (0.70, 0.68, 0.67), salt * 0.35)

    return finish(col, h, 0.88 + 0.04 * noise(45, 30, 300, 0.4), 0.9)


def shutter():
    k = 16
    t = (Y * k) % 1
    prof = np.where(t < 0.80, np.sin(np.clip(t / 0.80, 0, 1) * math.pi) ** 0.55, 0)
    h = 1.6 * prof + 0.05 * noise(51, 40, 500, 0.3)
    v = 0.60 + 0.05 * (prof - 0.5) + grain(52, 0.8)
    col = rgb(v, (0.99, 1.0, 1.01))
    slat = np.random.default_rng(53).uniform(-0.03, 0.03, k)[np.floor(Y * k).astype(int)]
    col *= (1 + slat)[..., None]
    field = noise(54, 3, 90, 0.8) + 0.4 * (t > 0.72)
    rust = step(1.7, 2.5, field)
    col = mixin(col, (0.50, 0.42, 0.37), step(0.7, 2.1, field) * 0.35)
    col = mixin(col, (0.38, 0.26, 0.20), rust * 0.65)
    dirt = step(0.80, 0.86, t)
    col = mixin(col, (0.17, 0.17, 0.19), dirt * 0.85)
    scr = step(2.4, 3.1, noise(55, 20, 500, 0.3, (0.15, 1.0)))
    col = mixin(col, (0.80, 0.80, 0.79), scr * 0.4)

    return finish(col, h, 0.62 + 0.2 * rust, 0.55)


def vents():
    u, v, rnd, d = cells(2, 2, 0, 61)
    frame = 1 - step(26, 30, d)
    t = (v * 11) % 1
    slat = np.clip(1 - t / 0.62, 0, 1)
    gap = step(0.60, 0.68, t)
    h = np.where(frame > 0.5, 1.3, slat * 1.4 - 1.2 * gap) - 1.0 * (1 - step(1, 4, d)) + 0.04 * noise(61, 60, 500, 0.3)
    v0 = 0.58 + grain(62, 0.8)
    col = rgb(v0, (0.99, 1, 1.02))
    inner = 1 - frame
    col = mixin(col, (0.07, 0.07, 0.09), inner * gap)
    col *= (1 - 0.35 * inner * (1 - gap) * step(0.0, 0.62, t))[..., None]
    screw = dots([(a / 2 + p, b / 2 + q) for a in (0, 1) for b in (0, 1) for p in (0.014, 0.486) for q in (0.014, 0.486)], 6)
    h += 0.6 * np.sqrt(np.clip(1 - screw**2, 0, 1))
    dust = step(0.3, 1.8, noise(63, 3, 60, 1.0)) * inner * (1 - gap)
    col = mixin(col, (0.42, 0.38, 0.35), dust * 0.5)
    run = streaks(64, [(x, y) for x in (0.1, 0.22, 0.35, 0.62, 0.8, 0.93) for y in (0.485, 0.985)], 0.2, 1.8)
    col = mixin(col, (0.33, 0.29, 0.27), run * 0.4)

    return finish(col, h, 0.68 + 0.2 * dust, 0.6)


def paving():
    u, v, rnd, d = cells(4, 4, 0.5, 71)
    d = d + 0.5 * noise(71, 14, 120, 0.6)
    face = step(2.5, 6.0, d)
    lean = ((u - 0.5) * (rnd[2] - 0.5) + (v - 0.5) * (rnd[0] - 0.5)) * 0.8
    sunk = (rnd[1] < 0.22).astype(float)
    fine = noise(72, 70, 512, 0.15)
    worn = step(5, 11, d) * 0.12
    h = face * (0.95 + 0.35 * rnd[1] + lean + worn - 0.45 * sunk) + 0.09 * fine * face
    pit = step(2.3, 3.0, noise(73, 60, 260, 0.3))
    h -= 0.45 * pit * face
    chip = (1 - step(5, 13, d)) * step(1.1, 1.8, noise(70, 10, 60, 0.6))
    h -= 0.45 * chip * face
    val = 0.52 + (rnd[0] - 0.5) * 0.11 + 0.026 * fine + 0.018 * noise(74, 16, 90, 0.7)
    col = rgb(val, (1.0, 1.0, 1.03))
    col = mixin(col, (0.68, 0.68, 0.70), step(6.0, 7.5, d) * (1 - step(8.5, 12, d)) * 0.40)
    col = mixin(col, (0.40, 0.40, 0.42), chip * face * 0.55)
    col = mixin(col, (0.33, 0.33, 0.35), pit * face * 0.5)
    col = mixin(col, (0.17, 0.17, 0.19), 1 - face)
    crack = np.abs(noise(75, 3, 26, 1.2))
    line = (1 - step(0.004, 0.018, crack)) * (rnd[2] > 0.74) * face
    h -= 0.7 * line
    col = mixin(col, (0.22, 0.22, 0.24), line * 0.8)
    low = np.clip(1 - face, 0, 1)
    wet = np.clip(0.60 + lean * 0.8 + 0.22 * (rnd[1] - 0.5) - 0.30 * sunk + 0.05 * fine - 0.25 * pit - 0.25 * chip - 0.40 * line, 0.08, 1)

    return finish(col, h, 0.80 + 0.05 * noise(78, 60, 400, 0.3) - 0.10 * low, 1.1, height=wet * (1 - low) + 0.02 * low)


def asphalt():
    g = noise(81, 110, 440, 0.05)
    stone = step(0.9, 1.6, noise(80, 90, 300, 0.1))
    h = 0.34 * g + 0.30 * stone
    val = 0.38 + 0.050 * np.clip(g, -2, 3) + 0.014 * noise(83, 12, 60, 0.8)
    col = rgb(val, (1.0, 1.0, 1.02))
    col = mixin(col, (0.62, 0.62, 0.65), stone * 0.40)
    track = np.exp(-(((Y - 0.27) / 0.075) ** 2)) + np.exp(-(((Y - 0.77) / 0.075) ** 2))
    col = mixin(col, (0.33, 0.33, 0.355), track * 0.30)
    h -= track * 0.12 * np.clip(g, 0, 3)
    patch, rims = np.zeros((N, N)), np.zeros((N, N))

    for x0, y0, x1, y1 in ((0.06, 0.40, 0.42, 0.56), (0.55, 0.88, 0.95, 0.985)):
        e = np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y)) * N + 1.6 * noise(84, 8, 60, 0.7)
        patch = np.maximum(patch, step(-2, 2, e))
        rims = np.maximum(rims, np.exp(-((e / 4) ** 2)))

    col = mixin(col, (0.31, 0.31, 0.33), patch * 0.45)
    col = mixin(col, (0.16, 0.16, 0.18), rims * 0.70)
    h += 0.25 * rims
    crack = np.abs(noise(85, 2, 30, 1.2))
    line = (1 - step(0.004, 0.022, crack)) * step(0.5, 1.2, noise(86, 1, 5, 1.0)) * (1 - patch)
    h -= 1.0 * line
    col = mixin(col, (0.14, 0.14, 0.16), line * 0.85)
    wet = np.clip(0.66 - 0.36 * track + 0.05 * g + 0.10 * stone - 0.12 * patch + 0.20 * rims - 0.45 * line, 0.05, 1)

    return finish(col, h, 0.86 - 0.06 * track + 0.03 * g, 0.8, height=wet)


def quay():
    u, v, rnd, d = cells(3, 6, 0.5, 91)
    d = d + 2.2 * noise(91, 5, 60, 0.8)
    face = step(3, 9, d)
    bump = np.sin(np.clip(u, 0, 1) * math.pi) ** 0.3 * np.sin(np.clip(v, 0, 1) * math.pi) ** 0.3
    h = face * (1.0 + 0.6 * bump) + 0.35 * noise(92, 6, 60, 0.9) * face + 0.12 * noise(93, 60, 500, 0.3)
    val = 0.55 + (rnd[0] - 0.5) * 0.14 + grain(94, 1.4)
    col = rgb(val, (0.98, 1.0, 1.03))
    col = mixin(col, (0.24, 0.25, 0.27), 1 - face)
    algae = step(0.4, 1.7, noise(95, 2, 50, 1.0))
    col = mixin(col, (0.33, 0.40, 0.36), algae * 0.45)
    run = streaks(96, [(i / 13, 0.01) for i in range(13)], 0.6, 2.2)
    col = mixin(col, (0.33, 0.34, 0.36), run * 0.4)

    return finish(col, h, 0.74 - 0.15 * algae, 0.8)


def wood():
    k = 10
    row = np.floor(X * k).astype(int)
    t = X * k - row
    rng = np.random.default_rng(101)
    r = rng.random((3, k))
    d = np.minimum(t, 1 - t) * N / k
    line = np.zeros((N, N))
    fib = noise(102, 3, 500, 0.55, (1.0, 14.0))
    knots = np.zeros((N, N))

    for i in range(k):
        for _ in range(2):
            cx, cy = (i + rng.uniform(0.3, 0.7)) / k, rng.random()
            q = np.hypot((X - cx) * N / 14, ((Y - cy + 0.5) % 1 - 0.5) * N / 26)
            knots = np.maximum(knots, np.exp(-q * q) * (row == i))

    end = np.abs((Y - r[1][row] + 0.5) % 1 - 0.5) * N
    gap = np.maximum(1 - step(1.5, 4.5, d), 1 - step(1.2, 3.5, end))
    h = 1.0 - 1.4 * gap + 0.12 * fib - 0.2 * knots
    val = 0.60 + (r[0][row] - 0.5) * 0.18 + 0.045 * fib + 0.02 * noise(103, 1, 10, 1.0)
    col = rgb(val, (1.05, 0.92, 0.76))
    col = mixin(col, (0.36, 0.25, 0.18), np.clip(knots, 0, 1) * 0.75)
    col = mixin(col, (0.13, 0.10, 0.09), gap * 0.9)
    nail = dots([((i + a) / k, (r[1][i] + b) % 1) for i in range(k) for a in (0.25, 0.75) for b in (0.018, -0.018)], 4)
    col = mixin(col, (0.24, 0.22, 0.22), 1 - step(0.7, 1.1, nail))
    grey = step(0.2, 1.8, noise(104, 1, 30, 1.1))
    col = mixin(col, (0.50, 0.48, 0.46), grey * 0.3)

    return finish(col, h, 0.82 + 0.05 * fib, 0.9)


def deck():
    k = 16
    gx, gy = X * k, Y * k
    a = (np.floor(gx) + np.floor(gy)) % 2
    u, v = gx % 1 - 0.5, gy % 1 - 0.5
    s = math.sqrt(0.5)
    p, q = (u + v) * s, (u - v) * s
    p, q = np.where(a > 0, p, q), np.where(a > 0, q, p)
    bump = np.clip(1 - (p / 0.42) ** 2 - (q / 0.12) ** 2, 0, 1) ** 0.5
    d = seams((0,), (0, 0.5), 1)
    h = 0.9 * bump - 1.0 * (1 - step(1.5, 4, d)) + 0.05 * noise(111, 60, 500, 0.3)
    val = 0.50 + 0.10 * bump + grain(112, 0.9)
    col = rgb(val, (0.99, 1.0, 1.02))
    field = noise(113, 2, 80, 0.9)
    rust = step(1.4, 2.4, field) * (1 - 0.6 * bump)
    col = mixin(col, (0.40, 0.34, 0.30), step(0.5, 1.9, field) * 0.35)
    col = mixin(col, (0.33, 0.23, 0.18), rust * 0.65)
    col = mixin(col, (0.76, 0.77, 0.78), bump * step(0.0, 1.5, noise(114, 1, 10, 1.0)) * 0.5)
    col = mixin(col, (0.14, 0.14, 0.16), (1 - step(1.5, 4, d)) * 0.8)

    return finish(col, h, 0.55 + 0.25 * rust - 0.1 * bump, 1.0)


def fabric():
    k = 220
    weave = np.sin(X * k * 2 * math.pi) * 0.5 + np.sin(Y * k * 2 * math.pi) * 0.5
    fold = noise(121, 1, 9, 1.1, (1.0, 0.35))
    h = 0.10 * weave + 0.9 * fold / 2
    val = 0.66 + 0.02 * weave + 0.045 * fold + grain(122, 0.8)
    col = rgb(val, (1.0, 0.99, 0.97))
    stripe = step(0.48, 0.49, np.abs((X * 4) % 1 - 0.5) + 0.25)
    col = mixin(col, (0.40, 0.40, 0.42), stripe * 0.85)
    hem = 1 - step(1, 3, np.abs(seams((), (0.0,), 1) - 14))
    col = mixin(col, (0.36, 0.35, 0.35), hem * 0.5)
    stain = step(0.5, 1.8, noise(123, 1, 20, 1.2))
    col = mixin(col, (0.42, 0.39, 0.37), stain * 0.35)

    return finish(col, h, np.full((N, N), 0.93), 1.0)


def glass():
    sky = 0.12 + 0.10 * step(0.75, 0.0, Y)
    val = sky + 0.006 * noise(131, 1, 30, 1.0)
    col = rgb(val, (0.72, 0.92, 1.18))
    band = step(0.0, 0.05, (X + Y * 0.6) % 1 - 0.18) * step(0.0, 0.05, 0.36 - (X + Y * 0.6) % 1)
    col += rgb(band * 0.035, (0.7, 0.95, 1.1))
    drops = step(2.7, 3.3, noise(132, 40, 200, 0.4))
    col = mixin(col, (0.34, 0.42, 0.48), drops * 0.5)
    dirt = step(0.5, 2.0, noise(133, 2, 50, 1.0))
    col = mixin(col, (0.20, 0.20, 0.22), dirt * 0.4)

    return finish(col, 0.15 * drops, 0.10 + 0.25 * dirt, 1.0, cavity=np.full((N, N), 0.5))


def tiles():
    u, v, rnd, d = cells(10, 20, 0, 141)
    face = step(2.0, 4.5, d)
    h = face * 1.0 + 0.25 * step(3, 11, d) + 0.02 * noise(141, 4, 60, 1.0)
    val = 0.62 + (rnd[0] - 0.5) * 0.09 + 0.012 * noise(142, 20, 300, 0.6) + 0.03 * (0.5 - v)
    col = rgb(val, (0.97, 1.0, 1.0))
    col = mixin(col, (0.28, 0.28, 0.29), 1 - face)
    gone = (rnd[2] > 0.965).astype(float) * face
    h -= gone * 0.8
    col = mixin(col, (0.38, 0.36, 0.35), gone * 0.9)
    grime = step(0.2, 1.8, noise(143, 2, 40, 1.0) + 0.5 * (1 - step(2, 9, d)))
    col = mixin(col, (0.34, 0.33, 0.33), grime * 0.3)

    return finish(col, h, 0.34 + 0.4 * (1 - face) + 0.2 * grime + 0.3 * gone, 0.8)


def pipe():
    d = seams((), (0.0,), 1)
    band = 1 - step(16, 20, d)
    h = 0.9 * band + 0.05 * noise(151, 60, 500, 0.3) + 0.05 * noise(152, 4, 40, 1.0)
    val = 0.60 + grain(153, 0.9) + 0.02 * noise(154, 6, 400, 0.5, (1.4, 0.15))
    col = rgb(val, (1.0, 1.0, 1.0))
    field = noise(155, 2, 90, 0.9) + 0.7 * np.exp(-(((d - 22) / 16) ** 2))
    rust = step(1.6, 2.5, field)
    col = mixin(col, (0.52, 0.42, 0.35), step(0.6, 2.0, field) * 0.40)
    col = mixin(col, (0.38, 0.25, 0.18), rust * 0.7)
    chip = step(1.9, 2.2, noise(156, 6, 200, 0.6))
    col = mixin(col, (0.78, 0.77, 0.75), chip * 0.5)

    return finish(col, h, 0.56 + 0.3 * rust, 1.0)


def paint():
    h = 0.06 * noise(161, 50, 512, 0.25)
    val = 0.70 + grain(162, 0.9)
    col = rgb(val, (1.0, 1.0, 1.0))
    scr = step(2.3, 3.0, noise(163, 25, 500, 0.35, (0.2, 1.0)))
    chip = step(2.0, 2.15, noise(164, 5, 160, 0.7))
    h -= 0.4 * chip
    col = mixin(col, (0.86, 0.86, 0.85), scr * 0.5)
    col = mixin(col, (0.40, 0.37, 0.35), chip * 0.8)
    dirt = step(0.3, 1.9, noise(165, 1, 30, 1.1))
    col = mixin(col, (0.46, 0.44, 0.43), dirt * 0.32)

    return finish(col, h, 0.68 + 0.2 * chip + 0.05 * dirt, 1.0)


def hazard():
    s = ((X + Y) * 8) % 1
    yellow = step(0.0, 0.012, s) * step(0.5, 0.488, s)
    val = 0.62 + grain(171, 1.0)
    col = mixin(rgb(val * 0.34, (1, 1, 1.05)), (0, 0, 0), np.zeros((N, N)))
    col = col * (1 - yellow[..., None]) + rgb(val * 1.10, (1.0, 0.70, 0.18)) * yellow[..., None]
    worn = step(0.75, 1.15, noise(172, 3, 160, 0.75))
    col = col * (1 - 0.85 * worn[..., None]) + rgb(0.42 + grain(173, 1.0), (1.0, 0.98, 0.96)) * 0.85 * worn[..., None]
    h = 0.35 * (1 - worn) + 0.06 * noise(174, 50, 500, 0.3)

    return finish(col, h, 0.74 + 0.12 * worn, 1.0)


def leaves():
    im = Image.new("RGB", (N, N), (30, 44, 34))
    hh = Image.new("L", (N, N), 0)
    rng = np.random.default_rng(181)
    d, dh = ImageDraw.Draw(im), ImageDraw.Draw(hh)
    order = 900

    for i in range(order):
        cx, cy, a, s = rng.random() * N, rng.random() * N, rng.random() * 6.28, rng.uniform(34, 74)
        k = i / order
        g = rng.uniform(0.75, 1.15) * (0.45 + 0.6 * k)
        tone = np.array([84, 128, 78]) * g + rng.uniform(-8, 12) * np.array([1, 0.4, 0.2])

        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                pts = []

                for t in np.linspace(0, 1, 9):
                    w = math.sin(math.pi * t**0.8) * s * 0.26
                    pts.append((t * s, w))

                for t in np.linspace(1, 0, 9):
                    w = math.sin(math.pi * t**0.8) * s * 0.26
                    pts.append((t * s, -w))

                q = [(cx + ox + x * math.cos(a) - y * math.sin(a), cy + oy + x * math.sin(a) + y * math.cos(a)) for x, y in pts]
                d.polygon(q[:9] + [q[0]], fill=tuple(int(c) for c in np.clip(tone * 1.12, 0, 255)))
                d.polygon(q[9:] + [q[9]], fill=tuple(int(c) for c in np.clip(tone * 0.88, 0, 255)))
                d.line([q[0], q[8]], fill=tuple(int(c) for c in np.clip(tone * 1.35, 0, 255)), width=2)
                dh.polygon(q, fill=int(60 + 190 * k))

    col = np.asarray(im, float) / 255
    h = np.asarray(hh, float) / 255 * 2

    col = np.clip(col * 1.35, 0, 0.85)

    return finish(col * (1 + 0.5 * grain(182))[..., None], h, np.full((N, N), 0.72), 0.7)


def gravel():
    a = noise(191, 20, 90, 0.4)
    h = 0.5 * a + 0.1 * noise(192, 90, 500, 0.3)
    val = 0.34 + 0.05 * np.clip(a, -2, 2.5) + grain(193, 1.2)
    col = rgb(val, (1.08, 0.96, 0.86))
    moss = step(0.7, 1.7, noise(194, 2, 40, 1.0))
    col = mixin(col, (0.24, 0.32, 0.20), moss * 0.5)

    return finish(col, h, np.full((N, N), 0.95), 0.9)


def felt():
    d = seams((0,), (0, 0.5), 1)
    lap = 1 - step(0, 26, ((Y * 2) % 1) * N / 2)
    h = 0.25 * noise(201, 80, 450, 0.1) + 0.6 * lap - 0.5 * (1 - step(1, 3, d))
    val = 0.42 + 0.03 * noise(202, 80, 450, 0.1) + grain(203, 1.0) + 0.05 * lap
    col = rgb(val, (0.99, 1.0, 1.04))
    ring = np.abs(noise(204, 1, 9, 1.4) - 0.8)
    pond = step(0.7, 0.9, noise(204, 1, 9, 1.4))
    col = mixin(col, (0.26, 0.27, 0.31), pond * 0.5)
    col = mixin(col, (0.56, 0.55, 0.53), np.exp(-((ring / 0.06) ** 2)) * 0.45)

    return finish(col, h, 0.9 - 0.45 * pond, 0.8)


TILING = [concrete, plaster, rivets, brick, shutter, vents, paving, asphalt, quay, wood, deck, fabric, glass, tiles, pipe, paint, hazard, leaves, gravel, felt]
