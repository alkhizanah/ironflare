import sys
import numpy as np
from PIL import Image

N = 1024
rng = np.random.default_rng(7)


def noise(cells, seed):
    r = np.random.default_rng(seed).random((cells, cells)).astype(np.float32)
    tiled = np.tile(r, (3, 3))
    big = Image.fromarray(tiled).resize((N * 3, N * 3), Image.BICUBIC)
    return np.asarray(big)[N:2 * N, N:2 * N]


def fbm(cells, octaves, seed):
    total = np.zeros((N, N), np.float32)
    amp = 1.0
    norm = 0.0

    for o in range(octaves):
        total += noise(cells * 2 ** o, seed + o * 13) * amp
        norm += amp
        amp *= 0.5

    return total / norm


def blur(a, k):
    out = a.copy()

    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx or dy:
                out += np.roll(np.roll(a, dy, 0), dx, 1) * k

    return out / (1 + 8 * k)


def stones(g, count, rmin, rmax, seed, depth):
    r = np.random.default_rng(seed)

    for _ in range(count):
        cx, cy = r.random(2) * N
        rad = rmin + (rmax - rmin) * r.random() ** 2
        tone = (r.random() - 0.5) * 0.25
        ang = r.random() * np.pi
        sq = 0.6 + r.random() * 0.4
        s = int(rad * 2 + 3)
        ys, xs = np.mgrid[-s:s + 1, -s:s + 1].astype(np.float32)
        rx = xs * np.cos(ang) + ys * np.sin(ang)
        ry = (-xs * np.sin(ang) + ys * np.cos(ang)) / sq
        rr = np.sqrt(rx * rx + ry * ry) / rad
        inside = rr < 1
        shade = tone + (1 - rr) * 0.12 - (xs + ys) / (rad * 4) * 0.12
        shadow = np.clip(1 - np.sqrt((xs - rad * 0.3) ** 2 + (ys - rad * 0.3) ** 2) / (rad * 1.3), 0, 1) * 0.12
        yi = (np.arange(-s, s + 1) + int(cy)) % N
        xi = (np.arange(-s, s + 1) + int(cx)) % N
        patch = g[np.ix_(yi, xi)]
        patch = patch - shadow * (~inside) * depth
        patch = np.where(inside, 0.5 + shade, patch)
        g[np.ix_(yi, xi)] = patch


def dirt():
    g = 0.5 + (fbm(4, 5, 101) - 0.5) * 0.45
    g += (fbm(48, 2, 103) - 0.5) * 0.12
    stones(g, 500, 5.0, 14.0, 109, 1.0)
    stones(g, 2500, 1.5, 4.5, 111, 0.6)
    g += (rng.random((N, N)).astype(np.float32) - 0.5) * 0.08
    g = blur(g, 0.3)
    return g


def sand():
    y = np.mgrid[0:N, 0:N][0].astype(np.float32) / N
    warp = fbm(3, 3, 201) * 2.2
    phase = (y * 9 + warp) % 1.0
    ripple = np.where(phase < 0.7, phase / 0.7, (1 - phase) / 0.3)
    # Calm pockets interrupt the wind ridges before a whole tile repeats.
    exposure = np.clip((fbm(3, 3, 219) - 0.32) * 2.5, 0, 1)
    g = 0.5 + (ripple - 0.5) * (0.028 + 0.063 * exposure)
    g += (fbm(2, 3, 203) - 0.5) * 0.16
    fine = (y * 31 + warp * 2.5) % 1.0
    g += (np.where(fine < 0.75, fine / 0.75, (1 - fine) / 0.25) - 0.5) * 0.027 * exposure
    g += (rng.random((N, N)).astype(np.float32) - 0.5) * 0.12
    g = blur(g, 0.25)
    stones(g, 600, 0.6, 1.4, 205, 0.4)
    return g


def main(path, out):
    im = np.asarray(Image.open(path).convert('RGBA')).astype(np.float32) / 255
    d = dirt()
    s = sand()
    d = d - d.mean() + im[:, :, 1].mean()
    s = s - s.mean() + im[:, :, 2].mean()
    im = im.copy()
    im[:, :, 1] = np.clip(d, 0, 1)
    im[:, :, 2] = np.clip(s, 0, 1)
    Image.fromarray((im * 255 + 0.5).astype(np.uint8), 'RGBA').save(out, optimize=True)


main(sys.argv[1], sys.argv[2])
