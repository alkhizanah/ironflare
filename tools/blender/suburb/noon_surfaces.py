import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/matlib"))

sys.path.insert(0, str(ROOT / "tools"))

import layers
from etcgen import encode_chain
from ground import road_chain
from layers import N, U, V, blur, chips, cloud, photo, resize, shape, smooth, soft, tile, unit

COLUMNS, COURSES = 4, 5


def emboss(height):
    return unit(np.roll(height, (1, 1), (0, 1)) - np.roll(height, (-1, -1), (0, 1)))


def trowelled(seed, metres):
    across, down = round(metres / 0.042), round(metres / 0.026)
    drift = ((smooth(seed, 9) - 0.5) * 22).astype(int)
    rows, cols = np.mgrid[0:N, 0:N]
    strokes = smooth(seed + 1, across, down) + 0.6 * smooth(seed + 2, across * 2 - 1, down * 2 - 3)
    strokes = strokes[(rows + drift) % N, (cols + drift.T) % N]
    ridges = np.clip(unit(blur(strokes, 0.6)), -0.7, 1.6)
    fill = 0.45 + 0.55 * soft(0.3, 0.62, cloud(seed + 5, 5, 3))

    return np.clip(emboss(ridges) * fill, -2.6, 2.6)


def rain(seed, columns, reach):
    column = soft(0.62, 0.95, smooth(seed, columns, 1)) + 0.6 * soft(0.7, 0.95, smooth(seed + 3, columns * 3, 1))
    length = 0.12 + reach * smooth(seed + 1, columns // 3, 1)

    return column * (1 - soft(length * 0.25, length, V)) * (0.7 + 0.6 * smooth(seed + 2, columns * 2, 5))


def grit():
    return unit(tile(photo("white_stucco", 2, 0.02, 0.8), 1) + 0.6 * tile(photo("painted_plaster_wall", 2, 0.02), 1))


def storey():
    x = trowelled(701, 2.9) * 0.012 + np.clip(grit(), -2.4, 2.2) * 0.043
    x += (cloud(711, 3, 4) - 0.5) * 0.1
    x -= rain(721, 26, 0.5) * 0.06 + 0.03 * np.exp(-V / 0.02)
    foot = 1 - V + (cloud(731, 7, 3) - 0.5) * 0.14
    x -= 0.045 * (1 - soft(0.0, 0.16, foot))

    return x + 0.5 - np.median(x)


def panel(old):
    seams = np.minimum(old - blur(old, 9), 0) * (old < 0.44)
    x = trowelled(741, 2.4) * 0.012 + np.clip(grit(), -2.4, 2.2) * 0.041 + (cloud(751, 3, 4) - 0.5) * 0.09

    return x + seams * 0.9 + 0.5 - np.median(x) - rain(761, 24, 0.35) * 0.045


def upper(old):
    split = 148
    wall = np.array(Image.fromarray(np.uint8(old * 255)).crop((0, split, N, N)))
    grown = Image.fromarray(wall)

    grown = grown.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(4))
    low = np.asarray(grown, np.float32) / 255
    low = np.median(low) + (low - np.median(low)) * 0.62
    face = trowelled(771, 4.3) * 0.016 + np.clip(grit(), -2.2, 2) * 0.026 + (cloud(781, 4, 4) - 0.5) * 0.09
    face -= np.roll(rain(791, 34, 0.3), split, 0) * 0.055
    out = old.copy()
    out[split:] = low - np.median(low) + 0.5 + face[split:]

    return slats(out)


def slats(old):
    rows = np.arange(N)
    turn = (rows + 7) % 18 / 18
    face = 0.66 - 0.2 * turn - 0.4 * np.exp(-(((turn - 0.93) / 0.07) ** 2)) + 0.1 * np.exp(-(((turn - 0.1) / 0.07) ** 2))
    blind = (old > 0.4) & (rows[:, None] > 15) & (rows[:, None] < 138)
    out = old.copy()
    out[blind] = (np.repeat(face[:, None], N, 1) + (old - 0.5) * 0.35)[blind]

    return out


def cedar():
    source = np.log(layers.read("weathered_plank_siding", "diff") + 0.02)
    light = source - blur(source, 260)
    x = np.asarray(resize(light, N, N), np.float64)
    sharp = unit(x - blur(x, 7))
    broad = unit(x)
    grain = tile(photo("dark_wood", 2, 0.05), 1)
    joints = soft(1.4, 3.0, -broad)

    return shape(broad * 0.8 + sharp * 0.55 + unit(grain) * 0.42 - joints * 0.9, 0.5, 0.1, 4.4, 2.8)


