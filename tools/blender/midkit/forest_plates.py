"""Paint the Forest Camp prop atlas at 2048x1024 from 2k CC0 photographs.

Usage: python forest_plates.py plate_directory output_directory
Missing plates are fetched from Poly Haven into plate_directory. The cells keep the
places they have in forest_surfaces.CELLS, so texture coordinates do not change.
"""
import json
import sys
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import forest_bark
from forest_surfaces import CELLS as SMALL

SCALE = 2
SIZE = (2048, 1024)
PAD = 8
CELLS = {k: tuple(v * SCALE for v in box) for k, box in SMALL.items()}
SPAN = {k: (w - 2 * PAD, h - 2 * PAD) for k, (x, y, w, h) in CELLS.items()}
SPAN['shake'] = (1008, 320)
PLATES = ('bark_brown_01', 'bark_brown_02', 'rough_wood', 'dark_planks', 'weathered_brown_planks', 'weathered_planks', 'old_planks_02',
          'roof_slates_02', 'rock_boulder_dry', 'rock_boulder_cracked', 'mossy_rock', 'moss_wood', 'castle_wall_slates', 'rusty_metal_02',
          'green_metal_rust')
FILES = {'d': 'Diffuse', 'ao': 'AO', 'h': 'Displacement', 'n': 'nor_gl'}
LUMA = np.array([.27, .6, .13])
plates = Path('.')


def fetch(name):
    if all((plates / f'{name}.{kind}.jpg').exists() for kind in FILES):
        return

    def read(url):
        return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'asset-fetch/1.0'}), timeout=60).read()

    listing = json.loads(read(f'https://api.polyhaven.com/files/{name}'))

    for kind, key in FILES.items():
        (plates / f'{name}.{kind}.jpg').write_bytes(read(listing[key]['2k']['jpg']['url']))


@lru_cache(maxsize=None)
def plate(name, kind):
    return np.asarray(Image.open(plates / f'{name}.{kind}.jpg').convert('L' if kind in ('ao', 'h') else 'RGB').resize((2048, 2048), Image.Resampling.LANCZOS), np.float32)


def shrink(data, size):
    bands = [data] if data.ndim == 2 else [data[..., i] for i in range(3)]
    out = [np.asarray(Image.fromarray(band.astype(np.float32)).resize(size, Image.Resampling.LANCZOS), float) for band in bands]

    return out[0] if data.ndim == 2 else np.stack(out, -1)


def soft(data, radius):
    if data.ndim == 3:
        return np.stack([soft(data[..., i], radius) for i in range(3)], -1)

    pad = int(radius * 3) + 1
    wide = Image.fromarray(np.pad(data, pad, mode='reflect').astype(np.float32))
    near = np.asarray(wide.resize(wide.size), np.float32)
    x = np.arange(-pad, pad + 1)
    kernel = np.exp(-.5 * (x / radius) ** 2)
    kernel /= kernel.sum()
    near = np.apply_along_axis(np.convolve, 0, near, kernel, 'valid')

    return np.apply_along_axis(np.convolve, 1, near, kernel, 'valid') if near.ndim == 2 else near


def photo(name, box, size, turn=False, light=.5, deep=1.0, sun=(-.25, .55)):
    x, y, w, h = box
    rows, cols = (np.arange(y, y + h) % 2048), (np.arange(x, x + w) % 2048)

    def cut(kind):
        data = plate(name, kind)
        data = np.rot90(data) if turn else data

        return shrink(data[np.ix_(rows, cols)], size)

    rgb, shade, height, facing = cut('d'), cut('ao') / 255, cut('h') / 255, cut('n') / 127.5 - 1
    nx, ny = (-facing[..., 1], facing[..., 0]) if turn else (facing[..., 0], facing[..., 1])
    lit = 1 + light * (nx * sun[0] + ny * sun[1])
    level = (height - height.min()) / max(np.ptp(height), 1e-3)
    pit = level - soft(level, max(size[1] / 40, 2))

    return rgb * (np.clip(shade, .05, 1) ** (1.1 * deep) * np.clip(lit, .5, 1.5) * np.clip(1 + 1.2 * deep * pit, .45, 1.3))[..., None], level


def grade(rgb, mean, contrast=1.0, chroma=.5, even=0):
    level = np.maximum(rgb @ LUMA, 1e-3)
    hue = rgb / level[..., None]
    hue = hue / hue.mean((0, 1))

    if even:
        level = level / np.maximum(soft(level, even), 1) * level.mean()

    gain = np.maximum(1 + (level / level.mean() - 1) * contrast, .08)

    return np.asarray(mean, float) * gain[..., None] * (1 + (np.clip(hue, .6, 1.6) - 1) * chroma)


def crisp(rgb, amount=.5, radius=.9):
    return rgb + (rgb - soft(rgb, radius)) * amount


