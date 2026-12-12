import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "near"))
sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 2
SIZE = 1024
R = np.random.default_rng(83)

FROND = (0, 0, 1024, 256)
VINE = (0, 256, 256, 768)
WATER = (256, 256, 512, 768)
BANANA = (512, 256, 1024, 768)
FLOWERS = (0, 768, 512, 1024)
CROWN = (512, 768, 1024, 1024)


def lerp(a, b, t):
    return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(len(a)))


def shade(c, f):
    return tuple(int(np.clip(v * f, 0, 255)) for v in c[:3]) + ((c[3],) if len(c) > 3 else (255,))


def leaf(draw, root, angle, length, width, colour, vein=True, droop=0.0, ribs=0, curl=0.0, edge=None):
    steps = 14
    left, right, spine = [], [], []

    for k in range(steps + 1):
        t = k / steps
        a = angle + droop * t * t
        if k == 0:
            p = np.array(root, float)
        else:
            p = spine[-1] + np.array([math.cos(a), math.sin(a)]) * length / steps
        spine.append(p)
        w = width * math.sin(math.pi * min(t * 1.15, 1.0)) ** 0.8 * (1 - 0.15 * t)
        nx, ny = -math.sin(a), math.cos(a)
        left.append(tuple(p + np.array([nx, ny]) * w * (1 + curl)))
        right.append(tuple(p - np.array([nx, ny]) * w * (1 - curl)))

    dark = shade(colour, 0.72)
    draw.polygon(left + right[::-1], fill=dark)
    draw.polygon(left + [tuple(s) for s in spine[::-1]], fill=colour)

    if edge is not None:
        draw.line(left, fill=edge, width=max(1, int(width * 0.08)))

    if vein:
        draw.line([tuple(s) for s in spine], fill=shade(colour, 1.35), width=max(2, int(width * 0.09)))

    for r in range(ribs):
        t = (r + 1) / (ribs + 1)
        k = int(t * steps)
        s = spine[k]
        for side, pts in ((1, left), (-1, right)):
            tip = np.array(pts[min(k + 2, steps)])
            draw.line([tuple(s), tuple(s + (tip - s) * 0.92)], fill=shade(colour, 0.82 if side > 0 else 0.6), width=max(1, int(width * 0.04)))

    return spine


def green(base=None, spread=0.18):
    base = base or (62, 104, 36)
    f = R.uniform(1 - spread, 1 + spread)
    hue = R.uniform(-12, 12)

    return (int(np.clip(base[0] * f + hue, 0, 255)), int(np.clip(base[1] * f, 0, 255)), int(np.clip(base[2] * f - hue * 0.4, 0, 255)), 255)


def canvas(box):
    w, h = (box[2] - box[0]) * SS, (box[3] - box[1]) * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    return im, ImageDraw.Draw(im), w, h


def frond():
    im, d, w, h = canvas(FROND)
    y0 = h * 0.30
    spine = []

    for k in range(61):
        t = k / 60
        spine.append((w * 0.02 + t * w * 0.96, y0 + (t**1.6) * h * 0.38))

    for k in range(4, 58):
        t = k / 60
        sx, sy = spine[k]
        ln = h * (0.5 * math.sin(math.pi * min(t * 1.05 + 0.08, 1.0)) ** 0.7 + 0.05)
        for side in (-1, 1):
            a = math.atan2(side * 1.0, 0.55) + side * R.uniform(-0.08, 0.08) + 0.25 * t
            col = green((70, 116, 38) if side < 0 else (52, 92, 30), 0.14)
            leaf(d, (sx, sy), a, ln, ln * 0.085, col, vein=True, droop=side * 0.25 + 0.35)

    d.line(spine, fill=(118, 112, 62, 255), width=int(h * 0.028))
    d.line(spine, fill=(150, 146, 84, 255), width=int(h * 0.012))

    return im


