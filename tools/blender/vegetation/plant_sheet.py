"""Painted cutout sheet shared by the garden, forest and desert plants.

Run python3 tools/blender/vegetation/plant_sheet.py OUTPUT_FOLDER. It writes
plants.png, the matching ETC2 sidecar and prints its etcgen recipe entry.
Add CURRENT_PNG cell [cell ...] to repaint only those cells. Every other pixel
keeps its colour and the palette stays the same.
"""

import functools
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(Path.home() / ".cache/battle/pylib"))

SIZE = 512, 512
FINE = 6
ETC = "textures/plants.etc"
CELLS = {
    "shrub_a": (0, 0, 128, 128), "shrub_b": (128, 0, 128, 128), "camellia": (256, 0, 128, 128), "olive": (384, 0, 128, 128),
    "sage_a": (0, 128, 96, 128), "sage_b": (96, 128, 96, 128), "tangle": (192, 128, 128, 128), "stalk_a": (320, 128, 64, 128),
    "stalk_b": (384, 128, 64, 128), "arnica": (448, 128, 64, 64), "basal": (448, 192, 64, 64),
    "daisies": (0, 256, 96, 56), "rose": (0, 312, 40, 40), "pink": (40, 312, 40, 40), "tuft": (96, 256, 96, 96),
    "cream": (432, 448, 40, 40), "gold": (472, 448, 40, 40), "bed_a": (192, 256, 96, 96), "bed_b": (288, 256, 96, 96),
    "sun": (384, 256, 96, 96), "frond_a": (0, 352, 80, 160), "frond_b": (80, 352, 80, 160),
    "sunleaf": (160, 352, 80, 80), "sepals": (160, 432, 80, 80), "straw": (240, 352, 128, 96),
    "leaf_a": (240, 448, 64, 64), "leaf_b": (304, 448, 64, 64), "leaf_c": (368, 448, 64, 64), "soil": (368, 352, 144, 96),
}


def oval(t, point):
    return np.sin(np.pi * np.clip(t, 0, 1) ** point) ** 0.8


def petal(t, _):
    return np.clip(t * 1.6, 0, 1) ** 0.75 * np.clip((1 - t) * 5, 0, 1) ** 0.5


def heart(t, _):
    return np.clip(t * 6, 0, 1) ** 0.6 * np.cos(np.pi / 2 * np.clip(t, 0, 1) ** 1.5) ** 0.85


def blade(length, width, colour, *, shape=oval, point=0.78, vein=0.10, ribs=5, fold=0.16, gloss=0.0, tip=None, teeth=0, edge=0.12, notch=0.0):
    h, w = max(6, int(length)), max(4, int(width))
    y, x = np.mgrid[:h, :w]
    t = (y + 0.5) / h
    s = (x + 0.5) / w * 2 - 1
    half = shape(t, point)
    if teeth:
        half = half * (1 - 0.13 * np.abs((t * teeth) % 1 - 0.3))
    if notch:
        half = np.where((t > 0.9) & (np.abs(s) < notch * (t - 0.9) * 10), 0, half)
    mask = np.clip((half - np.abs(s)) * w / 2, 0, 1)
    light = 0.80 + 0.28 * t - fold * np.sign(s) * np.clip(np.abs(s) * 5, 0, 1)
    light += vein * np.exp(-((s * w / 2 / max(1.0, w * 0.045)) ** 2)) * 2.2
    light += vein * 0.30 * np.cos((t - 0.42 * np.abs(s)) * 2 * np.pi * ribs)
    light += gloss * np.exp(-(((s + 0.42) / 0.20) ** 2)) * np.sin(np.pi * t)
    light -= edge * np.exp(-((1 - np.abs(s) / np.maximum(half, 0.05)) / 0.10) ** 2)
    rgb = np.asarray(colour, float)[None, None] * light[..., None]
    if tip is not None:
        blend = np.clip((t - 0.55) / 0.45, 0, 1)[..., None] ** 1.5
        rgb = rgb * (1 - blend) + np.asarray(tip, float) * light[..., None] * blend
    data = np.concatenate((np.clip(rgb, 0, 255), mask[..., None] * 255), 2)
    return Image.fromarray(data.astype("u1"), "RGBA")


