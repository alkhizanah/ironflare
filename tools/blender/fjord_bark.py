"""Reorient the Fjord snag tubes without changing their leafless silhouette.

Run with the source and staged forest kit directories, in that order. The
simplifier retained pairs of opposite faces in both reduced meshes. Leave
those alone so branches stay visible from either side.
"""

import json
from pathlib import Path
import struct
import sys

import numpy as np


def repair(src):
    raw = bytearray(src.read_bytes())
    end = 20 + struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:end])
    (primitive,) = doc["meshes"][0]["primitives"]
    assert doc["materials"][primitive["material"]]["name"] == "bark"

    def stream(i):
        desc = doc["accessors"][i]
        buf = doc["bufferViews"][desc["bufferView"]]
        offset = end + 8 + buf.get("byteOffset", 0) + desc.get("byteOffset", 0)
        typ = {5123: "<u2", 5125: "<u4", 5126: "<f4"}[desc["componentType"]]
        width = {"SCALAR": 1, "VEC3": 3}[desc["type"]]
        assert (
            buf.get("byteStride", np.dtype(typ).itemsize * width)
            == np.dtype(typ).itemsize * width
        )
        return np.ndarray((desc["count"], width), typ, raw, offset)

    ix = stream(primitive["indices"]).reshape(-1, 3)
    pos, normals = [
        stream(primitive["attributes"][k]).astype(float) for k in ("POSITION", "NORMAL")
    ]
    bottom = pos[:, 1] < 0.0001
    assert bottom.sum() >= 4
    assert np.median(np.sum(pos[bottom] * normals[bottom], axis=1)) > 0.1
    _, weld = np.unique(pos.round(6), axis=0, return_inverse=True)
    tri = np.sort(weld.ravel()[ix], axis=1)
    _, faces, count = np.unique(tri, axis=0, return_inverse=True, return_counts=True)
    single = count[faces.ravel()] == 1

    def orientation():
        a, b, c = pos[ix[single]].transpose(1, 0, 2)
        face = np.cross(b - a, c - a)
        return np.sum(face * normals[ix[single]].mean(axis=1), axis=1).sum()

    before = orientation()
    assert before < 0, "Unexpected orientation or already repaired"
    ix[single] = ix[single][:, [0, 2, 1]]
    assert np.isclose(orientation(), -before)
    print(
        src.name,
        int(single.sum()),
        "single faces,",
        int((~single).sum()),
        "paired faces retained",
    )
    return raw


if __name__ == "__main__":
    source, stage = map(Path, sys.argv[1:])
    assert source.resolve() != stage.resolve()
    stage.mkdir(parents=True, exist_ok=True)
    for suffix in ("", ".lod1", ".lod2"):
        name = "dead" + suffix + ".glb"
        (stage / name).write_bytes(repair(source / name))
