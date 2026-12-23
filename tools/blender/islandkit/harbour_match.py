"""Rough limewash, mortared flagstones and photo stone for the island harbour atlas.

python3 tools/blender/islandkit/harbour_match.py ATLAS_JPG FIRST_ATLAS_JPG KIT_FOLDER PLATE_FOLDER OUTPUT_FOLDER

ATLAS_JPG is the sheet written by harbour_plates.py, FIRST_ATLAS_JPG the sheet before it, whose
stone wall and crag photographs are used again. Every chart keeps its place. Texels that no model
uses are flattened, which only makes the phone file smaller.
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harbour
import harbour_plates as plates
import sunlit
import weathered_atlas as charts
import trim_colours
from harbour_plates import colour, crisp, lit, slopes
from weathered_atlas import blur, luma, noise, resized, step

SUN = (0.512, 0.689, -0.513)
LIME = np.array([222.0, 217.0, 210.0])
RENDER = np.array([170.0, 147.0, 119.0])
PAVING = np.array([182.0, 167.0, 150.0])


def flat(value, radius):
    value = value - blur(value, radius)

    return value / value.std()


def photo(name, box, size):
    return luma(colour(name, box, size, size))


def hairlines(rng, size, scale, width):
    count = max(8, int((size / scale) ** 2))
    y, x = np.mgrid[:size, :size].astype(float)
    x += 5.0 * noise(rng, size, size, [(18, 1.0), (6, 0.5)])
    y += 5.0 * noise(rng, size, size, [(18, 1.0), (6, 0.5)])
    first = np.full((size, size), 1e9)
    second = np.full((size, size), 1e9)
    for sx, sy in rng.uniform(0, size, (count, 2)):
        dx, dy = np.abs(x - sx), np.abs(y - sy)
        d = np.hypot(np.minimum(dx, size - dx), np.minimum(dy, size - dy))
        second = np.where(d < first, first, np.minimum(second, d))
        first = np.minimum(first, d)

    return np.exp(-(((second - first) / width) ** 2))


def rough_wall(seed, size, *, rough=1.0):
    rng = np.random.default_rng(seed)
    ox, oy = (int(v) for v in rng.integers(0, 1024, 2))
    broad = lit(slopes("clay_plaster", (ox, oy, 1500, 1500), size, size), 0.8)
    trowel = lit(slopes("white_rough_plaster", (oy, ox, 900, 900), size, size), 1.0)
    fine = lit(slopes("white_rough_plaster", (ox, oy, 2048, 2048), size, size), 1.4)
    broken = lit(slopes("rough_plaster_broken", (ox, oy, 1024, 1024), size, size), 1.0)
    relief = 0.45 * flat(broad, 30) + 0.60 * flat(trowel, 14) + 0.80 * flat(fine, 6) + 0.55 * flat(broken, 24)
    relief /= relief.std()
    shade = 1 + 0.052 * rough * np.clip(relief, -3.4, 2.6)
    shade *= 1 + 0.024 * noise(rng, size, size, [(0.6, 1.0)])

    pits = step(-noise(rng, size, size, [(1.0, 1.0), (2.2, 0.5)]), 2.35, 3.1)
    shade *= 1 - 0.22 * pits
    shade += 0.09 * np.clip(np.roll(pits, (1, 1), (0, 1)) - pits, 0, 1)

    lines = hairlines(rng, size, 120, 0.8) * step(noise(rng, size, size, [(46, 1.0), (18, 0.5)]), 0.25, 1.1)
    shade *= 1 - 0.40 * lines
    shade += 0.10 * np.roll(lines, (1, 1), (0, 1)) * (1 - lines)

    tone = noise(rng, size, size, [(70, 1.0), (28, 0.8), (9, 0.45)])
    photo_tone = flat(photo("rough_plaster_broken", (oy, ox, 1024, 1024), size), 60)
    rgb = LIME * shade[..., None] * (1 + 0.012 * tone[..., None] * [0.8, 1.0, 1.25])
    rgb *= 1 + 0.009 * np.clip(photo_tone, -3, 2)[..., None] * [0.8, 1.0, 1.35]

    stain = step(noise(rng, size, size, [(52, 1.0), (20, 0.8), (6, 0.5), (2, 0.25)]), 0.9, 2.5)
    rgb *= 1 - stain[..., None] * [0.028, 0.040, 0.058]
    pale = step(noise(rng, size, size, [(34, 1.0), (12, 0.8), (4, 0.4)]), 0.9, 1.9)
    rgb *= 1 + pale[..., None] * [0.022, 0.024, 0.030]

    return rgb, shade, rng


def flaked(rgb, shade, rng, *, foot, reach, spread=0.0):
    size = len(rgb)
    y = np.mgrid[:size, :size][0] / size
    field = noise(rng, size, size, [(30, 1.0), (13, 0.8), (5, 0.5), (1.8, 0.28)])
    rise = step(y, foot - reach, foot)
    chips = np.clip(blur(step(field + 2.35 * rise, 1.95 - spread, 2.10 - spread), 0.6), 0, 1)
    chips *= step(y + 0.012 * field, foot - reach, foot - reach + 0.03) if spread == 0 else 1

    sand = 1 + 0.085 * noise(rng, size, size, [(0.7, 1.0), (2.2, 0.7)]) + 0.06 * noise(rng, size, size, [(16, 1.0)])
    bare = RENDER * (sand * (0.35 + 0.65 * shade))[..., None]
    out = rgb * (1 - chips[..., None]) + bare * chips[..., None]
    under = np.clip(chips - np.roll(chips, (2, 1), (0, 1)), 0, 1)
    lip = np.clip(np.roll(chips, (-1, -1), (0, 1)) - chips, 0, 1)
    out *= 1 - 0.46 * under[..., None]
    out *= 1 + 0.17 * lip[..., None]

    grime = step(y + 0.020 * noise(rng, size, size, [(26, 1.0), (8, 0.6)]), foot - 0.08, foot + 0.10)

    return out * (1 - grime[..., None] * [0.075, 0.10, 0.14])


def ground_wall(seed):
    rgb, shade, rng = rough_wall(seed, 512)

    return flaked(rgb, shade, rng, foot=0.985, reach=0.15)


def upper_wall(seed):
    rgb, shade, rng = rough_wall(seed, 512)
    size = 512
    y = np.mgrid[:size, :size][0] / size
    column = blur(np.repeat(rng.normal(0, 1, (1, size)), size, 0), 1.5)
    column /= column.std()
    reach = 0.10 + 0.13 * np.abs(blur(np.repeat(rng.normal(0, 1, (1, size)), size, 0), 7)) / 0.12
    drip = np.clip(column - 0.45, 0, 1.9) * np.exp(-((y / np.clip(reach, 0.05, 0.46)) ** 1.3))
    rgb *= 1 - 0.035 * drip[..., None] * [0.85, 1.0, 1.2]

    return flaked(rgb, shade, rng, foot=1.4, reach=0.2, spread=-1.15)


def banded_wall(seed, old):
    rgb, shade, rng = rough_wall(seed, 512)
    new = flaked(rgb, shade, rng, foot=0.955, reach=0.10)
    y = np.mgrid[:512, :512][0]
    edge = 453 + 2.0 * noise(rng, 512, 512, [(40, 1.0), (9, 0.4)])
    band = step(y - edge, -0.6, 0.8)
    paint = np.median(old[464:496, 20:480].reshape(-1, 3), 0) * [1.0, 0.98, 0.98]
    worn = np.clip(blur(step(noise(rng, 512, 512, [(20, 1.0), (7, 0.8), (2, 0.4)]), 1.15, 1.30), 0.6), 0, 1)
    coat = paint * (0.15 + 0.85 * shade)[..., None] * (1 + 0.06 * noise(rng, 512, 512, [(22, 1.0), (6, 0.6)]))[..., None]
    lip = np.clip(worn - np.roll(worn, (1, 1), (0, 1)), 0, 1)
    under = RENDER * 1.12 * shade[..., None] * (1 - 0.3 * lip[..., None])
    coat = coat * (1 - worn[..., None]) + under * worn[..., None]

    return new * (1 - band[..., None]) + coat * band[..., None]


def rounded_slabs(rng, size, count=64):
    sites = rng.uniform(0, 1, (count, 2))
    grid = (np.mgrid[:220, :220] + 0.5) / 220
    for _ in range(4):
        gap = np.abs(grid[..., None] - sites.T[:, None, None])
        gap = np.minimum(gap, 1 - gap)
        owner = np.hypot(gap[0], gap[1] * 0.66).argmin(-1)
        for i in range(count):
            pull = grid[:, owner == i] - sites[i][:, None]
            pull -= np.rint(pull)
            sites[i] = (sites[i] + 0.50 * pull.mean(1)) % 1

    y, x = (np.mgrid[:size, :size] + 0.5) / size
    x = x + noise(rng, size, size, [(100, 1.0), (30, 0.6), (12, 0.3)]) * 0.0036
    y = y + noise(rng, size, size, [(100, 1.0), (30, 0.6), (12, 0.3)]) * 0.0036
    weight = rng.uniform(-0.018, 0.018, count)
    near = np.full((3, size, size), 9.0)
    owner = np.zeros((size, size), int)
    for i, (sy, sx) in enumerate(sites):
        dx, dy = x - sx, y - sy
        d = np.hypot((dx - np.rint(dx)) * 0.66, dy - np.rint(dy)) + weight[i]
        first, second = d < near[0], d < near[1]
        third = np.minimum(near[2], np.where(second, near[1], np.where(d < near[2], d, near[2])))
        near[2] = np.where(first | second, np.minimum(near[1], near[2]), third)
        near[1] = np.where(first, near[0], np.where(second, d, near[1]))
        near[0] = np.where(first, d, near[0])
        owner[first] = i

    return owner, near[2] - near[0]


def paving(first, seed=17):
    rng = np.random.default_rng(seed)
    side, fine = sunlit.PAVE[1], sunlit.FINE
    size = side * fine
    stone, corner = rounded_slabs(rng, size)
    count = stone.max() + 1
    edge = sunlit.border_distance(stone) / fine
    edge = np.minimum(blur(edge, 0.8 * fine), 1.1 + 0.46 * corner * side)
    edge = edge - 0.40 * noise(rng, size, size, [(20, 1.0), (8, 0.9)])
    joint = 2.0 + 0.40 * noise(rng, size, size, [(60, 1.0), (20, 0.6)])
    face = step(edge, joint - 0.20, joint + 0.20)

    greys = np.array([[150, 142, 133], [132, 126, 120], [163, 154, 143], [143, 135, 127]], float)
    tans = np.array([[168, 151, 132], [158, 136, 113], [176, 160, 141], [150, 134, 117]], float)
    pick = rng.random(count) < 0.34
    tint = np.where(pick[:, None], tans[rng.integers(0, 4, count)], greys[rng.integers(0, 4, count)])
    tint *= rng.uniform(0.93, 1.09, (count, 1))
    spill = noise(rng, size, size, [(46, 1.0), (18, 0.8), (7, 0.4)])[..., None]
    body = tint[stone] * (1 + 0.042 * spill * [0.75, 1.0, 1.35])

    rim = edge - joint
    side_lit = plates.facing(blur(edge, 0.6 * fine), fine)
    shade = 1 + np.exp(-(((rim - 0.7) / 0.62) ** 2)) * np.where(side_lit > 0, 0.22 * side_lit, 0.42 * side_lit)
    body *= shade[..., None]

    sand = 1 + 0.060 * noise(rng, size, size, [(0.8 * fine, 1.0), (2.5 * fine, 0.6)])
    mortar = np.array([224, 203, 176.0]) * (sand + 0.05 * noise(rng, size, size, [(60, 1.0)]))[..., None]
    dirt = step(noise(rng, size, size, [(70, 1.0), (24, 0.8)]), 0.5, 1.8)[..., None]
    mortar *= 1 - dirt * [0.12, 0.14, 0.16]
    well = np.exp(-(((rim + 0.45) / 0.55) ** 2)) * np.where(side_lit > 0, 0.02, 0.38)
    mortar *= 1 - well[..., None]
    rgb = resized(mortar * (1 - face[..., None]) + body * face[..., None], side, side)

    mask = resized(np.repeat(face[..., None], 3, 2) * 255, side, side)[..., 0] / 255
    old = resized(first, side, side)
    hewn = 0.62 * flat(lit(slopes("rock_face_03", (120, 40, 1024, 1024), side, side), 0.8), 14)
    hewn += 0.60 * flat(lit(slopes("rock_face_03", (0, 0, 2048, 2048), side, side), 1.0), 6)
    hewn += 0.60 * flat(lit(slopes("grey_stone_path", (0, 0, 1024, 1024), side, side), 0.8), 8)
    hewn += 0.35 * flat(luma(old), 6) + 0.30 * noise(rng, side, side, [(0.6, 1.0)])
    hewn /= hewn.std()
    pits = step(-noise(rng, side, side, [(1.2, 1.0), (2.8, 0.7)]), 1.55, 2.4)
    rough = 1 + (0.030 + 0.086 * mask) * np.clip(hewn, -3, 2.6) - 0.26 * pits * mask
    rough += 0.12 * np.clip(np.roll(pits, (1, 1), (0, 1)) - pits, 0, 1) * mask
    rgb *= rough[..., None]
    rgb = crisp(rgb, 0.9, 0.7)

    return rgb * (PAVING / rgb.mean((0, 1)))


def coping(seed, old):
    rgb, shade, rng = rough_wall(seed, 500, rough=0.9)
    mean = np.median(old[2:122, 3:498].reshape(-1, 3), 0)
    rgb *= mean * [0.985, 0.965, 0.94] / LIME
    lichen = step(noise(rng, 500, 500, [(5, 1.0), (1.6, 0.7)]), 2.0, 2.9)

    return rgb * (1 - lichen[..., None] * [0.20, 0.19, 0.27])


def restored(first, mean, contrast):
    value = first * (np.asarray(mean, float) / first.mean((0, 1)))
    middle = np.asarray(mean, float)

    return middle + (value - middle) * contrast


def coursed(first):
    rgb = restored(first, (180, 164, 141), 1.06)
    grey = luma(rgb)
    gap = step(blur(grey, 9) - blur(grey, 0.8), 14, 34)
    rgb = rgb * (1 - gap[..., None] * [0.22, 0.25, 0.28])

    return crisp(rgb, 0.3, 0.8)


def silver(old):
    rgb = old.copy()
    red = np.clip((rgb[..., 0] - rgb[..., 2] - 8) / 40, 0, 1)[..., None]

    rgb = rgb * (1 - 0.86 * red) + luma(rgb)[..., None] * np.array([1.12, 1.12, 1.13]) * 0.86 * red
    high, wide = rgb.shape[:2]
    rng = np.random.default_rng(59)
    brushed = 0.030 * rng.standard_normal((1, wide)) + 0.022 * rng.standard_normal((high // 24 + 1, wide)).repeat(24, 0)[:high]
    sheen = 0.05 * np.sin(np.linspace(0, 5 * np.pi, high))[:, None]
    seam = np.zeros((high, wide))
    for at in range(28, wide, 62):
        seam[:, at] = -0.26
        seam[:, at + 1] = 0.10

    return rgb * (1 + brushed + sheen + seam)[..., None]


def kerb(stone):
    x, y, wide, long = trim_colours.KERB
    rng = np.random.default_rng(73)
    face = np.empty((long, wide, 3))
    marks = [0, 62, 141, 206, 283, long]
    for top, end in zip(marks, marks[1:]):
        col, row = rng.integers(20, 460 - wide), rng.integers(20, 300)
        block = stone[row : row + end - top, col : col + wide].copy()
        block *= np.array([188.0, 172, 150]) * rng.uniform(0.90, 1.08) / block.mean((0, 1))
        block[0] *= 1.16
        block[-3:] *= 0.36
        face[top:end] = block
    face[:, :2] *= 1.12
    face[:, -2:] *= 0.80

    return face, (x, y, wide, long)


def build(source, first, kit):
    old = np.asarray(Image.open(source).convert("RGB"), float)
    past = np.asarray(Image.open(first).convert("RGB"), float)
    sheet = old.copy()

    def put(data, box, gutter):
        charts.paste(sheet, data, *box, gutter)

    start, side = sunlit.PAVE
    wrap = (np.arange(512) - start) % side
    sheet[:512, :512] = paving(past[start : start + side, start : start + side])[wrap][:, wrap]
    ground = ground_wall(611)
    put(resized(ground, 500, 500), (518, 6, 500, 500), 6)
    put(resized(upper_wall(207), 500, 500), (518, 518, 500, 500), 6)
    put(resized(banded_wall(433, old[512:1024, :512]), 500, 500), (6, 518, 500, 500), 6)
    put(coursed(past[6:506, 1030:1530]), (1030, 6, 500, 500), 6)

    keep = [(1690, 901, 170, 100), (1870, 676, 149, 242), (1696, 658, 161, 231), (2000, 976, 48, 48)]
    held = [old[y : y + h, x : x + w].copy() for x, y, w, h in keep]
    thatch = held[2]
    held[2] = thatch * 0.6 + luma(thatch)[..., None] * np.array([1.10, 1.0, 0.84]) * 0.4
    put(coping(88, old[512:1024, 1536:2048]), (1542, 518, 500, 500), 6)
    for (x, y, w, h), data in zip(keep, held):
        sheet[y : y + h, x : x + w] = data

    put(*kerb(sheet[6:506, 1030:1530]), 1)
    x, y, w, h = charts.METAL
    put(silver(old[y : y + h, x : x + w]), charts.METAL, 8)
    sunlit.SUN = SUN
    put(resized(ground, 246, 246) * sunlit.vine_shade(kit), sunlit.RECEIVER + (246,), 5)
    put(restored(past[1027:1277, 771:1021], (186, 162, 130), 0.95), (771, 1027, 250, 250), 3)

    return Image.fromarray(np.clip(np.rint(sheet), 0, 255).astype("u1"))


def quiet(packed, models, reach=4):
    seen = Image.new("L", packed.size)
    pen = ImageDraw.Draw(seen)
    for path in sorted(models.glob("*.glb")):
        if "impostor" in path.name:
            continue
        blob = path.read_bytes()
        size = struct.unpack("<I", blob[12:16])[0]
        doc, data = json.loads(blob[20 : 20 + size]), blob[28 + size :]
        for part in (p for mesh in doc["meshes"] for p in mesh["primitives"]):
            if doc["materials"][part.get("material", 0)].get("name") != "kit" or "TEXCOORD_0" not in part["attributes"]:
                continue
            slot = part["attributes"]["TEXCOORD_0"]
            chart = trim_colours.read(doc, data, slot).astype(float)
            chart = chart / (65535 if doc["accessors"][slot]["componentType"] == 5123 else 1) * packed.size
            for face in trim_colours.read(doc, data, part["indices"]).reshape(-1, 3).astype(int):
                pen.polygon([tuple(chart[i]) for i in face], fill=255, outline=255)

    used = np.asarray(seen) > 0
    away, (row, col) = ndimage.distance_transform_edt(~used, return_indices=True)
    sheet = np.asarray(packed, float).copy()
    tall, wide = used.shape
    count = used.reshape(tall // 64, 64, wide // 64, 64).sum((1, 3))[..., None]
    mean = (sheet * used[..., None]).reshape(tall // 64, 64, wide // 64, 64, 3).sum((1, 3)) / np.maximum(count, 1)
    calm = mean[row // 64, col // 64]
    sheet[away > reach] = calm[away > reach]

    return Image.fromarray(np.rint(sheet).astype("u1"))


def main():
    source, first, kit, plates.PLATES, output = (Path(arg) for arg in sys.argv[1:6])
    packed = quiet(build(source, first, kit), HERE.parents[2] / "src/client/assets/props/islands")
    output.mkdir(parents=True, exist_ok=True)
    packed.save(output / "islands_harbour.jpg", quality=93, subsampling=0, optimize=True)
    harbour.etc_mips(output / "islands_harbour.etc", packed)


if __name__ == "__main__":
    main()
