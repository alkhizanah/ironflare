"""Assign Ironflare's surface classes to the existing Forest and Volcano UV charts.

Run after forest_cast.py and volcano_relief.py with two prop roots as arguments.
A staging root is required. Only the material byte of an opaque vertex can change.
"""

import argparse
import hashlib
from pathlib import Path

import numpy as np

from alpine_frontier_relief import decode
from vegetation.forest_relief import PANELS
from volcano_relief import LAYOUTS, groups, plans

# src/client/finish.zig, in vertex COLOR_0.a. Preserve authored values.
METAL, RUST, PAINT, WOOD, STONE = 254, 253, 252, 250, 249
WOODWORK = {
    "board": WOOD,
    "deck": WOOD,
    "beam": WOOD,
    "bark": WOOD,
    "cut": WOOD,
    "endgrain": WOOD,
    "shingle": WOOD,
    "stone": STONE,
    "iron": RUST,
    "sheet": PAINT,
}
INDUSTRY = {
    "cast": STONE,
    "footing": STONE,
    "tower_foot": STONE,
    "timber": WOOD,
    "folded": PAINT,
    "jacket": PAINT,
    "blade": METAL,
    "wire_rope": METAL,
    "drum": PAINT,
    "reel": METAL,
    "separator": PAINT,
    "strap": METAL,
    "gate_band": RUST,
    "tank": PAINT,
    "silo_band": METAL,
    "crossbeam": PAINT,
    "stem": PAINT,
    "branch": PAINT,
    "pump": PAINT,
    "flange": PAINT,
}
# The renderer already handles the homogeneous Forest props at load time.
HOMOGENEOUS = "bench boulder cordwood dock fence firewood rack rock spire table".split()


def camp(name, uv, tri):
    # Use the interior of each face. Chart borders are padded, and corner UVs
    # can be a fraction of a texel outside an artist's nominal rectangle.
    x, y = (uv[tri].mean(axis=1) * 256).T
    wanted = np.full(len(tri), 255, dtype=np.uint8)
    for l, t, r, b, style in PANELS[name]:
        mask = (l <= x) & (x < r) & (t <= y) & (y < b)
        wanted[mask] = WOODWORK.get(style.split("_")[0], 255)
    # Accept only unambiguous connected regions. Differing tags on a shared
    # edge interpolate through unrelated finishes in the lighting shader.
    vertex = np.full(len(uv), 255, dtype=np.uint8)
    np.minimum.at(vertex, tri, wanted[:, None])
    while True:
        bad = np.any(vertex[tri] != wanted[:, None], axis=1)
        drop = tri[bad]
        if not np.any(vertex[drop] != 255):
            return vertex
        vertex[drop] = 255


def industrial(name, uv, tri):
    key = hashlib.sha256(uv.tobytes() + tri.tobytes()).hexdigest()
    if not key.startswith(LAYOUTS[name]):
        raise ValueError(f"Changed chart layout for {name}")
    charts = groups(uv, tri)
    vertex = np.full(len(uv), 255, dtype=np.uint8)
    for surface, indexes in plans[name]:
        for chart in indexes:
            vertex[charts[chart]] = INDUSTRY.get(surface.__name__, 255)
    return vertex


def get(index, doc, data):
    # Several trimmed meshes leave extra index data past the accessor.
    ac = doc["accessors"][index]
    view = doc["bufferViews"][ac["bufferView"]]
    offset = view.get("byteOffset", 0) + ac.get("byteOffset", 0)
    width = {"VEC2": 2, "SCALAR": 1}[ac["type"]]
    dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[ac["componentType"]])
    assert view.get("byteStride", width * dtype.itemsize) == width * dtype.itemsize
    return np.frombuffer(data, dtype, ac["count"] * width, offset).reshape(-1, width)


def assign(path, dest, kit, name):
    raw = bytearray(path.read_bytes())
    doc, data = decode(raw)
    (mat,) = doc["materials"]
    assert mat.get("alphaMode", "OPAQUE") == "OPAQUE"
    (mesh,) = doc["meshes"]
    (pr,) = mesh["primitives"]
    attr = pr["attributes"]
    uv = get(attr["TEXCOORD_0"], doc, data)
    tri = get(pr["indices"], doc, data).reshape(-1, 3)
    ac = doc["accessors"][attr["COLOR_0"]]
    view = doc["bufferViews"][ac["bufferView"]]
    assert ac["componentType"] == 5121 and ac["type"] == "VEC4" and ac["normalized"]
    assert "min" not in ac and "max" not in ac and view.get("byteStride", 4) == 4
    start = len(raw) - len(data) + view.get("byteOffset", 0) + ac.get("byteOffset", 0)
    alpha = np.ndarray((ac["count"],), np.uint8, buffer=raw, offset=start + 3, strides=(4,))
    if not (alpha == 255).all():
        return
    alpha[:] = (camp if kit == "forest" else industrial)(name, uv, tri)
    assert np.all(np.ptp(alpha[tri], axis=1) == 0)
    n = int(np.sum(alpha != 255))
    if n:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        print(kit, name, n, len(uv), np.unique(alpha))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("staging", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.staging.resolve():
        parser.error("staging must be separate from the source")
    for kit, names in (("forest", PANELS), ("volcano", plans)):
        for name in names:
            if (kit == "forest" and name in HOMOGENEOUS) or (kit == "volcano" and name == "dome"):
                continue
            rel = Path(kit) / (name + ".hd.glb")
            if (args.source / rel).exists():
                assign(args.source / rel, args.staging / rel, kit, name)