def noise(shape, cells, seed):
    grid = np.random.default_rng(seed).uniform(0, 1, (cells[1], cells[0])).astype(np.float32)

    return np.clip(np.asarray(Image.fromarray(grid).resize((shape[1], shape[0]), Image.Resampling.BICUBIC), float), 0, 1)


def cloud(shape, cells, seed, octaves=4):
    total, weight = 0, 0

    for k in range(octaves):
        total = total + noise(shape, (min(cells[0] << k, shape[1]), min(cells[1] << k, shape[0])), seed + k) * .55 ** k
        weight += .55 ** k

    return total / weight


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def settle(rgb, mean, spread=.32):
    rgb = np.maximum(rgb, 1)
    level = rgb @ LUMA
    tone = np.log(level)
    low, mid, high = np.percentile(tone, (16, 50, 84))
    tone = (tone - mid) / max((high - low) / 2, 1e-3) * spread
    tone = np.exp(np.where(tone > 0, 1.1 * np.tanh(tone / 1.1), 1.6 * np.tanh(tone / 1.6)))
    hue = rgb / level[..., None]
    out = hue * tone[..., None]

    return out * (np.asarray(mean, float) / out.mean((0, 1)))


def blend(under, over, mask):
    return under + (over - under) * np.asarray(mask)[..., None]


def nail(rgb, x, y, run=(1, 0), size=1.7, rust=.8):
    gy, gx = np.mgrid[:rgb.shape[0], :rgb.shape[1]]
    r = np.hypot(gx - x, gy - y)
    along, across = (gx - x) * run[0] + (gy - y) * run[1], (gx - x) * run[1] - (gy - y) * run[0]
    rgb *= (1 - .5 * np.exp(-(np.hypot(gx - x - .6, gy - y - .9) / (size * 1.5)) ** 2))[..., None]
    trail = np.exp(-(across / (size * .8)) ** 2) * np.clip(1 - along / (size * 22), 0, 1) * (along > 0) * rust
    rgb *= 1 - trail[..., None] * np.array([.18, .34, .46])
    head = np.clip(size + .5 - r, 0, 1)[..., None]
    shine = 1 + .5 * np.clip((-(gx - x) - (gy - y)) / (size * 2), -.6, .8)
    rgb[:] = rgb * (1 - head) + np.array([98, 90, 82]) * shine[..., None] * head


def bevel(count, gap=1.4, round_=5.0):
    y = np.arange(count) + .5
    near = np.minimum(y, count - y)
    line = 1 - .80 * np.exp(-(near / gap) ** 2) - .20 * np.exp(-near / round_)
    line += .16 * np.exp(-((y - gap * 2.6) / 1.3) ** 2)

    return line


def bark():
    made, _ = forest_bark.tile(plates)

    return forest_bark.wrap(made, PAD, PAD)


def rough(box, mean, size, contrast=1.15, chroma=.35, even=26, source='rough_wood', turn=True, deep=1.2):
    rgb, level = photo(source, box, size, turn=turn, light=.8, deep=deep)

    return grade(rgb, mean, contrast, chroma, even), level


def log(seed, box):
    w, h = SPAN['log0']
    rgb, level = rough(box, (158, 122, 84), (w, h), 1.35, .5, 40, deep=1.6)
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:h, :w] + .5
    up = y / h
    form = .42 + .60 * np.sin(np.pi * np.clip(.10 + .80 * up, 0, 1)) ** .7
    form *= 1 + .12 * up
    form *= 1 - .62 * np.exp(-up / .07) - .40 * np.exp(-(1 - up) / .05)

    for _ in range(5):
        at, start, run = rng.uniform(.25, .82) * h, rng.uniform(0, w * .75), rng.uniform(80, 260)
        line = at + 3 * np.sin((x - start) / 38 + rng.uniform(0, 6)) + .8 * np.sin(x / 7.3 + seed)
        reach = np.clip(np.minimum(x - start, start + run - x) / 40, 0, 1)
        width = .7 + 1.3 * reach
        form *= 1 - .75 * np.exp(-((y - line) / width) ** 2) * np.clip(reach * 3, 0, 1)
        form *= 1 + .22 * np.exp(-((y - line - 2.6) / 1.3) ** 2) * reach

    for _ in range(4):
        cx, cy, wide = rng.uniform(24, w - 24), rng.uniform(.3, .78) * h, rng.uniform(3.4, 6)
        r = np.hypot((x - cx) / 1.7, y - cy)
        rgb = blend(rgb, rgb * np.array([.62, .50, .40]), np.exp(-(r / wide) ** 4))
        form *= 1 - .32 * np.exp(-((r - wide * 1.25) / 1.0) ** 2) + .10 * np.sin(r * 2.2) * np.exp(-(r / (wide * 2)) ** 2)

    strip = step(.60, .70, cloud((h, w), (9, 3), seed + 40, 4)) * step(.25, .6, up) * (up < .96)
    hide, _ = photo('bark_brown_01', (seed * 90 % 900, 500, 1500, 420), (w, h), turn=True, light=.9, deep=1.4)
    rgb = blend(rgb, grade(hide, (98, 76, 54), 1.1, .4), strip * .55)
    weather = cloud((h, w), (10, 3), seed + 1, 3)
    out = rgb * form[..., None]
    gray = (out @ LUMA)[..., None] * np.array([1.04, .99, .92])

    return crisp(blend(out, gray, (.15 + .55 * weather * up)), .5)


