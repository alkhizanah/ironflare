import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SS = 4
BRUSH = 512
CELLS = {
    "sage_a": (0, 0, 256, 128),
    "sage_b": (256, 0, 256, 128),
    "sage_c": (0, 128, 256, 128),
    "straw": (256, 128, 256, 128),
    "crown_a": (0, 256, 256, 256),
    "crown_b": (256, 256, 256, 256),
}
SAGE = [(66, 66, 50), (92, 93, 72), (122, 121, 96), (150, 148, 120), (172, 169, 140)]
SAGE_WARM = [(70, 62, 46), (100, 91, 66), (130, 119, 88), (158, 146, 110), (180, 168, 132)]
STRAW = [(104, 86, 56), (142, 120, 80), (172, 150, 106), (196, 176, 132)]
CROWN = [(38, 42, 28), (58, 63, 42), (82, 86, 58), (108, 109, 74), (134, 132, 94)]
TWIG = (86, 72, 58)


def pick(palette, light, rng):
    k = np.clip(light * (len(palette) - 1) + rng.normal(0, 0.45), 0, len(palette) - 1)
    a = int(k)
    b = min(a + 1, len(palette) - 1)
    f = k - a
    j = rng.uniform(0.93, 1.07)

    return tuple(int(min(255, (palette[a][c] * (1 - f) + palette[b][c] * f) * j)) for c in range(3)) + (255,)


def dome(t, lumps):
    base = max(0.0, 1 - abs(t) ** 2.4) ** 0.6

    return base * (0.72 + sum(a * math.exp(-(((t - c) / w) ** 2)) for c, w, a in lumps))


def shrub(size, palette, seed, density=1.0):
    w, h = size[0] * SS, size[1] * SS
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    lumps = [(rng.uniform(-0.8, 0.8), rng.uniform(0.09, 0.22), rng.uniform(0.08, 0.3)) for _ in range(7)]
    ground = h - 3 * SS
    reach = h * 0.9

    for _ in range(26):
        x = w / 2 + rng.normal(0, 0.07) * w
        a = rng.uniform(-1.15, 1.15)
        n = rng.uniform(0.3, 0.6) * h
        draw.line([(x, ground), (x + math.sin(a) * n * 0.6, ground - math.cos(a) * n * 0.6), (x + math.sin(a) * n * 1.3, ground - math.cos(a) * n)], fill=TWIG + (255,), width=int(rng.uniform(1.2, 2.6) * SS))

    sprigs = []

    for _ in range(int(2100 * density)):
        t = rng.uniform(-0.96, 0.96)
        top = min(1.0, dome(t, lumps))
        u = rng.random() ** 0.62
        sprigs.append((u + rng.uniform(0, 0.12), t, top * u, top))

    sprigs.sort()

    for depth, t, y, top in sprigs:
        px = w / 2 + t * w * 0.48
        py = ground - y * reach
        rim = y / max(top, 0.01)
        shade = 0.12 + 0.62 * rim ** 1.6 + 0.2 * y + 0.10 * (0.5 - t)
        lean = t * 1.0 + rng.normal(0, 0.42)
        n = rng.uniform(5, 11) * SS
        dx, dy = math.sin(lean), -math.cos(lean)

        for s in range(4):
            q = s / 4
            cx, cy = px + dx * n * q, py + dy * n * q
            side = 1 if s % 2 else -1
            lx = dy * side * rng.uniform(1.4, 2.6) * SS + dx * 1.4 * SS
            ly = -dx * side * rng.uniform(1.4, 2.6) * SS + dy * 1.4 * SS
            r = rng.uniform(0.7, 1.25) * SS
            draw.polygon([(cx - dy * r * 0.6, cy + dx * r * 0.6), (cx + lx, cy + ly), (cx + dy * r * 0.6, cy - dx * r * 0.6)], fill=pick(palette, min(1, shade + 0.08 * q), rng))
            draw.ellipse([cx + lx * 0.7 - r, cy + ly * 0.7 - r, cx + lx * 0.7 + r, cy + ly * 0.7 + r], fill=pick(palette, min(1, shade + 0.1 * q), rng))

    return im


