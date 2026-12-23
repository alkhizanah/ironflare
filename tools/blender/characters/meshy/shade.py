import json
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
RAYS = 96
NEAR, FAR = 0.004, 0.32


class Model:
    def __init__(self, path):
        self.path = path
        raw = path.read_bytes()
        size = struct.unpack("<I", raw[12:16])[0]
        self.doc, self.start = json.loads(raw[20:20 + size]), 28 + size
        self.raw = bytearray(raw)
        self.primitive = self.doc["meshes"][0]["primitives"][0]

    def view(self, index):
        a = self.doc["accessors"][index]
        v = self.doc["bufferViews"][a["bufferView"]]
        kind = np.dtype(TYPES[a["componentType"]])
        width = WIDTH[a["type"]]
        at = self.start + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = v.get("byteStride", kind.itemsize * width)

        return np.ndarray((a["count"], width), kind, self.raw, at, (stride, kind.itemsize))

    def attribute(self, name):
        return self.view(self.primitive["attributes"][name])


def sphere(count):
    i = np.arange(count) + 0.5
    z = 1 - i / count
    r = np.sqrt(1 - z * z)
    a = i * 2.399963

    return np.stack((r * np.cos(a), r * np.sin(a), z), 1)


def occlusion(points, normals, triangles):
    tree = BVHTree.FromPolygons([Vector(p) for p in points], [tuple(map(int, t)) for t in triangles])
    spots, back = np.unique(np.round(points, 4), axis=0, return_inverse=True)
    back = back.ravel()
    mean = np.zeros_like(spots)
    np.add.at(mean, back, normals)
    mean /= np.maximum(np.linalg.norm(mean, axis=1, keepdims=True), 1e-6)
    rays = sphere(RAYS)
    out = np.empty(len(spots))

    for k, (p, n) in enumerate(zip(spots, mean)):
        side = np.cross(n, (1, 0, 0) if abs(n[0]) < 0.9 else (0, 1, 0))
        side /= np.linalg.norm(side) + 1e-9
        world = rays @ np.stack((side, np.cross(n, side), n))
        origin = Vector(p + n * NEAR)
        blocked = 0.0

        for d, w in zip(world, rays[:, 2]):
            hit = tree.ray_cast(origin, Vector(d), FAR)

            if hit[0] is not None:
                blocked += w * (1 - hit[3] / FAR)

        out[k] = 1 - blocked / rays[:, 2].sum()

    return spots, out, back


def smooth(values, back, triangles):
    a = back[triangles]
    edges = np.concatenate((a[:, [0, 1]], a[:, [1, 2]], a[:, [2, 0]]))
    total, count = values.copy(), np.ones(len(values))

    for x, y in ((0, 1), (1, 0)):
        np.add.at(total, edges[:, x], values[edges[:, y]])
        np.add.at(count, edges[:, x], 1)

    return total / count


def main():
    source, name, target, depth = Path(sys.argv[-4]), sys.argv[-3], Path(sys.argv[-2]), float(sys.argv[-1])
    base = Model(source / f"{name}.glb")
    triangles = base.view(base.primitive["indices"]).astype(int).reshape(-1, 3)
    spots, open_sky, back = occlusion(base.attribute("POSITION").astype(float), base.attribute("NORMAL").astype(float), triangles)
    open_sky = smooth(open_sky, back, triangles)
    shade = np.clip(open_sky / np.percentile(open_sky, 85), 0, 1) ** depth
    print(name, "shade 5/25/50", np.percentile(shade, [5, 25, 50]).round(2), flush=True)
    tree = KDTree(len(spots))

    for i, p in enumerate(spots):
        tree.insert(p, i)

    tree.balance()

    for path in sorted(source.glob(f"{name}*.glb")):
        if path.name.split(".")[0] != name:
            continue

        model = Model(path)
        colour = model.attribute("COLOR_0")
        points = model.attribute("POSITION").astype(float)
        near = [tree.find_n(p, 3) for p in points]
        value = np.array([sum(shade[i] / (d + 0.002) for _, i, d in n) / sum(1 / (d + 0.002) for _, _, d in n) for n in near])
        top = 65535 if colour.dtype == np.dtype("<u2") else 255 if colour.dtype == np.dtype("u1") else 1.0
        tone = value[:, None] ** np.array([0.92, 1.0, 1.02])
        colour[:, :3] = np.clip(tone, 0, 1) * top
        (target / path.name).write_bytes(model.raw)


main()
