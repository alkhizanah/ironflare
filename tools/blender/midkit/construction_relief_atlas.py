import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from construction_cargo import site_panels, surface_relief, write_etc

PAINTS = ((216, 60, 28), (54, 142, 80), (34, 114, 178))
RUST = np.array([96, 58, 40.0])
OCHRE = np.array([142, 88, 54.0])
DUST = np.array([150, 138, 118.0])
SCALE = 4
SIZE = 2
MARKS = (("IFLU 142805 6", "22G1"), ("IFLU 263934 1", "22G1"), ("IFLU 687230 3", "22G1"))


def field(shape, size, key, stretch=(1.0, 1.0)):
    rng = np.random.default_rng(key)
    fy = np.fft.fftfreq(shape[0])[:, None] * size * stretch[0]
    fx = np.fft.fftfreq(shape[1])[None] * size * stretch[1]
    keep = np.exp(-(fx * fx + fy * fy) * 5)
    out = np.real(np.fft.ifft2(np.fft.fft2(rng.normal(size=shape)) * keep))

    return (out - out.mean()) / out.std()


def rough(shape, size, key, stretch=(1.0, 1.0)):
    return (field(shape, size, key, stretch) + 0.6 * field(shape, size / 2.3, key + 1, stretch) + 0.36 * field(shape, size / 5.3, key + 2, stretch)) / 1.22


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def blend(data, colour, amount):
    return data + (colour - data) * np.clip(amount, 0, 1)[..., None]


def runs(mask, reach):
    out = np.zeros_like(mask)
    held = np.zeros(mask.shape[1])
    decay = np.exp(-1 / reach)

    for y in range(mask.shape[0]):
        held = np.maximum(mask[y], held * decay)
        out[y] = held

    return out


def stencil(size, words):
    ink = Image.new("L", (size[1], size[0]))
    draw = ImageDraw.Draw(ink)

    for x, y, height, text in words:
        draw.text((x * SCALE, y * SCALE), text, font=ImageFont.load_default(size=height * SCALE), fill=255)

    return np.asarray(ink) / 255


def plate(data, x, y, left, top, wide, high, key):
    inside = (np.abs(x - left - wide / 2) < wide / 2) & (np.abs(y - top - high / 2) < high / 2)
    rows = ((y - top) % 1.6 < 0.7) & (np.abs(x - left - wide / 2) < wide / 2 - 1) & (field(x.shape, 3, key, (4, 1)) > -0.4)
    data[inside] = np.array([186, 186, 178.0])
    data[inside & rows] = np.array([84, 86, 86.0])


