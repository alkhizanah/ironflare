import argparse
import ctypes
import glob
import io
import json
import os
import re
import struct
import subprocess

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "../../src/client/assets/cars")
BUILT = os.path.expanduser(os.environ.get("CREASE_LIB", "~/.cache/battle/libcrease.so"))
KIND = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
BODIES = ["body", "body.lod1", "body.lod2", "body.lod3"]
WHEELS = ["wheel", "wheelR", "wheel.far", "wheelR.far", "fork"]


def library():
    source = os.path.join(HERE, "crease.c")

    if not os.path.exists(BUILT) or os.path.getmtime(BUILT) < os.path.getmtime(source):
        os.makedirs(os.path.dirname(BUILT), exist_ok=True)
        subprocess.run(["cc", "-O3", "-ffast-math", "-fopenmp", "-shared", "-fPIC", source, "-o", BUILT, "-lm"], check=True)

    return ctypes.CDLL(BUILT)


def crease(pos, tris, at, nrm, reach, rays=192, lift=0.004):
    f = np.ctypeslib.ndpointer(np.float32, flags="C")
    i = np.ctypeslib.ndpointer(np.int32, flags="C")
    fn = library().crease
    fn.argtypes = [f, i, ctypes.c_int, f, f, ctypes.c_int, ctypes.c_int, ctypes.c_float, ctypes.c_float, f]
    out = np.zeros(len(at), np.float32)
    fn(np.ascontiguousarray(pos, np.float32), np.ascontiguousarray(tris, np.int32), len(tris), np.ascontiguousarray(at, np.float32), np.ascontiguousarray(nrm, np.float32), len(at), rays, reach, lift, out)

    return out


class Glb:
    def __init__(self, path):
        self.path = path
        raw = open(path, "rb").read()
        size = struct.unpack("<I", raw[12:16])[0]
        self.head = raw[:20 + size + 8]
        self.doc = json.loads(raw[20:20 + size])
        self.data = bytearray(raw[20 + size + 8:])

    def view(self, index):
        acc = self.doc["accessors"][index]
        view = self.doc["bufferViews"][acc["bufferView"]]
        kind = np.dtype(KIND[acc["componentType"]])
        width = WIDTH[acc["type"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride") or kind.itemsize * width

        return np.ndarray((acc["count"], width), kind, self.data, start, (stride, kind.itemsize))

    def parts(self):
        for mesh in self.doc["meshes"]:
            for prim in mesh["primitives"]:
                a = prim["attributes"]

                yield prim["material"], self.view(a["POSITION"]), self.view(a["NORMAL"]), self.view(a["TEXCOORD_0"]), self.view(a["COLOR_0"]) if "COLOR_0" in a else None, self.view(prim["indices"]).reshape(-1, 3).astype(np.int32)

    def texture(self, material):
        mat = self.doc["materials"][material].get("pbrMetallicRoughness", {})
        factor = np.array(mat.get("baseColorFactor", [1, 1, 1, 1])[:3])

        if "baseColorTexture" not in mat:
            return None, factor

        image = self.doc["images"][self.doc["textures"][mat["baseColorTexture"]["index"]]["source"]]
        view = self.doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)

        return np.asarray(Image.open(io.BytesIO(bytes(self.data[start:start + view["byteLength"]]))).convert("RGB")) / 255, factor

    def weld(self):
        fresh = {}
        saved = 0

        for mesh in self.doc["meshes"]:
            for prim in mesh["primitives"]:
                names = sorted(prim["attributes"])
                arrays = [self.view(prim["attributes"][k]) for k in names]
                rows = np.concatenate([np.ascontiguousarray(a).view(np.uint8).reshape(len(a), -1) for a in arrays], 1)
                _, first, back = np.unique(rows, axis=0, return_index=True, return_inverse=True)
                order = np.argsort(first)
                place = np.empty(len(order), np.int64)
                place[order] = np.arange(len(order))
                saved += len(rows) - len(first)

                for name, array in zip(names, arrays):
                    fresh[prim["attributes"][name]] = np.ascontiguousarray(array[first[order]])

                index = self.view(prim["indices"])
                fresh[prim["indices"]] = place[back.reshape(-1)[index.reshape(-1)]].astype(index.dtype).reshape(-1, 1)

        if saved * 10 < sum(len(a) for a in fresh.values()) / 5:
            return 0

        owners = {self.doc["accessors"][a]["bufferView"]: a for a in fresh}

        if len(owners) != len(fresh):
            return 0

        packed = bytearray()

        for i, view in enumerate(self.doc["bufferViews"]):
            start = view.get("byteOffset", 0)
            part = fresh[owners[i]].tobytes() if i in owners else bytes(self.data[start:start + view["byteLength"]])
            packed += b"\0" * (-len(packed) % 4)
            view["byteOffset"] = len(packed)
            view["byteLength"] = len(part)
            packed += part

        for a, array in fresh.items():
            self.doc["accessors"][a]["count"] = len(array)
            self.doc["accessors"][a].pop("byteOffset", None)

        packed += b"\0" * (-len(packed) % 4)
        self.doc["buffers"][0]["byteLength"] = len(packed)
        text = json.dumps(self.doc, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        self.head = struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(packed)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(packed), b"BIN\0")
        self.data = packed

        return saved

    def save(self):
        with open(self.path, "wb") as f:
            f.write(self.head)
            f.write(self.data)


def solid(glb):
    pos, tris, base = [], [], 0

    for _, p, _, _, _, t in glb.parts():
        pos.append(p)
        tris.append(t + base)
        base += len(p)

    return np.concatenate(pos), np.concatenate(tris)


def colours(texture, factor, uv, tris):
    spots = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [2, 2, 1], [1, 2, 2], [2, 1, 2]], np.float64)
    spots /= spots.sum(1, keepdims=True)

    if texture is None:
        return np.broadcast_to(factor, (len(tris), len(spots), 3))

    at = np.einsum("sk,tkc->tsc", spots, uv[tris])
    h, w = texture.shape[:2]
    x = (np.mod(at[..., 0], 1) * w).astype(int) % w
    y = (np.mod(at[..., 1], 1) * h).astype(int) % h

    return texture[y, x] * factor


