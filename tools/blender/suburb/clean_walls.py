import argparse
import json
from pathlib import Path
import struct

import numpy as np

KINDS = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
PLASTER, RENDER, CONCRETE, WOOD, PRECAST, PANEL, TRIM = 2, 4, 10, 8, 26, 32, 30
SHOP_GLASS, BLIND_GLASS, CLEAR_GLASS = 16, 18, 20
WALLS = {
    "shop2": (222, 209, 184),
    "shop3": (188, 211, 196),
    "wide": (209, 200, 181),
    "corner": (209, 204, 194),
    "konbini": (204, 208, 201),
    "parlour": (194, 195, 194),
    "tower": (196, 197, 198),
    "apartment": (224, 215, 196),
    "barhut": (206, 193, 172),
}
STOREYS = {
    "shop2": (0, 2.78, 5.82, 7.6),
    "shop3": (0, 3.12, 5.92, 9.5),
    "wide": (0, 3.02, 5.82, 7.6),
    "corner": (0, 3.12, 5.92, 9.5),
    "konbini": (0, 3.05, 4.0),
    "parlour": (0, 3.2, 6.0, 8.8, 9.4),
    "apartment": (0, 2.8, 5.6, 8.4, 11.2),
    "barhut": (0, 2.4, 3.6),
}
EAVES = {"shop2", "wide", "barhut"}
BANDED = {"shop2", "shop3", "wide", "corner"}
SIDING = {"shop2", "barhut", "shed"}
PLINTH = np.array([124.0, 121.0, 115.0])
SILL = 0.03
CEDAR = np.array([108.0, 84.0, 66.0])
TILE = 2.9
ROOF = np.array([77.0, 81.0, 86.0])
ROOFS = (34, 38)
RIBBED = 12
UPPER = 0.8
SHADE = 0.68
EDGE = 1.12
LUMA = np.array([0.30, 0.59, 0.11])


