import argparse
import json
from pathlib import Path
import struct
import zlib

import numpy as np

KINDS = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32, 5122: np.int16, 5120: np.int8}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
LUMA = np.array([0.30, 0.59, 0.11])
CODES = {
    "smooth": 0, "metal": 6, "wood": 8, "concrete": 10, "fabric": 14, "grain": 22, "ends": 24, "stone": 28,
    "paint": 30, "corrugated": 38, "canvas": 46, "rock": 48, "cinder": 50, "precast": 26,
}
GRAIN = {"wood", "grain"}
DISCS = np.array([(0.424, 0.334), (0.730, 0.182), (0.674, 0.548), (0.177, 0.640)])

MATERIALS = {
    "enamel": ((190, 188, 180), "paint", 0.30, (0.52, 0.52), 0.10),
    "white": ((206, 205, 199), "paint", 0.30, (0.52, 0.52), 0.14),
    "zinc": ((146, 149, 150), "paint", 0.32, (0.52, 0.52), 0.14),
    "alloy": ((168, 171, 172), "paint", 0.28, (0.52, 0.52), 0.12),
    "steel": ((92, 95, 98), "paint", 0.30, (0.52, 0.52), 0.12),
    "black": ((50, 51, 53), "paint", 0.28, (0.52, 0.52), 0.10),
    "rubber": ((44, 43, 42), "paint", 0.28, (0.52, 0.52), 0.0),
    "rust": ((108, 66, 44), "paint", 0.30, (0.52, 0.52), 0.0),
    "red": ((140, 38, 32), "paint", 0.32, (0.52, 0.52), 0.16),
    "orange": ((184, 84, 44), "paint", 0.30, (0.52, 0.52), 0.18),
    "pine": ((168, 137, 98), "grain", 0.34, (1.3, 0.52), 0.24),
    "oak": ((142, 108, 74), "grain", 0.34, (1.3, 0.52), 0.20),
    "cedar": ((112, 80, 56), "grain", 0.34, (1.3, 0.52), 0.20),
    "grey_wood": ((132, 116, 96), "grain", 0.34, (1.3, 0.52), 0.26),
    "bark": ((82, 65, 50), "grain", 0.34, (0.9, 0.30), 0.10),
    "ends": ((188, 152, 106), "ends", 0.34, (0.54, 0.54), 0.10),
    "soil": ((62, 48, 36), "rock", 0.40, (0.5, 0.5), 0.0),
    "concrete": ((150, 148, 142), "precast", 0.30, (1.4, 1.4), 0.26),
    "cast": ((164, 161, 152), "precast", 0.32, (1.0, 1.0), 0.30),
    "blocks": ((152, 150, 145), "cinder", 0.22, (1.2, 1.2), 0.24),
    "cloth": ((190, 190, 186), "fabric", 0.26, (0.6, 0.6), 0.0),
    "paper": ((172, 46, 36), "fabric", 0.36, (0.4, 0.4), 0.0),
    "banner": ((62, 86, 122), "fabric", 0.36, (0.6, 0.6), 0.0),
    "plastic": ((70, 86, 79), "paint", 0.30, (0.52, 0.52), 0.2),
    "boulder": ((116, 114, 107), "stone", 0.34, (0.8, 0.8), 0.24),
}