def wall():
    w, h = SPAN['wall'][0], CELLS['wall'][3]
    row = h // 8
    tops = (243, 1819, 716, 875, 558, 1344, 1031, 399)
    out = np.empty((h, w, 3))

    for i, tone in enumerate((1.08, 1.0, .90, 1.04, .97, .86, 1.10, .94)):
        rgb, _ = photo('weathered_brown_planks', ((i * 613) % 2048, tops[i], 2048, 146), (w, row), light=.7, deep=1.0)
        board = grade(rgb, np.array([168, 134, 98]) * tone, 1.5, .3, 30)
        x = np.arange(w) / w
        board *= bevel(row, 1.5 if i % 2 == 0 else 1.1, 3)[:, None, None]
        ragged = cloud((row, w), (60, 4), 40 + i, 4)
        damp = np.clip(np.exp(-x / .06) * (.7 + 1.2 * ragged), 0, 1) * .9
        board = blend(board, (board @ LUMA)[..., None] * np.array([.62, .58, .48]), damp)
        moss = np.exp(-x / .05) * step(.52, .66, ragged)
        board = blend(board, (board @ LUMA)[..., None] * np.array([.80, .88, .48]), moss * .5)
        bleach = step(.45, .75, cloud((row, w), (14, 2), 70 + i, 3)) * step(.12, .5, x)
        board = blend(board, (board @ LUMA)[..., None] * np.array([1.12, 1.06, .97]), bleach * .5)
        board *= (1 - .16 * np.exp(-(1 - x) / .05))[None, :, None]

        for along in (.045, .52, .955):
            nail(board, along * w, row * .5, (-1, 0), 1.4)

        out[i * row:(i + 1) * row] = crisp(board, .45)

    return out


def strips(name, boxes, mean, contrast=1.2, chroma=.35):
    w, h = SPAN[name][0], CELLS[name][3]
    row = h // len(boxes)
    out = np.empty((h, w, 3))

    for i, (source, turn, box) in enumerate(boxes):
        board, _ = rough(box, np.array(mean) * (1.06, .93, 1.0, .88)[i], (w, row), contrast, chroma, 24, source, turn)
        x = np.arange(w) + .5
        board *= bevel(row, 1.3, 3.5)[:, None, None]
        board *= (1 - .50 * np.exp(-x / 4) - .50 * np.exp(-(w - x) / 4))[None, :, None]
        nail(board, 17, row / 2, rust=.4)
        nail(board, w - 18, row / 2, (-1, 0), rust=.4)
        out[i * row:(i + 1) * row] = crisp(board, .45)

    return out


def deck():
    w, h = SPAN['deck'][0], CELLS['deck'][3]
    rows, tall = 12, h // 12
    out = np.empty((h, w, 3))
    rng = np.random.default_rng(31)

    for i in range(rows):
        top = (254, 538, 831, 1119, 1413, 1721)[i % 6]
        rgb, _ = photo('old_planks_02', (int(rng.integers(0, 2048)), top, 2048, 272), (w, tall), turn=True, light=.7, deep=1.0)
        board = grade(rgb, np.array([160, 130, 98]) * rng.uniform(.84, 1.10), 1.5, .5, 20)
        y = np.arange(tall)
        board *= np.interp(y, [0, 1, 2, 3, tall - 3, tall - 1], [.30, .62, 1.12, 1.02, .98, .80])[:, None, None]
        joint = int(rng.integers(60, w - 60))
        board[:, joint] *= .35
        board[:, joint + 1] *= 1.12

        for side in (-5, 6):
            nail(board, joint + side, tall * .32, size=.9, rust=.2)
            nail(board, joint + side, tall * .74, size=.9, rust=.2)

        out[i * tall:(i + 1) * tall] = board

    tread = cloud((h, w), (10, 6), 33, 3)

    return crisp(out * (.86 + .28 * tread)[..., None], .35)


def shakes():
    w, h = SPAN['shake']
    tile = 694
    rgb, level = photo('roof_slates_02', (0, 24, 2048, 2048), (tile, tile), light=.8, deep=1.1)
    out = np.concatenate([rgb, rgb], 1)[:h, :w]
    out = grade(out, (140, 129, 114), 1.12, .5, 90)
    age = cloud((h, w), (30, 9), 9, 4)
    out *= (.78 + .44 * age)[..., None]
    warm = noise((h, w), (84, 26), 10)
    out *= 1 + (warm[..., None] - .5) * np.array([.10, .01, -.10])
    moss = step(.60, .74, cloud((h, w), (16, 8), 12, 5))
    out = blend(out, (out @ LUMA)[..., None] * np.array([.78, .88, .50]), moss * .30)

    return crisp(out, .35)


