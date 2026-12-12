import io
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fr_glb import write_glb
from fr_strata import write_etc

SIZE = 512
SS = 4

CELLS = {
    "creosote_a": (0, 0, 256, 128),
    "creosote_b": (0, 128, 256, 128),
    "rabbit_a": (256, 0, 256, 128),
    "rabbit_b": (256, 128, 256, 128),
    "grass_a": (0, 256, 256, 128),
    "grass_b": (256, 256, 256, 128),
    "creosote_top": (0, 384, 128, 128),
    "rabbit_top": (128, 384, 128, 128),
}

CREOSOTE = dict(leaf=[(78, 80, 46), (98, 100, 58), (122, 120, 72), (146, 142, 90)], stem=(74, 56, 40), flower=None)
RABBIT = dict(leaf=[(96, 104, 72), (118, 126, 90), (140, 146, 106), (160, 164, 122)], stem=(96, 82, 62), flower=[(196, 168, 74), (214, 186, 92), (176, 148, 64)])
STRAW = [(150, 116, 62), (182, 146, 80), (204, 170, 100), (224, 196, 132), (196, 158, 88)]


def jitter(rng, colour, amount):
    return tuple(int(min(255, max(0, c * (1 + rng.uniform(-amount, amount))))) for c in colour)


def envelope(t, lumps):
    base = max(0.0, 1 - abs(t) ** 2.6) ** 0.45 * (0.82 + 0.18 * math.cos(t * 1.3))
    bump = sum(a * math.exp(-((t - c) / w) ** 2) for c, w, a in lumps)

    return min(1.0, base * (0.88 + bump))


def bush(draw, box, rng, palette, side=True):
    x0, y0, w, h = (v * SS for v in box)
    lumps = [(rng.uniform(-0.85, 0.85), rng.uniform(0.1, 0.28), rng.uniform(0.04, 0.2)) for _ in range(6)]
    ground = y0 + h - 2 * SS
    stems = []

    if side:
        outline = []

        for i in range(65):
            t = (-1 + 2 * i / 64) * 0.95
            outline.append((x0 + w / 2 + t * w / 2 * 0.86, ground - envelope(t, lumps) * 0.86 * (h - 4 * SS)))

        for i in range(64, -1, -1):
            t = (-1 + 2 * i / 64) * 0.95
            outline.append((x0 + w / 2 + t * w / 2 * 0.86, ground - min(0.12 + 0.18 * abs(t) ** 2, envelope(t, lumps) * 0.86) * (h - 4 * SS)))

        draw.polygon(outline, fill=tuple(int(c * 0.72) for c in palette["leaf"][0]) + (255,))

        for k in range(16):
            sx = x0 + w / 2 + rng.uniform(-0.06, 0.06) * w
            angle = rng.uniform(-0.95, 0.95)
            length = rng.uniform(0.25, 0.45) * h
            ex = sx + math.sin(angle) * length * 1.5
            ey = ground - math.cos(angle) * length
            draw.line([(sx, ground), ((sx + ex) / 2 + rng.uniform(-4, 4) * SS, (ground + ey) / 2), (ex, ey)], fill=palette["stem"] + (255,), width=int(rng.uniform(1.4, 2.6) * SS), joint="curve")

    count = 7000 if side else 4200
    shades = palette["leaf"]

    for k in range(count):
        if side:
            t = rng.uniform(-0.93, 0.93)
            top = envelope(t, lumps)
            floor = min(0.06 + 0.2 * abs(t) ** 2, top)
            u = rng.random() ** 0.7
            height = floor + (top - floor) * u

            if height < floor or top < floor:
                continue

            edge = top - height
            px = x0 + w / 2 + t * w / 2 * 0.96
            py = ground - height * (h - 4 * SS)
            light = min(1.0, max(0.0, height / max(top, 0.01) * 0.75 + 0.25 * (1 - abs(t))))
        else:
            r = math.sqrt(rng.random()) * 0.97
            a = rng.uniform(0, 2 * math.pi)
            wob = 1 + 0.08 * math.sin(a * 5 + rng.uniform(0, 0.5))

            if r > wob * 0.97:
                continue

            px = x0 + w / 2 + math.cos(a) * r * w / 2
            py = y0 + h / 2 + math.sin(a) * r * h / 2
            edge = 1 - r
            light = 0.55 + 0.45 * (1 - r) + 0.15 * math.cos(a + 2.2)

        if edge < 0.06 and rng.random() < 0.45:
            continue

        pick = min(len(shades) - 1, max(0, int(light * len(shades) + rng.uniform(-0.9, 0.9))))
        colour = jitter(rng, shades[pick], 0.08)
        size = rng.uniform(2.6, 5.2) * SS * 0.5
        ang = rng.uniform(0, math.pi)
        dx, dy = math.cos(ang) * size, math.sin(ang) * size * 0.55
        draw.polygon([(px - dx, py - dy), (px - dy * 0.6, py + dx * 0.6), (px + dx, py + dy), (px + dy * 0.6, py - dx * 0.6)], fill=colour + (255,))

    if palette["flower"]:
        for k in range(700 if side else 500):
            if side:
                t = rng.uniform(-0.85, 0.85)
                top = envelope(t, lumps)
                height = top - rng.random() ** 2 * 0.16
                px = x0 + w / 2 + t * w / 2 * 0.94
                py = ground - height * (h - 4 * SS)
            else:
                r = math.sqrt(rng.random()) * 0.85
                a = rng.uniform(0, 2 * math.pi)
                px = x0 + w / 2 + math.cos(a) * r * w / 2
                py = y0 + h / 2 + math.sin(a) * r * h / 2

            if rng.random() < 0.35:
                continue

            colour = jitter(rng, palette["flower"][rng.integers(0, len(palette["flower"]))], 0.06)
            s = rng.uniform(1.6, 3.0) * SS * 0.5
            draw.ellipse([px - s, py - s * 0.8, px + s, py + s * 0.8], fill=colour + (255,))