def panel(rgb, width, pitch, start, key, door, marks):
    w, h = width * SCALE, 118 * SCALE
    size = (h, w)
    y, x = np.mgrid[:h, :w] / SCALE
    phase = ((x - start) / pitch) % 1
    low = np.interp(phase, [0, 0.13, 0.27, 0.48, 0.63, 0.78, 1], [0, 0, 1, 1, 0, 0, 0])
    bright = np.interp(phase, [0, 0.1, 0.2, 0.3, 0.46, 0.55, 0.66, 0.8, 1], [1, 0.98, 0.62, 0.72, 0.84, 1.17, 1.09, 1, 1])
    top, foot = y, 117 - y
    fade = np.clip(0.5 + 0.2 * rough(size, 90, key, (0.35, 1)), 0, 1)
    data = np.asarray(rgb, float)[None, None] * bright[..., None]
    data = data * (0.965 + 0.06 * fade)[..., None]
    grey = data.mean(2, keepdims=True)
    data += (grey * 1.12 - data) * (0.1 + 0.18 * fade)[..., None]
    sheet = np.floor((x - start) / (pitch * 3.0))
    step = np.random.default_rng(key + 7).uniform(0.93, 1.06, 40)
    data *= step[sheet.astype(int) % 40][..., None]
    seam = np.minimum((x - start) % (pitch * 3.0), pitch * 3.0 - (x - start) % (pitch * 3.0))
    data *= (1 - 0.3 * np.exp(-((seam / 0.7) ** 2)))[..., None]
    grime = ramp(rough(size, 60, key + 11, (7.0, 1.0)), 0.1, 1.9)
    data = blend(data, np.array([58, 54, 48.0]), grime * (0.12 + 0.26 * low) * np.exp(-top / 70))
    data = blend(data, DUST, ramp(-foot + 9 * rough(size, 90, key + 13), -24, 2) * 0.4 * (0.6 + 0.4 * low))
    code, kind = marks
    words = ((92, 10, 8, code), (110, 20, 6, kind)) if door else ((196, 12, 11, code), (258, 25, 8, kind))
    ink = stencil(size, words) * ramp(field(size, 5, key + 47) + 0.5 * field(size, 24, key + 48), -1.5, -0.9)
    data = blend(data, np.array([214, 212, 200.0]) * bright[..., None], ink * 0.9)

    if door:
        plate(data, x, y, 20, 62, 17, 13, key + 51)

    scratch = np.zeros(size)
    rng = np.random.default_rng(key + 19)

    for _ in range(26 if door else 60):
        cy, cx = rng.uniform(16, 108), rng.uniform(0, width)
        reach, tilt = rng.uniform(5, 34), rng.uniform(-0.12, 0.12)
        line = np.exp(-(((y - cy - tilt * (x - cx)) / rng.uniform(0.12, 0.4)) ** 2)) * (np.abs(x - cx) < reach)
        scratch = np.maximum(scratch, line * (1 - 0.8 * low) * rng.uniform(0.3, 0.9))

    data = blend(data, np.asarray(rgb) * 0.5 + 92, scratch * ramp(field(size, 9, key + 23), -0.6, 0.6) * 0.55)
    ledge = np.exp(-top / 7) + 1.25 * np.exp(-foot / 9)
    spots = rough(size, 15, key + 29) - 0.35 + 1.75 * ledge + 0.36 * np.exp(-((phase - 0.62) / 0.07) ** 2) + 0.22 * np.exp(-((seam / 1.4) ** 2))
    halo, core = ramp(spots, 1.75, 2.2), ramp(spots, 2.2, 2.45)
    drip = runs(core * ramp(field(size, 7, key + 31, (5, 1)), 0.0, 1.0), 15 * SCALE)
    data = blend(data, OCHRE, drip * 0.5)
    data = blend(data, OCHRE * 0.86, halo * 0.6)
    pit = 0.86 + 0.12 * field(size, 12, key + 37)
    data = blend(data, RUST * pit[..., None], core * 0.92)
    lip = np.clip(np.roll(core, 2, 0) - core, 0, 1)
    data = blend(data, np.asarray(rgb) * 0.55 + 96, lip * 0.45)
    contact = np.exp(-np.maximum(0, np.minimum(top - 6, foot - 6)) / 3.0)
    data *= (1 - 0.42 * contact)[..., None]

    for bx in ((14, 300) if not door else (8, 142)):
        hole = (np.abs(x - bx - 6) < 6.5) & (np.abs(y - 21) < 4)
        slat = 0.6 + 0.4 * ((y * 0.5) % 1)
        data[hole] = (np.asarray(rgb) * 0.8)[None] * slat[hole][:, None]

    for px, py, pw, ph, lift in ((206, 20, 74, 14, 1.1), (62, 60, 40, 30, 0.93)) if not door else ((92, 22, 34, 16, 1.1),):
        edge = np.minimum(pw / 2 - np.abs(x - px - pw / 2), ph / 2 - np.abs(y - py - ph / 2)) + 0.5 * field(size, 14, key + 41)
        amount = ramp(edge, -0.4, 0.6) * (1 - core)
        data *= (1 + (lift - 1) * amount)[..., None]

    if door:
        for cx, gain in ((76.5, 0.55), (78.5, 0.34), (80.5, 0.5), (82.5, 1.18)):
            data *= (1 + (gain - 1) * np.exp(-(((x - cx) / 0.8) ** 2)))[..., None]

        for cy in (18, 45, 72, 99):
            for cx in (3, 158):
                data = blend(data, np.array([58, 56, 52.0]), (ramp(3.2 - np.abs(x - cx), 0, 0.6) * ramp(3.6 - np.abs(y - cy), 0, 0.6)) * 0.8)

    image = Image.fromarray(np.clip(data, 0, 255).astype("u1")).resize((width * SIZE, 118 * SIZE), Image.Resampling.LANCZOS)

    return np.asarray(image)


