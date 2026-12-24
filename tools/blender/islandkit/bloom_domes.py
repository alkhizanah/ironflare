"""Geranium pots and bougainvillea built from small painted cutouts.

python3 tools/blender/islandkit/bloom_domes.py SOURCE_FOLDER OUTPUT_FOLDER

SOURCE_FOLDER holds the geranium, bougain, cube1p and cube2c models as they were before this tool. Geranium
heads become balls of flowers over separate round leaves in a clay pot of soil. Bougainvillea
becomes two twisted bare stems with pink bunches on side twigs and a loose leaf crown. The
climbers of cube1p and cube2c get the same bunches and leaves where theirs grew.
Triangle counts stay within the source's.
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import climber_atlas
import trim_colours
from bloom_cells import PARTS, VIEWS

from climber_cards import islands

PARTS = PARTS | {"crown_a": (0, 128, 128, 128), "crown_b": (128, 128, 128, 128)}
VIEWS = VIEWS | {"crown_a": (0, 4, 127, 121), "crown_b": (1, 4, 127, 122)}
UP = np.array([0.0, 1.0, 0.0])

CORNERS = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], float)
ROUND = 6
POTS = {"geranium.glb": 5, "geranium.lod1.glb": 5, "geranium.lod2.glb": 3}


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Kit:
    def __init__(self, path):
        self.path = path
        self.blob = path.read_bytes()
        size = struct.unpack("<I", self.blob[12:16])[0]
        self.doc = json.loads(self.blob[20 : 20 + size])
        self.data = self.blob[28 + size :]
        self.metre = self.doc["nodes"][0]["scale"][0]
        self.ao = path.with_suffix(".ao").read_bytes()
        before = 1
        for part in self.doc["meshes"][0]["primitives"]:
            if self.doc["materials"][part["material"]]["name"] == "climber":
                self.part, self.shade_at = part, before
            before += self.doc["accessors"][part["attributes"]["POSITION"]]["count"]
        at = self.part["attributes"]
        self.p = self.get(at["POSITION"]) * self.metre
        self.n = unit(self.get(at["NORMAL"])[:, :3] / 127)
        self.uv = self.get(at["TEXCOORD_0"]) / 65535 * climber_atlas.SIZE
        self.rgb = self.get(at["COLOR_0"])
        self.faces = self.get(self.part["indices"]).reshape(-1, 3).astype(int)
        self.swap, self.wood = {}, None
        self.shade = np.frombuffer(self.ao[self.shade_at : self.shade_at + len(self.p)], "u1").astype(float)
        _, weld = np.unique(self.p, axis=0, return_inverse=True)
        weld = weld.ravel()
        self.cards = [np.nonzero(np.isin(weld, g))[0] for g in islands(weld[self.faces], weld.max() + 1)]

    def get(self, slot):
        return trim_colours.read(self.doc, self.data, slot).astype(float)

    def within(self, card, name):
        x, y = climber_atlas.cell(name)
        middle = self.uv[card].mean(0)

        return x <= middle[0] < x + climber_atlas.CELL and y <= middle[1] < y + climber_atlas.CELL

    def save(self, folder, mesh):
        p, n, uv, rgb, shade, faces = mesh.arrays()
        limit = 32767 * self.metre
        fresh = {
            "POSITION": np.rint(p.clip(-limit, limit) / self.metre).astype("<i2"),
            "NORMAL": np.rint(unit(n) * 127).astype("i1"),
            "TEXCOORD_0": np.rint(uv / climber_atlas.SIZE * 65535).astype("<u2"),
            "COLOR_0": np.rint(np.column_stack((rgb.clip(0, 255), np.full(len(p), 255)))).astype("u1"),
        }
        first = None
        head = self.ao[: self.shade_at]
        if self.wood:
            wp, wn, wuv, wrgb, wshade, first = self.wood.arrays()
            bark = {
                "POSITION": np.rint(wp / self.metre).astype("<i2"),
                "NORMAL": np.rint(unit(wn) * 127).astype("i1"),
                "TEXCOORD_0": np.rint(wuv * 65535).astype("<u2"),
                "COLOR_0": np.rint(np.column_stack((wrgb.clip(0, 255), np.full(len(wp), 255)))).astype("u1"),
            }
            head = self.ao[:1] + np.rint(wshade.clip(0, 255)).astype("u1").tobytes()
        doc, chunks = json.loads(json.dumps(self.doc)), bytearray()
        views = []

        def view(rows, wide, target):
            while len(chunks) % 4:
                chunks.append(0)
            start = len(chunks)
            pad = wide - rows.dtype.itemsize * rows.shape[1]
            for row in rows:
                chunks.extend(row.tobytes() + b"\0" * pad)
            views.append({"buffer": 0, "byteOffset": start, "byteLength": len(chunks) - start, "target": target} | ({"byteStride": wide} if target == 34962 else {}))

            return len(views) - 1

        for part, old in zip(doc["meshes"][0]["primitives"], self.doc["meshes"][0]["primitives"]):
            mine = old is self.part
            for key, slot in part["attributes"].items():
                accessor = doc["accessors"][slot]
                kind = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2"}[accessor["componentType"]]
                rows = fresh[key] if mine else bark[key] if self.wood else self.swap.get(slot, trim_colours.read(self.doc, self.data, slot)).astype(kind)
                accessor["bufferView"] = view(rows, {"POSITION": 8}.get(key, 4), 34962)
                accessor["byteOffset"] = 0
                accessor["count"] = len(rows)
                if key == "POSITION":
                    accessor["min"], accessor["max"] = rows.min(0).tolist(), rows.max(0).tolist()
            accessor = doc["accessors"][part["indices"]]
            rows = faces.reshape(-1, 1) if mine else first.reshape(-1, 1) if self.wood else trim_colours.read(self.doc, self.data, part["indices"])
            rows = rows.reshape(-1, 1).astype("<u2")
            accessor.update(bufferView=view(rows, 2, 34963), byteOffset=0, count=len(rows), componentType=5123)
        while len(chunks) % 4:
            chunks.append(0)
        doc["bufferViews"], doc["buffers"] = views, [{"byteLength": len(chunks)}]
        text = json.dumps(doc, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        whole = b"glTF" + struct.pack("<II", 2, 28 + len(text) + len(chunks)) + struct.pack("<I", len(text)) + b"JSON" + text + struct.pack("<I", len(chunks)) + b"BIN\0" + bytes(chunks)
        (folder / self.path.name).write_bytes(whole)
        tail = self.ao[self.shade_at + len(self.p) :]
        (folder / self.path.with_suffix(".ao").name).write_bytes(head + np.rint(shade.clip(0, 255)).astype("u1").tobytes() + tail)
        if len(faces) > len(self.faces):
            raise ValueError(f"{self.path.name}: {len(faces)} of {len(self.faces)} triangles")
        if self.wood:
            old = self.doc["accessors"][next(q for q in self.doc["meshes"][0]["primitives"] if q is not self.part)["indices"]]["count"] // 3
            if len(first) > old:
                raise ValueError(f"{self.path.name}: {len(first)} of {old} wood triangles")
            print(self.path.name, old, "->", len(first), "wood triangles")
        print(self.path.name, len(self.faces), "->", len(faces), "climber triangles,", len(self.p), "->", len(p), "vertices")


class Mesh:
    def __init__(self):
        self.rows, self.faces, self.count = [], [], 0

    def add(self, p, n, uv, rgb, shade, faces):
        p = np.asarray(p, float)
        rgb = np.broadcast_to(np.asarray(rgb, float), p.shape)
        self.rows.append((p, np.broadcast_to(np.asarray(n, float), p.shape), np.asarray(uv, float), rgb, np.broadcast_to(np.asarray(shade, float), len(p))))
        self.faces.append(np.asarray(faces) + self.count)
        self.count += len(p)

    def card(self, part, at, face, up, size, normals, tone, shade=230, fold=0.0, flip=False):
        face = unit(face)
        side = unit(np.cross(up, face))
        rise = np.cross(face, side)
        wide, tall = VIEWS[part][2] / PARTS[part][2], VIEWS[part][3] / PARTS[part][2]
        p = at + (side * CORNERS[:, :1] * wide + rise * CORNERS[:, 1:] * tall) * size / 2 + np.outer([0, 1, 0, 1], face) * fold * size
        x, y = np.add(PARTS[part][:2], VIEWS[part][:2])
        w, h = VIEWS[part][2:]
        s = CORNERS * [-1 if flip else 1, -1] / 2 + 0.5
        uv = np.array([x, y]) + s * [w, h]
        faces = np.array([(0, 1, 2), (0, 2, 3)])
        if np.cross(p[1] - p[0], p[2] - p[0]) @ face < 0:
            faces = faces[:, ::-1]
        self.add(p, unit(normals(p)), uv, 255 * np.clip(np.reshape(tone(p) if callable(tone) else np.full(4, tone), (4, 1)), 0, 1) * np.ones(3), shade, faces)

    def arrays(self):
        return [np.concatenate(v) for v in zip(*self.rows)] + [np.concatenate(self.faces)]


def turned(axis, v, angle):
    return v * np.cos(angle) + np.cross(axis, v) * np.sin(angle) + axis * (axis @ v) * (1 - np.cos(angle))


def clay_rim(kit):
    at = next(q for q in kit.doc["meshes"][0]["primitives"] if q is not kit.part)["attributes"]
    p, n = kit.get(at["POSITION"]) * kit.metre, kit.get(at["NORMAL"])[:, :3] / 127
    uv, rgb = kit.get(at["TEXCOORD_0"]) / 65535, kit.get(at["COLOR_0"])
    bark = (uv[:, 0] > 0.25) & (uv[:, 0] < 0.375) & (uv[:, 1] > 0.80)
    soil = bark & (n[:, 1] > 0.95) & (p[:, 1] > 0.6)
    rim = bark & ~soil
    uv[rim, 0] = 0.505 + (uv[rim, 0] - 0.25) * 0.8
    rgb[rim, :3] *= 0.92
    rgb[soil, :3] = 104, 84, 70
    tips = []
    first = len(p) - 60
    for j in range(5):
        rows = np.arange(first + j * 12, first + j * 12 + 12)
        rows = rows[p[rows, 1] > 0.72]
        tips.append((rows, p[rows].mean(0)))
    kit.stems, kit.stalk = tips, p
    kit.places = at["POSITION"]
    kit.swap = {at["TEXCOORD_0"]: np.rint(uv * 65535), at["COLOR_0"]: np.rint(rgb)}


def geranium(kit):
    clay_rim(kit)
    shell = POTS[kit.path.name]
    mesh = Mesh()
    rng = np.random.default_rng(310)
    pot = [c for c in kit.cards if kit.within(c, "geranium")]
    pot = kit.p[np.concatenate(pot)]
    foot = np.array([(pot[:, 0].min() + pot[:, 0].max()) / 2, 0.655, (pot[:, 2].min() + pot[:, 2].max()) / 2])
    x, y, w, h = PARTS["leaf_b"]
    green = np.array([x + w * 0.5, y + h * 0.42])
    room = len(kit.faces) - ROUND * (6 + 2 * shell) - 1
    stems = sorted(kit.stems, key=lambda q: np.arctan2(q[1][2], q[1][0]))
    leaves = room // 2
    spread = 0.262

    for k in range(leaves):
        t = (k + 0.4) / leaves
        reach = np.sqrt(t)
        a = k * 2.39996 + rng.uniform(-0.25, 0.25)
        out = np.array([np.cos(a), 0, np.sin(a)])
        low = k % 5 == 2
        size = (0.150 if shell > 3 else 0.172) * rng.uniform(0.84, 1.10) * (0.94 if low else 1.0)
        high = 0.150 * (1 - reach**2.2) + (0.020 if low else 0.058) + rng.uniform(-0.012, 0.018)
        at = foot + out * spread * reach + UP * high
        tilt = 0.18 + 0.85 * reach**1.4 + rng.uniform(-0.22, 0.22)
        yaw = a + rng.uniform(-0.5, 0.5)
        lean = np.array([np.cos(yaw), 0, np.sin(yaw)])
        face = unit(UP * np.cos(tilt) + lean * np.sin(tilt))
        ahead = unit(lean - face * (lean @ face))
        up = turned(face, ahead, np.pi / 4)
        soft = unit(UP * 0.9 + out * reach)
        tone = (0.50 if low else 0.80 + 0.20 * rng.uniform()) * (1.0 - 0.10 * (reach > 0.9))
        mesh.card(("leaf_a", "leaf_b", "leaf_c")[1 if low else int(rng.choice([0, 0, 1, 2, 2]))], at, face, up, size, lambda p: face * 0.75 + soft * 0.35, lambda p: tone * (0.86 + 0.16 * np.array([-1, 0.4, 1, 0.4])), 150 if low else 226, 0.10)

    for k in range(ROUND):
        ring = 0.10 if k == 0 else (1.0, 0.72, 0.94, 0.66, 1.04)[k - 1]
        rows, tip = stems[k - 1]
        a = np.arctan2(tip[2] - foot[2], tip[0] - foot[0]) if k and np.hypot(tip[0], tip[2]) > 0.08 else 0.0 if k else 0.9
        out = np.array([np.cos(a), 0, np.sin(a)])
        size = (0.176 if k == 0 else 0.170 - 0.026 * ring) * rng.uniform(0.95, 1.05)
        ball = np.array([foot[0], 0.935 - 0.075 * ring**1.5 - rng.uniform(0, 0.03), foot[2]]) + out * 0.185 * ring
        tone = rng.uniform(0.90, 1.0)
        turn = rng.uniform(0, np.pi)
        lean = unit(UP + out * 0.35 * ring)

        for j in range(2):
            face = np.array([np.cos(turn + j * np.pi / 2), 0, np.sin(turn + j * np.pi / 2)])
            mesh.card("ball", ball, face, lean, size, lambda p: face * 0.62 + UP * 0.55, tone * 0.94, 214, 0, bool(j))
        mesh.card("ball", ball - lean * size * 0.02, lean, turned(UP, out, turn), size * 0.96, lambda p: lean, tone * 0.96, 228)

        for j in range(shell):
            around = turn + (j - 1) * 2 * np.pi / max(shell - 1, 1) + 0.4
            flat = np.array([np.cos(around), 0, np.sin(around)])
            way = unit(lean + flat * 0.12) if j == 0 else unit(flat + UP * (0.42 if j % 2 else 0.12))
            spot = ball + way * size * 0.36
            up = turned(way, unit(np.cross(way, [0.3, 0.1, 0.9])), rng.uniform(0, 6.28))
            mesh.card("posy", spot, way, up, size * 0.60, lambda p: unit(p - ball) * 0.8 + UP * 0.25, lambda p: tone * np.clip(0.90 + 1.6 * (p - ball) @ UP / size * 0.5, 0.66, 1.0), 236, -0.14)

        if k:
            kit.stalk[rows] += ball - UP * size * 0.25 - tip
            continue
        across = unit(np.cross(UP, out)) * 0.006
        base = foot + out * 0.07 * ring
        mesh.add([base - across, base + across, ball - UP * size * 0.30], out * 0.6 + UP * 0.6, [green - 3, green + [3, -3], green + [0, 3]], [(150, 160, 130), (150, 160, 130), (225, 235, 200)], 180, [(0, 1, 2)])

    kit.swap[kit.places] = np.rint(kit.stalk / kit.metre)

    return mesh


STEM = np.array([(-1.27, -0.03, 0.04), (-1.24, 0.38, 0.09), (-1.32, 0.80, 0.13), (-1.25, 1.18, 0.14), (-1.13, 1.58, 0.15), (-1.20, 1.98, 0.15), (-1.17, 2.36, 0.15), (-1.02, 2.72, 0.15), (-0.62, 3.02, 0.15), (0.05, 3.16, 0.16), (0.95, 3.20, 0.17)])
OFFSHOOT = np.array([(-1.42, 2.62, 0.13), (-1.66, 2.92, 0.14), (-1.95, 3.08, 0.16)])
BUNCHES = (
    ((-0.76, 2.00), 0.92, (-1.20, 1.62)), ((-0.92, 1.50), 0.88, (-1.26, 1.18)), ((-0.56, 0.86), 0.80, (-1.24, 0.42)), ((-0.98, 0.50), 0.74, (-1.27, 0.34)),
    ((-1.62, 1.50), 0.70, (-1.17, 1.75)), ((-1.86, 2.36), 0.92, (-1.72, 2.94)), ((-1.98, 2.86), 0.70, (-1.80, 3.00)),
    ((0.98, 2.36), 0.92, (0.80, 3.15)), ((0.70, 2.80), 0.74, (0.55, 3.18)), ((1.68, 2.62), 0.84, (1.15, 3.18)), ((1.42, 3.06), 0.70, (0.95, 3.20)),
    ((-0.28, 2.98), 0.70, (-0.30, 3.08)), ((-1.52, 3.20), 0.68, (-1.60, 2.90)), ((0.30, 3.26), 0.66, (0.20, 3.17)), ((-1.52, 0.62), 0.58, (-1.26, 0.45)),
)
CROWN = ((-1.12, 2.88, 0.40, 1.5), (-0.70, 3.12, 0.32, 0.9), (-0.16, 2.80, 0.24, 0.6), (0.34, 3.10, 0.30, 0.7), (1.06, 2.98, 0.32, 0.8), (1.66, 3.12, 0.26, 0.5), (-1.72, 3.06, 0.32, 0.8), (-1.24, 2.46, 0.18, 0.4))
PLANTS = {"bougain.glb": (4, 0.42, 42, 0.60, (5, 4, 8)), "bougain.lod1.glb": (3, 0.46, 30, 0.68, (4, 3, 8)), "bougain.lod2.glb": (2, 0.54, 22, 0.78, (3, 3, 1))}


def tube(wood, line, thick, sides, roll, point=False):
    line = np.asarray(line, float)
    along = np.gradient(line, axis=0)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    p, n, uv, rgb, shade = [], [], [], [], []
    for k, at in enumerate(line):
        way = unit(along[k])
        side = unit(np.cross(way, [0, 0, 1]))
        front = np.cross(side, way)
        for j in range(sides + 1):
            a = 2 * np.pi * j / sides + roll * run[k] + np.pi / 2
            out = side * np.cos(a) + front * np.sin(a)
            p.append(at + out * thick[k] * (1 + 0.16 * np.cos(2 * a + k)))
            n.append(out)
            uv.append((0.260 + 0.072 * (j / sides) * min(thick[0] / 0.08, 1) ** 0.5 + 0.0, 0.986 - 0.150 * (run[k] / 4.2)))
            rgb.append(np.array([232, 198, 168]) * (0.80 + 0.20 * min(at[1] / 0.5, 1)))
            shade.append(150 + 90 * min(at[1] / 0.4, 1))
    faces = []
    step = sides + 1
    for k in range(len(line) - 1):
        for j in range(sides):
            a, b, c, d = k * step + j, k * step + j + 1, (k + 1) * step + j + 1, (k + 1) * step + j
            faces += [(a, b, c)] if point and k == len(line) - 2 else [(a, b, c), (a, c, d)]
    p, faces = np.array(p), np.array(faces)
    a, b, c = p[faces].transpose(1, 0, 2)
    wrong = (np.cross(b - a, c - a) * np.array(n)[faces].sum(1)).sum(1) < 0
    faces[wrong] = faces[wrong][:, ::-1]
    wood.add(p, n, uv, rgb, shade, faces)


def bougain(kit):
    each, size, leaves, leaf, (sides, twine, reach) = PLANTS[kit.path.name]
    stem = STEM if sides == 5 else STEM[[0, 2, 4, 5, 7, 8, 10]] if sides == 4 else STEM[[0, 2, 4, 6, 8, 10]]
    wood = Mesh()
    tube(wood, stem, np.interp(stem[:, 1], (0, 0.5, 2.4, 3.0, 3.3), (0.098, 0.078, 0.060, 0.034, 0.012)), sides, 0.5)
    if twine:
        high = np.linspace(0, 2.30, 7 if twine == 4 else 5)
        path = np.array([np.interp(high, STEM[:7, 1], STEM[:7, k]) for k in range(3)]).T
        turn = -0.5 + high * 2.1
        path += np.stack((np.cos(turn), 0 * turn, -np.abs(np.sin(turn)) * 0.8), 1) * np.interp(high, (0, 1, 2.3), (0.075, 0.085, 0.080))[:, None]
        path = np.concatenate((path, OFFSHOOT if twine == 4 else OFFSHOOT[1:]))
        tube(wood, path, np.interp(path[:, 1], (0, 2.3, 3.1), (0.056, 0.038, 0.012)), twine, -0.8)
    for spot, scale, root in BUNCHES[:reach]:
        a, c = np.array([*root, 0.17]), np.array([*spot, 0.04])
        middle = (a + c) / 2 + [0, -0.10 if spot[1] < 2.2 else 0.05, 0.02]
        tube(wood, [a, middle, c], (0.020, 0.013, 0.006), 3, 0, True)
    kit.wood = wood

    mesh = Mesh()
    rng = np.random.default_rng(41)
    weight = np.array([q[3] for q in CROWN])
    share = np.floor(weight / weight.sum() * leaves).astype(int)
    for (x, y, wide, _), count in zip(CROWN, share):
        core = np.array([x, y, 0.13])
        for k in range(count):
            t = np.sqrt((k + 0.4) / count)
            a = k * 2.39996 + rng.uniform(-0.4, 0.4)
            way = np.array([np.cos(a) * 1.15, np.sin(a) * 0.85, 0]) * t
            bulge = 0.24 * (1 - 0.8 * t * t) * rng.uniform(0.2, 1.0)
            at = core + way * wide * 1.22 - [0, 0, bulge]
            aim = unit(np.array([way[0] * 0.55, way[1] * 0.45 - 0.05, -0.85]) + rng.normal(0, 0.30, 3) * [1, 1, 0.3])
            spread = unit(way + [0, 0.25, 0] + rng.normal(0, 0.35, 3) * [1, 1, 0])
            up = unit(spread - aim * (spread @ aim))
            s = leaf * rng.uniform(0.80, 1.12)
            at[1] = min(at[1], 3.50 - s * 0.42)
            depth = np.clip(0.50 + 1.5 * bulge + 0.14 * way[1] + rng.uniform(-0.08, 0.08), 0.44, 0.92)
            soft = unit(way + [0, 0.7, -0.6])
            mesh.card("crown_b" if rng.uniform() < 0.66 else "crown_a", at, aim, up, s, lambda p: aim * 0.55 + soft * 0.55, depth, 150 + 90 * min(bulge / 0.2, 1), 0.08, bool(rng.integers(2)))
    for k, (spot, scale, root) in enumerate(BUNCHES):
        rng = np.random.default_rng(700 + k)
        along = np.array([spot[0] - root[0], spot[1] - root[1]])
        along = unit(along / max(np.hypot(*along), 0.2) + [0, -0.75])
        strand(mesh, rng, np.array([*spot, 0.05]), np.array([*along, 0]), np.array([0, 0, -1.0]), scale, max(round(each * scale), 2), size)

    return mesh


def strand(mesh, rng, core, along, front, scale, count, size):
    across = np.cross(front, along)
    hand = rng.choice((-1, 1))
    for j in range(count):
        t = (j + 0.5) / count - 0.5
        lean = hand * (-1) ** j
        s = size * (0.60 + 0.40 * scale) * rng.uniform(0.90, 1.08) * (1 - 0.30 * max(t, 0))
        out = 0.05 + 0.09 * (j % 2) + 0.05 * (1 - 4 * t * t)
        at = core + (along * t * 0.66 + across * lean * (0.080 - 0.09 * t) * rng.uniform(0.7, 1.2)) * scale + front * out
        aim = unit(front + across * lean * 0.72 + along * t * 0.5 + rng.normal(0, 0.12, 3))
        rise = -along * 0.75 + UP * 0.45 + across * rng.uniform(-0.35, 0.35)
        up = unit(rise - aim * (aim @ rise))
        tone = np.clip(0.93 - 0.14 * t + 0.05 * (j % 2), 0.74, 1.0)
        mesh.card("bloom_b" if j == count - 1 else "bloom_a", at, aim, up, s, lambda p: unit(p - core + front * 0.12) * 0.40 + aim * 0.55 + UP * 0.15, tone, 214 + 22 * (j % 2), -0.12, bool(rng.integers(2)))


HOUSES = {
    "cube1p.glb": (("cube1p.glb", 24, 3, 0.42, 58, 0.62), ("cube1p.lod1.glb", 24, 2, 0.48, 44, 0.70), ("cube1p.lod2.glb", 24, 1, 0.58, 30, 0.80)),
    "cube2c.glb": (("cube2c.glb", 17, 3, 0.42, 54, 0.62), ("cube2c.lod1.glb", 8, 1, 0.72, 4, 1.05), ("cube2c.lod2.glb", 3, 1, 0.90, 1, 1.10)),
}


def gathered(points, count, seed):
    rng = np.random.default_rng(seed)
    middle = points[[int(rng.integers(len(points)))]]
    while len(middle) < count:
        gap = np.linalg.norm(points[:, None] - middle[None], axis=2).min(1)
        middle = np.concatenate((middle, points[[gap.argmax()]]))
    for _ in range(12):
        owner = np.linalg.norm(points[:, None] - middle[None], axis=2).argmin(1)
        middle = np.array([points[owner == k].mean(0) if (owner == k).any() else middle[k] for k in range(count)])

    return middle


def outward(at):
    if at[1] > 5.4 and at[2] > -1.8:
        return unit(np.array([0.0, 1.0, -0.45]))

    return np.array([1.0, 0.0, 0.0]) if at[0] > 2.1 and at[2] > -1.9 else np.array([0.0, 0.0, -1.0])


def spots(points, count, seed):
    points = np.array(points)
    face = np.array([outward(p) for p in points])
    sides, side = np.unique(face, axis=0, return_inverse=True)
    side = side.ravel()
    share = np.bincount(side) / len(points) * count
    each = np.maximum(np.floor(share).astype(int), 1)
    while each.sum() < count:
        each[(share - each).argmax()] += 1
    while each.sum() > count:
        each[np.where(each > 0, share - each, 9).argmin()] -= 1

    return [(at, sides[k]) for k in np.nonzero(each)[0] for at in gathered(points[side == k], each[k], seed)]


def house(kit, full, bunches, each, size, leaves, leaf):
    mesh = Mesh()
    pink = [full.p[c].mean(0) for c in full.cards if full.within(c, "bloom_a") or full.within(c, "bloom_b")]
    green = [full.p[c].mean(0) for c in full.cards if full.within(c, "vine_a") or full.within(c, "vine_b")]
    for k, (at, front) in enumerate(spots(green, leaves, 5)):
        rng = np.random.default_rng(300 + k)
        aim = unit(front + rng.normal(0, 0.24, 3) + UP * (0.10 if at[1] < 4.3 or front[1] > 0 else -0.35))
        rise = UP * 0.6 + rng.normal(0, 0.6, 3) - [0, 0, 0.5 * front[1]]
        up = unit(rise - aim * (aim @ rise))
        near = rng.uniform(0.0, 0.10)
        tone = np.clip(0.54 + 2.4 * near + rng.uniform(-0.06, 0.06), 0.5, 0.94)
        mesh.card("crown_b" if rng.uniform() < 0.66 else "crown_a", at + front * near, aim, up, leaf * rng.uniform(0.84, 1.12), lambda p: front * 0.45 + UP * 0.60, tone, 170 + 600 * near, 0.08, bool(rng.integers(2)))
    for k, (at, front) in enumerate(spots(pink, bunches, 9)):
        rng = np.random.default_rng(500 + k)
        fall = np.array([rng.uniform(-0.45, 0.45), 0, -1.0]) if front[1] > 0.5 else np.array([rng.uniform(-0.45, 0.45) * (front[0] < 0.5), -1.0, 0])
        strand(mesh, rng, at + front * 0.04, unit(fall - front * (front @ fall)), front, rng.uniform(0.72, 0.95), each, size)

    return mesh


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)
    for name in POTS:
        kit = Kit(source / name)
        kit.save(target, geranium(kit))
    for name in PLANTS:
        kit = Kit(source / name)
        kit.save(target, bougain(kit))
    for near, levels in HOUSES.items():
        full = Kit(source / near)
        for name, *shape in levels:
            kit = Kit(source / name)
            kit.save(target, house(kit, full, *shape))


if __name__ == "__main__":
    main()
