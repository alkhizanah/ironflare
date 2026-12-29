"""Rebuild the garden, forest and desert plants as leaf cards cut from the plant sheet.

Run python3 tools/blender/vegetation/plant_cards.py SOURCE_PROPS OUTPUT_PROPS [kind ...].
SOURCE_PROPS holds the finished kits before the card pass. Pots, soil, planks and
trunks are kept from it together with their AO. OUTPUT_PROPS must be another folder.
Finished kits work too: their solid part and soil stay as they are and only the plants grow again.
"""

import argparse
import functools
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[1] / "foliage"))
sys.path.insert(0, str(Path.home() / ".cache/battle/pylib"))

import plant_sheet

UP = np.array([0.0, 1.0, 0.0])
GOLDEN = 2.399963
KIND = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
TOP = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}
FOLDED = ((0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5))


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def polar(a):
    return np.array([np.cos(a), 0.0, np.sin(a)])


@functools.lru_cache(None)
def sheet():
    return np.asarray(plant_sheet.paint())


@functools.lru_cache(None)
def outline(name):
    x, y, w, h = plant_sheet.CELLS[name]
    seen = sheet()[y : y + h, x : x + w, 3] > 112
    rows, cols = np.nonzero(seen)
    u, v = (cols + 0.5 - w / 2) / h, (rows + 0.5) / h
    limit = w / h / 2
    halves = []
    for sign in (-1, 1):
        keep = u * sign > -0.02
        halves.append((np.maximum(u[keep] * sign, 0) + 0.7 / h, v[keep]))

    def fit(points, top, low):
        across, down = points
        lean = (across / np.maximum(down - top, 0.02)).max()
        rise = (across / np.maximum(low - down, 0.02)).max()
        best = None
        for angle in np.radians(np.arange(-50, 51, 4)):
            nx, ny = np.cos(angle), np.sin(angle)
            reach = (across * nx + down * ny).max()
            t = (reach - top * ny) / max(lean * nx + ny, 1e-3)
            s = (low * ny - reach) / min(ny - rise * nx, -1e-3)
            upper, lower = np.array([lean * t, top + t]), np.array([rise * s, low - s])
            if t <= 0 or s <= 0 or upper[1] >= lower[1]:
                continue
            over = max(0, upper[0] - limit) + max(0, lower[0] - limit)
            area = (upper[0] * (lower[1] - top) + lower[0] * (low - upper[1])) / 2
            if best is None or area + over < best[0]:
                best = area + over, upper, lower
        return best

    options = []
    for top in np.linspace(max(0.0, v.min() - 0.14), max(0.0, v.min() - 0.004), 8):
        for low in np.linspace(min(1.0, v.max() + 0.004), min(1.0, v.max() + 0.12), 6):
            fits = [fit(points, top, low) for points in halves]
            if all(fits):
                options.append((sum(f[0] for f in fits), top, low, fits))
    _, top, low, (left, right) = min(options, key=lambda o: o[0])
    ring = [(0, low), left[2] * [-1, 1], left[1] * [-1, 1], (0, top), right[1], right[2]]
    return np.array(ring, float).clip((-limit, 0), (limit, 1))


@functools.lru_cache(None)
def stations(name, count):
    x, y, w, h = plant_sheet.CELLS[name]
    seen = sheet()[y : y + h, x : x + w, 3] > 112
    rows, cols = np.nonzero(seen)
    cuts = np.linspace(rows.max() + 1, rows.min(), count + 1)
    half = np.abs(cols + 0.5 - w / 2) + 1.0
    wide = [half[np.abs(rows - c) <= h / count * 0.55].max() for c in cuts]
    for k, (low, high) in enumerate(zip(cuts, cuts[1:])):
        band = (rows <= low) & (rows >= high)
        f = (low - rows[band]) / max(low - high, 1e-6)
        short = (half[band] - wide[k] * (1 - f) - wide[k + 1] * f).max()
        wide[k] += max(0, short)
        wide[k + 1] += max(0, short)
    return cuts / h, np.minimum(wide, w / 2) / h


