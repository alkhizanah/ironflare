import argparse
import io
import json
from pathlib import Path
import subprocess
import sys
import urllib.request

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import fr_laps

BASE = "703d4887"
SHEET = "src/client/assets/textures/frontier.jpg"
SIZE = 2048
GUTTER = 12
LUMA = np.array([.24, .63, .13])
MESA = np.array([180, 133, 101])

RECT = {
    "wood": (0, 0, 512, 384), "teal": (512, 0, 512, 384), "cream": (1024, 0, 512, 384), "red": (1536, 0, 512, 384),
    "adobe": (0, 384, 512, 384), "masonry": (512, 384, 512, 384), "shake": (1024, 384, 512, 384), "tin": (1536, 384, 512, 384),
    "strata": (0, 768, 512, 384), "rock": (512, 768, 512, 384), "ore": (1024, 768, 512, 192), "deck": (1024, 960, 512, 192),
    "ribs": (1536, 768, 512, 384), "pear": (0, 1152, 512, 384), "pane": (512, 1152, 512, 384),
    "canvas": (1024, 1152, 512, 128), "ashlar": (1024, 1280, 512, 256), "iron": (1536, 1152, 512, 384),
    "bank": (0, 1536, 512, 128), "store": (512, 1536, 512, 128), "saloon": (1024, 1536, 512, 128), "pig": (1536, 1536, 512, 256),
    "bark": (0, 1664, 1024, 128), "timber": (1024, 1664, 512, 64), "strap": (1024, 1728, 512, 64),
    "barber": (0, 1792, 512, 128), "post": (512, 1792, 512, 128), "feed": (1024, 1792, 512, 128),
    "siding": (0, 1920, 1536, 128), "block": (1536, 1792, 224, 156), "lantern": (1760, 1792, 64, 64),
    "neutral": (1760, 1860, 64, 88), "shutter": (1824, 1792, 224, 156), "jail": (1536, 1952, 256, 96), "endgrain": (1792, 1952, 256, 96),
}
LANES = {
    "wood": (76, 62, 56, 50, 44, 40, 32), "teal": (90, 90, 90, 90), "cream": (76, 62, 56, 50, 44, 40, 32),
    "red": (76, 62, 56, 50, 44, 40, 32), "pig": (58, 58, 58, 58), "deck": (56, 56, 56), "timber": (40,), "siding": (58, 46),
    "strap": (40,),
}
SCANS = {
    "weathered_brown_planks": (0, 1.8, (81, 237, 395, 553, 710, 868, 1025, 1181, 1339, 1496, 1654, 1813, 1972)),
    "old_planks_02": (1, 2.0, (247, 533, 824, 1113, 1405, 1712, 2003)),
    "weathered_planks": (1, 2.0, (100, 325, 554, 785, 1015, 1242, 1476, 1705, 1923)),
    "wood_planks_grey": (1, 1.5, (0, 410, 819, 1227, 1638)),
    "green_rough_planks": (0, 1.5, (321, 679, 1106, 1526, 1944)),
    "blue_painted_planks": (0, 1.0, (226, 572, 917, 1255, 1588, 1926)),
    "brown_planks_09": (0, 1.0, (130, 440, 693, 991, 1315, 1620, 1912)),
    "weathered_peeling_timber": (1, 1.1, (2, 187, 379, 561, 750, 940, 1125, 1313, 1505, 1694, 1881)),
    "wood_peeling_paint_weathered": (0, .8, ()),
    "rough_wood": (1, .5, ()),
    "worn_corrugated_iron": (0, 1.8, ()),
    "rusty_metal_05": (0, 1.2, ()),
    "rust_coarse_01": (0, 2.2, ()),
    "hessian_230": (0, .3, ()),
    "sandstone_blocks_05": (0, 2.2, ()),
    "sandstone_blocks_04": (0, 3.0, ()),
    "sandstone_cracks": (0, 2.0, ()),
    "cliff_side": (0, 4.0, ()),
    "rock_face_03": (0, 3.0, ()),
}
SIGNS = {
    "bank": ("MINERS BANK", (52, 51, 44), (235, 218, 170), 3.4),
    "store": ("GENERAL STORE", (58, 90, 81), (252, 230, 177), 4.8),
    "saloon": ("SALOON", (122, 52, 38), (247, 220, 159), 4.6),
    "jail": ("JAIL", (66, 65, 58), (228, 208, 153), 2.8),
    "barber": ("BARBER", (201, 187, 148), (90, 49, 33), 3.2),
    "post": ("POST OFFICE", (46, 75, 89), (243, 219, 171), 3.1),
    "feed": ("FEED & GRAIN", (126, 81, 43), (252, 224, 162), 3.4),
}
folder = Path()
cache = {}


def fetch(target):
    target.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener()
    opener.addheaders = [("User-Agent", "asset-fetch/1.0")]

    for name in SCANS:
        files = json.load(opener.open(f"https://api.polyhaven.com/files/{name}"))

        for key, short in (("Diffuse", "diff"), ("AO", "ao"), ("nor_gl", "nor"), ("Displacement", "disp")):
            path = target / f"{name}_{short}.jpg"

            if not path.exists():
                path.write_bytes(opener.open(files[key]["2k"]["jpg"]["url"]).read())


def clip8(rgb):
    return np.uint8(np.clip(np.rint(rgb), 0, 255))


def blur(field, radius, mode="wrap"):
    pad = int(radius * 3) + 1
    kernel = np.exp(-np.arange(-pad, pad + 1) ** 2 / (2 * radius * radius))
    kernel /= kernel.sum()
    result = np.asarray(field, float)

    for axis in (0, 1):
        result = np.moveaxis(result, axis, -1)
        padded = np.pad(result, [(0, 0), (pad, pad)], mode=mode)
        size = padded.shape[-1] + 2 * pad
        spectrum = np.fft.rfft(padded, size) * np.fft.rfft(kernel, size)
        result = np.fft.irfft(spectrum, size)[..., 2 * pad:2 * pad + result.shape[-1]]
        result = np.moveaxis(result, -1, axis)

    return result


def smooth(field, radius):
    return blur(field, radius, "edge")


