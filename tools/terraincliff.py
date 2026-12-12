import json
import os
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image

TERRAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "client", "assets", "textures", "terrain")


def levels(im):
    out = [im]

    while min(out[-1].size) > 4:
        w, h = out[-1].size
        out.append(out[-1].resize((max(4, w // 2), max(4, h // 2)), Image.LANCZOS))

    return out


def write_etc(path, im):
    chain = levels(im.convert("RGBA"))
    w, h = im.size
    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", w, h, len(chain), 0)

    for level in chain:
        data = etcpak.compress_etc2_rgb(level.tobytes(), level.size[0], level.size[1])
        out += struct.pack("<I", len(data)) + data

    open(path, "wb").write(out)


def wrap_blur(a, radius):
    f = np.fft.fftfreq(a.shape[0])
    g = np.exp(-2 * (np.pi * radius) ** 2 * (f[:, None] ** 2 + f[None, :] ** 2))

    return np.real(np.fft.ifft2(np.fft.fft2(a) * g)).astype(np.float32)


def bands(rng, count, jitter):
    cuts = (np.arange(count) + rng.uniform(-jitter, jitter, count)) / count

    return np.sort(np.mod(cuts + rng.uniform(), 1.0))


def owner(coord, cuts):
    idx = np.searchsorted(cuts, coord, side="right") - 1

    return np.mod(idx, len(cuts))


def edge_distance(coord, cuts):
    d = np.abs(coord[..., None] - cuts[None, ...])

    return np.min(np.minimum(d, 1.0 - d), axis=-1)


def build(src, out, seed):
    rng = np.random.default_rng(seed)
    albedo = np.asarray(Image.open(os.path.join(TERRAIN, f"{src}_a.jpg")).convert("RGB"), dtype=np.float32) / 255
    packed = np.asarray(Image.open(os.path.join(TERRAIN, f"{src}_n.jpg")).convert("RGB"), dtype=np.float32) / 255
    n = albedo.shape[0]
    lum = albedo @ np.array([0.3, 0.59, 0.11], dtype=np.float32)
    noise = wrap_blur(rng.standard_normal((n, n)).astype(np.float32), 14)
    noise /= np.abs(noise).max()
    fine = wrap_blur(lum - lum.mean(), 5)
    warp = (noise * 0.03 + fine * 0.16).astype(np.float32)
    warp2 = np.roll(np.rot90(warp), n // 3, 0)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    t = np.mod(yy + warp, 1.0)
    s = np.mod(xx + warp2, 1.0)
    column_cuts = bands(rng, 4, 0.3)
    column = owner(t, column_cuts)
    height = np.zeros((n, n), np.float32)
    shade = np.ones((n, n), np.float32)
    joint = np.full((n, n), 1.0, np.float32)
    gully_col = rng.integers(0, len(column_cuts))

    for c in range(len(column_cuts)):
        mask = column == c
        rows = int(rng.integers(2, 4))
        slant = rng.uniform(-0.25, 0.25)
        sc = np.mod(s + slant * t, 1.0)
        row_cuts = bands(rng, rows, 0.25)
        row = owner(sc, row_cuts)
        start = row_cuts[row]
        span = np.mod(np.roll(row_cuts, -1)[row] - start, 1.0)
        span = np.where(span <= 0, 1.0, span)
        fv = np.mod(sc - start, 1.0) / span
        tilt_down = rng.uniform(-0.6, 0.25, rows)[row]
        tilt_side = rng.uniform(-0.5, 0.5, rows)[row]
        level = rng.uniform(-0.6, 0.6, rows)[row]
        recess = -1.4 if c == gully_col else 0.0
        plane = level + recess + tilt_down * fv * 3.0 + tilt_side * np.mod(t - column_cuts[c], 1.0) * 10
        height = np.where(mask, plane, height)
        bright = rng.uniform(0.86, 1.14, rows)[row] * (0.78 if c == gully_col else 1.0)
        under = 0.72 + 0.28 * np.clip((1 - fv) / 0.3, 0, 1)
        shade = np.where(mask, bright * under, shade)
        joint = np.where(mask, np.minimum(edge_distance(sc, row_cuts) * n, joint * n) / n, joint)

    joint = np.minimum(joint * n, edge_distance(t, column_cuts) * n)
    width = 3.0 + 7.0 * np.clip(wrap_blur(rng.standard_normal((n, n)).astype(np.float32), 25) * 25 + 0.5, 0, 1)
    groove = np.exp(-((joint / width) ** 2))
    height = height - groove * 1.6
    height = wrap_blur(height, 1.6)
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5
    k = 2.2
    nx = packed[..., 0] * 2 - 1 - gx * k
    ny = packed[..., 1] * 2 - 1 - gy * k
    nz = np.sqrt(np.clip(1 - (packed[..., 0] * 2 - 1) ** 2 - (packed[..., 1] * 2 - 1) ** 2, 0.05, 1))
    norm = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny = nx / norm, ny / norm
    cavity = np.clip(1 - (wrap_blur(height, 10) - height) * 0.55, 0.25, 1.0)
    ao = np.clip(packed[..., 2] * cavity * (1 - 0.5 * groove), 0, 1)
    color = albedo * np.array([0.86, 0.87, 0.88], np.float32) * (shade * (0.7 + 0.3 * cavity) * (1 - 0.45 * groove))[..., None]
    out_a = Image.fromarray(np.clip(color * 255 + 0.5, 0, 255).astype(np.uint8), "RGB")
    out_n = Image.fromarray(np.clip(np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, ao], -1) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB")
    out_a.save(os.path.join(TERRAIN, f"{out}_a.jpg"), quality=93)
    out_n.save(os.path.join(TERRAIN, f"{out}_n.jpg"), quality=95)
    write_etc(os.path.join(TERRAIN, f"{out}_a.etc"), out_a)
    write_etc(os.path.join(TERRAIN, f"{out}_n.etc"), out_n)
    small = np.asarray(out_a.resize((64, 64), Image.BOX), dtype=np.float64).reshape(-1, 3) / 255

    return [round(float(v), 4) for v in small.mean(0)]


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "rock_quarry"
    out = sys.argv[2] if len(sys.argv) > 2 else "rock_cliff"
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    mean = build(src, out, seed)
    means_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "terrainpack_means.json")
    means = json.load(open(means_path)) if os.path.exists(means_path) else {}
    means[out] = mean
    json.dump(means, open(means_path, "w"), indent=1, sort_keys=True)
    print(out, mean)


main()
