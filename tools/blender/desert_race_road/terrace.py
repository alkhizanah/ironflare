"""Cut horizontal ledges into the procedural bend rocks by moving their vertices.

    python3 terrace.py <source directory> <output directory>

Only positions, normals and vertex colours change. Vertex and triangle counts
stay as they are and every point moves inward, so the outline never grows.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

KINDS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
TOP = {5120: 127, 5121: 255, 5122: 32767, 5123: 65535, 5126: 1}
FORMS = {"bend_cliff": (1.45, 0.88), "bend_shelf": (0.92, 0.60), "bend_block": (0.40, 0.11)}


def view(doc, data, index):
    entry = doc["accessors"][index]
    page = doc["bufferViews"][entry["bufferView"]]
    kind = np.dtype(KINDS[entry["componentType"]])
    width = WIDTH[entry["type"]]
    start = page.get("byteOffset", 0) + entry.get("byteOffset", 0)
    stride = page.get("byteStride", kind.itemsize * width)

    return np.ndarray((entry["count"], width), kind, data, start, (stride, kind.itemsize)), entry


def smooth(low, high, value):
    k = np.clip((value - low) / (high - low), 0, 1)

    return k * k * (3 - 2 * k)


def carve(points, sides, bed, depth, floor):
    sway = 0.16 * np.sin(points[:, 0] * 0.52 + 1.3) + 0.10 * np.sin(points[:, 2] * 0.9 - 0.7)
    level = (points[:, 1] - floor) / bed + sway
    base = np.floor(level)
    part = level - base
    rest = np.where(part < 0.5, 0.5 * (part * 2) ** 1.9, 1 - 0.5 * ((1 - part) * 2) ** 1.9)
    deep = 0.62 + 0.38 * np.sin(base * 2.4 + 0.8)
    under = (1 - smooth(0.06, 0.34, part)) * deep
    set_back = smooth(0.86, 1.0, part) * 0.30
    moved = points.copy()
    moved[:, 1] += (rest - part) * bed * 0.80
    moved[:, [0, 2]] -= sides * (depth * np.maximum(under, set_back))[:, None]

    return moved, part, under


def reshape(source, target, name):
    raw = bytearray(source.read_bytes())
    size = struct.unpack("<I", raw[12:16])[0]
    doc = json.loads(raw[20:20 + size])
    data = memoryview(raw)[28 + size:]
    bed, depth = FORMS[name]

    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            place, entry = view(doc, data, prim["attributes"]["POSITION"])
            normal, face = view(doc, data, prim["attributes"]["NORMAL"])
            tint, shade = view(doc, data, prim["attributes"]["COLOR_0"])
            faces, _ = view(doc, data, prim["indices"])
            points = place.astype(float)
            facing = normal.astype(float) / TOP[face["componentType"]]
            _, same = np.unique(np.round(points, 4), axis=0, return_inverse=True)
            same = same.ravel()
            joined = np.zeros((same.max() + 1, 3))
            np.add.at(joined, same, facing)
            sides = joined[same][:, [0, 2]]
            sides /= np.maximum(np.linalg.norm(sides, axis=1, keepdims=True), 1e-6)
            steep = 1 - smooth(0.72, 0.95, np.abs(facing[:, 1]))
            steep = (np.bincount(same, steep) / np.bincount(same))[same]
            moved, part, under = carve(points, sides * steep[:, None], bed, depth, points[:, 1].min())
            moved[:, 1] = np.clip(moved[:, 1], points[:, 1].min(), points[:, 1].max())
            moved[:, 0] = np.clip(moved[:, 0], points[:, 0].min(), points[:, 0].max())
            moved[:, 2] = np.clip(moved[:, 2], points[:, 2].min(), points[:, 2].max())
            tris = faces.astype(int).reshape(-1, 3)
            old = np.cross(points[tris[:, 1]] - points[tris[:, 0]], points[tris[:, 2]] - points[tris[:, 0]])
            new = np.cross(moved[tris[:, 1]] - moved[tris[:, 0]], moved[tris[:, 2]] - moved[tris[:, 0]])
            before, after = np.zeros_like(points), np.zeros_like(points)

            for corner in range(3):
                np.add.at(before, tris[:, corner], old)
                np.add.at(after, tris[:, corner], new)

            before /= np.maximum(np.linalg.norm(before, axis=1, keepdims=True), 1e-9)
            after /= np.maximum(np.linalg.norm(after, axis=1, keepdims=True), 1e-9)
            turned = facing + (after - before)
            turned /= np.maximum(np.linalg.norm(turned, axis=1, keepdims=True), 1e-9)
            flips = ((old * new).sum(1) < 0).mean()
            lip = smooth(0.62, 0.86, part) * (1 - smooth(0.97, 1.0, part))
            tone = 1.04 * (1 + 0.24 * lip * steep) * (1 - 0.62 * under * steep) * (1 - 0.14 * smooth(0.5, 0.9, turned[:, 1]))
            place[:] = moved
            normal[:] = turned if face["componentType"] == 5126 else np.round(turned * TOP[face["componentType"]])
            top = TOP[shade["componentType"]]
            colour = tint[:, :3].astype(float) / top * tone[:, None]
            tint[:, :3] = np.clip(colour, 0, 1) * top
            print(target.name, len(points), len(tris), "flipped %.3f" % flips, "tone %.2f" % tone.mean())

    target.write_bytes(raw)


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])

    for name in FORMS:
        for tail in ("", ".lod1", ".lod2"):
            reshape(source / f"{name}{tail}.glb", target / f"{name}{tail}.glb", name)


if __name__ == "__main__":
    main()