class Cards:
    def __init__(self, seed, box):
        self.rng = np.random.default_rng(seed)
        self.box = box
        self.loose = False
        self.stems = 0
        self.parts = [[] for _ in range(5)]

    def add(self, p, n, uv, rgb, ao, faces):
        for store, value in zip(self.parts, (p, n, uv, rgb, ao)):
            store.extend(np.asarray(value, float)[faces])

    def texels(self, name, s, v, mirror):
        x, y, w, h = plant_sheet.CELLS[name]
        at = np.stack((w / 2 + (-s if mirror else s) * h, v * h), 1)
        return (np.clip(at, 0.5, [w - 0.5, h - 0.5]) + [x, y]) / plant_sheet.SIZE

    def fit(self, p):
        if self.loose:
            return p
        for k in range(3):
            low, high = p[:, k].min(), p[:, k].max()
            p[:, k] += max(0, self.box[0][k] - low) - max(0, high - self.box[1][k])
        return p.clip(*self.box)

    def card(self, name, root, axis, out, size, *, shade=1.0, fold=0.35, bend=0.25, roll=0.35, swell=0.6, floor=None, flat=False, deep=(0.78, 0.28), centre=None, warm=0.10):
        rng = self.rng
        axis, out = unit(np.asarray(axis, float)), unit(np.asarray(out, float))
        side = unit(np.cross(axis, out + rng.uniform(-0.05, 0.05, 3)))
        face = np.cross(side, axis)
        lean = rng.uniform(-roll, roll)
        side, face = side * np.cos(lean) + face * np.sin(lean), face * np.cos(lean) - side * np.sin(lean)
        if face @ out < 0:
            side, face = -side, -face
        ring = outline(name)
        if flat:
            (x0, y0), (x1, y1) = ring.min(0), ring.max(0)
            ring = np.array([(x0, y1), (x1, y1), (x1, y0), (x0, y0)])
        base = ring[:, 1].max()
        t, s = base - ring[:, 1], ring[:, 0]
        cup = -fold * np.abs(s) - bend * np.maximum(t, 0) ** 2
        p = np.asarray(root) + size * (t[:, None] * axis + s[:, None] * side + cup[:, None] * face)
        p = self.fit(p)
        if floor is not None:
            p[:, 1] = np.maximum(p[:, 1], floor + 0.05 * np.abs(s) * size)
        if centre is None:
            n = unit(out + swell * (p - p.mean(0)) / size * 1.6 + 0.25 * axis * t[:, None])
        else:
            n = unit(unit(p - centre) + 0.35 * out + 0.25 * UP)
        light = deep[0] + deep[1] * np.clip(t, 0, 1) + 0.06 * np.abs(s)
        tint = np.array([1.0, rng.uniform(0.96, 1.0), rng.uniform(1 - warm, 1.0)]) * rng.uniform(0.88, 1.0)
        rgb = np.clip(255 * shade * tint * light[:, None], 0, 255)
        faces = np.array(((0, 1, 2), (0, 2, 3)) if flat else FOLDED)
        cross = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]).sum(0)
        if cross @ face < 0:
            faces = faces[:, ::-1]
        ao = np.rint(np.clip(12 + 5 * t, 12, 15)) * 16
        self.add(p, n, self.texels(name, s, ring[:, 1], rng.uniform() < 0.5), rgb, ao, faces)

    def disc(self, name, middle, out, size, *, cup=0.25, shade=1.0, turn=None, flat=False):
        rng = self.rng
        out = unit(np.asarray(out, float))
        side = unit(np.cross(out, [0.31, 0.2, 0.93]))
        up = np.cross(out, side)
        turn = rng.uniform(0, 2 * np.pi) if turn is None else turn
        corners = [(0.0, 0.0)] + [(np.cos(turn + k * np.pi / 2), np.sin(turn + k * np.pi / 2)) for k in range(4)]
        q = np.array(corners)
        x, y, w, h = plant_sheet.CELLS[name]
        spin = np.array([(0, 0), (-1, -1), (1, -1), (1, 1), (-1, 1)]) * 0.5
        uv = (np.array([x + w / 2, y + h / 2]) + spin * [w - 1, h - 1]) / plant_sheet.SIZE
        p = np.asarray(middle) + size / 2 * 1.414 * (q[:, :1] * side + q[:, 1:] * up)
        p[1:] += out * size * cup * 0.5
        p = self.fit(p)
        n = unit(out + 0.35 * (p - p[0]) / size + 0.25 * UP)
        faces = np.array([(1, 2, 3), (1, 3, 4)] if flat else [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)])
        cross = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]).sum(0)
        if cross @ out < 0:
            faces = faces[:, ::-1]
        self.add(p, n, uv, np.full((5, 3), 255 * shade * rng.uniform(0.92, 1.0)), np.full(5, 240), faces)

    def bloom(self, name, middle, out, size, *, cup=0.35, folded=False, shade=1.0, turn=None, hue=(1.0, 1.0, 1.0)):
        rng = self.rng
        out = unit(np.asarray(out, float))
        side = unit(np.cross(out, [0.31, 0.2, 0.93]))
        up = np.cross(out, side)
        turn = rng.uniform(0, 2 * np.pi) if turn is None else turn
        q = np.array([(0.0, 0.0)] + [(np.cos(turn + k * np.pi / 2), np.sin(turn + k * np.pi / 2)) for k in range(4)])
        x, y, w, h = plant_sheet.CELLS[name]
        spin = np.array([(0, 0), (-1, -1), (1, -1), (1, 1), (-1, 1)]) * 0.5
        uv = (np.array([x + w / 2, y + h / 2]) + spin * [w - 1, h - 1]) / plant_sheet.SIZE
        ray = q[:, :1] * side + q[:, 1:] * up
        p = np.asarray(middle) + size / 2 * 1.414 * ray
        lift = np.array([-0.5, 0.5, 0.5, 0.5, 0.5]) if not folded else np.array([0, -0.6, 0.6, -0.6, 0.6])
        p += lift[:, None] * out * size * cup
        p = self.fit(p)
        n = unit(out + 0.20 * UP - np.sign(cup) * min(abs(cup) * 1.5, 0.75) * ray * (np.abs(lift) > 0)[:, None])
        light = np.array([0.80, 1.0, 1.0, 1.0, 1.0])
        faces = np.array([(1, 2, 3), (1, 3, 4)] if folded else [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)])
        cross = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]).sum(0)
        if cross @ out < 0:
            faces = faces[:, ::-1]
        rgb = np.clip(255 * shade * light[:, None] * np.asarray(hue), 0, 255)
        self.add(p, n, uv, rgb, np.array([208, 240, 240, 240, 240]), faces)

    def ribbon(self, name, root, heading, length, *, pieces=3, rise=1.15, droop=1.7, fold=0.30, shade=1.0, twist=0.0, width=1.0, age=0.0):
        rng = self.rng
        cuts, half = stations(name, pieces)
        span = cuts[0] - cuts[-1]
        d, across = polar(heading), polar(heading + np.pi / 2)
        points, normals, uv, light = [], [], [], []
        mirror = rng.uniform() < 0.5
        for k in range(pieces + 1):
            t = (cuts[0] - cuts[k]) / span
            pitch = rise - droop * t
            way = d * np.cos(pitch) + UP * np.sin(pitch)
            # Sample a circular rachis by arc length. Stepping along each
            # segment's end tangent would lower the tips at coarser LODs.
            mid = rise - droop * t * 0.5
            chord = length * t * np.sinc(droop * t / (2 * np.pi))
            at = root + chord * (d * np.cos(mid) + UP * np.sin(mid))
            face = np.cross(across, way)
            lean = twist * t
            side, face = across * np.cos(lean) + face * np.sin(lean), face * np.cos(lean) - across * np.sin(lean)
            reach = half[k] / span * length * width
            for s in (-1, 0, 1):
                points.append(at + side * s * reach - face * abs(s) * reach * fold)
                normals.append(unit(face + 0.45 * s * side + 0.35 * UP))
                uv.append((s * half[k], cuts[k]))
                light.append(0.71 + 0.33 * t + 0.05 * abs(s))
        uv = np.array(uv)
        rows = []
        for k in range(pieces):
            a = 3 * k
            rows += [(a, a + 1, a + 4), (a, a + 4, a + 3), (a + 1, a + 2, a + 5), (a + 1, a + 5, a + 4)]
        faces = np.array(rows)
        p, n = self.fit(np.array(points)), np.array(normals)
        cross = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]).sum(0)
        if cross @ n.sum(0) < 0:
            faces = faces[:, ::-1]
        # Older fronds bronze from the tips. The folded margins catch more
        # skylight than the stem where the leaves overlap in the rosette.
        tip = np.repeat(np.linspace(0, 1, pieces + 1), 3)
        bronze = age * (0.45 + 0.55 * tip ** 2)
        tint = np.column_stack((0.94 + 0.24 * bronze, 1 - 0.32 * bronze, 1 - 0.28 * bronze))
        rgb = np.clip(255 * shade * tint * np.array(light)[:, None], 0, 255)
        ao = np.rint(10 + 5 * np.sqrt(tip)) * 16
        self.add(p, n, self.texels(name, uv[:, 0], uv[:, 1], mirror), rgb, ao, faces)

    def stem(self, foot, tip, wide):
        x, y, w, h = plant_sheet.CELLS["sunleaf"]
        side = unit(np.cross(tip - foot, [0.31, 0.2, 0.93])) * wide
        p = self.fit(np.array([foot - side, foot + side, tip]))
        uv = (np.array([x + w / 2, y + h * 0.55]) + np.array([[-3, 0], [3, 0], [0, -6]])) / plant_sheet.SIZE
        n = np.tile(unit(UP + 0.6 * np.cross(side, tip - foot) / wide), (3, 1))
        self.add(p, n, uv, np.array([[150] * 3, [150] * 3, [225] * 3]), np.array([176, 176, 224]), np.array([(0, 1, 2)]))

    def fill(self):
        points = np.array(self.parts[0])
        low, high = points.min((0, 1)), points.max((0, 1))
        self.parts[0] = list(self.box[0] + (points - low) * (self.box[1] - self.box[0]) / (high - low))

    def tube(self, path, radius, sides):
        path = np.asarray(path, float)
        x, y, w, h = plant_sheet.CELLS["sunleaf"]
        spots = np.array([x + w / 2, y + h * 0.55]) + np.array([[k - 0.5, 0] for k in range(2)]) * 5
        for a, b, ra, rb, t in zip(path, path[1:], radius, radius[1:], np.linspace(0, 1, len(path))):
            for k in range(sides):
                d = [polar(2 * np.pi * (k + e) / max(sides, 2)) for e in (0, 1)]
                p = np.array([a + d[0] * ra, a + d[1] * ra, b + d[1] * rb, b + d[0] * rb])
                uv = np.array([spots[0], spots[1], spots[1] + [0, 6], spots[0] + [0, 6]]) / plant_sheet.SIZE
                n = np.array([d[0], d[1], d[1], d[0]]) if sides > 1 else np.array([[0, 0.3, 1.0]] * 4)
                self.add(p, unit(n), uv, np.full((4, 3), 150 + 50 * t), np.full(4, 208), np.array([(0, 2, 1), (0, 3, 2)]))


