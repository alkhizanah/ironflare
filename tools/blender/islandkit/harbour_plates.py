"""Photo relief for the prop charts of the island harbour atlas.

python3 tools/blender/islandkit/harbour_plates.py ATLAS_JPG KIT_FOLDER PLATE_FOLDER OUTPUT_FOLDER

ATLAS_JPG is the sheet written by sunlit.py. Slab layout and slatted shutters
are kept from it, leaves and bark pass through untouched. Every chart keeps its place, so model UVs stay valid.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harbour
import sunlit
import weathered_atlas as charts
from weathered_atlas import blur, evened, luma, noise, resized, step

PLATES = HERE / "plates"
LAMP = np.array([-0.42, 0.66])
IRON = (1539, 1027, 250, 250)
SHUTTER = (1690, 901, 170, 100)
PAVING = (169, 161, 151)
DRESSED = (174, 160, 140)
LIMEWASH = np.array([0.965, 0.932, 0.915])


def plate(name, kind="diff"):
    return np.asarray(Image.open(PLATES / f"{name}_{kind}_1k.jpg").convert("RGB"), float)


def slopes(name, box, width, height, *, turn=0):
    x, y, w, h = box
    page = np.take(np.take(plate(name, "nor_gl"), np.arange(y, y + h), 0, mode="wrap"), np.arange(x, x + w), 1, mode="wrap")
    page = page / 127.5 - 1
    page -= page.mean((0, 1))
    if turn:
        page = np.rot90(page, 1).copy()
        page[..., 0], page[..., 1] = -page[..., 1], page[..., 0].copy()
    small = resized(page * 100 + 128, width, height)
    return (small[..., :2] - 128) / 100


def cavity(name, box, width, height, *, turn=0):
    x, y, w, h = box
    page = np.take(np.take(plate(name, "ao"), np.arange(y, y + h), 0, mode="wrap"), np.arange(x, x + w), 1, mode="wrap")
    if turn:
        page = np.rot90(page, 1)
    small = resized(page, width, height)[..., 0] / 255
    return small / np.percentile(small, 90)


def colour(name, box, width, height, *, turn=0):
    x, y, w, h = box
    page = np.take(np.take(plate(name), np.arange(y, y + h), 0, mode="wrap"), np.arange(x, x + w), 1, mode="wrap")
    if turn:
        page = np.rot90(page, 1)
    return resized(page, width, height)


def lit(slope, gain, limit=0.5):
    value = gain * (slope @ LAMP)
    return 1 + limit * np.tanh(value / limit)


def crisp(image, amount, radius=0.8):
    return image + amount * (image - np.stack([blur(image[..., k], radius) for k in range(3)], -1))


def tones(rgb, mean, contrast, chroma, flat=None):
    grey = luma(rgb)
    if flat:
        grey = grey - blur(grey, flat) + grey.mean()
    detail = np.clip((grey - grey.mean()) / grey.std(), -3.2, 3.2)
    tint = (rgb - luma(rgb)[..., None]) * chroma
    return np.asarray(mean, float) + contrast * detail[..., None] + tint - tint.mean((0, 1))


def balanced(rgb, mean):
    return rgb * (np.asarray(mean, float) / rgb.mean((0, 1)))


def limewash(seed, size, *, cracks):
    rng = np.random.default_rng(seed)
    ox, oy = rng.integers(0, 1024, 2)
    broad = slopes("clay_plaster", (int(ox), int(oy), 1560, 1560), size, size)
    trowel = slopes("white_rough_plaster", (int(oy), int(ox), 1024, 1024), size, size)
    fine = slopes("white_rough_plaster", (int(ox), int(oy), 2048, 2048), size, size)
    cross = slopes("clay_plaster", (int(oy), int(ox), 1300, 1300), size, size, turn=1)
    relief = lit(broad, 0.30) * lit(cross, 0.32) * lit(trowel, 0.34) * lit(fine, 0.62)
    relief = 1 + 0.13 * np.tanh((relief - relief.mean()) / relief.std() * 0.036 / 0.13)
    grit = noise(rng, size, size, [(0.55, 1.0)])
    relief *= 1 + 0.017 * grit
    coats = noise(rng, size, size, [(60, 1.0), (17, 0.5)])
    relief *= 1 + 0.009 * coats
    pits = step(-noise(rng, size, size, [(0.95, 1.0)]), 2.75, 3.3)
    relief *= 1 - 0.22 * pits
    lines = charts.fissures(rng, size, cracks, 70, top=0.05, bottom=0.8)
    relief *= 1 - 0.20 * lines
    relief += 0.05 * np.roll(lines, (1, 1), (0, 1)) * (1 - lines)
    return relief, rng


def dampness(rgb, relief, rng, *, strength=1.0):
    size = len(rgb)
    y = np.mgrid[:size, :size][0] / size
    ragged = noise(rng, size, size, [(34, 1.0), (12, 0.6), (4, 0.3)])
    rise = y + 0.026 * ragged
    wet = step(rise, 0.83, 0.985) * strength
    rgb = rgb * (1 - wet[..., None] * [0.20, 0.20, 0.215])
    tide = np.exp(-(((rise - 0.862) / 0.008) ** 2)) * step(noise(rng, size, size, [(26, 1.0)]), -0.2, 1.1) * strength
    rgb *= 1 - tide[..., None] * [0.05, 0.065, 0.10]
    salt = np.exp(-(((rise - 0.842) / 0.012) ** 2)) * step(noise(rng, size, size, [(5, 1.0), (1.4, 0.7)]), 0.2, 1.4)
    rgb += salt[..., None] * 13 * strength
    stain = step(noise(rng, size, size, [(58, 1.0), (19, 0.7), (6, 0.35)]), 0.1, 1.7) * step(y, 0.30, 0.86) * strength
    rgb *= 1 - stain[..., None] * [0.085, 0.10, 0.125]
    flake = noise(rng, size, size, [(15, 1.0), (5, 0.6), (1.4, 0.35)])
    chips = np.clip(blur(step(flake + 1.5 * step(rise, 0.76, 1.0), 2.15, 2.32) * step(rise, 0.70, 0.78), 0.6), 0, 1) * strength
    return scars(rgb, chips, relief, rng)


def scars(rgb, chips, relief, rng):
    size = len(rgb)
    lip = np.clip(np.roll(chips, (1, 1), (0, 1)) - chips, 0, 1)
    under = np.clip(np.roll(chips, (-1, -1), (0, 1)) - chips, 0, 1)
    sand = 1 + 0.05 * noise(rng, size, size, [(0.7, 1.0), (2.0, 0.5)])
    render = np.array([171, 158, 137]) * (relief * sand)[..., None]
    rgb = rgb * (1 - chips[..., None]) + render * chips[..., None]
    rgb *= 1 + 0.10 * lip[..., None]
    shade = np.clip(chips - np.roll(chips, (1, 1), (0, 1)), 0, 1)
    return rgb * (1 - 0.34 * shade[..., None]) * (1 - 0.05 * under[..., None])


def runoff(rgb, rng, depth=0.10):
    size = len(rgb)
    y = np.mgrid[:size, :size][0] / size
    column = blur(np.repeat(rng.normal(0, 1, (1, size)), size, 0), 1.3)
    column /= column.std()
    reach = 0.05 + 0.10 * np.abs(blur(np.repeat(rng.normal(0, 1, (1, size)), size, 0), 7)) / 0.12
    streak = np.clip(column - 0.75, 0, 1.9) * np.exp(-((y / np.clip(reach, 0.03, 0.34)) ** 1.3))
    return rgb * (1 - depth * streak[..., None] * [0.92, 1.0, 1.10])


def ground_wall(mean, seed):
    relief, rng = limewash(seed, 512, cracks=4)
    rgb = np.asarray(mean, float) * relief[..., None]
    return dampness(rgb, relief, rng), relief


def upper_wall(mean, seed):
    relief, rng = limewash(seed, 512, cracks=3)
    return runoff(np.asarray(mean, float) * relief[..., None], rng)


def banded_wall(mean, seed, paint):
    relief, rng = limewash(seed, 512, cracks=4)
    rgb = np.asarray(mean, float) * relief[..., None]
    y = np.mgrid[:512, :512][0]
    ragged = noise(rng, 512, 512, [(34, 1.0), (12, 0.6)])
    wet = step(y / 512 + 0.02 * ragged, 0.70, 0.89)
    rgb *= 1 - wet[..., None] * [0.06, 0.06, 0.065]
    edge = 453 + 0.7 * noise(rng, 1, 512, [(22, 1.0), (3, 0.8)])[0]
    band = np.clip((y - edge[None]) / 1.2 + 0.5, 0, 1)
    worn = noise(rng, 512, 512, [(8, 1.0), (2.6, 0.9), (1.0, 0.6)]) + 0.9 * step(y, 470, 512)
    keep = 1 - 0.9 * step(worn, 2.35, 2.75)
    brush = 1 + 0.035 * noise(rng, 512, 512, [(1.0, 0.6), (9, 0.8)])
    pigment = np.asarray(paint, float) * (relief**1.5 * brush)[..., None]
    pigment *= 1 - 0.16 * step(y, 492, 511)[..., None]
    mask = (band * keep)[..., None]
    rgb = rgb * (1 - mask) + pigment * mask
    edge_shade = np.clip(np.roll(keep, (1, 1), (0, 1)) - keep, 0, 1) * band
    return rgb * (1 - 0.30 * edge_shade[..., None])


def coping(mean, width, height, seed):
    relief, rng = limewash(seed, max(width, height), cracks=0)
    relief = relief[:height, :width]
    rgb = np.asarray(mean, float) * (0.4 + 0.6 * relief)[..., None]
    pits = step(-noise(rng, height, width, [(1.3, 1.0), (0.7, 0.5)]), 2.1, 2.9)
    lichen = step(noise(rng, height, width, [(4.5, 1.0), (1.4, 0.7)]), 2.4, 3.2)
    rgb *= 1 - 0.24 * pits[..., None]
    return rgb * (1 - lichen[..., None] * [0.17, 0.17, 0.24])


def board(length, wide, row, start, *, mean, contrast=17, chroma=0.75, source="weathered_brown_planks", rows=13.0, mirror=False):
    pitch = 1024 / rows
    top = int((row % int(rows)) * pitch + 0.11 * pitch)
    tall = int(pitch * 0.80)
    long = int(np.clip(length * tall / wide, 260, 1024))
    box = (int(start), top, long, tall)
    skin = colour(source, box, length, wide)
    slope = slopes(source, box, length, wide)
    if mirror:
        skin, slope = skin[:, ::-1], slope[:, ::-1] * [-1, 1]
    strip = tones(skin, mean, contrast, chroma)
    return strip * lit(slope, 0.55)[..., None]


def planking(width, height, count, *, along, seed, mean, gap=2.0, contrast=17, chroma=0.75, spread=0.13):
    rng = np.random.default_rng(seed)
    across, length = (height, width) if along == "x" else (width, height)
    cuts = np.linspace(0, across, count + 1).round().astype(int)
    canvas = np.zeros((across, length, 3))
    first = int(rng.integers(0, 12))
    for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        tone = np.asarray(mean, float) * rng.uniform(1 - spread, 1 + spread * 0.7) * [1, rng.uniform(0.975, 1.01), rng.uniform(0.93, 1.03)]
        strip = board(length, b - a, first + i * 5, rng.integers(0, 1024), mean=tone, contrast=contrast, chroma=chroma, mirror=rng.random() < 0.5)
        near = np.minimum(np.arange(b - a), np.arange(b - a)[::-1])[:, None]
        strip *= 1 - 0.80 * np.exp(-((near / gap) ** 1.7))[..., None] * charts.shelter(i, count, b - a)
        crown = np.arange(b - a)[:, None]
        strip *= 1 + 0.20 * np.exp(-(((crown - gap * 1.6) / 1.1) ** 2))[..., None]
        canvas[a:b] = strip
    return crisp(canvas if along == "x" else canvas.transpose(1, 0, 2), 0.35)


def crate_side():
    _, _, w, h = charts.CRATE_SIDE
    out = planking(w, h, 3, along="x", seed=41, mean=(178, 149, 112), gap=3.0)
    batten = planking(24, h, 1, along="y", seed=9, mean=(190, 161, 122), gap=1.4)
    points = []
    for x0 in (3, w - 27):
        out[:, max(0, x0 - 4) : x0] *= 0.66
        out[:, x0 + 24 : x0 + 30] *= np.linspace(0.40, 0.95, min(6, w - x0 - 24))[None, :, None]
        out[2 : h - 2, x0 : x0 + 24] = batten[2 : h - 2]
        out[2 : h - 2, x0 : x0 + 1] *= 1.18
        for band in range(3):
            points += [(x0 + 8, (band + 0.33) * h / 3), (x0 + 16, (band + 0.67) * h / 3)]
    return charts.nails(out, points)


def crate_lid():
    _, _, w, h = charts.CRATE_LID
    out = planking(w, h, 5, along="x", seed=77, mean=(186, 157, 118), gap=2.4)
    points = [(x, (i + t) * h / 5) for x in (12, w - 13) for i in range(5) for t in (0.3, 0.7)]
    return charts.nails(out, points)


def lane(width, height):
    out = planking(width, height, 8, along="y", seed=5, mean=(184, 154, 117), gap=1.5)
    return charts.nails(out, [((i + 0.5) * width / 8, row) for i in range(8) for row in (12, height - 12)], 1.2)


def peel(width, height, box, *, bare_share, turn=0):
    skin = colour("wood_peeling_paint_weathered", box, width, height, turn=turn)
    slope = slopes("wood_peeling_paint_weathered", box, width, height, turn=turn)
    warm = skin[..., 0] - skin[..., 2]
    grain = evened(luma(skin), 6)
    chance = warm + 0.5 * grain
    line = np.quantile(chance, 1 - bare_share)
    bare = step(chance, line - 3, line + 5)
    return bare, slope, grain


def painted_boards(width, height, box, paint, *, bare_share, timber=(172, 146, 116), turn=0, seed=3):
    rng = np.random.default_rng(seed)
    bare, slope, grain = peel(width, height, box, bare_share=bare_share, turn=turn)
    scale = max(paint) / 200
    coat = np.asarray(paint, float) * (lit(slope, 0.55) * (1 + 0.0035 * np.clip(grain, -14, 14)))[..., None]
    faded = noise(rng, height, width, [(26, 1.0), (7, 0.5)])
    coat *= 1 + 0.028 * faded[..., None]
    wood = np.asarray(timber, float) * (lit(slope, 0.8) * (1 + 0.008 * np.clip(grain, -20, 20)))[..., None]
    out = coat * (1 - bare[..., None]) + wood * bare[..., None]
    lip = np.clip(np.roll(bare, (-1, -1), (0, 1)) - bare, 0, 1)
    shade = np.clip(bare - np.roll(bare, (1, 1), (0, 1)), 0, 1)
    out *= 1 - 0.38 * shade[..., None]
    return out + (26 * scale * lip)[..., None]


def shutters(old):
    h, w = old.shape[:2]
    grey = luma(old)
    form = blur(grey, 0.45)
    fresh = painted_boards(w, h, (60, 120, 620, 620), (1, 1, 1), bare_share=0.045, timber=(1.9, 1.62, 1.28))
    paint = np.stack([blur(old[..., k], 0.45) for k in range(3)], -1)
    form_tone = (form / np.median(form))[..., None]
    detail = luma(fresh)[..., None]
    bare = (fresh[..., 0] - fresh[..., 2] > 0.25)[..., None]
    timber = np.array([168, 141, 110]) * np.clip(form_tone, 0.25, 1.15) * detail / 1.6
    return np.where(bare & (form[..., None] > 38), timber, paint * np.clip(detail, 0.7, 1.25))


def blue_boards(old):
    h, w = old.shape[:2]
    tone = np.median(old.reshape(-1, 3), 0)
    return painted_boards(w, h, (12, 420, 1000, 148), tone, bare_share=0.055, timber=(150, 128, 103), seed=20)


def white_paint():
    _, _, w, h = charts.PAINTWOOD
    return painted_boards(w, h, (40, 330, 900, 548), (214, 214, 212), bare_share=0.045, timber=(170, 152, 130))


def door():
    w, h, big = 126, 244, 4
    y, x = (np.mgrid[: h * big, : w * big] + 0.5) / big
    height = np.zeros((h * big, w * big))
    for top, bottom in ((26, 112), (137, 174), (189, 226)):
        for left in (22, 70):
            inset = np.minimum(np.minimum(x - left, left + 36 - x), np.minimum(y - top, bottom - y))
            height -= 3.0 * step(inset, 0.0, 2.6)
            height += 2.6 * step(inset, 5.0, 10.0)
    for row in (22, 118, 133, 182):
        height -= 0.5 * np.exp(-(((y - row) / 0.7) ** 2)) * ((x > 5) & (x < 20))
    down = np.gradient(height, 1 / big, axis=0)
    across = np.gradient(height, 1 / big, axis=1)
    shade = 1 + 0.42 * np.tanh(1.05 * (0.42 * across + 0.80 * down) * 1.0)
    recess = 1 - 0.055 * np.clip(-height, 0, 3)
    form = resized((shade * recess)[..., None].repeat(3, 2) * 128, w, h)[..., 0] / 128
    out = painted_boards(w, h, (80, 40, 900, 465), (206, 206, 205), bare_share=0.035, timber=(172, 154, 131), turn=1)
    yy, xx = np.mgrid[:h, :w]
    foot = step(yy / h + 0.02 * noise(np.random.default_rng(3), h, w, [(8, 1.0)]), 0.88, 1.0)
    out = out * form[..., None] * (1 - 0.22 * foot[..., None] * [1.0, 1.0, 1.05])
    for row in (18, 122, 230):
        strap = (np.abs(yy - row) < 3) & (xx < 24 - 1.5 * np.abs(yy - row))
        out[strap] = np.array([62, 59, 57]) * (1.25 - 0.13 * (yy[strap] - row + 3))[:, None]
        under = (np.abs(yy - row - 4) < 1) & (xx < 22)
        out[under] *= 0.62
        for spot in (6, 16):
            out[row - 1 : row + 1, spot : spot + 2] = 128
    return out


def enamel():
    _, _, w, h = charts.METAL
    rng = np.random.default_rng(57)
    box = (520, 420, 560, 386)
    skin = colour("rusty_metal_02", box, w, h)
    rusty = skin[..., 0] - skin[..., 2]
    line = np.quantile(rusty, 0.915)
    core = step(rusty, line, line + 34)
    halo = np.clip(blur(core, 2.2) * 1.5, 0, 1)
    run = core.copy()
    for shift in range(1, 40):
        run = np.maximum(run, np.roll(core, shift, 0) * (1 - shift / 40) * 0.8)
    run = np.clip(blur(run, 0.7), 0, 1)
    slope = slopes("green_metal_rust", (100, 100, 700, 482), w, h)
    value = 212 * lit(slope, 0.8) * (1 + 0.012 * noise(rng, h, w, [(14, 1.0), (0.7, 0.8)]))
    scuffs = np.clip(charts.fissures(rng, 256, 9, 26), 0, 1)[:h, :w]
    value = value * (1 - 0.16 * scuffs)
    out = value[..., None] * (1 - np.maximum(0.55 * halo, run)[..., None] * [0.14, 0.33, 0.50])
    scale = np.array([118, 74, 50]) * (1 + 0.16 * noise(rng, h, w, [(0.8, 1.0), (3, 0.5)]))[..., None]
    out = out * (1 - core[..., None]) + scale * core[..., None]
    lip = np.clip(np.roll(core, (-1, -1), (0, 1)) - core, 0, 1)
    return out * (1 + 0.10 * lip[..., None])


def solar(width, height, mean):
    rng = np.random.default_rng(23)
    y, x = np.mgrid[:height, :width] + 0.5
    column, row = x / width * 6, y / height * 5
    tint = rng.uniform(0.90, 1.10, (5, 6))[row.astype(int), column.astype(int)]
    sheen = 1 + 0.16 * (0.5 - y / height)
    out = np.asarray(mean, float) * (tint * sheen * (1 + 0.03 * noise(rng, height, width, [(0.7, 1.0)])))[..., None]
    bus = np.clip(1.1 - np.abs((column * 2) % 1 - 0.5) * width / 12, 0, 1)
    gap = np.clip(1.2 - np.abs((row + 0.5) % 1 - 0.5) * height / 5, 0, 1)
    out = out * (1 - 0.16 * bus[..., None]) + np.array([150, 160, 172]) * 0.16 * bus[..., None]
    out = out * (1 - 0.62 * gap[..., None]) + np.array([176, 184, 192]) * 0.62 * gap[..., None]
    dust = step(y / height + 0.03 * noise(rng, height, width, [(8, 1.0)]), 0.80, 1.06)[..., None]
    return out * (1 - 0.22 * dust) + np.array([168, 158, 140]) * 0.22 * dust


def cast_iron():
    _, _, w, h = IRON
    rng = np.random.default_rng(91)
    slope = slopes("white_rough_plaster", (0, 0, 1024, 1024), w, h)
    worn = noise(rng, h, w, [(6, 0.8), (2.2, 1.0), (0.9, 0.8)])
    rust = step(worn, 1.25, 2.3)
    paint = 150 * lit(slope, 1.5) * (1 + 0.05 * noise(rng, h, w, [(0.8, 1.0)]))
    orange = np.array([150, 98, 66]) * (lit(slope, 1.9) * (1 + 0.12 * noise(rng, h, w, [(0.8, 1.0), (2.4, 0.7)])))[..., None]
    out = paint[..., None] * [0.97, 1.0, 1.03] * (1 - rust[..., None]) + orange * rust[..., None]
    lip = np.clip(rust - np.roll(rust, (1, 1), (0, 1)), 0, 1)
    return out * (1 - 0.35 * lip[..., None])


def terracotta(width, height, mean):
    rng = np.random.default_rng(31)
    slope = slopes("white_rough_plaster", (0, 0, 900, 900), width, height)
    y = np.mgrid[:height, :width][0]
    ring = blur(np.repeat(rng.normal(0, 1, (height, 1)), width, 1), 0.9)
    ring = ring / ring.std() * (0.7 + 0.3 * step(noise(rng, height, width, [(18, 1.0)]), -1, 1))
    form = lit(slope, 0.75) * (1 + 0.014 * ring) * (1 + 0.024 * noise(rng, height, width, [(0.7, 1.0), (2.0, 0.6)]))
    fire = noise(rng, height, width, [(30, 1.0), (9, 0.5)])
    clay = np.asarray(mean, float) * form[..., None] * (1 + 0.030 * fire[..., None] * [0.7, 1.2, 1.4])
    bloom = step(noise(rng, height, width, [(13, 1.0), (4, 0.8), (1.1, 0.5)]) + 0.8 * step(y / height, 0.45, 0.9), 1.5, 3.2)
    clay = clay * (1 - 0.40 * bloom[..., None]) + np.array([214, 194, 172]) * (0.40 * bloom * form)[..., None]
    soil = step(y / height + 0.03 * noise(rng, height, width, [(10, 1.0), (3, 0.6)]), 0.86, 1.0)
    clay *= 1 - soil[..., None] * [0.26, 0.27, 0.27]
    pits = step(-noise(rng, height, width, [(0.9, 1.0)]), 2.2, 2.9)
    flecks = step(noise(rng, height, width, [(0.7, 1.0)]), 2.6, 3.2)
    clay *= 1 - 0.36 * pits[..., None]
    return clay + 34 * flecks[..., None]


def crag(width, height, old):
    box = (40, 60, 900, 900)
    skin = colour("rock_face_03", box, width, height)
    slope = slopes("rock_face_03", box, width, height)
    rock = tones(skin, (0, 0, 0), 13, 0.55, flat=40)
    rock = (rock + old.mean((0, 1))) * lit(slope, 0.95, 0.42)[..., None]
    rock *= np.clip(cavity("rock_face_03", box, width, height), 0.35, 1.05)[..., None] ** 1.2
    rng = np.random.default_rng(8)
    lichen = step(noise(rng, height, width, [(7, 1.0), (2, 0.8), (0.8, 0.5)]) + 1.2 * (slope[..., 1] > 0.1), 2.0, 2.9)
    rock = rock * (1 - 0.45 * lichen[..., None]) + np.array([176, 160, 104]) * (0.45 * lichen * lit(slope, 0.9))[..., None]
    return balanced(crisp(rock, 0.3), old.mean((0, 1)))


COURSES = (0, 51, 120, 189, 257, 321, 394, 500)


def coursed(rng, side):
    size = side * sunlit.FINE
    y, x = (np.mgrid[:size, :size] + 0.5) / sunlit.FINE
    y = y + 1.1 * noise(rng, size, size, [(150, 1.0), (52, 0.45)])
    x = x + 1.3 * noise(rng, size, size, [(130, 1.0), (46, 0.5)])
    label = np.zeros((size, size), int)
    total, above = 0, None
    for top, bottom in zip(COURSES[:-1], COURSES[1:]):
        cuts = [0.0]
        while cuts[-1] < side:
            wide = rng.uniform(88, 176)
            near = cuts[-1] + wide
            if above is not None:
                near += 20 * np.sign(near - above[np.abs(above - near).argmin()]) * (np.abs(above - near).min() < 18)
            cuts.append(near if side - near > 62 else side + 9)
        row = (y >= top) & (y < bottom) | (top == 0) & (y < 0) | (bottom == side) & (y >= side)
        label[row] = total + np.clip(np.searchsorted(cuts, x[row]) - 1, 0, len(cuts) - 2)
        total += len(cuts) - 1
        above = np.array(cuts)
    return label, total


def facing(edge, fine):
    soft = blur(edge, 1.6 * fine)
    down = np.roll(soft, -fine, 0) - np.roll(soft, fine, 0)
    across = np.roll(soft, -fine, 1) - np.roll(soft, fine, 1)
    return np.clip((0.42 * across + 0.80 * down) / 1.6, -1, 1)


def chisel(rng, stone, edge, share, strokes, reach):
    fine = sunlit.FINE
    page = Image.new("L", stone.shape[::-1])
    draw = ImageDraw.Draw(page)
    inside = edge > reach * 0.5
    for i in range(stone.max() + 1):
        if rng.random() > share:
            continue
        rows, cols = np.nonzero(inside & (stone == i))
        if not len(rows):
            continue
        heading = rng.uniform(0.5, 1.1) * rng.choice([-1, 1])
        for at in rng.integers(0, len(rows), rng.integers(*strokes)):
            turn = heading + rng.normal(0, 0.22)
            half = np.array([np.cos(turn), np.sin(turn)]) * fine * reach * rng.uniform(0.12, 0.5)
            middle = np.array([cols[at], rows[at]])
            tone = int(rng.uniform(90, 255))
            draw.line([*(middle - half), *middle], fill=tone, width=round(fine * rng.uniform(0.9, 1.4)))
            draw.line([*middle, *(middle + half)], fill=int(tone * 0.7), width=round(fine * 0.7))
    return np.asarray(page, float) / 255 * step(edge, 2.2, 3.4)


def pocks(rng, size, edge, low, high):
    fine = sunlit.FINE
    crowd = step(noise(rng, size, size, [(26 * fine, 1.0), (9 * fine, 0.7)]), 0.1, 1.7)
    spots = -noise(rng, size, size, [(0.62 * fine, 1.0), (1.15 * fine, 0.8)])
    return step(spots, low - 1.1 * crowd, high - 1.1 * crowd) * step(edge, 2.0, 3.2)


def grain(rng, side, fuzz, fleck):
    crowd = 0.35 + 0.65 * step(noise(rng, side, side, [(22, 1.0), (7, 0.7)]), -0.5, 1.3)
    sand = noise(rng, side, side, [(0.55, 1.0)])
    dark = step(-noise(rng, side, side, [(0.7, 1.0)]), 1.9, 2.5)
    light = step(noise(rng, side, side, [(0.6, 1.0)]), 2.1, 2.7)
    return crowd * (fuzz * sand - 1.4 * fleck * dark + fleck * light)


def struck(face, marks, depth, lip):
    fine = sunlit.FINE
    return face * (1 - depth * marks) + lip * np.roll(marks, (fine, fine // 2), (0, 1)) * (1 - marks)


def ashlar(old, seed=19):
    rng = np.random.default_rng(seed)
    side, fine = len(old), sunlit.FINE
    size = side * fine
    stone, count = coursed(rng, side)
    edge = sunlit.border_distance(stone) / fine
    chips = step(noise(rng, size, size, [(2.6 * fine, 1.0), (1.2 * fine, 0.55)]), 1.7, 2.3)
    chips *= step(-edge, -5.5, -3.0)
    edge -= 0.35 * noise(rng, size, size, [(30, 1.0), (9, 0.8)]) + 1.5 * chips
    broad = noise(rng, size, size, [(190, 1.0), (84, 0.7)])
    dressed = noise(rng, size, size, [(34, 1.0), (15, 0.6)])
    height = 1.6 * step(edge, 0.8, 4.5) + 0.42 * broad + 0.26 * dressed
    down = np.roll(height, -fine, 0) - np.roll(height, fine, 0)
    across = np.roll(height, -fine, 1) - np.roll(height, fine, 1)
    form = np.clip(0.105 * (0.42 * across + 0.80 * down), -0.17, 0.15)
    side_lit = facing(edge, fine)

    grey = luma(old).mean()
    warm = np.array([[1.02, 1.0, 0.95], [1.035, 0.995, 0.92], [0.985, 1.005, 0.99], [1.03, 1.0, 0.94]])
    tint = np.asarray(old.mean((0, 1)))[None] * warm[rng.integers(0, 4, count)] * rng.uniform(0.88, 1.12, (count, 1))
    face = 1 + form + 0.026 * broad + 0.022 * dressed
    rim = np.exp(-(((edge - 1.75) / 0.62) ** 2))
    face += rim * np.where(side_lit > 0, 0.52 * side_lit, 0.26 * side_lit) * (0.75 + 0.25 * np.tanh(dressed))
    face = struck(face, chips, 0.28, 0.24)
    face = struck(face, chisel(rng, stone, edge, 0.62, (7, 17), 9.0), 0.38, 0.18)
    face = struck(face, pocks(rng, size, edge, 3.45, 3.80), 0.52, 0.20)
    rgb = tint[stone] * face[..., None]
    joint = 1 - step(edge, 0.75, 1.15)
    bed = grey * np.array([0.33, 0.29, 0.245]) * (1 + 0.10 * dressed)[..., None]
    rgb = rgb * (1 - joint[..., None]) + bed * joint[..., None]

    out = resized(rgb, side, side)
    rough = resized((0.55 + 0.60 * rng.random(count) ** 1.5)[stone][..., None].repeat(3, 2) * 128, side, side)[..., 0] / 128
    hewn = lit(slopes("rock_face_03", (40, 60, 900, 900), side, side), 0.55, 0.20)
    skin = lit(slopes("white_rough_plaster", (0, 0, 1500, 1500), side, side), 0.75)
    out *= (1 + rough * (hewn * skin - 1))[..., None]
    stain = tones(colour("rock_face_03", (300, 200, 700, 700), side, side), (0, 0, 0), 7, 0, flat=60)
    out += blur(stain[..., 0], 1.0)[..., None] * [1.0, 0.95, 0.86]
    out *= (1 + rough * grain(rng, side, 0.030, 0.15))[..., None]
    y = np.mgrid[:side, :side][0] / side
    foot = step(y + 0.05 * noise(rng, side, side, [(40, 1.0), (12, 0.5)]), 0.80, 1.02)
    out *= 1 - foot[..., None] * [0.20, 0.17, 0.21]
    return balanced(crisp(out, 0.75, 0.7), DRESSED)


def stepped(rng, stone, count, levels):
    touch = np.zeros((count, count), bool)
    for axis in (0, 1):
        other = np.roll(stone, 1, axis)
        touch[stone, other] = touch[other, stone] = True
    np.fill_diagonal(touch, False)
    level = np.full(count, -1)
    used = np.zeros(levels, int)
    for i in np.argsort(-touch.sum(1)):
        near = np.bincount(level[touch[i]][level[touch[i]] >= 0], minlength=levels)
        cost = near * 100 + used + rng.random(levels)
        level[i] = cost.argmin()
        used[level[i]] += 1
    return level


def paving(old, seed=61):
    rng = np.random.default_rng(seed)
    side, fine = sunlit.PAVE[1], sunlit.FINE
    size = side * fine
    stone = sunlit.slab_labels(rng, size)
    count = stone.max() + 1
    edge = sunlit.border_distance(stone) / fine
    chips = step(noise(rng, size, size, [(2.8 * fine, 1.0), (1.3 * fine, 0.5)]), 1.6, 2.2)
    chips *= step(-edge, -5.5, -3.0)
    edge -= 0.38 * noise(rng, size, size, [(22, 1.0), (8, 0.7)]) + 1.1 * chips
    joint = 1.30 + 0.42 * np.clip(noise(rng, size, size, [(52, 1.0), (24, 0.4)]), -1.6, 2.2)
    face = step(edge, joint - 0.25, joint + 0.30)

    broad = noise(rng, size, size, [(110, 1.0), (44, 0.8), (19, 0.5)])
    rough = noise(rng, size, size, [(13, 1.0), (6, 0.7)])
    height = 0.34 * broad + 0.16 * rough
    slope = np.roll(height, (fine // 2, fine // 2), (0, 1)) - np.roll(height, (-fine // 2, -fine // 2), (0, 1))
    tone = np.array([0.90, 0.97, 1.03, 1.09])[stepped(rng, stone, count, 4)] * rng.uniform(0.97, 1.03, count)
    hue = np.array([[148, 137, 122], [145, 137, 125], [149, 136, 119], [143, 137, 128]], float)[rng.integers(0, 4, count)]
    tint = hue * tone[:, None]
    shade = 1 + 0.045 * broad + 0.024 * rough + np.clip(0.10 * slope, -0.12, 0.12)
    side_lit = facing(edge, fine)
    rim = np.exp(-(((edge - joint - 0.75) / 0.6) ** 2))
    shade += rim * (0.07 + np.where(side_lit > 0, 0.20 * side_lit, 0.16 * side_lit))
    shade = struck(shade, chips, 0.18, 0.12)
    shade = struck(shade, chisel(rng, stone, edge, 0.40, (3, 9), 8.0), 0.17, 0.08)
    shade = struck(shade, pocks(rng, size, edge, 3.5, 3.95), 0.30, 0.10)
    rgb = tint[stone] * shade[..., None]
    rust = step(noise(rng, size, size, [(70, 1.0), (22, 0.6)]), 0.8, 2.2)
    rgb *= 1 + rust[..., None] * [0.030, -0.002, -0.050]
    dirt = step(noise(rng, size, size, [(64, 1.0), (20, 0.7)]), -0.6, 1.4)[..., None]
    grit = 1 + 0.10 * noise(rng, size, size, [(0.8 * fine, 1.0)])[..., None]
    mortar = (np.array([138.0, 126.0, 108.0]) * (1 - dirt) + np.array([88.0, 77.0, 63.0]) * dirt) * grit
    small = resized(mortar * (1 - face[..., None]) + rgb * face[..., None], side, side)
    coarse = (0.35 + 0.65 * rng.random(count) ** 1.5)[stone]
    coarse = resized(coarse[..., None].repeat(3, 2) * 128, side, side)[..., 0] / 128
    hewn = lit(slopes("rock_face_03", (200, 0, 1000, 1000), side, side), 0.55, 0.20)
    small *= (1 + coarse * (hewn - 1))[..., None]
    small *= (1 + coarse * grain(rng, side, 0.026, 0.11))[..., None]
    return balanced(crisp(small, 0.45, 0.7), PAVING)


def cloth(size, mean, seed, *, weave, stitches=()):
    rng = np.random.default_rng(seed)
    box = (int(rng.integers(0, 500)), int(rng.integers(0, 500)), 330, 330)
    thread = slopes("rough_linen", box, size, size)
    skin = tones(colour("rough_linen", box, size, size), (0, 0, 0), 5, 0)
    slack = noise(rng, size, size, [(26, 1.0), (10, 0.42)])
    fold = np.stack((np.roll(slack, -3, 1) - np.roll(slack, 3, 1), np.roll(slack, 3, 0) - np.roll(slack, -3, 0)), -1)
    fold /= fold.std()
    out = (np.asarray(mean, float) + skin) * (lit(thread, weave) * lit(-fold, 0.075))[..., None]
    y, x = np.mgrid[:size, :size]
    for row in stitches:
        d = y - row * size
        out *= 1 - 0.26 * np.exp(-(((d + 4) / 1.0) ** 2))[..., None]
        out *= 1 + 0.10 * np.exp(-(((d + 1) / 2.2) ** 2))[..., None]
        out *= 1 - 0.30 * (np.exp(-(((d - 3) / 0.8) ** 2)) * (x % 7 < 4))[..., None]
    return out


def hessian(size, mean):
    rng = np.random.default_rng(12)
    box = (120, 200, 210, 210)
    thread = slopes("hessian_380", box, size, size)
    skin = tones(colour("hessian_380", box, size, size), mean, 13, 0.9)
    slack = noise(rng, size, size, [(18, 1.0), (7, 0.4)])
    fold = np.roll(slack, 3, 0) - np.roll(slack, -3, 0)
    out = skin * (lit(thread, 0.9) * (1 + 0.055 * fold / fold.std()))[..., None]
    dust = step(np.mgrid[:size, :size][0] / size + 0.05 * slack, 0.80, 1.02)
    return out * (1 - dust[..., None] * [0.18, 0.21, 0.26])


def build(source, kit):
    old = np.asarray(Image.open(source).convert("RGB"), float)
    sheet = old.copy()

    def cell(x, y, w, h):
        return old[y : y + h, x : x + w]

    def put(data, box, gutter):
        charts.paste(sheet, data, *box, gutter)

    wrap = (np.arange(512) - sunlit.PAVE[0]) % sunlit.PAVE[1]
    sheet[:512, :512] = paving(cell(*(sunlit.PAVE[0],) * 2, *(sunlit.PAVE[1],) * 2))[wrap][:, wrap]
    lime = np.median(cell(560, 560, 400, 400).reshape(-1, 3), 0) * LIMEWASH
    ground, relief = ground_wall(lime, 611)
    put(ground, (518, 6, 500, 500), 6)
    put(upper_wall(lime, 207), (518, 518, 500, 500), 6)
    paint = np.median(cell(20, 980, 470, 30).reshape(-1, 3), 0)
    put(banded_wall(lime, 433, paint), (6, 518, 500, 500), 6)
    put(ashlar(cell(1030, 6, 500, 500)), (1030, 6, 500, 500), 6)

    cap = coping(np.median(cell(1545, 520, 495, 120).reshape(-1, 3), 0), 500, 500, 88)
    shutter = sheet[SHUTTER[1] : SHUTTER[1] + SHUTTER[3], SHUTTER[0] : SHUTTER[0] + SHUTTER[2]].copy()
    glass = old[676:918, 1870:2019].copy()
    straw = old[658:889, 1696:1857].copy()
    white = old[976:1024, 2000:2048].copy()
    put(cap, (1542, 518, 500, 500), 6)
    sheet[676:918, 1870:2019] = glass
    sheet[658:889, 1696:1857] = straw
    sheet[SHUTTER[1] : SHUTTER[1] + SHUTTER[3], SHUTTER[0] : SHUTTER[0] + SHUTTER[2]] = shutter
    sheet[976:1024, 2000:2048] = white

    put(crate_side(), charts.CRATE_SIDE, 8)
    put(crate_lid(), charts.CRATE_LID, 8)
    put(lane(250, 250), (1795, 1027, 250, 250), 3)
    blue = blue_boards(cell(1542, 432, 500, 74))
    put(blue, (1542, 432, 500, 74), 4)
    side = painted_boards(56, 128, (300, 500, 440, 192), np.median(cell(1540, 310, 56, 110).reshape(-1, 3), 0), bare_share=0.06, turn=1)
    put(side, (1540, 304, 56, 128), 4)
    put(white_paint(), charts.PAINTWOOD, 8)
    put(enamel(), charts.METAL, 8)
    put(hessian(232, cell(*charts.BURLAP).mean((0, 1))), charts.BURLAP, 8)

    put(door(), (1029, 518, 126, 244), 5)
    put(shutters(cell(1285, 517, 246, 246)), (1285, 517, 246, 246), 5)
    shade = sunlit.vine_shade(kit)
    put(resized(ground, 246, 246) * shade, sunlit.RECEIVER + (246,), 5)
    put(cloth(246, cell(1285, 773, 246, 246).mean((0, 1)), 3, weave=0.8), (1285, 773, 246, 246), 5)
    put(cloth(250, cell(1283, 1027, 250, 250).mean((0, 1)), 8, weave=0.8, stitches=(0.25, 0.75)), (1283, 1027, 250, 250), 3)
    put(crag(250, 250, cell(771, 1027, 250, 250)), (771, 1027, 250, 250), 3)
    put(terracotta(250, 250, np.median(cell(1027, 1027, 250, 180).reshape(-1, 3), 0)), (1027, 1027, 250, 250), 3)
    put(cast_iron(), IRON, 3)
    put(solar(116, 91, np.median(cell(140, 1190, 104, 78).reshape(-1, 3), 0)), (134, 1183, 116, 91), 3)
    return Image.fromarray(np.clip(np.rint(sheet), 0, 255).astype("u1"))


def main():
    global PLATES
    source, kit, PLATES, output = (Path(arg) for arg in sys.argv[1:5])
    packed = build(source, kit)
    output.mkdir(parents=True, exist_ok=True)
    packed.save(output / "islands_harbour.jpg", quality=93, subsampling=0, optimize=True)
    harbour.etc_mips(output / "islands_harbour.etc", packed)


if __name__ == "__main__":
    main()
