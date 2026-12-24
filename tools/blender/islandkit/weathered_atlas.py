"""Weathered charts for the island harbour atlas. Every chart keeps its place in the sheet."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harbour

SOURCES = HERE / "weathered"
WALL = (512, 0, 512)
DADO = (0, 512, 512)
LIME = (512, 512, 512)
CRATE_SIDE = (1544, 8, 248, 128)
CRATE_LID = (1544, 152, 248, 140)
BURLAP = (1808, 8, 232, 232)
METAL = (1808, 256, 232, 160)
PAINTWOOD = (1608, 308, 184, 112)
ROPE = (134, 1131, 116, 40)
CELLS = (134, 1183, 116, 91)
STRAW = (1704, 664, 144, 216)
LUMA = np.array([0.3, 0.59, 0.11])


def photo(name):
    return np.asarray(Image.open(SOURCES / f"{name}.jpg").convert("RGB"), float)


def resized(data, width, height):
    image = Image.fromarray(np.clip(data, 0, 255).astype("u1"))
    return np.asarray(image.resize((width, height), Image.Resampling.LANCZOS), float)


def blur(field, radius):
    field = np.asarray(field, float)
    h, w = field.shape
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    falloff = np.exp(-2 * (np.pi * radius) ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(field) * falloff, s=(h, w))


def noise(rng, height, width, scales):
    total = np.zeros((height, width))
    for scale, gain in scales:
        field = blur(rng.normal(0, 1, (height, width)), scale)
        total += gain * field / field.std()
    return total


def luma(rgb):
    return rgb @ LUMA


def evened(value, radius):
    return value - blur(value, radius)


def toned(rgb, mean, contrast, chroma):
    grey = luma(rgb)
    detail = (grey - grey.mean()) / grey.std()
    tint = (rgb - grey[..., None]) * chroma
    return np.asarray(mean, float) + detail[..., None] * contrast + tint - tint.mean((0, 1))


def step(field, low, high):
    t = np.clip((field - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def fissures(rng, size, count, reach, *, top=0.0, bottom=1.0):
    big = Image.new("L", (size * 2, size * 2))
    draw = ImageDraw.Draw(big)

    def walk(x, y, heading, length, width):
        points = [(x, y)]
        home = heading
        for _ in range(int(length / 7)):
            heading += rng.normal(0, 0.42) + 0.16 * (home - heading)
            x += 7 * np.cos(heading)
            y += 7 * np.sin(heading)
            points.append((x, y))
            if width > 1 and rng.random() < 0.055:
                walk(x, y, heading + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2), length * 0.35, 1)
        draw.line(points, fill=int(rng.uniform(150, 255)), width=width)

    for _ in range(count):
        walk(
            rng.uniform(0.05, 0.95) * size * 2,
            rng.uniform(top, bottom) * size * 2,
            rng.uniform(0, 2 * np.pi),
            rng.uniform(0.5, 1) * reach * 2,
            int(rng.integers(1, 3)),
        )
    return np.asarray(big.resize((size, size), Image.Resampling.LANCZOS), float) / 255


def plaster(base, seed, *, damp, runs, cracks, relief=1.0):
    rng = np.random.default_rng(seed)
    size = 512
    source = base[8:380, 8:504]
    body = harbour.synthesize(source, size, 148, 46, seed)
    grey = luma(body)
    fine = evened(grey, 26)
    stucco = luma(photo("stucco"))
    stucco = evened(stucco, 3.5)
    stucco = 4 * np.tanh(stucco / 6)
    fine = 13 * np.tanh(blur(fine, 0.6) / 15)
    trowel = noise(rng, size, size, [(26, 1.0), (11, 0.6), (5, 0.16)])
    sweep = np.roll(trowel, (3, 4), (0, 1)) - np.roll(trowel, (-3, -4), (0, 1))
    value = 226 + relief * (1.0 * fine + 1.5 * stucco + 4.6 * sweep / sweep.std())
    value += 2.6 * noise(rng, size, size, [(56, 1.0), (24, 0.6)])
    value = 226 + (value - value.mean()) - 0.75 * blur(value - value.mean(), 36)
    lines = fissures(rng, size, cracks, 90, top=0.05, bottom=0.8)
    value -= 50 * lines
    value += 15 * np.roll(lines, (1, 1), (0, 1)) * (1 - lines)
    rgb = value[..., None] * [1.0, 0.996, 0.982]
    y = np.mgrid[:size, :size][0] / size
    ragged = noise(rng, size, size, [(34, 1.0), (13, 0.6), (4, 0.28)])
    if damp:
        rise = y + 0.034 * ragged
        wet = step(rise, 0.74, 0.97)
        rgb *= 1 - wet[..., None] * [0.23, 0.215, 0.215]
        tide = np.exp(-(((rise - 0.79) / 0.013) ** 2)) * step(noise(rng, size, size, [(28, 1.0)]), -0.6, 0.9)
        rgb *= 1 - tide[..., None] * [0.055, 0.065, 0.09]
        salt = np.exp(-(((rise - 0.752) / 0.016) ** 2))
        rgb += salt[..., None] * 9
        flake = noise(rng, size, size, [(26, 1.0), (8, 0.5), (2.2, 0.26)])
        chips = step(flake + 1.6 * step(rise, 0.80, 1.0), 1.95, 2.12) * step(rise, 0.76, 0.80)
        chips = np.clip(blur(chips, 0.7), 0, 1)
        rim = np.clip(np.roll(chips, (1, 1), (0, 1)) - chips, 0, 1)
        render = (158 + 1.6 * stucco + 0.8 * fine)[..., None] * [1.0, 0.975, 0.93]
        rgb = rgb * (1 - chips[..., None]) + render * chips[..., None]
        rgb *= 1 - 0.36 * rim[..., None]
        splash = step(y + 0.02 * ragged, 0.955, 1.0)
        rgb *= 1 - splash[..., None] * [0.20, 0.22, 0.27]
    if runs:
        column = blur(np.repeat(rng.normal(0, 1, (1, size)), size, 0), 1.6)
        column = column / column.std()
        reach = 0.10 + 0.20 * np.abs(blur(np.repeat(rng.normal(0, 1, (1, size)), size, 0), 9))
        reach = reach / reach.mean() * 0.15
        streak = np.clip(column - 0.35, 0, 2.2) * np.exp(-((y / reach) ** 1.4))
        streak *= 0.65 + 0.35 * step(ragged, -1, 1)
        rgb *= 1 - streak[..., None] * [0.105, 0.105, 0.115]
    return np.clip(rgb, 0, 250)


def limewash_band(wall, seed):
    rng = np.random.default_rng(seed)
    out = wall.copy()
    y, x = np.mgrid[:512, :512]
    edge = 453 + 0.8 * noise(rng, 1, 512, [(22, 1.0), (3, 0.7)])[0]
    band = np.clip((y - edge[None]) / 1.3 + 0.5, 0, 1)
    grey = luma(wall)
    worn = noise(rng, 512, 512, [(9, 1.0), (3, 0.9), (1.2, 0.6)]) + 0.9 * step(y, 470, 512)
    keep = 1 - 0.8 * step(worn, 2.1, 2.9)
    paint = np.array([72, 112, 134]) * (0.42 + 0.58 * grey / np.median(grey))[..., None]
    paint *= 1 + 0.045 * noise(rng, 512, 512, [(14, 1.0)])[..., None]
    lifted = np.clip(np.roll(keep, (1, 1), (0, 1)) - keep, 0, 1)
    mask = (band * keep)[..., None]
    return (out * (1 - mask) + paint * mask) * (1 - 0.2 * (lifted * band)[..., None])


def shelter(index, count, width):
    ramp = np.ones((width, 1, 1))
    if index == 0:
        ramp[: width // 2] = 0.3
    if index == count - 1:
        ramp[width // 2 :] = 0.3
    return ramp


def boards(width, height, first, count, *, along, seed, mean, contrast=15, chroma=0.55, gap=2.2):
    rng = np.random.default_rng(seed)
    source = photo("planks")
    pitch = 768 / 13.0
    out = np.zeros((height, width, 3))
    across = height if along == "x" else width
    length = width if along == "x" else height
    cuts = np.linspace(0, across, count + 1).round().astype(int)
    canvas = np.zeros((across, length, 3))
    for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        row = int(((first + i * 5) % 12) * pitch + 32)
        start = int(rng.integers(0, 768 - 380))
        strip = source[row + 7 : row + 53, start : start + 380]
        if rng.random() < 0.5:
            strip = strip[:, ::-1]
        strip = toned(resized(strip, length, b - a), mean, contrast, chroma)
        strip *= rng.uniform(0.88, 1.10)
        d = np.minimum(np.arange(b - a), np.arange(b - a)[::-1])[:, None]
        strip *= 1 - 0.78 * np.exp(-((d / gap) ** 1.5))[..., None] * shelter(i, count, b - a)
        top = np.arange(b - a)[:, None]
        strip *= 1 + 0.16 * np.exp(-(((top - gap * 1.7) / 1.3) ** 2))[..., None]
        canvas[a:b] = strip
    out = canvas if along == "x" else canvas.transpose(1, 0, 2)
    return out


def nails(image, points, radius=1.5):
    y, x = np.mgrid[: image.shape[0], : image.shape[1]]
    for px, py in points:
        d = np.hypot(x - px, y - py)
        stain = np.exp(-((d / (radius * 2.6)) ** 2)) + 0.5 * np.exp(-(((x - px) / radius) ** 2)) * np.exp(
            -np.clip(y - py, 0, None) / 7
        ) * (y > py)
        image *= 1 - np.clip(0.36 * stain, 0, 0.6)[..., None] * [0.75, 1.0, 1.15]
        head = np.clip(radius + 0.5 - d, 0, 1)[..., None]
        image[:] = image * (1 - head) + np.array([78, 72, 68]) * head
        glint = np.exp(-(((x - px + 0.5) ** 2 + (y - py + 0.6) ** 2) / 0.6))
        image += 70 * glint[..., None]
    return image


def crate_side():
    _, _, w, h = CRATE_SIDE
    out = boards(w, h, 1, 3, along="x", seed=41, mean=(188, 158, 118), gap=3.4)
    batten = boards(24, h, 4, 1, along="y", seed=9, mean=(196, 166, 126), gap=1.6)
    points = []
    for x0 in (3, w - 27):
        out[:, max(0, x0 - 5) : x0] *= 0.72
        out[:, x0 + 24 : x0 + 30] *= np.linspace(0.45, 0.95, min(6, w - x0 - 24))[None, :, None]
        out[2 : h - 2, x0 : x0 + 24] = batten[2 : h - 2]
        for band in range(3):
            points += [(x0 + 8, (band + 0.33) * h / 3), (x0 + 16, (band + 0.67) * h / 3)]
    return nails(out, points)


def crate_lid():
    _, _, w, h = CRATE_LID
    out = boards(w, h, 6, 5, along="x", seed=77, mean=(194, 165, 125), gap=2.8)
    points = [(x, (i + t) * h / 5) for x in (12, w - 13) for i in range(5) for t in (0.3, 0.7)]
    return nails(out, points)


def burlap(size, mean=(186, 156, 114)):
    rng = np.random.default_rng(12)
    cloth = toned(resized(photo("burlap")[:330, :330], size, size), mean, 13, 0.7)
    folds = noise(rng, size, size, [(20, 1.0), (8, 0.35)])
    cloth *= 1 + 0.03 * folds[..., None]
    dust = step(np.mgrid[:size, :size][0] / size + 0.05 * folds, 0.72, 1.02)
    cloth *= 1 - dust[..., None] * [0.20, 0.24, 0.30]
    return cloth


def linen(size, mean, seed, *, contrast, stitches=()):
    rng = np.random.default_rng(seed)
    cloth = toned(resized(photo("linen")[:300, :300], size, size), mean, contrast, 0)
    y, x = np.mgrid[:size, :size]
    slack = noise(rng, size, size, [(30, 1.0), (13, 0.45)])
    slope = np.roll(slack, (2, 3), (0, 1)) - np.roll(slack, (-2, -3), (0, 1))
    cloth *= 1 + (0.055 * slope / slope.std() + 0.034 * slack)[..., None]
    stain = step(noise(rng, size, size, [(36, 1.0), (7, 0.4)]), 0.7, 2.2)
    cloth *= 1 - stain[..., None] * [0.07, 0.09, 0.13]
    for row in stitches:
        d = y - row * size
        cloth *= 1 - 0.20 * np.exp(-(((d + 4) / 1.2) ** 2))[..., None]
        cloth *= 1 + 0.08 * np.exp(-((d / 3.0) ** 2))[..., None]
        thread = np.exp(-(((d - 3) / 0.9) ** 2)) * (x % 7 < 4)
        cloth *= 1 - 0.22 * thread[..., None]
    return cloth


def terracotta(size):
    rng = np.random.default_rng(31)
    clay = toned(photo("clay")[:300, :300], (178, 112, 80), 9, 0.45)
    clay = resized(clay, size, size)
    y = np.mgrid[:size, :size][0]
    rings = blur(np.repeat(rng.normal(0, 1, (size, 1)), size, 1), 1.5)
    rings = rings / rings.std() + 0.6 * np.sin(y * 0.42 + 0.3 * noise(rng, size, size, [(40, 1.0)]))
    clay *= 1 + 0.030 * rings[..., None]
    bloom = step(noise(rng, size, size, [(20, 1.0), (6, 0.6), (2, 0.3)]), 0.55, 2.2)
    clay = clay * (1 - 0.42 * bloom[..., None]) + np.array([214, 196, 176]) * 0.42 * bloom[..., None]
    soil = step(y / size + 0.03 * noise(rng, size, size, [(12, 1.0), (4, 0.5)]), 0.78, 1.0)
    clay *= 1 - soil[..., None] * [0.30, 0.30, 0.28]
    pits = step(-noise(rng, size, size, [(1.1, 1.0)]), 2.1, 2.9)
    return clay * (1 - 0.35 * pits[..., None])


def worn_metal():
    _, _, w, h = METAL
    rng = np.random.default_rng(57)
    y, x = np.mgrid[:h, :w]
    value = 214 + 4 * noise(rng, h, w, [(18, 1.0), (3, 0.5)])
    out = value[..., None] * [1.0, 1.0, 1.0]
    spots = noise(rng, h, w, [(4.5, 1.0), (1.8, 0.9), (0.9, 0.7)])
    rust = step(spots + 0.9 * step(np.abs(y / h - 0.5), 0.36, 0.5), 3.1, 4.0)
    run = rust.copy()
    for shift in range(1, 26):
        run = np.maximum(run, np.roll(rust, shift, 0) * (1 - shift / 26) * 0.55)
    run = blur(run, 0.8)
    out *= 1 - run[..., None] * [0.22, 0.42, 0.56]
    core = rust[..., None]
    out = out * (1 - core) + np.array([126, 82, 56]) * (1 + 0.1 * spots[..., None]) * core
    return out


def painted_wood():
    _, _, w, h = PAINTWOOD
    grain = luma(resized(photo("peeling")[60:360, :460], w, h))
    detail = evened(grain, 14)
    bare = 0.8 * step(detail, 24, 46)
    value = 212 + 0.75 * np.minimum(detail, 8)
    out = value[..., None] * [1.0, 1.0, 1.0]
    timber = (196 + 0.5 * detail)[..., None] * [1.0, 0.90, 0.76]
    edge = np.clip(np.roll(bare, (1, 0), (0, 1)) - bare, 0, 1)
    out = out * (1 - bare[..., None]) + timber * bare[..., None]
    return out * (1 - 0.35 * edge[..., None])


def panel_door(old):
    h, w = old.shape[:2]
    grey = luma(old)
    grain = np.rot90(luma(photo("peeling")[40:300, :500]))
    grain = resized(np.repeat(grain[..., None], 3, 2), w, h)[..., 0]
    detail = evened(grain, 9)
    y, x = np.mgrid[:h, :w]
    relief = blur(grey, 1.0)
    moulding = 200 + 1.18 * (relief - np.median(relief))
    fine = np.clip(detail, -18, 10)
    value = moulding + 0.75 * fine
    kick = step(y / h, 0.72, 1.0)
    edges = np.exp(-np.minimum(x, w - 1 - x) / 5.0)
    chance = detail + 13 * kick + 8 * edges + 0.10 * np.clip(relief - np.median(relief), -40, 40)
    bare = step(chance, 38, 54) * (grey > 110)
    out = value[..., None] * [1.0, 1.0, 1.0]
    out = out * (1 - bare[..., None]) + (222 + 0.4 * detail)[..., None] * [1.0, 0.96, 0.89] * bare[..., None]
    lifted = np.clip(np.roll(bare, (1, 1), (0, 1)) - bare, 0, 1)
    out *= 1 - 0.4 * lifted[..., None]
    out *= 1 - 0.16 * step(y / h, 0.86, 1.0)[..., None]
    iron = grey < 82
    out[iron] = old[iron]
    return out


def drum(base):
    wall = plaster(base, 905, damp=False, runs=False, cracks=7, relief=1.35)
    small = resized(wall, 256, 256)
    rng = np.random.default_rng(16)
    y = np.mgrid[:256, :256][0] / 256
    ragged = noise(rng, 256, 256, [(20, 1.0), (7, 0.6), (2, 0.3)])
    stones = resized(photo("rubble")[90:270, :560], 256, 128)
    stones = toned(stones, (150, 142, 128), 26, 0.35)
    layer = np.zeros((256, 256, 3))
    layer[128:] = stones
    foot = step(y + 0.028 * ragged, 0.885, 0.905)[..., None]
    lip = np.exp(-(((y + 0.028 * ragged - 0.881) / 0.010) ** 2))[..., None]
    small *= 1 - step(y + 0.03 * ragged, 0.66, 0.9)[..., None] * [0.13, 0.13, 0.145]
    return (small * (1 - foot) + layer * foot) * (1 - 0.18 * lip)


def leaf_stamp(old):
    blade = resized(old[1036:1266, 10:118], 54, 115)
    y, x = np.mgrid[:115, :54]
    t = (y + 0.5) / 115
    half = 0.5 * np.sin(np.pi * np.clip(t, 0, 1) ** 0.78) ** 0.8
    mask = np.clip((half - np.abs((x + 0.5) / 54 - 0.5)) * 27, 0, 1)
    light = 1 + 0.16 * np.sign(x - 27) * np.clip(np.abs(x - 27) / 8, 0, 1)
    return blade * light[..., None], mask


def leaf_cluster(old):
    rng = np.random.default_rng(64)
    colour, mask = leaf_stamp(old)
    stamp = np.concatenate((np.clip(colour, 0, 255), mask[..., None] * 255), 2).astype("u1")
    stamp = Image.fromarray(stamp, "RGBA")
    side = 460
    canvas = Image.new("RGB", (side, side), (54, 78, 36))
    total = 330
    for i in range(total):
        depth = i / total
        size = rng.uniform(0.62, 1.0)
        turned = stamp.resize((int(54 * size), int(115 * size)), Image.Resampling.LANCZOS)
        turned = turned.rotate(rng.uniform(0, 360), Image.Resampling.BICUBIC, expand=True)
        at = (int(rng.uniform(-50, side - 10)), int(rng.uniform(-50, side - 10)))
        alpha = turned.getchannel("A")
        shadow = alpha.point(lambda a: int(a * 0.34))
        canvas.paste((14, 24, 10), (at[0] + 5, at[1] + 7), shadow)
        gain = (0.74 + 0.48 * depth) * rng.uniform(0.86, 1.12)
        warm = rng.uniform(0.92, 1.16)
        rgb = np.asarray(turned.convert("RGB"), float) * [gain * warm, gain, gain * 0.92]
        canvas.paste(Image.fromarray(np.clip(rgb, 0, 255).astype("u1")), at, alpha)
    return np.asarray(canvas, float)


def paste(sheet, data, x, y, w, h, gutter):
    if data.shape[:2] != (h, w):
        data = resized(data, w, h)
    data = np.pad(data, ((gutter, gutter), (gutter, gutter), (0, 0)), mode="edge")
    x0, y0 = max(0, x - gutter), max(0, y - gutter)
    x1, y1 = min(sheet.shape[1], x + w + gutter), min(sheet.shape[0], y + h + gutter)
    sheet[y0:y1, x0:x1] = data[y0 - y + gutter : y1 - y + gutter, x0 - x + gutter : x1 - x + gutter]


def twisted_rope():
    x, y, w, h = ROPE
    big = 4
    v, u = np.mgrid[: h * big, : w * big] / big + 0.5 / big
    rng = np.random.default_rng(23)
    across = v / h * 2 - 1
    round_u = u + 9 * np.arcsin(np.clip(across, -1, 1)) / np.pi * 2
    lay = (round_u / 14.5) % 1
    strand = np.sin(np.pi * lay) ** 0.55
    fibre = 0.07 * np.sin(2 * np.pi * (u - 1.1 * v) / 2.9) + noise(rng, h * big, w * big, ((2.2, 0.03), (12, 0.03)))
    value = (0.42 + 0.60 * strand + fibre) * (0.62 + 0.38 * np.sqrt(np.clip(1 - across**2, 0, 1)))
    rgb = value[..., None] * np.array([222, 203, 168])
    return resized(rgb, w, h)


def solar_cells():
    x, y, w, h = CELLS
    v, u = np.mgrid[:h, :w] + 0.5
    rng = np.random.default_rng(12)
    column, row = u / (w / 6), v / (h / 5)
    tone = rng.uniform(0.86, 1.12, (5, 6))[row.astype(int).clip(0, 4), column.astype(int).clip(0, 5)]
    edge = np.minimum(np.abs(column - np.rint(column)) * w / 6, np.abs(row - np.rint(row)) * h / 5)
    rgb = np.array([36.0, 62, 104]) * tone[..., None] * (1.35 - 0.6 * v / h)[..., None]
    rgb += (26 * np.exp(-(((u - 0.55 * v) / w - 0.22) / 0.11) ** 2))[..., None] * np.array([0.8, 1.0, 1.2])
    finger = ((u / 3.2) % 1 < 0.3) * 10.0
    rgb += finger[..., None]
    line = np.clip(1.5 - edge, 0, 1)[..., None]
    rgb = rgb * (1 - line) + np.array([158.0, 170, 180]) * line
    grime = np.clip(noise(rng, h, w, ((9, 0.10), (3, 0.05))) + 0.35 * step(v / h, 0.78, 1.0), 0, 0.5)[..., None]
    return rgb * (1 - grime) + np.array([172.0, 160, 138]) * grime


def loose_straw():
    x, y, w, h = STRAW
    big = 3
    rng = np.random.default_rng(39)
    page = Image.new("RGB", (w * big, h * big), (92, 72, 38))
    draw = ImageDraw.Draw(page)
    pitch = w * big // 2
    for k in range(2600):
        depth = k / 2600
        px, py = rng.uniform(0, pitch), rng.uniform(-20, h * big + 20)
        length = rng.uniform(26, 92)
        lean = rng.normal(0, 0.30)
        tone = (0.50 + 0.52 * depth) * rng.uniform(0.80, 1.14)
        colour = tuple(int(c) for c in np.clip(np.array([236, 204, 134]) * tone * [1, rng.uniform(0.94, 1.02), rng.uniform(0.82, 1.08)], 0, 255))
        tip = px + np.sin(lean) * length, py + np.cos(lean) * length
        wide = int(rng.integers(2, 5))
        for shift in (-pitch, 0, pitch, 2 * pitch):
            draw.line((px + shift + 1.5, py + 1.5, tip[0] + shift + 1.5, tip[1] + 1.5), tuple(int(c * 0.55) for c in colour), wide)
            draw.line((px + shift, py, tip[0] + shift, tip[1]), colour, wide)
    return resized(np.asarray(page, float), w, h)


def build(source, receiver=None):
    old = np.asarray(Image.open(source).convert("RGB"), float)
    sheet = old.copy()
    base = old[0:512, 512:1024]
    ground = plaster(base, 611, damp=True, runs=False, cracks=5)
    upper = plaster(base, 207, damp=False, runs=True, cracks=4)
    band = limewash_band(plaster(base, 433, damp=True, runs=False, cracks=5), 88)
    for data, (x, y, side) in ((ground, WALL), (upper, LIME), (band, DADO)):
        paste(sheet, data, x + 6, y + 6, side - 12, side - 12, 6)
    shade = np.ones((246, 246, 1)) if receiver is None else receiver
    paste(sheet, resized(ground, 246, 246) * shade, 1029, 773, 246, 246, 5)
    paste(sheet, panel_door(old[518:762, 1029:1155]), 1029, 518, 126, 244, 5)
    paste(sheet, linen(246, (216, 205, 180), 3, contrast=8), 1285, 773, 246, 246, 5)
    paste(sheet, linen(250, (206, 192, 165), 8, contrast=8, stitches=(0.25, 0.75)), 1283, 1027, 250, 250, 3)
    paste(sheet, terracotta(250), 1027, 1027, 250, 250, 3)
    paste(sheet, drum(base), 1539, 1027, 250, 250, 3)
    lane = boards(250, 250, 2, 8, along="y", seed=5, mean=(190, 160, 122), gap=1.5)
    lane = nails(lane, [((i + 0.5) * 250 / 8, row) for i in range(8) for row in (12, 238)], 1.2)
    paste(sheet, lane, 1795, 1027, 250, 250, 3)
    for data, box in (
        (crate_side(), CRATE_SIDE),
        (crate_lid(), CRATE_LID),
        (burlap(232), BURLAP),
        (worn_metal(), METAL),
        (painted_wood(), PAINTWOOD),
    ):
        paste(sheet, data, *box, 8)
    paste(sheet, leaf_cluster(old), 6, 1030, 116, 242, 6)
    sheet[1024:1280, 126:256] = [150.0, 145, 135]
    sheet[658:889, 1696:1857] = [190.0, 165, 115]
    for data, box in ((twisted_rope(), ROPE), (solar_cells(), CELLS)):
        paste(sheet, data, *box, 5)
    paste(sheet, loose_straw(), *STRAW, 6)
    sheet[1024:1280, 122:128] = sheet[1024:1280, 121:122]
    return Image.fromarray(np.clip(np.rint(sheet), 0, 255).astype("u1"))


if __name__ == "__main__":
    build(sys.argv[1]).save(sys.argv[2], quality=93, subsampling=0)