def scan(name):
    if name in cache:
        return cache[name]

    turn = SCANS[name][0]

    def layer(kind, mode):
        image = Image.open(folder / f"{name}_{kind}.jpg").convert(mode).resize((2048, 2048), Image.Resampling.LANCZOS)

        return np.asarray(image, float) / 255

    colour, hollow, normal, height = layer("diff", "RGB"), layer("ao", "L"), layer("nor", "RGB") * 2 - 1, layer("disp", "L")
    slope = normal[..., 1]

    if turn:
        slope = normal[..., 0]
        colour, hollow, slope, height = (np.rot90(x) for x in (colour, hollow, slope, height))

    cavity = height - blur(height, 7)
    cavity = np.clip(cavity / max(cavity.std(), 1e-3), -2.5, 1.5)
    shade = (.5 + .5 * hollow ** 1.3) * (1 + .13 * cavity) * (1 + .42 * slope)
    cache[name] = colour * shade[..., None] * 255

    return cache[name]


def resized(rgb, width, height):
    planes = [Image.fromarray(np.float32(rgb[..., k])).resize((width, height), Image.Resampling.LANCZOS) for k in range(3)]

    return np.stack([np.asarray(p, float) for p in planes], 2)


def crisp(rgb, amount, radius=.8):
    soft = np.stack([smooth(rgb[..., k], radius) for k in range(3)], 2)

    return rgb + amount * (rgb - soft)


def crop(name, left, top, width, height):
    rows = np.arange(int(top), int(top + height)) % 2048
    cols = np.arange(int(left), int(left + width)) % 2048

    return scan(name)[rows][:, cols]


def plank(name, index, width, height, metres, start, inset=9):
    _, span, seams = SCANS[name]
    reach = metres * 2048 / span

    if seams:
        low = seams[index % len(seams)] + inset
        high = seams[(index + 1) % len(seams)] - inset
        high += 2048 if high < low else 0
    else:
        across = height / 300 * 2048 / span
        low = index * 397 % 2048
        high = low + min(across, 900)

    return resized(crop(name, start * 2048, low, reach, high - low), width, height)


def edges(width, height, rng, ends=True, lap=False):
    y, x = np.mgrid[:height, :width]
    wander = np.abs(np.interp(np.arange(width), np.linspace(0, width, 24), rng.normal(0, .5, 24)))[None]
    top, foot = np.maximum(y - wander, 0), np.maximum(height - 1 - y - wander, 0)

    if lap:
        cast = height * .15
        gain = 1 - .5 * np.clip(1.25 - top / cast, 0, 1) - .62 * np.exp(-(foot / 1.3) ** 2)
        gain += .24 * np.exp(-((foot - 4.2) / 2.6) ** 2)
    else:
        near = np.minimum(top, foot)
        gain = 1 - .62 * np.exp(-(near / 1.3) ** 2) + .25 * np.exp(-((near - 4.4) / 2.7) ** 2)

    if ends:
        side = np.minimum(x, width - 1 - x)
        gain -= .5 * np.exp(-side / 1.4) + .14 * np.exp(-side / 9)

    return gain[..., None]


def nails(rgb, columns, rng, size=1.9):
    height, width = rgb.shape[:2]
    y, x = np.mgrid[:height, :width]
    rows = (height * .27, height * .73) if height > 36 else (height * .5,)

    for column in columns:
        for row in rows:
            dx = x - column - rng.uniform(-2, 2)
            dy = y - row - rng.uniform(-1.5, 1.5)
            far = np.hypot(dx, dy)
            stain = np.clip(.75 * np.exp(-(far / 4.2) ** 2) + .34 * np.exp(-(dy / 2.) ** 2 - np.abs(dx) / 13), 0, .8)[..., None]
            rgb = rgb * (1 - stain * [.24, .46, .62])
            rgb = rgb * (1 - .72 * np.clip(size + .5 - far, 0, 1))[..., None]
            rgb = rgb + (58 * np.exp(-((dx + .6) ** 2 + (dy + .7) ** 2) / .55))[..., None]

    return rgb


def tone(rgb, target, contrast, hue, limit=2.8):
    level = rgb @ LUMA
    mean, spread = level.mean(), max(level.std(), 1)
    shade = np.clip((level - mean) / spread, -limit, limit)
    tint = rgb / np.maximum(level, 1)[..., None]
    tint = tint / tint.reshape(-1, 3).mean(0)

    return np.asarray(target, float) * (1 + hue * (tint - 1)) * (1 + contrast * shade)[..., None]


def level_out(rgb, radius):
    level = rgb @ LUMA
    broad = smooth(level, radius)

    return rgb * (.35 + .65 * level.mean() / np.maximum(broad, 1))[..., None]


RAW = (
    ("weathered_brown_planks", 2, .10), ("old_planks_02", 1, .31), ("brown_planks_09", 3, .22), ("rough_wood", 1, .05),
    ("weathered_brown_planks", 7, .55), ("wood_planks_grey", 2, .42), ("weathered_planks", 5, .18), ("old_planks_02", 4, .66),
    ("brown_planks_09", 1, .60), ("weathered_brown_planks", 10, .33), ("weathered_planks", 2, .71), ("wood_planks_grey", 0, .12),
)


def raw(order, width, height, metres, target, contrast=.19, hue=.8):
    name, index, start = RAW[order % len(RAW)]
    board = crisp(level_out(plank(name, index, width, height, metres, start), 26), .5)

    return tone(board, target, contrast, hue)


def halved(height):
    rise = np.arange(height, dtype=float) - height // 2
    cast = np.where(rise >= 0, .42 * np.exp(-rise / 5), .5 * np.exp(-((rise + 1) / 1.2) ** 2) - .14 * np.exp(-((rise + 5) / 2.4) ** 2))

    return (1 - cast)[:, None, None]


def stack(rect, painter, seed, columns=True, lap=False, studs=(), split=False):
    width, height = rect[2] - 2 * GUTTER, rect[3] - 2 * GUTTER
    lanes = LANES[next(k for k, v in RECT.items() if v == rect)]
    assert sum(lanes) == height, (sum(lanes), height)
    rng = np.random.default_rng(seed)
    page, top = np.zeros((height, width, 3)), 0

    for index, lane in enumerate(lanes):
        board = painter(index, width, lane, rng)

        if columns:
            board = nails(board, (13, *studs, width - 14), rng)

        page[top:top + lane] = board * edges(width, lane, rng, columns, lap) * (halved(lane) if split else 1)
        top += lane

    return page


