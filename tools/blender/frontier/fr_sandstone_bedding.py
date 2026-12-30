"""Align Frontier race sandstone after fr_sandstone_lods.py and the patina pass.

    python tools/blender/frontier/fr_sandstone_bedding.py SOURCE_PROPS OUTPUT_PROPS

The race circuit places .lod1 meshes directly. Their next step is .lod1.lod1,
which must also match the .lod2 fallback. Preserve all non-UV bytes, including
the vertex/index order of the baked occlusion sidecars.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from fr_sandstone_lods import CLIFFS, relax_uv, unit

SUFFIXES = (".lod1.glb", ".lod1.lod1.glb", ".lod2.glb")
SOURCE = "770bc07f4cf1d4d96daff921feb53f07873873efeabfbe80b1c228d781217b43"


def stretch(p, faces, uv):
    tri = p[faces]
    x = tri[:, 1] - tri[:, 0]
    y = tri[:, 2] - tri[:, 0]
    axes = np.stack((unit(x), unit(np.cross(np.cross(x, y), x))), axis=2)
    jac = np.linalg.solve(np.stack((x, y), axis=1) @ axes, uv[faces[:, 1:]] - uv[faces[:, :1]])
    sv = np.linalg.svd(jac, compute_uv=False)
    return np.linalg.det(jac), sv[:, 0] / sv[:, 1]


def finish(raw, shelf):
    data = bytearray(raw)
    length = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:20 + length])
    (part,) = doc["meshes"][0]["primitives"]

    def view(i):
        attr = doc["accessors"][i]
        buf = doc["bufferViews"][attr["bufferView"]]
        off = 28 + length + buf.get("byteOffset", 0) + attr.get("byteOffset", 0)
        cols = {"VEC3": 3, "VEC2": 2, "SCALAR": 1}[attr["type"]]
        dtype = {5123: "<u2", 5126: "<f4"}[attr["componentType"]]
        assert "byteStride" not in buf
        return np.ndarray((attr["count"], cols), dtype, data, off)

    p = view(part["attributes"]["POSITION"]).astype(float)
    uv = view(part["attributes"]["TEXCOORD_0"])
    faces = view(part["indices"]).reshape(-1, 3)
    width = int(faces[0, 1])
    rings = p[:-1].reshape(-1, width, 3)
    # The first coincident ring is the top edge of the lower cliff or,
    # for the shelf, the point where the side meets the planar crown.
    end = int(np.flatnonzero((rings[1:] == rings[:-1]).all(axis=(1, 2)))[0]) + 1
    stop = end * width
    wall = faces[faces.max(axis=1) < stop]
    before = uv[:stop].astype(float)
    old_area, old_ratio = stretch(p, wall, before)
    if shelf:
        # The shorter fallback has no pinched shoulder. Keep its UVs intact.
        if old_ratio.max() > 2:
            for _ in range(2):
                relax_uv(p[:stop], uv[:stop], wall, width, end + 1)
    else:
        # The lower chart traced the circumference along V, turning horizontal
        # sediment beds vertical. A quarter turn preserves texel density, UV
        # handedness and integer wraps. Run a dark band beneath the hard lip.
        uv[:stop] = np.column_stack((before[:, 1], 0.32 - before[:, 0]))

    coords = uv[:stop].astype(float)
    area, ratio = stretch(p, wall, coords)
    assert np.all(area * old_area > 0)
    if shelf:
        assert ratio.mean() <= old_ratio.mean() and ratio.max() <= old_ratio.max()
    else:
        assert np.allclose(area, old_area, rtol=1e-5)
    wrap = coords.reshape(end, width, 2)
    delta = wrap[:, -1] - wrap[:, 0]
    assert np.allclose(delta, np.round(delta), atol=1e-6, rtol=0)
    print(f"{len(wall)} wall triangles, mean stretch {old_ratio.mean():.3f} -> {ratio.mean():.3f}, "
          f"peak {old_ratio.max():.3f} -> {ratio.max():.3f}")
    return bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.destination.resolve():
        parser.error("use a separate output directory")
    files = {name + suffix: (args.source / (name + suffix)).read_bytes()
             for name in CLIFFS for suffix in SUFFIXES}
    if hashlib.sha256(b"".join(files.values())).hexdigest() != SOURCE:
        parser.error("expected the original patinated ring meshes")
    for name in CLIFFS:
        for suffix in SUFFIXES:
            rel = name + suffix
            print(rel, end=" ")
            data = finish(files[rel], name.endswith("/shelf"))
            out = args.destination / rel
            if out.exists() and out.read_bytes() not in (files[rel], data):
                raise ValueError("modified output " + rel)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
        assert (args.destination / (name + SUFFIXES[1])).read_bytes() == (args.destination / (name + SUFFIXES[2])).read_bytes()


if __name__ == "__main__":
    main()
