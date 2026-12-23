"""Flagstones, louvres, limewash tone and vine shade for the island harbour atlas.

python3 tools/blender/islandkit/sunlit.py ATLAS_JPG KIT_FOLDER OUTPUT_FOLDER
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harbour
import weathered_atlas as charts

SUN = (-0.528, 0.689, -0.497)
PAVE = (6, 499)
LOUVRE = (1698, 909, 154, 84)
RECEIVER = (1029, 773, 246)
FINE = 4
REACH = 1.3
LIME_TONE = np.array([211.0, 210.0, 206.0])


def smooth(value, low, high):
    return charts.step(value, low, high)


def ridged(rng, size, scales):
    return charts.noise(rng, size, size, scales)


def squareness(points):
    """Low for slivers and for triangles, whose third moment is lopsided."""
    centred = points - points.mean(0)
    span, axes = np.linalg.eigh(np.cov(centred.T))
    local = centred @ axes / np.sqrt(span)
    lopsided = np.hypot(*(local**3).mean(0)) + np.abs((local[:, 0] * local[:, 1] ** 2).mean()) + np.abs((local[:, 1] * local[:, 0] ** 2).mean())
    return np.sqrt(span[0] / span[1]) - 0.9 * lopsided


def slab_labels(rng, size, cells=17):
    sites = np.empty((0, 2))
    while len(sites) < cells:
        spots = rng.uniform(size=(40, 2))
        gap = np.abs(spots[:, None] - sites[None])
        gap = np.hypot(*np.moveaxis(np.minimum(gap, 1 - gap), 2, 0))
        sites = np.vstack((sites, spots[gap.min(1).argmax() if len(sites) else 0]))

    y, x = (np.mgrid[:size, :size] + 0.5) / size
    x = x + ridged(rng, size, [(90, 1.0), (24, 0.40)]) * 0.0013
    y = y + ridged(rng, size, [(90, 1.0), (24, 0.40)]) * 0.0013
    best = np.full((size, size), 9.0)
    owner = np.zeros((size, size), int)
    for i, (sx, sy) in enumerate(sites):
        dx, dy = x - sx, y - sy
        d = (dx - np.rint(dx)) ** 2 + (dy - np.rint(dy)) ** 2
        near = d < best
        best[near] = d[near]
        owner[near] = i

    stones = np.zeros((size, size), int)
    total = 0
    for i, (sx, sy) in enumerate(sites):
        rows, cols = np.nonzero(owner == i)
        dx, dy = x[rows, cols] - sx, y[rows, cols] - sy
        spot = np.stack((dx - np.rint(dx), dy - np.rint(dy)), 1)
        queue = [np.arange(len(spot))]
        while queue:
            part = queue.pop()
            here = spot[part]
            limit = rng.choice([0.0150, 0.0205, 0.0270, 0.0350], p=[0.26, 0.36, 0.26, 0.12])
            span, axes = np.linalg.eigh(np.cov(here.T))
            slim = np.sqrt(span[1] / max(span[0], 1e-9))
            if len(part) / size**2 < limit and slim < 2.1:
                stones[rows[part], cols[part]] = total
                total += 1
                continue
            thin = here[:: max(1, len(here) // 4000)]
            tries = []
            for _ in range(14):
                lean = np.arctan2(axes[1, 1], axes[0, 1]) + rng.uniform(-0.5, 0.5)
                way = np.array([np.cos(lean), np.sin(lean)])
                at = np.quantile(thin @ way, rng.uniform(0.38, 0.62))
                low = thin @ way < at
                tries.append((min(squareness(thin[low]), squareness(thin[~low])), way, at))
            _, way, at = max(tries, key=lambda t: t[0])
            side = here @ way < at
            queue += [part[side], part[~side]]
    return stones


def border_distance(stone):
    edge = np.zeros(stone.shape, bool)
    for axis in (0, 1):
        edge |= stone != np.roll(stone, 1, axis)
    reach = 14 * FINE
    field = np.where(edge, 0.0, reach**2)
    for axis in (0, 1):
        flat = field
        field = flat.copy()
        for shift in range(1, reach):
            for way in (shift, -shift):
                np.minimum(field, np.roll(flat, way, axis) + shift**2, out=field)
    return np.sqrt(field)


def flagstones(seed=61):
    rng = np.random.default_rng(seed)
    side = PAVE[1]
    size = side * FINE
    stone = slab_labels(rng, size)
    count = stone.max() + 1
    edge = border_distance(stone) / FINE

    chip = ridged(rng, size, [(26, 1.0), (11, 0.9), (5, 0.6)])
    edge = edge - 2.6 * smooth(chip, 1.05, 1.5) - 0.32 * ridged(rng, size, [(6, 1.0)])
    joint = 1.30 + 0.30 * ridged(rng, size, [(60, 1.0)])
    face = smooth(edge, joint - 0.25, joint + 0.45)

    y, x = (np.mgrid[:size, :size] + 0.5) / FINE
    turn = rng.uniform(0, np.pi, count)[stone]
    tilt = rng.uniform(0, 2 * np.pi, count)[stone]
    broad = ridged(rng, size, [(110, 1.0), (44, 0.8), (19, 0.6)])
    rough = ridged(rng, size, [(12, 1.0), (5.5, 0.9)])
    grain = ridged(rng, size, [(4.2, 1.0)])
    bed = 0.9 * broad + 0.34 * rough + 0.021 * (np.cos(turn) * x + np.sin(turn) * y) + rng.uniform(0, 1, count)[stone]
    step = np.floor(bed * 1.15)
    lip = np.abs(np.mod(bed * 1.15, 1) - 0.0)
    ledge = np.exp(-lip / 0.045) * smooth(edge, 2, 5)
    rim = np.exp(-(1 - lip) / 0.05) * smooth(edge, 2, 5)
    height = 2.0 * smooth(edge, joint, joint + 2.2) + 0.30 * broad + 0.30 * rough + 0.12 * grain
    slope = np.roll(height, (FINE // 2, FINE // 2), (0, 1)) - np.roll(height, (-FINE // 2, -FINE // 2), (0, 1))

    pigments = np.array([
        [146, 136, 122], [136, 129, 119], [153, 143, 128], [130, 125, 117],
        [142, 130, 114], [149, 141, 129], [133, 123, 110], [140, 135, 127],
    ], float)
    tint = pigments[rng.permutation(np.arange(count) % len(pigments))] * rng.uniform(0.92, 1.14, (count, 1))
    shade = 1 + 0.060 * broad + 0.052 * rough + 0.060 * grain + 0.035 * (np.mod(step, 2) - 0.5)
    shade += 0.030 * (np.cos(tilt) * np.gradient(broad, axis=1) + np.sin(tilt) * np.gradient(broad, axis=0)) * FINE
    shade += np.clip(0.12 * slope, -0.26, 0.24) - 0.20 * ledge + 0.12 * rim
    pits = smooth(ridged(rng, size, [(4.6, 1.0), (9, 0.4)]), 1.75, 2.3)
    shade -= 0.15 * pits
    shade *= 1 - 0.16 * np.exp(-np.clip(edge - joint, 0, 99) / 1.6)
    rgb = tint[stone] * shade[..., None]
    rust = smooth(ridged(rng, size, [(70, 1.0), (22, 0.6)]), 0.8, 2.2)
    rgb *= 1 + rust[..., None] * [0.030, -0.002, -0.050]

    mortar = np.array([92.0, 83.0, 70.0]) * (1 + 0.09 * grain + 0.08 * rough + np.clip(0.05 * slope, -0.16, 0.08))[..., None]
    small = charts.resized(mortar * (1 - face[..., None]) + rgb * face[..., None], side, side)
    speck = rng.normal(0, 1, (side, side)) + 0.5 * np.roll(rng.normal(0, 1, (side, side)), 1, 1)
    soft = np.stack([charts.blur(small[..., c], 0.9) for c in range(3)], 2)
    return np.clip((small + 1.15 * (small - soft)) * (1 + 0.040 * speck[..., None]), 0, 255)


def louvre():
    _, _, wide, tall = LOUVRE
    w, h = tall * FINE, wide * FINE
    y, x = (np.mgrid[:h, :w] + 0.5) / FINE
    rng = np.random.default_rng(17)
    grain = charts.noise(rng, h, w, [(5, 0.6), (1.6, 0.4)])
    stile, rail = 9.0, 8.0
    frame = np.minimum(x, tall - x) < stile
    frame |= (y < rail) | (y > wide - rail)
    value = 214 + 2.2 * grain
    rows = 7
    pitch = (wide - 2 * rail) / rows
    t = np.mod(y - rail, pitch) / pitch
    slat = 206 - 40 * t
    slat = np.where(t < 0.16, 250, slat)
    slat *= 1 - 0.66 * smooth(t, 0.56, 0.86)
    slat *= 1 - 0.36 * np.exp(-np.clip(t, 0, 1) / 0.07) * (t < 0.06)
    inner = np.minimum(x - stile, tall - stile - x)
    slat *= 1 - 0.40 * np.exp(-np.clip(inner, 0, 99) / 2.0)
    slat *= 1 - 0.18 * np.exp(-np.clip(y - rail, 0, 99) / 3.5)
    value = np.where(frame, value, slat + 2 * grain)
    border = np.minimum.reduce([x, tall - x, y, wide - y])
    value *= 1 - 0.24 * np.exp(-border / 1.1)
    lip = np.minimum.reduce([np.abs(x - stile), np.abs(x - tall + stile)])
    lip = np.where((y > rail) & (y < wide - rail), lip, 99)
    value = value + 14 * np.exp(-((lip - 1.0) / 0.9) ** 2) * frame
    picture = np.repeat(np.clip(value, 0, 250)[..., None], 3, 2)
    small = charts.resized(picture, tall, wide)
    return np.rot90(small, 1)


def model(path):
    data = path.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    node = doc["nodes"][0]
    for prim in doc["meshes"][0]["primitives"]:
        read = {k: harbour.accessor(doc, data, 28 + length, i) for k, i in prim["attributes"].items()}
        faces = harbour.accessor(doc, data, 28 + length, prim["indices"]).reshape(-1, 3)
        place = read["POSITION"][:, :3] * np.array(node["scale"]) + node.get("translation", [0, 0, 0])
        yield prim.get("material", 0), place[faces], read["TEXCOORD_0"][faces] / 65535


def vine_shade(kit):
    sheet = np.asarray(Image.open(kit.parents[1] / "textures/islands_climbers.png").convert("RGBA"))
    side = RECEIVER[2]
    fine = 1476
    scale = np.array([1 / 4.5, -1 / 3.75])
    light = np.array(SUN)
    rng = np.random.default_rng(7)
    spread = np.sqrt(rng.uniform(size=(2600, 1))), rng.uniform(size=(2600, 1))
    weight = np.concatenate((1 - spread[0], spread[0] * (1 - spread[1]), spread[0] * spread[1]), 1)
    cast = np.zeros((fine, fine))
    contact = np.zeros((fine, fine))
    page = Image.new("L", (fine, fine))
    draw = ImageDraw.Draw(page)

    def drop(points, reach):
        depth = np.maximum(0, -points[..., 2] - 2.14)[..., None]
        flat = points[..., :2] + reach * depth * light[:2] / light[2]
        return (flat * scale + [0.5, 1]) * fine

    for material, place, uv in model(kit / "cube1p.glb"):
        front = (place[:, :, 2] < -2.16).all(1) & (place[:, :, 1].mean(1) < 3.75)
        if material == 1:
            p = np.einsum("kv,tvc->tkc", weight, place[front]).reshape(-1, 3)
            q = np.einsum("kv,tvc->tkc", weight, uv[front]).reshape(-1, 2)
            at = np.minimum((q * [sheet.shape[1], sheet.shape[0]]).astype(int), [sheet.shape[1] - 1, sheet.shape[0] - 1])
            p = p[sheet[at[:, 1], at[:, 0], 3] > 114]
            for target, reach in ((cast, REACH), (contact, 0.18)):
                xy = np.floor(drop(p, reach)).astype(int)
                xy = xy[((xy >= 0) & (xy < fine)).all(1)]
                target[xy[:, 1], xy[:, 0]] = 1
        else:
            middle = uv.mean(1) * harbour.ATLAS_SIZE
            bark = front & (middle[:, 0] > 512) & (middle[:, 0] < 768) & (middle[:, 1] > 1024)
            for tri in drop(place[bark], REACH):
                draw.polygon([tuple(v) for v in tri], fill=255)

    cast = np.maximum(cast, np.asarray(page, float) / 255)

    def settle(layer, soft):
        padded = np.pad(layer, 120, mode="edge")
        return charts.blur(padded, soft)[120:-120, 120:-120].reshape(side, 6, side, 6).mean((1, 3))

    gaps = smooth(charts.noise(rng, fine, fine, [(30, 1.0), (13, 0.8)]), 0.35, 1.35)
    canopy = np.where(np.asarray(page) > 0, cast, cast * (1 - 0.55 * gaps))
    crisp = smooth(settle(canopy, 6.5), 0.14, 0.80)
    shade = 0.44 * crisp + 0.10 * settle(cast, 26) + 0.16 * settle(contact, 20)
    return 1 - np.clip(shade, 0, 0.58)[:, :, None] * [1.0, 0.95, 0.86]


def limewash(sheet, x, y, side, flat):
    chart = sheet[y : y + side, x : x + side]
    clean = chart[int(side * flat[0]) : int(side * flat[1])]
    mean, spread = clean.mean((0, 1)), clean.mean(2).std()
    chart[:] = LIME_TONE * (1 + (chart - mean) / mean * np.clip(9.6 / spread, 1, 1.35))


def build(source, kit):
    sheet = np.asarray(Image.open(source).convert("RGB"), float).copy()
    start, period = PAVE
    wrap = (np.arange(512) - start) % period
    sheet[:512, :512] = flagstones()[wrap][:, wrap]
    limewash(sheet, 512, 0, 512, (0.04, 0.6))
    limewash(sheet, 512, 512, 512, (0.3, 0.98))
    dado = sheet[512:1024, :512].copy()
    limewash(sheet, 0, 512, 512, (0.04, 0.6))
    paint = dado[..., 2] > dado[..., 0] * 1.14
    sheet[512:1024, :512][paint] = dado[paint]
    ground = sheet[6:506, 518:1018]
    x, y, side = RECEIVER
    charts.paste(sheet, charts.resized(ground, side, side) * vine_shade(kit), x, y, side, side, 5)
    charts.paste(sheet, louvre(), *LOUVRE, 8)
    return Image.fromarray(np.clip(np.rint(sheet), 0, 255).astype("u1"))


def main():
    source, kit, output = (Path(arg) for arg in sys.argv[1:4])
    packed = build(source, kit)
    output.mkdir(parents=True, exist_ok=True)
    packed.save(output / "islands_harbour.jpg", quality=93, subsampling=0, optimize=True)
    harbour.etc_mips(output / "islands_harbour.etc", packed)


if __name__ == "__main__":
    main()