def timber_boards(target, seed, contrast=.19, hue=.8, metres=2.3, first=0, spread=.05):
    def painter(index, width, lane, rng):
        gain = 1 + rng.normal(0, spread)

        return raw(first + index, width, lane, metres, np.asarray(target) * gain, contrast, hue)

    return painter


def painted_boards(coat, chips, wood, seed, contrast=.115, metres=2.3):
    skins = (("green_rough_planks", 0), ("blue_painted_planks", 1), ("green_rough_planks", 2), ("blue_painted_planks", 3),
             ("green_rough_planks", 3), ("blue_painted_planks", 4), ("green_rough_planks", 1))

    def painter(index, width, lane, rng):
        name, row = skins[(index + seed) % len(skins)]
        skin = plank(name, row, width, lane, metres * .8, rng.random())
        level = level_out(skin, 22) @ LUMA
        shade = np.clip((level - np.median(level)) / max(np.percentile(level, 84) - np.percentile(level, 16), 1), -1.9, .8)
        peel = plank("wood_peeling_paint_weathered", index * 3 + seed, width, lane, metres * .62, rng.random())
        bare = np.clip((peel[..., 0] - peel[..., 2] - 26) / 24, 0, 1)
        torn = plank("weathered_peeling_timber", index * 2 + seed, width, lane, metres * .7, rng.random())
        rough = np.clip((torn @ LUMA - np.percentile(torn @ LUMA, 74)) / 26, 0, 1)
        reach = np.interp(np.arange(width), np.linspace(0, width, 7), rng.uniform(-.35, 1, 7))[None]
        mask = np.clip((bare * np.clip(reach + chips, 0, 1) + rough * np.clip(chips * 1.3 - .35 + reach * .5, 0, 1)), 0, 1)
        side = np.abs(np.arange(lane) - (lane - 1) / 2)[:, None] / (lane / 2)
        mask = np.clip(mask * (.75 + .5 * side ** 3), 0, 1)
        lip = np.clip(np.roll(mask, 1, 0) - mask, 0, 1) - .6 * np.clip(mask - np.roll(mask, 1, 0), 0, 1)
        fibre = raw(index + seed, width, lane, metres, wood, .22, .8)
        gain = 1 + rng.normal(0, .035)
        coat_rgb = np.asarray(coat, float) * gain * (1 + contrast * 1.6 * shade)[..., None]

        return coat_rgb * (1 - mask[..., None]) + fibre * mask[..., None] + (lip * 34)[..., None]

    return painter


def matched(rgb, old, keep=0.):
    mean = rgb.reshape(-1, 3).mean(0)

    return rgb * (np.asarray(old) / mean) ** (1 - keep)


def place(page, name, rgb):
    left, top, width, height = RECT[name]
    inner = clip8(rgb)
    assert inner.shape[:2] == (height - 2 * GUTTER, width - 2 * GUTTER), (name, inner.shape)
    page[top:top + height, left:left + width] = np.pad(inner, ((GUTTER, GUTTER), (GUTTER, GUTTER), (0, 0)), mode="edge")


def room(name):
    return RECT[name][2] - 2 * GUTTER, RECT[name][3] - 2 * GUTTER


def shipped():
    data = subprocess.run(["git", "show", f"{BASE}:{SHEET}"], cwd=ROOT, check=True, capture_output=True).stdout

    page = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"), float).copy()
    fr_laps.chart(page, fr_laps.STRATA, fr_laps.buff(.74, (1.20, 1.0, .77), 1.12))
    fr_laps.chart(page, fr_laps.ROCK, fr_laps.buff(.60, (1.17, 1.0, .78), 1.05))

    return Image.fromarray(clip8(page))


OLD = {
    "wood": (0, 0, 256, 192), "teal": (256, 0, 256, 192), "cream": (512, 0, 256, 192), "red": (768, 0, 256, 192),
    "adobe": (0, 192, 256, 192), "masonry": (256, 192, 256, 192), "shake": (512, 192, 256, 192), "tin": (768, 192, 256, 192),
    "strata": (0, 384, 256, 192), "rock": (256, 384, 256, 192), "ore": (512, 384, 256, 96), "deck": (512, 480, 256, 96),
    "ribs": (768, 384, 256, 192), "pear": (0, 576, 256, 192), "pane": (256, 576, 256, 192), "canvas": (512, 576, 256, 192),
    "iron": (768, 576, 256, 192), "pig": (768, 768, 256, 128), "bark": (0, 832, 512, 64), "timber": (512, 832, 256, 32),
    "strap": (512, 864, 256, 32), "ashlar": (768, 896, 112, 78), "shutter": (912, 896, 112, 78), "endgrain": (896, 976, 128, 48),
    "bank": (0, 768, 256, 64), "store": (256, 768, 256, 64), "saloon": (512, 768, 256, 64), "barber": (0, 896, 256, 128),
    "post": (256, 896, 256, 128), "feed": (512, 896, 256, 128), "lantern": (880, 896, 32, 32), "neutral": (880, 930, 32, 44),
    "jail": (768, 976, 128, 48),
}


def old_mean(page, name):
    x, y, w, h = OLD[name]

    return np.asarray(page.crop((x + 6, y + 6, x + w - 6, y + h - 6)), float).reshape(-1, 3).mean(0)


def shingles(seed=5):
    width, height = room("shake")
    page = np.zeros((height, width, 3))
    rng = np.random.default_rng(seed)
    lane = height // 5

    for band in range(5):
        count = 46 if band < 3 else 24
        cuts = np.concatenate(([0], np.sort((np.arange(1, count) + rng.uniform(-.27, .27, count - 1)) * width / count), [width])).astype(int)
        row = np.zeros((lane, width, 3))

        for index, (low, high) in enumerate(zip(cuts[:-1], cuts[1:])):
            name, plank_at = (("old_planks_02", index), ("weathered_planks", index), ("weathered_brown_planks", index))[index % 3]
            wide = max(high - low, 2)
            board = np.rot90(plank(name, plank_at, lane, wide, .34, rng.random(), 14)).copy()
            board = tone(board, np.array([124, 104, 88]) * (1 + rng.normal(0, .13)) * (1 + rng.normal(0, .025, 3)), .17, .6, 2.4)
            y = np.arange(lane)[:, None]
            x = np.arange(wide)[None]
            drop = rng.uniform(0, 3.4)
            butt = np.clip((lane - 1 - y - drop) / 1.2, 0, 1)
            shade = .52 + .48 * np.clip(y / (lane * .34), 0, 1)
            shade = shade + .2 * np.exp(-((lane - 3.4 - drop - y) / 1.4) ** 2)
            joint = 1 - .62 * np.exp(-x / .55) * (1 if index else 0)
            row[:, low:high] = (board * shade[..., None] * joint[..., None] * (.3 + .7 * butt)[..., None])[:, :high - low]

        page[band * lane:(band + 1) * lane] = row

    return page