def grass(draw, box, rng):
    x0, y0, w, h = (v * SS for v in box)
    ground = y0 + h - 1 * SS
    blades = []

    for k in range(240):
        root = rng.normal(0, 0.07) * w
        lean = float(np.clip(root / (0.07 * w) * 0.3 + rng.normal(0, 0.18), -0.75, 0.75))
        length = rng.uniform(0.5, 0.97) * (h - 6 * SS) * (1 - 0.3 * abs(lean))
        reach = abs(math.sin(lean * 1.9)) * length * 1.25 + abs(root)
        length *= min(1.0, (w / 2 - 4 * SS) / max(reach, 1e-6))
        blades.append((root, lean, length, rng.random()))

    blades.sort(key=lambda b: b[3])

    for root, lean, length, depth in blades:
        sx = x0 + w / 2 + root
        pts = []

        for i in range(9):
            s = i / 8
            bend = lean * s + lean * 0.9 * s * s
            pts.append((sx + math.sin(bend) * length * s * 1.25, ground - math.cos(bend * 0.8) * length * s))

        shade = STRAW[min(len(STRAW) - 1, int(depth * len(STRAW)))]
        base_col = tuple(int(c * 0.62) for c in shade)
        width = rng.uniform(3.0, 4.4) * SS * 0.5

        for i in range(8):
            f = i / 8
            col = tuple(int(base_col[c] + (shade[c] - base_col[c]) * min(1.0, f * 1.6)) for c in range(3))
            wd = max(SS * 0.9, width * (1 - 0.45 * f))
            draw.line([pts[i], pts[i + 1]], fill=col + (255,), width=int(wd), joint="curve")

        tip = pts[-1]
        r = max(SS * 0.6, width * 0.45)
        draw.ellipse([tip[0] - r, tip[1] - r, tip[0] + r, tip[1] + r], fill=shade + (255,))

        if rng.random() < 0.55:
            for f in (-1, 1):
                ang = math.atan2(pts[-1][0] - pts[-2][0], pts[-2][1] - pts[-1][1]) + f * rng.uniform(0.25, 0.5)
                ln = rng.uniform(3, 6) * SS
                ex, ey = tip[0] + math.sin(ang) * ln, tip[1] - math.cos(ang) * ln
                draw.line([tip, (ex, ey)], fill=jitter(rng, shade, 0.05) + (255,), width=int(max(SS * 0.8, width * 0.45)))
                draw.ellipse([ex - r * 0.8, ey - r * 0.8, ex + r * 0.8, ey + r * 0.8], fill=shade + (255,))


