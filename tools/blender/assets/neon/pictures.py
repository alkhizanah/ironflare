import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import layers as L
import signs

N = L.N
WINDOW_KINDS = ["dark_room", "dark_blind", "dark_curtain", "dark_device", "warm_room", "warm_blind", "warm_curtain", "warm_half", "teal_room", "teal_blind", "dark_plant", "dark_shutter", "warm_strip", "dark_crack", "work_cool", "dusk_pink"]


def canvas(w, h, tone=(0, 0, 0), k=2):
    im = Image.new("RGB", (w * k, h * k), tone)

    return im, ImageDraw.Draw(im)


def down(im, w, h):
    return np.asarray(im.resize((w, h), Image.LANCZOS), float) / 255


def soft(w, h, cx, cy, rx, ry):
    y, x = np.mgrid[0:h, 0:w]

    return np.exp(-(((x / w - cx) / rx) ** 2 + ((y / h - cy) / ry) ** 2))


def item(d, k, W, H, rng, back):
    dim = sum(back) / 600
    t = lambda *c: tuple(int(min(255, v * dim)) for v in c)
    x = W * rng.uniform(0.22, 0.52)

    if k == "shelf":
        w = W * rng.uniform(0.18, 0.26)
        d.rectangle([x, H * 0.30, x + w, H * 0.78], fill=t(70, 48, 40))

        for r in range(4):
            y = H * (0.32 + r * 0.115)
            d.rectangle([x + 5, y, x + w - 5, y + H * 0.092], fill=t(34, 26, 26))
            cx = x + 8

            while cx < x + w - 14:
                s = rng.uniform(6, 22)
                top = y + H * rng.uniform(0.010, 0.060)
                c = rng.choice([(150, 78, 60), (84, 104, 112), (170, 138, 88), (104, 78, 100), (190, 182, 166)])
                d.rectangle([cx, top, min(cx + s, x + w - 6), y + H * 0.092], fill=t(*c))
                d.line([(cx, top), (cx, y + H * 0.092)], fill=t(30, 24, 26), width=2)
                cx += s + rng.uniform(1, 14)
    elif k == "lamp":
        x = W * rng.uniform(0.34, 0.68)
        d.line([(x, 0), (x, H * 0.24)], fill=(26, 20, 20), width=4)
        d.pieslice([x - W * 0.09, H * 0.23, x + W * 0.09, H * 0.44], 180, 360, fill=t(96, 60, 46))
        d.ellipse([x - W * 0.045, H * 0.31, x + W * 0.045, H * 0.37], fill=(255, 240, 204))
    elif k == "pendants":
        for i in range(3):
            q = W * (0.28 + 0.22 * i)
            d.line([(q, 0), (q, H * 0.20)], fill=(26, 20, 20), width=3)
            d.ellipse([q - W * 0.034, H * 0.20, q + W * 0.034, H * 0.27], fill=(255, 240, 204))
    elif k == "tube":
        d.polygon([(W * 0.28, H * 0.055), (W * 0.72, H * 0.055), (W * 0.69, H * 0.085), (W * 0.31, H * 0.085)], fill=(250, 252, 255))
    elif k == "table":
        x = W * rng.uniform(0.36, 0.52)
        d.rectangle([x, H * 0.66, x + W * 0.36, H * 0.69], fill=t(110, 74, 54))
        d.rectangle([x + 10, H * 0.69, x + 20, H * 0.90], fill=t(70, 46, 38))
        d.rectangle([x + W * 0.36 - 20, H * 0.69, x + W * 0.36 - 10, H * 0.90], fill=t(70, 46, 38))
        d.rounded_rectangle([x + W * 0.06, H * 0.59, x + W * 0.13, H * 0.66], 5, fill=t(170, 170, 160))
        d.ellipse([x + W * 0.20, H * 0.62, x + W * 0.28, H * 0.66], fill=t(140, 90, 60))
    elif k == "sofa":
        x = W * rng.uniform(0.20, 0.34)
        c = rng.choice([(120, 70, 66), (72, 92, 104), (112, 98, 70)])
        d.rounded_rectangle([x, H * 0.54, x + W * 0.46, H * 0.80], 16, fill=t(*(v * 0.8 for v in c)))
        d.rounded_rectangle([x + W * 0.03, H * 0.56, x + W * 0.22, H * 0.70], 10, fill=t(*c))
        d.rounded_rectangle([x + W * 0.24, H * 0.56, x + W * 0.43, H * 0.70], 10, fill=t(*c))
        d.rounded_rectangle([x - W * 0.02, H * 0.70, x + W * 0.48, H * 0.86], 12, fill=t(*(v * 0.92 for v in c)))
        d.rounded_rectangle([x + W * 0.30, H * 0.60, x + W * 0.38, H * 0.71], 8, fill=t(196, 160, 96))
    elif k == "frames":
        for i in range(3):
            w, h = W * rng.uniform(0.07, 0.12), H * rng.uniform(0.09, 0.16)
            q, y = W * (0.24 + 0.17 * i + rng.uniform(0, 0.03)), H * rng.uniform(0.22, 0.32)
            d.rectangle([q, y, q + w, y + h], fill=t(56, 42, 38))
            d.rectangle([q + 6, y + 6, q + w - 6, y + h - 6], fill=t(*rng.choice([(120, 140, 136), (176, 120, 84), (110, 90, 120)])))
            d.polygon([(q + 6, y + h - 6), (q + w * 0.45, y + h * 0.45), (q + w - 6, y + h - 6)], fill=t(74, 78, 84))
    elif k == "kitchen":
        for i in range(4):
            q = W * (0.20 + 0.15 * i)
            d.rectangle([q, H * 0.20, q + W * 0.14, H * 0.40], fill=t(126, 104, 82))
            d.rectangle([q + W * 0.11, H * 0.34, q + W * 0.12, H * 0.38], fill=t(200, 190, 170))
            d.rectangle([q, H * 0.60, q + W * 0.14, H * 0.84], fill=t(112, 92, 74))

        d.rectangle([W * 0.18, H * 0.57, W * 0.82, H * 0.605], fill=t(190, 180, 164))

        for q, h, c in ((0.27, 0.09, (150, 80, 60)), (0.33, 0.06, (180, 180, 176)), (0.58, 0.10, (84, 116, 108)), (0.64, 0.07, (200, 160, 90))):
            d.rounded_rectangle([W * q, H * (0.57 - h), W * (q + 0.045), H * 0.57], 5, fill=t(*c))
    elif k == "lockers":
        for i in range(5):
            q = W * (0.20 + 0.12 * i)
            d.rectangle([q, H * 0.24, q + W * 0.112, H * 0.80], fill=t(104 + 8 * (i % 2), 118, 130))

            for r in range(3):
                d.line([(q + W * 0.03, H * (0.29 + 0.02 * r)), (q + W * 0.08, H * (0.29 + 0.02 * r))], fill=t(50, 58, 68), width=3)

            d.rectangle([q + W * 0.09, H * 0.50, q + W * 0.098, H * 0.55], fill=t(196, 200, 204))
    elif k == "boxes":
        for q, y, w, h in ((0.50, 0.66, 0.18, 0.16), (0.55, 0.52, 0.13, 0.14), (0.68, 0.70, 0.14, 0.12)):
            d.rectangle([W * q, H * y, W * (q + w), H * (y + h)], fill=t(150, 112, 74))
            d.rectangle([W * (q + w * 0.42), H * y, W * (q + w * 0.56), H * (y + h)], fill=t(186, 156, 112))
            d.line([(W * q, H * y), (W * (q + w), H * y)], fill=t(196, 158, 112), width=3)
    elif k == "plant":
        x = W * rng.uniform(0.25, 0.7)

        for a in range(13):
            an = math.radians(-168 + a * 13 + rng.uniform(-6, 6))
            r = H * rng.uniform(0.20, 0.38)
            p, q = (x, H * 0.80), (x + r * math.cos(an), H * 0.80 + r * math.sin(an))
            n = (-math.sin(an) * 13, math.cos(an) * 13)
            c = ((p[0] * 0.45 + q[0] * 0.55), (p[1] * 0.45 + q[1] * 0.55))
            g = rng.uniform(0.75, 1.2)
            d.polygon([p, (c[0] + n[0], c[1] + n[1]), q], fill=t(52 * g, 92 * g, 64 * g))
            d.polygon([p, (c[0] - n[0], c[1] - n[1]), q], fill=t(38 * g, 70 * g, 52 * g))

        d.polygon([(x - 34, H * 0.80), (x + 34, H * 0.80), (x + 24, H * 0.95), (x - 24, H * 0.95)], fill=t(134, 84, 66))
    elif k == "screens":
        for i in range(4):
            q, y = W * (0.26 + 0.25 * (i % 2)), H * (0.30 + 0.17 * (i // 2))
            d.rectangle([q, y, q + W * 0.22, y + H * 0.145], fill=(18, 34, 40))
            d.rectangle([q + 6, y + 6, q + W * 0.22 - 6, y + H * 0.145 - 6], fill=(74, 178, 176))

            for j in range(5):
                h = rng.uniform(0.02, 0.09) * H
                d.rectangle([q + 16 + j * 18, y + H * 0.13 - h, q + 26 + j * 18, y + H * 0.13], fill=(186, 255, 244))

        d.rectangle([W * 0.24, H * 0.66, W * 0.78, H * 0.70], fill=(24, 48, 54))
    elif k == "bar":
        d.rectangle([W * 0.12, H * 0.60, W * 0.90, H * 0.65], fill=t(168, 108, 68))
        d.rectangle([W * 0.14, H * 0.65, W * 0.88, H * 0.92], fill=t(92, 56, 46))

        for i in range(8):
            d.line([(W * (0.17 + 0.095 * i), H * 0.67), (W * (0.17 + 0.095 * i), H * 0.90)], fill=t(64, 40, 36), width=4)

        for i in range(4):
            q = W * (0.22 + 0.18 * i)
            d.rounded_rectangle([q, H * 0.72, q + W * 0.08, H * 0.76], 6, fill=t(150, 62, 58))
            d.line([(q + W * 0.04, H * 0.76), (q + W * 0.04, H * 0.98)], fill=t(40, 34, 38), width=7)


def room(w, h, seed, back, floor, items):
    rng = random.Random(seed)
    im, d = canvas(w, h, back)
    W, H = im.size
    d.polygon([(0, H), (W * 0.18, H * 0.76), (W * 0.82, H * 0.76), (W, H)], fill=floor)
    d.polygon([(0, 0), (W * 0.18, H * 0.12), (W * 0.18, H * 0.76), (0, H)], fill=tuple(int(c * 0.70) for c in back))
    d.polygon([(W, 0), (W * 0.82, H * 0.12), (W * 0.82, H * 0.76), (W, H)], fill=tuple(int(c * 0.80) for c in back))
    d.polygon([(0, 0), (W, 0), (W * 0.82, H * 0.12), (W * 0.18, H * 0.12)], fill=tuple(int(c * 0.58) for c in back))
    d.polygon([(W * 0.18, H * 0.735), (W * 0.82, H * 0.735), (W * 0.82, H * 0.76), (W * 0.18, H * 0.76)], fill=tuple(int(c * 0.62) for c in back))

    for i in range(1, 7):
        d.line([(W * (0.18 + 0.64 * i / 7), H * 0.76), (W * i / 7, H)], fill=tuple(int(c * 0.82) for c in floor), width=2)

    base = im.copy()

    for k in items:
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        item(ImageDraw.Draw(layer), k, W, H, rng, back)
        a = layer.getchannel("A")
        dark = Image.new("L", im.size, 0)
        dark.paste(a, (10, 12))
        dark = dark.filter(ImageFilter.GaussianBlur(11)).point(lambda v: int(v * 0.55))
        im.paste((0, 0, 0), (0, 0), dark)
        im.paste(layer, (0, 0), a)

    a = down(im, w, h)
    g = L.noise(700 + seed, 30, 512, 0.4)[:h, :w] * 0.022 + L.noise(701 + seed, 2, 20, 1.0)[:h, :w] * 0.035

    return np.clip(a * (1 + g)[..., None], 0, 1)


def blinds(w, h, tone, gap, n=13, drop=1.0):
    y = np.mgrid[0:h, 0:w][0] / h
    t = (y * n) % 1
    slat = np.clip(1 - np.abs(t - 0.42) / 0.42, 0, 1) ** 0.5
    col = np.asarray(tone, float) * (0.55 + 0.45 * slat)[..., None]
    col = np.where((t > 0.86)[..., None], np.asarray(gap, float), col)

    return col, (y < drop)


def curtain(w, h, tone, seed, n=7):
    x = np.mgrid[0:h, 0:w][1] / w
    rng = np.random.default_rng(seed)
    p = np.cumsum(rng.uniform(0.6, 1.4, n * 40))
    f = 0.5 + 0.5 * np.sin(2 * math.pi * n * (x + 0.025 * np.sin(2 * math.pi * x * 2 + rng.random() * 6)))

    return np.asarray(tone, float) * (0.42 + 0.58 * f**0.8)[..., None]


def window(kind, seed, w=256, h=256):
    y, x = np.mgrid[0:h, 0:w] / h
    glow = np.zeros((h, w))
    warm, dark = (1.0, 0.52, 0.14), (0.10, 0.115, 0.155)

    if kind.startswith("dark"):
        col = room(w, h, seed, (34, 37, 50), (22, 23, 32), {"dark_room": ["sofa", "frames"], "dark_plant": ["frames", "plant"], "dark_device": ["shelf", "table"]}.get(kind, ["kitchen"]))

        if kind == "dark_blind":
            b, m = blinds(w, h, (0.13, 0.14, 0.19), (0.03, 0.03, 0.05), 14, 0.62)
            col = np.where(m[..., None], b, col)
        elif kind == "dark_curtain":
            c = curtain(w, h, (0.22, 0.17, 0.22), seed)
            col = np.where((np.abs(x - 0.5) > 0.13 + 0.05 * y)[..., None], c, col)
        elif kind == "dark_device":
            for cx, cy, c in ((0.62, 0.62, (0.3, 1, 0.9)), (0.66, 0.62, (1, 0.35, 0.3))):
                g = soft(w, h, cx, cy, 0.012, 0.012)
                col += np.asarray(c) * (g + 0.25 * soft(w, h, cx, cy, 0.06, 0.06))[..., None]
                glow = np.maximum(glow, g)
        elif kind == "dark_shutter":
            col, _ = blinds(w, h, (0.15, 0.15, 0.20), (0.04, 0.04, 0.06), 17)
        elif kind == "dark_crack":
            c = curtain(w, h, (0.20, 0.18, 0.21), seed, 9)
            g = np.exp(-(((x - 0.36 - 0.02 * y) / 0.016) ** 2))
            col = c + np.asarray(warm) * (g + 0.18 * np.exp(-(((x - 0.36) / 0.10) ** 2)))[..., None]
            glow = g * 0.8

        shine = np.clip(1 - np.abs((x + y * 0.55) - 0.55) / 0.10, 0, 1) ** 0.5 * 0.035 + 0.035 * (1 - y)
        col = col + shine[..., None] * np.asarray((0.7, 0.95, 1.2))
    elif kind.startswith("warm"):
        if kind == "warm_room":
            col = room(w, h, seed, (255, 148, 48), (150, 66, 24), ["frames", "sofa", "lamp"])
            col *= (0.62 + 0.55 * soft(w, h, 0.5, 0.35, 0.45, 0.5))[..., None]
        elif kind == "warm_blind":
            col, _ = blinds(w, h, warm, (1.0, 0.74, 0.30), 12)
            col *= (0.62 + 0.42 * soft(w, h, 0.45, 0.40, 0.5, 0.6))[..., None]
        elif kind == "warm_curtain":
            col = curtain(w, h, (1.0, 0.54, 0.16), seed, 8) * (0.60 + 0.46 * soft(w, h, 0.55, 0.45, 0.4, 0.55))[..., None]
        elif kind == "warm_half":
            col = room(w, h, seed, (240, 128, 40), (120, 54, 22), ["kitchen"]) * (0.60 + 0.5 * soft(w, h, 0.4, 0.7, 0.5, 0.4))[..., None]
            b, m = blinds(w, h, (0.66, 0.30, 0.08), (0.90, 0.48, 0.14), 14, 0.55)
            col = np.where(m[..., None], b, col)
        else:
            col = room(w, h, seed, (255, 166, 66), (150, 74, 30), ["shelf", "plant", "pendants"]) * 0.96

        glow = np.clip(0.42 + 0.58 * col.max(2), 0, 1)
    elif kind.startswith("teal"):
        if kind == "teal_room":
            col = room(w, h, seed, (10, 150, 160), (6, 66, 84), ["screens"]) * (0.55 + 0.75 * soft(w, h, 0.55, 0.5, 0.35, 0.4))[..., None]
        else:
            col, _ = blinds(w, h, (0.04, 0.70, 0.76), (0.20, 1.0, 1.0), 12)
            col *= (0.55 + 0.5 * soft(w, h, 0.6, 0.45, 0.45, 0.5))[..., None]

        glow = np.clip(0.30 + 0.62 * col.max(2), 0, 1)
    elif kind == "work_cool":
        col = room(w, h, seed, (176, 196, 214), (90, 100, 118), ["lockers", "boxes", "tube"]) * (0.60 + 0.42 * soft(w, h, 0.5, 0.2, 0.6, 0.5))[..., None]
        glow = np.clip(0.30 + 0.55 * col.max(2), 0, 1)
    else:
        col = curtain(w, h, (0.72, 0.30, 0.44), seed, 7) * (0.45 + 0.6 * soft(w, h, 0.4, 0.5, 0.4, 0.5))[..., None]
        glow = np.clip(0.25 + 0.55 * col.max(2), 0, 1)

    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y * 0.7, 1 - y))
    k = 0.42 + 0.58 * np.clip(edge / 0.075, 0, 1) ** 0.7

    return np.dstack([col * k[..., None], glow * k])


