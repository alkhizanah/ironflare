"""Pull the thin facade fittings of the island houses back inside the wall plane.

python3 tools/blender/islandkit/seat.py SOURCE_FOLDER OUTPUT_FOLDER [NAME ...]

Small boxes that stick 2.14 to 2.15 m out of a house centre are seated at 2.1385 m
so their rim no longer flickers against the wall. Running it twice changes nothing.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

WALL = 2.14
SEAT = 2.1385
RIM = 2.1495
NAMES = ("cube1", "cube1b", "cube1c", "cube1p", "cube2", "cube2b", "cube2c", "cube3", "dome1", "dome2", "cave1", "boathouse")


def stream(doc, data, base, index):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    kind = {5122: np.int16, 5123: np.uint16, 5125: np.uint32}[accessor["componentType"]]
    width = {"SCALAR": 1, "VEC3": 3}[accessor["type"]]
    size = np.dtype(kind).itemsize * width
    stride = view.get("byteStride", size)
    offset = base + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    at = offset + np.arange(accessor["count"])[:, None] * stride + np.arange(size)[None]

    return at, np.frombuffer(bytes(data), np.uint8)[at].reshape(-1).view(kind).reshape(-1, width).astype(float)


def parts(points, triangles):
    key = {}
    weld = np.array([key.setdefault(tuple(v), len(key)) for v in points.astype(int)])
    parent = list(range(len(key)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]

        return a

    for triangle in triangles:
        a, b, c = (find(weld[k]) for k in triangle)
        parent[b] = a
        parent[find(c)] = a

    return np.array([find(k) for k in weld])


def seat(source, target):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    scale = doc["nodes"][0]["scale"][0]
    primitive = doc["meshes"][0]["primitives"][0]
    at, points = stream(doc, data, 28 + length, primitive["attributes"]["POSITION"])
    _, index = stream(doc, data, 28 + length, primitive["indices"])
    metres = points * scale
    group = parts(points, index.astype(int).reshape(-1, 3))
    moved = points.copy()
    boxes = 0

    for label in np.unique(group):
        member = np.where(group == label)[0]

        for axis in (0, 2):
            for side in (-1, 1):
                reach = metres[member, axis] * side

                if reach.min() < 2.0 or reach.min() > WALL - 0.0005 or reach.max() < 2.15:
                    continue

                ring = (reach > WALL + 0.0005) & (reach <= RIM)

                if not ring.any():
                    continue

                boxes += 1
                moved[member[ring], axis] = round(side * SEAT / scale)

    out = np.frombuffer(bytes(data), np.uint8).copy()
    out[at] = moved.astype(np.int16).view(np.uint8).reshape(at.shape)
    target.write_bytes(out.tobytes())
    print(source.name, "boxes", boxes, "moved", round(float(np.abs(moved - points).max() * scale), 4))


def main():
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    for name in sys.argv[3:] or NAMES:
        for path in sorted([source / f"{name}.glb", *source.glob(f"{name}.lod*.glb")]):
            if path.exists():
                seat(path, out / path.name)


if __name__ == "__main__":
    main()