def blur(a, r):
    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
        hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
        lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
        a = (hi - lo) / (2 * r + 1)

    return a


def bleed(rgba):
    a = rgba[..., 3:4] / 255.0
    rgb = rgba[..., :3].astype(np.float32)
    acc = rgb * a
    wsum = a.copy()
    out = rgb.copy()
    im_acc = acc
    im_w = wsum

    for radius in (2, 4, 8, 16, 32):
        blur_acc = blur(im_acc, radius)
        blur_w = blur(im_w, radius)
        fill = (blur_w > 1e-4) & (wsum < 1e-4)
        out = np.where(fill, blur_acc / np.maximum(blur_w, 1e-6), out)
        wsum = np.where(fill, 1.0, wsum)

    rgba = rgba.copy()
    rgba[..., :3] = np.clip(out, 0, 255).astype(np.uint8)

    return rgba


def paint():
    big = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    rng = np.random.default_rng(5)
    jobs = [
        ("creosote_a", lambda d, b: bush(d, b, rng, CREOSOTE)),
        ("creosote_b", lambda d, b: bush(d, b, rng, CREOSOTE)),
        ("rabbit_a", lambda d, b: bush(d, b, rng, RABBIT)),
        ("rabbit_b", lambda d, b: bush(d, b, rng, RABBIT)),
        ("creosote_top", lambda d, b: bush(d, b, rng, CREOSOTE, side=False)),
        ("rabbit_top", lambda d, b: bush(d, b, rng, RABBIT, side=False)),
        ("grass_a", lambda d, b: grass(d, b, rng)),
        ("grass_b", lambda d, b: grass(d, b, rng)),
    ]

    for cell, job in jobs:
        x0, y0, w, h = CELLS[cell]
        tile = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        job(ImageDraw.Draw(tile), (0, 0, w, h))
        big.alpha_composite(tile, (x0 * SS, y0 * SS))
    arr = np.asarray(big).astype(np.float32)
    a = arr[..., 3:4] / 255
    pre = np.concatenate([arr[..., :3] * a, arr[..., 3:4]], -1)
    small = pre.reshape(SIZE, SS, SIZE, SS, 4).mean((1, 3))
    alpha = small[..., 3:4]
    rgb = small[..., :3] / np.maximum(alpha / 255, 1e-6)
    alpha = np.clip((alpha - 128) * 1.6 + 128, 0, 255)
    out = np.concatenate([rgb, alpha], -1)

    return bleed(np.clip(out, 0, 255).astype(np.uint8))


def uv(cell, s, t):
    x0, y0, w, h = CELLS[cell]

    return ((x0 + 1 + s * (w - 2)) / SIZE, (y0 + 1 + t * (h - 2)) / SIZE)


class Cards:
    def __init__(self):
        self.pos = []
        self.nrm = []
        self.col = []
        self.uvs = []
        self.idx = []

    def grid(self, points, normals, colours, uvs, cols, rows):
        base = len(self.pos)
        self.pos += points
        self.nrm += normals
        self.col += colours
        self.uvs += uvs

        for r in range(rows):
            for c in range(cols):
                a = base + r * (cols + 1) + c
                b = a + 1
                d = a + cols + 1
                e = d + 1
                self.idx += [a, b, e, a, e, d]

    def write(self, path, image=None):
        write_glb(path, self.pos, self.nrm, self.col, self.uvs, self.idx, image, "image/png", True)


def normalised(v):
    n = math.sqrt(sum(c * c for c in v))

    return tuple(c / n for c in v) if n > 1e-9 else (0.0, 0.0, 1.0)