def pieces(p, tris):
    spot = np.unique(np.round(p, 3), axis=0, return_inverse=True)[1].reshape(-1)[tris]
    root = np.arange(spot.max() + 1)

    while True:
        low = root[spot].min(1)
        old = root.copy()

        for k in range(3):
            np.minimum.at(root, spot[:, k], low)

        root = root[root]

        if (root == old).all():
            break

    _, at, count = np.unique(root[spot[:, 0]], return_inverse=True, return_counts=True)

    return count[at.reshape(-1)]


def lamps(glb, material, p, uv, tris, rule):
    if "materials" in rule and material not in rule["materials"]:
        return np.zeros(len(tris), bool)

    if "names" in rule and not re.search(rule["names"], glb.doc["materials"][material].get("name", "")):
        return np.zeros(len(tris), bool)

    texture, factor = glb.texture(material)
    c = colours(texture, factor, uv, tris)
    ratio = rule.get("ratio", 2.0)
    red = (c[..., 0] > rule.get("bright", 0.3)) & (c[..., 0] > ratio * c[..., 1]) & (c[..., 0] > ratio * c[..., 2])
    corner = p[tris]
    centre = corner.mean(1)
    face = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-9)
    hit = np.ones(len(tris), bool) if rule.get("whole") else red.mean(1) >= rule.get("share", 0.4)

    if "pieces" in rule:
        hit &= pieces(p, tris) <= rule["pieces"]

    hit &= centre[:, 2] < rule["behind"]
    hit &= face[:, 2] < rule.get("facing", 0.35)
    low, high = rule.get("height", [0, 9])
    hit &= (centre[:, 1] > low) & (centre[:, 1] < high)
    inner, outer = rule.get("side", [0, 9])
    hit &= (abs(centre[:, 0]) >= inner) & (abs(centre[:, 0]) <= outer)

    return hit


def settled(around, p, unit, tris, reach):
    corner = p[tris]
    middle = corner.mean(1, keepdims=True)
    at = (corner * 0.62 + middle * 0.38).reshape(-1, 3)
    normal = unit[tris]
    normal = (normal * 0.62 + normal.mean(1, keepdims=True) * 0.38).reshape(-1, 3)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    size = np.linalg.norm(np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0]), axis=1) + 1e-9
    weight = np.repeat(size, 3)
    value = crease(*around, at, normal, reach)
    total = np.bincount(tris.reshape(-1), weight * value, len(p))

    return total / np.maximum(np.bincount(tris.reshape(-1), weight, len(p)), 1e-9)


def shade(folder, rules):
    name = os.path.basename(folder)
    rule = rules.get(name, {})
    body = Glb(os.path.join(folder, "body.glb"))
    pos, tris = solid(body)

    for part in BODIES + WHEELS:
        path = os.path.join(folder, part + ".glb")

        if not os.path.exists(path):
            continue

        glb = Glb(path)

        for *_, c, _ in glb.parts():
            if c is not None:
                c[:, 3] = 255

        merged = glb.weld()
        wheel = part in WHEELS
        around = solid(glb) if wheel else (pos, tris)
        lit = 0

        for material, p, n, uv, c, t in glb.parts():
            if c is None:
                continue

            unit = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            open_to = settled(around, p, unit, t, 0.16 if wheel else rule.get("reach", 0.55))
            level = np.clip((open_to - 0.06) / 0.62, 0, 1)
            level = level * level * (3 - 2 * level)
            c[:, 3] = np.round(255 * (0.25 + 0.75 * level))

            if wheel or not rule:
                continue

            for one in rule["lamps"]:
                hit = lamps(body, material, p, uv, t, one)
                c[np.unique(t[hit]), 3] = 0
                lit += int(hit.sum())

        glb.save()
        print(name, part, "lamp faces", lit, "merged vertices", merged)


def covers(folder, rule):
    path = os.path.join(folder, "glass.glb")

    if not os.path.exists(path) or not rule.get("lamps"):
        return

    spots = []

    for _, p, _, _, c, t in Glb(os.path.join(folder, "body.glb")).parts():
        if c is not None:
            spots.append(p[c[:, 3] == 0])

    spots = np.concatenate(spots)
    glb = Glb(path)
    found = 0

    for _, p, _, _, c, t in glb.parts():
        if c is None or not len(spots):
            continue

        c[:, 3] = 255
        centre = p[t].mean(1)
        near = np.sqrt(((centre[:, None] - spots[None]) ** 2).sum(2).min(1)) < 0.16
        near &= centre[:, 2] < rule["lamps"][0]["behind"]
        c[np.unique(t[near]), 3] = 0
        found += int(near.sum())

    glb.save()
    print(os.path.basename(folder), "lamp covers", found)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cars", nargs="*")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--rules", default=os.path.join(HERE, "lamps.json"))
    args = ap.parse_args()
    rules = json.load(open(args.rules))

    for car in args.cars or rules:
        shade(os.path.join(args.root, car), rules)
        covers(os.path.join(args.root, car), rules.get(car, {}))


if __name__ == "__main__":
    main()
