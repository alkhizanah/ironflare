"""Extend post footings under sloped campsite terrain, including distant LODs.

Run after forest_relief.py with the input and output Forest kit directories.
The lowest of the eight spans has a measured 13.4 cm gap at its downhill
foot. Embed the posts 18 cm, leaving the wire height and lamp mounts alone.
"""

import json
import struct
import sys
from pathlib import Path


def seat(path, target):
    glb = path.read_bytes()
    size = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20 : 20 + size])
    data = bytearray(glb[28 + size :])
    (mesh,) = doc["meshes"]
    (piece,) = mesh["primitives"]
    pos = doc["accessors"][piece["attributes"]["POSITION"]]
    assert pos["type"] == "VEC3" and pos["componentType"] == 5126
    assert pos["min"][1] == 0
    view = doc["bufferViews"][pos["bufferView"]]
    start = view.get("byteOffset", 0) + pos.get("byteOffset", 0)
    posts = set()
    depth = -0.18
    for i in range(pos["count"]):
        at = start + i * view.get("byteStride", 12)
        x, y, z = struct.unpack_from("<3f", data, at)
        if y == 0:
            assert abs(x) > 2.4 and abs(z) < 0.11
            posts.add(x > 0)
            struct.pack_into("<f", data, at + 4, depth)
    assert len(posts) == 2
    pos["min"][1] = depth
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    header = struct.pack(
        "<4sIII4s", b"glTF", 2, 28 + len(meta) + len(data), len(meta), b"JSON"
    )
    target.write_bytes(header + meta + glb[20 + size : 28 + size] + data)


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    assert source.resolve() != output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for file in source.glob("lights.*glb"):
        seat(file, output / file.name)
