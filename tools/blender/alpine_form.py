"""Shape the Alpine HD kit in place in its existing topology, retaining AO order.

Use separate input and staging directories containing the original Alpine GLBs.
The HD log-end measurements are shared with each simplified representation.
"""

import argparse
import json
from pathlib import Path
import struct

import numpy as np


def access(raw):
    end = 20 + struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:end])
    prim = doc["meshes"][0]["primitives"][0]
    assert prim.get("material", 0) == 0  # Do not move snow or fire cards.

    def values(index):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        width = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        dtype = np.dtype({5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]])
        stride = v.get("byteStride", width * dtype.itemsize)
        offset = end + 8 + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.ndarray((a["count"], width), dtype, raw, offset, (stride, dtype.itemsize))

    attrs = prim["attributes"]
    return values(attrs["POSITION"]), values(attrs["NORMAL"]), values(prim["indices"]).reshape(-1, 3)


def shells(p, tri):
    # The UV seam and the end cap are separate vertex islands, but coincide in 3D.
    _, inv = np.unique(p.round(4), axis=0, return_inverse=True)
    links = inv[tri]
    ids = np.arange(inv.max() + 1)
    while True:
        prior = ids.copy()
        np.minimum.at(ids, links, ids[links].min(1)[:, None])
        ids = ids[ids]
        if np.array_equal(ids, prior):
            break
    return ids[inv]


def cuts(p, normal, tri):
    groups = shells(p, tri)
    caps = []
    for i in np.unique(groups):
        mask = groups == i
        extent = np.ptp(p[mask], axis=0)
        if not (0.15 < extent[0] < 0.4 and extent[2] > 0.40):
            continue
        for sign in [-1, 1]:
            rim = p[mask & (sign * normal[:, 2] > 0.96)]
            if len(rim) < 5:
                continue
            centre = 0.5 * (rim.max(0) + rim.min(0))
            radius = np.percentile(np.linalg.norm(rim[:, :2] - centre[:2], axis=1), 90)
            caps.append((centre, radius, sign))
    return caps


def smooth(x):
    a = np.clip(x, 0, 1)
    return a * a * (3 - 2 * a)


def shape(name, p, normal, tri, caps):
    x, y, z = p.T
    d = np.zeros_like(p)
    if name in ("logs", "cordwood"):
        # Saw cuts sit inside a raised edge of bark. Keep the radius of the
        # stack and the snow contact unchanged; taper into the existing side.
        for (cx, cy, cz), radius, sign in caps:
            r = np.hypot(x - cx, y - cy) / radius
            weight = smooth(1 - abs(z - cz) / (radius * 0.51)) * smooth((1.06 - r) / 0.31)
            runout = 0.11 + 0.024 * np.sin(cx * 77 + cy * 26)
            d[:, 2] -= sign * weight * radius * (runout + 0.023 * (x - cx) / radius)
    elif name == "cairn":
        # Recess the interlocking courses of stone. The parting planes lean
        # in alternating directions to follow the stacked rocks.
        inset = sum(
            a * np.exp(-(((y - h - tilt * x) / w) ** 2))
            for h, tilt, w, a in [
                (0.252, 0.026, 0.051, 0.091),
                (0.510, -0.060, 0.043, 0.082),
                (0.632, 0.058, 0.039, 0.075),
                (0.871, -0.040, 0.035, 0.102),
                (1.008, 0.057, 0.032, 0.106),
            ]
        )
        d[:, 0], d[:, 2] = -x * inset, -z * inset
    elif name == "probe":
        # Press a shallow channel in the shovel and roll the two side flanges.
        across = (x - 0.126) - 0.216 * (y - 0.36)
        blade = (abs(z - 0.271) < 0.038) & (abs(across) < 0.176)
        span = smooth((y - 0.26) / 0.12) * smooth((0.588 - y) / 0.078)
        d[:, 2] = (
            blade
            * span
            * (0.018 * smooth((abs(across) - 0.077) / 0.068) - 0.011 * np.exp(-((across / 0.043) ** 2)))
        )
    elif name == "fort":
        # Wind-carved cornice on the outer perimeter with crumbled gaps at
        # the head of the parapet. Preserve the floor and the doorway.
        theta = np.arctan2(z, x)
        outer = smooth((np.hypot(x, z) - 0.92) / 0.31)
        cap = smooth((y - 0.53) / 0.39)
        d[:, 1] = -cap * outer * (0.033 + 0.029 * np.sin(9 * theta + 0.32))
        lip = 0.037 * outer * (cap - np.exp(-(((y - 0.65) / 0.117) ** 2)))
        d[:, 0], d[:, 2] = x * lip, z * lip
    else:
        # Give the fire ring distinct stone crown heights without disturbing
        # embers, logs, or the base where each stone meets the ground.
        theta = np.arctan2(z, x)
        rim = smooth((np.hypot(x, z) - 0.54) / 0.15)
        d[:, 1] = (
            rim
            * smooth((y - 0.05) / 0.197)
            * smooth((0.50 - y) / 0.11)
            * (0.035 * np.cos(6 * theta + 0.13) + 0.021 * np.sin(11 * theta + 0.81))
        )
    # Keep the asset bounds and any vertices supporting those bounds exact.
    d *= smooth(np.minimum(p - p.min(0), p.max(0) - p) / 0.065)
    return d


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-15)


