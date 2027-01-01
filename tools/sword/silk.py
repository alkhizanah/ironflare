"""Bake the four tiling material layers used by the sword trails.

Red holds liquid folds, green fire tongues, blue crystal facets and alpha brush
bristles. The horizontal axis runs along the blade, the vertical one along the cut.
"""
from pathlib import Path

import numpy as np
from PIL import Image

SIZE = 512
OUT = Path(__file__).resolve().parents[2] / "src/client/sworddata/silk.png"
rng = np.random.default_rng(20270101)


def spectral(fx, fy, slope, low=0.0):
    ky = np.fft.fftfreq(SIZE)[:, None] * SIZE / fy
    kx = np.fft.fftfreq(SIZE)[None, :] * SIZE / fx
    k = np.sqrt(kx * kx + ky * ky)
    power = np.where(k > low, 1 / np.maximum(1, k) ** slope, 0) * np.exp(-((k / 40) ** 2))
    power[0, 0] = 0
    n = np.fft.ifft2(np.fft.fft2(rng.standard_normal((SIZE, SIZE))) * power).real
    return n / n.std()


def moved(a, dx, dy):
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    y, x = y + dy, x + dx
    j, i = np.floor(y).astype(int), np.floor(x).astype(int)
    v, u = y - j, x - i
    at = lambda b, c: a[(j + b) % SIZE, (i + c) % SIZE]
    return (at(0, 0) * (1 - u) + at(0, 1) * u) * (1 - v) + (at(1, 0) * (1 - u) + at(1, 1) * u) * v


def soft(a, radius):
    f = np.fft.fftfreq(SIZE)
    k = f[:, None] ** 2 + f[None, :] ** 2
    return np.fft.ifft2(np.fft.fft2(a) * np.exp(-2 * (np.pi * radius) ** 2 * k)).real


def even(a):
    ranks = np.empty(a.size)
    ranks[np.argsort(a, axis=None)] = np.linspace(0, 1, a.size)
    return ranks.reshape(a.shape)


def liquid():
    wx, wy = spectral(2, 1.2, 2.2) * 16, spectral(2, 1.2, 2.2) * 26
    total = np.zeros((SIZE, SIZE))
    for scale, gain in ((1, 1.0), (2, 0.55), (4, 0.24)):
        n = moved(spectral(4.4 * scale, 1.5 * scale, 3.4), wx, wy)
        total += gain * (1 - np.abs(np.tanh(n * 0.9))) ** 1.4
    return even(soft(total, 0.7))


def fire():
    a = spectral(5.5, 1.7, 1.9)
    for _ in range(7):
        s = spectral(3.4, 2.0, 2.6)
        gy, gx = np.gradient(np.pad(s, 1, mode="wrap"))
        a = moved(a, gy[1:-1, 1:-1] * 60, -gx[1:-1, 1:-1] * 95)
    return even(soft(a, 0.6))


def facets():
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    x += spectral(3, 3, 3) * 3
    aspect = 0.27
    crowd = even(spectral(2.2, 2.2, 2.4))
    seeds = rng.uniform(0, SIZE, (900, 2))
    seeds = seeds[rng.uniform(0, 1, 900) < 0.03 + 0.42 * crowd[seeds[:, 0].astype(int), seeds[:, 1].astype(int)] ** 3]
    tone = rng.uniform(0.04, 0.70, len(seeds))
    slope = rng.uniform(-1, 1, (len(seeds), 2)) * 0.0022
    tiles = [(i * SIZE, j * SIZE) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    places = np.concatenate([seeds + t for t in tiles])
    points = np.stack([y.ravel() * aspect, x.ravel()], 1)
    d, near = np.empty((len(points), 2)), np.empty(len(points), int)
    for start in range(0, len(points), 16384):
        part = points[start : start + 16384]
        far = np.sqrt(((part[:, None] - places[None] * (aspect, 1)) ** 2).sum(-1))
        near[start : start + 16384] = far.argmin(1)
        d[start : start + 16384] = np.partition(far, 1, axis=1)[:, :2]
    who = near % len(seeds)
    dy, dx = y.ravel() - places[near, 0], x.ravel() - places[near, 1]
    shade = np.clip(tone[who] + slope[who, 0] * dy + slope[who, 1] * dx, 0, 0.78)
    line = np.clip(1 - (d[:, 1] - d[:, 0]) / 1.7, 0, 1)
    return (shade * (1 - line) + line).reshape(SIZE, SIZE)


def bristles():
    a = spectral(60, 0.55, 1.25)
    b = spectral(150, 1.1, 0.7)
    c = spectral(9, 1.0, 1.8)
    wave = spectral(1.6, 1.0, 2.6) * 7
    return even(moved(a + 0.5 * b + 0.75 * c, wave, 0))


image = np.stack([liquid(), fire(), facets(), bristles()], -1)
Image.fromarray((image * 255 + 0.5).astype(np.uint8), "RGBA").save(OUT, optimize=True)
print(OUT, OUT.stat().st_size)
