import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "near"))
sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from textures import fbm, noise, write

SIZE = 1024
LUM = np.array([0.3, 0.59, 0.11], np.float32)
ROAD_SRC = Path(os.environ.get("ROAD_SRC", os.path.expanduser("~/ssd/track-engine/near/tex")))


def photo(name, size):
    im = Image.open(ROAD_SRC / f"{name}_2k.jpg").convert("RGB").resize((size, size), Image.LANCZOS)

    return np.asarray(im, np.float32) / 255


def track_grain(size, seed, warm, contrast):
    a = photo("asphalt_track_diff", size)
    lum = a @ LUM
    rel = lum / lum.mean()
    broad = fbm(size, [128, 256, 512], seed) - 0.5
    v = 0.5 * (1 + (rel - 1) * contrast) + broad * 0.06
    rgb = np.stack([v * warm[0], v * warm[1], v * warm[2]], -1)

    return norm(rgb)


def track_normal(size):
    n = photo("asphalt_track_nor_gl", size)
    r = photo("asphalt_track_rough", size)[..., 0]
    xy = np.clip(0.5 + (n[..., :2] - 0.5) * 2.5, 0, 1)
    polish = fbm(size, [96, 256, 512], 251) - 0.5
    rough = np.clip(0.55 + (r - r.mean()) * 6 + polish * 0.6, 0, 1)

    return np.dstack([xy, rough])


def norm(rgb, mean=0.5):
    lum = (rgb @ LUM).mean()

    return np.clip(rgb * (mean / lum), 0, 1)


def tile_blur(a, radius):
    n = a.shape[0]
    f = np.fft.fftfreq(n)
    k = np.exp(-2 * (np.pi * radius) ** 2 * (f[:, None] ** 2 + f[None, :] ** 2))

    return np.real(np.fft.ifft2(np.fft.fft2(a) * k)).astype(np.float32)


def stones(size, count, rmin, rmax, seed):
    r = np.random.default_rng(seed)
    pil = Image.new("F", (size * 3, size * 3), 0.0)
    d = ImageDraw.Draw(pil)
    xs = r.uniform(0, size, count)
    ys = r.uniform(0, size, count)
    rad = r.uniform(rmin, rmax, count)
    val = r.normal(0, 1, count)

    for ox in (0, size, 2 * size):
        for oy in (0, size, 2 * size):
            for x, y, rr, v in zip(xs, ys, rad, val):
                d.ellipse([ox + x - rr, oy + y - rr * 0.8, ox + x + rr, oy + y + rr * 0.8], fill=float(v))

    return np.asarray(pil, np.float32)[size : 2 * size, size : 2 * size]


