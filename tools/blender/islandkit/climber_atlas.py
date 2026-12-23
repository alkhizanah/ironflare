"""Painted cutout sprays for the island climbers, lemon trees and pot plants.

Run python3 tools/blender/islandkit/climber_atlas.py OUTPUT_FOLDER. It writes
islands_climbers.png, the matching ETC2 sidecar and its etcgen recipe entry.
"""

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

SIZE = 512, 256
CELL = 128
FINE = 6
SIDE = CELL * FINE
NAMES = ("vine_a", "vine_b", "bloom_a", "bloom_b", "lemon", "basil", "geranium", "umbel")
ETC = "textures/islands_climbers.etc"


def cell(name):
    i = NAMES.index(name)
    return i % 4 * CELL, i // 4 * CELL


def blade(length, width, colour, *, point=0.78, vein=0.10, fold=0.16, gloss=0.0, ring=None, notch=0):
    h, w = max(8, int(length)), max(6, int(width))
    y, x = np.mgrid[:h, :w]
    t = (y + 0.5) / h
    s = (x + 0.5) / w * 2 - 1
    half = np.sin(np.pi * np.clip(t, 0, 1) ** point) ** 0.8
    if notch:
        turn = np.arctan2(s, t * 2 - 1)
        round_edge = np.hypot(s, t * 2 - 1)
        inside = 0.90 + 0.08 * np.cos(turn * notch) - round_edge
        mask = np.clip(inside * w / 2, 0, 1)
    else:
        mask = np.clip((half - np.abs(s)) * w / 2, 0, 1)
    light = 0.80 + 0.30 * t - fold * np.sign(s) * np.clip(np.abs(s) * 5, 0, 1)
    light += vein * np.exp(-((s * w / 2 / max(1.0, w * 0.045)) ** 2)) * 2.2
    light += vein * 0.28 * np.cos((t - 0.42 * np.abs(s)) * 2 * np.pi * 5)
    light += gloss * np.exp(-(((s + 0.42) / 0.20) ** 2)) * np.sin(np.pi * t)
    light -= 0.12 * np.exp(-((1 - np.abs(s) / np.maximum(half, 0.05)) / 0.10) ** 2)
    rgb = np.asarray(colour, float) * light[..., None]
    if ring is not None:
        radius = np.hypot(s, t * 2 - 1)
        band = np.exp(-(((radius - 0.58) / 0.13) ** 2))[..., None]
        rgb = rgb * (1 - 0.5 * band) + np.asarray(ring, float) * 0.5 * band
    data = np.concatenate((np.clip(rgb, 0, 255), mask[..., None] * 255), 2)
    return Image.fromarray(data.astype("u1"), "RGBA")


