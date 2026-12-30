"""Carry near-model foliage lighting into matching Forest Circuit LOD cards.

Use the original props tree with the finished HD trees and a separate output
directory. Only matching leaf normals and vertex RGB change. Branches, coverage,
positions and the vertex order used by AO stay intact.
"""
import argparse
import json
import struct
from pathlib import Path

import numpy as np

from woodland_details import groups, read, unit


def cards(mesh):
    group = groups(mesh)
    for key in np.unique(group):
        corners = np.flatnonzero(group == key)
        uv = mesh["uv"][corners]
        order = np.lexsort((uv[:, 1], uv[:, 0]))
        yield mesh["pos"][corners].mean(0), uv[order].tobytes(), corners[order]


def streams(raw):
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:20 + size])
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]

    def view(name, kind, dtype, width):
        acc = doc["accessors"][attrs[name]]
        buf = doc["bufferViews"][acc["bufferView"]]
        if acc["componentType"] != kind or acc["type"] != f"VEC{width}":
            raise ValueError(f"Unexpected {name} layout")
        offset = 28 + size + buf.get("byteOffset", 0) + acc.get("byteOffset", 0)
        step = np.dtype(dtype).itemsize
        return np.ndarray((acc["count"], width), dtype, raw, offset,
                          (buf.get("byteStride", width * step), step))

    return view("NORMAL", 5126, "<f4", 3), view("COLOR_0", 5121, "u1", 4)


def transfer(source, target, tree, reference, chart):
    mesh = read(source)[0][0]
    raw = bytearray(source.read_bytes())
    normals, colors = streams(raw)
    seen = set()
    count = 0
    for center, uv, idx in cards(mesh):
        # The stand is a merged group with a much larger local coordinate range.
        nearest = min(((np.linalg.norm(center - origin), i)
                       for i, (origin, key, _) in enumerate(chart)
                       if key == uv and i not in seen), default=None)
        if nearest is None or nearest[0] > (1.0 if tree == "stand" else 0.15):
            continue
        i = nearest[1]
        origin, _, high = chart[i]
        seen.add(i)
        a = mesh["pos"][idx] - center
        b = reference["pos"][high] - origin
        valid = np.linalg.norm(a, axis=1) > 1e-4
        if not valid.any() or (unit(a) * unit(b)).sum(1)[valid].min() < 0.75:
            continue
        normals[idx] = reference["nrm"][high]
        colors[idx, :3] = np.rint(reference["col"][high, :3] * 255)
        count += len(idx)
    target.write_bytes(raw)
    print(target.name, count, "matched vertices")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate output directory.")
    src = args.source / "forest_race_road"
    out = args.output / "forest_race_road"
    out.mkdir(parents=True, exist_ok=True)
    for name in ("fir", "scotch", "stand", "scrub"):
        hd = read(src / f"{name}.hd.glb")[0][0]
        charts = list(cards(hd))
        for level in (1, 2):
            file = f"{name}.hd.lod{level}.glb"
            transfer(src / file, out / file, name, hd, charts)