def metal():
    w, h = SPAN['metal'][0], SPAN['metal'][1]
    y, x = np.mgrid[:h, :w]
    rng = np.random.default_rng(1941)
    lane, bay = x % 42, x // 42
    fade = rng.uniform(-.09, .07, bay.max() + 1)[bay]
    rib = .30 * np.exp(-((lane - 2.6) / 1.4) ** 2) - .46 * np.exp(-((lane - 6.2) / 1.8) ** 2) - .14 * np.exp(-(lane - 6.2).clip(0) / 5) - .30 * np.exp(-(lane / 1.1) ** 2)
    rib += .05 * np.exp(-((lane - 20) / 2.0) ** 2) - .05 * np.exp(-((lane - 23.5) / 1.6) ** 2)
    fall = y / h
    scan, _ = photo('green_metal_rust', (0, 0, 2048, 1200), (w, h), light=.5)
    fine = np.clip(scan @ LUMA / (scan @ LUMA).mean() - 1, -.3, .5)
    chalk = cloud((h, w), (130, 3), 5, 3) * .24 + cloud((h, w), (26, 8), 6, 4) * .20 - .22
    rgb = np.array([94, 118, 106]) * (1 + fade + rib + chalk + fine * .4)[..., None]
    fresh, _ = photo('rusty_metal_02', (0, 0, 2048, 1024), (w, h), light=.4)
    eaten = np.clip((fresh[..., 0] - fresh[..., 2]) / 150, 0, 1)
    run = cloud((h, w), (240, 2), 7, 2)
    where = np.clip((run - .60) * 3.2, 0, 1) * np.clip((fall - .1) * 1.3, 0, 1)
    where = np.maximum(where, np.exp(-(1 - fall) / .03) * (.35 + .8 * noise((h, w), (120, 2), 8)))
    where = np.maximum(where, np.exp(-(lane / 2.6) ** 2) * np.clip(noise((h, w), (120, 8), 12) - .55, 0, 1) * 2.4)
    rust = np.clip(where * (.25 + 1.0 * eaten), 0, .88)
    rgb = blend(rgb, np.array([128, 80, 52]) * (.65 + .7 * cloud((h, w), (200, 40), 13, 2))[..., None] * (1 + .7 * rib)[..., None], rust)
    rgb *= (1 - .28 * np.exp(-fall / .04))[..., None]

    for at in (.06, .37, .68, .95):
        for k in range(bay.max() + 1):
            nail(rgb, min(k * 42 + 13, w - 2), at * h, (0, 1), .8, .3)

    return rgb


def rock():
    w, h = SPAN['rock']
    first, level = photo('rock_boulder_dry', (0, 0, 2048, 2048), (w, h), light=1.0, deep=1.5)
    gray = grade(first, (142, 139, 130), 1.35, .5, 90)
    pits, pit_level = photo('rock_boulder_cracked', (200, 100, 1700, 1700), (w, h), light=1.1, deep=1.6)
    gray *= (.35 + .65 * np.clip(pits @ LUMA / soft(pits @ LUMA, 40), .3, 1.6))[..., None]
    lichen, spot = photo('mossy_rock', (0, 0, 2048, 2048), (w, h), light=.7, deep=1.0)
    field = cloud((h, w), (5, 5), 21, 5)
    mask = step(.54, .64, field)
    out = blend(gray, grade(lichen, (118, 121, 94), 1.1, .7, 90), mask * .8)

    return crisp(out, .5)


def fieldstone():
    w, h = SPAN['fieldstone']
    rgb, _ = photo('castle_wall_slates', (0, 0, 3000, 2048), (w, h), light=.8, deep=.8)
    out = grade(rgb, (126, 121, 110), 1.25, .55, 70)
    damp = cloud((h, w), (8, 8), 19, 4)

    out = crisp(out * (.82 + .36 * damp)[..., None], .5)
    out[-courses(w).shape[0]:] = courses(w)

    return out


def courses(w):
    tall, rows = 72, 2
    row = tall // rows
    face, _ = photo('rock_boulder_dry', (300, 900, 1700, 500), (w, tall), light=1.0, deep=1.2)
    face = grade(face, (128, 123, 113), 1.2, .5, 18)
    rng = np.random.default_rng(87)
    out = np.empty((tall, w, 3))

    for r in range(rows):
        cuts = [0]

        while cuts[-1] < w - 10:
            cuts.append(min(cuts[-1] + int(rng.integers(11, 24)), w))

        cuts[-1] = w

        for a, b in zip(cuts, cuts[1:]):
            y, x = np.mgrid[:row, :b - a] + .5
            near = np.minimum(np.minimum(x, b - a - x) * 1.6, np.minimum(y, row - y)) + rng.uniform(-.6, .6)
            lit = 1 - .66 * np.exp(-(near / 1.7) ** 2) + .15 * np.exp(-((y - 4) / 2) ** 2) - .12 * y / row
            tone = rng.uniform(.80, 1.16) * (1 + rng.uniform(-.04, .04) * np.array([1, 0, -1]))
            out[r * row:(r + 1) * row, a:b] = face[r * row:(r + 1) * row, a:b] * lit[..., None] * tone

    return crisp(out, .3)