def kawara():
    column = (U * COLUMNS + 0.5) % 1 - 0.5
    rib = 0.18
    at = np.abs(column)
    bay = np.clip((at - rib) / (0.5 - rib), 0, 1)
    sag = V * COURSES - 0.13 * bay * (2 - bay) * (at > rib)
    course, fy = np.floor(sag), sag % 1
    pick = np.random.default_rng(801).random((COURSES + 1, COLUMNS * 2 + 1))
    tone = pick[(course % COURSES).astype(int), np.floor(U * COLUMNS).astype(int)] - 0.5
    cap = pick[(course % COURSES).astype(int), (np.floor(U * COLUMNS + 0.5) % COLUMNS + COLUMNS).astype(int)] - 0.5
    turn = column / rib
    round_face = 0.36 + 0.5 * np.exp(-(((turn + 0.32) / 0.3) ** 2)) - 0.34 * soft(0.45, 1.0, turn) - 0.2 * soft(0.72, 1.0, -turn)
    collar = np.exp(-(((fy - 0.9) / 0.035) ** 2))
    round_face += 0.1 * collar - 0.36 * np.exp(-(((fy - 0.985) / 0.03) ** 2)) - 0.2 * (1 - soft(0, 0.09, fy)) + cap * 0.12
    pan = 0.33 + 0.16 * np.sin(np.clip((column % 1 - rib) / (1 - 2 * rib), 0, 1) * np.pi) + tone * 0.14
    pan += 0.15 * np.exp(-((((column % 1) - 0.62) / 0.07) ** 2)) * soft(0.1, 0.6, fy)
    pan -= 0.2 * (1 - soft(0.0, 0.1, column % 1 - rib)) + 0.08 * (1 - soft(0.0, 0.08, 1 - rib - column % 1))
    pan += 0.2 * np.exp(-(((fy - 0.92) / 0.03) ** 2)) - 0.32 * np.exp(-(((fy - 0.99) / 0.03) ** 2)) - 0.24 * (1 - soft(0, 0.17, fy))
    x = np.where(at < rib, round_face, pan)
    clay = np.clip(unit(tile(photo("rock_08", 1.5, 0.04), 1)), -2, 2)
    x = x + clay * 0.028 + (cloud(811, 4, 3) - 0.5) * 0.12

    return np.clip(x + 0.44 - x.mean(), 0.02, 0.98)


def pane(old):
    glass = soft(0.2, 0.3, old)
    fall = V + (U - 0.5) * 0.1
    sky = 0.52 - 0.24 * soft(0.0, 0.75, fall)
    puffs = soft(0.5, 0.64, cloud(821, 9, 6)) * (1 - soft(0.3, 0.62, V))
    roofs = np.random.default_rng(823).random(7)[np.floor(U * 7).astype(int)]
    skyline = 0.7 + (roofs - 0.5) * 0.14 + (smooth(825, 44, 1) - 0.5) * 0.02
    near = soft(skyline - 0.01, skyline + 0.012, V)
    leaves = (cloud(827, 22, 3) - 0.5) * 0.24
    band = np.exp(-(((U * 1.0 + V * 0.55) % 0.5 - 0.2) / 0.05) ** 2) * 0.06
    view = (sky + puffs * 0.2 + band) * (1 - near) + (0.17 + leaves * 0.6) * near
    frame_shadow = 1 - 0.35 * np.exp(-V / 0.05)

    return old * (1 - glass) + np.clip(view * frame_shadow, 0.08, 0.95) * glass


S = 4
ROOF, WIDE, HIGH = 102, 256, 205


def wrapped(seed, cells, octaves, shape=(N, N)):
    rng = np.random.default_rng(seed)
    out, amp, total = np.zeros(shape), 1.0, 0.0

    for k in range(octaves):
        n = cells * 2 ** k
        grid = rng.random((n, n))
        grid = np.pad(grid, ((0, 1), (0, 1)), mode="wrap")
        small = Image.fromarray(np.float32(grid))
        out += amp * np.asarray(small.resize((shape[1], shape[0]), Image.Resampling.BICUBIC, box=(0, 0, n, n)))
        total += amp
        amp *= 0.5

    return out / total


