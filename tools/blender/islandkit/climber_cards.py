"""Fuller climber cards on the island kit. Grows existing cards about their centre.

python3 tools/blender/islandkit/climber_cards.py INPUT_KIT OUTPUT_KIT
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np

import trim_colours

GROW = {"bougain": 1.32, "cube1p": 1.32, "cube2c": 1.32}


def islands(faces, count):
    parent = np.arange(count)

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    for a, b, c in faces:
        parent[root(b)] = root(a)
        parent[root(c)] = root(a)
    groups = {}
    for i in np.unique(faces):
        groups.setdefault(root(i), []).append(i)

    return [np.array(g) for g in groups.values()]


def regrow(source, target):
    grow = GROW[source.name.split(".")[0]]
    blob = bytearray(source.read_bytes())
    size = struct.unpack("<I", blob[12:16])[0]
    doc = json.loads(blob[20 : 20 + size])
    base = 28 + size
    data = bytes(blob[base:])
    cards = 0
    for mesh in doc["meshes"]:
        for part in mesh["primitives"]:
            if doc["materials"][part.get("material", 0)].get("name") != "climber":
                continue
            slot = part["attributes"]["POSITION"]
            place = trim_colours.read(doc, data, slot).astype(float)
            faces = trim_colours.read(doc, data, part["indices"]).reshape(-1, 3).astype(int)
            low, high = np.array(doc["accessors"][slot]["min"]), np.array(doc["accessors"][slot]["max"])
            start, stride, kind, wide, _ = trim_colours.spans(doc, slot)
            _, weld = np.unique(place, axis=0, return_inverse=True)
            groups = islands(weld.ravel()[faces], weld.max() + 1)
            for group in groups:
                members = np.nonzero(np.isin(weld.ravel(), group))[0]
                middle = place[members].mean(0)
                moved = np.clip(middle + (place[members] - middle) * grow, low, high)
                for i, spot in zip(members, moved):
                    value = np.rint(spot) if kind.kind in "ui" else spot
                    at = base + start + i * stride
                    blob[at : at + kind.itemsize * wide] = value.astype(kind).tobytes()
                cards += 1
    target.write_bytes(bytes(blob))
    print(source.name, cards, "cards")


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)
    for name in GROW:
        for path in sorted(source.glob(f"{name}*.glb")):
            regrow(path, target / path.name)


if __name__ == "__main__":
    main()