def block():
    w, h = SPAN['block']
    rgb, _ = photo('rock_boulder_dry', (560, 240, 1000, 1000), (w, h), light=1.1, deep=1.5)
    out = grade(rgb, (146, 143, 134), 1.3, .5, 50)
    y, x = np.mgrid[:h, :w] + .5
    edge = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) + 6 * cloud((h, w), (20, 20), 51, 3) - 2.5
    out *= (1 - .55 * np.exp(-edge.clip(0) / 4) + .16 * np.exp(-((edge - 9) / 4) ** 2))[..., None]
    out *= (1.05 - .16 * y / h)[..., None]
    chips = step(.66, .72, cloud((h, w), (18, 18), 54, 3)) * np.exp(-edge.clip(0) / 22)
    out = blend(out, np.array([168, 164, 152]) * (out @ LUMA / 140)[..., None], chips * .6)
    lichen = step(.62, .72, cloud((h, w), (7, 7), 58, 5))
    out = blend(out, (out @ LUMA)[..., None] * np.array([.86, .90, .66]), lichen * .6)

    return crisp(out, .5)


def end():
    w, h = SPAN['end']
    y, x = (np.mgrid[:h, :w] + .5) / h * 2 - 1
    r, turn = np.hypot(x, y), np.arctan2(y, x)
    edge = r * (1 + .018 * np.sin(turn * 3 + 1) + .010 * np.sin(turn * 7 + 2)) + (cloud((h, w), (24, 24), 3, 2) - .5) * .02
    source = np.asarray(Image.open(HERE / 'forest_sources/tree_end_005.jpg').convert('RGB').crop((150, 120, 950, 920)), np.float32)
    face = shrink(source, (w, h)) @ LUMA
    grain = np.clip(face / soft(face, 12), .7, 1.3) ** .55
    ax, ay = x - .04, y - .02
    lean = np.arctan2(ay, ax)
    age = np.hypot(ax, ay) * (1 + .035 * np.sin(lean * 3 + 1) + .015 * np.sin(lean * 7)) + (cloud((h, w), (7, 7), 5, 3) - .5) * .025
    out = blend(np.full((h, w, 3), (230, 201, 146.)), np.array([224, 176, 114.]), step(.42, .08, age))
    out *= (grain * (1 + .045 * np.sin(age * 150)))[..., None]

    for at, dark in ((.055, .55), (.16, .50), (.28, .60), (.40, .48), (.51, .58), (.61, .50)):
        gap = age - at
        late = np.where(gap < 0, np.exp(gap / .026), np.exp(-gap / .012))
        out *= 1 - np.array([.85, 1.0, 1.15]) * (dark * late)[..., None]

    for at, start, girth in ((.5, .10, .016), (2.55, .22, .018), (-1.5, .34, .014), (-2.6, .46, .012), (1.5, .50, .012), (-.6, .52, .010)):
        off = np.angle(np.exp(1j * (turn - at - .10 * np.sin(r * 9 + at) - .02 * np.sin(r * 41))))
        crack = np.exp(-(off * r / (girth * (.3 + r))) ** 2) * step(start, start + .10, r) * (np.abs(off) < 1.2)
        out *= (1 - .72 * crack)[..., None]

    band = step(.400, .455, edge + (cloud((h, w), (9, 9), 5, 2) - .5) * .05)
    ray = turn / (2 * np.pi) * 34 + np.interp(turn, np.linspace(-np.pi, np.pi, 12), [0, .4, -.3, .5, .1, -.4, .3, -.2, .5, -.1, .3, 0])
    near = np.abs(ray - np.rint(ray)) / 34 * 2 * np.pi * r
    depth = .44 + .16 * (np.sin(np.rint(ray) * 12.9) * 43758.5 % 1)
    split = np.exp(-(near / .0095) ** 2) * step(depth, depth + .12, edge)
    out *= 1 - band[..., None] * np.array([.36, .43, .47])
    out *= (1 - .62 * split)[..., None]

    skin, _ = photo('bark_brown_01', (500, 200, 700, 700), (w, h), light=.7, deep=.8)
    hide = settle(grade(skin, (66, 48, 34), 1.2, .4), (66, 48, 34), .34)
    out = blend(out, np.array([58, 38, 24.]), step(.690, .704, edge))

    return crisp(blend(out, hide, step(.722, .742, edge)), .4)