class Model:
    def __init__(self, path):
        self.data = bytearray(path.read_bytes())
        size = struct.unpack_from("<I", self.data, 12)[0]
        self.doc = json.loads(self.data[20 : 20 + size])
        self.start = 28 + size
        prim = self.doc["meshes"][0]["primitives"][0]
        at = prim["attributes"]
        self.pos = self.stream(at["POSITION"])
        self.normal = self.stream(at["NORMAL"])
        self.color = self.stream(at["COLOR_0"])
        self.uv = self.stream(at["TEXCOORD_0"]) if "TEXCOORD_0" in at else None
        self.tri = self.stream(prim["indices"]).reshape(-1, 3)
        self.top = np.iinfo(self.color.dtype).max
        self.layer = np.rint(self.color[:, 3].astype(float) * 64 / self.top).astype(int)

    def stream(self, index):
        acc = self.doc["accessors"][index]
        view = self.doc["bufferViews"][acc["bufferView"]]
        width = WIDTH[acc["type"]]
        offset = self.start + view.get("byteOffset", 0) + acc.get("byteOffset", 0)

        return np.frombuffer(self.data, KINDS[acc["componentType"]], acc["count"] * width, offset).reshape(-1, width)

    def rgb(self):
        return self.color[:, :3].astype(float) * 255 / self.top

    def store(self, rgb, layer):
        self.color[:, :3] = np.rint(np.clip(rgb, 0, 255)).astype(int) * (self.top // 255)
        changed = layer != self.layer
        self.color[changed, 3] = np.rint(layer[changed] * (self.top / 64))


def facing(normal):
    axis = np.argmax(np.abs(normal[:, [0, 2]]), axis=1) * 2
    flat = np.abs(normal[np.arange(len(normal)), axis]) > 0.96

    return axis, flat


def main_planes(model, layers, least):
    corners = model.pos[model.tri]
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    cross /= np.maximum(2 * area, 1e-9)[:, None]
    axis, flat = facing(cross)
    found = {}

    for i in np.flatnonzero(flat & np.isin(model.layer[model.tri[:, 0]], layers)):
        side = 1 if cross[i, axis[i]] > 0 else -1
        key = (int(axis[i]), round(float(corners[i, 0, axis[i]]) / 0.04), side)
        found[key] = found.get(key, 0) + area[i]

    return {key for key, total in found.items() if total > least}


def on_planes(model, planes, layers):
    axis, flat = facing(model.normal)
    spot = model.pos[np.arange(len(model.pos)), axis]
    cell = np.rint(spot / 0.04).astype(int)
    hit = np.zeros(len(spot), bool)

    side = np.where(model.normal[np.arange(len(model.pos)), axis] > 0, 1, -1)

    for shift in (-1, 0, 1):
        hit |= np.array([(int(a), int(c) + shift, int(s)) in planes for a, c, s in zip(axis, cell, side)])

    return hit & flat & np.isin(model.layer, layers), axis


def straighten(model, layers):
    corners = model.pos[model.tri].astype(float)
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    total = np.zeros((len(model.pos), 3))
    least = np.ones(len(model.pos))

    for k in range(3):
        np.add.at(total, model.tri[:, k], cross)

    total /= np.maximum(np.linalg.norm(total, axis=1), 1e-12)[:, None]
    axis = np.argmax(np.abs(total), axis=1)
    size = np.linalg.norm(cross, axis=1)

    for k in range(3):
        own = model.tri[:, k]
        lean = np.abs(cross[np.arange(len(cross)), axis[own]]) / np.maximum(size, 1e-12)
        np.minimum.at(least, own[size > 2e-4], lean[size > 2e-4])

    rows = np.arange(len(model.pos))
    plain = (axis != 1) & (np.abs(total[rows, axis]) > 0.96) & (least > 0.93) & np.isin(model.layer, layers)
    straight = np.zeros((len(model.pos), 3))
    straight[rows, axis] = np.sign(total[rows, axis])
    model.normal[plain] = straight[plain]

    return plain


def splash(height, weight, reach):
    return 1 - weight * np.exp(-((np.maximum(height, 0) / reach) ** 1.4))


def heal_steps(model, planes, layers):
    corners = model.pos[model.tri]
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    size = np.linalg.norm(cross, axis=1)
    longest = np.linalg.norm(corners - np.roll(corners, 1, axis=1), axis=2).max(1)
    thin = (size / np.maximum(longest, 1e-9) < SILL) & (longest > 0.5) & (np.abs(cross[:, 1]) < 0.4 * size)
    thin &= np.isin(model.layer[model.tri[:, 0]], layers)
    picked = np.zeros(len(model.pos), bool)
    picked[model.tri[thin]] = True
    picked[model.tri[~thin]] = False

    for i in np.flatnonzero(picked):
        best = None

        for axis, cell, sign in planes:
            gap = abs(float(model.pos[i, axis]) - cell * 0.04)

            if gap < 0.05 and (best is None or gap < best[0]):
                best = (gap, axis, sign)

        if best is None:
            continue

        normal = np.zeros(3)
        normal[best[1]] = best[2]
        model.normal[i] = normal


def close_cracks(model, layers):
    ids = np.unique(np.rint(model.pos / 0.0008).astype(int), axis=0, return_inverse=True)[1].reshape(-1)
    spot = np.zeros((ids.max() + 1, 3))
    spot[ids] = model.pos
    tri = model.tri[np.isin(model.layer[model.tri[:, 0]], layers)]
    corners = model.pos[tri].astype(float)
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    cross /= np.maximum(np.linalg.norm(cross, axis=1), 1e-12)[:, None]
    moved = {}

    for axis, sign in ((0, 1), (0, -1), (2, 1), (2, -1)):
        flat = [2 - axis, 1]
        face = ids[tri[cross[:, axis] * sign > 0.9]]

        if not len(face):
            continue

        edges = np.concatenate([face[:, [0, 1, 2]], face[:, [1, 2, 0]], face[:, [2, 0, 1]]])
        _, back, count = np.unique(np.sort(edges[:, :2], axis=1), axis=0, return_inverse=True, return_counts=True)
        rim = edges[(count[back.reshape(-1)] == 1) & (edges[:, 0] != edges[:, 1])]
        start = spot[rim[:, 0]][:, flat]
        run = spot[rim[:, 1]][:, flat] - start
        length = np.linalg.norm(run, axis=1)
        rim, start, run, length = (part[length > 0.3] for part in (rim, start, run, length))
        run /= length[:, None]
        out = np.stack([run[:, 1], -run[:, 0]], axis=1)
        inner = ((spot[rim[:, 2]][:, flat] - start) * out).sum(1)
        out[inner > 0] *= -1
        depth = spot[rim[:, 0]][:, axis]

        for i in np.unique(face):
            offset = spot[i][flat] - start
            t = (offset * run).sum(1)
            gap = (offset * out).sum(1)
            near = (t > 0.02) & (t < length - 0.02) & (gap > 0.0004) & (gap < 0.028)
            near &= np.abs(depth - spot[i][axis]) < 0.03

            if near.any():
                k = np.flatnonzero(near)[np.argmin(gap[near])]
                place = moved.get(i, spot[i]).copy()
                place[flat] -= out[k] * (gap[k] + 0.002)
                moved[i] = place

    for i, place in moved.items():
        model.pos[ids == i] = place

    return len(moved)


def level_panels(model, layers):
    ids = np.unique(np.rint(model.pos / 0.0008).astype(int), axis=0, return_inverse=True)[1].reshape(-1)
    corners = model.pos[model.tri].astype(float)
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    size = np.linalg.norm(cross, axis=1)
    cross /= np.maximum(size, 1e-12)[:, None]
    wall = np.isin(model.layer[model.tri[:, 0]], layers) & (size > 1e-6)
    total = 0

    for axis in (0, 2):
        target = np.full(ids.max() + 1, np.nan)

        for sign in (1, -1):
            face = np.flatnonzero(wall & (cross[:, axis] * sign > 0.98))

            if not len(face):
                continue

            depth = corners[face][:, :, axis].mean(1) * sign
            order = np.argsort(depth)
            groups = np.split(order, np.flatnonzero(np.diff(depth[order]) > 0.004) + 1)

            for group in groups:
                spread = depth[group]
                low = spread.min()

                while low <= spread.max():
                    part = group[(spread >= low - 1e-9) & (spread < low + 0.016)]

                    if len(part) and size[face[part]].sum() > 0.4:
                        rank = part[np.argsort(depth[part])]
                        share = np.cumsum(size[face[rank]])
                        target[ids[model.tri[face[part]]]] = depth[rank[np.searchsorted(share, share[-1] * 0.35)]] * sign

                    higher = spread[spread >= low + 0.016]
                    low = higher.min() if len(higher) else np.inf

        goal = target[ids]
        move = ~np.isnan(goal) & (np.abs(goal - model.pos[:, axis]) < 0.016)
        total += int((np.abs(goal - model.pos[:, axis])[move] > 0.0004).sum())
        model.pos[move, axis] = goal[move]

    return total


def seal_door(model, layers):
    x, y, z = model.pos.T
    low = np.full(len(y), np.inf)

    for k in range(3):
        np.minimum.at(low, model.tri[:, k], y[model.tri].min(1))

    near = np.isin(model.layer, layers) & (z < -2.07) & (z > -2.1)
    left = near & (np.abs(x + 1.235) < 0.026)
    right = near & (np.abs(x + 0.325) < 0.02)
    over = low > 1.95
    model.pos[left & ~over, 0] = -1.195
    model.pos[right & ~over, 0] = -0.366
    model.pos[left & over, 0] = -1.25
    model.pos[right & over, 0] = -0.31

    return int(left.sum() + right.sum())


def pieces(model):
    weld = np.unique(np.rint(model.pos / 0.001).astype(int), axis=0, return_inverse=True)[1].reshape(-1)
    mark = np.arange(weld.max() + 1)

    while True:
        low = mark[weld[model.tri]].min(1)
        step = mark.copy()

        for k in range(3):
            np.minimum.at(step, weld[model.tri[:, k]], low)

        if (step == mark).all():
            return mark[weld]

        mark = step


def smooth_trims(model, layer):
    ribbed = model.layer == RIBBED
    home = pieces(model)

    for mark in np.unique(home[ribbed]):
        part = home == mark
        reach = np.sort(np.ptp(model.pos[part], axis=0))

        if reach[1] < 0.22 and ribbed[part].all():
            layer[part] = TRIM


def flatten_courses(model, roof):
    nx, ny, nz = model.normal.T.astype(float)
    middle = (model.pos[roof, 2].min() + model.pos[roof, 2].max()) / 2
    step = roof & (np.abs(nx) < 0.1) & (ny < 0) & (nz * (model.pos[:, 2] - middle) > 0.3 * np.abs(nz)) & (np.abs(nz) > 0.3)
    model.normal[step] = np.stack([0 * nx, np.abs(nz), -np.sign(nz) * ny], axis=1)[step]


def on_band(height, knots):
    hit = np.zeros(len(height), bool)

    for knot in knots[1:-1]:
        hit |= (height > knot + 0.008) & (height < knot + 0.172)

    return hit


def plinth(model, layers):
    top = np.full(len(model.pos), -np.inf)
    high = model.pos[model.tri][:, :, 1].max(1)

    for k in range(3):
        np.maximum.at(top, model.tri[:, k], high)

    return (top < 0.32) & np.isin(model.layer, layers)


def courses(name, height, gable):
    knots = STOREYS[name]
    floors = np.interp(height, knots, -np.arange(len(knots), dtype=float))

    if name not in EAVES:
        return floors

    peak = np.interp(height, [knots[0], knots[1], knots[-1]], [0, -1, -2.6])

    return np.where(gable, peak, floors)


def face_axis(model):
    corners = model.pos[model.tri].astype(float)
    cross = np.abs(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]))
    total = np.zeros((len(model.pos), 3))

    for k in range(3):
        np.add.at(total, model.tri[:, k], cross)

    upright = cross[:, [0, 2]].max(1) > cross[:, 1]
    on_wall = np.zeros(len(model.pos), bool)
    on_wall[model.tri[upright]] = True

    return np.argmax(total[:, [0, 2]], axis=1) * 2, ~on_wall