def vertical(cards, angle, half_bottom, half_top, height, cell, centre_h, up, shade, cols=2, rows=2, shift=0.0):
    ax, ay = math.cos(angle), math.sin(angle)
    facing = (-ay, ax, 0.0)

    for sign in (1, -1):
        pts = []
        nrm = []
        col = []
        uvs = []

        for r in range(rows + 1):
            t = r / rows
            z = -0.03 + (height + 0.03) * (1 - t)
            half = half_bottom + (half_top - half_bottom) * (1 - t)

            for c in range(cols + 1):
                s = c / cols
                along = (s * 2 - 1) * half
                off = 0.006 * sign + shift
                p = (ax * along + facing[0] * off, ay * along + facing[1] * off, z)
                radial = normalised((p[0], p[1], z - centre_h))
                n = normalised(tuple(radial[i] + 0.55 * facing[i] * sign + (up if i == 2 else 0.0) for i in range(3)))
                pts.append(p)
                nrm.append(n)
                col.append(tuple(shade(1 - t) for _ in range(3)))
                uvs.append(uv(cell, c / cols, t))

        if sign < 0:
            pts = [pts[r * (cols + 1) + (cols - c)] for r in range(rows + 1) for c in range(cols + 1)]
            nrm = [nrm[r * (cols + 1) + (cols - c)] for r in range(rows + 1) for c in range(cols + 1)]
            col = [col[r * (cols + 1) + (cols - c)] for r in range(rows + 1) for c in range(cols + 1)]
            uvs = [uvs[r * (cols + 1) + (cols - c)] for r in range(rows + 1) for c in range(cols + 1)]

        cards.grid(pts, nrm, col, uvs, cols, rows)


def crown(cards, rx, ry, z, dome, cell, angle):
    pts = []
    nrm = []
    col = []
    uvs = []
    ca, sa = math.cos(angle), math.sin(angle)

    for r in range(3):
        for c in range(3):
            s, t = c / 2, r / 2
            lx, ly = (s * 2 - 1) * rx, (1 - t * 2) * ry
            h = z + dome * (1 - abs(s * 2 - 1)) * (1 - abs(t * 2 - 1))
            pts.append((lx * ca - ly * sa, lx * sa + ly * ca, h))
            nrm.append(normalised((lx * ca - ly * sa, lx * sa + ly * ca, 2.2)))
            col.append((1.0, 1.0, 1.0))
            uvs.append(uv(cell, s, t))

    cards.grid(pts, nrm, col, uvs, 2, 2)


def shrub(kind, width, height, seed):
    cards = Cards()
    rng = np.random.default_rng(seed)
    start = rng.uniform(0, math.pi)
    shade = lambda f: 0.58 + 0.42 * f ** 0.7

    for k in range(5):
        angle = start + k * math.pi / 5 + rng.uniform(-0.1, 0.1)
        half = width / 2 * (0.78 + 0.22 * rng.random())
        shift = width * rng.uniform(0.06, 0.16) * (1 if k % 2 else -1)
        vertical(cards, angle, half, half, height * (0.88 + 0.14 * rng.random()), f"{kind}_{'ab'[k % 2]}", height * 0.2, 0.45, shade, shift=shift)

    crown(cards, width * 0.38, width * 0.36, height * 0.6, height * 0.14, f"{kind}_top", start)

    return cards


def drygrass(seed):
    cards = Cards()
    rng = np.random.default_rng(seed)
    start = rng.uniform(0, math.pi)
    shade = lambda f: 0.66 + 0.34 * f ** 0.6

    for k in range(3):
        angle = start + k * math.pi / 3 + rng.uniform(-0.15, 0.15)
        vertical(cards, angle, 0.2, 0.42, 0.5 * (0.9 + 0.2 * rng.random()), f"grass_{'ab'[k % 2]}", 0.0, 1.4, shade, cols=1, rows=2)

    return cards


MODELS = {
    "shrub_0": lambda: shrub("creosote", 1.35, 1.0, 11),
    "shrub_1": lambda: shrub("rabbit", 1.2, 0.85, 12),
    "drygrass": lambda: drygrass(13),
}


def main():
    out = sys.argv[1]
    tex = sys.argv[2]
    test = sys.argv[3] if len(sys.argv) > 3 else None
    os.makedirs(out, exist_ok=True)
    os.makedirs(tex, exist_ok=True)
    atlas = Image.fromarray(paint(), "RGBA")
    atlas.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(os.path.join(tex, "frontier_brush.png"), optimize=True)
    write_etc(os.path.join(tex, "frontier_brush.etc"), atlas, alpha=True)
    buf = io.BytesIO()
    atlas.save(buf, "PNG", optimize=True)

    for name, make in MODELS.items():
        cards = make()
        cards.write(os.path.join(out, name + ".glb"))

        if test:
            os.makedirs(test, exist_ok=True)
            cards.write(os.path.join(test, name + ".glb"), buf.getvalue())

        print("BUILT", name, len(cards.idx) // 3)


if __name__ == "__main__":
    main()