class Mesh:
    def __init__(self, data, doc, start, prim, scale):
        self.data, self.doc, self.start = data, doc, start
        attrs = prim["attributes"]
        pos = self.stream(attrs["POSITION"])
        self.point, self.scale = pos, scale
        self.pos = pos.astype(float) * scale
        normal = self.stream(attrs["NORMAL"]).astype(float)
        self.normal = normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-9)[:, None]
        self.color = self.stream(attrs["COLOR_0"])
        self.uv = self.stream(attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else None
        self.tri = self.stream(prim["indices"]).reshape(-1, 3).astype(int)
        self.top = 1 if self.color.dtype.kind == "f" else np.iinfo(self.color.dtype).max
        self.rgb = self.color[:, :3].astype(float) * 255 / self.top
        self.layer = np.full(len(pos), 64)

        if self.color.shape[1] == 4:
            self.layer = np.rint(self.color[:, 3].astype(float) * 64 / self.top).astype(int)

        corners = self.pos[self.tri]
        self.cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        self.area = np.linalg.norm(self.cross, axis=1) / 2

    def stream(self, index):
        acc = self.doc["accessors"][index]
        view = self.doc["bufferViews"][acc["bufferView"]]
        kind = np.dtype(KINDS[acc["componentType"]])
        width = WIDTH[acc["type"]]
        step = view.get("byteStride") or width * kind.itemsize
        offset = self.start + view.get("byteOffset", 0) + acc.get("byteOffset", 0)

        return np.ndarray((acc["count"], width), kind, self.data, offset, (step, kind.itemsize))

    def store(self, rgb, layer):
        shade = np.rint(np.clip(rgb, 0, 252) / 3) * 3
        self.color[:, :3] = shade / 255 if self.top == 1 else shade.astype(int) * (self.top // 255)
        changed = np.flatnonzero(layer != self.layer)

        if not len(changed):
            return

        self.color[changed, 3] = layer[changed] / 64 if self.top == 1 else np.rint(layer[changed] * self.top / 64)


class Kit:
    def __init__(self, path):
        self.data = bytearray(path.read_bytes())
        size = struct.unpack_from("<I", self.data, 12)[0]
        self.doc = json.loads(self.data[20 : 20 + size])
        self.meshes = []
        scale = self.doc["nodes"][0].get("scale", [1])[0]

        for mesh in self.doc["meshes"]:
            for prim in mesh["primitives"]:
                self.meshes.append(Mesh(self.data, self.doc, 28 + size, prim, scale))


def joined(ids, tri):
    label = np.arange(ids.max() + 1)
    edge = ids[tri]

    while True:
        low = label[edge].min(1)
        step = label.copy()

        for k in range(3):
            np.minimum.at(step, edge[:, k], low)

        step = step[step]

        if (step == label).all():
            return label[ids]

        label = step


def welded(mesh):
    return np.unique(np.rint(mesh.pos / 0.0008).astype(int), axis=0, return_inverse=True)[1].reshape(-1)


def main_axis(mesh):
    total = np.zeros((len(mesh.pos), 3))

    for k in range(3):
        np.add.at(total, mesh.tri[:, k], np.abs(mesh.cross))

    return np.argmax(total + 1e-9 * np.abs(mesh.normal), axis=1)


class Part:
    def __init__(self, mesh, mask, faces, index):
        self.index = index
        self.mask = mask
        self.lo = mesh.pos[mask].min(0)
        self.hi = mesh.pos[mask].max(0)
        self.size = self.hi - self.lo
        self.mid = (self.lo + self.hi) / 2
        self.tris = int(faces.sum())
        self.area = float(mesh.area[faces].sum())
        lum = mesh.rgb[mask] @ LUMA
        self.ref = max(np.percentile(lum, 80), 6)
        clean = (lum >= np.percentile(lum, 55)) & (lum <= np.percentile(lum, 95) + 1)
        self.rgb = mesh.rgb[mask][clean].mean(0)
        self.lum = float(self.rgb @ LUMA)
        self.layer = int(np.bincount(mesh.layer[mask]).argmax())
        self.along = int(np.argmax(self.size))
        self.seed = zlib.crc32(np.rint(self.mid * 200).astype(np.int32).tobytes())
        spread = mesh.cross[faces]
        reach = np.linalg.norm(spread, axis=1)
        tilt = np.abs(spread) / np.maximum(reach, 1e-12)[:, None]
        self.round = float((reach * (tilt.max(1) < 0.97)).sum() / max(reach.sum(), 1e-12))
        self.rate = 0.0

        if mesh.uv is not None:
            edge = mesh.tri[faces][:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
            far = np.linalg.norm(mesh.pos[edge[:, 0]] - mesh.pos[edge[:, 1]], axis=1)
            turn = np.linalg.norm(mesh.uv[edge[:, 0]].astype(float) - mesh.uv[edge[:, 1]], axis=1)
            good = turn > 1e-5
            self.rate = float(np.median(far[good] / turn[good])) if good.any() else 0.0

        self.luck = np.random.default_rng(self.seed).random(6)

    def warm(self):
        return self.rgb[0] / max(self.rgb[2], 1)


def parts(mesh):
    label = joined(welded(mesh), mesh.tri)
    owner = np.zeros(len(mesh.pos), int)
    found = []

    for value in np.unique(label):
        mask = label == value
        faces = mask[mesh.tri[:, 0]]

        if not faces.any():
            continue

        owner[mask] = len(found)
        found.append(Part(mesh, mask, faces, len(found)))

    return found, owner


def tone(part, neutral=0.45, lift=1.0):
    grey = part.lum
    mixed = part.rgb + neutral * (grey - part.rgb)

    return mixed * lift


def project(mesh, axis, part_of, found, looks):
    uv = np.zeros((len(mesh.pos), 2))

    for part, look in zip(found, looks):
        mask = part_of == part.index

        if look.get("uv") == "keep" or not mask.any():
            uv[mask] = np.nan
            continue

        long_m, wide_m = look["tile"]
        pos = mesh.pos[mask]
        face = axis[mask]

        if look.get("grid"):
            u0, v0 = look["grid"]
            flat = np.where(face == 0, pos[:, 2], pos[:, 0])
            rise = np.where(face == 1, pos[:, 2], pos[:, 1] - v0)
            uv[mask] = np.column_stack(((flat - u0) / long_m, rise / wide_m))
            continue

        directional = look["layer"] in GRAIN

        if look["layer"] == "paint" and part.round > 0.45 and part.area > 0.05 and 0.05 < part.rate < 20:
            uv[mask] = mesh.uv[mask].astype(float) * part.rate / (long_m, wide_m)
            continue

        run = part.along if directional else None
        out = np.zeros((len(pos), 2))

        for a in range(3):
            pick = face == a
            others = [k for k in (0, 1, 2) if k != a]

            if directional and run in others:
                first = run
            elif a == 1:
                first = 0
            else:
                first = 2 - a

            second = others[0] if others[1] == first else others[1]
            out[pick, 0] = pos[pick, first] / long_m
            out[pick, 1] = -pos[pick, second] / wide_m

        if look.get("slats"):
            out[:, 1] += 0.4 / wide_m
        elif directional or look.get("shuffle"):
            out += np.floor(part.luck[:2] * 64) / 64

        uv[mask] = out

    return uv


def settled(rgb):
    lum = (rgb @ LUMA)[:, None]
    red = np.clip((rgb[:, :1] / np.maximum(rgb[:, 1:].max(axis=1, keepdims=True), 1) - 1.12) / 0.2, 0, 1) * (rgb[:, 1:2] < rgb[:, 2:] * 1.15)
    rich = np.clip(lum + (rgb - lum) * (1.25 + 0.75 * red), 0, 255) * (1 - 0.16 * red)

    return rich * np.clip((lum / 190).clip(0.02) ** 0.22, 0.62, 0.96) * np.where(lum > 190, 0.96, 1)


def shade(mesh, found, looks):
    lum = mesh.rgb @ LUMA
    rgb = np.zeros((len(lum), 3))

    for part, look in zip(found, looks):
        mask = part.mask

        if look.get("own"):
            rgb[mask] = settled(mesh.rgb[mask])
            continue

        pos = mesh.pos[mask]
        base = np.array(look["rgb"], float)
        gain = np.clip(lum[mask] / part.ref, 0.08, 1.35) ** look["depth"]
        gain = np.clip(gain, look.get("deep", 0.6), 1.08)
        vary = look.get("vary", 0.05 if look["layer"] in GRAIN | {"ends"} else 0.0)
        base = base * (1 + vary * (2 * part.luck[2] - 1) * 1.6)
        base = base * (1 + vary * 0.4 * (2 * part.luck[3] - 1) * np.array([1, 0, -1]))
        up = mesh.normal[mask, 1]
        gain *= 1 + 0.035 * np.clip(up, 0, 1) - 0.08 * np.clip(-up, 0, 1)

        if part.tris > 40 and look.get("edge", 0.06):
            half = np.maximum(part.size / 2, 1e-4)
            near = (np.abs(pos - part.mid) > half - np.minimum(0.03, half * 0.2)).sum(1)
            gain *= 1 + look.get("edge", 0.06) * (near >= 2)

        value = base * gain[:, None]
        soil = look["dirt"]

        if soil:
            low = np.exp(-(np.maximum(pos[:, 1] - look.get("floor", 0), 0) / look.get("reach", 0.22)) ** 1.5)[:, None]
            value += soil * 1.7 * low * (np.array([92, 82, 68]) * (value @ LUMA / 112).clip(0.3, 1)[:, None] - value)

        if "paint" in look:
            value = look["paint"](mesh, mask, part, value)

        rgb[mask] = value

    return rgb


def look(name, **changes):
    rgb, layer, depth, tile, dirt = MATERIALS[name]
    out = {"rgb": rgb, "layer": layer, "depth": depth, "tile": tile, "dirt": dirt}
    out.update(changes)

    return out


def keep(part, **changes):
    out = {"rgb": tone(part), "layer": None, "depth": 0.45, "tile": (1, 1), "dirt": 0.0, "uv": "keep"}
    out.update(changes)

    return out


def rust_foot(top, colour=(112, 68, 44), amount=0.8, blur=0.06):
    def paint(mesh, mask, part, value):
        y = mesh.pos[mask, 1]
        k = np.clip((top + blur - y) / (2 * blur), 0, 1)[:, None] * amount
        level = (value @ LUMA / 118).clip(0.5, 1.15)[:, None]

        return value + k * (np.array(colour) * level - value)

    return paint


def crate(part):
    if part.layer == CODES["paint"]:
        return look("steel", rgb=(104, 54, 42))

    if part.area < 0.03:
        return look("pine", rgb=(38, 31, 24), dirt=0.0, vary=0.0, deep=0.9, edge=0)

    if part.lo[1] > 0.3:
        return look("pine", rgb=(152, 125, 92), dirt=0.0)

    return look("pine", rgb=(142, 116, 84), dirt=0.14)


def ac(part):
    if part.layer in (16, 38):
        return keep(part, rgb=(92, 96, 98))

    if part.hi[1] < 0.075:
        return look("rubber")

    if part.area > 0.6:
        return look("enamel", rgb=(192, 189, 179))

    if part.lo[2] > 0.12 and part.size[0] > 0.3 and part.tris > 60:
        return look("black", rgb=(34, 35, 36), deep=0.8)

    if part.size[2] < 0.04 and part.size[1] > 0.35 and part.lo[0] > 0.1:
        return look("enamel", rgb=(150, 149, 143))

    if part.area < 0.012 and part.lum < 100 or part.lum < 75 and part.lo[2] > 0.12:
        return look("black", rgb=(58, 60, 61))

    if part.lum < 110 and part.lo[2] < 0:
        return look("steel", rgb=(88, 90, 90))

    return look("enamel", rgb=(172, 170, 162))


def barrow(part):
    if part.layer == CODES["grain"]:
        return look("oak")

    if part.hi[1] < 0.37 and part.area > 0.05 and part.lo[2] > 0.25:
        return look("rubber") if part.area > 0.2 else look("steel")

    if part.area > 1 or part.lo[1] > 0.7:
        return look("zinc", rgb=(94, 106, 102))

    return look("steel")


def bed(part):
    if part.area > 0.7 and part.tris < 4:
        return look("soil")

    return look("grey_wood", rgb=(138, 118, 94) if part.lo[1] > 0.28 else (120, 98, 74))


def bench(part):
    return look("oak", rgb=(150, 113, 77)) if part.layer == CODES["grain"] else look("black")


def bikerack(part):
    return look("steel", rgb=(80, 82, 84)) if part.hi[1] < 0.06 else look("zinc", rgb=(154, 157, 158))


def bin_(part):
    if part.hi[1] < 0.09:
        return look("steel", rgb=(74, 74, 74))

    if part.layer == 0:
        return look("zinc", rgb=(66, 94, 80))

    if part.lo[1] > 0.79:
        return look("alloy", rgb=(160, 163, 162))

    if part.lo[1] > 0.5:
        return look("white", rgb=(198, 196, 188)) if part.area > 0.1 else look("steel")

    return look("zinc", rgb=(132, 135, 134))


def blockwall(part):
    if part.hi[1] < 0.15:
        return look("concrete", rgb=(128, 126, 119), dirt=0.3)

    if part.lo[1] > 1.5:
        return look("concrete", rgb=(158, 156, 150))

    if part.area > 5:
        return look("blocks", grid=(-2.0, 0.14), rgb=(146, 145, 141), reach=0.35)

    if part.size[0] > 0.35:
        return look("blocks", grid=(-2.0, 0.14), rgb=(146, 145, 140), vary=0.045, reach=0.35)

    return look("steel", rgb=(66, 66, 63), layer="precast") if part.size[1] < 0.12 else look("blocks", grid=(-2.0, 0.14), rgb=(146, 145, 140), vary=0.045, reach=0.35)


def compost(part):
    if part.area > 1:
        return look("soil", rgb=(72, 54, 38))

    if part.layer == 0:
        return look("soil", rgb=(84, 88, 48))

    return look("grey_wood", rgb=(122, 101, 77))


def cone(part):
    if part.hi[1] < 0.08:
        return look("rubber", rgb=(52, 51, 50))

    return look("white", rgb=(212, 210, 202)) if part.warm() < 1.25 else look("orange")


def drum(part):
    if part.layer == 0 or part.lum < 90 and part.lo[1] > 0.4 and part.area < 0.05 and part.hi[1] < 0.6:
        return look("steel", rgb=(58, 74, 104))

    if part.lo[1] > 0.37 and part.hi[1] < 0.56:
        return look("white", rgb=(200, 197, 186))

    if part.lo[1] > 0.88 and part.area < 0.05:
        return look("black")

    return look("zinc", rgb=(130, 134, 135), paint=rust_foot(0.27, amount=0.86, blur=0.05))


def firewood(part):
    small = part.size[0] < 0.4 and part.size[1] < 0.4
    post = part.size[1] > 0.6 and part.size[0] < 0.2

    if part.area > 3:
        return look("grey_wood", rgb=(118, 98, 76), depth=0.2, deep=0.75)

    if part.layer == CODES["ends"] or small and not post:
        return look("bark")

    return look("cedar", rgb=(104, 76, 54))


def greenhouse(part):
    if part.layer in (20, 1):
        return keep(part, rgb=tone(part, 0.1), depth=0.55)

    if part.layer == CODES["wood"]:
        return look("grey_wood", rgb=(130, 112, 90))

    if part.area > 20:
        return look("concrete", rgb=(96, 88, 78))

    if part.area > 10:
        return look("concrete", rgb=(148, 145, 138))

    if part.lum < 90:
        return keep(part, rgb=tone(part, 0.3))

    if part.warm() > 1.35:
        return look("orange", rgb=(152, 84, 56), layer="precast")

    return look("white", rgb=(168, 171, 169))


def grill(part):
    if part.layer == CODES["grain"]:
        return look("oak", rgb=(136, 106, 76))

    if part.lo[1] > 0.7 and part.area > 0.1:
        return look("black", rgb=(56, 57, 60), edge=0.16)

    if part.lum > 120 or 0.78 < part.lo[1] < 0.82 and part.area < 0.02:
        return look("alloy", rgb=(124, 126, 127))

    if part.hi[1] < 0.2 and part.size[1] > 0.1 and part.size[1] < 0.2:
        return look("rubber")

    return look("black", rgb=(68, 69, 71))


def guardrail(part):
    if part.layer == CODES["wood"]:
        return look("orange", rgb=(176, 112, 44))

    if part.hi[1] < 0.09:
        return look("concrete", rgb=(136, 134, 128))

    if part.area > 1:
        return look("white", rgb=(188, 188, 183), floor=0.52, reach=0.09, dirt=0.12)

    if part.lum < 110 and part.area < 0.2:
        return look("steel")

    return look("white", rgb=(176, 177, 173), dirt=0.3, floor=0.06, reach=0.12)


def lamp(part):
    if part.layer == 0 or part.area > 0.6 and part.tris == 12:
        return look("banner")

    if part.hi[1] < 0.13:
        return look("concrete", rgb=(134, 132, 126))

    if part.lum > 185 and part.tris <= 12:
        return look("white", rgb=(224, 222, 212))

    if part.warm() > 1.35:
        return keep(part)

    return look("alloy", rgb=(152, 155, 156))


def lantern(part):
    if part.lo[1] > 0.42 or part.hi[1] < 0.06:
        return look("black", rgb=(44, 40, 38), layer="fabric", tile=(0.6, 0.6))

    if part.warm() < 1.4:
        return look("paper", rgb=(196, 186, 164), deep=0.72)

    if part.size[1] < 0.03:
        return look("paper", rgb=(118, 30, 24))

    return look("paper", rgb=(138, 42, 34), depth=0.26, deep=0.72)


def laundry(part):
    if part.area < 0.04 or part.size.max() > 1.0 and part.area < 0.5:
        return look("alloy", rgb=(154, 157, 158), layer="fabric" if part.layer == 14 else "paint")

    cloth = part.rgb + (part.rgb - part.lum) * 0.9
    cloth = cloth * (min(max(part.lum, 168), 200) / part.lum)

    return look("cloth", rgb=cloth, deep=0.8)


def meter(part):
    if part.layer == 16:
        return keep(part, rgb=(62, 74, 80))

    if part.hi[1] < 0.07:
        return look("steel", rgb=(84, 84, 82))

    if part.lum < 105 and part.area < 0.12:
        return look("steel", rgb=(70, 73, 75))

    if part.size[2] < 0.03 and part.area > 0.1:
        return look("enamel", rgb=(140, 141, 136))

    return look("enamel", rgb=(162, 161, 154))


def mirror(part):
    if part.layer == 0:
        return keep(part, rgb=(178, 190, 198), depth=0.6)

    if part.hi[1] < 0.07:
        return look("concrete")

    if part.lum > 160 and part.warm() < 1.25:
        return look("white", rgb=(208, 206, 198))

    if part.area < 0.02:
        return look("steel")

    return look("orange", rgb=(172, 82, 46))


def olive(part):
    if part.lo[1] > 0.4:
        return look("bark", rgb=(108, 90, 72))

    if part.layer == CODES["grain"]:
        return look("bark", rgb=(108, 90, 72))

    if part.size[1] < 0.1:
        return look("steel", rgb=(78, 76, 73), uv="keep")

    return look("grey_wood", rgb=(130, 108, 82), uv="keep", layer=None)


def planter(part):
    if part.layer == CODES["grain"]:
        return look("bark")

    if part.lo[1] > 0.35 and part.size[1] < 0.03 and part.area < 0.1:
        return look("soil", uv="keep")

    return look("cast", rgb=(156, 153, 145), uv="keep")


def pole(part):
    tall = part.size[1] > 5

    if tall:
        return look("concrete", rgb=(146, 144, 138), uv="keep", reach=0.6)

    if part.layer in (CODES["wood"], CODES["paint"]):
        band = 0.1 < part.size[1] < 0.4 and part.lo[1] < 2

        if band:
            return look("steel", rgb=(164, 132, 58) if part.lum > 135 else (52, 51, 49), uv="keep")

        return look("steel", rgb=(176, 154, 86), uv="keep")

    if part.size[2] > 5:
        return look("black", rgb=(48, 48, 50), uv="keep", layer="paint")

    if part.size[1] > 0.4 and part.size[0] > 0.25 and part.lo[1] > 5:
        return look("zinc", rgb=(140, 144, 145), uv="keep")

    if part.lum < 90:
        return look("black", rgb=(58, 58, 60), uv="keep", layer="paint")

    return look("zinc", rgb=(148, 151, 152), uv="keep", layer="paint")


def postbox(part):
    if part.hi[1] < 0.07:
        return look("concrete", rgb=(118, 116, 110))

    if part.lum > 95 and part.warm() < 1.35:
        return look("white", rgb=(214, 210, 198))

    if part.warm() < 1.25 and part.lum < 90:
        return look("black")

    return look("red", rgb=(132, 35, 30) if part.lo[1] > 0.4 else (106, 32, 27))


def potted(part):
    if part.lo[1] > 0.45 or part.layer == CODES["grain"]:
        return look("bark", rgb=(104, 84, 66))

    return look("steel", rgb=(88, 90, 90) if part.lo[1] < 0.3 else (112, 114, 113), uv="keep")


def ramen(part):
    if part.layer in (16, 46):
        return keep(part, rgb=(170, 66, 34) if part.layer == 16 else (206, 196, 172), depth=0.4)

    if part.layer == 6:
        return look("steel", rgb=(118, 119, 117), layer=None, uv="keep")

    if part.layer == CODES["paint"]:
        return keep(part, rgb=tone(part, 0))

    if part.lum > 160:
        return look("oak", rgb=(158, 119, 80))

    return look("cedar", rgb=(118, 82, 55))


def rock(part):
    def moss(mesh, mask, owner, value):
        y = mesh.pos[mask, 1]
        up = np.clip(mesh.normal[mask, 1], 0, 1)
        k = (np.exp(-(y / 0.12) ** 1.4) * 0.5)[:, None]
        level = (value @ LUMA / 130)[:, None]

        return value * (1 + 0.07 * up)[:, None] + k * (np.array([88, 94, 62]) * level - value)

    return look("boulder", paint=moss, dirt=0.0, deep=0.78)


def shutter(part):
    if part.layer == CODES["paint"] and part.area < 5 and part.hi[1] < 0.13 and part.lo[1] < 0.01:
        return look("steel", rgb=(74, 73, 71))

    if part.area > 5 and part.hi[1] < 2.3 or part.layer == 12:
        return look("steel", rgb=(126, 127, 125), uv="keep", layer=None, dirt=0.3, reach=0.3, depth=0.26)

    if part.lo[1] > 2.1:
        return look("alloy", rgb=(140, 140, 135), uv="keep")

    if part.lum < 80:
        return look("steel", rgb=(70, 71, 72), uv="keep")

    return look("zinc", rgb=(134, 135, 132), uv="keep")


def signal(part):
    if part.layer == 0:
        return keep(part, rgb=tone(part, 0))

    if part.warm() > 1.3 or part.warm() < 0.8 or part.rgb[1] > part.rgb[0] * 1.15:
        return keep(part, rgb=tone(part, 0))

    if part.hi[1] < 0.11:
        return look("concrete", rgb=(136, 134, 128))

    if part.lum < 85:
        return look("black", rgb=(52, 54, 56))

    return look("alloy", rgb=(154, 157, 158))


def stonefence(part):
    if part.hi[1] < 0.36:
        return look("cast", rgb=(142, 139, 131), dirt=0.24)

    return look("cast", rgb=(160, 157, 148))


def toolshed(part):
    if part.lo[1] > 2.1 or part.area > 8 and part.area < 10:
        return look("steel", rgb=(122, 128, 132), uv="keep", layer=None)

    if part.lum < 48:
        return look("steel", rgb=(92, 94, 96), uv="keep", layer=None)

    return look("steel", rgb=(114, 121, 125), uv="keep", layer=None, dirt=0.24, floor=0.12)


def wheelie(part):
    if part.layer == 16:
        return keep(part)

    if part.hi[1] < 0.21 and part.size[2] < 0.25:
        return look("rubber")

    if part.lo[1] > 0.97:
        return look("plastic", rgb=(46, 74, 88))

    if part.warm() < 1.15 and part.lum < 75 and part.area < 0.1:
        return look("plastic", rgb=(48, 52, 52))

    if part.lo[2] > 0.28 and part.size[1] > 0.25:
        return look("plastic", rgb=(148, 148, 140))

    return look("plastic")


def awning(part):
    if part.lum < 90 and part.warm() < 1.25:
        return look("black", rgb=(58, 59, 61), layer="fabric")

    return keep(part, stripes=True, layer="fabric")


def plain(part):
    return keep(part, own=True)


RECIPES = {
    "ac": ac, "awning": awning, "barrow": barrow, "bed": bed, "bench": bench, "bikerack": bikerack, "bin": bin_,
    "blockwall": blockwall, "bamboo": plain, "compost": compost, "cone": cone, "crate": crate,
    "drum": drum, "firewood": firewood, "greenhouse": greenhouse, "grill": grill, "guardrail": guardrail,
    "lamp": lamp, "lantern": lantern, "laundry": laundry, "meter": meter, "mirror": mirror,
    "olive": olive, "planter": planter, "pole": pole, "postbox": postbox, "potted": potted,
    "ramen": ramen, "rock": rock, "shutter": shutter, "signal": signal, "stonefence": stonefence,
    "toolshed": toolshed, "wheelie": wheelie,
}


def stripes(mesh, part, value):
    rgb = mesh.rgb[part.mask]
    red = (rgb[:, 0] > 1.55 * rgb[:, 2]) & (rgb[:, 0] > 60)
    lum = rgb @ LUMA
    base = np.where(red[:, None], np.array([164.0, 42, 38]), np.array([210.0, 204, 192]))
    ref = np.where(red, max(np.percentile(lum[red], 80), 10) if red.any() else 1, max(np.percentile(lum[~red], 80), 10) if (~red).any() else 1)

    return base * np.clip((lum / ref).clip(0.1, 1.3) ** 0.3, 0.55, 1.06)[:, None]


def ends_of(mesh, name, axis, part_of, found, looks, layer, rgb):
    if name != "firewood":
        return

    for part, item in zip(found, looks):
        if item["layer"] != "grain" or item["rgb"] != MATERIALS["bark"][0]:
            continue

        mask = (part_of == part.index) & (np.abs(mesh.normal[:, 2]) > 0.9) & (axis == 2)

        if mask.any():
            tint = np.array(MATERIALS["ends"][0]) * (0.86 + 0.26 * part.luck[4]) * (1 + 0.05 * (2 * part.luck[5] - 1) * np.array([1, 0, -1.4]))
            layer[mask] = CODES["ends"]
            rgb[mask] = tint * (0.72 + 0.28 * np.clip(part.mid[1] / 0.7, 0, 1))


def ends_uv(mesh, part_of, found, own, uv):
    for part in found:
        mask = (own == CODES["ends"]) & (part_of == part.index)

        if mask.any():
            disc = DISCS[int(part.luck[0] * 4) % 4]
            turn = part.luck[1] * 6.283
            local = (mesh.pos[mask][:, :2] - part.mid[:2]) / (max(part.size[0], part.size[1]) / 2) * 0.172
            spin = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
            uv[mask] = disc + local @ spin.T


def settle(mesh, layer, original):
    chart = joined(np.arange(len(mesh.pos)), mesh.tri)

    for value in np.unique(chart[mesh.tri][np.ptp(layer[mesh.tri], axis=1) > 0]) if len(mesh.tri) else []:
        mask = chart == value
        layer[mask] = np.bincount(layer[mask]).argmax()


def nearest(model, first):
    if len(model.pos) == len(first.pos) and np.array_equal(model.pos, first.pos):
        return np.arange(len(first.pos))

    here = np.column_stack((model.pos, model.normal * 0.05, model.rgb * 0.00008)).astype(np.float32)
    there = np.column_stack((first.pos, first.normal * 0.05, first.rgb * 0.00008)).astype(np.float32)
    size = (there**2).sum(1)

    return np.concatenate([np.argmin(size - 2 * block @ there.T, axis=1) for block in np.array_split(here, len(here) // 512 + 1)])


def mend_lantern(mesh):
    ids = welded(mesh)
    body = max(parts(mesh)[0], key=lambda part: part.area)
    faces = ids[mesh.tri[body.mask[mesh.tri[:, 0]]]]
    edges = np.sort(faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    pairs, counts = np.unique(edges, axis=0, return_counts=True)
    loop = np.isin(ids, pairs[counts == 1]) & body.mask
    x, y, z = mesh.pos.T
    loop &= (z > 0.05) & (y > 0.09) & (y < 0.39)
    side = loop & (y > 0.13) & (y < 0.35)
    rim = loop & ~side
    radius = np.hypot(x, z)
    away = np.where(rim & (np.abs(x) > 0.07), 0.5, 1.0)
    x = np.where(side, np.sign(x) * 0.06, np.where(rim, x * np.where(away < 1, 0.86, 1.0), x))
    lift = np.where(y < 0.24, 0.145, 0.335)
    y = np.where(rim, y + (lift - y) * away, y)
    radius = np.where(rim, radius + (0.153 - radius) * away, radius)
    moved = np.column_stack((x, y, np.sqrt(np.maximum(radius**2 - x**2, 0))))
    mesh.point[loop] = moved[loop] / mesh.scale
    mesh.pos[loop] = moved[loop]


def solid_mesh(kit):
    for mesh in kit.meshes:
        if len(kit.meshes) == 1 or (mesh.layer < 60).any():
            return mesh

    return None


def dress(name, source, output):
    recipe = RECIPES[name]
    kit = Kit(source / f"{name}.glb")
    first = solid_mesh(kit)
    found, owner = parts(first)
    looks = [recipe(part) for part in found]
    rgb = shade(first, found, looks)

    for part, item in zip(found, looks):
        if item.get("stripes"):
            rgb[part.mask] = stripes(first, part, None)

    codes = np.array([part.layer if item["layer"] is None else CODES[item["layer"]] for part, item in zip(found, looks)])
    layer = codes[owner]
    untouched = np.array([item["layer"] is None for item in looks])[owner]
    layer[untouched] = first.layer[untouched]
    final = rgb.copy()
    ends_of(first, name, main_axis(first), owner, found, looks, layer, final)

    for path in [source / f"{name}.glb", *sorted(source.glob(f"{name}.lod*.glb"))]:
        copy = Kit(path)
        mesh = solid_mesh(copy)

        if mesh is None:
            (output / path.name).write_bytes(copy.data)
            continue

        pick = nearest(mesh, first)
        own = layer[pick].copy()
        kept = untouched[pick]
        own[kept] = mesh.layer[kept]
        bare = mesh.layer >= 64
        own[bare] = mesh.layer[bare]

        if mesh.uv is None:
            own = mesh.layer.copy()
        else:
            settle(mesh, own, mesh.layer)

            if mesh.uv.dtype.kind == "f":
                uv = project(mesh, main_axis(mesh), owner[pick], found, looks)
                free = ~np.isnan(uv[:, 0]) & (own < 64)

                if name == "firewood":
                    ends_uv(mesh, owner[pick], found, own, uv)

                mesh.uv[free] = np.rint(uv[free] * 512) / 512

        if path.name == "lantern.glb":
            mend_lantern(mesh)

        mesh.store(final[pick], own)
        (output / path.name).write_bytes(copy.data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", default="")
    args = parser.parse_args()

    if args.source.resolve() == args.output.resolve():
        parser.error("source and output must differ")

    args.output.mkdir(parents=True, exist_ok=True)

    for name in args.only.split(",") if args.only else RECIPES:
        dress(name, args.source, args.output)


if __name__ == "__main__":
    main()