def ply():
    size = (118 * SCALE, 230 * SCALE)
    y, x = np.mgrid[:size[0], :size[1]] / SCALE
    rng = np.random.default_rng(311)
    grain = x + 1.9 * field(size, 150, 312, (4, 1)) + 0.7 * field(size, 50, 313, (3, 1))
    knots = np.zeros(size)

    for _ in range(15):
        cx, cy, r = rng.uniform(0, 230), rng.uniform(0, 118), rng.uniform(1.2, 2.8)
        d = np.hypot((x - cx) * 1.7, y - cy)
        grain += 2.6 * (x - cx) * np.exp(-d / (r * 3.0)) * 0.5
        knots += np.exp(-((d / r) ** 2)) * rng.uniform(0.6, 1) + 0.35 * np.exp(-(((d - r * 1.6) / 0.6) ** 2))

    band = 0.5 + 0.5 * np.sin(grain * 1.05 + 1.6 * np.sin(grain * 0.21))
    fibre = field(size, 6, 318, (9, 1))
    leaf = np.floor(x / 57.5).astype(int)
    tint = np.array([[214, 178, 132], [196, 164, 124], [206, 166, 116], [186, 160, 126.0]])[np.clip(leaf, 0, 3)]
    data = tint * (0.91 + 0.07 * band + 0.05 * fibre)[..., None]
    silver = ramp(rough(size, 120, 319) + (y - 60) / 60, 0.2, 1.8)
    data = blend(data, np.array([150, 144, 134.0]), silver * 0.5)
    data = blend(data, np.array([98, 64, 40.0]), knots * 0.8)
    split = ramp(field(size, 8, 323, (12, 1)), 2.2, 3.0)
    data = blend(data, np.array([92, 68, 48.0]), split * 0.55)
    side = np.minimum(x % 57.5, 57.5 - x % 57.5)
    wet = ramp(rough(size, 45, 331, (5, 1)) + 1.5 * np.exp(-y / 14) + 1.4 * np.exp(-(117 - y) / 12), 0.9, 2.1)
    data = blend(data, np.array([92, 74, 56.0]), wet * 0.5)
    data = blend(data, np.array([44, 36, 28.0]), np.exp(-((side / 0.75) ** 2)) * 0.85)
    data = blend(data, np.array([230, 204, 164.0]), np.exp(-(((side - 1.5) / 0.6) ** 2)) * 0.28)
    screws = np.zeros(size)

    for k in range(4):
        for cx in (4.5, 28.7, 53.0):
            for cy in (5, 32, 59, 86, 112):
                screws = np.maximum(screws, np.exp(-((np.hypot(x - 57.5 * k - cx, y - cy) / 0.85) ** 2)))

    data = blend(data, np.array([108, 74, 52.0]), runs(screws, 7 * SCALE) * 0.55)
    data = blend(data, np.array([52, 46, 42.0]), screws * 0.95)
    skirt = ramp(y, 66.5, 67.5)
    grey = data.mean(2, keepdims=True)
    painted = blend(blend(grey * np.ones(3) * 1.22, np.array([150, 134, 112.0]), ramp((y - 96) / 14 + 0.5 * rough(size, 40, 337), 0.2, 1.8) * 0.7), np.array([168, 142, 110.0]), ramp(field(size, 11, 339, (3, 1)) + 0.7 * np.exp(-side / 2), 1.9, 2.3) * 0.8)
    data = blend(data, painted, skirt)
    data *= (1 - 0.34 * np.exp(-y / 3) - 0.3 * np.exp(-(117 - y) / 4))[..., None]

    return shrink(data, 230, 118)


