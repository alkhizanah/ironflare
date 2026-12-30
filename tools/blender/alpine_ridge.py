"""Second Alpine sculpt pass. Inputs are the prior HD forest_canopy/stone exports.

Run with two different Alpine directories. Each output is the same size as
the input. UVs, material attributes, indices, vertex order and images remain
byte-identical. Work in model units across tiers to avoid shape pops.
"""
import argparse
import json
from pathlib import Path
import struct

import numpy as np

from alpine_form import smooth, unit

ROCKS = ("boulders", "outcrop", "slab")
# Diameter of the crown, height and maximum tip deflection in model units.
CROWNS = {"pine": (6.2, 9.10, 0.32), "larch": (3.85, 7.30, 0.15), "spruce": (3.85, 6.04, 0.23)}


def parts(raw):
    stop = 20 + struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:stop])

    def view(idx):
        a = gltf["accessors"][idx]
        b = gltf["bufferViews"][a["bufferView"]]
        offset = stop + 8 + b.get("byteOffset", 0) + a.get("byteOffset", 0)
        dtype = np.dtype({5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]])
        count = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        stride = b.get("byteStride", count * dtype.itemsize)
        return np.ndarray((a["count"], count), dtype, raw, offset, (stride, dtype.itemsize))

    result = {}
    for mesh in gltf["meshes"]:
        for prim in mesh["primitives"]:
            m = prim.get("material", 0)
            assert m not in result
            attrs = prim["attributes"]
            result[m] = (
                view(attrs["POSITION"]), view(attrs["NORMAL"]), view(prim["indices"]).reshape(-1, 3)
            )
    return result


def snow_clearance(p, snow):
    # Protect the entire contact zone around the HD snow cap at every tier.
    # Chunking keeps the pairwise test below 24 MiB even on the largest mesh.
    dist2 = []
    sq = (snow * snow).sum(1)
    for start in range(0, len(p), 96):
        v = p[start:start + 96]
        s = (v * v).sum(1)[:, None] + sq - 2 * (v @ snow.T)
        dist2.append(np.maximum(0, s.min(1)))
    return smooth((np.sqrt(np.concatenate(dist2)) - 0.053) / 0.107)


def stone(name, p, snow):
    x, y, z = p.T
    # Use differently inclined bedding and shear planes on the three rocks.
    # The two shoulders of a joint have unequal erosion on the exposed side.
    if name == "slab":
        h = y - 0.035 * x + 0.044 * z + 0.016 * np.sin(4 * x + z)
        seams = ((0.155, 0.060, 0.063), (0.354, 0.056, 0.058))
        cut = 0.038 * np.exp(-((x + 0.29 * y - 0.27 * z - 0.56) / 0.082) ** 2)
    elif name == "outcrop":
        h = y + 0.145 * x - 0.12 * z + 0.021 * np.sin(6 * z - x)
        seams = ((0.39, 0.115, 0.057), (0.96, 0.10, 0.092), (1.47, 0.115, 0.062))
        cut = 0.084 * np.exp(-((x - 0.28 * y + 0.16 * z - 0.155) / 0.106) ** 2)
    else:
        h = y - 0.105 * x + 0.155 * z + 0.018 * np.cos(7 * x - 2 * z)
        seams = ((0.235, 0.07, 0.043), (0.628, 0.09, 0.068), (1.04, 0.079, 0.050))
        cut = 0.057 * np.exp(-((z + 0.11 * x + 0.37 * y + 0.33) / 0.096) ** 2)
    depth = sum(a * np.exp(-((h - centre) / width) ** 2) for centre, width, a in seams)
    # Feather the lower contact fan and taper the raised lip back into the
    # parent rock. Neither a texture displacement nor a per-vertex random warp.
    weight = snow_clearance(p, snow) * smooth((y - 0.026) / 0.107)
    radial = np.sqrt(x * x + z * z + 0.09)
    split = (depth + cut) * weight / radial
    return np.column_stack((-x * split, -0.24 * depth * weight, -z * split))


def crown(name, p):
    # Droop the free end of each bough more than the base. A sector of the
    # crown takes less load, opening a gap between overlapping branch tiers.
    width, height, drop = CROWNS[name]
    x, y, z = p.T
    r = np.hypot(x, z)
    t = np.clip(y / height, 0, 1)
    theta = np.arctan2(z, x)
    reach = np.minimum(1.06, r / (width * (0.48 - 0.33 * t)))
    weight = smooth((r - 0.19) / 0.63) * smooth(y / 0.85) * smooth((0.96 - t) / 0.19)
    tip = reach * reach * weight
    if name == "pine":
        load = 0.63 + 0.23 * np.cos(3 * theta - 3.1 * t) + 0.14 * np.cos(8.3 * t)
    elif name == "spruce":
        load = 0.76 + 0.19 * np.sin(4 * theta + 2.9 * t) + 0.05 * np.sin(16 * t)
    else:
        # The larch has light unladen needles. Lift the outer sprays toward
        # open sky and leave the sheltered side of the crown less upright.
        load = -0.56 + 0.38 * np.sin(3 * theta - 4.6 * t)
    d = drop * load * tip
    inward = abs(d) * 0.24 / np.maximum(0.1, r)
    return np.column_stack((-x * inward, -d, -z * inward))


