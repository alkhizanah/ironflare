from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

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


def glasshouse():
    flutes = 0.5 + 0.5 * np.sin(U * 2 * np.pi * 128)
    drift = cloud(841, 5, 4)
    streak = resize(smooth(843, 60, 3), N, N)
    roof = 0.5 + (drift - 0.5) * 0.15 + (streak - 0.5) * 0.08 + (flutes - 0.5) * 0.055
    leaf = unit(soft(0.44, 0.58, cloud(845, 72, 2)) + 0.5 * smooth(846, 150))
    mass = soft(0.46, 0.54, cloud(847, 11, 3))
    crown = 0.57 + (cloud(849, 26, 3) - 0.5) * 0.3
    plants = soft(crown - 0.045, crown + 0.045, V)
    foliage = 0.44 + 0.034 * np.clip(leaf, -1.6, 2.2) + 0.07 * (mass - 0.5)
    shelf = np.exp(-(((V - 0.72) / 0.007) ** 2)) * 0.2
    air = 0.52 + (drift - 0.5) * 0.14
    wall = air * (1 - plants) + (foliage + shelf) * plants + (flutes - 0.5) * 0.05
    side = soft(0.445, 0.455, V)

    return np.clip(roof * (1 - side) + wall * side, 0.08, 0.95)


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
    save(out, "glasshouse", glasshouse())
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