def leaf(draw, x, y, angle, length, width, tone, vein):
    c, s = math.cos(angle), math.sin(angle)
    at = lambda a, b: (S * (x + c * a - s * b), S * (y + s * a + c * b))
    profile = [(0, 0), (0.18, 0.62), (0.4, 1), (0.66, 0.78), (0.86, 0.36), (1, 0)]
    edge = [at(length * a, width * b) for a, b in profile] + [at(length * a, -width * b) for a, b in reversed(profile[1:-1])]
    draw.polygon(edge, fill=tone)
    draw.line([at(0, 0), at(length * 0.94, 0)], fill=vein, width=max(2, round(S * 0.8)))


def stem(draw, rng, x, y, height, lean, size, tone, vein):
    count = max(4, int(height / (size * 0.42)))

    for k in range(count + 1):
        t = k / count
        px, py = x + lean * t * t, y - height * t
        draw.line([(S * px, S * py), (S * (x + lean * min(1, t + 1 / count) ** 2), S * (y - height * min(1, t + 1 / count)))], fill=tone, width=round(S * 1.6))
        side = 1 if k % 2 else -1
        reach = size * (1.1 - 0.5 * t) * rng.uniform(0.8, 1.15)

        for hand in ((side,) if k < count else (-1, 0, 1)):
            leaf(draw, px, py, -math.pi / 2 + hand * rng.uniform(0.75, 1.25), reach, reach * rng.uniform(0.2, 0.28), int(tone + rng.integers(-5, 6)), vein)


def garden(seed, upper):
    rng = np.random.default_rng(seed)
    base = np.linspace(136, 126, HIGH)[:, None] * np.ones((1, WIDE)) if upper else np.linspace(127, 118, HIGH)[:, None] * np.ones((1, WIDE))
    picture = Image.fromarray(np.uint8(base)).resize((WIDE * S, HIGH * S))

    for depth, (tone, vein, blur, size) in enumerate(((119, 121, 3.4, 30), (108, 115, 1.5, 32), (95, 107, 0.55, 34))):
        draw = ImageDraw.Draw(picture)
        spots = np.linspace(20, WIDE - 20, 5 if depth < 2 else 3) + rng.uniform(-14, 14, 5 if depth < 2 else 3)

        if not upper and depth == 1:
            draw.rectangle([0, S * 168, S * WIDE, S * 174], fill=146)
            draw.rectangle([0, S * 174, S * WIDE, S * 180], fill=96)

        for x in spots:
            tall = rng.uniform(26, 84) if upper else rng.uniform(70, 150)
            foot = HIGH + 8 if upper else 160

            if not upper and depth == 2:
                draw.polygon([(S * (x - 15), S * 146), (S * (x + 15), S * 146), (S * (x + 11), S * 169), (S * (x - 11), S * 169)], fill=112)
                draw.rectangle([S * (x - 17), S * 142, S * (x + 17), S * 148], fill=126)
                foot = 144

            stem(draw, rng, x, foot, tall, rng.uniform(-22, 22), size, tone, vein)

        picture = picture.filter(ImageFilter.GaussianBlur(blur * S))

    return np.asarray(picture.resize((WIDE, HIGH), Image.Resampling.LANCZOS), np.float32) / 255


def cell(seed, upper):
    x = np.arange(WIDE)[None, :] + 0.5
    y = np.arange(HIGH)[:, None] + 0.5
    rng = np.random.default_rng(seed + 50)
    face = garden(seed, upper)
    rib = x % 8
    face = face + 0.022 * (np.abs(rib - 2.5) < 1.01) - 0.026 * (np.abs(rib - 5.5) < 1.01)
    sweep = (x * 0.8 + y * 0.55 + seed * 37) % 260
    face += 0.026 * (np.clip((sweep - 60) / 3, 0, 1) - np.clip((sweep - 104) / 3, 0, 1))
    face += 0.02 * (np.clip((sweep - 116) / 2, 0, 1) - np.clip((sweep - 126) / 2, 0, 1))
    face += (wrapped(seed + 9, 4, 3, face.shape) - 0.5) * 0.06
    drops = np.zeros(face.shape)

    for _ in range(150):
        i, j = int(rng.integers(8, HIGH - 9)), int(rng.integers(8, WIDE - 9))
        drops[i, j : j + 2] += 0.06
        drops[i + 1, j : j + 2] -= 0.05

    face += drops
    edge = np.minimum(np.minimum(x, WIDE - x) * np.ones(face.shape), np.minimum(y, HIGH - y) * np.ones(face.shape))
    face = np.where(edge < 3, 0.35, face)
    face = np.where((edge >= 3) & (edge < 5), 0.60, face)
    face -= 0.05 * np.exp(-np.maximum(edge - 5, 0) / 5) * (edge >= 5)

    return face