class Spray:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.page = Image.new("RGBA", (SIDE, SIDE))

    def stem(self, points, width, colour):
        draw = ImageDraw.Draw(self.page)
        draw.line([tuple(p) for p in points], tuple(colour) + (255,), width=int(width), joint="curve")

    def stamp(self, image, root, heading, shadow=0.42):
        w, h = image.size
        pad = int(np.hypot(w, h)) + 4
        tile = Image.new("RGBA", (pad * 2, pad * 2))
        tile.paste(image, (pad - w // 2, pad))
        tile = tile.rotate(np.degrees(heading), Image.Resampling.BICUBIC)
        at = int(root[0] - pad), int(root[1] - pad)
        cover = np.asarray(tile.getchannel("A"), float) / 255
        cast = Image.fromarray(np.uint8(cover * 255)).filter(ImageFilter.GaussianBlur(FINE * 1.2))
        dark = np.asarray(self.page.crop((at[0], at[1], at[0] + pad * 2, at[1] + pad * 2)), float).copy()
        dark[..., :3] *= 1 - shadow * (np.asarray(cast, float) / 255)[..., None]
        base = Image.fromarray(np.uint8(dark), "RGBA")
        base.alpha_composite(tile)
        self.page.paste(base, at)

    def fan(self, twigs, reach, spread, colour, width=1.5):
        lines = []
        root = np.array([SIDE * 0.5, SIDE * 0.95])
        for k in range(twigs):
            a = (k / max(twigs - 1, 1) - 0.5) * 2 * spread + self.rng.uniform(-0.12, 0.12)
            length = SIDE * reach * self.rng.uniform(0.86, 1.04) * (1 - 0.20 * abs(a))
            bow = self.rng.uniform(-0.22, 0.22)
            steps = np.linspace(0, 1, 9)
            angle = a + bow * steps
            walk = np.cumsum(np.stack((np.sin(angle), -np.cos(angle)), 1) * length / 9, 0)
            points = np.concatenate((root[None], root + walk))
            points[:, 0] = points[:, 0].clip(SIDE * 0.13, SIDE * 0.87)
            self.stem(points, FINE * width, colour)
            lines.append(points)
        return lines

    def done(self):
        return self.page.resize((CELL, CELL), Image.Resampling.LANCZOS)


def along(points, t):
    at = np.clip(t, 0, 1) * (len(points) - 1)
    i = min(int(at), len(points) - 2)
    d = points[i + 1] - points[i]
    return points[i] + d * (at - i), np.arctan2(d[0], d[1])


def leaves(spray, lines, count, length, ratio, tones, *, first=0.16, open_angle=1.0, **shape):
    rng = spray.rng
    spots = []
    for line in lines:
        for j in range(count):
            t = first + (1 - first) * (j + rng.uniform(0.2, 0.8)) / count
            spots.append((rng.uniform(), line, t, 1 if j % 2 else -1))
        spots.append((0.9, line, 1.0, 0))
    spots.sort(key=lambda s: s[0])
    for depth, line, t, side in spots:
        root, heading = along(line, t)
        size = SIDE * length * rng.uniform(0.78, 1.18) * (1.08 - 0.25 * t)
        tone = tones[int(rng.integers(len(tones)))]
        colour = np.array(tone) * (0.70 + 0.36 * depth) * rng.uniform(0.92, 1.08)
        angle = heading + side * open_angle * rng.uniform(0.7, 1.25) + rng.uniform(-0.2, 0.2)
        spray.stamp(blade(size, size * ratio * rng.uniform(0.82, 1.12), colour, **shape), root, angle)


def vine(seed):
    spray = Spray(seed)
    lines = spray.fan(6, 0.82, 0.86, (92, 78, 48))
    greens = ((48, 80, 32), (72, 106, 36), (32, 56, 24), (116, 146, 50), (58, 92, 34))
    leaves(spray, lines, 12, 0.180, 0.60, greens, gloss=0.26, first=0.08, open_angle=1.2)
    return spray.done()


def triad(spray, at, size, tone):
    rng = spray.rng
    turn = rng.uniform(0, 2 * np.pi)
    for k in range(3):
        a = turn + k * 2 * np.pi / 3 + rng.uniform(-0.22, 0.22)
        colour = np.array(tone) * rng.uniform(0.86, 1.10)
        spray.stamp(blade(size, size * rng.uniform(0.60, 0.76), colour, point=0.80, vein=0.07, fold=0.12), at, a, 0.42)
    draw = ImageDraw.Draw(spray.page)
    for k in range(2):
        x, y = at + rng.uniform(-1, 1, 2) * size * 0.10
        r = FINE * 0.75
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(250, 238, 196, 255))


def heap(rng, count, reach):
    spots = []
    for k in range(count):
        r = np.sqrt((k + 0.5) / count)
        a = k * 2.39996 + rng.uniform(-0.3, 0.3)
        square = max(abs(np.cos(a)), abs(np.sin(a))) ** -0.6
        edge = reach * square * (0.94 + 0.06 * np.sin(a * 3 + 1.1) + 0.04 * np.sin(a * 7))
        spots.append(np.array([0.5 + r * edge * np.cos(a), 0.49 + r * edge * np.sin(a) * 1.02]) * SIDE + rng.normal(0, SIDE * 0.012, 2))

    return spots


def bloom(seed):
    spray = Spray(seed)
    rng = spray.rng
    spray.fan(6, 0.80, 0.80, (76, 60, 40))
    greens = ((44, 74, 28), (70, 106, 36), (34, 56, 24), (104, 136, 46))
    for at in sorted(heap(rng, 76, 0.43), key=lambda p: p[1]):
        size = SIDE * 0.150 * rng.uniform(0.8, 1.15)
        out = np.arctan2(at[0] - SIDE * 0.5, at[1] - SIDE * 0.5) + rng.uniform(-0.9, 0.9)
        spray.stamp(blade(size, size * 0.60, np.array(greens[int(rng.integers(4))]) * rng.uniform(0.85, 1.1), gloss=0.2), at, out)
    tones = ((222, 24, 126), (240, 46, 146), (200, 14, 110), (252, 92, 170))
    clumps = [(p, SIDE * rng.uniform(0.070, 0.105)) for p in heap(rng, 15, 0.33)]
    for middle, wide in sorted(clumps, key=lambda c: rng.uniform()):
        for depth in np.linspace(0, 1, 6):
            at = middle + rng.normal(0, 1, 2) * wide * (1 - 0.40 * depth) * 0.72 - [0, wide * 0.34 * depth]
            tone = np.array(tones[int(rng.integers(4))]) * (0.42 + 0.62 * depth)
            triad(spray, at, SIDE * 0.112 * rng.uniform(0.85, 1.15), tone)

    return spray.done()


def lemon():
    spray = Spray(71)
    lines = spray.fan(5, 0.80, 0.76, (92, 84, 50))
    greens = ((84, 126, 46), (104, 146, 54), (72, 112, 44), (130, 164, 64))
    leaves(spray, lines, 8, 0.205, 0.45, greens, gloss=0.24, open_angle=0.95, first=0.10)
    return spray.done()


def basil():
    spray = Spray(83)
    lines = spray.fan(5, 0.80, 0.78, (104, 128, 58), 1.2)
    greens = ((104, 146, 54), (124, 164, 64), (88, 130, 50), (142, 176, 78))
    leaves(spray, lines, 7, 0.180, 0.70, greens, gloss=0.14, open_angle=1.1, first=0.10)
    return spray.done()


def geranium():
    spray = Spray(97)
    lines = spray.fan(5, 0.72, 0.80, (110, 130, 66), 1.2)
    greens = ((98, 136, 58), (114, 150, 66), (84, 122, 52))
    leaves(spray, lines, 5, 0.200, 1.0, greens, first=0.14, notch=9, ring=(78, 84, 44), fold=0.06, open_angle=0.8)
    return spray.done()


def umbel():
    spray = Spray(101)
    rng = spray.rng
    middle = np.array([SIDE * 0.5, SIDE * 0.43])
    spray.stem([(SIDE * 0.5, SIDE * 0.97), (SIDE * 0.485, SIDE * 0.7), tuple(middle)], FINE * 2.0, (112, 134, 66))
    heads = []
    for k in range(24):
        r = SIDE * 0.38 * np.sqrt((k + 0.3) / 24)
        a = k * 2.39996
        heads.append((r, middle + r * np.array([np.cos(a), np.sin(a) * 0.86])))
    for r, at in sorted(heads, key=lambda s: -s[0]):
        turn = rng.uniform(0, 6.28)
        tone = np.array((222, 34, 40)) * rng.uniform(0.68, 1.08)
        for k in range(5):
            size = SIDE * 0.088 * rng.uniform(0.9, 1.1)
            spray.stamp(blade(size, size * 0.78, tone * rng.uniform(0.92, 1.1), point=0.95, vein=0.04, fold=0.06), at, turn + k * 1.2566, 0.24)
        draw = ImageDraw.Draw(spray.page)
        draw.ellipse((at[0] - FINE * 0.7, at[1] - FINE * 0.7, at[0] + FINE * 0.7, at[1] + FINE * 0.7), fill=(250, 214, 150, 255))
    return spray.done()


def paint():
    import etcgen

    page = Image.new("RGBA", SIZE)
    art = {
        "vine_a": lambda: vine(11), "vine_b": lambda: vine(29), "bloom_a": lambda: bloom(5), "bloom_b": lambda: bloom(43),
        "lemon": lemon, "basil": basil, "geranium": geranium, "umbel": umbel,
    }
    for name in NAMES:
        tile = np.array(art[name]())
        tile[[0, -1]] = 0
        tile[:, [0, -1]] = 0
        page.paste(Image.fromarray(tile, "RGBA"), cell(name))
    pixels = np.array(page)
    pixels[pixels[..., 3] < 10] = 0
    return etcgen.dilate(Image.fromarray(pixels, "RGBA"))


def write(folder):
    import etcgen

    folder.mkdir(parents=True, exist_ok=True)
    png = folder / "islands_climbers.png"
    paint().quantize(256, Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(png, optimize=True)
    entry = {"p": ETC, "src": [ETC.replace(".etc", ".png")], "w": SIZE[0], "h": SIZE[1], "n": 7, "flag": 1, "rgba": True, "rf": "-", "mf": "F"}
    with Image.open(png) as image:
        chain = etcgen.mip_chain(image.convert("RGBA"), entry["n"], entry["mf"])
    data = etcgen.encode_chain(chain, True, 1)
    (folder / "islands_climbers.etc").write_bytes(data)
    entry["s"] = hashlib.sha256(png.read_bytes()).hexdigest()
    entry["o"] = hashlib.sha256(data).hexdigest()
    return entry


if __name__ == "__main__":
    os.environ.setdefault("TMPDIR", os.path.expanduser("~/ssd/tmp"))
    print(json.dumps(write(Path(sys.argv[1])), separators=(",", ":")))