def straw(size, seed):
    w, h = size[0] * SS, size[1] * SS
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    ground = h - 2 * SS

    for k in range(620):
        depth = k / 620
        root = rng.choice([-0.27, -0.08, 0.13, 0.3]) + rng.normal(0, 0.045)
        lean = np.clip(rng.normal(root * 0.8, 0.3), -0.95, 0.95)
        n = rng.uniform(0.35, 0.92) * h * (1 - 0.35 * abs(root))
        x = w / 2 + root * w
        points = []

        for s in range(6):
            q = s / 5
            points.append((x + math.sin(lean * (0.5 + 0.8 * q)) * n * q, ground - math.cos(lean * (0.5 + 0.8 * q)) * n * q))

        for s in range(5):
            draw.line(points[s : s + 2], fill=pick(STRAW, 0.1 + 0.45 * s / 5 + 0.45 * depth, rng), width=max(1, int((2.0 - 0.22 * s) * SS * 0.62)))

    return im


def crown(size, seed):
    w, h = size[0] * SS, size[1] * SS
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    puffs = []

    for _ in range(15):
        a = rng.uniform(0, math.tau)
        r = math.sqrt(rng.random()) * 0.30
        puffs.append((0.5 + math.cos(a) * r * 1.12, 0.5 + math.sin(a) * r * 0.92, rng.uniform(0.09, 0.17)))

    for x, y, r in puffs:
        for _ in range(3):
            a = rng.uniform(0, math.tau)
            draw.line([(w / 2, h * 0.62), ((x + math.cos(a) * r * 0.6) * w, (y + math.sin(a) * r * 0.6) * h)], fill=(64, 52, 40, 255), width=int(rng.uniform(1.2, 2.6) * SS))

    puffs.sort(key=lambda p: -p[1])

    for x, y, r in puffs:
        for _ in range(620):
            a = rng.uniform(0, math.tau)
            d = math.sqrt(rng.random())
            px = (x + math.cos(a) * d * r * 1.15) * w
            py = (y + math.sin(a) * d * r * 0.85) * h
            lit = 0.46 - 0.40 * math.sin(a) * d - 0.12 * math.cos(a) * d + 0.32 * (0.5 - y)
            size_leaf = rng.uniform(1.5, 3.1) * SS
            b = rng.uniform(0, math.pi)
            c, s = math.cos(b) * size_leaf, math.sin(b) * size_leaf
            draw.polygon([(px - c, py - s), (px + s * 0.42, py - c * 0.42), (px + c, py + s), (px - s * 0.42, py + c * 0.42)], fill=pick(CROWN, min(1, max(0, lit)), rng))

    return im


def spread(rgba):
    a = rgba[..., 3:4].astype(np.float32) / 255
    rgb = rgba[..., :3].astype(np.float32)
    colour, weight = rgb * a, a.copy()
    out = rgb.copy()
    known = a[..., 0] > 0.02

    for _ in range(9):
        for axis in (0, 1):
            colour = colour + np.roll(colour, 1, axis) + np.roll(colour, -1, axis)
            weight = weight + np.roll(weight, 1, axis) + np.roll(weight, -1, axis)

        fill = (~known) & (weight[..., 0] > 1e-4)
        out[fill] = (colour / np.maximum(weight, 1e-6))[fill]
        known |= fill
        peak = max(1.0, float(weight.max()))
        colour, weight = colour / peak, weight / peak

    done = rgba.copy()
    done[..., :3] = np.clip(out, 0, 255)

    return done


def brush_atlas():
    jobs = {
        "sage_a": lambda s: shrub(s, SAGE, 3),
        "sage_b": lambda s: shrub(s, SAGE_WARM, 8),
        "sage_c": lambda s: shrub(s, SAGE, 21, 0.62),
        "straw": lambda s: straw(s, 5),
        "crown_a": lambda s: crown(s, 12),
        "crown_b": lambda s: crown(s, 31),
    }
    sheet = np.zeros((BRUSH, BRUSH, 4), np.uint8)

    for name, job in jobs.items():
        x, y, w, h = CELLS[name]
        big = np.asarray(job((w, h))).astype(np.float32)
        a = big[..., 3:4] / 255
        pre = np.concatenate([big[..., :3] * a, a], -1).reshape(h, SS, w, SS, 4).mean((1, 3))
        rgb = pre[..., :3] / np.maximum(pre[..., 3:4], 1e-6)
        alpha = np.clip((pre[..., 3:4] - 0.5) * 1.7 + 0.55, 0, 1) * 255
        sheet[y : y + h, x : x + w] = np.clip(np.concatenate([rgb, alpha], -1), 0, 255).astype(np.uint8)

    return Image.fromarray(spread(sheet), "RGBA")


