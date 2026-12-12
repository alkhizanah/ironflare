import io
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

source = Path(os.environ.get("NEAR_SRC", os.path.expanduser("~/.cache/df-patches/race/near")))
out = Path(__file__).resolve().parents[3] / "src/client/assets/tracks/near"
rng = np.random.default_rng(11)


def load(name, size):
    im = Image.open(source / "tex" / f"{name}.jpg").convert("RGB").resize((size, size), Image.LANCZOS)

    return np.asarray(im, np.float32) / 255


def noise(size, cell, seed):
    r = np.random.default_rng(seed)
    n = max(1, size // cell)
    base = r.random((n, n)).astype(np.float32)
    tiled = np.tile(base, (3, 3))
    im = Image.fromarray(tiled, mode="F").resize((size * 3, size * 3), Image.BICUBIC)

    return np.asarray(im, np.float32)[size : size * 2, size : size * 2]


def fbm(size, cells, seed):
    total = np.zeros((size, size), np.float32)
    weight = 0.0

    for k, c in enumerate(cells):
        w = 0.6**k
        total += noise(size, c, seed + k) * w
        weight += w

    return total / weight


def detail(rgb, saturation=1.0, contrast=1.0, sharpen=0.6):
    lum = rgb @ np.array([0.3, 0.59, 0.11], np.float32)
    rgb = lum[..., None] + (rgb - lum[..., None]) * saturation
    flat = np.asarray(Image.fromarray((lum * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rgb.shape[0] / 12)), np.float32) / 255
    rgb = rgb - (flat - flat.mean())[..., None] * 0.7
    mean = rgb.reshape(-1, 3).mean(0)
    rel = rgb / np.maximum(mean, 0.02)
    rel = 1 + (rel - 1) * contrast

    if sharpen > 0:
        im = Image.fromarray(np.clip(rel * 128, 0, 255).astype(np.uint8))
        blurred = np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 128
        rel = rel + (rel - blurred) * sharpen

    return np.clip(rel * 0.5, 0, 1)


def grey(v):
    return np.repeat(np.clip(v, 0, 1)[..., None], 3, 2)


def paint(size):
    grain = fbm(size, [3, 8, 32], 21)
    chips = fbm(size, [6, 24, 96], 31)
    v = 0.52 + (grain - 0.5) * 0.22 + (fbm(size, [64, 128], 41) - 0.5) * 0.12
    v = np.where(chips < 0.33, v * 0.72, v)

    return grey(v)


def rubber(size):
    v = 0.5 + (fbm(size, [3, 6, 40], 51) - 0.5) * 0.3
    y = np.arange(size)[:, None] / size
    x = np.arange(size)[None, :] / size
    groove = (np.abs((y * 4) % 1 - 0.5) < 0.05) | (np.abs((x * 24 + y * 8) % 1 - 0.5) < 0.07) & (np.abs((y * 4) % 1 - 0.5) < 0.28)
    v = np.where(groove, v * 0.62, v)
    v *= 1 + 0.25 * np.exp(-(((y * 4) % 1 - 0.12) / 0.08) ** 2)

    return grey(v)


def galvanized(size):
    streak = noise(size, 4, 61)
    streak = np.asarray(Image.fromarray(streak, mode="F").resize((size, size // 16), Image.BOX).resize((size, size), Image.BICUBIC), np.float32)
    v = 0.5 + (fbm(size, [4, 12, 48], 62) - 0.5) * 0.28 + (streak - 0.5) * 0.18
    v *= 1 - 0.3 * np.clip(fbm(size, [32, 96], 63) - 0.62, 0, 1) * 3

    return np.clip(np.stack([v, v * 1.005, v * 1.02], -1), 0, 1)


def windows(size):
    im = np.zeros((size, size, 3), np.float32)
    y = np.arange(size)[:, None] / size
    x = np.arange(size)[None, :] / size
    wx = (x * 4) % 1
    sky = np.array([0.55, 0.68, 0.82]) + (np.array([0.16, 0.2, 0.24]) - np.array([0.55, 0.68, 0.82])) * np.clip(y * 1.4 - 0.1, 0, 1)[..., None]
    im[:] = sky
    streak = np.exp(-(((x * 4 + y * 1.6) % 2.0 - 0.7) / 0.18) ** 2)
    im += streak[..., None] * 0.14
    shade = (fbm(size, [32, 128], 71) - 0.5) * 0.18
    im += shade[..., None]
    frame = (wx < 0.045) | (wx > 0.955) | (y < 0.07) | (y > 0.93) | (np.abs(y - 0.36) < 0.012)
    im = np.where(frame[..., None], np.array([0.78, 0.8, 0.82]) * (1 + (fbm(size, [2, 8], 72)[..., None] - 0.5) * 0.12), im)
    edge = ((wx >= 0.045) & (wx < 0.075)) | ((y >= 0.07) & (y < 0.1))
    im = np.where(edge[..., None], im * 0.55, im)

    return np.clip(im, 0, 1)


def seats(size):
    base = np.zeros((size, size, 3), np.float32) + 0.2
    pil = Image.fromarray((base * 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    step = size // 8

    for row in range(4):
        y0 = row * size // 4
        d.rectangle([0, y0, size, y0 + size // 4], fill=(96, 96, 92))
        d.rectangle([0, y0 + size // 4 - 14, size, y0 + size // 4], fill=(52, 52, 50))

        for col in range(8):
            x0 = col * step + 8
            shade = int(rng.integers(-14, 14))
            d.rounded_rectangle([x0, y0 + 14, x0 + step - 16, y0 + 74], radius=10, fill=(188 + shade, 188 + shade, 188 + shade))
            d.rounded_rectangle([x0 + 4, y0 + 18, x0 + step - 20, y0 + 30], radius=5, fill=(228 + shade, 228 + shade, 228 + shade))
            d.rectangle([x0 + 4, y0 + 76, x0 + step - 20, y0 + 96], fill=(140 + shade, 140 + shade, 140 + shade))

    v = np.asarray(pil, np.float32) / 255
    v *= 1 + (fbm(size, [3, 24], 81)[..., None] - 0.5) * 0.2

    return np.clip(v, 0, 1)


def banner(size):
    im = Image.new("RGB", (size, size), (225, 225, 220))
    d = ImageDraw.Draw(im)
    c = size // 16

    for j in range(4):
        for i in range(16):
            if (i + j) % 2 == 0:
                d.rectangle([i * c, j * c, (i + 1) * c, (j + 1) * c], fill=(18, 18, 20))

    d.rectangle([0, size // 4, size, size // 2], fill=(18, 52, 104))
    d.rectangle([0, size // 4 + 10, size, size // 4 + 20], fill=(226, 228, 230))
    d.rectangle([0, size // 2 - 40, size, size // 2 - 22], fill=(226, 228, 230))
    d.rectangle([0, size // 2 - 22, size, size // 2 - 8], fill=(236, 128, 28))

    for k, colour in enumerate(((236, 128, 28), (226, 228, 230), (170, 34, 28))):
        x = size // 10 + k * 34
        d.polygon([(x, size // 2 - 40), (x + 22, size // 2 - 40), (x + 66, size // 4 + 20), (x + 44, size // 4 + 20)], fill=colour)

    d.rectangle([0, size // 2, size, size * 3 // 4], fill=(170, 34, 28))
    d.rectangle([0, size // 2 + 40, size, size // 2 + 56], fill=(232, 228, 220))
    d.rectangle([0, size // 2 + 76, size, size // 2 + 88], fill=(232, 228, 220))

    for i in range(5):
        cx = size * (2 * i + 1) // 10
        cy = size * 7 // 8
        d.rectangle([cx - 51, size * 3 // 4, cx + 51, size], fill=(12, 12, 14))
        d.ellipse([cx - 36, cy - 36, cx + 36, cy + 36], fill=(120, 8, 4))
        d.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], fill=(196, 14, 8))
        d.ellipse([cx - 14, cy - 20, cx + 2, cy - 6], fill=(228, 70, 48))

    v = np.asarray(im, np.float32) / 255
    v *= 1 + (fbm(size, [4, 48], 91)[..., None] - 0.5) * 0.14
    y = np.arange(size)[:, None] / size
    x = np.arange(size)[None, :] / size
    band = (y * 4) % 1
    boards = ((y >= 0.25) & (y < 0.75)).astype(np.float32)
    lum = v @ np.array([0.3, 0.59, 0.11], np.float32)
    v = lum[..., None] + (v - lum[..., None]) * (1 - 0.14 * boards)[..., None]
    v = v * (1 - 0.07 * boards[..., None]) + (0.035 * (1 - band) * boards)[..., None]
    streak = np.clip((fbm(size, [2, 6, 64], 93) - 0.55) * 2.2, 0, 1) * (1 - band) ** 2.2 * boards
    v *= 1 - 0.22 * streak[..., None] * np.array([1.0, 1.05, 1.15])
    seam = (np.abs((x * 8) % 1 - 0.5) > 0.494) & (boards > 0)
    v[seam] *= 0.78
    edge = np.minimum(band, 1 - band)
    v *= (1 - boards * (0.18 - 0.18 * np.clip(edge / 0.06, 0, 1)))[..., None]
    speck = fbm(size, [1, 3], 95)
    v *= 1 - 0.18 * (np.clip((speck - 0.68) * 5, 0, 1) * (0.4 + 0.6 * boards))[..., None]

    return np.clip(v, 0, 1)


def fence(size):
    y = np.arange(size)[:, None] + 0.5
    x = np.arange(size)[None, :] + 0.5
    pitch = size / 10
    a = np.abs(((x + y) % pitch) - pitch / 2)
    b = np.abs(((x - y) % pitch) - pitch / 2)
    k = size / 512
    wire = np.maximum(np.clip(3.4 * k - (pitch / 2 - a), 0, 1), np.clip(3.4 * k - (pitch / 2 - b), 0, 1))
    cable = np.clip(6 * k - np.abs((y % (size / 2)) - 8 * k), 0, 1)
    alpha = np.maximum(wire, cable)
    v = 0.62 + (fbm(size, [4, 32], 95) - 0.5) * 0.3 + cable * 0.12

    return np.dstack([grey(v), alpha])


def birch(size):
    scale = 4
    im = Image.new("RGBA", (size * scale, size * scale), (120, 100, 92, 0))
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(5)

    def branch(x, y, angle, length, width, depth):
        if depth <= 0 or length < 6:
            return

        steps = 3

        for k in range(steps):
            angle += r.normal(0, 0.09)
            nx = x + np.sin(angle) * length / steps
            ny = y - np.cos(angle) * length / steps
            w = max(width * (1 - 0.25 * k / steps), 3)
            tone = int(r.integers(-10, 10))
            colour = (192 + tone, 190 + tone, 180 + tone, 255) if width > 16 else (98 + tone, 88 + tone, 76 + tone, 255)
            d.line([(x, y), (nx, ny)], fill=colour, width=int(w))
            x, y = nx, ny

            if depth > 1:
                for side in (-1, 1):
                    if r.random() < 0.75:
                        branch(x, y, angle + side * r.uniform(0.45, 1.0), length * r.uniform(0.45, 0.66), w * 0.52, depth - 1)

        branch(x, y, angle + r.normal(0, 0.2), length * 0.7, width * 0.6, depth - 1)

    s = size * scale
    branch(s / 2, s - 4, 0.0, s * 0.34, s * 0.032, 6)

    for _ in range(260):
        cy = r.uniform(s * 0.55, s * 0.97)
        cx = s / 2 + r.normal(0, s * 0.006)
        d.line([(cx - r.uniform(2, 14), cy), (cx + r.uniform(2, 14), cy + r.normal(0, 3))], fill=(52, 46, 42, 255), width=int(r.integers(3, 9)))

    return np.asarray(im.resize((size, size), Image.LANCZOS), np.float32) / 255


def forest(size):
    floor = detail(load("forest_ground_04_diff", size), 0.8, 1.0, 0.3)
    base = floor * np.array([0.40, 0.38, 0.22], np.float32) * 1.5
    sheet = Image.fromarray(np.clip(base * 255, 0, 255).astype(np.uint8)).convert("RGBA")
    branch = Image.open(source / "render" / "branch.png").convert("RGBA")
    r = np.random.default_rng(17)
    crowns = [(r.uniform(0, size), r.uniform(0, size), r.uniform(size / 22, size / 11)) for _ in range(330)]

    for x, y, radius in sorted(crowns, key=lambda c: c[2]):
        stamp = Image.new("RGBA", (int(radius * 3), int(radius * 3)), (0, 0, 0, 0))
        mid = stamp.size[0] // 2
        tone = r.uniform(0.75, 1.25)

        for tier, reach in enumerate((1.0, 0.72, 0.45)):
            piece = branch.resize((max(int(radius * reach * 0.85), 4), max(int(radius * reach), 4)), Image.LANCZOS)
            arr = np.asarray(piece, np.float32).copy()
            arr[..., :3] *= tone * (0.75 + 0.28 * tier)
            piece = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
            turn = r.uniform(0, 360)

            for k in range(8):
                arm = Image.new("RGBA", stamp.size, (0, 0, 0, 0))
                arm.paste(piece, (mid - piece.size[0] // 2, mid - piece.size[1]))
                stamp.alpha_composite(arm.rotate(turn + k * 45, Image.BICUBIC, center=(mid, mid)))

        shadow = Image.new("RGBA", stamp.size, (8, 10, 6, 0))
        shadow.putalpha(stamp.getchannel("A").point(lambda v: int(v * 0.6)))

        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                px, py = int(x + dx - mid), int(y + dy - mid)

                if px < size and py < size and px + stamp.size[0] > 0 and py + stamp.size[1] > 0:
                    for layer, offset in ((shadow, int(radius * 0.35)), (stamp, 0)):
                        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                        canvas.paste(layer, (px + offset, py + offset), layer)
                        sheet.alpha_composite(canvas)

    return sheet.convert("RGB")


def broad_forest(size):
    floor = detail(load("forest_ground_04_diff", size), 0.8, 1.0, 0.3)
    base = floor * np.array([0.26, 0.34, 0.13], np.float32) * 1.5
    sheet = Image.fromarray(np.clip(base * 255, 0, 255).astype(np.uint8)).convert("RGBA")
    crown = Image.open(source / "render" / "broad.png").convert("RGBA")
    r = np.random.default_rng(29)

    for _ in range(520):
        radius = r.uniform(size / 20, size / 10)
        piece = crown.crop((0, 0, crown.width, int(crown.height * 0.8))).resize((int(radius * 2), int(radius * 1.7)), Image.LANCZOS)
        arr = np.asarray(piece, np.float32).copy()
        arr[..., :3] *= r.uniform(0.7, 1.35) * np.array([r.uniform(0.9, 1.15), 1.0, r.uniform(0.8, 1.05)])
        piece = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").rotate(r.uniform(-180, 180), Image.BICUBIC, expand=True)
        shadow = Image.new("RGBA", piece.size, (6, 10, 4, 0))
        shadow.putalpha(piece.getchannel("A").point(lambda v: int(v * 0.65)))
        x, y = r.uniform(0, size), r.uniform(0, size)

        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                px, py = int(x + dx - piece.width / 2), int(y + dy - piece.height / 2)

                if px < size and py < size and px + piece.width > 0 and py + piece.height > 0:
                    for layer, offset in ((shadow, int(radius * 0.3)), (piece, 0)):
                        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                        canvas.paste(layer, (px + offset, py + offset), layer)
                        sheet.alpha_composite(canvas)

    return sheet.convert("RGB")


def decals(size):
    sheet = np.zeros((size, size, 4), np.float32)
    h = size // 4
    y = np.arange(h)[:, None] / h
    x = np.arange(size)[None, :] / size
    ends = np.clip(np.minimum(x, 1 - x) * 5, 0, 1)
    tread = fbm(size, [2, 5, 20], 101)[:h]
    lanes = np.exp(-(((y - 0.27) / 0.11) ** 2)) + np.exp(-(((y - 0.73) / 0.11) ** 2))
    fine = 0.75 + 0.25 * np.sin(y * h * 1.3)
    sheet[:h, :, :3] = 0.07
    sheet[:h, :, 3] = np.clip(lanes * ends * fine * (0.5 + tread), 0, 1) * 0.9
    n = fbm(size, [4, 16, 64], 103)[h : 2 * h]
    chips = fbm(size, [3, 12], 104)[h : 2 * h]
    sheet[h : 2 * h, :, :3] = grey(0.86 + (n - 0.5) * 0.3)
    sheet[h : 2 * h, :, 3] = np.where(chips < 0.3, 0.45, 0.97)
    half = size // 2
    qx = np.arange(half)[None, :] / half
    qy = np.arange(h)[:, None] / h
    wob = fbm(size, [16, 48], 105)[:h, :half]
    inside = (np.minimum(qx, 1 - qx) + (wob - 0.5) * 0.04 > 0.04) & (np.minimum(qy, 1 - qy) + (wob - 0.5) * 0.08 > 0.08)
    seam = inside & ((np.minimum(qx, 1 - qx) + (wob - 0.5) * 0.04 < 0.05) | (np.minimum(qy, 1 - qy) + (wob - 0.5) * 0.08 < 0.1))
    asphalt = detail(load("asphalt_pit_lane_diff", size), 0.2, 1.4)[2 * h : 3 * h, :half]
    sheet[2 * h : 3 * h, :half, :3] = np.where(seam[..., None], asphalt * 0.55, asphalt)
    sheet[2 * h : 3 * h, :half, 3] = np.where(inside, 0.92, 0)
    crack = Image.new("L", (half * 2, h * 2), 0)
    d = ImageDraw.Draw(crack)
    r = np.random.default_rng(9)

    for line in range(3):
        px, py = 20.0, h * (0.5 + line * 0.5)

        while px < half * 2 - 20:
            nx = px + r.uniform(8, 22)
            ny = np.clip(py + r.normal(0, 11), 12, h * 2 - 12)
            d.line([(px, py), (nx, ny)], fill=255, width=int(r.integers(2, 5)))

            if r.random() < 0.12:
                d.line([(nx, ny), (nx + r.uniform(-20, 40), ny + r.uniform(-60, 60))], fill=170, width=2)

            px, py = nx, ny

    cm = np.asarray(crack.resize((half, h), Image.LANCZOS), np.float32) / 255
    sheet[2 * h : 3 * h, half:, :3] = 0.08
    sheet[2 * h : 3 * h, half:, 3] = cm * 0.92
    gy = np.arange(h)[:, None] / h
    gx = np.arange(h)[None, :] / h
    frame = (np.minimum(gx, 1 - gx) < 0.1) | (np.minimum(gy, 1 - gy) < 0.1)
    slot = (~frame) & (np.abs((gx * 7) % 1 - 0.5) < 0.24)
    metal = 0.34 + (fbm(size, [3, 10], 107)[:h, :h] - 0.5) * 0.2
    sheet[3 * h :, :h, :3] = grey(np.where(slot, 0.04, np.where(frame, metal * 1.25, metal)))
    sheet[3 * h :, :h, 3] = 1
    sx = np.arange(h)[None, :] / h - 0.5
    sy = np.arange(h)[:, None] / h - 0.5
    blot = fbm(size, [8, 24, 64], 109)[:h, :h]
    stain = np.clip((0.42 - np.sqrt(sx**2 + sy**2) + (blot - 0.5) * 0.45) * 4, 0, 1)
    sheet[3 * h :, h : 2 * h, :3] = 0.07
    sheet[3 * h :, h : 2 * h, 3] = stain * 0.7
    sheet[3 * h :, 2 * h : 3 * h, :3] = grey(0.9 + (fbm(size, [4, 16], 111)[:h, :h] - 0.5) * 0.2)
    cy_ = (np.arange(h)[:, None] * 4 // h + np.arange(h)[None, :] * 4 // h) % 2
    sheet[3 * h :, 2 * h : 3 * h, :3] = np.where(cy_[..., None] == 0, 0.04, sheet[3 * h :, 2 * h : 3 * h, :3])
    sheet[3 * h :, 2 * h : 3 * h, 3] = 0.96

    return sheet


def bleed(rgba):
    rgb = rgba[..., :3].copy()
    a = rgba[..., 3]
    filled = (a > 0.35).astype(np.float32)
    colour = rgb * filled[..., None]
    result = rgb.copy()
    known = filled > 0

    for radius in (2, 4, 8, 16, 48):
        blur = ImageFilter.GaussianBlur(radius)
        w = np.asarray(Image.fromarray((filled * 255).astype(np.uint8)).filter(blur), np.float32) / 255
        c = np.asarray(Image.fromarray(np.clip(colour * 255, 0, 255).astype(np.uint8)).filter(blur), np.float32) / 255
        ok = (~known) & (w > 0.01)
        result[ok] = c[ok] / w[ok][:, None]
        known |= ok

    result[~known] = rgb[filled > 0].mean(0) if filled.any() else 0.5

    return np.dstack([np.clip(result, 0, 1), a])


def write(name, data, cover=False):
    alpha = data.shape[2] == 4

    if alpha:
        data = bleed(data)

    im = Image.fromarray(np.clip(data * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA" if alpha else "RGB")

    if alpha:
        im.save(out / f"{name}.png", optimize=True)
    else:
        im.save(out / f"{name}.jpg", quality=92)

    chain = []
    level = im
    target = (np.asarray(im)[..., 3] > 127).mean() if alpha else 0

    while True:
        px = level.convert("RGBA")

        if cover and chain:
            a = np.asarray(px)[..., 3].astype(np.float32)
            lo, hi = 0.5, 6.0

            for _ in range(18):
                mid = (lo + hi) / 2

                if (a * mid > 127).mean() < target:
                    lo = mid
                else:
                    hi = mid

            arr = np.asarray(px).copy()
            arr[..., 3] = np.clip(a * lo, 0, 255)
            px = Image.fromarray(arr, "RGBA")

        pack = etcpak.compress_etc2_rgba if alpha else etcpak.compress_etc2_rgb
        chain.append(pack(px.tobytes(), px.size[0], px.size[1]))

        if px.size[0] <= 4:
            break

        w, h = level.size[0] // 2, level.size[1] // 2

        if alpha:
            channels = [c.resize((w, h), Image.BOX) for c in level.split()]
            level = Image.merge("RGBA", channels)
        else:
            level = level.resize((w, h), Image.BOX)

    blob = bytearray(b"DFE2")
    blob += struct.pack("<HHBB", im.size[0], im.size[1], len(chain), 1 if alpha else 0)

    for c in chain:
        blob += struct.pack("<I", len(c)) + c

    (out / f"{name}.etc").write_bytes(blob)


def main():
    out.mkdir(parents=True, exist_ok=True)
    big = 1024
    small = 512
    ground = [
        detail(load("asphalt_pit_lane_diff", big), 0.18, 1.55, 0.7),
        load("asphalt_pit_lane_nor", big),
        detail(load("leafy_grass_diff", big), 0.85, 1.15),
        detail(load("forest_ground_04_diff", big), 0.8, 1.1),
        detail(load("gravelly_sand_diff", big), 0.6, 1.35),
        paint(big),
        detail(load("rock_face_03_diff", big), 0.55, 1.35),
        detail(load("concrete_floor_worn_001_diff", big), 0.3, 1.2),
    ]
    solid = [
        detail(load("concrete_wall_008_diff", small), 0.4, 1.5),
        paint(small),
        galvanized(small),
        rubber(small),
        detail(load("box_profile_metal_sheet_diff", small), 0.0, 1.0),
        windows(small),
        seats(small),
        detail(load("pine_bark_diff", small), 0.5, 1.2),
        banner(small),
    ]

    for i, data in enumerate(ground):
        write(f"g{i}", data)

    for i, data in enumerate(solid):
        write(f"s{i}", data)

    foliage = {}

    for k, name in ((0, "branch"), (1, "spruce"), (3, "shrub"), (6, "broad")):
        path = source / "render" / f"{name}.png"
        foliage[k] = np.asarray(Image.open(path).convert("RGBA").resize((big, big), Image.LANCZOS), np.float32) / 255

    foliage[2] = birch(big)
    foliage[4] = fence(big)
    foliage[5] = decals(big)
    forest(big).save(source / "render" / "canopy_tile.png")
    broad_forest(big).save(source / "render" / "canopy_broad.png")

    for i in range(7):
        write(f"a{i}", foliage[i], cover=i != 5)

    print("textures", sum(os.path.getsize(p) for p in out.glob("*.etc")) / 1e6, "MB etc")


if __name__ == "__main__":
    main()
