"""Fit Forest leaf shading to its near model and give understory blades folded tips.

Run on an unmodified props directory with separate output. Only vertex attributes
are patched, preserving cutout atlases, AO indices, mesh extents and branch joints.
"""

import argparse
import json
import struct
from pathlib import Path

import numpy as np

CANOPY = ("oak", "birch", "pine", "pines", "young", "maple", "bush", "fern", "flower")
BLADES = ("bracken_a", "bracken_b", "dock_a", "dock_b", "frond_a", "frond_b", "frond_c")


def leaf(raw):
    start = 20 + struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:start])

    def get(i):
        a = doc["accessors"][i]
        b = doc["bufferViews"][a["bufferView"]]
        dtype = np.dtype({5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]])
        count = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        offset = start + 8 + b.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.ndarray(
            (a["count"], count),
            dtype,
            raw,
            offset,
            (b.get("byteStride", count * dtype.itemsize), dtype.itemsize),
        )

    for mesh in doc["meshes"]:
        for pr in mesh["primitives"]:
            if doc["materials"][pr["material"]]["name"].endswith(("_leaf", "_1")):
                attrs = pr["attributes"]
                return tuple(get(attrs[k]) for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0")) + (
                    get(pr["indices"]).reshape(-1, 3),
                )
    raise ValueError("No leaf blade material")


def unit(x):
    return x / np.maximum(1e-8, np.linalg.norm(x, axis=-1, keepdims=True))


def canopy(ref, model):
    # Transfer the near crown's directional response to simplified cards.
    # Pick neighbors in XYZ, avoiding the opposite side of a branch.
    p, n, c, _, _ = ref
    x, normals, color, _, _ = model
    source = c[:, :3].astype(float)
    original = color[:, :3].astype(float)
    for i in range(0, len(x), 96):
        rows = slice(i, i + 96)
        a = x[rows]
        dist = np.maximum(0, (a * a).sum(1)[:, None] + (p * p).sum(1)[None, :] - 2 * (a @ p.T))
        ids = np.argpartition(dist, 5, axis=1)[:, :6]
        weight = 1 / (np.take_along_axis(dist, ids, axis=1) + 0.00005)
        weight /= weight.sum(1, keepdims=True)
        target = (source[ids] * weight[:, :, None]).sum(1)
        # Keep authored per-card variation. Avoid small disconnected bright spots.
        blend = original[rows] * 0.45 + target * 0.55
        color[rows, :3] = np.clip(np.rint(blend), 0, 255)
        cluster = unit((n[ids] * weight[:, :, None]).sum(1))
        old = normals[rows].copy()
        ratio = np.clip(0.46 + 0.25 * (cluster * old).sum(1, keepdims=True), 0.22, 0.71)
        normals[rows] = unit(old * (1 - ratio) + cluster * ratio)
    rgb = color[:, :3].astype(float)
    color[:, :3] = np.clip(np.rint(rgb + source.mean(0) - rgb.mean(0)), 0, 255)
    return (
        np.abs(source.mean(0) - original.mean(0)).mean(),
        np.abs(source.mean(0) - color[:, :3].mean(0)).mean(),
    )


def face(x, t):
    a, b, c = x[t].transpose((1, 0, 2))
    return np.cross(b - a, c - a)


def blades(model):
    p, n, col, _, t = model
    initial = p.copy()
    lo, hi = p.min(0), p.max(0)
    before = face(p, t)
    # The near atlas has four quadrants. Each individual frond is a 3 by 8
    # strip with a central vein. Ease the edges into a curl at the tip.
    if len(p) % 24 == 0 and len(t) * 6 == len(p) * 7:
        strips = initial.reshape(-1, 8, 3, 3)
        centers = strips[:, :, 1]
        axis = unit(strips[:, :, 2] - strips[:, :, 0])
        along = unit(np.gradient(centers, axis=1))
        up = unit(np.cross(along, axis))
        up *= np.where(up[:, :, 1:2] < 0, -1, 1)
        width = np.linalg.norm(strips[:, :, 2] - strips[:, :, 0], axis=2, keepdims=True)
        seed = centers[:, 4, 0:1] * 26 + centers[:, 4, 2:3] * 17
        k = np.linspace(0, 1, 8)[None, :]
        ripple = np.sin(seed + 13 * k) * np.sin(k * np.pi)
        bow = (0.037 + 0.028 * np.cos(seed)) * np.sin(k * np.pi) - (0.04 + 0.043 * np.sin(seed)) * k**3
        out = p.reshape(-1, 8, 3, 3)
        for i, side in enumerate((-1, 0, 1)):
            displacement = (
                bow
                + side * (0.064 * ripple + 0.09 * np.sin(seed + 3 * k) * k)
                + side * side * 0.076 * np.sin(k * np.pi)
            )
            out[:, :, i] += width * up * displacement[:, :, None]
        np.clip(p, lo, hi, out=p)
        for q in range(3):
            p[initial[:, q] == lo[q], q] = lo[q]
            p[initial[:, q] == hi[q], q] = hi[q]
    fn = face(p, t)
    if np.any((fn * before).sum(1) <= 0):
        raise ValueError("Blade folded across an edge")
    # Some strips are wound from the back. Align with original sky-facing
    # normals before mixing bent surface normals with soft leaf transmission.
    fn *= np.where((fn * n[t].mean(1)).sum(1, keepdims=True) < 0, -1, 1)
    sums = np.zeros_like(p)
    for ids in t.T:
        np.add.at(sums, ids, fn)
    n[:] = unit(0.43 * n + 0.57 * unit(sums))
    height = np.clip((p[:, 1] - lo[1]) / (hi[1] - lo[1]), 0, 1)
    extension = np.linalg.norm(p[:, [0, 2]], axis=1)
    shade = 0.76 + 0.22 * height + 0.09 * np.clip(extension, 0, 1)
    hue = np.column_stack((0.94 + 0.085 * height, 1.0 + 0.02 * height, 1.06 - 0.11 * height))
    col[:, :3] = np.clip(np.rint(col[:, :3] * shade[:, None] * hue), 0, 255)
    assert np.array_equal(p.min(0), lo) and np.array_equal(p.max(0), hi)
    return np.max(np.linalg.norm(initial - p, axis=1))


def bake(src, dst):
    for kit, names in (("forest", CANOPY), ("undergrowth", BLADES)):
        for name in names:
            base = src / kit / (name + ".hd.glb")
            ref = leaf(bytearray(base.read_bytes()))
            for level in ("", ".lod1", ".lod2", ".lod"):
                if kit == "forest" and not level:
                    continue
                file = base.with_name(base.stem + level + ".glb")
                raw = bytearray(file.read_bytes())
                model = leaf(raw)
                a = model[2][:, 3].copy()
                if kit == "forest":
                    start, end = canopy(ref, model)
                    assert end < start and end < 2
                    print(file.name, "RGB error", round(start, 2), round(end, 2))
                else:
                    print(file.name, "max bend", round(float(blades(model)), 4))
                assert np.array_equal(model[2][:, 3], a)
                assert np.allclose(np.linalg.norm(model[1], axis=1), 1, atol=0.001)
                dest = dst / kit / file.name
                dest.parent.mkdir(exist_ok=True, parents=True)
                dest.write_bytes(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.original.resolve() == args.output.resolve():
        parser.error("Use a separate output")
    bake(args.original, args.output)
