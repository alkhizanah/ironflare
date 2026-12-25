"""Set the paint colours of the Frontier Town houses in their vertex colours,
give every stone block its own tone and lay the rock beds on the mesas.

    python3 fr_paint.py <folder with the fr_unwrap.py output> [output folder]

Run it after every fr_unwrap.py run. Each rule scales one paint on one house,
so the baked shade under eaves and sills stays. Triangles, UVs, alpha and file
sizes do not change.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

from fr_atlas import GUTTER, RECT, SIZE

ROOT = Path(__file__).resolve().parents[3]
STONE = ("masonry", "ashlar", "adobe", "block")
BOARDS = ("wood", "pig", "siding", "deck", "timber")
CLAD = ("teal", "pig", "siding", "deck")
TRIM = [(("cream",), "any", (1.12, 1.08, .98))]
SHAKES = [(("shake",), "any", (1.42, 1.42, 1.36))]
REDS = [(("red",), "any", (.79, .775, .78))]
YELLOW = [(("shutter",), "any", (1.24, 1.12, .16))]
BASE = [(("masonry",), "any", (1.3, 1.2, 1.02))]
PLANKS = [(BOARDS, "any", (1.6, 1.4, 1.14))]
RULES = {
    "house_0": [(("ashlar",), "any", (1.66, 1.48, 1.16)), (("masonry",), "any", (1.56, 1.43, 1.24)), (("adobe", "block"), "any", (1.75, 1.62, 1.42)), (("shutter",), "red", (1.14, .4, .12)), *REDS],
    "house_1": [(CLAD, "green", (1.28, 1.27, 1.18)), (("wood", "siding"), "any", (1.6, 1.42, 1.16)), *REDS, *BASE, *TRIM],
    "house_3": [(("red",), "any", (2.9, 2.3, 1.55)), (("teal", "pig", "siding"), "red", (2.6, 2.75, 1.9)), (CLAD, "green", (1.3, 1.36, 1.24)), (("wood",), "any", (1.55, 1.36, 1.1)), *BASE, *TRIM],
    "house_4": [(STONE, "any", (1.44, 1.35, 1.14)), (("wood",), "any", (1.4, 1.22, 1.0))],
    "house_6": [(CLAD, "green", (1.12, 1.08, .82)), (("wood",), "any", (1.6, 1.42, 1.16)), *YELLOW, *SHAKES, *BASE, *TRIM],
    "house_7": [(CLAD, "green", (1.52, 1.5, 1.52)), *REDS, (("wood",), "any", (1.6, 1.42, 1.16)), *YELLOW, *SHAKES, *BASE, *TRIM],
    "house_8": [*PLANKS, *REDS, *BASE],
    "house_10": [*PLANKS, *REDS, *SHAKES, *BASE, *TRIM],
    "house_11": [*PLANKS, *REDS, *BASE],
}


BLOCKS = {"house_0": 3.35, "house_4": 9.}
FOOT = {"house_0": (.74, .74, .82)}
MESAS = ("mesa_0", "mesa_1", "mesa_2")
BED_SCALE = 32


def view(data, doc, index, width, kind):
    accessor = doc["accessors"][index]
    span = doc["bufferViews"][accessor["bufferView"]]
    length = struct.unpack_from("<I", data, 12)[0]
    size = np.dtype(kind).itemsize
    stride = span.get("byteStride") or width * size
    start = 28 + length + span.get("byteOffset", 0) + accessor.get("byteOffset", 0)

    return np.ndarray((accessor["count"], width), kind, data, start, (stride, size))


def family(rgb):
    red, green, _ = rgb.T.astype(float)

    return {"any": np.ones(len(rgb), bool), "red": red > green * 1.5, "green": green >= red * .985}


def triangles(data, doc, part):
    accessor = doc["accessors"][part["indices"]]
    span = doc["bufferViews"][accessor["bufferView"]]
    start = 28 + struct.unpack_from("<I", data, 12)[0] + span.get("byteOffset", 0) + accessor.get("byteOffset", 0)

    return np.frombuffer(bytes(data), {5123: "<u2", 5125: "<u4"}[accessor["componentType"]], accessor["count"], start).reshape(-1, 3)


def pieces(faces, points):
    parent = np.arange(len(points))

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]

        return k

    for a, b, c in faces:
        parent[root(a)] = root(b)
        parent[root(b)] = root(c)

    return np.array([root(k) for k in range(len(points))])


def masoned(uv, points, faces, rgba, split, foot=(1, 1, 1)):
    x, y, w, h = RECT["ashlar"]
    a, b, c, d = RECT["block"]
    e, f, g, i = RECT["masonry"]
    stone = np.zeros(len(uv), bool)

    for left, top, wide, high in ((x, y, w, h), (a, b, c, d), (e, f, g, i)):
        stone |= (uv[:, 0] >= left) & (uv[:, 0] <= left + wide) & (uv[:, 1] >= top) & (uv[:, 1] <= top + high)

    owner = pieces(faces, points)

    for key in np.unique(owner[stone]):
        ids = np.flatnonzero(owner == key)
        middle = points[ids].mean(0)
        dice = np.random.default_rng(np.abs(np.rint(middle * 100)).astype(np.uint32))
        pick = dice.random() ** .8

        if middle[1] < split:
            gain = (np.array([.88, .78, .64]) * (1 - pick) + np.array([1.2, 1.15, 1.04]) * pick) * np.array(foot)
        else:
            gain = (.9 + .1 * pick) * (.2 + .8 * np.array([255, 229, 190]) / np.maximum(rgba[ids, :3].max(0), 1))

        paint = rgba[ids, :3] * gain
        rgba[ids, :3] = np.rint(paint * np.minimum(1, 255 / np.maximum(paint.max(1), 1))[:, None])


def reboarded(uv, raw, points, faces, rgba, full):
    left, top, wide, high = RECT["teal"]
    spans = ((88, 206), (206, 300), (300, 372), (206, 300))
    owner = pieces(faces, points)
    middle = uv[faces].mean(1)
    ids = np.unique(faces[(middle[:, 0] >= left) & (middle[:, 0] < left + wide) & (middle[:, 1] >= top) & (middle[:, 1] < top + high)])

    for key in np.unique(owner[ids]):
        spot = ids[owner[ids] == key]
        paint = rgba[spot, :3].astype(float)

        if (paint[:, 0] <= paint[:, 1] * 1.5).any():
            continue

        lane = int(np.clip((uv[spot, 1].mean() - top - GUTTER) // 90, 0, 3))
        low, foot = spans[lane]
        share = np.clip((uv[spot, 1] - top - GUTTER - lane * 90) / 90, .02, .98)
        moved = np.stack((uv[spot, 0] - left + RECT["red"][0], RECT["red"][1] + low + share * (foot - low)), 1)
        raw[spot] = np.rint(moved / SIZE * 65535) if full else moved / SIZE
        level = np.clip(paint[:, :1] / 255 * 1.75, 0, 1)
        rgba[spot, :3] = np.rint(level * [255, 172, 108])


def strapped(uv, raw, points, faces, rgba, full):
    owner = pieces(faces, points)
    left, top, wide, high = RECT["shutter"]
    panels, bars = [], []

    for key in np.unique(owner[np.unique(faces)]):
        ids = np.flatnonzero(owner == key)
        u, v = uv[ids].mean(0)
        size = np.ptp(points[ids], axis=0)

        if left <= u <= left + wide and top <= v <= top + high and size[1] > 1:
            panels.append((points[ids].min(0) - .09, points[ids].max(0) + .09))
            continue

        for cell in ("timber", "red"):
            x, y, w, h = RECT[cell]

            if x <= u <= x + w and y <= v <= y + h and size[1] < .16:
                bars.append((ids, x))

    for ids, x in bars:
        if any((points[ids].min(0) > low).all() and (points[ids].max(0) < high_).all() for low, high_ in panels):
            across = uv[ids, 1]
            share = (across - across.min()) / max(np.ptp(across), 1)
            moved = np.stack((uv[ids, 0] - x + RECT["strap"][0], RECT["strap"][1] + 14 + share * 36), 1)
            raw[ids] = np.rint(moved / SIZE * 65535) if full else moved / SIZE
            rgba[ids, :3] = np.rint(np.clip(rgba[ids, :3].mean(1, keepdims=True) * 1.9, 90, 235))

    return len(bars)


def bedded(uv, raw, points, faces, rgba, full):
    left, top, wide, high = RECT["strata"]
    centre = uv[faces].mean(1)
    walls = faces[(centre[:, 0] >= left) & (centre[:, 0] < left + wide) & (centre[:, 1] >= top) & (centre[:, 1] < top + high)]
    low, tall = top + 14, high - 28
    dice = np.random.default_rng(5)
    rows = {}

    for face in walls:
        ends = uv[face, 1]
        rows.setdefault((round(ends.min()), round(ends.max())), []).append(face)

    rings = []

    for bounds, group in rows.items():
        group = sorted(group, key=lambda face: points[face, 1].mean())
        level = np.array([points[face, 1].mean() for face in group])
        cuts = np.flatnonzero(np.diff(level) > 1.2) + 1
        rings += [(bounds, part) for part in np.split(np.array(group), cuts)]

    done = {}
    rings.sort(key=lambda ring: -points[ring[1], 1].mean())
    cursor = 0.

    for bounds, group in rings:
        heights = points[group, 1]
        up, down = heights.max(1).mean(), heights.min(1).mean()
        need = min(max((up - down) * BED_SCALE * dice.uniform(.62, 1.5), 8), tall * .9)

        if cursor + need > tall:
            cursor = dice.uniform(0, tall - need)

        for face in group:
            ends = uv[face, 1]
            crest = ends[np.argmax(points[face, 1])]
            rise = np.abs(ends - crest) / max(bounds[1] - bounds[0], 1)

            for corner, share in zip(face, rise):
                spot = low + cursor + share * need
                assert corner not in done or abs(done[corner] - spot) < 60, "shared bed corner"
                done[corner] = spot
                raw[corner, 1] = np.rint(spot / SIZE * 65535) if full else spot / SIZE

        cursor += need
        tone = np.array([1.12, 1.1, 1.08]) * dice.uniform(.88, 1.04)
        ids = np.unique(group)
        rgba[ids, :3] = np.rint(np.clip(rgba[ids, :3] * tone, 0, 255))


def recolour(source, target, rules):
    data = bytearray(source.read_bytes())
    doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])

    for mesh in doc["meshes"]:
        for part in mesh["primitives"]:
            attributes = part["attributes"]
            uv_kind = doc["accessors"][attributes["TEXCOORD_0"]]["componentType"]
            uv = view(data, doc, attributes["TEXCOORD_0"], 2, {5126: "<f4", 5123: "<u2"}[uv_kind]).astype(float)
            uv = uv * SIZE / (65535 if uv_kind == 5123 else 1)
            rgba = view(data, doc, attributes["COLOR_0"], 4, "u1")
            old = rgba[:, :3].copy()
            hues = family(old)
            done = np.zeros(len(old), bool)

            for cells, hue, gain in rules:
                inside = np.zeros(len(old), bool)

                for cell in cells:
                    x, y, w, h = RECT[cell]
                    inside |= (uv[:, 0] >= x) & (uv[:, 0] <= x + w) & (uv[:, 1] >= y) & (uv[:, 1] <= y + h)

                hit = np.flatnonzero(inside & hues[hue] & ~done)
                done[hit] = True
                paint = old[hit] * np.array(gain)
                rgba[hit, :3] = np.rint(paint * np.minimum(1, 255 / np.maximum(paint.max(1), 1))[:, None])

            kind = source.name.split(".")[0]
            points = view(data, doc, attributes["POSITION"], 3, "<f4").astype(float)
            faces = triangles(data, doc, part)

            if kind in BLOCKS:
                masoned(uv, points, faces, rgba, BLOCKS[kind], FOOT.get(kind, (1, 1, 1)))

            chart = view(data, doc, attributes["TEXCOORD_0"], 2, {5126: "<f4", 5123: "<u2"}[uv_kind])

            if kind == "house_3":
                reboarded(uv.copy(), chart, points, faces, rgba, uv_kind == 5123)

            if kind.startswith("house_"):
                strapped(uv.copy(), chart, points, faces, rgba, uv_kind == 5123)

            if kind in MESAS:
                bedded(uv.copy(), chart, points, faces, rgba, uv_kind == 5123)

    target.write_bytes(data)


def main():
    source = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "src/client/assets/props/frontier"

    for name, rules in (*RULES.items(), *((name, []) for name in MESAS)):
        for path in sorted(source.glob(f"{name}.*glb")):
            recolour(path, out / path.name, rules)


if __name__ == "__main__":
    main()