def voronoi_edges(size, cells, seed, jitter=0.9):
    r = np.random.default_rng(seed)
    pts = (np.stack(np.meshgrid(np.arange(cells), np.arange(cells)), -1).reshape(-1, 2) + 0.5 + r.uniform(-jitter / 2, jitter / 2, (cells * cells, 2))) * size / cells
    tiled = np.concatenate([pts + np.array([dx, dy]) * size for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    warp_x = (noise(size, 64, seed + 1) - 0.5) * size / cells * 0.5
    warp_y = (noise(size, 64, seed + 2) - 0.5) * size / cells * 0.5
    px = (xx + warp_x).ravel()
    py = (yy + warp_y).ravel()
    best = np.full(px.size, 1e9, np.float32)
    second = np.full(px.size, 1e9, np.float32)

    for cx, cy in tiled:
        if cx < -size / cells * 2 or cx > size * (1 + 2 / cells) or cy < -size / cells * 2 or cy > size * (1 + 2 / cells):
            continue

        d = np.sqrt((px - cx) ** 2 + (py - cy) ** 2)
        closer = d < best
        second = np.where(closer, best, np.minimum(second, d))
        best = np.where(closer, d, best)

    return np.nan_to_num((second - best).reshape(size, size), nan=99.0, posinf=99.0)


def aggregate(size, seed, fine, coarse, amount):
    grain = noise(size, 1, seed) - 0.5
    chips = stones(size, int(size * size / (coarse * coarse * 9)), coarse * 0.5, coarse, seed + 7)
    chips = np.clip(chips, -2, 2) * 0.5

    return grain * fine + chips * amount


def snow(size):
    bumps = fbm(size, [24, 64, 192], 231) - 0.5
    fine = noise(size, 2, 232) - 0.5
    sparkle = (noise(size, 1, 233) > 0.985).astype(np.float32)
    ruts = np.abs(((np.arange(size)[None, :] / size * 5 + (fbm(size, [128], 234) - 0.5) * 0.6) % 1) - 0.5)
    ruts = np.exp(-((ruts / 0.05) ** 2)) * (fbm(size, [64, 256], 235) > 0.5)
    v = 0.5 + bumps * 0.14 + fine * 0.03 + sparkle * 0.12 - ruts * 0.05
    shade = np.clip(-bumps * 2, 0, 1)
    rgb = np.stack([v - shade * 0.035, v - shade * 0.01, v + shade * 0.03], -1)

    return norm(rgb)


def sand(size):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    warp = (fbm(size, [96, 256], 241) - 0.5) * 0.35
    ripple = np.sin((yy * 9 + xx * 2 + warp) * 2 * np.pi)
    ripple = np.sign(ripple) * np.abs(ripple) ** 0.6
    grain = noise(size, 1, 242) - 0.5
    patches = fbm(size, [64, 192, 512], 243) - 0.5
    pebbles = np.clip(stones(size, 900, 1.0, 2.4, 244), -1, 1)
    v = 0.5 + ripple * 0.045 + grain * 0.06 + patches * 0.08 + pebbles * 0.06
    rgb = np.stack([v * 1.03, v * 1.0, v * 0.95], -1)

    return norm(rgb)


def laterite(size):
    patches = fbm(size, [32, 96, 256], 251) - 0.5
    grain = noise(size, 1, 252) - 0.5
    pebbles = np.clip(stones(size, 3000, 1.4, 4.0, 253), -1.5, 1.5)
    wet = np.clip(fbm(size, [64, 192], 254) - 0.55, 0, 1) * 2.0
    tracks = np.exp(-((np.abs(((np.arange(size)[None, :] / size * 3 + (fbm(size, [128], 255) - 0.5) * 0.5) % 1) - 0.5) / 0.08) ** 2))
    v = 0.5 + patches * 0.14 + grain * 0.07 + pebbles * 0.07 - wet * 0.14 - tracks * 0.04
    rgb = np.stack([v * 1.12, v * 0.96, v * 0.86], -1)
    rgb = rgb * (1 - wet[..., None] * np.array([0.0, 0.08, 0.12]))

    return norm(rgb)


def leaf_litter(size):
    r = np.random.default_rng(261)
    soil = 0.32 + (fbm(size, [16, 64, 192], 262) - 0.5) * 0.2
    pil = Image.new("RGB", (size * 3, size * 3), (0, 0, 0))
    mask = Image.new("L", (size * 3, size * 3), 0)
    d = ImageDraw.Draw(pil)
    dm = ImageDraw.Draw(mask)
    palette = [(0.55, 0.38, 0.18), (0.62, 0.48, 0.22), (0.42, 0.30, 0.16), (0.48, 0.50, 0.22), (0.70, 0.56, 0.28), (0.36, 0.26, 0.15)]
    count = 1700
    xs = r.uniform(0, size, count)
    ys = r.uniform(0, size, count)

    for x, y in zip(xs, ys):
        length = r.uniform(10, 30)
        width = length * r.uniform(0.3, 0.5)
        a = r.uniform(0, np.pi)
        c = palette[int(r.integers(0, len(palette)))]
        shade = r.uniform(0.75, 1.15)
        colour = tuple(int(np.clip(k * shade * 255, 0, 255)) for k in c)
        t = np.linspace(0, 2 * np.pi, 10)
        px = np.cos(t) * length / 2
        py = np.sin(t) * width / 2 * (1 - 0.3 * np.cos(t))
        rx = px * np.cos(a) - py * np.sin(a)
        ry = px * np.sin(a) + py * np.cos(a)

        for ox in (0, size, 2 * size):
            for oy in (0, size, 2 * size):
                poly = list(zip(rx + x + ox, ry + y + oy))
                d.polygon(poly, fill=colour)
                dm.polygon(poly, fill=255)
                d.line([(x + ox - rx[0] * 0.9, y + oy - ry[0] * 0.9), (x + ox + rx[0] * 0.9, y + oy + ry[0] * 0.9)], fill=tuple(int(k * 0.7) for k in colour), width=1)

    leaves = np.asarray(pil, np.float32)[size : 2 * size, size : 2 * size] / 255
    m = np.asarray(mask.filter(ImageFilter.GaussianBlur(0.6)), np.float32)[size : 2 * size, size : 2 * size] / 255
    base = np.stack([soil * 1.1, soil * 0.95, soil * 0.75], -1)
    rgb = base * (1 - m[..., None]) + leaves * m[..., None]
    rgb *= 1 + (fbm(size, [128, 384], 263)[..., None] - 0.5) * 0.25

    return norm(rgb)


def atlas(size):
    sheet = np.zeros((size, size, 4), np.float32)
    q = size // 4
    h = size // 2
    yy, xx = np.mgrid[0:q, 0:h].astype(np.float32)
    u = xx / h
    v = yy / q
    wob = fbm(size, [16, 48, 128], 301)[:q, :h] - 0.5
    lobes = 0.55 + 0.25 * np.sin(u * 2 * np.pi * 3 + wob * 4) + wob * 0.6
    ends = np.clip(np.minimum(u, 1 - u) * 6, 0, 1)
    sandy = np.clip((lobes - v) * 5, 0, 1) * ends
    ripple = 0.94 + 0.06 * np.sin((v * 9 + u * 3 + wob * 3) * np.pi)
    grain = 1 + (noise(size, 1, 302)[:q, :h] - 0.5) * 0.12
    sheet[:q, :h, :3] = np.array([0.84, 0.76, 0.63]) * (ripple * grain)[..., None]
    sheet[:q, :h, 3] = np.clip(sandy * (0.6 + 0.4 * (1 - v)), 0, 1) ** 0.8
    crust = np.clip((lobes + 0.05 - v) * 10, 0, 1) * ends
    snow_v = 0.95 + (fbm(size, [6, 24], 303)[:q, :h] - 0.5) * 0.1
    lip = np.exp(-(((lobes - v) / 0.05) ** 2))
    sheet[:q, h:, :3] = np.stack([snow_v * 0.95 - lip * 0.08, snow_v * 0.97 - lip * 0.05, snow_v * 1.0], -1)
    sheet[:q, h:, 3] = np.clip(crust, 0, 1)
    ry, rx = np.mgrid[0:q, 0:q].astype(np.float32) / q - 0.5
    blob = fbm(size, [8, 24, 64], 305)[q : 2 * q, :q] - 0.5
    radius = np.sqrt(rx**2 + ry**2) + blob * 0.28
    slush = np.clip((0.42 - radius) * 7, 0, 1)
    rim = np.exp(-(((0.38 - radius) / 0.03) ** 2))
    sheet[q : 2 * q, :q, :3] = np.stack([0.62 - rim * 0.2, 0.66 - rim * 0.2, 0.72 - rim * 0.18], -1) * (0.95 + blob[..., None] * 0.2)
    sheet[q : 2 * q, :q, 3] = slush * 0.75 + rim * 0.15
    pud = np.clip((0.4 - radius) * 10, 0, 1)
    sky = np.clip(0.5 - ry * 1.2, 0, 1)
    sheet[q : 2 * q, q : 2 * q, :3] = np.stack([0.20 + sky * 0.32, 0.24 + sky * 0.36, 0.28 + sky * 0.44], -1)
    sheet[q : 2 * q, q : 2 * q, 3] = pud * 0.85
    sy, sx = np.mgrid[0 : q // 2, 0:h].astype(np.float32)
    su = sx / h
    sv = sy / (q // 2)
    lanes = sum(np.exp(-(((sv - c) / w) ** 2)) for c, w in ((0.2, 0.05), (0.45, 0.08), (0.7, 0.04), (0.85, 0.06)))
    breakup = fbm(size, [6, 30, 90], 306)[: q // 2, :h]
    sheet[q : q + q // 2, h:, :3] = np.array([0.93, 0.94, 0.96])
    sheet[q : q + q // 2, h:, 3] = np.clip(lanes * (breakup - 0.25) * 1.6, 0, 1) * np.clip(np.minimum(su, 1 - su) * 5, 0, 1) * 0.8
    grit = (noise(size, 1, 307)[: q // 2, :h] > 0.9).astype(np.float32)
    gl = np.exp(-(((sv - 0.5) / 0.22) ** 2))
    sheet[q + q // 2 : 2 * q, h:, :3] = np.array([0.30, 0.26, 0.22])
    sheet[q + q // 2 : 2 * q, h:, 3] = np.clip(grit * gl * 1.2 + gl * 0.12 * fbm(size, [8], 308)[: q // 2, :h], 0, 1) * np.clip(np.minimum(su, 1 - su) * 5, 0, 1)
    leaf = leaf_litter(512)
    leaf = np.asarray(Image.fromarray((leaf * 255).astype(np.uint8)).resize((h, q)), np.float32) / 255
    cover = np.clip((fbm(size, [12, 40, 100], 309)[2 * q : 3 * q, :h] - 0.45) * 4, 0, 1)
    edge_fade = np.clip(np.minimum(u, 1 - u) * 5, 0, 1) * np.clip(np.minimum(v, 1 - v) * 5, 0, 1)
    sheet[2 * q : 3 * q, :h, :3] = leaf * 1.25
    sheet[2 * q : 3 * q, :h, 3] = cover * edge_fade
    mud_lobes = np.clip((0.5 + 0.25 * np.sin(u * 2 * np.pi * 4 + wob * 5) + wob * 0.7 - v) * 6, 0, 1) * ends
    splat = fbm(size, [4, 12, 40], 310)[2 * q : 3 * q, h:]
    sheet[2 * q : 3 * q, h:, :3] = np.array([0.62, 0.34, 0.20]) * (0.85 + splat[..., None] * 0.3)
    sheet[2 * q : 3 * q, h:, 3] = np.clip(mud_lobes * (0.55 + splat * 0.6), 0, 1)
    edges = voronoi_edges(512, 6, 311)
    edges = np.asarray(Image.fromarray(edges, mode="F").resize((h, q), Image.BILINEAR), np.float32)
    craze = np.clip(1 - edges / 1.3, 0, 1)
    fade = np.clip(0.48 - np.sqrt((u - 0.5) ** 2 + (v - 0.5) ** 2 * 0.25) + wob * 0.2, 0, 1) * 4
    sheet[3 * q :, :h, :3] = np.array([0.18, 0.16, 0.14])
    sheet[3 * q :, :h, 3] = np.clip(craze * np.clip(fade, 0, 1), 0, 1) * 0.85
    moss = fbm(size, [4, 16, 48], 312)[3 * q :, h:]
    blotch = np.clip((0.45 - np.sqrt((u - 0.5) ** 2 * 0.3 + (v - 0.5) ** 2) + (moss - 0.5) * 0.5) * 5, 0, 1)
    sheet[3 * q :, h:, :3] = np.stack([0.30 + moss * 0.1, 0.40 + moss * 0.14, 0.16 + moss * 0.05], -1)
    sheet[3 * q :, h:, 3] = blotch * 0.85

    return sheet


REGION = {
    "sand": (0.0, 0.0, 0.5, 0.25),
    "snow": (0.5, 0.0, 1.0, 0.25),
    "slush": (0.0, 0.25, 0.25, 0.5),
    "puddle": (0.25, 0.25, 0.5, 0.5),
    "salt": (0.5, 0.25, 1.0, 0.375),
    "grit": (0.5, 0.375, 1.0, 0.5),
    "leaves": (0.0, 0.5, 0.5, 0.75),
    "mud": (0.5, 0.5, 1.0, 0.75),
    "craze": (0.0, 0.75, 0.5, 1.0),
    "moss": (0.5, 0.75, 1.0, 1.0),
}


def main():
    layers = {
        "g1": track_normal,
        "g8": lambda n: track_grain(n, 261, (0.985, 0.995, 1.02), 0.85),
        "g9": lambda n: track_grain(n, 262, (1.03, 1.0, 0.95), 0.95),
        "g10": lambda n: track_grain(n, 263, (0.99, 1.0, 1.01), 0.8),
        "g11": snow,
        "g12": sand,
        "g13": laterite,
        "g14": leaf_litter,
    }
    only = sys.argv[1:]

    for name, make in layers.items():
        if only and name not in only:
            continue

        write(name, make(SIZE))
        print("wrote", name)

    if not only or "a7" in only:
        write("a7", atlas(SIZE))
        print("wrote a7")


if __name__ == "__main__":
    main()