def glasshouse():
    u = (np.arange(N)[None, :] + 0.5) / N
    out = np.zeros((N, N))
    flutes = 0.5 + 0.5 * np.sin(u * 2 * np.pi * 128)
    streak = np.repeat(np.asarray(Image.fromarray(np.float32(np.random.default_rng(843).random((1, 60)))).resize((N, 1), Image.Resampling.BICUBIC)), ROOF, 0)
    out[:ROOF] = 0.5 + (wrapped(841, 5, 4)[:ROOF] - 0.5) * 0.15 + (streak - 0.5) * 0.08 + (flutes - 0.5) * 0.055

    for column in range(2):
        out[ROOF : ROOF + HIGH, column * WIDE : (column + 1) * WIDE] = cell(11 + column, True)
        out[ROOF + HIGH :, column * WIDE : (column + 1) * WIDE] = cell(21 + column, False)

    return np.clip(out, 0.08, 0.95)


def slabs(size):
    y, x = (np.mgrid[0:size, 0:size] + 0.5) / size
    rng = np.random.default_rng(831)
    row = np.floor(y * 2).astype(int)
    col = np.floor((x * 2 + row * 0.0) % 2).astype(int)
    tone = rng.uniform(-9, 9, (2, 2))[row, col]
    ex, ey = np.minimum(x * 2 % 1, 1 - x * 2 % 1) * 1.19, np.minimum(y * 2 % 1, 1 - y * 2 % 1) * 1.19
    edge = np.minimum(ex, ey) + (resize(smooth(833, 60), size, size) - 0.5) * 0.007
    face = tile(photo("concrete_wall_006", 2, 0.03), 1) + 0.7 * tile(photo("rough_concrete", 1.2, 0.03), 2)
    face = np.clip(unit(resize(face, size, size)), -2.6, 2.2)
    stain = resize(cloud(835, 4, 4), size, size) - 0.5
    joint = 1 - soft(0.004, 0.013, edge)
    lip = np.exp(-(((edge - 0.021) / 0.008) ** 2))
    pits = resize(soft(0.86, 0.95, smooth(837, 150)), size, size)

    return np.clip(130 + tone + face * 17 + stain * 62 + lip * 9 - joint * 92 - pits * 20, 0, 255)


def crisp(channel, gain):
    x = np.asarray(channel, np.float32)

    return Image.fromarray(np.uint8(np.clip(x + gain * (x - blur(x, 1.6)), 0, 255)))


def save(folder, name, x, quality=86):
    Image.fromarray(np.uint8(np.clip(x, 0, 1) * 255 + 0.5)).save(folder / f"{name}.jpg", quality=quality, optimize=True)


def main():
    layers.SRC = sys.argv[1]
    before, out = Path(sys.argv[2]), Path(sys.argv[3])
    old = lambda name: np.asarray(Image.open(before / "matlib" / f"{name}.jpg").convert("L"), np.float32) / 255
    save(out, "storey", storey(), 79)
    save(out, "trowelled", panel(old("panel")), 79)
    save(out, "winglass", upper(old("winglass")), 80)
    save(out, "pane", pane(old("plainglass")))
    save(out, "glasshouse", glasshouse(), 88)
    save(out, "cedar", cedar())
    save(out, "kawara", kawara())
    packed = Image.open(before / "japan_ground.png")
    grass, gravel, _, road = packed.split()
    paving = Image.fromarray(np.uint8(slabs(packed.size[0])))
    grass, road = crisp(grass, 1.0), crisp(road, 0.4)
    packed = Image.merge("RGBA", (grass, gravel, paving, road))
    packed.save(out / "japan_ground.png", optimize=True)
    (out / "japan_ground.etc").write_bytes(encode_chain(road_chain(packed, 7), True, 1))


if __name__ == "__main__":
    main()
