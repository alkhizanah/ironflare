"""Repair the inside-out bottom rail post on the Construction site offices.

Run with an input and output directory containing cabins.hd*.glb. --check
compares the repairs against existing outputs. LOD2 and far omit this post.
Only winding and shading normals change. Source vertices, UVs, AO, embedded
textures, materials, and buffer offsets are preserved byte-for-byte.
"""

import argparse
import json
import struct
from pathlib import Path

import numpy as np


def repair(source):
    raw = bytearray(source)
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])
    prim = doc["meshes"][0]["primitives"][0]

    def view(key):
        a = doc["accessors"][key]
        v = doc["bufferViews"][a["bufferView"]]
        dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]])
        width = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        start = 28 + size + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.ndarray(
            (a["count"], width),
            dtype,
            buffer=raw,
            offset=start,
            strides=(v.get("byteStride", width * dtype.itemsize), dtype.itemsize),
        )

    p = view(prim["attributes"]["POSITION"])
    n = view(prim["attributes"]["NORMAL"])
    tris = view(prim["indices"]).reshape(-1, 3)
    # Key the isolated post by its four collapsed corners, never by export order.
    corners = np.array(
        [
            [-9.189, 0.122957, 3.787988],
            [-9.189, 1.292957, 3.787988],
            [-9.131, 0.122957, 3.787988],
            [-9.131, 1.292957, 3.812012],
        ]
    )
    mask = np.zeros(len(p), bool)
    for xyz in corners:
        mask |= np.max(abs(p - xyz), axis=1) < 0.00001
    ids = np.flatnonzero(mask[tris].any(axis=1))
    faces = tris[ids]
    if len(ids) != 4 or not mask[faces].all() or len(np.unique(p[faces.ravel()], axis=0)) != 4:
        raise ValueError("Expected exactly one four-face stairpost")
    center = corners.mean(axis=0)

    def outward(f):
        a, b, c = (p[f].astype(float) - center).transpose(1, 0, 2)
        planes = np.cross(b - a, c - a)
        return (planes * a).sum(axis=1), planes / np.linalg.norm(planes, axis=1, keepdims=True)

    if not (outward(faces)[0] < -1e-5).all():
        raise ValueError("Expected the original inverted stairpost")
    faces = faces[:, [0, 2, 1]]
    tris[ids] = faces
    volume, normals = outward(faces)
    if mask.sum() == 12:
        # LOD1 has independent corners on each triangle.
        n[faces] = normals[:, None, :]
    elif mask.sum() == 6:
        # Near mesh has two UV islands at the left seam, joined at the right.
        # Split shading across the two islands and follow the bevel at the join.
        for i in np.flatnonzero(mask):
            incident = normals[(faces == i).any(axis=1)]
            if p[i, 0] < center[0]:
                normal = incident.mean(axis=0)
                normal[0] -= 0.28
            else:
                normal = np.array([1.0, 0.0, 0.414214 if p[i, 1] > center[1] else 0.0])
            n[i] = normal / np.linalg.norm(normal)
    else:
        raise ValueError("Unexpected vertex layout")
    alignment = (n[faces].mean(axis=1) * normals).sum(axis=1)
    if (
        not (volume > 0).all()
        or not (alignment > 0.2).all()
        or not np.allclose(np.linalg.norm(n[mask], axis=1), 1)
    ):
        raise ValueError("Post normals or winding failed")
    print(
        f"{len(tris)} triangles, outward volume {volume.sum() / 6:.7f}, minimum normal alignment {alignment.min():.3f}"
    )
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name in ("cabins.hd.glb", "cabins.hd.lod1.glb"):
        result = repair((args.source / name).read_bytes())
        dest = args.output / name
        if args.check:
            if result != dest.read_bytes():
                raise SystemExit(f"Mismatch in {dest}")
        else:
            args.output.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(result)


if __name__ == "__main__":
    main()