def sculpt(raw, name, caps):
    pos, normals, tri = access(raw)
    p = pos.astype(float)
    n = normals.astype(float)
    offset = shape(name, p, n, tri, caps)

    def faces(t):
        a, b, c = t[tri].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    # Transport the artist's split normals by the area-weighted face rotation.
    def average(per_face):
        s = np.zeros_like(p)
        np.add.at(s, tri, per_face[:, None, :])
        return unit(s)

    old = faces(p)
    old_area = np.linalg.norm(old, axis=1)
    old_side = (old * n[tri].mean(1)).sum(1)
    a = average(old)
    # Co-located vertices move as a group, including vertices split at UV seams.
    # Freeze collinear export remnants; nonlinear bending can open them up.
    _, inv = np.unique(p, axis=0, return_inverse=True)
    offset[np.isin(inv, inv[tri[old_area < 2e-8]])] = 0
    for _ in range(28):
        q = (p + offset).astype("f4").astype(float)
        new = faces(q)
        b = average(new)
        axis = np.cross(a, b)
        turn = np.cross(axis, n)
        axis2 = np.cross(axis, turn) / np.maximum(1 + (a * b).sum(1, keepdims=True), 1e-8)
        revised = n.copy()
        moved = np.linalg.norm(turn, axis=1) > 1e-6
        revised[moved] = unit(n + turn + axis2)[moved]
        # Reject a new inversion, an over-stretched sliver, or an averaged
        # normal that would face away from a previously visible triangle.
        area = np.linalg.norm(new, axis=1)
        unsafe = (new * old).sum(1) < 0.76 * area * old_area
        unsafe |= (area < 0.56 * old_area) | (area > 1.70 * old_area)
        unsafe |= (old_side > 0) & ((new * revised[tri].mean(1)).sum(1) <= 0)
        unsafe |= (moved & ((unit(n) * revised).sum(1) < 0.69))[tri].any(1) & (area > 1e-9)
        if not unsafe.any():
            break
        attached = np.isin(tri, tri[unsafe]).any(1)
        offset[np.isin(inv, inv[tri[attached]])] *= 0.5
    else:
        raise ValueError("Unsafe face or normal")
    assert np.array_equal(p.min(0), q.min(0)) and np.array_equal(p.max(0), q.max(0))
    normals[:] = revised
    pos[:] = q
    return np.any(p != q, axis=1).sum(), np.linalg.norm(p - q, axis=1).max()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("staging", type=Path)
    args = ap.parse_args()
    assert args.source.resolve() != args.staging.resolve()
    args.staging.mkdir(exist_ok=True, parents=True)
    for name in ("logs", "cordwood", "cairn", "probe", "firepit", "fort"):
        caps = []
        if name in ("logs", "cordwood"):
            caps = cuts(*access((args.source / (name + ".hd.glb")).read_bytes()))
            print(name, len(caps), "cuts")
        for path in sorted(args.source.glob(name + ".hd*.glb")):
            raw = bytearray(path.read_bytes())
            count, delta = sculpt(raw, name, caps)
            if count:
                (args.staging / path.name).write_bytes(raw)
                print(path.name, count, round(1000 * delta, 2))