def read(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    primitives = doc["meshes"][0]["primitives"]
    scale = doc["nodes"][0].get("scale", [1, 1, 1])[0]
    parts, used = [], 1
    for primitive in primitives:
        count = doc["accessors"][primitive["attributes"]["POSITION"]]["count"]
        part = surface(path, data, doc, size, primitive, used)
        part["p"] = part["p"] * scale
        part["plants"] = np.full(len(part["p"]), doc["materials"][primitive.get("material", 0)].get("name") == "plants")
        parts.append(part)
        used += count
    return {k: np.concatenate([part[k] for part in parts]) for k in parts[0]}


def surface(path, data, doc, size, primitive, used):
    def fetch(index):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        kind, count = np.dtype(KIND[a["componentType"]]), WIDTH[a["type"]]
        start = 28 + size + view.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = view.get("byteStride", kind.itemsize * count)
        rows = np.frombuffer(data, "u1", stride * (a["count"] - 1) + kind.itemsize * count, start)
        rows = rows[np.arange(a["count"])[:, None] * stride + np.arange(kind.itemsize * count)].copy().view(kind)
        rows = rows.reshape(a["count"], count).astype(float)
        return rows / TOP[a["componentType"]] if a.get("normalized") else rows

    faces = fetch(primitive["indices"]).astype(int).reshape(-1, 3)
    raw = {k: fetch(i) for k, i in primitive["attributes"].items()}
    sidecar = path.with_suffix(".ao")
    ao = np.frombuffer(sidecar.read_bytes(), "u1")[used : used + len(raw["POSITION"])] if sidecar.exists() else np.full(len(raw["POSITION"]), 240)
    uv = raw.get("TEXCOORD_0", np.zeros((len(raw["POSITION"]), 2)))
    colour = raw["COLOR_0"]
    if colour.shape[1] == 3:
        colour = np.pad(colour, ((0, 0), (0, 1)), constant_values=1)
    return dict(p=raw["POSITION"][faces], n=raw["NORMAL"][faces][:, :, :3], uv=uv[faces], rgb=colour[faces][:, :, :3] * 255, a=np.rint(colour[faces][:, :, 3] * 255), ao=ao[faces])


def stream(part, scale, wide):
    p = part["p"].reshape(-1, 3)
    rows = np.zeros(len(p), [("p", "<i2", 3), ("n", "i1", 3), ("uv", "<f4" if wide else "<u2", 2), ("c", "u1", 4), ("a", "u1")])
    rows["p"] = np.rint(p / scale).clip(-32767, 32767)
    rows["n"] = np.rint(unit(part["n"].reshape(-1, 3)) * 127)
    uv = part["uv"].reshape(-1, 2)
    rows["uv"] = np.rint(uv * 1024) / 1024 if wide else np.rint(uv * 65535).clip(0, 65535)
    rows["c"][:, :3] = np.rint(part["rgb"].reshape(-1, 3)).clip(0, 255)
    rows["c"][:, 3], rows["a"] = part["a"].reshape(-1), part["ao"].reshape(-1)
    _, first, inverse = np.unique(rows, return_index=True, return_inverse=True)
    order = np.argsort(first)
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    rows = rows[first[order]]
    fields = {
        "POSITION": (np.pad(rows["p"], ((0, 0), (0, 1))), 5122, "VEC3", False),
        "NORMAL": (np.pad(rows["n"], ((0, 0), (0, 1))), 5120, "VEC3", True),
        "TEXCOORD_0": (rows["uv"], 5126 if wide else 5123, "VEC2", not wide),
        "COLOR_0": (rows["c"], 5121, "VEC4", True),
    }
    return fields, rank[inverse.reshape(-1)].astype("<u2"), rows["a"].tobytes()


def write(path, solid, leaves):
    parts = [p for p in (solid, leaves) if p is not None and len(p["p"])]
    scale = max(np.abs(p["p"]).max() for p in parts) / 32767
    blob, views, accessors, primitives, sidecar = bytearray(), [], [], [], b""

    def put(data, kind, shape, normalized, target, stride=None):
        blob.extend(b"\0" * (-len(blob) % 4))
        view = {"buffer": 0, "byteOffset": len(blob), "byteLength": data.nbytes, "target": target}
        accessor = {"bufferView": len(views), "componentType": kind, "count": len(data), "type": shape}
        if stride:
            view["byteStride"] = stride
        if normalized:
            accessor["normalized"] = True
        blob.extend(data.tobytes())
        views.append(view)
        accessors.append(accessor)
        return len(accessors) - 1

    for part in parts:
        fields, indices, ao = stream(part, scale, part is solid)
        keys = {}
        for key, (data, kind, shape, normalized) in fields.items():
            keys[key] = put(data, kind, shape, normalized, 34962, data.itemsize * data.shape[1])
            if key == "POSITION":
                accessors[-1].update(min=data[:, :3].min(0).tolist(), max=data[:, :3].max(0).tolist())
        primitives.append({"attributes": keys, "indices": put(indices, 5123, "SCALAR", False, 34963), "material": len(primitives)})
        sidecar += ao
    pbr = {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}
    materials = [] if solid is None else [{"name": "kit", "pbrMetallicRoughness": pbr}]
    if leaves is not None or solid is not None:
        materials.append({"name": "plants", "pbrMetallicRoughness": pbr, "alphaMode": "MASK", "alphaCutoff": 0.45, "doubleSided": True})
    doc = {
        "asset": {"version": "2.0"}, "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "scale": [scale] * 3}], "meshes": [{"primitives": primitives}],
        "materials": materials, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    path.parent.mkdir(parents=True, exist_ok=True)
    head = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(blob), len(header), b"JSON")
    path.write_bytes(head + header + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    path.with_suffix(".ao").write_bytes(bytes([2]) + sidecar)


def leafy(old):
    return (np.rint(old["a"] / 255 * 64) == 1).all(1)


def drape(out, rng, lift, stray, rise=1.0):
    climb = rise * UP - (UP @ out) * out + 0.35 * unit(np.cross(out, rng.normal(0, 1, 3)))
    return unit(unit(climb) + lift * out + rng.normal(0, stray, 3))


def spread(points, count, rng):
    chosen = [int(rng.integers(len(points)))]
    gap = np.linalg.norm(points - points[chosen[0]], axis=1)
    while len(chosen) < min(count, len(points)):
        k = int(gap.argmax())
        chosen.append(k)
        gap = np.minimum(gap, np.linalg.norm(points - points[k], axis=1))
    return np.array(chosen)


def bush(cards, old, level):
    count, size = ((43, 0.272), (26, 0.305), (17, 0.350))[level]
    rng, half = cards.rng, cards.box[1]
    heart = np.array([0.0, 0.10, 0.0])
    for i in range(count):
        r = (i + 0.5) / count
        polar_angle = np.arccos(1 - 0.98 * r)
        a = i * GOLDEN
        d = np.array([np.sin(polar_angle) * np.cos(a), np.cos(polar_angle), np.sin(polar_angle) * np.sin(a)])
        lump = 0.86 + 0.10 * np.sin(d @ [4.7, 3.1, 3.9]) + rng.uniform(-0.07, 0.05)
        out = unit(d / half)
        long = size * rng.uniform(0.84, 1.14)
        axis = drape(out, rng, rng.uniform(-0.05, 0.32), 0.14, 1.04)
        girth = 1 - 0.27 * (1 - d[1]) ** 3
        tip = d * half * [girth, 0.98 - 0.45 * max(0, d[1] - 0.62), girth] * lump
        shade = 0.86 + 0.14 * np.clip(tip[1] / half[1] * 1.2, 0, 1)
        cards.card(("shrub_a", "shrub_b")[i % 2], tip - axis * long * 0.55, axis, out + 0.2 * UP, long, shade=shade, roll=0.3, floor=0.0, centre=heart)
    for i in range((6, 4, 3)[level]):
        d = polar(i * GOLDEN + 1.1)
        cards.card("shrub_b", d * 0.10 + UP * half[1] * 0.40, UP + 0.45 * d, d + 0.3 * UP, size * 0.98, shade=0.97, roll=0.3, centre=heart)
    for i in range((5, 3, 2)[level]):
        a = i * 2 * np.pi / 6 + 0.4
        cards.card("shrub_a", polar(a) * 0.04, UP + 0.5 * polar(a), polar(a), size * 1.25, shade=0.52, centre=heart, floor=0.0)


def crown(cards, old, level, name, plan):
    count, size = plan[level]
    count = min(count, int(leafy(old).sum()) // 4)
    centres = old["p"][leafy(old)].mean(1)
    rng = cards.rng
    middle = (centres.min(0) + centres.max(0)) / 2 - UP * 0.12 * np.ptp(centres[:, 1])
    high = centres[:, 1].max() - centres[:, 1].min()
    for k in spread(centres, count, rng):
        at = centres[k]
        out = unit(at - middle + rng.normal(0, 0.03, 3))
        long = size * rng.uniform(0.84, 1.16)
        axis = drape(out, rng, rng.uniform(0.0, 0.45), 0.18, 1.5)
        shade = 0.88 + 0.12 * np.clip((at[1] - centres[:, 1].min()) / high * 1.3, 0, 1)
        cards.card(name, at - axis * long * 0.52, axis, out + 0.25 * UP, long, shade=shade, roll=0.35, centre=middle)


def ground(p, wide):
    x, y, w, h = plant_sheet.CELLS["soil"]
    at = p[..., [0, 2]] / wide
    return (np.array([x + w / 2, y + h / 2]) + at * (min(w, h) - 4 if wide < 0.9 else np.array([w - 4, h - 4]))) / plant_sheet.SIZE


def bury(cards, old, name, level):
    high = old["p"][:, :, 1]
    n = unit(np.cross(old["p"][:, 1] - old["p"][:, 0], old["p"][:, 2] - old["p"][:, 0]))
    dark = old["rgb"].mean((1, 2)) < 115
    if name in ("planter", "bed"):
        flat = (n[:, 1] > 0.9) & dark & (np.abs(high - {"planter": 0.38, "bed": 0.28}[name]) < 0.012).all(1)
        for p, ao in zip(old["p"][flat], old["ao"][flat]):
            cards.add(p, np.tile(UP, (3, 1)), ground(p, 1.0), np.full((3, 3), 236), np.maximum(ao, 144), np.array([(0, 1, 2)]))
        return flat
    plank = (old["a"][:, 0] == 32) & (high.min(1) > 0.470) & (high.max(1) < 0.505)
    middle, reach, y, rise = ((0.0, 0.0), 0.343, 0.486, 0.018) if name == "potted" else ((-0.044, 0.018), 0.326, 0.497, 0.020)
    if name == "potted":
        y += 0.006 if level > 1 else 0.0
        plank |= (old["a"][:, 0] == 120) & (n[:, 1] > 0.9) & (np.abs(high - 0.44) < 0.006).all(1)
    count = (16, 14, 12, 8)[min(level, 3)]
    ring = np.array([[middle[0] + reach * np.cos(a), y, middle[1] + reach * np.sin(a)] for a in np.arange(count) * 2 * np.pi / count])
    p = np.concatenate((ring, [[middle[0], y + rise, middle[1]]]))
    n = unit(UP + 0.3 * (p - p[-1]) * [1, 0, 1])
    faces = np.array([(count, (k + 1) % count, k) for k in range(count)])
    cards.add(p, n, ground(p - p[-1], 0.72), np.r_[np.full((count, 3), 196), np.full((1, 3), 240)], np.r_[np.full(count, 160), 224], faces)
    return plank


TONES = (("rose", "pink"), ("rose", "rose"), ("gold", "cream"), ("pink", "rose"))
SPOTS = ((0.02, 0.10, 1.00), (0.52, 0.30, 0.86), (0.60, 2.55, 0.90), (0.56, 4.55, 0.82), (0.98, 1.45, 0.56), (0.96, 3.55, 0.60), (1.00, 5.60, 0.50), (1.02, 0.35, 0.44), (0.72, 3.05, 0.30))


def garden(cards, old, level, name, plan):
    from suburb import GARDENS, SOIL

    cups, folds, leaves, whole, size = plan[level]
    soil = SOIL[name]
    top = cards.box[1][1] - 0.012
    reach = np.array([0.098, 0, 0.088])
    for i, (x, z) in enumerate(GARDENS[name]):
        cards.rng = rng = np.random.default_rng(911 + i)
        root = np.array([x, soil - 0.004, z])
        turn = i * 1.31 + 0.4
        for k, (ring, a, high) in enumerate(SPOTS[: cups + folds]):
            d = polar(turn + a + rng.uniform(-0.2, 0.2))
            wide = size * rng.uniform(0.88, 1.12)
            tilt = 0.18 + 0.85 * ring * rng.uniform(0.7, 1.15)
            tone = rng.uniform(0.88, 1.0)
            hue = (1.0, rng.uniform(0.92, 1.0), rng.uniform(0.90, 1.0))
            deep = rng.uniform(0.34, 0.52)
            spin = rng.uniform(0, 6.28)
            at = root + d * ring * reach
            at[1] = soil + (top - soil) * (0.34 + 0.52 * high)
            cards.bloom(TONES[i % 4][int(k % 4 == 1 or k == 6)], at, UP + d * tilt, wide, cup=deep, folded=k >= cups, shade=tone * (0.80 + 0.20 * high), turn=spin, hue=hue)
            if k < cards.stems:
                cards.stem(root + d * ring * 0.016, at - unit(UP + d * tilt) * wide * deep * 0.45, 0.0032)
        for k in range(leaves):
            d = polar(turn + 0.9 + k * 2 * np.pi / leaves)
            long = rng.uniform(0.138, 0.152)
            cards.card(("shrub_a", "camellia", "shrub_b")[k % 3], root - d * 0.022, UP * 0.78 + d, UP - 0.55 * d, long, roll=0.10, fold=0.42, bend=0.48, floor=soil + 0.004, flat=not whole, deep=(0.62, 0.40), centre=root - 0.06 * UP)


def fern(cards, old, level):
    # The outer skirt spreads under four younger, upright fronds. Sample
    # the same plant at both LODs, spending the extra bends on long arcs.
    # Bearing, length, initial pitch, total droop, roll, age.
    fronds = (
        (0.09, 1.00, 1.17, 1.95,  0.48, 0.61),
        (1.07, 0.79, 1.12, 2.08, -0.37, 0.94),
        (1.92, 0.86, 1.30, 1.82,  0.45, 0.35),
        (3.12, 1.07, 1.12, 2.00, -0.54, 0.74),
        (4.05, 0.91, 1.19, 1.68,  0.28, 0.44),
        (5.34, 0.84, 1.18, 2.08, -0.62, 0.89),
        (0.57, 0.85, 1.40, 1.30, -0.44, 0.17),
        (2.61, 0.95, 1.53, 0.90,  0.61, 0.03),
        (3.65, 0.83, 1.38, 1.39, -0.27, 0.24),
        (4.69, 0.74, 1.56, 0.48,  0.39, 0.10),
    )
    cards.rng = np.random.default_rng(167)  # Mirror the same leaflets at each LOD.
    segments = (4, 4, 4, 4, 4, 4, 2, 2, 2, 2) if level == 0 else (3, 3, 3, 3, 2, 2, 2, 2, 2, 2)
    for i, (a, length, rise, droop, twist, age) in enumerate(fronds):
        cards.ribbon(("frond_a", "frond_b")[i % 2], polar(a) * 0.012, a, length,
                     pieces=segments[i], rise=rise, droop=droop, twist=twist,
                     shade=1 - 0.08 * age, width=0.65 if level else 0.68, age=age)


def flower(cards, old, level):
    rng = cards.rng
    for i in range(4):
        d = polar(i * 1.571 + 0.5)
        cards.card("basal", d * 0.015 - UP * 0.01, UP * 0.55 + d, d * 0.4 + UP, 0.17 * rng.uniform(0.9, 1.1), roll=0.15, fold=0.2, deep=(0.70, 0.30), floor=0.002)
    for i, (high, reach, turn) in enumerate(((0.64, 0.05, 0.4), (0.55, 0.12, 2.3), (0.50, 0.13, 4.1), (0.42, 0.14, 5.5), (0.35, 0.13, 1.3), (0.46, 0.08, 3.2), (0.28, 0.15, 3.4))):
        d = polar(turn)
        foot = d * 0.03 + polar(turn + 1.5) * 0.012
        tip = d * reach + UP * high
        axis = unit(tip - foot)
        long = np.linalg.norm(tip - foot)
        ring = outline("stalk_a")
        cards.card(("stalk_a", "stalk_b")[i % 2], foot, axis, polar(turn + 1.1 + i), long / np.ptp(ring[:, 1]), roll=0.4, fold=0.0, bend=0.0, flat=True, deep=(0.74, 0.28))
        cup = (-0.30, 0.34, -0.26, 0.42, 0.36, -0.34, 0.50)[i]
        size = (0.100, 0.092, 0.098, 0.084, 0.080, 0.094, 0.066)[i] * rng.uniform(0.95, 1.08)
        hue = (1.0, rng.uniform(0.90, 1.0), rng.uniform(0.85, 1.0))
        cards.bloom("arnica", tip, d * rng.uniform(0.30, 1.05) + UP, size, cup=cup, shade=rng.uniform(0.88, 1.0), hue=hue)


def sage(cards, old, level):
    rng, half = cards.rng, cards.box[1]
    for i in range(13):
        a = i * GOLDEN + 0.3
        r = np.sqrt((i + 0.4) / 13)
        d = polar(a)
        long = (0.47 - 0.10 * r) * rng.uniform(0.88, 1.08)
        axis = unit(UP * (1.25 - 0.85 * r) + d * (0.12 + 0.95 * r))
        cards.card(("sage_a", "sage_b")[i % 2], d * r * [0.09, 0, 0.07] - UP * 0.02, axis, d * (0.3 + r) + UP * 0.6, long, roll=0.6, fold=0.3, centre=np.array([0, 0.08, 0.0]), shade=0.90 + 0.10 * (1 - r), deep=(0.80, 0.28), floor=-0.02)


def tumbleweed(cards, old, level):
    rng = cards.rng
    middle = (cards.box[0] + cards.box[1]) / 2
    half = (cards.box[1] - cards.box[0]) / 2
    for i in range(24):
        y = 1 - 2 * (i + 0.5) / 24
        a = i * GOLDEN
        d = np.array([np.sqrt(1 - y * y) * np.cos(a), y, np.sqrt(1 - y * y) * np.sin(a)])
        axis = unit(np.cross(d, rng.normal(0, 1, 3)))
        long = 0.35 * rng.uniform(0.9, 1.1)
        cards.card("tangle", middle + d * half * rng.uniform(0.70, 0.88) - axis * long * 0.5, axis, d, long, roll=0.25, fold=0.45, bend=0.0, centre=middle, shade=0.88 + 0.12 * np.clip(d[1] + 0.4, 0, 1), deep=(0.95, 0.0))


HEADS = ((-0.175, 1.58, 0.2), (0.205, 1.32, 0.17), (-0.015, 1.0, 0.14))


def sunflower(cards, old, level):
    level = 2 if level == 6 else level
    rng = cards.rng
    for k, (x, y, r) in enumerate(HEADS):
        out = np.array([(-0.22, 0.26, 0.08)[k], (0.12, -0.06, 0.20)[k], 1.0])
        at = np.array([x, y, 0.012])
        cards.disc("sun", at, out, r * 1.96, cup=0.20, turn=np.pi / 4, flat=level == 3)
        if level != 3:
            cards.disc("sepals", at - unit(out) * 0.022, -out, r * 1.96, cup=-0.20, turn=np.pi / 4)
        foot = np.array([x * 0.22, 0.0, 0.0])
        steps = np.linspace(0, 1, (6, 5, 4, 2)[level])[:, None]
        path = foot + (at - unit(out) * 0.03 - foot) * steps
        path[:, 0] += 0.05 * np.sign(x) * np.sin(np.pi * steps[:, 0])
        path[:, 2] -= 0.05 * np.sin(np.pi * steps[:, 0])
        cards.tube(path, np.linspace(0.017, 0.010, len(path)), 1 if level == 3 else 3)
    stems = ((-0.12, 0.32, 1.30), (0.14, 0.22, 1.06), (0.0, 0.30, 0.78))
    for (x, low, high), count in zip(stems, (0, 0, 0) if level == 3 else (3, 3, 3) if level > 1 else (5, 5, 4)):
        for j in range(count):
            t = (j + 0.4) / count
            a = j * 2.7 + x * 9
            d = polar(a) * [1, 1, 0.55]
            cards.card("sunleaf", np.array([x, low + (high - low) * t, 0.0]) + d * 0.01, d + UP * 0.12, UP + d * 0.25, 0.26 * (1 - 0.30 * t) * rng.uniform(0.9, 1.1), roll=0.25, fold=0.28, bend=0.9, deep=(0.84, 0.20), flat=level == 3)


POTTED = ((58, 0.27), (42, 0.285), (28, 0.31), (20, 0.34))
OLIVE = ((56, 0.325), (42, 0.345), (22, 0.41), (17, 0.43))
BED = {0: (2, 5, 3, True, 0.085), 1: (2, 4, 3, True, 0.085), 2: (0, 3, 2, False, 0.10), 6: (0, 2, 2, False, 0.11)}
PLANTER = {0: (4, 4, 3, True, 0.066), 1: (2, 6, 3, True, 0.066), 2: (0, 8, 4, False, 0.067), 3: (0, 5, 3, False, 0.078), 6: (0, 5, 3, False, 0.078)}
KINDS = {
    "japan/bush": (bush, None),
    "japan/potted": (lambda c, o, n: crown(c, o, min(n, 3), "camellia", POTTED), leafy),
    "japan/olive": (lambda c, o, n: crown(c, o, min(n, 3), "olive", OLIVE), leafy),
    "japan/planter": (lambda c, o, n: garden(c, o, n, "planter", PLANTER), leafy),
    "japan/bed": (lambda c, o, n: garden(c, o, n, "bed", BED), leafy),
    "japan/sunflower": (sunflower, "stems"),
    "forest/fern": (fern, None),
    "forest/flower": (flower, None),
    "frontier/sage": (sage, None),
    "frontier/tumbleweed": (tumbleweed, None),
}


def levels(source, kind):
    folder, name = kind.split("/")
    for file in sorted((source / folder).glob(name + ".*glb")):
        tag = file.name[len(name) + 1 : -4]
        if tag != "impostor":
            yield file, 0 if not tag else 6 if tag == "lod" else int(tag[3:])


def impostor(target, leaves):
    import etcgen
    import foliage
    from PIL import Image

    count = len(leaves["p"]) * 3
    pos = leaves["p"].reshape(-1, 3)
    nrm = leaves["n"].reshape(-1, 3)
    colour = np.concatenate(((leaves["rgb"].reshape(-1, 3) / 255) ** 0.45, np.ones((count, 1))), 1)
    light = 1.02 + 0.12 * nrm[:, 1].clip(0, 1)
    mesh = dict(pos=pos, nrm=nrm, uv=leaves["uv"].reshape(-1, 2), col=colour, idx=np.arange(count).reshape(-1, 3), tex=sheet().astype(float) / 255, shade=light, material=0)
    foliage.impostor([mesh], str(target), 1.12)
    file = Path(f"{target}.impostor.glb")
    picture = io.BytesIO()
    etcgen.glb_image(str(file), 0).convert("RGBA").quantize(256, Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(picture, "PNG", optimize=True)
    doc, blob = etcgen.read_glb(str(file))
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    if view["byteOffset"] + view["byteLength"] < len(blob.rstrip(b"\0")):
        raise ValueError("the impostor picture must be the last view")
    packed = bytes(blob[: view["byteOffset"]]) + picture.getvalue()
    view["byteLength"] = len(picture.getvalue())
    packed += b"\0" * (-len(packed) % 4)
    doc["buffers"][0]["byteLength"] = len(packed)
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    head = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(packed), len(header), b"JSON")
    file.write_bytes(head + header + struct.pack("<I4s", len(packed), b"BIN\0") + packed)
    foliage.write_etc(f"{target}.impostor.m1.etc", etcgen.glb_image(str(file), 0), True)


def area(p):
    return np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2


def build(source, target, kind):
    grow, split = KINDS[kind]
    folder, name = kind.split("/")
    box = None
    for file, level in sorted(levels(source, kind), key=lambda f: f[1]):
        old = read(file)
        if box is None:
            box = old["p"].min((0, 1)), old["p"].max((0, 1))
        drop = np.ones(len(old["p"]), bool) if split is None else leafy(old) if split is leafy else petals(old)
        cards = Cards(sum(map(ord, kind)) * 31 + level, box)
        cards.loose = split is None
        finished = old["plants"].any()
        if finished:
            drop = old["plants"]
        if split is leafy and not drop.any():
            (target / folder).mkdir(parents=True, exist_ok=True)
            for kept in (file, file.with_suffix(".ao")):
                if kept.exists():
                    (target / folder / kept.name).write_bytes(kept.read_bytes())
            continue
        if finished:
            twig = twigs(old, name)
            cards.stems = int(twig.sum()) // 4
            drop = drop | twig
            earth = old["plants"] & soiled(old["uv"])
            for row in np.nonzero(earth)[0]:
                cards.add(*(old[k][row] for k in ("p", "n", "uv", "rgb", "ao")), np.array([(0, 1, 2)]))
        elif split is leafy:
            drop = drop | bury(cards, old, name, level)
        solid = {k: v[~drop] for k, v in old.items()}
        grow(cards, old, level)
        if split is None:
            cards.fill()
        leaves = dict(zip(("p", "n", "uv", "rgb", "ao"), (np.array(part) for part in cards.parts)))
        leaves["a"] = np.full(leaves["ao"].shape, 255)
        total = len(solid["p"]) + len(leaves["p"])
        print(f"{file.stem:22} tris {len(old['p']):4} -> {total:4}   leaf area {area(old['p'][drop]):6.2f} -> {area(leaves['p']):6.2f} m2")
        if total > max(len(old["p"]), 120 if name == "flower" else 0):
            raise ValueError(f"{file.name} over budget")
        write(target / folder / file.name, solid if len(solid["p"]) else None, leaves)
        if name == "bush" and level == 0:
            impostor(target / folder / name, leaves)


def soiled(uv):
    x, y, w, h = plant_sheet.CELLS["soil"]
    middle = uv.mean(1) * plant_sheet.SIZE
    return (middle > [x, y]).all(1) & (middle < [x + w, y + h]).all(1)


def twigs(old, name):
    from suburb import GARDENS, SOIL

    if name not in GARDENS:
        return np.zeros(len(old["p"]), bool)
    return ~old["plants"] & (old["p"][:, :, 1].max(1) > SOIL[name] + 0.006) & (np.abs(old["p"][:, :, 0]).max(1) < 0.44) & (np.abs(old["p"][:, :, 2]).max(1) < 0.14)


def petals(old):
    return old["p"][:, :, 1].max(1) > 0.14


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("kinds", nargs="*", default=list(KINDS))
    a = parser.parse_args()
    if a.source.resolve() == a.target.resolve():
        parser.error("Use a separate output folder")
    for kind in a.kinds:
        build(a.source, a.target, kind)


if __name__ == "__main__":
    main()