def cable(p):
    x, y, z = p.T
    # The tensioned span is a 7-sided sweep. Keep the ends and lift-chair
    # attachment fixed. Shape a rolled compression collar around its swage.
    cx = np.sign(x) * 1.8192
    cy = -0.4025 + 0.4025 * (z / 6.0128) ** 2
    slope = 0.805 * z / 6.0128 ** 2
    radial = np.column_stack((x - cx, y - cy, -slope * (y - cy)))
    r = np.linalg.norm(radial, axis=1)
    local = abs(z) - 5.06 + (y + 0.11695) * 0.112
    collar = abs(local) < 0.225
    # Keep the outer radius, extend the transition between cable and grip.
    shift = collar * np.sign(local) * (smooth((r - 0.036) / 0.015) - 0.53) * -0.024
    d = np.zeros_like(p)
    d[:, 2] = np.sign(z) * shift
    d[:, 1] = 0.112 * shift
    return d, unit(radial), collar


def change(pos, norm, tri, name, snow):
    p = pos.astype("f8")
    if name in ROCKS:
        step = stone(name, p, snow)
        edge = 0.085
    elif name in CROWNS:
        step = crown(name, p)
        edge = 0.27
    else:
        step, radial, collar = cable(p)
        edge = 0.028
    cable_info = (radial, collar) if name == "rope" else None
    return deform(pos, norm, tri, step, edge, cable_info)


def deform(pos, norm, tri, step, edge, cable_info=None):
    """Transport split normals with a bounded displacement shared by all LODs."""
    p = pos.astype("f8")
    n = norm.astype("f8")
    step *= smooth(np.minimum(p.max(0) - p, p - p.min(0)) / edge)
    _, ids = np.unique(p, axis=0, return_inverse=True)

    # UV seams should not become lighting seams. Keep distinct normals on
    # genuine creases but use the same normal rotation on a smooth split.
    _, normal_id = np.unique(np.column_stack((p, n)), axis=0, return_inverse=True)

    def faces(vertices):
        a, b, c = vertices[tri].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    def average(f):
        accum = np.zeros_like(p)
        np.add.at(accum, normal_id[tri], f[:, None, :])
        return unit(accum)[normal_id]

    initial = faces(p)
    size = np.linalg.norm(initial, axis=1)
    side = (initial * n[tri].mean(1)).sum(1)
    axis = average(initial)
    step[np.isin(ids, ids[tri[size < 1e-8]])] = 0
    for _ in range(28):
        q = (p + step).astype("f4").astype(float)
        new = faces(q)
        area = np.linalg.norm(new, axis=1)
        basis = average(new)
        spin = np.cross(axis, basis)
        turn = np.cross(spin, n)
        extra = np.cross(spin, turn) / np.maximum(1 + (axis * basis).sum(1, keepdims=True), 1e-8)
        v = n.copy()
        changed = np.linalg.norm(turn, axis=1) > 1e-6
        v[changed] = unit(n + turn + extra)[changed]
        if cable_info is not None:
            radial, collar = cable_info
            # Continuous radial normals replace the seven flat highlight strips.
            # Retain crease normals on the end cap and the swaged fittings.
            span = ~collar & ((radial * n).sum(1) > 0.71)
            v[span] = radial[span]
        bad = ((new * initial).sum(1) < 0.77 * area * size) | (area < 0.55 * size) | (area > 1.65 * size)
        bad |= (side > 1e-10) & ((new * v[tri].mean(1)).sum(1) <= 0)
        if not bad.any():
            break
        touch = np.isin(ids[tri], ids[tri[bad]]).any(1)
        step[np.isin(ids, ids[tri[touch]])] *= 0.5
    else:
        raise ValueError("Unsafe surface deformation")
    assert np.array_equal(p.min(0), q.min(0)) and np.array_equal(p.max(0), q.max(0))
    pos[:] = q
    norm[:] = v
    return int(np.any(q != p, axis=1).sum()), float(np.max(np.linalg.norm(q - p, axis=1)))


def run(src, dst):
    if src.resolve() == dst.resolve():
        raise ValueError("Use a separate staging directory")
    dst.mkdir(exist_ok=True, parents=True)
    for name in (*ROCKS, "rope", *CROWNS):
        snow = None
        if name in ROCKS:
            snow = parts((src / (name + ".hd.glb")).read_bytes())[1][0].astype(float)
        for f in sorted(src.glob(name + ".hd*.glb")):
            if ".impostor." in f.name:
                continue  # Camera-facing quads are not branches.
            raw = bytearray(f.read_bytes())
            for tag, mesh in parts(raw).items():
                if name in ROCKS and tag == 1:
                    continue
                count, distance = change(*mesh, name, snow)
                print(f.name, tag, count, round(distance * 1000, 2))
            (dst / f.name).write_bytes(raw)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("staging", type=Path)
    args = ap.parse_args()
    run(args.source, args.staging)