def lamp(rgb):
    x, y, w, h = PANE
    v, u = np.mgrid[:h, :w] + .5
    near = np.minimum(np.minimum(u, w - u), np.minimum(v, h - v))
    glow = np.exp(-(((u - w / 2) / (w * .34)) ** 2 + ((v - h * .56) / (h * .30)) ** 2))
    glass = np.array([150, 132, 92.]) + glow[..., None] * np.array([98, 78, 28.])
    glass *= (.90 + .20 * cloud((h, w), (8, 12), 77, 3))[..., None]
    glass = blend(glass, np.array([92, 82, 62.]), step(.55, .95, v / h) * .45 + step(.16, .0, v / h) * .35)
    glass += (np.exp(-((u + v * .5 - w * .62) / 3.2) ** 2) * 34)[..., None]
    wire = np.minimum(np.abs(u - w / 2), np.abs(v - h * .5))
    steel = np.array([58, 66, 58.]) * (.85 + .35 * noise((h, w), (30, 40), 78))[..., None]
    steel = blend(steel, np.array([120, 72, 42.]), step(.60, .75, cloud((h, w), (10, 14), 79, 3)) * .7)
    glass *= (1 - .45 * np.exp(-np.maximum(near - 6, 0) / 3.0))[..., None]
    glass *= (1 - .35 * np.exp(-np.maximum(wire - 1.4, 0) / 1.6))[..., None]
    pane = blend(glass, steel, np.maximum(step(6.6, 5.6, near), step(1.9, 1.1, wire)))
    pane *= (1 + .35 * np.exp(-((near - 4.6) / .8) ** 2))[..., None]
    rgb[y:y + h, x:x + w] = pane

    return rgb


def moss():
    return forest_bark.moss_tile(*forest_bark.tile(plates))


def char():
    w, h = SPAN['char']
    rgb, level = photo('bark_brown_01', (300, 200, 620, 440), (w, h), turn=True, light=.8, deep=.8)
    out = grade(rgb, (60, 56, 53), 1.4, .1)
    ash = step(.55, .75, cloud((h, w), (12, 8), 81, 4)) * step(.4, .7, level)

    return crisp(blend(out, np.array([158, 154, 148.]), ash * .65), .5)


def steel():
    w, h = SPAN['steel']
    y, x = np.mgrid[:h, :w]
    level = np.interp(y, [0, 3, 8, 16, h - 6, h - 1], [62, 178, 146, 132, 104, 60])
    worn, _ = photo('rusty_metal_02', (300, 300, 1400, 190), (w, h), light=.4)
    eaten = np.clip((worn[..., 0] - worn[..., 2]) / 160, 0, 1) * cloud((h, w), (12, 2), 71, 3) * 1.4
    brushed = 1 + .10 * (noise((h, w), (30, h), 72) - .5)
    rgb = (level * brushed)[..., None] * np.array([1.0, .99, .95])
    rgb = blend(rgb, np.array([124, 78, 50]) * (level / 135)[..., None], np.clip(eaten, 0, .85))

    for cx in (28, 92, 148, 212):
        nail(rgb, cx, h / 2, (0, 1), 3.2, .5)

    return rgb