def shrink(data, w, h):
    return np.asarray(Image.fromarray(np.clip(data, 0, 255).astype("u1")).resize((w * SIZE, h * SIZE), Image.Resampling.LANCZOS))


def shell():
    n = 118 * SCALE
    y, x = np.mgrid[:n, :n] / SCALE
    u, v = (x - 58.5) / 117, 1 - y / 117

    def recess(cx, cy, w, h, r):
        qx, qy = np.abs(u - cx) - w / 2 + r, np.abs(v - cy) - h / 2 + r
        d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r

        return d * 117

    parts = [(recess(0, 0.7, 0.83, 0.245, 0.04), 0.1)]

    for s in (-1, 1):
        parts += [(recess(s * 0.23, 0.13, 0.29, 0.17, 0.036), 0.62), (recess(s * 0.214, 0.47, 0.36, 0.115, 0.046), 0.26), (recess(s * 0.41, 0.91, 0.045, 0.045, 0.022), 0.6)]

    lit = np.ones((n, n)) * 0.95

    for d, deep in parts:
        inside = ramp(-d, -0.3, 0.9)
        upper = np.gradient(d, axis=0) * SCALE
        wall = np.exp(-((d + 1.2) ** 2) / 2.2)
        lit *= 1 - deep * inside - 0.34 * wall * (upper < 0) + 0.02 * wall * (upper > 0)
        lit *= 1 - 0.32 * np.exp(-np.clip(-d, 0, None) / 3.4) * inside * (deep < 0.3)
        lit += 0.09 * np.exp(-(((d - 0.9) / 0.7) ** 2))

    data = np.clip(lit, 0, 1.03)[..., None] * np.array([244, 243, 239.0])
    grime = ramp(rough((n, n), 40, 401, (5, 1)), 0.0, 1.8)
    data = blend(data, np.array([140, 128, 108.0]), grime * 0.32)
    mud = ramp((0.3 - v) * 3.4 + 0.45 * rough((n, n), 34, 403), 0.35, 1.3)
    data = blend(data, np.array([126, 106, 82.0]), mud * 0.68)
    rng = np.random.default_rng(409)

    for _ in range(26):
        cx, cy, reach, tilt = rng.uniform(0, 118), rng.uniform(8, 110), rng.uniform(3, 18), rng.uniform(-0.35, 0.35)
        line = np.exp(-(((y - cy - tilt * (x - cx)) / rng.uniform(0.25, 0.8)) ** 2)) * ramp(reach - np.abs(x - cx), 0, 3)
        data = blend(data, np.array([74, 70, 66.0]), line * rng.uniform(0.15, 0.5) * ramp(field((n, n), 7, 411), -0.8, 0.5))

    return shrink(data, 118, 118)


def tape():
    h, w = 32 * SCALE, 134 * SCALE
    y, x = np.mgrid[:h, :w] / SCALE
    rim = np.minimum.reduce([x, 133 - x, y, 31 - y])
    cell = 0.5 + 0.5 * np.cos((x + y) * 2.1) * np.cos((x - y) * 2.1)
    data = (0.88 + 0.06 * cell)[..., None] * np.array([250, 249, 246.0])
    data *= (1 - 0.45 * np.exp(-rim / 0.9))[..., None]
    data = blend(data, np.array([128, 112, 90.0]), ramp(rough((h, w), 40, 431) + (y - 16) / 11, 0.5, 2.2) * 0.55)
    peel = ramp(rough((h, w), 16, 433) + 0.9 * np.exp(-rim / 2.0), 1.7, 1.95)
    data = blend(data, np.array([146, 142, 136.0]), peel * 0.7)

    for cx in (4, 129):
        for cy in (5, 26):
            d = np.hypot(x - cx, y - cy)
            data = blend(data, np.array([92, 82, 72.0]), np.exp(-((d / 1.6) ** 2)) * 0.9)

    return shrink(data, 134, 32)


