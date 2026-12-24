"""Point the second vine cell of the bougainvillea cards at the second flower cell.

python3 tools/blender/islandkit/flower_cards.py INPUT_FOLDER OUTPUT_FOLDER

Only texture coordinates change. Running it on an already changed model does nothing.
"""

import json
import struct
import sys
from pathlib import Path

NAMES = ("bougain.glb", "bougain.lod1.glb", "bougain.lod2.glb")


def recard(data):
    data = bytearray(data)
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    leaf = next(p for p in doc["meshes"][0]["primitives"] if doc["materials"][p["material"]]["name"] == "climber")
    accessor = doc["accessors"][leaf["attributes"]["TEXCOORD_0"]]
    view = doc["bufferViews"][accessor["bufferView"]]
    start = 28 + size + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    moved = 0

    for i in range(accessor["count"]):
        at = start + i * view.get("byteStride", 4)
        u = struct.unpack_from("<H", data, at)[0]

        if 0.25 < u / 65535 < 0.5:
            struct.pack_into("<H", data, at, u + 32768)
            moved += 1

    return bytes(data), moved, accessor["count"]


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)

    for name in NAMES:
        data, moved, count = recard((source / name).read_bytes())
        (target / name).write_bytes(data)
        print(name, moved, "of", count)


if __name__ == "__main__":
    main()
