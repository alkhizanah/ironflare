"""Finish HD race rock kits. No topology, UV, AO order or colour changes.

Run python3 tools/blender/race_rock_finish.py SOURCE_PROPS STAGING_PROPS.
Optionally pass --ao DIRECTORY containing the desktop desert_race DF_PROPAO
output. Only previously missing, vertex-count-matched sidecars are imported.
"""

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np

from alpine_frontier_relief import decode
from camp_industry_finishes import STONE

KITS = {
    "desert_race_road": ("mesa_a", "mesa_b"),
    "forest_race_road": ("wall",),
    "frontier_bend": ("bend_cliff",),
    "frontier_ph": ("shelf", "slab", "spire", "talus"),
    "frontier_sections": ("cut", "debris"),
    "frontier_study": ("boulder_01", "fallen_block", "ledge", "strata"),
}


def array(doc, raw, offset, index):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    dt = np.dtype({5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]])
    size = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    start = offset + view.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.ndarray(
        (a["count"], size),
        dt,
        buffer=raw,
        offset=start,
        strides=(view.get("byteStride", size * dt.itemsize), dt.itemsize),
    )


def smooth_seams(p, n, uv, faces):
    # Only join pairs across a continuous manifold edge. Preserve the bevels
    # and natural breaks in the rock, including end caps and split ledges.
    _, where, count = np.unique(p, axis=0, return_inverse=True, return_counts=True)
    where = where.ravel()
    tri = p[faces]
    outward = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    outward /= np.maximum(np.linalg.norm(outward, axis=1, keepdims=True), 1e-10)
    edges = defaultdict(list)
    for i, face in enumerate(faces.tolist()):
        for a, b in zip(face, (face[1], face[2], face[0])):
            x, y = where[a], where[b]
            if x != y:
                edges[min(x, y), max(x, y)].append((i, a, b))
    pairs = set()
    for sides in edges.values():
        if len(sides) != 2:
            continue
        (i, a, b), (j, d, c) = sides
        if where[a] != where[c] or outward[i] @ outward[j] < 0.96:
            continue
        for x, y in ((a, c), (b, d)):
            if x == y or count[where[x]] != 2 or np.array_equal(uv[x], uv[y]):
                continue
            if 0.968 < n[x] @ n[y] < 0.99996:
                pairs.add((min(x, y), max(x, y)))
    if not pairs:
        return 0
    # Don't alter any corner on a fold-over, near-tangent or broken face.
    safe = np.ones(len(p), bool)
    safe[faces[(np.sum(n[faces] * outward[:, None, :], axis=2) < 0.25).any(axis=1)]] = False
    pair = np.asarray(sorted(pairs))
    pair = pair[safe[pair].all(axis=1)]
    blend = n[pair].sum(axis=1)
    blend /= np.linalg.norm(blend, axis=1, keepdims=True)
    n[pair] = blend[:, None, :]
    return len(pair)


def finish(src, dst, ao):
    raw = bytearray(src.read_bytes())
    doc, data = decode(raw)
    (mat,) = doc["materials"]
    assert mat.get("alphaMode", "OPAQUE") == "OPAQUE"
    (mesh,) = doc["meshes"]
    (pr,) = mesh["primitives"]
    attr = pr["attributes"]
    get = lambda k: array(doc, raw, len(raw) - len(data), k)
    p, n, uv, c = [get(attr[key]) for key in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")]
    for key in ("NORMAL", "COLOR_0"):
        acc = doc["accessors"][attr[key]]
        assert "min" not in acc and "max" not in acc
    assert doc["accessors"][attr["COLOR_0"]]["normalized"]
    assert c.dtype == np.uint8 and (c[:, 3] == 255).all()
    t = get(pr["indices"]).reshape(-1, 3)
    # Do not smooth the architectural breaks in the Forest race wall.
    original = n.copy()
    pairs = 0 if src.name.startswith("wall.") else smooth_seams(p, n, uv, t)
    assert (np.sum(original * n, axis=1) > 0.991).all()
    assert np.allclose(np.linalg.norm(n, axis=1), 1, atol=0.001)
    c[:, 3] = STONE
    assert np.all(c[t, 3] == STONE)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(raw)
    n[:] = original
    c[:, 3] = 255
    assert raw == src.read_bytes()
    if ao is not None and not src.with_suffix(".ao").exists():
        bh = ao / (src.parent.name + "." + src.with_suffix(".ao").name)
        if bh.is_file():
            bake = bh.read_bytes()
            assert len(bake) == len(p) + 1 and bake[0] == 2
            dst.with_suffix(".ao").write_bytes(bake)
    return len(t), pairs


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("staging", type=Path)
    ap.add_argument("--ao", type=Path)
    args = ap.parse_args()
    if args.source.resolve() == args.staging.resolve():
        ap.error("source and staging must differ")
    for kit, names in KITS.items():
        for name in names:
            for src in sorted((args.source / kit).glob(name + ".hd*.glb")):
                f, pairs = finish(src, args.staging / kit / src.name, args.ao)
                print(src.relative_to(args.source), f, pairs)