def roof():
    h, w = 48 * SCALE, 134 * SCALE
    y, x = np.mgrid[:h, :w] / SCALE
    span = np.minimum(y, 47 - y)
    q = (x / 133 - 0.5) * 5.86
    phase = np.abs((q + 0.445) % 0.77 - 0.385)
    data = np.ones((h, w, 1)) * np.array([222, 218, 210.0]) * (1 - 0.32 * np.exp(-(((phase - 0.21) / 0.03) ** 2)))[..., None]
    wear = rough((h, w), 34, 441) + 0.8 * np.exp(-span / 5)
    data = blend(data, np.array([168, 128, 98.0]), ramp(wear, 0.7, 1.7) * 0.6)
    data = blend(data, np.array([112, 78, 60.0]), ramp(wear, 1.7, 2.1) * 0.7)
    data = blend(data, np.array([150, 144, 132.0]), ramp(field((h, w), 70, 443), 0.2, 1.8) * 0.45)
    data *= (1 - 0.22 * np.exp(-span / 2.5))[..., None]
    return shrink(data, 134, 48)


def worn():
    h, w = 28 * SCALE, 144 * SCALE
    data = np.ones((h, w, 1)) * np.array([238, 236, 231.0])
    data *= (1 - 0.055 * np.clip(rough((h, w), 9, 461, (1, 9)), -2.2, 2.2))[..., None]
    data = blend(data, np.array([152, 138, 120.0]), ramp(rough((h, w), 26, 463, (1, 2.4)), 0.3, 2.0) * 0.45)
    data = blend(data, np.array([112, 92, 78.0]), ramp(field((h, w), 7, 467, (1, 1.8)), 1.8, 2.4) * 0.6)
    data = blend(data, np.array([255, 253, 248.0]), ramp(field((h, w), 5, 469, (1, 3)), 1.7, 2.3) * 0.5)

    return shrink(data, 144, 28)


def settle(sheet):
    data = np.asarray(sheet).astype(float)
    n = data.shape[0]
    cells = data.reshape(n // 4, 4, n // 4, 4, 3).transpose(0, 2, 1, 3, 4)
    still = cells.std((2, 3)).max(-1) < 2
    even = np.round(cells.mean((2, 3), keepdims=True) / 4) * 4
    cells = np.where(still[..., None, None, None], even, cells)

    return Image.fromarray(np.clip(cells.transpose(0, 2, 1, 3, 4).reshape(n, n, 3), 0, 255).astype("u1"))


def paint():
    sheet = Image.new("RGB", (512, 512), "white")
    site_panels(sheet)
    sheet = sheet.resize((512 * SIZE, 512 * SIZE), Image.Resampling.NEAREST)

    def put(tile, x, y, px, py):
        wide, high = (tuple(SIZE * v for v in pad) for pad in (px, py))
        sheet.paste(Image.fromarray(np.pad(tile, (high, wide, (0, 0)), mode="edge")), (x * SIZE, y * SIZE))

    for i, rgb in enumerate(PAINTS):
        side = panel(rgb, 335, 24.0, 3.0, 1000 + 100 * i, False, MARKS[i])
        end = panel(rgb, 169, 20.0, 5.0, 2000 + 100 * i, True, MARKS[i])
        put(np.concatenate([side, end], 1), 0, i * 128, (4, 4), (5, 5))

    put(ply(), 0, 384, (5, 5), (5, 5))
    put(shell(), 240, 384, (5, 5), (5, 5))
    put(tape(), 368, 384, (0, 0), (5, 5))
    put(roof(), 368, 426, (0, 0), (5, 5))

    sheet.paste(Image.fromarray(worn()), (368 * SIZE, 484 * SIZE))

    return settle(sheet)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("textures", type=Path)
    args = parser.parse_args()
    args.textures.mkdir(parents=True, exist_ok=True)
    sheet = paint()
    sheet.save(args.textures / "cargo_steel.jpg", quality=88, subsampling=0, optimize=True)
    write_etc(args.textures / "cargo_steel.etc", sheet)