def settle(model, knots):
    height = model.pos[:, 1].astype(float)
    middle = height[model.tri].mean(1)
    total = np.zeros(len(height))
    count = np.zeros(len(height))

    for k in range(3):
        np.add.at(total, model.tri[:, k], middle)
        np.add.at(count, model.tri[:, k], 1)

    above = total / np.maximum(count, 1) > height
    lift = np.full(len(height), 0.004)
    level = height.copy()

    for knot in knots[1:-1]:
        near = np.abs(height - knot) < 0.08
        level[near] = knot
        lift[near & above] = -0.006

    return level, lift


def gable_axis(model, flat, axis, name):
    high = flat & (model.pos[:, 1] > STOREYS[name][-2] + 0.4)

    return int(np.bincount(axis[high], minlength=3).argmax()) if high.any() else -1


def screen(model):
    corners = model.pos[model.tri]
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    wide = (np.linalg.norm(cross, axis=1) > 6) & (model.layer[model.tri[:, 0]] == TRIM)
    picked = np.zeros(len(model.pos), bool)
    picked[model.tri[wide]] = True

    return picked


def along(model, axis):
    return np.where(axis == 0, model.pos[:, 2], model.pos[:, 0])


def dress(name, model, planes, ao):
    rgb = model.rgb()
    layer = model.layer.copy()
    height = model.pos[:, 1]
    lum = rgb @ LUMA
    walls = [PLASTER, PRECAST]

    if name in WALLS:
        tone = np.array(WALLS[name], float) * SHADE
        heal_steps(model, planes["wall"], walls)
        flat, axis = on_planes(model, planes["wall"], walls)
        plain = straighten(model, walls)
        axis = np.where(plain, np.argmax(np.abs(model.normal), axis=1), axis)
        flat |= plain
        rest = np.isin(layer, walls) & ~flat
        rgb[flat] = tone
        rgb[rest] = tone * (np.clip(lum[rest] / (tone @ LUMA), 0.42, 1.08) ** 0.55 * EDGE)[:, None]
        ao[flat] = 0xF0

        foot = plinth(model, walls)
        rgb[foot] = PLINTH * splash(height[foot], 0.2, 0.12)[:, None]
        painted = layer == PLASTER
        spread, level_face = face_axis(model)
        level_face &= painted

        if name in STOREYS:
            model.uv[painted, 0] = along(model, spread)[painted] / TILE
            level, lift = settle(model, STOREYS[name])
            gable = spread[painted] == gable_axis(model, flat, axis, name)
            model.uv[painted, 1] = courses(name, level[painted], gable) + lift[painted]
            band = painted & on_band(height, STOREYS[name]) & (name in BANDED)
            rgb[band] = tone * EDGE
            model.uv[band, 1] = -np.searchsorted(STOREYS[name], height[band]) + 0.7 - (height[band] % 0.2) / TILE
            model.uv[level_face, 0] = model.pos[level_face, 0] / TILE
            model.uv[level_face, 1] = 0.5 + model.pos[level_face, 2] / TILE
            layer[painted] = RENDER

        if name == "corner":
            rgb[layer == PRECAST] *= UPPER

        layer[layer == PRECAST] = PANEL

        if name == "parlour":
            board = screen(model)
            rgb[board] = tone * 0.86
            model.uv[board, 0] = model.pos[board, 0] / 1.5
            model.uv[board, 1] = -height[board] / 3
            layer[board] = PANEL
            ao[board] = 0xF0

        cream = (layer == BLIND_GLASS) & (rgb[:, 0] > rgb[:, 2] * 1.04) & (lum > 120)
        rgb[cream] = tone
        glass = np.isin(layer, (BLIND_GLASS, CLEAR_GLASS)) & ~cream
        drop = np.clip(model.uv[glass, 1:2], 0, 1)
        rgb[glass] = np.array([96, 108, 120]) * (1 - drop) + np.array([44, 52, 61]) * drop

    roof = np.isin(layer, ROOFS)

    if roof.any():
        rgb[roof] = ROOF * (lum[roof] / np.median(lum[roof]))[:, None] ** 0.3
        ao[roof] = np.maximum(ao[roof] & 0xF0, 0xC0)
        layer[roof] = PRECAST
        flatten_courses(model, roof)

    smooth_trims(model, layer)

    if name in SIDING:
        flat, axis = on_planes(model, planes["wood"], [WOOD])
        rest = (layer == WOOD) & ~flat
        rgb[flat] = CEDAR
        chroma = CEDAR / (CEDAR @ LUMA)
        rgb[rest] = chroma * (lum[rest] ** 0.7 * (CEDAR @ LUMA) ** 0.3)[:, None]
        ao[flat] = 0xF0

        if model.uv is not None:
            model.uv[flat, 0] = along(model, axis)[flat] / 2
            model.uv[flat, 1] = -height[flat]

    model.store(rgb, layer)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    if args.source.resolve() == args.output.resolve():
        parser.error("source and output must differ")

    args.output.mkdir(parents=True, exist_ok=True)

    for name in sorted(set(WALLS) | SIDING):
        first = Model(args.source / f"{name}.glb")
        planes = {
            "wall": main_planes(first, [PLASTER, PRECAST], 1.2),
            "wood": main_planes(first, [WOOD], 0.8),
        }

        for path in [args.source / f"{name}.glb", *sorted(args.source.glob(f"{name}.lod*.glb"))]:
            model = Model(path)
            level = level_panels(model, [PLASTER, PRECAST])
            closed = close_cracks(model, [PLASTER, PRECAST, WOOD])

            if name == "shop3":
                closed += seal_door(model, [PLASTER])

            print(path.name, "levelled", level, "cracks closed", closed)
            side = path.with_suffix(".ao")
            ao = np.fromfile(side, np.uint8) if side.exists() else None
            dress(name, model, planes, ao[1:] if ao is not None else np.zeros(len(model.pos), np.uint8))
            (args.output / path.name).write_bytes(model.data)

            if ao is not None:
                ao.tofile(args.output / side.name)


if __name__ == "__main__":
    main()