class Page:
    def __init__(self, name, seed, margin=0.12):
        self.margin = margin
        self.size = CELLS[name][2:]
        self.w, self.h = (v * FINE for v in self.size)
        self.rng = np.random.default_rng(seed)
        self.page = Image.new("RGBA", (self.w, self.h))

    def stem(self, points, width, colour, taper=0.55):
        draw = ImageDraw.Draw(self.page)
        points = np.asarray(points, float)
        for k in range(len(points) - 1):
            r = width * FINE * (1 - taper * k / max(1, len(points) - 1)) / 2
            tone = np.asarray(colour) * (0.86 + 0.24 * ((k * 7) % 5) / 5)
            a, b = points[k], points[k + 1]
            side = np.array([b[1] - a[1], a[0] - b[0]])
            side = side / max(np.linalg.norm(side), 1e-6) * r
            draw.polygon([tuple(a - side), tuple(a + side), tuple(b + side), tuple(b - side)], tuple(int(c) for c in tone) + (255,))
            lit = tuple(int(min(255, c * 1.28)) for c in tone) + (255,)
            draw.line([tuple(a + side * 0.45), tuple(b + side * 0.45)], lit, width=max(1, int(r * 0.6)))
            draw.ellipse((b[0] - r, b[1] - r, b[0] + r, b[1] + r), tuple(int(c) for c in tone) + (255,))

    def stamp(self, image, root, heading, shadow=0.42, soft=1.2):
        w, h = image.size
        pad = int(np.hypot(w, h)) + 6
        tile = Image.new("RGBA", (pad * 2, pad * 2))
        tile.paste(image, (pad - w // 2, pad))
        tile = tile.rotate(np.degrees(heading), Image.Resampling.BICUBIC)
        at = int(root[0] - pad), int(root[1] - pad)
        cast = tile.getchannel("A").filter(ImageFilter.GaussianBlur(FINE * soft))
        under = np.asarray(self.page.crop((at[0], at[1], at[0] + pad * 2, at[1] + pad * 2)), float).copy()
        under[..., :3] *= 1 - shadow * (np.asarray(cast, float) / 255)[..., None]
        base = Image.fromarray(np.uint8(under), "RGBA")
        base.alpha_composite(tile)
        self.page.paste(base, at)

    def dot(self, at, r, colour):
        ImageDraw.Draw(self.page).ellipse((at[0] - r, at[1] - r, at[0] + r, at[1] + r), tuple(int(c) for c in colour) + (255,))

    def walk(self, root, angle, length, bow=0.0, steps=10, wobble=0.0):
        t = np.linspace(0, 1, steps)
        a = angle + bow * t + wobble * np.sin(t * 7 + self.rng.uniform(0, 6))
        line = np.cumsum(np.stack((np.sin(a), -np.cos(a)), 1) * length / steps, 0)
        points = np.concatenate((np.asarray(root, float)[None], root + line))
        edge = self.margin
        points[:, 0] = points[:, 0].clip(self.w * edge, self.w * (1 - edge))
        points[:, 1] = points[:, 1].clip(self.h * edge * 0.8, self.h * 0.98)
        return points

    def done(self):
        tile = np.array(self.page.resize(self.size, Image.Resampling.LANCZOS))
        tile[[0, -1]] = 0
        tile[:, [0, -1]] = 0
        return Image.fromarray(tile, "RGBA")


def along(points, t):
    at = np.clip(t, 0, 1) * (len(points) - 1)
    i = min(int(at), len(points) - 2)
    d = points[i + 1] - points[i]
    return points[i] + d * (at - i), np.arctan2(d[0], d[1])


def dress(page, lines, count, length, ratio, tones, *, first=0.14, open_angle=1.0, young=None, grow=0.25, squash=(0.55, 1.1), **shape):
    rng = page.rng
    spots = []
    for line in lines:
        for j in range(count):
            t = first + (1 - first) * (j + rng.uniform(0.2, 0.8)) / count
            spots.append((rng.uniform(), line, t, 1 if j % 2 else -1))
        spots.append((0.92, line, 1.0, 0))
    spots.sort(key=lambda s: s[0])
    for depth, line, t, side in spots:
        root, heading = along(line, t)
        size = page.h * length * rng.uniform(0.76, 1.2) * (1 + grow * 0.4 - grow * t)
        colour = np.array(tones[int(rng.integers(len(tones)))], float)
        if young is not None and t > 0.72:
            colour = colour * 0.35 + np.array(young) * 0.65
        colour = colour * (0.58 + 0.46 * depth) * rng.uniform(0.92, 1.08) * [1, 1, rng.uniform(0.85, 1.1)]
        angle = heading + side * open_angle * rng.uniform(0.65, 1.3) + rng.uniform(-0.22, 0.22)
        page.stamp(blade(size, max(4, size * ratio * rng.uniform(*squash)), colour, **shape), root, angle)


def fan(page, twigs, reach, spread, colour, width=1.4, side=0):
    lines = []
    root = np.array([page.w * 0.5, page.h * 0.97])
    for k in range(twigs):
        a = (k / max(twigs - 1, 1) - 0.5) * 2 * spread + page.rng.uniform(-0.10, 0.10)
        line = page.walk(root, a, page.h * reach * page.rng.uniform(0.84, 1.03) * (1 - 0.22 * abs(a)), page.rng.uniform(-0.25, 0.25))
        page.stem(line, width, colour)
        lines.append(line)
        for j in range(side):
            at, _ = along(line, 0.30 + 0.45 * (j + page.rng.uniform(0, 0.7)) / side)
            turn = a + (1 if j % 2 else -1) * page.rng.uniform(0.5, 0.95)
            twig = page.walk(at, turn, page.h * reach * page.rng.uniform(0.22, 0.36), 0.1)
            page.stem(twig, width * 0.6, colour)
            lines.append(twig)
    return lines


def shrub(name, seed):
    page = Page(name, seed)
    lines = fan(page, 5, 0.86, 0.72, (92, 78, 52), side=2)
    greens = ((86, 118, 50), (102, 134, 56), (74, 106, 46), (116, 146, 64))
    dress(page, lines, 8, 0.122, 0.56, greens, young=(152, 176, 84), gloss=0.16, open_angle=1.0)
    return page


def camellia():
    page = Page("camellia", 19)
    lines = fan(page, 5, 0.84, 0.76, (98, 82, 58), side=2)
    greens = ((58, 92, 42), (70, 106, 46), (48, 80, 38), (84, 120, 52))
    dress(page, lines, 7, 0.140, 0.50, greens, young=(120, 152, 66), gloss=0.34, open_angle=0.95)
    return page


def olive():
    page = Page("olive", 41, 0.14)
    lines = fan(page, 5, 0.90, 0.66, (122, 112, 92), 1.2, side=2)
    greens = ((106, 120, 82), (124, 138, 98), (90, 106, 70), (158, 166, 136))
    dress(page, lines, 9, 0.150, 0.20, greens, young=(150, 162, 118), gloss=0.10, open_angle=0.72, vein=0.16, squash=(0.8, 1.15))
    return page


def sage(name, seed):
    page = Page(name, seed)
    import silver_sage

    # Keep the same stem centre and atlas footprint as the placed kit.
    # Rasterize from the detailed branch art before filtering to 96 x 128.
    page.page = silver_sage.cell(seed, (256, 320)).resize((page.w, page.h), Image.Resampling.BICUBIC)
    return page


def tangle():
    page = Page("tangle", 13, 0.03)
    rng = page.rng
    middle = np.array([page.w, page.h]) / 2
    tones = ((148, 116, 74), (170, 138, 92), (122, 94, 60), (188, 158, 110))
    for k in range(74):
        depth = k / 74
        a = rng.uniform(0, 2 * np.pi)
        r = page.w * 0.44 * np.sqrt(rng.uniform(0.0, 0.9))
        at = middle + r * np.array([np.cos(a), np.sin(a)])
        inward = np.arctan2(-np.cos(a), np.sin(a)) + rng.uniform(-1.1, 1.1)
        line = page.walk(at, inward, page.w * rng.uniform(0.32, 0.62), rng.uniform(-1.6, 1.6), 12, 0.12)
        off = line - middle
        far = np.linalg.norm(off, axis=1, keepdims=True)
        line = middle + off * np.minimum(1, page.w * 0.465 / np.maximum(far, 1))
        tone = np.array(tones[int(rng.integers(4))]) * (0.50 + 0.55 * depth)
        page.stem(line, rng.uniform(1.0, 1.7), tone, 0.5)
        for j in range(3):
            root, heading = along(line, rng.uniform(0.3, 0.95))
            twig = page.walk(root, np.pi - heading + rng.choice((-1, 1)) * rng.uniform(0.5, 1.0), page.w * rng.uniform(0.04, 0.09), 0.3, 4)
            page.stem(twig, 0.9, tone * 1.08, 0.5)
    return page


def sward(page, dry):
    """Interleaved fans with a shaded foot, midrib and drooping, tapering tips."""
    rng = page.rng
    stems = 66 if dry else 56
    w, h = page.w, page.h
    for i in range(stems):
        offset = rng.choice((-.22, -.06, .01, .17)) + rng.normal(0, .034)
        if not dry:
            offset *= .73
        root = np.array([(0.5 + offset) * w, .99 * h])
        wind = .14 if dry else -.07
        lean = np.clip(rng.normal(offset * 1.6 + wind, .32), -.94, .94)
        length = h * rng.uniform(.40, .93) * (1 - .33 * abs(lean))
        bend = np.sign(lean) * rng.uniform(.18, 1.24)
        # Avoid the vertical edges of each atlas cell, even under strong lean.
        line = page.walk(root, lean * .60, length, bend, steps=12, wobble=.12)
        if np.any((line[:, 0] < .035*w) | (line[:, 0] > .965*w)):
            line[:, 0] = root[0] + .83 * (line[:, 0] - root[0])
        tone = np.array((177, 151, 97) if dry else (95, 123, 56), float)
        mature = rng.random()
        if mature < .2:
            tone += (18, 13, 9) if dry else (39, 14, 7)
        elif mature > .88:
            tone -= (40, 14, 25) if dry else (23, 8, 3)
        tone *= rng.uniform(.72, 1.08) * (.71 + .38*i/stems)
        thick = rng.uniform(.86, 1.86) if dry else rng.uniform(1.2, 2.53)
        # Render two sides separately to keep a narrow folded edge after mips.
        pen = ImageDraw.Draw(page.page)
        dx = np.gradient(line, axis=0)
        side = np.stack((dx[:, 1], -dx[:, 0]), axis=1) / np.maximum(1, np.linalg.norm(dx, axis=1, keepdims=True))
        width = np.linspace(0, 1, len(line))[:, None]
        side *= (.57 - .54 * width ** 1.6) * FINE * thick
        for j in range(len(line) - 1):
            t = (j + .5) / (len(line) - 1)
            light = .54 + .68 * t + .19 * np.sin(np.pi * t)
            for sign, k in ((-1, .83), (1, 1.19)):
                points = (line[j], line[j+1], line[j+1] + sign*side[j+1], line[j] + sign*side[j])
                pen.polygon([tuple(q) for q in points], tuple(np.uint8(np.clip(tone * light * k, 0, 255))) + (255,))
        if i % 13 == 4 and length > .63*h:
            for j in range(7):
                at, heading = along(line, .79 + j*.029)
                sprout = heading + (-1 if j % 2 else 1) * .40
                page.stamp(blade(FINE * (4.5 - j*.22), FINE * 1.4, tone * 1.19, fold=.13), at, sprout, .18)
    return page


def straw():
    return sward(Page("straw", 67, .025), True)


def daisy(page, at, radius, rays, colour, tip, disc, *, squash=1.0, turn=0.0, ratio=0.30, rows=2, shadow=0.26):
    rng = page.rng
    for row in range(rows):
        for k in range(rays):
            a = turn + (k + 0.5 * row + rng.uniform(-0.18, 0.18)) * 2 * np.pi / rays
            size = radius * rng.uniform(0.90, 1.04) * (1 - 0.08 * row)
            tone = np.array(colour) * rng.uniform(0.88, 1.07) * (0.82 + 0.18 * row)
            ray = blade(size, size * ratio * rng.uniform(0.9, 1.15), tone, shape=petal, tip=tip, vein=0.06, ribs=0, fold=0.05, edge=0.16)
            if squash < 1:
                ray = ray.resize((ray.width, max(4, int(ray.height * np.hypot(np.sin(a), np.cos(a) * squash)))))
                a = np.arctan2(np.sin(a), np.cos(a) * squash)
            page.stamp(ray, at, a, shadow, 0.6)
    count = 90
    for k in range(count):
        r = radius * disc * np.sqrt((k + 0.5) / count)
        a = k * 2.39996
        dome = 1 - 0.45 * (r / (radius * disc)) ** 2
        tone = np.array((196, 122, 30)) * (0.62 + 0.55 * dome) * rng.uniform(0.86, 1.12)
        page.dot(at + r * np.array([np.cos(a), np.sin(a) * squash]) - [0, dome * radius * 0.10 * (1 - squash)], radius * disc * 0.12, tone)


def corolla(page, at, radius, petals, colour, tip, throat, disc, *, width=0.62, rows=2, notch=0.0, dome=(214, 150, 44)):
    rng = page.rng
    turn = rng.uniform(0, 6.28)
    for row in range(rows):
        front = row == rows - 1
        for k in rng.permutation(petals):
            a = turn + (k + 0.5 * row) * 2 * np.pi / petals + rng.uniform(-0.09, 0.09)
            size = radius * rng.uniform(0.93, 1.0) * (1.0 if not front or rows == 1 else 0.93)
            leaf = blade(size, size * width * rng.uniform(0.94, 1.08), np.array(colour), shape=petal, vein=0.05, ribs=0, fold=0.07 * rng.choice((-1, 1)), edge=0.20, tip=tip, notch=notch)
            data = np.asarray(leaf, float).copy()
            t = ((np.arange(data.shape[0]) + 0.5) / data.shape[0])[:, None, None]
            deep = np.clip(1 - t / 0.52, 0, 1) ** 1.3
            data[..., :3] = data[..., :3] * (1 - deep) + np.asarray(throat, float) * deep
            data[..., :3] *= (0.62 + 0.46 * np.clip(t * 1.25, 0, 1) ** 0.8) * rng.uniform(0.90, 1.06) * (1.0 if front else 0.76)
            page.stamp(Image.fromarray(np.uint8(data.clip(0, 255)), "RGBA"), at, a, 0.46, 1.0)
    count = 70
    page.dot(at, radius * disc * 1.22, np.array(throat) * 0.55)
    for k in range(count):
        r = radius * disc * np.sqrt((count - k - 0.5) / count)
        a = k * 2.39996
        rise = 1 - (r / (radius * disc)) ** 2
        page.dot(at + r * np.array([np.cos(a), np.sin(a)]), radius * disc * 0.15, np.array(dome) * (0.52 + 0.62 * rise) * rng.uniform(0.86, 1.12))


def arnica():
    page = Page("arnica", 23)
    corolla(page, np.array([page.w, page.h]) / 2, page.w * 0.485, 13, (228, 150, 30), (246, 190, 70), (150, 74, 14), 0.24, width=0.36, dome=(168, 98, 26))
    return page


def bloom(name, seed, colour, tip, throat):
    page = Page(name, seed)
    corolla(page, np.array([page.w, page.h]) / 2, page.w * 0.485, 5, colour, tip, throat, 0.13, width=0.98, rows=1 if seed % 2 else 2, notch=0.3)
    return page


DAISIES = (((0, 55), (64, 55), (32, 0)), (32, 36.5)), (((96, 0), (32, 0), (64, 55)), (64, 18.5))


def daisies():
    page = Page("daisies", 17)
    corolla(page, np.array(DAISIES[0][1]) * FINE, 17.6 * FINE, 11, (230, 176, 40), (248, 212, 92), (164, 96, 18), 0.27, width=0.42, dome=(176, 104, 28))
    corolla(page, np.array(DAISIES[1][1]) * FINE, 17.6 * FINE, 12, (222, 220, 216), (242, 240, 234), (150, 148, 132), 0.30, width=0.36, dome=(220, 158, 46))
    return page


def stalk(name, seed):
    page = Page(name, seed)
    rng = page.rng
    line = page.walk((page.w * 0.5, page.h * 0.99), rng.uniform(-0.05, 0.05), page.h * 0.94, rng.uniform(-0.12, 0.12), 12)
    page.stem(line, 2.6, (96, 122, 58), 0.35)
    greens = ((96, 130, 56), (112, 146, 64), (82, 116, 48))
    for t, size in ((0.10, 0.27), (0.34, 0.24), (0.58, 0.17), (0.76, 0.11)):
        for side in (-1, 1):
            root, heading = along(line, t + rng.uniform(-0.02, 0.03))
            leaf = blade(page.h * size * rng.uniform(0.85, 1.1), page.h * size * 0.27, np.array(greens[int(rng.integers(3))]) * rng.uniform(0.85, 1.08), shape=oval, point=0.7, vein=0.12)
            page.stamp(leaf, root, heading + side * rng.uniform(0.5, 0.95), 0.3)
    root, _ = along(line, 0.66)
    twig = page.walk(root, rng.choice((-1, 1)) * 0.55, page.h * 0.16, -0.3, 6)
    page.stem(twig, 1.6, (100, 126, 60))
    bud = twig[-1] - [0, FINE]
    for k in range(5):
        page.stamp(blade(FINE * 6.5, FINE * 2.8, (90, 118, 52)), bud + [0, FINE * 2], np.pi + (k - 2) * 0.32, 0.2)
    page.dot(bud - [0, FINE * 2.4], FINE * 1.9, (222, 156, 40))
    return page


def basal():
    page = Page("basal", 29)
    rng = page.rng
    greens = ((92, 126, 54), (108, 142, 62), (78, 112, 46))
    order = np.argsort(rng.uniform(size=9))
    for k in order:
        a = (k / 8 - 0.5) * 2.3
        size = page.h * rng.uniform(0.62, 0.92) * (1 - 0.18 * abs(a))
        leaf = blade(size, size * 0.25, np.array(greens[k % 3]) * rng.uniform(0.75, 1.1), shape=oval, point=0.66, vein=0.13, gloss=0.08)
        page.stamp(leaf, (page.w * 0.5, page.h * 0.97), np.pi - a)
    return page


TUFT = ((15, 12), (78, 20), (46, 2))


def tuft():
    page = sward(Page("tuft", 61, .02), False)
    rng = page.rng
    root = np.array([page.w * 0.5, page.h * 0.985])
    grass = ((78, 106, 53), (96, 124, 61), (80, 108, 44), (126, 148, 70))
    for x, y in TUFT:
        at = np.array([x, y]) * FINE
        mid = (root + at) / 2 + [(root[0] - at[0]) * 0.16, 0]
        t = np.linspace(0, 1, 10)[:, None]
        line = (1 - t) ** 2 * root + 2 * t * (1 - t) * mid + t * t * at
        page.stem(line, 1.55, (127, 143, 76), 0.5)
        for spot, side in ((0.45, 1), (0.62, -1)):
            foot, heading = along(line, spot)
            page.stamp(blade(page.h * 0.13, page.h * 0.035, np.array(grass[1]) * rng.uniform(0.9, 1.1), vein=0.1), foot, heading + side * 0.7, 0.3)
    for x, y, lean in ((30, 34, 0.12), (64, 42, -0.10)):
        at = np.array([x, y]) * FINE
        page.stem(np.linspace(root, at, 6), 1.6, (100, 128, 56), 0.3)
        for k in range(5):
            page.stamp(blade(FINE * 7.5, FINE * 3.2, np.array((236, 208, 120)) * rng.uniform(0.84, 1.0), vein=0.05, ribs=0), at, np.pi + lean + (k - 2) * 0.26, 0.3)
        for k in range(4):
            page.stamp(blade(FINE * 4.6, FINE * 2.6, np.array((92, 122, 52)) * rng.uniform(0.85, 1.1)), at + [0, FINE * 0.8], np.pi + lean + (k - 1.5) * 0.36, 0.25)
    return page


def bedding(name, seed, tones, heart_tone):
    page = Page(name, seed)
    rng = page.rng
    lines = fan(page, 5, 0.72, 0.92, (98, 122, 58), 1.3, side=1)
    greens = ((76, 114, 48), (92, 130, 54), (64, 100, 42), (108, 144, 62))
    dress(page, lines, 6, 0.165, 0.60, greens, gloss=0.10, first=0.08)
    spots = ((0.50, 0.20), (0.22, 0.34), (0.77, 0.31), (0.41, 0.47), (0.68, 0.55), (0.15, 0.60))
    for k in rng.permutation(len(spots)):
        at = np.array(spots[k]) * [page.w, page.h] + rng.uniform(-1, 1, 2) * page.w * 0.02
        size = page.w * rng.uniform(0.105, 0.135)
        tone = np.array(tones[int(rng.integers(len(tones)))], float)
        turn = rng.uniform(0, 6.28)
        for j in range(5):
            leaf = blade(size, size * 1.02, tone * rng.uniform(0.88, 1.06), shape=petal, vein=0.05, ribs=0, fold=0.05, edge=0.14, notch=0.3)
            page.stamp(leaf, at, turn + j * 1.2566, 0.30, 0.8)
        for j in range(5):
            a = turn + j * 1.2566
            page.dot(at + size * 0.16 * np.array([np.sin(a), np.cos(a)]), size * 0.13, tone * 0.52)
        page.dot(at, size * 0.13, heart_tone)
    return page


def sunflower():
    page = Page("sun", 31)
    rng = page.rng
    at, radius = np.array([page.w, page.h]) / 2, page.w * 0.488
    for row, rays in ((0, 21), (1, 19)):
        for k in range(rays):
            a = (k + 0.5 * row + rng.uniform(-0.2, 0.2)) * 2 * np.pi / rays
            size = radius * rng.uniform(0.90, 1.02) * (1 - 0.07 * row)
            tone = np.array((232, 170, 34)) * rng.uniform(0.86, 1.05) * (0.80 + 0.20 * row)
            page.stamp(blade(size, size * 0.25, tone, point=1.25, vein=0.06, ribs=0, fold=0.10, tip=(246, 196, 62)), at, a, 0.3, 0.8)
    for k in range(420):
        t = (k + 0.5) / 420
        r = radius * 0.50 * np.sqrt(t)
        a = k * 2.39996
        base = np.array((70, 48, 28)) if t < 0.18 else np.array((112, 74, 34)) if t < 0.62 else np.array((72, 46, 26))
        if t < 0.10:
            base = np.array((108, 104, 48))
        page.dot(at + r * np.array([np.cos(a), np.sin(a)]), FINE * 1.0, base * rng.uniform(0.72, 1.3))
    return page


def sunleaf():
    page = Page("sunleaf", 37)
    leaf = blade(page.h * 0.95, page.w * 0.88, (92, 128, 52), shape=heart, vein=0.16, ribs=6, fold=0.12, teeth=13)
    page.stamp(leaf, (page.w * 0.5, page.h * 0.975), np.pi)
    return page


def sepals():
    page = Page("sepals", 43)
    rng = page.rng
    at, radius = np.array([page.w, page.h]) / 2, page.w * 0.485
    for k in range(20):
        a = (k + rng.uniform(-0.2, 0.2)) * 2 * np.pi / 20
        page.stamp(blade(radius, radius * 0.24, np.array((206, 150, 34)) * rng.uniform(0.75, 0.95), point=1.25, vein=0.05, ribs=0), at, a, 0.3)
    for row, count, reach in ((0, 13, 0.74), (1, 11, 0.58)):
        for k in range(count):
            a = (k + 0.5 * row + rng.uniform(-0.2, 0.2)) * 2 * np.pi / count
            page.stamp(blade(radius * reach, radius * 0.27, np.array((96, 128, 58)) * rng.uniform(0.82, 1.08), vein=0.10), at, a, 0.35)
    page.dot(at, radius * 0.24, (98, 126, 62))
    return page


def frond(name, seed):
    page = Page(name, seed, 0.02)
    rng = page.rng
    spine = page.walk((page.w * 0.5, page.h * 0.99), 0.0, page.h * 0.93, rng.uniform(-0.05, 0.05), 24)
    pairs = 17
    greens = ((84, 122, 48), (98, 138, 54), (74, 110, 44), (112, 150, 62))
    for k in range(pairs):
        t = 0.14 + 0.84 * (k / (pairs - 1)) ** 0.92
        reach = min(1.0, 0.62 + 1.5 * (t - 0.14)) * np.clip((1.02 - t) / 0.72, 0, 1) ** 0.85
        size = page.w * 0.47 * max(reach, 0.05) * rng.uniform(0.92, 1.05)
        root, heading = along(spine, t)
        for side in (-1, 1):
            line = page.walk(root, np.pi - heading + side * (1.18 - 0.42 * t) + rng.uniform(-0.07, 0.07), size, -side * 0.22, 10)
            tone = np.array(greens[int(rng.integers(4))]) * rng.uniform(0.80, 1.12) * (0.84 + 0.26 * t)
            leaflets = max(3, int(size / (FINE * 2.9)))
            for j in range(leaflets):
                s = (j + 0.6) / leaflets
                at, way = along(line, s)
                wide = page.w * 0.054 * (1 - 0.70 * s) * min(1.0, 0.25 + 1.3 * reach) + FINE * 0.6
                for turn in (-1, 1):
                    page.stamp(blade(wide * 1.5, wide * 0.80, tone * (0.88 + 0.22 * s), vein=0.10, ribs=0, fold=0.10), at, way + turn * 0.95, 0.16, 0.5)
            page.stamp(blade(FINE * 5, FINE * 2.0, tone, ribs=0), along(line, 0.9)[0], along(line, 1)[1], 0.1, 0.5)
            page.stem(line, 0.8, tone * 0.78, 0.6)
    page.stem(spine, 2.0, (118, 132, 66), 0.75)
    return page


def fallen(name, seed, colour, tip, teeth):
    page = Page(name, seed)
    rng = page.rng
    leaf = blade(page.h * 0.80, page.w * 0.50, colour, point=0.86, vein=0.20, ribs=6, fold=0.14, tip=tip, teeth=teeth, edge=0.24)
    pixels = np.array(leaf, float)
    y, x = np.mgrid[: pixels.shape[0], : pixels.shape[1]]
    stain = np.sin(x * 0.07 + seed) * np.sin(y * 0.05 + seed * 2) * 0.12 + np.sin(x * 0.19 + y * 0.13) * 0.05
    pixels[..., :3] *= (1 + stain)[..., None]
    page.stamp(Image.fromarray(np.uint8(pixels.clip(0, 255)), "RGBA"), (page.w * 0.5, page.h * 0.87), np.pi + rng.uniform(-0.1, 0.1))
    page.stem(page.walk((page.w * 0.5, page.h * 0.96), 0.0, page.h * 0.12, 0.1, 5), 1.8, np.array(colour) * 0.7)
    return page


def soil():
    w, h = CELLS["soil"][2:]
    page = Page("soil", 97)
    rng = page.rng
    y, x = np.mgrid[:page.h, :page.w] / FINE
    lump = sum(np.sin(x * a + y * b + c) * d for a, b, c, d in rng.uniform((-0.5, -0.5, 0, 0.1), (0.5, 0.5, 6, 0.4), (14, 4)))
    tone = np.array((78, 60, 45))[None, None] * (1 + 0.10 * lump)[..., None]
    page.page = Image.fromarray(np.dstack((tone.clip(20, 200), np.full(x.shape, 255))).astype("u1"), "RGBA")
    crumbs = ((92, 70, 50), (70, 53, 40), (108, 84, 60), (58, 44, 34), (128, 104, 76))
    for k in range(1500):
        at = rng.uniform((-2, -2), (page.w + 2, page.h + 2))
        size = FINE * rng.uniform(1.1, 3.4)
        tone = np.array(crumbs[int(rng.integers(5) if k % 9 == 0 else rng.integers(4))]) * rng.uniform(0.75, 1.15)
        page.dot(at + [size * 0.25, size * 0.35], size * 0.62, tone * 0.48)
        page.dot(at, size * 0.55, tone)
        page.dot(at - size * 0.16, size * 0.26, np.minimum(tone * 1.25, 255))
    for k in range(46):
        bark = blade(FINE * rng.uniform(6, 13), FINE * rng.uniform(2, 3.6), np.array((112, 82, 56)) * rng.uniform(0.7, 1.15), vein=0, ribs=2, fold=0.10)
        page.stamp(bark, rng.uniform((0, 0), (page.w, page.h)), rng.uniform(0, 6.28), 0.4, 0.8)
    page.page.putalpha(255)
    tile = page.page.resize((w, h), Image.Resampling.LANCZOS)
    page.done = lambda: tile
    return page


GAIN = {"shrub_a": 1.10, "shrub_b": 1.10, "camellia": 1.32, "olive": 1.40, "tangle": 1.18}
ART = {
    "shrub_a": lambda: shrub("shrub_a", 11), "shrub_b": lambda: shrub("shrub_b", 47), "camellia": camellia, "olive": olive,
    "sage_a": lambda: sage("sage_a", 7), "sage_b": lambda: sage("sage_b", 59), "tangle": tangle,
    "stalk_a": lambda: stalk("stalk_a", 3), "stalk_b": lambda: stalk("stalk_b", 71), "arnica": arnica, "basal": basal,
    "daisies": daisies, "tuft": tuft,
    "rose": lambda: bloom("rose", 73, (206, 62, 92), (228, 104, 130), (96, 18, 40)), "pink": lambda: bloom("pink", 74, (226, 140, 160), (242, 184, 196), (168, 48, 82)),
    "cream": lambda: bloom("cream", 80, (232, 222, 204), (244, 238, 226), (190, 150, 74)), "gold": lambda: bloom("gold", 79, (232, 184, 66), (244, 212, 112), (170, 96, 24)),
    "bed_a": lambda: bedding("bed_a", 73, ((216, 82, 108), (234, 140, 160), (198, 58, 86), (238, 190, 200)), (236, 206, 98)),
    "bed_b": lambda: bedding("bed_b", 79, ((236, 226, 210), (234, 196, 88), (226, 214, 198)), (226, 166, 50)),
    "sun": sunflower, "sunleaf": sunleaf, "sepals": sepals, "straw": straw,
    "frond_a": lambda: frond("frond_a", 5), "frond_b": lambda: frond("frond_b", 83),
    "leaf_a": lambda: fallen("leaf_a", 2, (146, 100, 56), (118, 74, 42), 0),
    "leaf_b": lambda: fallen("leaf_b", 4, (164, 126, 66), (138, 92, 48), 9),
    "soil": soil,
    "leaf_c": lambda: fallen("leaf_c", 6, (112, 78, 50), (140, 104, 62), 0),
}


def colour(name):
    tile = np.array(ART[name]().done(), float)
    gain = 1 + 0.55 * (GAIN.get(name, 1) - 1)
    tile[..., :3] = 255 * (tile[..., :3] / 255) ** (1 / gain) * gain
    if name.startswith("frond"):
        # Older lateral pinnae are cooler than the emerging central growth.
        v, u = np.mgrid[:tile.shape[0], :tile.shape[1]]
        age = .65 * (v / tile.shape[0]) + .35 * np.abs(2 * u / tile.shape[1] - 1)
        tile[..., :3] *= [1.02, .99, 1.08] - age[..., None] * [.24, .15, .01]
    if name.startswith("sage"):
        tile[..., :3] *= (0.99, 0.97, 1.02)
    return Image.fromarray(np.uint8(tile.clip(0, 255)), "RGBA")


def clear(page):
    pixels = np.array(page)
    pixels[pixels[..., 3] < 10] = 0
    return Image.fromarray(pixels, "RGBA")


@functools.lru_cache(None)
def paint():
    import etcgen

    page = Image.new("RGBA", SIZE)
    for name in ART:
        page.paste(colour(name), CELLS[name][:2])
    return etcgen.dilate(clear(page))


def limited(tile, palette):
    pixels = np.array(tile, float)
    h, w = pixels.shape[:2]
    picks = np.zeros((h, w), "u1")
    weight = np.array([1.0, 1.0, 1.0, 2.0])
    for y in range(h):
        for x in range(w):
            want = pixels[y, x].clip(0, 255)
            k = int((((palette - want) * weight) ** 2).sum(1).argmin())
            picks[y, x] = k
            if want[3] < 128:
                continue
            miss = (want - palette[k]) * [0.8, 0.8, 0.8, 0]
            for dx, dy, part in ((1, 0, 7), (-1, 1, 3), (0, 1, 5), (1, 1, 1)):
                if 0 <= x + dx < w and y + dy < h:
                    pixels[y + dy, x + dx] += miss * part / 16
    return picks


def repaint(source, names):
    import etcgen

    with Image.open(source) as image:
        picks, info = np.array(image), dict(image.info)
        flat = image.getpalette()
    palette = np.column_stack((np.array(flat).reshape(-1, 3), np.frombuffer(info["transparency"], "u1"))).astype(float)
    for name in names:
        x, y, w, h = CELLS[name]
        picks[y : y + h, x : x + w] = limited(etcgen.dilate(clear(colour(name))), palette)
    image = Image.fromarray(picks, "P")
    image.putpalette(flat)
    return image, info["transparency"]


def write(folder, source=None, names=()):
    import etcgen

    folder.mkdir(parents=True, exist_ok=True)
    png = folder / "plants.png"
    if source is None:
        paint().quantize(256, Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(png, optimize=True)
    else:
        image, clear_to = repaint(source, names)
        image.save(png, optimize=True, transparency=clear_to)
    entry = {"p": ETC, "src": [ETC.replace(".etc", ".png")], "w": SIZE[0], "h": SIZE[1], "n": 7, "flag": 1, "rgba": True, "rf": "-", "mf": "F"}
    with Image.open(png) as image:
        chain = etcgen.mip_chain(image.convert("RGBA"), entry["n"], entry["mf"])
    data = etcgen.encode_chain(chain, True, 1)
    (folder / "plants.etc").write_bytes(data)
    entry["s"] = hashlib.sha256(png.read_bytes()).hexdigest()
    entry["o"] = hashlib.sha256(data).hexdigest()
    return entry


if __name__ == "__main__":
    os.environ.setdefault("TMPDIR", os.path.expanduser("~/ssd/tmp"))
    picked = (Path(sys.argv[2]), sys.argv[3:]) if len(sys.argv) > 2 else ()
    print(json.dumps(write(Path(sys.argv[1]), *picked), separators=(",", ":")))