def weave(shape, tone, seed, thread=.10):
    h, w = shape
    y, x = np.mgrid[:h, :w]
    line = .5 * (np.sin(x * np.pi * .86) + np.sin(y * np.pi * .86))
    slub = noise(shape, (w // 2, h // 24), seed) + noise(shape, (w // 24, h // 2), seed + 1) - 1

    return np.asarray(tone, float) * (1 + thread * .35 * line + thread * slub)[..., None]


def gores():
    from forest_surfaces import drape, seam, soil

    w, h = SPAN['olive']
    out = np.empty((h, w, 3))
    half = w // 2

    for k in range(2):
        folds = [(.02, .98, .55, .40, .034), (.02, .98, .30, .15, .030), (.98, .98, .50, .55, .034), (.98, .98, .72, .12, .028),
                 (.50, .02, .20, .50, .022), (.50, .02, .78, .45, .022), (.02, .55, .60, .62, .022)]
        folds = [(1 - a, b, 1 - c, d, e) for a, b, c, d, e in folds] if k else folds
        level = drape((h, half), folds, 301 + k * 9, ((0, 1, .55, .10, .013), (0, 1, .76, .09, .016)))

        for at in (2, half - 4):
            seam(level, at, True, 6)

        seam(level, int(h * .30), False, 6)
        y = np.linspace(0, 1, h)[:, None]
        fade = np.clip(1 - y * 1.5, 0, 1) * .6 + .35 * cloud((h, half), (7, 9), 320 + k, 4)
        rgb = blend(weave((h, half), (84, 88, 58), 340 + k), np.array([126, 124, 94.]), np.broadcast_to(fade, (h, half)))
        rgb = rgb * level[..., None]
        dirt = soil(level, 330 + k) * (.5 + cloud((h, half), (24, 24), 335 + k, 3)) * .85
        out[:, k * half:(k + 1) * half] = blend(rgb, np.array([84, 70, 52]) * level[..., None], np.clip(dirt, 0, .9))

    return out


def cloth(name, tone, folds, seed, hems):
    from forest_surfaces import drape, seam, soil

    w, h = SPAN[name]
    level = drape((h, w), folds, seed, ((0, 1, .45, .08, .012), (0, 1, .74, .10, .015)))

    for at, vertical in hems:
        seam(level, int((w if vertical else h) * at), vertical, 7)

    rgb = weave((h, w), tone, seed + 5, .12)
    rgb *= (.80 + .40 * cloud((h, w), (5, 5), seed + 9, 4))[..., None] * level[..., None]
    dirt = np.clip(soil(level, seed + 12) * (.4 + 1.2 * cloud((h, w), (20, 20), seed + 14, 3)), 0, .85)
    rgb = blend(rgb, np.array([92, 76, 55]) * level[..., None], dirt)

    return rgb


def pane():
    w, h = SPAN['pane']
    y, x = np.mgrid[:h, :w] / np.array([h, w]).reshape(2, 1, 1)
    sky = blend(np.broadcast_to(np.array([112, 138, 158.]), (h, w, 3)), np.array([64, 86, 104.]), y)
    veil = step(.42, .68, cloud((h, w), (4, 6), 501, 5)) * step(.75, .2, y)
    sky = blend(sky, np.array([170, 184, 192.]), veil * .55)
    trees = sheet('pane', (768, 512)) @ LUMA
    dark = step(.80, .42, trees / np.maximum(np.percentile(trees, 90), 1)) * step(.30, .42, y)
    rgb = blend(sky, np.array([24, 33, 34.]), soft(dark, .8) * .88)
    room = step(.60, 1, y)
    rgb = blend(rgb, np.array([20, 22, 23.]), room * .60)
    streak = np.exp(-(((x + y * .55 - .52) / .055) ** 2)) * .16 + np.exp(-(((x + y * .55 - .70) / .02) ** 2)) * .12
    rgb += np.array([190, 200, 206]) * streak[..., None] * (.6 + .4 * (1 - y))[..., None]
    near = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    dust = np.exp(-near / .035) * (.3 + .8 * cloud((h, w), (24, 24), 505, 3)) + .10 * step(.55, .8, cloud((h, w), (10, 14), 506, 4))
    rgb = blend(rgb, np.array([128, 122, 106.]), np.clip(dust, 0, 1) * .42)

    return rgb


def icebox():
    from forest_surfaces import soil

    w, h = SPAN['cooler']
    wide = 156
    y, x = np.mgrid[:h, :wide]
    body = np.array([146, 48, 38]) * (1 + .20 * (cloud((h, wide), (9, 7), 401, 4) - .5))[..., None]

    for at in (8, 147):
        body *= (1 - .45 * np.exp(-((x - at) / 1.6) ** 2) + .25 * np.exp(-((x - at - 3) / 1.6) ** 2))[..., None]

    band = (np.abs(y - 43) < 13) & (x > 14) & (x < 141)
    body[band] = (np.array([200, 188, 160]) * (.86 + .28 * cloud((h, wide), (30, 9), 402, 3))[..., None])[band]
    body[(np.abs(y - 28) < 1) | (np.abs(y - 58) < 1)] *= .55
    peak = 54 - np.maximum(20 - np.abs(x - 72) * .75, 13 - np.abs(x - 94) * .7)
    ink = np.clip(y - peak, 0, 1) * band * (y < 53)
    body = blend(body, np.array([78, 88, 82.]), ink * .92)
    lip = np.minimum(np.minimum(x, wide - 1 - x), h - 1 - y)
    scuff = step(.60, .68, cloud((h, wide), (34, 22), 403, 3)) * (.25 + .75 * np.exp(-lip / 9))
    body = blend(body, np.array([184, 164, 146.]), scuff * .75)
    rng = np.random.default_rng(404)

    for _ in range(16):
        cx, cy, lean = rng.uniform(8, 146), rng.uniform(8, h - 8), rng.uniform(-.5, .5)
        mark = np.exp(-((y - cy - lean * (x - cx)) / .7) ** 2) * (np.abs(x - cx) < rng.uniform(4, 17))
        body = blend(body, np.array([196, 164, 142.]), mark * .5)

    dirt = np.clip(soil(np.ones((h, wide)), 405, .20) * (.4 + cloud((h, wide), (30, 20), 408, 3)), 0, .9)
    body = blend(body, np.array([80, 66, 49.]), dirt)
    body *= (1 - .55 * np.exp(-y / 3.0))[..., None]
    y, x = np.mgrid[:h, :w - wide]
    lid = np.array([190, 184, 166]) * (.82 + .32 * cloud((h, w - wide), (7, 7), 406, 4))[..., None]
    rim = np.minimum(np.minimum(x - 4, w - wide - 1 - x), np.minimum(y, h - 1 - y))
    lid *= (1 - .45 * np.exp(-((rim - 12) / 1.5) ** 2) + .18 * np.exp(-((rim - 15) / 1.5) ** 2))[..., None]
    wear = step(.52, .72, cloud((h, w - wide), (14, 16), 407, 4))
    lid = blend(lid, np.array([112, 98, 76.]), wear * .55 + .5 * np.exp(-rim.clip(0) / 2.4))

    return np.concatenate([body, lid], 1)


def sheet(name, cell, mean=None, contrast=1.0, chroma=1.0):
    w, h = SPAN[name]
    x, y = cell
    painted = Image.open(HERE / 'camp_surfaces.jpg').convert('RGB').crop((x + 9, y + 9, x + 247, y + 247))
    rgb = crisp(np.asarray(painted.resize((w, h), Image.Resampling.LANCZOS), float), .6)

    return rgb if mean is None else grade(rgb, mean, contrast, chroma)


def fibres(rgb, seed, amount=.10):
    h, w = rgb.shape[:2]

    return rgb * (1 + amount * (noise((h, w), (w, h), seed) - .5) + amount * (cloud((h, w), (12, 8), seed + 1, 4) - .5) * 2)[..., None]


def charts():
    beams = (('rough_wood', True, (0, 60, 2048, 210)), ('dark_planks', False, (300, 328, 2048, 232)), ('rough_wood', True, (500, 1180, 2048, 210)), ('weathered_brown_planks', False, (900, 716, 2048, 146)))
    grays = (('rough_wood', True, (900, 420, 2048, 210)), ('dark_planks', False, (100, 824, 2048, 240)), ('rough_wood', True, (200, 1560, 2048, 210)), ('weathered_planks', True, (0, 1709, 2048, 206)))
    rust = [(.98, .02, .30, .60, .034), (.98, .02, .70, .95, .030), (.02, .98, .60, .50, .034), (.98, .98, .40, .55, .030), (.5, 0, .35, .7, .022)]
    linen = [(.02, .02, .50, .70, .026), (.98, .02, .55, .80, .028), (.5, .02, .42, .85, .022), (.02, .98, .40, .60, .020)]

    return {
        'log0': log(3, (0, 760, 2048, 470)),
        'log1': log(8, (700, 1300, 2048, 470)),
        'wall': wall(),
        'beam': strips('beam', beams, (166, 128, 90), 1.35, .4),
        'silver': strips('silver', grays, (150, 142, 128), 1.35, .3),
        'fieldstone': fieldstone(),
        'block': block(),
        'olive': gores(),
        'rust': cloth('rust', (146, 78, 54), rust, 610, ((.93, True), (.05, True), (.92, False))),
        'pane': pane(),
        'map': fibres(sheet('map', (768, 768), (172, 164, 128), 1.0, .85), 620),
        'fern': sheet('fern', (256, 768)),
        'leaf': sheet('leaf', (0, 768)),
        'cooler': icebox(),
        'steel': steel(),
        'white': lamp(np.full((SPAN['white'][1], SPAN['white'][0], 3), 255.0)),
        'char': char(),
        'linen': cloth('linen', (180, 164, 130), linen, 640, ((.36, True), (.95, True), (.06, False))),
        'moss': moss(),
        'end': end(),
        'shake': shakes(),
        'metal': metal(),
        'rock': rock(),
        'bark': bark(),
        'deck': deck(),
    }


PANE = (52, 0, 54, 78)
TONES = {
    'log0': ((139, 121, 99), .30),
    'log1': ((139, 121, 99), .30),
    'wall': ((140, 119, 96), .20),
    'beam': ((146, 124, 97), .25),
    'silver': ((156, 144, 126), .27),
    'fieldstone': ((128, 124, 114), .34),
    'block': ((133, 130, 122), .24),
    'olive': ((108, 104, 72), .27),
    'rust': ((124, 79, 60), .23),
    'char': ((70, 66, 62), .45),
    'linen': ((175, 159, 125), .15),
    'shake': ((133, 126, 113), .27),
    'metal': ((82, 102, 90), .13),
    'rock': ((135, 132, 120), .26),
    'deck': ((139, 113, 84), .21),
}


def build():
    atlas = Image.new('RGB', SIZE)

    for name, rgb in charts().items():
        if name in TONES:
            rgb = settle(rgb, *TONES[name])

        x, y, w, h = CELLS[name]
        top, left = (h - rgb.shape[0]) // 2, (w - rgb.shape[1]) // 2
        full = np.uint8(np.clip(rgb + .5, 0, 255))
        atlas.paste(Image.fromarray(np.pad(full, ((top, h - rgb.shape[0] - top), (left, w - rgb.shape[1] - left), (0, 0)), mode='edge')), (x, y))

    return atlas


if __name__ == '__main__':
    plates = Path(sys.argv[1])
    plates.mkdir(parents=True, exist_ok=True)

    for each in PLATES:
        fetch(each)

    destination = Path(sys.argv[2])
    destination.mkdir(parents=True, exist_ok=True)
    build().save(destination / 'forest_camp.jpg', quality=93, subsampling=0, optimize=True)