def zinc(seed=8):
    width, height = room("tin")
    rng = np.random.default_rng(seed)
    base = crop("worn_corrugated_iron", 0, 0, 2048, 2048) @ LUMA
    streak = resized(np.stack([blur(base, 1)] * 3, 2), width, height)[..., 0]
    rust = resized(crop("rusty_metal_05", 200, 0, 2048 * .9, 2048), width, height)
    coarse = resized(crop("rust_coarse_01", 0, 0, 2048, 1500), width, height) @ LUMA
    spangle = np.asarray(Image.fromarray(np.float32(rng.normal(0, 1, (height // 5, width // 5)))).resize((width, height), Image.Resampling.NEAREST), float)
    spangle = smooth(spangle, 1.1)
    columns = np.asarray(Image.fromarray(np.float32(rng.normal(0, 1, (5, width // 3)))).resize((width, height), Image.Resampling.BICUBIC), float)
    broad = np.asarray(Image.fromarray(np.float32(rng.normal(0, 1, (5, 7)))).resize((width, height), Image.Resampling.BICUBIC), float)
    y = np.linspace(0, 1, height)[:, None]
    level = 158 + 5 * spangle + 7 * columns + 9 * broad + .1 * (streak - streak.mean()) + .1 * (coarse - coarse.mean())
    face = level[..., None] * [.98, 1., 1.015]
    red = rust[..., 0] - rust[..., 2]
    bite = np.clip((red - np.percentile(red, 60)) / 40, 0, 1)
    lap = np.exp(-np.abs(y - .5) / .035) + .9 * np.exp(-(1 - y) / .05) + .5 * np.exp(-y / .04)
    run = np.clip((columns - .55) * 1.1, 0, 1) * np.clip(np.exp(-np.mod(y - .5, .5) / .17), 0, 1)
    mask = np.clip(bite * np.clip(lap + .1 + .16 * broad, 0, 1) * 1.05 + .62 * run * (y > 0), 0, .92)[..., None]
    face = face * (1 - mask) + (tone(rust, (132, 84, 55), .24, .5)) * mask

    seam = 1 - .5 * np.exp(-((y - .503) * height / 1.1) ** 2) + .16 * np.exp(-((y - .491) * height / 1.6) ** 2)
    face = face * seam[..., None]
    yy, xx = np.mgrid[:height, :width]

    for row in (.03, .478, .97):
        for column in range(20, width - 10, 61):
            far = np.hypot(xx - column, yy - row * height)
            face = face * (1 - np.clip(.34 * np.exp(-(far / 5.) ** 2) + .5 * np.clip(2.9 - far, 0, 1), 0, .8)[..., None] * [.6, .85, 1.])
            face = face + (75 * np.exp(-((xx - column + .8) ** 2 + (yy - row * height + 1) ** 2) / 1.1))[..., None]

    return face


def iron():
    width, height = room("iron")
    rust = resized(crop("rusty_metal_05", 0, 0, 1500, 1080), width, height)
    coarse = resized(crop("rust_coarse_01", 300, 200, 900, 650), width, height)
    skin = tone(crisp(coarse, .6), (88, 72, 60), .1, .05)
    red = rust[..., 0] - rust[..., 2]
    mask = np.clip((red - np.percentile(red, 52)) / 46, 0, 1)[..., None]

    return skin * (1 - mask * .85) + tone(crisp(rust, .5), (112, 72, 50), .24, .7) * mask * .85


def sack():
    width, height = room("canvas")
    cloth = resized(crop("hessian_230", 0, 0, 2048 * .8, 2048 * .8 * height / width), width, height)
    rng = np.random.default_rng(3)
    stain = np.asarray(Image.fromarray(np.float32(rng.normal(0, 1, (4, 17)))).resize((width, height), Image.Resampling.BICUBIC), float)

    return tone(crisp(cloth, .6), (160, 132, 96), .13, .5) * (1 + .07 * stain)[..., None]


BLOCKS = (
    (62, 26, 398, 306), (478, 28, 822, 306), (852, 22, 1300, 306), (1352, 24, 1712, 304),
    (30, 354, 596, 632), (640, 354, 1552, 632), (1588, 354, 1996, 632), (300, 676, 632, 942),
    (668, 676, 1008, 942), (1036, 676, 1352, 942), (1396, 676, 1864, 942), (290, 990, 700, 1262),
    (900, 990, 1262, 1262), (1300, 990, 1836, 1262), (28, 1292, 392, 1510), (430, 1292, 776, 1510),
    (816, 1292, 1156, 1510), (1200, 1292, 1500, 1510), (1540, 1292, 2030, 1510), (868, 1548, 1640, 1744),
)


def dressed(box, width, height, target, seed, contrast=.15):
    left, top, right, bottom = box
    rng = np.random.default_rng(seed)
    face = resized(crop("sandstone_blocks_05", left, top, right - left, bottom - top), width, height)
    grit = resized(crop("sandstone_cracks", rng.integers(2048), rng.integers(2048), width * 3, height * 3), width, height)
    grit = grit @ LUMA
    rock = tone(crisp(level_out(face, 24), .3), target, contrast, .05, 2.2) * (1 + .0034 * (grit - grit.mean()))[..., None]
    y, x = np.mgrid[:height, :width]
    ragged = np.interp(np.arange(width), np.linspace(0, width, 14), rng.uniform(0, 1.8, 14))[None]
    up, down = np.maximum(y - ragged, 0), np.maximum(height - 1 - y - ragged, 0)
    side = np.minimum(x, width - 1 - x)
    near = np.minimum.reduce((up, down, side))
    gain = 1 - .4 * np.exp(-(near / 1.6) ** 2)
    gain = gain + .2 * np.exp(-((up - 5.2) / 2.8) ** 2) + .09 * np.exp(-((side - 5) / 2.6) ** 2) - .2 * np.exp(-down / 9)

    return rock * gain[..., None]


STONES = ((0, 0, 244, 116), (244, 0, 244, 116), (0, 116, 176, 116), (176, 116, 162, 116), (338, 116, 150, 116))


def ashlar(target):
    width, height = room("ashlar")
    page = np.zeros((height, width, 3))

    for index, (x, y, w, h) in enumerate(STONES):
        page[y:y + h, x:x + w] = dressed(BLOCKS[(5, 13, 0, 8, 16)[index]], w, h, target, 60 + index, .115)

    return page


def masonry(target):
    width, height = room("masonry")
    page = np.zeros((height, width, 3))
    rng = np.random.default_rng(31)
    picks = (0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19)
    top, order = 0, 0

    for course, lane in enumerate((62, 56, 62, 60, 58, 62)):
        cuts = np.array(((0, 104, 232, 330, 488), (0, 72, 178, 304, 410, 488), (0, 128, 226, 356, 488),
                         (0, 92, 204, 300, 404, 488), (0, 142, 258, 372, 488), (0, 82, 196, 292, 392, 488))[course])

        for low, high in zip(cuts[:-1], cuts[1:]):
            gain = 1 + rng.normal(0, .17)
            tint = 1 + rng.normal(0, .007, 3)
            page[top:top + lane, low:high] = dressed(BLOCKS[picks[order % len(picks)]], high - low, lane, np.asarray(target) * gain * tint, 90 + order, .16)
            order += 1

        top += lane

    return page


def plaster(target):
    width, height = room("adobe")
    broad = resized(crop("sandstone_blocks_04", 1000, 1100, 1048, 1048 * height / width), width, height)
    fine = resized(crop("sandstone_cracks", 0, 0, 2048, 2048 * height / width), width, height)
    skin = tone(crisp(fine, .7), target, .105, .5)
    level = level_out(broad, 90) @ LUMA

    return skin * (1 + .0032 * np.clip(level - level.mean(), -50, 30))[..., None]


def cliff(target):
    width, height = room("strata")
    scale = 2
    w, h = width * scale, height * scale
    rng = np.random.default_rng(77)
    y, x = np.mgrid[:h, :w].astype(float)

    def drift(across, along, size):
        field = smooth(np.repeat(np.repeat(rng.normal(size=(h // along + 2, w // across + 2)), along, 0), across, 1)[:h, :w], size)

        return field / field.std()

    def curve(steps, size):
        knots = rng.normal(size=steps)

        return np.interp(np.arange(w), np.linspace(0, w - 1, steps), knots) * size

    thick = np.array([46, 18, 62, 30, 14, 52, 24, 74, 16, 34, 56, 20, 44, 15, 68, 28, 18, 50, 24, 60])
    base = np.r_[0, np.cumsum(thick)] * h / thick.sum()
    sweep = curve(4, 7)
    lines = [np.full(w, -60.)]

    for at in base[1:-1]:
        line = at + sweep + curve(6, 4) + curve(17, 1.6) + np.round(curve(30, 1.2)) * 2.8 + curve(90, 1.)
        lines.append(np.maximum(line, lines[-1] + 7))

    lines.append(np.full(w, h + 60.))
    lines = np.array(lines)
    down = y + drift(26, 26, 9) * .9 + drift(8, 8, 3) * .8
    bed = np.clip((down[None] >= lines[:, None, :]).sum(0) - 1, 0, len(thick) - 1)
    column = x.astype(int)
    top, foot = down - lines[bed, column], lines[bed + 1, column] - down
    share = top / np.maximum(top + foot, 1)
    tone_of = np.array([.4, -.4, .12, .72, -.55, .26, -.2, .5, -.5, .62, .05, -.36, .66, -.6, .3, .74, -.3, .16, -.46, .44])
    lean = rng.uniform(-.1, .1, len(thick))
    place = (down + lean[bed] * x + bed * 311) % 1400
    fine, wide = rng.normal(size=1400), rng.normal(size=1400)
    fine = np.convolve(np.r_[fine, fine[:40]], np.hanning(7) / 3, "same")[:1400]
    wide = np.convolve(np.r_[wide, wide[:60]], np.hanning(31) / 7, "same")[:1400]
    seam = np.interp(place, np.arange(1400), fine) * .26 + np.interp(place, np.arange(1400), wide) * .3
    seam *= np.clip(.7 + .5 * drift(110, 24, 26), .05, 1.5)
    face = resized(crop("cliff_side", 0, 0, 2048, 2048), w, h) @ LUMA
    face = face / np.maximum(smooth(face, 30), 1) - 1
    rough = resized(crop("sandstone_cracks", 200, 300, 1700, 1250), w, h) @ LUMA
    rough = rough / np.maximum(smooth(rough, 14), 1) - 1
    value = tone_of[bed] + seam + .5 * (.5 - share) + 2.0 * np.clip(face, -.5, .5) + 1.7 * np.clip(rough, -.4, .4) + .14 * drift(150, 60, 34)
    stops = ((-1.5, (58, 21, 13)), (-.8, (118, 45, 24)), (-.2, (172, 76, 37)), (.25, (206, 105, 52)), (.7, (229, 147, 88)), (1.3, (246, 194, 138)))
    page = np.stack([np.interp(value, [k for k, _ in stops], [c[i] for _, c in stops]) for i in range(3)], -1)
    open_ = np.clip(.5 + .4 * drift(60, 40, 16), .08, 1.05)
    deep = (5 + 3 * (tone_of[bed] < 0)) * np.clip(1 + .35 * drift(40, 200, 12), .4, 1.8)
    under = np.exp(-(np.maximum(top, 0) / deep) ** 1.7) * open_ * (bed > 0)
    lip = np.exp(-((foot - 5) / 3.6) ** 2) * open_ * (bed < len(thick) - 1)
    crack = np.exp(-(foot / 1.8) ** 2) * np.clip(open_, 0, 1)
    shade = (1 - np.clip(.6 * under, 0, .7)) * (1 - .5 * crack) * (1 + .26 * lip)
    split = np.ones((h, w))

    for _ in range(46):
        at, start = rng.integers(w), rng.integers(len(thick))
        path = at + np.cumsum(rng.normal(0, .8, h)) + rng.uniform(-.25, .25) * np.arange(h)
        near = np.abs(x - path[:, None])
        split *= 1 - .6 * np.exp(-(near / rng.uniform(1.1, 2.4)) ** 2) * (bed == start)

    for _ in range(9):
        at, reach = rng.uniform(.04, .96) * w, rng.uniform(.12, .36) * h
        start = rng.uniform(-.1, .85) * h
        steps = np.where(rng.random(h) < .035, rng.normal(0, 9, h), rng.normal(0, .5, h))
        path = at + np.cumsum(steps)
        near = x - path[:, None]
        ends = np.clip(np.minimum(y - start, start + reach - y) / 18, 0, 1)
        broad = rng.uniform(1.8, 3.6)
        split *= 1 - .7 * np.exp(-(near / broad) ** 2) * ends
        split *= 1 + .2 * np.exp(-((near + 2.4 * broad) / (1.2 * broad)) ** 2) * ends

    page = page * (shade * split)[..., None]

    return page.reshape(height, scale, width, scale, 3).mean((1, 3))


def softened(rgb):
    value = rgb @ LUMA
    value = np.maximum(value / value.mean(), .02)
    beds = np.maximum(blur(value, 7), .05)
    grain = np.clip(value / beds, .3, 2.)
    level = beds ** .55 * grain ** .8
    level = (level / level.mean())[..., None]

    return clip8(MESA * level * level ** np.array([-.12, .18, .38]))


def boulder(target):
    width, height = room("rock")
    face = resized(crop("rock_face_03", 0, 200, 2048, 2048 * height / width), width, height)

    return tone(crisp(level_out(face, 50), .9), target, .28, .8, 2.7)


def ore(target):
    width, height = room("ore")
    face = resized(crop("rock_face_03", 500, 700, 1500, 1500 * height / width), width, height)
    vein = resized(crop("cliff_side", 200, 900, 1200, 1200 * height / width), width, height)
    mask = np.clip((vein[..., 0] - vein[..., 2] - np.percentile(vein[..., 0] - vein[..., 2], 78)) / 40, 0, .6)[..., None]

    return tone(crisp(face, .9), target, .27, .35) * (1 - mask) + tone(vein, (150, 104, 62), .22, .6) * mask


def spines(page, points, reach, count, rng, down=.35):
    height, width = page.shape[:2]
    scale = 4
    needle, pad = Image.new("L", (width * scale, height * scale)), Image.new("L", (width * scale, height * scale))
    pen, dot = ImageDraw.Draw(needle), ImageDraw.Draw(pad)

    for x, y in points:
        x, y = x * scale, y * scale
        r = 3.1 * scale
        dot.ellipse((x - r, y - r * .8, x + r, y + r * .8), fill=255)

        for angle in np.linspace(0, 2 * np.pi, count, endpoint=False) + rng.uniform(-.25, .25, count):
            far = reach * scale * rng.uniform(.65, 1.1)
            pen.line((x, y, x + np.cos(angle) * far, y + (np.sin(angle) * .8 + down) * far), fill=235, width=int(1.3 * scale))

    thin, dark = (np.asarray(m.resize((width, height), Image.Resampling.LANCZOS), float)[..., None] / 255 for m in (needle, pad))
    cast = np.clip(np.roll(thin + dark, (2, 2), (0, 1)), 0, 1)
    page = page * (1 - .3 * cast)
    page = page * (1 - dark) + np.array([148, 124, 92]) * dark

    return page * (1 - .85 * thin) + np.array([214, 198, 156]) * .85 * thin


def ribs(target):
    width, height = room("ribs")
    rng = np.random.default_rng(21)
    wide = width // 4
    y, x = np.mgrid[:height, :width]
    across = (x % wide + .5) / wide
    ridge = 1 - np.abs(across * 2 - 1)
    curve = ridge ** .75
    groove, flank, crest = (np.array(c, float) for c in ((50, 66, 44), (100, 122, 76), (134, 158, 102)))
    low, high = np.clip(curve / .55, 0, 1)[..., None], np.clip((curve - .55) / .45, 0, 1)[..., None] ** 1.6
    face = (groove * (1 - low) + flank * low) * (1 - high) + crest * high
    patch = blur(rng.normal(0, 1, (height, width)), 14)
    fleck = blur(rng.normal(0, 1, (height, width)), 1.2)
    band = np.cos((y / height * 5 - .5) * 2 * np.pi) * ridge
    face = face * (1 + .05 * patch / patch.std() + .022 * fleck / fleck.std() + .045 * band)[..., None]
    points = [(wide * (k + .5) + rng.uniform(-2, 2), height * (row + .5) / 5) for k in range(4) for row in range(5)]

    return spines(matched(face, target), points, 15, 7, rng)


def pads(target):
    width, height = room("pear")
    rng = np.random.default_rng(22)
    patch = blur(rng.normal(0, 1, (height, width)), 24)
    fleck = blur(rng.normal(0, 1, (height, width)), 1.3)
    face = np.array([112, 130, 88]) * (1 + .055 * patch / patch.std() + .022 * fleck / fleck.std())[..., None]
    y, x = np.mgrid[:height, :width]
    points = [(24 + 49 * col + (24 if row % 2 else 0) + rng.uniform(-4, 4), 22 + 40 * row + rng.uniform(-3, 3)) for row in range(9) for col in range(10)]

    for px, py in points:
        face = face * (1 + .1 * np.exp(-((x - px) ** 2 + (y - py) ** 2) / 90))[..., None]

    return spines(matched(face, target), points, 10, 4, rng, .1)


def bark(target):
    width, height = room("bark")
    face = resized(crop("rough_wood", 0, 100, 2048 * 2, 2048 * 2 * height / width), width, height)

    return tone(crisp(level_out(face, 40), .6), target, .26, .6)


def rounds():
    height, width = room("endgrain")[::-1]
    y, x = np.mgrid[-1:1:height * 1j, -1:1:width * 1j]
    r = np.hypot(x + .11 + .04 * y, y - .08)
    angle = np.arctan2(y - .08, x + .11)
    curl = r * 58 + 1.1 * np.sin(angle * 3) * r + .7 * np.sin(x * 17 + y * 9)
    checks = np.maximum(0, np.cos(3.5 * angle + .4 * r) - .985) * 3600 * np.clip(r - .12, 0, .8)
    fibre = resized(crop("rough_wood", 0, 0, 1200, 380), width, height) @ LUMA
    shade = 15 * np.sin(curl) + 9 * np.sin(curl * 1.93) - np.clip(checks, 0, 74) + .22 * (fibre - fibre.mean())
    shade -= 46 * np.clip((r - .84) * 7, 0, 1)

    return np.array([150, 118, 86]) + shade[..., None]


def shutters(target):
    width, height = room("shutter")
    rng = np.random.default_rng(44)
    paint = painted_boards(target, .08, np.asarray(target) * .82, 2, .1, 1.3)
    page, top = np.zeros((height, width, 3)), 0

    for index in range(3):
        lane = height // 3
        board = nails(paint(index, width, lane, rng), (30, width - 31), rng)
        page[top:top + lane] = board * edges(width, lane, rng)
        top += lane

    return page


PANES = ("sky_a", "sky_b", "sky_c", "dark_a", "sky_d", "dark_b")


def window(kind, width, height, seed):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:1:height * 1j, 0:1:width * 1j]

    def noise(rows, cols):
        return np.asarray(Image.fromarray(np.float32(rng.normal(0, 1, (rows, cols)))).resize((width, height), Image.Resampling.BICUBIC), float)

    bright = kind.startswith("sky")
    fall = np.clip(y / .62, 0, 1)[..., None]
    sky = np.array([58, 82, 124.]) * (1 - fall) + np.array([112, 136, 168.]) * fall
    puff = noise(5, 5) * .8 + noise(11, 12) * .5 + noise(24, 26) * .28
    cloud = np.clip((puff - .55 + .5 * np.exp(-((y - .3) / .16) ** 2)) / 1.5, 0, 1)[..., None]
    sky = sky * (1 - cloud * .85) + (np.array([206, 208, 212.]) - 60 * np.clip(y - .2, 0, 1)[..., None]) * cloud * .85
    ridge = .5 + .035 * np.sin(x * 5 + seed * 1.7) + .03 * np.tanh(6 * np.sin(x * 9 + seed)) + .008 * noise(2, 26)
    hill = np.clip((y - ridge) * height / 1.8, 0, 1)[..., None]
    rock = np.array([74, 47, 37.]) * (1 + .16 * np.sin((y + .02 * noise(4, 5)) * 34)[..., None] * (y < .62)[..., None] + .1 * noise(16, 5)[..., None])
    face = (sky * (1 - hill) + rock * hill) * 1.3
    folds = np.sin(x * 58 + .8 * np.sin(x * 21 + seed)) * .5 + .5
    drape = np.clip((y - .56) / .16, 0, 1) * (.3 + .4 * np.clip(np.abs(x - .5) * 2.6 - .1, 0, 1))
    face = face * (1 - drape[..., None]) + np.array([96, 74, 54.]) * (.42 + .6 * folds)[..., None] * drape[..., None]

    if not bright:
        face = face * [.42, .37, .34] + [9, 7, 6]

    slant = x * .8 + y * .5
    face = face + (13 * np.exp(-((slant - .5) / .06) ** 2))[..., None]

    for bar in (1 / 3, 2 / 3):
        off = (x - bar) * width
        cast = np.exp(-((off - 5.5) / 2.6) ** 2)
        face = face * (1 - .45 * cast)[..., None]
        cover = np.clip(3.4 - np.abs(off), 0, 1)[..., None]
        wood = np.array([128, 88, 56.]) * (1 + .16 * np.clip(-off / 2.4, -1, 1) + .06 * noise(24, 3))[..., None]
        face = face * (1 - cover) + wood * cover

    rim = np.minimum.reduce((x, 1 - x, (1 - y) * .7, y + .1))
    grime = np.clip(np.exp(-rim / .04) * .4 + .03 * noise(9, 9), 0, .5)[..., None]
    face = face * (1 - grime) + np.array([88, 72, 56.]) * grime
    edge = np.minimum.reduce((x * width, (1 - x) * width, (1 - y) * height))
    face = face * (.5 + .5 * np.clip(edge / 5, 0, 1))[..., None]

    return face * (.4 + .6 * np.clip(y / .12, 0, 1))[..., None]


def glass():
    width, height = room("pane")
    page = np.zeros((height, width, 3))
    wide, high = width // 3, height // 2

    for index, kind in enumerate(PANES):
        x, y = index % 3 * wide, index // 3 * high
        page[y:y + high, x:x + wide] = window(kind, wide, high, 12 + index)

    page[:, wide * 3:] = page[:, wide * 3 - 1:wide * 3]

    return page


DUST = np.array([184, 156, 122])


def dusted(page, cell, lane, amount, end=0.):
    left, top, width, height = RECT[cell]
    left, width = left + GUTTER, width - 2 * GUTTER
    top += GUTTER + sum(LANES[cell][:lane])
    high = LANES[cell][lane]
    rng = np.random.default_rng(lane * 7 + left)
    field = page[top:top + high, left:left + width].astype(float)
    level = field @ LUMA
    cling = np.clip(1 + .5 * (level - level.mean()) / max(level.std(), 1), .35, 1.5)
    patch = np.asarray(Image.fromarray(np.float32(rng.normal(0, 1, (3, width // 40)))).resize((width, high), Image.Resampling.BICUBIC), float)

    if end:
        far = np.arange(width) / end
        cover = np.broadcast_to((np.clip(1 - far, 0, 1) ** 1.25)[None], (high, width))
    else:
        cover = np.broadcast_to(np.linspace(.4, 1, high)[:, None], (high, width))

    mask = np.clip(amount * cover * (1 + .3 * patch) * (.55 + .45 * cling), 0, .85)[..., None]
    shade = np.clip(level / max(level.mean(), 1), .35, 1.25)[..., None]
    page[top:top + high, left:left + width] = clip8(field * (1 - mask) + DUST * (.3 + .7 * shade) * mask)


def sign(name):
    caption, ground, paint, metres = SIGNS[name]
    width, height = room(name)
    scale = 3
    w, h = width * scale, height * scale
    mask = Image.new("L", (w, h))
    pen = ImageDraw.Draw(mask)

    for inset, line in ((.055, 6), (.115, 3)):
        gap = int(inset * h)
        pen.rectangle((gap, gap, w - 1 - gap, h - 1 - gap), outline=205, width=line)

    ink = np.asarray(mask.resize((width, height), Image.Resampling.LANCZOS), float) / 255
    rng = np.random.default_rng(len(caption))
    boards = 3 if height > 80 else 2
    lanes = np.diff(np.linspace(0, height, boards + 1).astype(int))
    coat = painted_boards(ground, .05, (128, 108, 88), len(caption), .12, metres)
    wear = plank("wood_peeling_paint_weathered", len(caption), width, height, metres * .5, .3)
    chipped = np.clip((wear[..., 0] - wear[..., 2] - 34) / 22, 0, 1)
    page, top = np.zeros((height, width, 3)), 0

    for index, lane in enumerate(lanes):
        page[top:top + lane] = coat(index, width, lane, rng) * (.45 + .55 * edges(width, lane, rng))
        top += lane

    level = page @ LUMA
    grain = level / max(np.median(level), 1)
    strength = (ink * np.clip(1.02 - .72 * chipped, .2, 1))[..., None]
    lettering = np.asarray(paint, float) * np.clip(.42 + .55 * grain, .5, 1.08)[..., None]
    shadow = np.clip(np.roll(ink, (2, 1), (0, 1)) - ink, 0, 1)[..., None]

    return page * (1 - .42 * shadow) * (1 - strength) + lettering * strength


def lamp_glass():
    y, x = np.mgrid[-1:1:40j, -1:1:40j]
    glow = np.exp(-((x * 1.25) ** 2 + (y - .25) ** 2) * 2)
    soot = np.clip(-y - .35, 0, 1) * .55

    return (np.array([163, 100, 40]) + glow[..., None] * [92, 128, 136]) * (1 - soot)[..., None]


def paint():
    old = shipped()
    mean = {name: old_mean(old, name) for name in OLD}
    page = np.zeros((SIZE, SIZE, 3), np.uint8)
    raw_tone = mean["wood"] * [1.0, 1.0, 1.0]
    place(page, "wood", matched(stack(RECT["wood"], timber_boards(raw_tone, 1, .14), 1), raw_tone))
    place(page, "teal", matched(stack(RECT["teal"], painted_boards((204, 201, 194), .16, (150, 130, 108), 0, .17, 4.4), 2, True, True, (130, 250, 370), True), (204, 201, 194)))
    place(page, "cream", matched(stack(RECT["cream"], painted_boards(mean["cream"], .16, (150, 128, 104), 3), 3, True, True), mean["cream"]))
    brick = mean["red"] * [1.9, 1.6, 1.22]
    place(page, "red", matched(stack(RECT["red"], painted_boards(brick, .2, (146, 122, 102), 5, .16), 4, True, True), brick))
    plain = np.array([204, 201, 194])
    place(page, "pig", matched(stack(RECT["pig"], timber_boards(plain, 5, .17, .35, 2.4, 2, .05), 5), plain))
    place(page, "deck", matched(stack(RECT["deck"], timber_boards(plain * .93, 6, .13, .5, 1.9, 5, .05), 6), plain * .93))
    place(page, "timber", matched(stack(RECT["timber"], timber_boards(plain, 7, .12, .4, 2.4, 9, 0), 7), plain))
    beam = timber_boards(plain, 8, .17, .3, 7., 0, .02)
    span = timber_boards(plain, 8, .17, .3, 14., 1, .02)
    place(page, "siding", matched(stack(RECT["siding"], lambda index, *rest: (span if index == 1 else beam)(index, *rest), 8, False, split=True), plain))
    place(page, "strap", tone(crisp(resized(crop("rust_coarse_01", 0, 300, 1700, 140), *room("strap")), .6), mean["strap"], .15, .12) * edges(*room("strap"), np.random.default_rng(9)))
    place(page, "shutter", matched(shutters(plain), plain))
    place(page, "ashlar", matched(ashlar(plain), plain * 1.17))
    place(page, "block", matched(dressed(BLOCKS[3], *room("block"), plain, 77, .115), plain * 1.2))
    place(page, "masonry", matched(masonry(mean["masonry"]), mean["masonry"] * [1.2, 1.18, 1.13]))
    place(page, "adobe", matched(plaster(mean["adobe"]), mean["adobe"]))
    place(page, "shake", matched(np.pad(shingles(), ((0, room("shake")[1] - room("shake")[1] // 5 * 5), (0, 0), (0, 0)), mode="edge"), mean["shake"] * [1.14, 1.12, 1.13]))
    place(page, "tin", matched(zinc(), mean["tin"], .25))
    place(page, "iron", matched(iron(), mean["iron"]))
    place(page, "canvas", matched(sack(), mean["canvas"]))
    place(page, "strata", softened(matched(cliff(mean["strata"]), mean["strata"] * [1.1, 1.08, 1.0])))
    place(page, "rock", matched(boulder(mean["rock"]), mean["rock"] * [1.0, .97, .92]))
    place(page, "ore", matched(ore(mean["ore"]), mean["ore"]))
    place(page, "bark", matched(bark(mean["bark"]), mean["bark"]))
    place(page, "ribs", ribs(mean["ribs"]))
    place(page, "pear", pads(mean["pear"]))
    place(page, "pane", glass())
    place(page, "endgrain", rounds())
    place(page, "lantern", lamp_glass())
    place(page, "neutral", np.full((*room("neutral")[::-1], 3), 255.))

    for name in SIGNS:
        place(page, name, sign(name))

    for cell in ("wood", "cream", "red"):
        dusted(page, cell, 1, .32)
        dusted(page, cell, 2, .66)

    dusted(page, "teal", 3, .62)
    dusted(page, "pig", 2, .7, 125)
    dusted(page, "pig", 3, .7, 125)
    dusted(page, "siding", 0, .7, 125)

    return Image.fromarray(page)


def pack(image, target):
    sys.path.insert(0, str(ROOT / "tools"))
    import assetdeps

    assetdeps.ensure()
    import etcgen

    target.write_bytes(etcgen.encode_chain(etcgen.mip_chain(image.convert("RGBA"), 10, "B"), False, 0))


def main():
    global folder

    parser = argparse.ArgumentParser(description="Paint the 2048 px Frontier sheet from CC0 Poly Haven scans.")
    parser.add_argument("scans", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--etc", type=Path)
    args = parser.parse_args()
    folder = args.scans

    if args.fetch:
        fetch(folder)

    paint().save(args.output, quality=93, subsampling=0, optimize=True)

    if args.etc:
        pack(Image.open(args.output).convert("RGB"), args.etc)


if __name__ == "__main__":
    main()
