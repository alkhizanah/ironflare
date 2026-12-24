import json
import struct
import sys
from pathlib import Path

import numpy as np

DEEP = np.array([30, 56, 38.0])
TIP = np.array([78, 114, 68.0])
SNOW = np.array([236, 246, 255.0])
FORMAT = {5126: ("<f4", 4), 5121: ("u1", 1), 5123: ("<u2", 2), 5125: ("<u4", 4)}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def smooth(low, high, value):
    u = np.clip((value - low) / (high - low), 0, 1)

    return u * u * (3 - 2 * u)


def read(scene, blob, base, slot):
    accessor = scene["accessors"][slot]
    view = scene["bufferViews"][accessor["bufferView"]]
    kind, size = FORMAT[accessor["componentType"]]
    row = WIDTH[accessor["type"]] * size
    stride = view.get("byteStride") or row
    start = base + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    count = accessor["count"]
    raw = np.frombuffer(bytes(blob[start:start + stride * count]).ljust(stride * count, b"\0"), np.uint8).reshape(count, stride)

    return np.frombuffer(raw[:, :row].tobytes(), kind).reshape(count, -1), start, stride


def cards(index, count, position):
    parent = list(range(count))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]

        return a

    seen = {}

    for a, b, c in index.reshape(-1, 3).tolist():
        parent[find(b)] = find(a)
        parent[find(c)] = find(a)

    for k, spot in enumerate(map(tuple, position.round(3).tolist())):
        if spot in seen:
            parent[find(k)] = find(seen[spot])
        else:
            seen[spot] = k

    return np.array([find(k) for k in range(count)])


def frosted(position, index):
    group = cards(index, len(position), position)
    centre = position[:, [0, 2]].mean(0)
    reach = np.hypot(position[:, 0] - centre[0], position[:, 2] - centre[1])
    top = position[:, 1].max()
    level = position[:, 1] / top
    shell = np.maximum(0.12, 1.02 - level) * np.percentile(reach, 98)
    outer = np.clip(reach / shell, 0, 1)
    colour = np.zeros((len(position), 3))

    for card in np.unique(group):
        at = group == card
        y = position[at, 1]
        spot = position[at].mean(0)
        luck = np.modf(abs(np.sin(spot @ np.array([12.99, 78.23, 37.72])) * 43758.5))[0]
        span = max(y.max() - y.min(), 0.12 * top / 6)
        rise = (y - y.min()) / span
        load = smooth(0.3 + 0.5 * luck * luck, 0.6 + 0.5 * luck * luck, rise + 0.1 * (outer[at] - 0.5))
        needle = DEEP + (TIP - DEEP) * np.clip(0.95 * outer[at] ** 2 + 0.25 * (rise - 0.5) + 0.12 * (luck - 0.5), 0, 1)[:, None]
        colour[at] = needle * (1 - load)[:, None] + SNOW * load[:, None]

    return colour


def main(source, out):
    for tree in ("spruce", "pine", "pines"):
        for level in ("", ".lod1", ".lod2"):
            path = source / f"{tree}{level}.glb"
            blob = bytearray(path.read_bytes())
            size = struct.unpack("<I", blob[12:16])[0]
            scene = json.loads(blob[20:20 + size])
            base = 28 + size
            done = 0

            for mesh in scene["meshes"]:
                for part in mesh["primitives"]:
                    old, start, stride = read(scene, blob, base, part["attributes"]["COLOR_0"])

                    if (old[:, 1].astype(float) - old[:, 2] > 20).mean() < 0.05:
                        continue

                    position = read(scene, blob, base, part["attributes"]["POSITION"])[0]
                    index = read(scene, blob, base, part["indices"])[0].ravel()
                    new = np.uint8(np.clip(frosted(position, index), 0, 255) + 0.5)
                    done += len(new)

                    for channel in range(3):
                        for k, value in enumerate(new[:, channel].tolist()):
                            blob[start + k * stride + channel] = value

            (out / path.name).write_bytes(blob)
            print(path.name, done, len(blob))


main(Path(sys.argv[1]), Path(sys.argv[2]))