def lattice(shape, cells, seed, wrap=True):
    rng = np.random.default_rng(seed)
    h, w = shape
    cy, cx = cells
    g = rng.random((cy + 1, cx + 1))

    if wrap:
        g[:, -1] = g[:, 0]

    y = np.linspace(0, cy, h, endpoint=False)
    x = np.linspace(0, cx, w, endpoint=False)
    iy, ix = y.astype(int), x.astype(int)
    fy, fx = y - iy, x - ix
    fy, fx = (fy * fy * (3 - 2 * fy))[:, None], (fx * fx * (3 - 2 * fx))[None]
    top = g[iy][:, ix] * (1 - fx) + g[iy][:, ix + 1] * fx
    low = g[iy + 1][:, ix] * (1 - fx) + g[iy + 1][:, ix + 1] * fx

    return top * (1 - fy) + low * fy


def octaves(shape, cells, seed, count=4):
    total, amp, norm = 0, 1.0, 0.0

    for k in range(count):
        total = total + amp * lattice(shape, (cells[0] * 2**k, cells[1] * 2**k), seed + k * 13)
        norm += amp
        amp *= 0.52

    return total / norm


def tiled(photo, width, repeat, height, shift=0):
    row = Image.new("RGB", (512 * repeat, 512))

    for k in range(repeat):
        row.paste(photo, (k * 512, 0))

    row = row.resize((width, height), Image.LANCZOS)

    return np.roll(np.asarray(row, np.float32), shift, 1)


def cliff(size=(1024, 512)):
    """cliff_side and sandstone_cracks are CC0 scans from Poly Haven."""
    w, h = size
    shape = (h, w)
    sheet = Image.open(HERE / "rock_photo.jpg").convert("RGB")
    bed, crust = sheet.crop((0, 0, 512, 512)), sheet.crop((512, 0, 1024, 512))
    v = np.linspace(1, 0, h)[:, None] * np.ones((1, w))
    warp = octaves(shape, (2, 6), 40) - 0.5
    beds = v + warp * 0.05
    wall = np.concatenate([tiled(bed, w, 3, 230, 190), tiled(bed, w, 3, h - 230)])
    grain = wall.mean(-1, keepdims=True)
    wall = wall / wall.mean((0, 1)) * 0.45 + grain / grain.mean() * 0.55
    floor = tiled(crust, w, 8, h).mean(-1, keepdims=True) / 160
    edges = np.array([0.0, 0.36, 0.45, 0.50, 0.60, 0.64, 0.75, 0.79, 0.88, 0.92, 1.0])
    value = np.array([0.80, 0.78, 0.94, 0.72, 1.06, 0.78, 1.10, 0.86, 1.0, 0.84, 0.94])
    band = np.interp(beds, edges, value)[..., None]
    warm = np.clip(np.interp(beds, edges, [0.4, 0.9, 0.3, 1, 0.1, 0.9, 0.1, 0.8, 0.3, 0.9, 0.5]), 0, 1)[..., None]
    flute = octaves(shape, (1, 14), 91, 4)
    relief = np.roll(flute, -5, 1) - np.roll(flute, 5, 1)
    shade = np.clip(1 + relief * 2.7 - np.clip(0.47 - flute, 0, 1) * 1.5, 0.42, 1.28)[..., None]
    pale, rust = np.array([176, 154, 132.0]), np.array([164, 121, 94.0])
    stone = (pale + (rust - pale) * warm) * wall * band * shade
    gully = octaves(shape, (1, 24), 131, 4)
    fan = np.clip(1 + (np.roll(gully, -4, 1) - np.roll(gully, 4, 1)) * 2.4, 0.6, 1.3)[..., None]
    dust = np.array([172, 147, 118.0]) * floor * fan * 0.94
    slope = np.clip((0.40 + (gully - 0.5) * 0.34 - v) / 0.07, 0, 1)[..., None]
    rgb = stone * (1 - slope) + dust * slope
    scrub = np.clip((octaves(shape, (70, 190), 303, 2) - 0.66) / 0.05, 0, 1)[..., None] * slope
    rgb = rgb * (1 - scrub * 0.7) + np.array([86, 84, 62]) * scrub * 0.7

    return Image.fromarray(np.uint8(np.clip(rgb, 0, 255)), "RGB")


if __name__ == "__main__":
    import sys

    brush_atlas().save(sys.argv[1] + "/brush.png")
    cliff().save(sys.argv[1] + "/cliff.png")