def vine():
    im, d, w, h = canvas(VINE)

    for s in range(7):
        x = w * (0.08 + 0.84 * (s + 0.5) / 7) + R.uniform(-w * 0.02, w * 0.02)
        top = R.uniform(0, h * 0.08)
        bottom = R.uniform(h * 0.55, h * 0.99)
        sway = R.uniform(-1, 1) * w * 0.02
        pts = []

        for k in range(41):
            t = k / 40
            y = top + (bottom - top) * t
            pts.append((x + math.sin(t * 6 + s) * w * 0.006 + sway * t * t, y))

        d.line(pts, fill=(66, 70, 36, 255), width=int(w * 0.012) + 1)
        count = int((bottom - top) / (h * 0.022))

        for k in range(count):
            t = k / max(count - 1, 1)
            px, py = pts[int(t * 40)]
            side = 1 if k % 2 else -1
            size = w * R.uniform(0.036, 0.06) * (1.1 - 0.4 * t)
            a = math.pi / 2 + side * R.uniform(0.6, 1.2)
            leaf(d, (px, py), a, size * 2.2, size * 0.75, green((58, 106, 34), 0.25), vein=False, droop=side * -0.4)

    return im


def water():
    from textures import fbm

    w, h = (WATER[2] - WATER[0]) * SS, (WATER[3] - WATER[1]) * SS
    yy = np.linspace(0, 1, h)[:, None]
    xx = np.linspace(0, 1, w)[None, :]
    n = fbm(max(w, h), [6, 18, 60], 71)[:h, :w]
    streak = fbm(max(w, h), [60, 160, 400], 72)[:h, :w]
    cols = streak[h // 2 : h // 2 + 8].mean(0)
    cols2 = streak[: 8].mean(0)
    wave = 0.5 + 0.5 * np.sin(yy * 9 + xx * 40)
    stretch = np.clip(0.5 + (cols[None, :] - 0.5) * 2.2 + (cols2[None, :] - 0.5) * 1.2 * wave, 0, 1)
    white = np.clip(0.55 + 0.9 * (stretch - 0.5) + 0.25 * (n - 0.5) + 0.25 * yy, 0, 1)
    rgb = np.stack([0.55 + 0.42 * white, 0.70 + 0.28 * white, 0.72 + 0.26 * white], -1)
    edge = np.clip(np.minimum(xx, 1 - xx) * 9 - 0.25 + (n - 0.5) * 1.6, 0, 1)
    foam = np.clip((yy - 0.86) * 8, 0, 1)
    alpha = np.clip(edge * (0.75 + 0.5 * stretch) + foam * (n > 0.45), 0, 1)
    arr = np.concatenate([rgb * 255, alpha[..., None] * 255], -1)

    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def banana():
    im, d, w, h = canvas(BANANA)
    base = (w * 0.5, h * 0.99)
    order = sorted(range(9), key=lambda k: abs(k - 4), reverse=True)

    for k in order:
        t = k / 8
        a = -math.pi / 2 + (t - 0.5) * 2.2 + R.uniform(-0.1, 0.1)
        stalk = h * R.uniform(0.22, 0.36)
        tip = (base[0] + math.cos(a) * stalk * 0.6, base[1] + math.sin(a) * stalk)
        d.line([base, tip], fill=(96, 118, 52, 255), width=int(w * 0.016))
        ln = h * R.uniform(0.5, 0.64) * (0.85 if abs(t - 0.5) > 0.3 else 1.0)
        col = green((66, 120, 38), 0.16)
        leaf(d, tip, a * 0.85 - math.pi * 0.07, ln, ln * 0.22, col, droop=(0.9 if t > 0.5 else -0.9) * R.uniform(0.3, 0.6), ribs=9, edge=shade(col, 0.55))

    for k in range(5):
        a = -math.pi / 2 + R.uniform(-0.7, 0.7)
        ln = h * R.uniform(0.2, 0.3)
        leaf(d, (base[0] + R.uniform(-w * 0.1, w * 0.1), base[1]), a, ln, ln * 0.35, green((48, 96, 32), 0.2), ribs=5)

    return im


def flowers():
    im, d, w, h = canvas(FLOWERS)

    for k in range(16):
        x = R.uniform(w * 0.08, w * 0.92)
        a = -math.pi / 2 + R.uniform(-0.6, 0.6)
        ln = h * R.uniform(0.45, 0.8)
        leaf(d, (x, h), a, ln, ln * 0.16, green((56, 104, 34), 0.2), droop=R.choice([-0.5, 0.5]), ribs=4)

    for k in range(9):
        x = R.uniform(w * 0.12, w * 0.88)
        top = h * R.uniform(0.18, 0.45)
        d.line([(x, h), (x + R.uniform(-8, 8) * SS, top)], fill=(70, 100, 40, 255), width=4 * SS)
        kind = k % 3

        if kind == 0:
            side = R.choice([-1, 1])
            d.polygon([(x, top), (x + side * w * 0.12, top - h * 0.03), (x + side * w * 0.02, top + h * 0.03)], fill=(48, 84, 70, 255))
            for p in range(4):
                tip = (x + side * w * (0.03 + 0.025 * p), top - h * (0.12 + 0.03 * p))
                d.polygon([(x + side * w * 0.02 * p, top - h * 0.01), tip, (x + side * w * (0.04 + 0.02 * p), top - h * 0.02)], fill=(250, 130 + 18 * p, 20, 255))
            d.polygon([(x + side * w * 0.02, top - h * 0.01), (x + side * w * 0.09, top - h * 0.09), (x + side * w * 0.06, top)], fill=(70, 60, 200, 255))
        elif kind == 1:
            for p in range(6):
                y = top + p * h * 0.045
                side = 1 if p % 2 else -1
                d.polygon([(x, y), (x + side * w * 0.07, y - h * 0.035), (x + side * w * 0.015, y + h * 0.02)], fill=(222, 38 + p * 6, 30, 255))
                d.line([(x + side * w * 0.07, y - h * 0.035), (x + side * w * 0.05, y - h * 0.03)], fill=(250, 210, 40, 255), width=3 * SS)
        else:
            r = w * 0.045
            col = [(232, 70, 120, 255), (250, 200, 50, 255), (240, 110, 40, 255)][int(R.integers(0, 3))]
            for p in range(5):
                a = p * 2 * math.pi / 5
                cx, cy = x + math.cos(a) * r * 0.7, top + math.sin(a) * r * 0.7
                d.ellipse([cx - r * 0.65, cy - r * 0.65, cx + r * 0.65, cy + r * 0.65], fill=col)
            d.ellipse([x - r * 0.25, top - r * 0.25, x + r * 0.25, top + r * 0.25], fill=(250, 236, 120, 255))

    return im


def crown():
    im, d, w, h = canvas(CROWN)
    blobs = [(R.uniform(w * 0.08, w * 0.92), R.uniform(h * 0.18, h * 0.82), R.uniform(h * 0.2, h * 0.38)) for _ in range(34)]

    for cx, cy, rr in sorted(blobs, key=lambda b: b[1]):
        for k in range(34):
            a = R.uniform(0, 2 * math.pi)
            dist = rr * math.sqrt(R.random())
            px, py = cx + math.cos(a) * dist, cy + math.sin(a) * dist * 0.7
            ln = rr * R.uniform(0.35, 0.6)
            lift = 1.0 + 0.35 * (1 - py / h)
            leaf(d, (px, py), R.uniform(0, 2 * math.pi), ln, ln * 0.32, shade(green((56, 98, 32), 0.22), lift), vein=k % 3 == 0)

    return im


def paint(im, seed, ground):
    from textures import fbm

    arr = np.asarray(im, np.float32).copy()
    h, w = arr.shape[:2]
    side = max(h, w)
    n = fbm(side, [3, 9, 40], seed)[:h, :w]
    fine = fbm(side, [90, 200], seed + 1)[:h, :w]
    soft = np.asarray(im.filter(ImageFilter.GaussianBlur(SS * 3)), np.float32)
    arr[..., :3] = arr[..., :3] * 0.8 + soft[..., :3] * 0.2
    y = np.linspace(0, 1, h)[:, None]
    light = (0.78 + 0.42 * n + 0.14 * (fine - 0.5)) * (1.0 - ground * 0.45 * y**1.5) * (1.0 + 0.12 * (1 - y))
    warm = np.stack([1.0 + 0.10 * (n - 0.5), np.ones_like(n), 1.0 - 0.12 * (n - 0.5)], -1)
    arr[..., :3] = arr[..., :3] * light[..., None] * warm

    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def place(sheet, box, im, seed=0, ground=0.0):
    if ground >= 0:
        im = paint(im, 500 + seed, ground)

    small = im.resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
    sheet.alpha_composite(small, (box[0], box[1]))


def build():
    sheet = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))

    for k, (box, fn, ground) in enumerate(((FROND, frond, 0.0), (VINE, vine, 0.0), (WATER, water, -1.0), (BANANA, banana, 0.8), (FLOWERS, flowers, 0.8), (CROWN, crown, 0.0))):
        place(sheet, box, fn(), k, ground)

    return np.asarray(sheet, np.float32) / 255


def main():
    from textures import write

    data = build()
    write("a8", data, cover=True)
    print("a8", data.shape)


if __name__ == "__main__":
    main()