def windows():
    out = np.zeros((N, N, 4))

    for i, kind in enumerate(WINDOW_KINDS):
        y, x = divmod(i, 4)
        out[y * 256 : y * 256 + 256, x * 256 : x * 256 + 256] = window(kind, 300 + i)

    return pack(out, 0.35)


def pack(a, rough, h=None, relief=1.0):
    a = np.clip(a, 0, 1)
    h = np.zeros((N, N)) if h is None else h
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * relief, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * relief
    k = 1 / np.sqrt(1 + gx * gx + gy * gy)
    r = np.broadcast_to(np.asarray(rough, float), (N, N))
    cav = np.clip(0.5 + 0.5 * (h - L.blur(h, 6)), 0, 1)
    rel = np.dstack([0.5 - 0.5 * gx * k, 0.5 + 0.5 * gy * k, r, cav])

    return [np.uint8(np.clip(i, 0, 1) * 255 + 0.5) for i in (a, rel)]


def skyline():
    cols, rows = 40, 20
    u, v, rnd, d = L.cells(cols, rows, 0, 401)
    r2 = L.cells(cols, rows, 0, 402)[2]
    ci, ri = np.floor(L.X * cols).astype(int), np.floor(L.Y * rows).astype(int)
    rng = np.random.default_rng(418)
    kind = np.array(["flat", "flat", "flat", "flat", "plant", "band", "band", "band", "ledge", "deep", "deep", "deep", "deep", "plant", "fins", "fins", "fins", "ledge", "flat", "flat"])
    code = {k: np.isin(ri, np.nonzero(kind == k)[0]) for k in ("flat", "plant", "band", "ledge", "deep", "fins")}
    pier = np.isin(ci % 10, (0, 5)) & ~code["band"] & ~code["ledge"]
    stair = ci == 13
    blank = np.isin(ci, (27, 28, 29)) & ~code["band"] & ~code["ledge"] & ~code["plant"]
    wall = 0.40 + 0.016 * L.noise(401, 1, 40, 1.0) + 0.020 * L.noise(402, 40, 400, 0.4)
    wall += rng.uniform(-0.030, 0.030, (rows, cols // 5))[ri, ci // 5] + 0.045 * pier - 0.05 * (v > 0.88) + 0.05 * (v < 0.07)
    wall -= 0.06 * L.step(0.45, 1.6, L.noise(403, 1, 12, 1.2))
    wall += 0.10 * code["ledge"] * (v < 0.45) - 0.15 * code["ledge"] * (v > 0.55)
    col = L.rgb(wall, (0.92, 0.94, 1.10))
    runs = L.streaks(404, [(rng.random(), k / rows) for k in (5, 9, 14, 18) for _ in range(7)], 0.13, 1.5)
    col = L.mixin(col, (0.13, 0.13, 0.15), runs * 0.6)
    pane = np.select([code["flat"], code["band"], code["deep"], code["fins"]], [(np.abs(u - 0.5) < 0.31) & (v > 0.20) & (v < 0.72), (np.abs(u - 0.5) < 0.46) & (v > 0.16) & (v < 0.78), (np.abs(u - 0.5) < 0.40) & (v > 0.14) & (v < 0.70), (np.abs(u - 0.5) < 0.22) & (v > 0.05) & (v < 0.97)], False)
    slit = stair & (np.abs(u - 0.5) < 0.24) & (v > 0.14) & (v < 0.86) & ~code["plant"]
    pane = (pane & ~pier & ~blank & ~stair) | slit
    pane = L.blur(pane.astype(float), 0.6)
    rail = code["deep"] & ~pier & ~blank & ~stair & (v > 0.70) & (v < 0.86)
    col = L.mixin(col, (0.40, 0.42, 0.50), rail * 0.8)
    louvre = (code["plant"] & (ci % 5 != 0) & (v > 0.14) & (v < 0.88)).astype(float)
    col = L.mixin(col, (0.10, 0.11, 0.14), louvre * ((v * 7) % 1 > 0.45))
    pipes = np.zeros_like(u)

    for x, w, c in ((0.6825, 0.0035, 0.42), (0.6975, 0.0022, 0.34), (0.7135, 0.0045, 0.46)):
        k = np.abs(L.X - x) / w
        on = (k < 1) & ~code["ledge"]
        col = np.where(on[..., None], L.rgb(c * (1 - 0.55 * k * k), (1.0, 0.92, 0.86)), col)
        pipes = np.maximum(pipes, on * (1 - k * k))

    sky = 0.05 + 0.06 * (1 - v) + 0.035 * r2[2]
    col = L.mixin(col, (0.0, 0.0, 0.0), pane) + L.rgb(sky * pane, (0.70, 0.95, 1.32))
    tone = np.array([(1.0, 0.50, 0.14), (1.0, 0.68, 0.26), (0.05, 0.90, 0.95), (0.55, 0.80, 1.0), (1.0, 0.20, 0.45)])
    lit, hue = np.zeros((rows, cols)), np.zeros((rows, cols), int)
    busy = [0.62, 0.22, 0.50, 0.30, 0, 0.95, 0.30, 0.70, 0, 0.42, 0.62, 0.25, 0.48, 0, 0.26, 0.55, 0.30, 0, 0.66, 0.24]

    for r in range(rows):
        c = 0

        while c < cols:
            n = int(rng.integers(3, 9) if kind[r] == "band" else rng.choice([1, 1, 2, 2, 3]))

            if rng.random() < busy[r]:
                lit[r, c : c + n] = rng.uniform(0.62, 1.0)
                hue[r, c : c + n] = rng.choice(5, p=[0.46, 0.22, 0.20, 0.06, 0.06]) if kind[r] != "band" else rng.choice(5, p=[0.34, 0.26, 0.26, 0.12, 0.02])

            c += n

        for k in rng.integers(0, cols, 5):
            lit[r, k] *= 0.35

    lit[:, 13], hue[:, 13] = np.where(rng.random(rows) < 0.72, 0.62, 0), 3
    inner = 0.55 + 0.45 * np.clip((0.75 - v) / 0.5, 0, 1)
    blind = np.where(r2[0] > 0.62, np.where(v < 0.18 + 0.45 * r2[1], 0.40, 1.0), 1.0)
    goods = np.where((v > 0.50) & (np.abs(u - 0.2 - 0.6 * rnd[1]) < 0.12), 0.45, 1.0)
    power = lit[ri, ci] * pane * inner * blind * goods * 0.92
    on = (power > 0.02).astype(float) * pane
    col = col * (1 - on[..., None]) + tone[hue[ri, ci]] * power[..., None]
    beads = code["ledge"] & (ci % 8 == 3) & (np.abs(u - 0.5) < 0.12) & (np.abs(v - 0.30) < 0.14)
    col = np.where(beads[..., None], np.array([1.0, 0.72, 0.42]), col)
    power = np.where(beads, 0.8, power)

    return pack(np.dstack([col, power]), 0.7, -1.0 * pane + 0.5 * pier - 0.4 * louvre + 0.8 * pipes + 0.5 * code["ledge"] * (v < 0.5), 0.8)


def tube_picture(name, size=512, k=3):
    s = size * k
    y, x = np.mgrid[0:s, 0:s]
    px, py = (x + 0.5) / s * 2 - 1, 1 - (y + 0.5) / s * 2
    grid = size
    y, x = np.mgrid[0:grid, 0:grid]
    px, py = (x + 0.5) / grid * 2 - 1, 1 - (y + 0.5) / grid * 2
    core = np.zeros((grid, grid, 3))
    halo = np.zeros((grid, grid, 3))
    glow = np.zeros((grid, grid))

    for c, pts in signs.FILLS[name]:
        im = Image.new("L", (grid * 2, grid * 2))
        ImageDraw.Draw(im).polygon([((x + 1) * grid, (1 - y) * grid) for x, y in pts], fill=255)
        m = np.asarray(im.resize((grid, grid), Image.LANCZOS), float) / 255
        tone = np.asarray(signs.COLOURS[c], float) / 255
        ramp = 0.52 + 0.26 * (py + 1) / 2 + 0.05 * (np.sin(py * 60) > 0.2)
        core = core * (1 - m[..., None]) + tone[None, None] * (ramp * m)[..., None]
        glow = np.maximum(glow, 0.62 * m)

    for c, w, pts in signs.SIGNS[name]:
        tone = np.asarray(signs.COLOURS[c], float) / 255
        d = np.full((grid, grid), 9.0)

        if len(pts) == 1:
            d = np.maximum(np.abs(px - pts[0][0]), np.abs(py - pts[0][1])) if name == "dots" else np.hypot(px - pts[0][0], py - pts[0][1])
        else:
            for a, b in zip(pts, pts[1:]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                t = np.clip(((px - a[0]) * dx + (py - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
                d = np.minimum(d, np.hypot(px - a[0] - t * dx, py - a[1] - t * dy))

        half = w / 2
        m = L.step(half + 0.008, half - 0.008, d)
        hot = np.exp(-((d / (half * 0.55)) ** 2))
        body = tone[None, None] * 0.98 + (1 - tone[None, None]) * (0.30 * hot ** 2)[..., None]
        core = core * (1 - m[..., None]) + body * m[..., None]
        glow = np.maximum(glow, m * (0.80 + 0.20 * hot))
        halo += tone[None, None] * (0.26 * np.exp(-((np.maximum(d - half, 0) / 0.055) ** 1.2)) + 0.09 * np.exp(-((np.maximum(d - half, 0) / 0.17) ** 1.3)))[..., None]

    return core, halo, glow


def sign_sheet(names):
    def go():
        base = L.paint()[0][..., :3].astype(float) / 255
        out = np.zeros((N, N, 4))
        h = np.zeros((N, N))

        for k, n in enumerate(names):
            x, y = (k % 2) * 512, (k // 2) * 512
            core, halo, glow = tube_picture(n)
            back = base[y : y + 512, x : x + 512] * np.asarray(signs.PANELS[n], float) / 255 * 2.4
            gy, gx = np.mgrid[0:512, 0:512]
            e = np.minimum(np.minimum(gx, 511 - gx), np.minimum(gy, 511 - gy))
            back = back * (0.55 + 0.45 * np.clip(e / 60, 0, 1))[..., None]
            m = np.clip(glow * 1.25, 0, 1)[..., None]
            out[y : y + 512, x : x + 512, :3] = (back + halo) * (1 - m) + core * m
            spill = np.clip(halo.max(2) * 1.5, 0, 0.45)
            out[y : y + 512, x : x + 512, 3] = np.maximum(np.maximum(glow, spill), 0.16)
            h[y : y + 512, x : x + 512] = glow * 1.2

        return pack(out, 0.6, h, 0.6)

    return go


def goods(d, x0, y0, x1, y1, rng, k, bright=1.0):
    x = x0 + 4 * k
    tones = [(196, 92, 66), (214, 160, 80), (92, 146, 140), (208, 198, 172), (140, 84, 106), (96, 122, 156), (118, 146, 96), (170, 122, 88)]
    H = y1 - y0

    def turned(xa, ya, xb, yb, tone, r=0):
        w = xb - xa
        n = max(4, int(w / 3))

        for i in range(n):
            u = (i + 0.5) / n
            f = 0.46 + 0.70 * math.sin(math.pi * min(1, u * 0.92 + 0.02)) ** 0.8 + (0.32 if 0.24 < u < 0.36 else 0)
            d.rectangle([xa + w * i / n, ya, xa + w * (i + 1) / n, yb], fill=tuple(min(255, int(c * f)) for c in tone))

    while x < x1 - 10 * k:
        kind = rng.choice(["box", "box", "bottle", "jar", "can", "sack", "gap"])
        tone = tuple(int(c * bright * rng.uniform(0.72, 1.0)) for c in rng.choice(tones))
        size = rng.uniform(0.85, 1.12)

        for _ in range(rng.randint(1, 4)):
            if kind == "gap":
                x += 9 * k
                break

            if kind == "box":
                w, h = min(rng.uniform(15, 32) * k, x1 - x - 2), H * rng.uniform(0.42, 0.84)
                side = w * 0.18

                for i in range(8):
                    f = 1.06 - 0.26 * i / 8
                    d.rectangle([x + side, y1 - h * (1 - i / 8), x + w, y1 - h * (1 - (i + 1) / 8)], fill=tuple(min(255, int(c * f)) for c in tone))

                d.rectangle([x, y1 - h, x + side, y1], fill=tuple(int(c * 0.56) for c in tone))
                d.rectangle([x, y1 - h, x + w, y1 - h + 2 * k], fill=tuple(min(255, int(c * 1.30)) for c in tone))
                a, b = x + side + (w - side) * 0.16, x + w - (w - side) * 0.16
                m = rng.choice(["disc", "bars", "band", "tri"])
                c = tuple(min(255, int(v * 0.5 + 118)) for v in tone)
                t0, t1 = y1 - h * 0.74, y1 - h * 0.30

                if m == "disc":
                    r = min(b - a, t1 - t0) / 2
                    d.ellipse([(a + b) / 2 - r, (t0 + t1) / 2 - r, (a + b) / 2 + r, (t0 + t1) / 2 + r], fill=c)
                elif m == "bars":
                    for i in range(3):
                        d.rectangle([a, t0 + (t1 - t0) * i / 3, b, t0 + (t1 - t0) * (i + 0.55) / 3], fill=c)
                elif m == "tri":
                    d.polygon([(a, t1), ((a + b) / 2, t0), (b, t1)], fill=c)
                else:
                    d.rectangle([x + side, y1 - h * 0.58, x + w, y1 - h * 0.34], fill=c)
            elif kind == "bottle":
                w, h = 11 * k * size, H * 0.84 * size
                turned(x + w * 0.33, y1 - h, x + w * 0.67, y1 - h * 0.6, tone)
                turned(x + w * 0.12, y1 - h * 0.68, x + w * 0.88, y1 - h * 0.6, tone)
                turned(x, y1 - h * 0.62, x + w, y1, tone)
                turned(x, y1 - h * 0.44, x + w, y1 - h * 0.18, tuple(min(255, int(v * 0.4 + 130)) for v in tone))
                turned(x + w * 0.30, y1 - h, x + w * 0.70, y1 - h * 0.93, (170, 150, 110))
            elif kind == "jar":
                w, h = 17 * k * size, H * 0.52 * size
                turned(x, y1 - h, x + w, y1, tone)
                turned(x + k, y1 - h - 4 * k, x + w - k, y1 - h, (176, 170, 158))
            elif kind == "sack":
                w, h = 24 * k * size, H * 0.55 * size
                turned(x, y1 - h * 0.8, x + w, y1, (172, 140, 102))
                turned(x + w * 0.2, y1 - h, x + w * 0.8, y1 - h * 0.8, (150, 120, 88))
            else:
                w, h = 12 * k * size, H * 0.42 * size
                turned(x, y1 - h, x + w, y1, tone)
                turned(x, y1 - h, x + w, y1 - h + 2 * k, (196, 200, 206))
                turned(x, y1 - h * 0.62, x + w, y1 - h * 0.34, tuple(min(255, int(v * 0.4 + 130)) for v in tone))

            d.line([(x + w, y1 - h * 0.8), (x + w, y1)], fill=(24, 18, 18), width=max(1, k))
            x += w + rng.uniform(1.0, 3.5) * k

            if x > x1 - 12 * k:
                break

        x += rng.uniform(1, 8) * k


def shelves(w, h, rows, seed, back, board, cols=3):
    rng = random.Random(seed)
    im, d = canvas(w, h, back)
    k = 2
    W, H = im.size
    step = H / rows

    for r in range(rows):
        y = r * step
        d.rectangle([0, y + step * 0.90, W, y + step], fill=board)
        d.rectangle([0, y + step * 0.90, W, y + step * 0.925], fill=tuple(min(255, int(c * 1.5)) for c in board))
        d.rectangle([0, y + step * 0.985, W, y + step], fill=tuple(int(c * 0.5) for c in board))

        for c in range(cols):
            goods(d, W * c / cols + 8, y + step * 0.10, W * (c + 1) / cols - 8, y + step * 0.90, rng, k)

    for c in range(1, cols):
        d.rectangle([W * c / cols - 5, 0, W * c / cols + 5, H], fill=tuple(int(c2 * 0.85) for c2 in board))
        d.rectangle([W * c / cols - 5, 0, W * c / cols - 2, H], fill=tuple(min(255, int(c2 * 1.3)) for c2 in board))

    a = down(im, w, h)
    y, x = np.mgrid[0:h, 0:w]
    v = y / h * rows % 1
    fall = 0.62 + 0.52 * np.clip((v - 0.02) / 0.22, 0, 1) * (1.0 - 0.42 * v)
    lamp = 0.86 + 0.20 * np.cos((x / w * cols % 1 - 0.5) * 2.4)
    g = L.noise(800 + seed, 40, 512, 0.3)[:h, :w] * 0.02

    return np.clip(a * (fall * lamp + g)[..., None], 0, 1)


def machines():
    out = np.zeros((N, N, 4))
    base = L.paint()[0][..., :3].astype(float) / 255
    out[..., :3] = base * np.array([0.34, 0.36, 0.42])
    h = np.zeros((N, N))
    w, hh = 384, 736
    im, d = canvas(w, hh, (56, 64, 82))
    k = 2
    rng = random.Random(7)
    d.rounded_rectangle([18 * k, 20 * k, 366 * k, 560 * k], 10 * k, fill=(24, 28, 38))
    a = down(im, w, hh)
    s = shelves(312, 500, 5, 71, (196, 232, 226), (84, 96, 110), 1)
    out[0:hh, 0:w, :3] = a * base[0:hh, 0:w] / 0.62
    out[40:540, 36:348, :3] = s
    out[40:540, 36:348, 3] = np.clip(0.28 + 0.55 * s.max(2), 0, 1)
    im, d = canvas(w, 176, (40, 46, 60))
    d.rounded_rectangle([40 * k, 60 * k, 250 * k, 136 * k], 8 * k, fill=(14, 16, 22))
    d.rectangle([40 * k, 60 * k, 250 * k, 72 * k], fill=(74, 82, 100))

    for i in range(6):
        cx, cy = 288 + (i % 2) * 38, 44 + (i // 2) * 38
        d.rounded_rectangle([(cx - 13) * k, (cy - 11) * k, (cx + 13) * k, (cy + 11) * k], 4 * k, fill=[(84, 220, 206), (240, 176, 84), (224, 92, 120)][i % 3])

    b = down(im, w, 176)
    out[560:736, 0:w, :3] = b * (0.8 + 0.5 * (base[560:736, 0:w] - 0.6))
    m = (b.max(2) > 0.62).astype(float)
    out[560:736, 0:w, 3] = m * 0.75
    h[40:540, 36:348] = -2.0
    s = shelves(640, 512, 4, 72, (238, 196, 138), (104, 70, 50), 4)
    out[0:512, 384:1024, :3] = s
    out[0:512, 384:1024, 3] = np.clip(0.22 + 0.55 * s.max(2), 0, 1)
    y, x = np.mgrid[0:320, 0:320]
    r = np.hypot(x - 160, y - 160)
    a = np.arctan2(y - 160, x - 160)
    fan = np.zeros((320, 320, 3)) + np.array([0.055, 0.06, 0.08])
    blade = np.clip(np.cos(a * 5 + r * 0.018) * 1.4 + 0.1, 0, 1) * (r < 126) * (r > 26)
    fan += (blade * 0.20)[..., None] * np.array([0.9, 1.0, 1.15])
    fan = np.where((r < 28)[..., None], 0.34, fan)
    wires = (np.abs((r % 17) - 8.5) < 1.9) & (r < 142) | ((np.abs(np.sin(a * 4)) * r < 2.6) & (r < 142))
    fan = np.where(wires[..., None], np.array([0.42, 0.44, 0.48]) * (1.15 - 0.4 * (y / 320))[..., None], fan)
    shell = base[512:832, 384:704] * np.array([0.72, 0.74, 0.78])
    rim = L.step(140, 144, r)[..., None]
    fan = fan * (1 - rim) + shell * rim * (1 - 0.35 * np.exp(-(((r - 146) / 8) ** 2)))[..., None]
    out[512:832, 384:704, :3] = fan
    im, d = canvas(320, 320, (112, 118, 130))
    d.rounded_rectangle([20 * k, 20 * k, 300 * k, 300 * k], 14 * k, outline=(60, 64, 76), width=6 * k)
    d.rounded_rectangle([48 * k, 48 * k, 180 * k, 130 * k], 6 * k, fill=(20, 54, 60))

    for i, v in enumerate((0.3, 0.7, 0.5, 0.9, 0.6, 0.35, 0.75)):
        d.rectangle([(58 + i * 17) * k, (122 - 60 * v) * k, (68 + i * 17) * k, 122 * k], fill=(92, 236, 220))

    for i in range(3):
        d.ellipse([(212 + i * 28) * k, 56 * k, (230 + i * 28) * k, 74 * k], fill=[(255, 96, 76), (255, 196, 90), (110, 240, 140)][i])

    for i in range(6):
        d.rounded_rectangle([60 * k, (164 + i * 20) * k, 200 * k, (174 + i * 20) * k], 4 * k, fill=(44, 48, 58))

    d.rounded_rectangle([232 * k, 180 * k, 262 * k, 260 * k], 6 * k, fill=(58, 62, 74))
    d.rounded_rectangle([226 * k, 200 * k, 268 * k, 220 * k], 6 * k, fill=(196, 92, 56))
    b = down(im, 320, 320)
    out[512:832, 704:1024, :3] = b * (0.75 + 0.5 * (base[512:832, 704:1024] / 0.68 - 0.5))
    out[512:832, 704:1024, 3] = ((b.max(2) - b.min(2) > 0.35) & (b.max(2) > 0.85)) * 0.8
    out[736:1024, 0:384, :3] = room(384, 288, 77, (236, 178, 108), (120, 78, 54), ["kitchen", "boxes", "lamp"])
    out[736:1024, 0:384, 3] = np.clip(0.25 + 0.6 * out[736:1024, 0:384, :3].max(2), 0, 1)
    s = shelves(640, 192, 2, 73, (70, 170, 170), (40, 62, 74), 5)
    out[832:1024, 384:1024, :3] = s
    out[832:1024, 384:1024, 3] = np.clip(0.2 + 0.5 * s.max(2), 0, 1)

    return pack(out, 0.45, h, 0.7)


def lights():
    out = np.zeros((N, N, 4))
    v = (L.Y * 8) % 1
    row = np.floor(L.Y * 8).astype(int)
    tone = np.array([np.asarray(signs.COLOURS[n], float) / 255 for n in signs.COLOURS])[row]
    c = np.exp(-(((v - 0.5) / 0.20) ** 2))
    tick = 1 - 0.10 * (np.abs((L.X * 8) % 1 - 0.5) > 0.485)
    out[..., :3] = (tone * 0.98 + (1 - tone) * (0.26 * c ** 3)[..., None]) * (0.80 + 0.20 * c)[..., None] * tick[..., None]
    out[..., 3] = (0.80 + 0.20 * c) * tick

    return pack(out, 0.3)


def doors():
    out = np.zeros((N, N, 4))
    paint, plate = L.paint(), L.rivets()
    base = paint[0][..., :3].astype(float) / 255
    out[..., :3] = base * 0.5
    h = np.zeros((N, N))

    for i, tone in enumerate(((0.52, 0.66, 0.72), (0.80, 0.52, 0.40))):
        x0 = i * 384
        y, x = np.mgrid[0:832, 0:384].astype(float)
        a = base[0:832, x0 : x0 + 384] * np.asarray(tone)
        g = np.zeros((832, 384))

        def slab(rx0, ry0, rx1, ry1, up, cut=26):
            q = np.minimum(np.minimum(x - rx0, rx1 - x), np.minimum(y - ry0, ry1 - y))
            q = np.minimum(q, ((x - rx0) + (y - ry0) - cut) * 0.707)
            q = np.minimum(q, ((rx1 - x) + (ry1 - y) - cut) * 0.707)
            g[:] += up * L.step(-3, 5, q)

            return q

        shade = np.ones((832, 384))

        for r in (((34, 40, 350, 250), (34, 290, 350, 520), (34, 560, 350, 792)) if i == 0 else ((34, 40, 180, 792), (204, 40, 350, 480), (204, 520, 350, 792))):
            q = slab(*r, 1.0)
            shade *= 1 - 0.42 * np.exp(-((np.minimum(q, 0) / 7) ** 2)) * (q < 2)
            shade *= 1 + 0.12 * np.exp(-(((q - 5) / 4) ** 2))

        a = a * shade[..., None]
        win = (60, 70, 324, 220) if i == 0 else (228, 80, 326, 300)
        q = np.minimum(np.minimum(x - win[0], win[2] - x), np.minimum(y - win[1], win[3] - y))
        inside = L.step(-2, 2, q)[..., None]
        glasscol = np.array([0.12, 0.17, 0.22]) + 0.08 * (((x + y * 0.6) % 160) < 40)[..., None]
        glow = np.zeros((832, 384))

        if i == 1:
            glasscol = np.array([0.98, 0.64, 0.32]) * (0.6 + 0.4 * np.exp(-(((y - 190) / 90) ** 2)))[..., None]
            glow = inside[..., 0] * 0.6

        a = a * (1 - inside) + glasscol * inside
        a *= (1 - 0.35 * np.clip((y - 640) / 190, 0, 1) * (0.7 + 0.3 * np.sin(x * 0.05)))[..., None]
        hx = 326 if i == 0 else 190
        handle = (np.abs(x - hx) < 9) & (np.abs(y - 430) < 62)
        a = np.where(handle[..., None], np.array([0.72, 0.73, 0.76]) * (1.1 - np.abs(x - hx + 3) / 16)[..., None], a)
        g += handle * 1.5
        out[0:832, x0 : x0 + 384, :3] = a
        out[0:832, x0 : x0 + 384, 3] = glow
        h[0:832, x0 : x0 + 384] = g

    y, x = np.mgrid[0:256, 0:256].astype(float)
    p = plate[0][0:512, 0:512, :3].reshape(256, 2, 256, 2, 3).mean((1, 3)) / 255 * np.array([0.80, 0.78, 0.76])
    q = np.minimum(np.minimum(x, 255 - x), np.minimum(y, 255 - y))
    p *= (1 - 0.6 * np.exp(-(((q - 26) / 4) ** 2)))[..., None]
    r = np.hypot(x - 128, y - 128)
    p = np.where(((r > 34) & (r < 46))[..., None], np.array([0.72, 0.60, 0.30]) * (1.15 - y / 400)[..., None], p)
    p *= (1 - 0.4 * np.exp(-(((r - 50) / 5) ** 2)) * (y > 128))[..., None]
    out[0:256, 768:1024, :3] = p
    s = shelves(256, 512, 5, 91, (54, 58, 74), (72, 78, 92), 1) * 0.8
    out[256:768, 768:1024, :3] = s
    y, x = np.mgrid[0:192, 0:1024].astype(float)
    b = base[832:1024] * np.array([0.40, 0.42, 0.50])
    t = (x / 128) % 1
    b *= (1 - 0.35 * np.exp(-(((np.abs(t - 0.5) - 0.48) / 0.02) ** 2)))[..., None]
    lamp = np.exp(-((np.maximum(np.hypot((t - 0.5) * 128, (y - 96)) - 20, 0) / 3) ** 2))
    b = b * (1 - lamp[..., None]) + np.array([1.0, 0.86, 0.62]) * lamp[..., None]
    out[832:1024, :, :3] = b
    out[832:1024, :, 3] = lamp

    return pack(out, 0.55, h, 0.7)


def shop():
    out = np.zeros((N, N, 4))
    im, d = canvas(N, 640, (232, 178, 112))
    W, H = im.size
    d.polygon([(0, 0), (W, 0), (W * 0.86, H * 0.12), (W * 0.14, H * 0.12)], fill=(120, 88, 66))
    d.polygon([(0, H), (W, H), (W * 0.86, H * 0.80), (W * 0.14, H * 0.80)], fill=(112, 84, 70))
    d.polygon([(0, 0), (W * 0.14, H * 0.12), (W * 0.14, H * 0.80), (0, H)], fill=(176, 126, 80))
    d.polygon([(W, 0), (W * 0.86, H * 0.12), (W * 0.86, H * 0.80), (W, H)], fill=(190, 138, 88))

    for i in range(5):
        x0, x1 = W * (0.20 + i * 0.13), W * (0.29 + i * 0.13)
        d.polygon([(x0, H * 0.05), (x1, H * 0.05), (x1 - 4, H * 0.075), (x0 + 4, H * 0.075)], fill=(255, 244, 214))

    a = down(im, N, 640)
    s = shelves(640, 380, 5, 111, (226, 176, 112), (110, 74, 54), 5)
    a[92:472, 192:832] = s
    s2 = shelves(420, 150, 2, 112, (170, 214, 204), (74, 92, 100), 3)
    y0 = 430
    a[y0 : y0 + 150, 90:510] = s2
    a[y0 - 16 : y0, 80:520] = np.array([0.42, 0.30, 0.24])
    a[y0 + 150 : y0 + 176, 80:520] = np.array([0.26, 0.20, 0.18])
    im, d = canvas(300, 190, (150, 96, 62))
    rng = random.Random(9)

    for r in range(3):
        for c in range(9):
            t = rng.choice([(226, 112, 58), (232, 184, 76), (146, 176, 84), (196, 74, 66)])
            cx, cy = 36 + c * 64 + (r % 2) * 30, 60 + r * 100
            d.ellipse([cx - 34, cy - 30, cx + 34, cy + 34], fill=tuple(int(k * 0.72) for k in t))
            d.ellipse([cx - 30, cy - 30, cx + 28, cy + 24], fill=t)
            d.ellipse([cx - 16, cy - 20, cx - 2, cy - 8], fill=tuple(min(255, int(k * 1.3)) for k in t))

        d.rectangle([0, 96 + r * 100, 600, 116 + r * 100], fill=(96, 62, 44))

    a[y0 - 10 : y0 + 180, 600:900] = down(im, 300, 190)
    y, x = np.mgrid[0:640, 0:N] / 640
    a = a * (1.10 - 0.45 * y)[..., None] * (0.72 + 0.34 * soft(N, 640, 0.5, 0.3, 0.55, 0.7))[..., None]
    out[0:640, :, :3] = a
    out[0:640, :, 3] = np.clip(0.12 + 0.55 * a.max(2), 0, 1)
    t = room(512, 384, 501, (236, 168, 98), (120, 76, 54), ["shelf", "frames", "pendants", "bar"]) * (0.66 + 0.5 * soft(512, 384, 0.5, 0.35, 0.5, 0.5))[..., None]
    out[640:1024, 0:512, :3] = t
    out[640:1024, 0:512, 3] = np.clip(0.20 + 0.65 * t.max(2), 0, 1)
    t = room(512, 384, 502, (150, 178, 186), (66, 78, 92), [])
    im, d = canvas(512, 384, (0, 0, 0))

    for i in range(4):
        d.rounded_rectangle([(70 + i * 100) * 2, 210 * 2, (150 + i * 100) * 2, 310 * 2], 16, fill=(196, 92, 70))
        d.rounded_rectangle([(70 + i * 100) * 2, 290 * 2, (150 + i * 100) * 2, 330 * 2], 16, fill=(150, 66, 56))
        d.line([((60 + i * 110) * 2, 0), ((60 + i * 110) * 2, 384 * 2)], fill=(210, 220, 228), width=8)

    o = down(im, 512, 384)
    t = np.where((o.max(2) > 0.05)[..., None], o, t)
    out[640:1024, 512:1024, :3] = t
    out[640:1024, 512:1024, 3] = 0.30 + 0.45 * t.max(2)

    return pack(out, 0.4)


PICTURES = [windows, skyline, sign_sheet(signs.SHEETS[0]), sign_sheet(signs.SHEETS[1]), machines, lights, doors, sign_sheet(signs.SHEETS[2]), shop]
