"""Bake the Forest Camp surface atlas from CC0 photographs and the painted camp sheet.

Usage: python forest_surfaces.py texture_directory
The atlas keeps its 1024x512 size. CHARTS lists the usable pixels of every chart, gutters excluded.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
SOURCES = HERE / 'forest_sources'
SIZE = (1024, 512)
PAD = 4
CELLS = {
    'log0': (0, 0, 256, 64),
    'log1': (0, 64, 256, 64),
    'wall': (256, 0, 256, 128),
    'beam': (0, 128, 256, 64),
    'silver': (0, 192, 256, 64),
    'fieldstone': (256, 128, 128, 128),
    'block': (384, 128, 128, 128),
    'olive': (0, 256, 128, 128),
    'rust': (128, 256, 128, 128),
    'pane': (256, 256, 128, 128),
    'map': (384, 256, 128, 80),
    'fern': (384, 336, 80, 48),
    'leaf': (464, 336, 48, 48),
    'cooler': (0, 384, 128, 56),
    'steel': (0, 440, 128, 24),
    'white': (0, 464, 64, 48),
    'char': (64, 464, 64, 48),
    'linen': (128, 384, 128, 128),
    'moss': (256, 384, 128, 128),
    'end': (384, 384, 128, 128),
    'shake': (512, 0, 512, 160),
    'metal': (512, 160, 512, 96),
    'rock': (512, 256, 256, 256),
    'bark': (768, 256, 256, 160),
    'deck': (768, 416, 256, 96),
}
CHARTS = {k: (x + PAD, y + PAD, w - 2 * PAD, h - 2 * PAD) for k, (x, y, w, h) in CELLS.items()}
CHARTS['shake'] = (516, 0, 504, 160)
STRIPS = {'wall': 4, 'beam': 4, 'silver': 4}


def photo(name, box, size, *, turn=False, light=.6, depth=16.0):
    def layer(kind, mode):
        image = Image.open(SOURCES / f'{name}.{kind}.jpg').convert(mode)

        if turn:
            image = image.transpose(Image.Transpose.ROTATE_90)

        x, y, w, h = box
        wide = Image.new(mode, (1024, 1024))

        for at in ((0, 0), (512, 0), (0, 512), (512, 512)):
            wide.paste(image, at)

        return np.asarray(wide.crop((x, y, x + w, y + h)).resize(size, Image.Resampling.LANCZOS), float)

    rgb = layer('d', 'RGB')
    ao = layer('ao', 'L') / 255 if (SOURCES / f'{name}.ao.jpg').exists() else np.ones(rgb.shape[:2])
    height = layer('h', 'L') / 255
    dy, dx = np.gradient(height * depth)
    normal = 1 / np.sqrt(1 + dx * dx + dy * dy)
    lit = (.80 - .30 * dx + .52 * dy) * normal / .80
    cavity = height - np.asarray(Image.fromarray(np.uint8(height * 255)).filter(ImageFilter.GaussianBlur(5)), float) / 255

    return rgb * (ao ** .7 * (1 + light * (np.clip(lit, .6, 1.3) - 1)) * (1 + .7 * np.clip(cavity, -.3, .15)))[..., None]


def grade(rgb, mean, contrast=1.0, chroma=.45, local=0):
    level = rgb @ [.27, .6, .13]
    hue = rgb - level[..., None]
    base = level.mean()

    if local:
        blur = np.asarray(Image.fromarray(np.uint8(np.clip(level, 0, 255))).filter(ImageFilter.GaussianBlur(local)), float)
        level = level - .65 * (blur - base)

    mean = np.asarray(mean, float)
    gain = level / base
    gain = np.maximum(1 + (gain - 1) * contrast, .10)
    hue -= hue.mean((0, 1))

    return np.clip(mean * gain[..., None] + hue * chroma, 0, 255)


def crisp(rgb, amount=60):
    image = Image.fromarray(np.uint8(np.clip(rgb, 0, 255)))

    return np.asarray(image.filter(ImageFilter.UnsharpMask(1.0, amount, 0)), float)


def noise(shape, cells, seed):
    rng = np.random.default_rng(seed)
    grid = Image.fromarray(np.uint8(rng.uniform(0, 255, (cells[1], cells[0]))))

    return np.asarray(grid.resize((shape[1], shape[0]), Image.Resampling.BICUBIC), float) / 255


def nail(rgb, x, y, rust=True):
    gy, gx = np.mgrid[:rgb.shape[0], :rgb.shape[1]]
    r = np.hypot(gx - x, gy - y)
    rgb *= (1 - .45 * np.exp(-(r / 2.1) ** 2))[..., None]

    if rust:
        trail = np.exp(-((gy - y) / 1.1) ** 2) * np.clip(1 - (x - gx) / 16, 0, 1) * (gx < x)
        rgb *= 1 - trail[..., None] * np.array([.13, .25, .33])

    rgb[r < 1.1] = (92, 88, 82)


def comb(rgb, reach):
    pad = np.pad(rgb, ((0, 0), (reach, reach), (0, 0)), mode='reflect')
    total = sum(np.roll(pad, k, axis=1) for k in range(-reach, reach + 1)) / (2 * reach + 1)

    return total[:, reach:-reach]


def edges(count, power=.52, width=1.5):
    y = np.arange(count) + .5

    return 1 - power * np.exp(-np.minimum(y, count - y) / width)


def logs(seed, box):
    w, h = CHARTS['log0'][2:]
    rgb = grade(photo('dark_planks', box, (w, h)), (184, 145, 104), 1.4, .5, 12)
    y, x = (np.mgrid[:h, :w] + .5)
    up = y / h
    rng = np.random.default_rng(seed)
    form = .40 + .60 * np.sin(np.pi * np.clip(.10 + .80 * up, 0, 1)) ** .7
    form *= 1 + .12 * up
    form *= 1 - .55 * np.exp(-up / .085) - .38 * np.exp(-(1 - up) / .06)

    for _ in range(7):
        at, start, run = rng.uniform(.25, .85) * h, rng.uniform(0, w * .8), rng.uniform(40, 130)
        line = at + 1.6 * np.sin((x - start) / 17 + rng.uniform(0, 6))
        reach = np.clip(np.minimum(x - start, start + run - x) / 14, 0, 1)
        split = np.exp(-((y - line) / .75) ** 2) * reach
        form *= 1 - .62 * split
        form *= 1 + .16 * np.exp(-((y - line + 1.8) / .8) ** 2) * reach

    for _ in range(4):
        cx, cy = rng.uniform(12, w - 12), rng.uniform(.3, .8) * h
        r = np.hypot((x - cx) / 2.1, y - cy)
        form *= 1 - .50 * np.exp(-(r / 2.0) ** 2) - .17 * np.exp(-((r - 4.0) / 1.0) ** 2)

    weather = noise((h, w), (12, 4), seed + 1)
    rgb = rgb * form[..., None]
    gray = np.array([.95, 1.0, 1.08]) * (rgb @ [.27, .6, .13])[..., None]

    return crisp(rgb + (gray - rgb) * (.18 + .42 * weather * up)[..., None])


def wall():
    w, h = CHARTS['wall'][2:]
    row = 32
    out = np.empty((128, w, 3))

    for i, (top, tone) in enumerate(((177, 1.05), (99, .97), (217, .90), (138, 1.02))):
        board = photo('weathered_brown_planks', ((i * 131) % 400, top + 2, 512, 36), (w, row))
        board = crisp(grade(board, np.array([176, 139, 102]) * tone, 1.0, .35, 14))
        board = board * .45 + comb(board, 13) * .55
        x = np.arange(w) / w
        board *= edges(row, .62, 1.3)[:, None, None]
        board[1] *= 1.12
        base = np.exp(-x / .055)
        ragged = noise((row, w), (40, 6), 40 + i)
        damp = np.clip(base * (1.1 + .9 * ragged) , 0, 1)
        eave = np.exp(-(1 - x) / .06)
        board *= (1 - .10 * eave)[None, :, None]
        board *= 1 - damp[..., None] * np.array([.44, .38, .42])

        for along in (.045, .52, .955):
            nail(board, along * w, 8)
            nail(board, along * w, 24)

        out[i * row:(i + 1) * row] = board

    return out


def strips(name, source, boxes, mean, count, turn=False, chroma=.4, contrast=1.15):
    w = CHARTS[name][2]
    row = 64 // count
    out = np.empty((64, w, 3))

    for i, box in enumerate(boxes):
        board = grade(photo(source, box, (w, row), turn=turn), np.array(mean) * (1.05, .95, 1.0, .90)[i % 4], contrast, chroma, 14)
        board = crisp(board) * edges(row, .42, 1.1)[:, None, None]
        board[1] *= 1.10
        x = np.arange(w) + .5
        board *= (1 - .42 * np.exp(-x / 3.2) - .42 * np.exp(-(w - x) / 3.2))[None, :, None]
        nail(board, 8, row / 2, False)
        nail(board, w - 9, row / 2, False)
        out[i * row:(i + 1) * row] = board

    return out


def deck():
    w, h = CHARTS['deck'][2:]
    out = np.empty((h, w, 3))
    rng = np.random.default_rng(31)

    for i in range(h // 8):
        top = (12, 87, 163, 237)[i % 4]
        board = photo('old_planks_02', (int(rng.integers(0, 300)), top, 512, 68), (w, 8), turn=True)
        board = grade(board, np.array([160, 130, 98]) * rng.uniform(.86, 1.10), 1.1, .5, 10)
        board[0] *= .56
        board[1] *= 1.10
        joint = int(rng.integers(30, w - 30))
        board[:, joint] *= .5
        board[3:5, [max(joint - 3, 0), min(joint + 3, w - 1)]] *= .55
        out[i * 8:(i + 1) * 8] = board

    return crisp(out, 40)


def shakes():
    w, h = 504, 160
    tile = 347
    image = photo('roof_slates_02', (0, 6, 512, 512), (tile, tile))
    out = np.empty((h, w, 3))

    for x0 in range(0, w, tile):
        part = image[:h, :min(tile, w - x0)]
        out[:, x0:x0 + part.shape[1]] = part

    out = grade(out, (140, 127, 111), 1.05, .8)
    age = noise((h, w), (22, 7), 9)
    out *= (.86 + .28 * age)[..., None]
    warm = noise((h, w), (60, 14), 10)
    out *= 1 + (warm[..., None] - .5) * np.array([.16, .02, -.16])

    return crisp(out, 25)


def metal():
    w, h = CHARTS['metal'][2:]
    y, x = np.mgrid[:h, :w]
    rng = np.random.default_rng(1941)
    lane, bay = x % 21, x // 21
    fade = rng.uniform(-.06, .06, bay.max() + 1)[bay]
    rib = -.30 * np.exp(-((lane - 3.0) / 1.5) ** 2) + .34 * np.exp(-((lane - 1.0) / .9) ** 2) - .12 * np.exp(-((lane - 20) / 1.2) ** 2)
    fall = y / h
    chalk = noise((h, w), (70, 3), 5) * .13 + noise((h, w), (28, 9), 6) * .10 - .11
    rgb = np.array([94, 118, 106]) * (1 + fade + rib + chalk)[..., None]
    run = noise((h, w), (170, 2), 7)
    rust = np.clip((run - .66) * 1.8, 0, .55) * np.clip((fall - .15) * 1.4, 0, 1) * (.4 + .6 * noise((h, w), (300, 12), 14))
    rust = np.maximum(rust, np.exp(-(1 - fall) / .018) * (.15 + .5 * noise((h, w), (80, 1), 8)))
    rust = np.maximum(rust, np.exp(-(lane / 1.6) ** 2) * np.clip(noise((h, w), (90, 6), 12) - .62, 0, 1) * 2.2)
    rust = np.clip(rust, 0, .8)[..., None]
    rgb = rgb * (1 - rust) + np.array([126, 84, 58]) * (.8 + .5 * noise((h, w), (150, 30), 13))[..., None] * rust
    rgb *= (1 - .22 * np.exp(-fall / .05))[..., None]

    for at in (.06, .5, .94):
        for k in range(bay.max() + 1):
            rgb[int(at * h), min(k * 21 + 1, w - 1)] = (166, 168, 160)

    return rgb


def rock():
    w, h = CHARTS['rock'][2:]
    gray = grade(photo('rock_boulder_dry', (0, 0, 512, 512), (w, h), depth=24), (142, 139, 130), 1.0, .6, 40)
    lichen = grade(photo('mossy_rock', (0, 0, 512, 512), (w, h), depth=20), (122, 124, 98), .95, .7, 40)
    field = noise((h, w), (7, 7), 21) * .7 + noise((h, w), (26, 26), 22) * .3
    mask = np.clip((field - .52) * 5, 0, 1)[..., None] * .85
    out = gray + (lichen - gray) * mask
    y, x = np.mgrid[:h, :w]

    for k, (at, tilt, wave) in enumerate(((46, .16, 9), (118, -.10, 13), (196, .22, 8))):
        line = at + tilt * (x - w / 2) + wave * np.sin(x / 23 + k * 2) + 5 * np.sin(x / 7.1 + k)
        reach = np.clip(noise((h, w), (9, 1), 30 + k) * 2.4 - .6, 0, 1)
        out *= (1 - .52 * np.exp(-((y - line) / 1.5) ** 2) * reach)[..., None]
        out *= (1 + .20 * np.exp(-((y - line + 3.5) / 2.0) ** 2) * reach - .12 * np.exp(-np.clip(y - line, 0, 99) / 9) * (y > line) * reach)[..., None]

    return out


def bark():
    w, h = CHARTS['bark'][2:]
    plate = grade(photo('bark_brown_02', (0, 0, 372, 228), (w, h), turn=True, depth=30), (116, 90, 64), 1.12, .6, 30)
    level = plate @ [.27, .6, .13] / 87
    ridge = np.clip((level - .95) * 1.5, 0, 1)[..., None]
    out = plate + (level[..., None] * np.array([112, 98, 78]) - plate) * ridge * .45
    growth = noise((h, w), (7, 5), 61) * .62 + noise((h, w), (44, 28), 62) * .38
    cover = np.clip((growth - .655) * 9, 0, 1)
    tuft = .62 + .76 * noise((h, w), (124, 76), 63)
    green = np.array([80, 88, 42]) * (tuft * (.55 + .45 * np.clip(level, 0, 1.5)))[..., None]
    rim = np.clip(1 - np.abs(growth - .645) / .035, 0, 1)[..., None]
    out *= 1 - .22 * rim

    return crisp(out + (green - out) * (cover * .82)[..., None], 45)


def fieldstone():
    w, h = CHARTS['fieldstone'][2:]

    return crisp(grade(photo('castle_wall_slates', (0, 0, 380, 380), (w, h), depth=12), (128, 124, 114), .95, .5, 30))


def block():
    w, h = CHARTS['block'][2:]
    rgb = grade(photo('rock_boulder_dry', (150, 60, 240, 240), (w, h), depth=22), (146, 143, 134), 1.05, .55, 24)
    y, x = np.mgrid[:h, :w] + .5
    border = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) + 3 * noise((h, w), (16, 16), 51) - 1
    rgb *= (1 - .42 * np.exp(-border.clip(0) / 3.2) + .12 * np.exp(-((border - 8) / 3) ** 2))[..., None]
    rgb *= (1.05 - .16 * y / h)[..., None]

    return crisp(rgb)


def cut_end(rings):
    h, w = rings.shape[:2]
    y, x = (np.mgrid[:h, :w] + .5) / h * 2 - 1
    r, turn = np.hypot(x, y), np.arctan2(y, x)
    wobble = r * (1 + .05 * np.sin(turn * 3 + 1) + .03 * np.sin(turn * 7))
    out = grade(rings, (186, 150, 108), 1.25, .8)
    band = 1 - .09 * np.clip(np.sin(wobble * 46), 0, 1) - .09 * np.clip(np.sin(wobble * 19 + .6), 0, 1)
    heart = np.array([.92, .84, .76]) * np.exp(-(wobble / .42) ** 4)[..., None] + (1 - np.exp(-(wobble / .42) ** 4))[..., None]
    out = out * band[..., None] * heart

    for at, reach, girth in ((.4, .70, .014), (2.5, .84, .017), (-1.5, .50, .012)):
        lean = np.angle(np.exp(1j * (turn - at - .10 * np.sin(r * 9))))
        split = np.exp(-(lean * r / girth) ** 2) * np.clip((r - (.92 - reach)) * 8, 0, 1) * (np.cos(turn - at) > 0)
        out *= (1 - .60 * split)[..., None]

    stain = np.clip((noise((h, w), (5, 5), 91) - .5) * 2.2, 0, 1)[..., None]
    out = out * (1 - .3 * stain) + (out @ [.27, .6, .13])[..., None] * np.array([.86, .88, .90]) * .3 * stain
    rim = np.clip((wobble - .86) * 14, 0, 1)[..., None]

    return crisp(out * (1 - rim) + np.array([62, 48, 37]) * (.8 + .5 * noise((h, w), (40, 40), 92))[..., None] * rim)


def moss():
    w, h = CHARTS['moss'][2:]

    return crisp(grade(photo('mossy_rock', (0, 0, 256, 256), (w, h), depth=20), (88, 98, 62), 1.0, .6, 20))


def drape(shape, folds, seed, slack=(), cover=3):
    high, wide = shape[0] * 4, shape[1] * 4
    y, x = np.mgrid[:high, :wide] / np.array([high, wide]).reshape(2, 1, 1)
    height = .06 * noise((high, wide), (4, 4), seed) + .045 * noise((high, wide), (9, 8), seed + 1)

    for x0, y0, x1, y1, size in folds:
        run = np.array([x1 - x0, y1 - y0])
        reach = np.hypot(*run)
        run = run / reach
        t = ((x - x0) * run[0] + (y - y0) * run[1]) / reach
        off = (x - x0) * -run[1] + (y - y0) * run[0] + .012 * np.sin(t * 11 + x0 * 9)
        girth = .010 + .040 * np.clip(t, 0, 1)
        height += 1.25 * size * np.exp(-(off / girth) ** 2) * np.clip(t * 14, 0, 1) * np.clip(1 - t, 0, 1) ** .8

    for x0, x1, y0, dip, size in slack:
        u = np.clip((x - x0) / (x1 - x0), 0, 1)
        off = y - y0 - dip * 4 * u * (1 - u)
        height += size * np.exp(-(off / .022) ** 2) * np.sin(np.pi * u) ** .7

    dy, dx = np.gradient(height, 1 / high, 1 / wide)
    light = np.clip(1 + .30 * dx + .34 * dy, .50, 1.36)
    small = np.asarray(Image.fromarray(np.uint8(light * 170)).resize((shape[1], shape[0]), Image.Resampling.BOX), float) / 170
    grain = np.random.default_rng(seed).normal(0, .018, shape)

    return small + grain


def seam(level, at, vertical=True, stitch=3):
    line = level if vertical else level.T
    count = line.shape[1]
    lead = np.arange(line.shape[0]) % stitch < stitch - 1

    for k, gain in ((-2, 1.0), (-1, 1.10), (0, .55), (1, .86), (2, 1.0)):
        if 0 <= at + k < count:
            line[:, at + k] *= gain

    for k in (-2, 2):
        if 0 <= at + k < count:
            line[lead, at + k] *= .80


def soil(level, seed, reach=.16):
    h, w = level.shape
    up = 1 - (np.arange(h) + .5) / h
    ragged = noise((h, w), (max(w // 5, 3), 4), seed)
    dirt = np.clip(1.25 * np.exp(-up[:, None] / reach) * (.35 + 1.1 * ragged), 0, 1)

    return dirt


def gores():
    w, h = CHARTS['olive'][2:]
    out = np.empty((h, w, 3))

    for k in range(2):
        folds = [(.02, .98, .55, .40, .034), (.02, .98, .30, .15, .030), (.98, .98, .50, .55, .034), (.98, .98, .72, .12, .028),
                 (.50, .02, .20, .50, .022), (.50, .02, .78, .45, .022), (.02, .55, .60, .62, .022)]
        folds = [(1 - a, b, 1 - c, d, e) for a, b, c, d, e in folds] if k else folds
        level = drape((h, w // 2), folds, 301 + k * 9, ((0, 1, .55, .10, .013), (0, 1, .76, .09, .016)))
        seam(level, 1)
        seam(level, w // 2 - 2)
        seam(level, int(h * .30), False)
        y = np.linspace(0, 1, h)[:, None]
        blotch = noise((h, w // 2), (7, 9), 320 + k)
        fade = (np.clip(1 - y * 1.5, 0, 1) * .75 + .30 * blotch)[..., None]
        rgb = np.array([84, 88, 58]) * (1 - fade) + np.array([128, 126, 96]) * fade
        rgb = rgb * level[..., None]
        dirt = soil(level, 330 + k)[..., None] * .8
        out[:, k * (w // 2):(k + 1) * (w // 2)] = rgb * (1 - dirt) + np.array([78, 64, 46]) * level[..., None] * dirt

    return out


def icebox():
    w, h = CHARTS['cooler'][2:]
    out = np.empty((h, w, 3))
    y, x = np.mgrid[:h, :78]
    body = np.array([142, 50, 40]) * (1 + .16 * (noise((h, 78), (9, 7), 401) - .5))[..., None]

    for at in (4, 73):
        body *= (1 - .45 * np.exp(-((x - at) / 1.0) ** 2) + .25 * np.exp(-((x - at - 1.8) / 1.0) ** 2))[..., None]

    band = (np.abs(y - 21) < 6) & (x > 7) & (x < 70)
    body[band] = np.array([196, 184, 156]) * (.90 + .2 * noise((h, 78), (30, 9), 402))[band][:, None]
    body[(np.abs(y - 14) == 0) | (np.abs(y - 28) == 0)] *= .60
    peak = 26 - np.maximum(9 - np.abs(x - 39) * .75, 6 - np.abs(x - 48) * .7)
    body[band & (y > peak) & (y < 26)] = (86, 92, 84)
    chips = noise((h, 78), (34, 22), 403)
    scuff = np.clip((chips - .73) * 6, 0, 1) * (.35 + .65 * np.exp(-np.minimum(np.minimum(x, 77 - x), h - 1 - y) / 5.0))
    body += (np.array([176, 156, 136]) - body) * scuff[..., None] * .8
    rng = np.random.default_rng(404)

    for _ in range(9):
        cx, cy, lean = rng.uniform(4, 70), rng.uniform(4, h - 4), rng.uniform(-.5, .5)
        line = np.exp(-((y - cy - lean * (x - cx)) / .5) ** 2) * (np.abs(x - cx) < rng.uniform(3, 9))
        body += (np.array([190, 160, 140]) - body) * line[..., None] * .55

    dirt = soil(np.ones((h, 78)), 405, .20)[..., None] * .85
    body = body * (1 - dirt) + np.array([74, 60, 44]) * dirt
    body *= (1 - .50 * np.exp(-y / 1.6))[..., None]
    out[:, :78] = body
    y, x = np.mgrid[:h, :w - 78]
    lid = np.array([188, 182, 164]) * (.86 + .26 * noise((h, w - 78), (7, 7), 406))[..., None]
    rim = np.minimum(np.minimum(x - 2, w - 79 - x), np.minimum(y, h - 1 - y))
    lid *= (1 - .42 * np.exp(-((rim - 6) / .9) ** 2) + .16 * np.exp(-((rim - 7.6) / .9) ** 2))[..., None]
    wear = np.clip((noise((h, w - 78), (16, 18), 407) - .60) * 3.2, 0, 1)[..., None]
    lid = lid * (1 - wear * .55) + np.array([106, 92, 70]) * wear * .55
    lid += (np.array([120, 104, 80]) - lid) * (.6 * np.exp(-np.maximum(rim, 0) / 1.2))[..., None]
    out[:, 78:] = lid

    return out


def painted(sheet, name, cell, mean=None, contrast=1.0, chroma=1.0):
    from surface_relief import shade

    w, h = CHARTS[name][2:]
    x, y = cell
    patch = sheet.crop((x + 9, y + 9, x + 247, y + 247)).resize((w, h), Image.Resampling.LANCZOS)
    rgb = shade(patch, depth=15, radius=4.0).astype(float)

    return grade(rgb, mean, contrast, chroma) if mean is not None else rgb


def steel():
    w, h = CHARTS['steel'][2:]
    y, x = np.mgrid[:h, :w]
    level = np.interp(y, [0, 2, 5, 9, h - 3, h - 1], [70, 176, 142, 132, 104, 66])
    grime = noise((h, w), (40, 5), 71)
    rgb = level[..., None] * np.array([1.0, .99, .95])
    rust = np.clip((grime - .55) * 3, 0, .75)[..., None]
    rgb = rgb * (1 - rust) + np.array([122, 80, 54]) * (level / 140)[..., None] * rust

    for cx in (14, 46, 74, 106):
        r = np.hypot(x - cx, y - h / 2)
        rgb[r < 2.6] = 60
        rgb[r < 1.8] = 188

    return rgb


def char():
    w, h = CHARTS['char'][2:]
    rgb = grade(photo('bark_brown_02', (0, 0, 200, 150), (w, h), turn=True), (62, 57, 53), 1.2, .1)
    ash = np.clip((noise((h, w), (16, 10), 81) - .6) * 3, 0, 1)[..., None]

    return rgb + (np.array([150, 146, 140]) - rgb) * ash * .6


def chart_images():
    sys.path.insert(0, str(HERE.parent / 'kit'))
    from forest_hardware import hardware_charts
    from forest_joinery import end_grain

    sheet = Image.open(HERE / 'camp_surfaces.jpg').convert('RGB')
    old = Image.new('RGB', (512, 256))
    end = np.uint8(painted(sheet, 'end', (768, 0)))
    old.paste(Image.fromarray(np.pad(end, ((4, 4), (4, 4), (0, 0)), mode='edge')), (384, 0))
    end_grain(old)
    hardware_charts(old, sheet)
    rings = np.asarray(old.crop((388, 4, 508, 124)), float)
    beams = ((10, 2, 502, 64), (30, 72, 482, 72), (0, 150, 512, 62), (0, 218, 512, 66))
    grays = ((0, 14, 512, 62), (60, 82, 440, 56), (0, 144, 512, 58), (20, 272, 492, 58))

    return {
        'log0': logs(3, (0, 82, 512, 57)),
        'log1': logs(8, (20, 270, 492, 60)),
        'wall': wall(),
        'beam': strips('beam', 'wood_trunk_wall', beams, (166, 130, 95), 4, True, contrast=1.35),
        'silver': strips('silver', 'dark_planks', grays, (150, 142, 128), 4, contrast=1.4),
        'fieldstone': fieldstone(),
        'block': block(),
        'olive': gores(),
        'rust': painted(sheet, 'rust', (512, 512), (134, 78, 56), 1.25, .5),
        'pane': painted(sheet, 'pane', (768, 512)),
        'map': painted(sheet, 'map', (768, 768), (172, 164, 128), 1.0, .85),
        'fern': painted(sheet, 'fern', (256, 768)),
        'leaf': painted(sheet, 'leaf', (0, 768)),
        'cooler': icebox(),
        'steel': steel(),
        'white': np.full((40, 56, 3), 255.0),
        'char': char(),
        'linen': painted(sheet, 'linen', (0, 512), (176, 160, 126), 1.0, .7),
        'moss': moss(),
        'end': cut_end(rings),
        'shake': shakes(),
        'metal': metal(),
        'rock': rock(),
        'bark': bark(),
        'deck': deck(),
    }


def build():
    atlas = Image.new('RGB', SIZE)

    for name, rgb in chart_images().items():
        x, y, w, h = CELLS[name]
        gap_y, gap_x = (h - rgb.shape[0]) // 2, (w - rgb.shape[1]) // 2
        filled = np.pad(np.uint8(np.clip(rgb, 0, 255)), ((gap_y, h - rgb.shape[0] - gap_y), (gap_x, w - rgb.shape[1] - gap_x), (0, 0)), mode='edge')
        atlas.paste(Image.fromarray(filled), (x, y))

    return atlas


def save(directory):
    atlas = build()
    atlas.save(directory / 'forest_camp.jpg', quality=92, subsampling=0, optimize=True)

    return atlas


if __name__ == '__main__':
    destination = Path(sys.argv[1])
    destination.mkdir(parents=True, exist_ok=True)
    save(destination)
