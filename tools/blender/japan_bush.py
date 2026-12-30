"""Reshape the Japanese roadside shrub on the existing foliage atlas.

python3 japan_bush.py original/props/japan stage/japan
Uses NumPy. Reads stock bush.hd and bush.ph meshes and their distance variants.
The colour adjustment on the two far billboards is vertex RGB only.
"""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np


def mesh(raw):
    n = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + n])

    def attr(idx):
        v = doc["accessors"][idx]
        b = doc["bufferViews"][v["bufferView"]]
        dt = np.dtype(
            {5126: "<f4", 5121: "u1", 5123: "<u2", 5125: "<u4"}[v["componentType"]]
        )
        count = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[v["type"]]
        return np.ndarray(
            (v["count"], count),
            dt,
            raw,
            n + 28 + b.get("byteOffset", 0) + v.get("byteOffset", 0),
            strides=(b.get("byteStride", dt.itemsize * count), dt.itemsize),
        )

    return [
        tuple(
            attr(m["attributes"][a])
            for a in ["POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"]
        )
        + (attr(m["indices"]).reshape(-1, 3),)
        for m in doc["meshes"][0]["primitives"]
    ]


def adjacency(p, t):
    """Separating-axis tests on overlapping boxes, including coplanar faces."""
    a = p[t].astype(float)
    b = a.min(1)
    c = a.max(1)
    i, j = np.nonzero(
        np.triu(((c[:, None] >= b[None]) & (c[None] >= b[:, None])).all(2), k=1)
    )
    e = np.roll(a, 1, axis=1) - a
    n = np.cross(e[:, 0], e[:, 1])
    for k in range(17):
        if k < 2:
            axis = n[i] if k == 0 else n[j]
        elif k < 11:
            axis = np.cross(e[i, (k - 2) // 3], e[j, (k - 2) % 3])
        elif k < 14:
            axis = np.cross(n[i], e[i, k - 11])
        else:
            axis = np.cross(n[j], e[j, k - 14])
        A = (axis[:, None] * a[i]).sum(2)
        B = (axis[:, None] * a[j]).sum(2)
        eps = np.linalg.norm(axis, axis=1) * 1.0e-7
        good = (A.min(1) - B.max(1) <= eps) & (B.min(1) - A.max(1) <= eps)
        i = i[good]
        j = j[good]
    return np.column_stack((i, j))


def graph(raw):
    """Trace all leaf triangles through touching faces to a twig rooted at soil."""
    ((p, _n, _uv, _c, t), (q, _, _, _, v)) = mesh(raw)
    tri = np.r_[t.astype(int), v.astype(int) + len(p)]
    a = adjacency(np.r_[p, q], tri)
    labels = list(range(len(tri)))

    def find(i):
        while labels[i] != i:
            labels[i] = labels[labels[i]]
            i = labels[i]
        return i

    for i, j in a:
        labels[find(i)] = find(j)
    ids = np.array([find(i) for i in range(len(tri))])
    base = q[v][:, :, 1].min(1) < 0.005
    rooted = np.isin(ids[: len(t)], ids[len(t) :][base])
    return (
        np.unique(ids[: len(t)], return_counts=True)[1],
        np.sum(rooted),
        len(t),
        np.sum((a[:, 0] < len(t)) & (a[:, 1] >= len(t))),
        rooted,
    )


PHONE_TINT = [0.646, 0.82, 0.85]


def smooth(x):
    x = x.clip(0, 1)
    return x * x * (3 - 2 * x)


def unit(x):
    return x / np.maximum(1.0e-11, np.linalg.norm(x, axis=1, keepdims=True))


def face(p, t):
    a, b, c = p[t].astype(float).transpose(1, 0, 2)
    return np.cross(b - a, c - a)


def change(raw, filename, template):
    (p, n, uv, c, t), (_q, _, _, _, _v) = mesh(raw)
    old = p.astype(float)
    core = np.min(uv, axis=1) > 0.66
    working = old.copy()
    ph = ".ph." in filename
    if core.sum() == 54:
        weight = {
            "bush.hd.glb": 0,
            "bush.hd.lod1.glb": 0.97,
            "bush.hd.lod2.glb": 0.99,
            "bush.ph.glb": 1.0,
            "bush.ph.lod1.glb": 0.97,
        }[filename]
        working[core] += (template - working[core]) * weight
    elif ph and core.any():
        working[core] *= [0.688, 0.732, 0.675]
        working[core, 1] += 0.074
    x, y, z = working.T
    pocket = np.exp(-(((x + 0.152) / 0.208) ** 2)) + 0.68 * np.exp(
        -(((x - 0.125) / 0.152) ** 2)
    )
    edge = smooth((0.309 - y) / 0.28)
    bed = pocket * (0.85 + 0.15 * np.sin(9 * z + 0.9))
    crease = 0.104 * np.exp(
        -(((x + 0.215 - 0.047 * np.sin(z * 11)) / 0.131) ** 2)
    ) + 0.074 * np.exp(-(((x - 0.316 - 0.04 * np.cos(15 * z)) / 0.103) ** 2))
    trim = 0.32 + 0.68 * smooth((y - 0.16) / 0.37)
    out = working.copy()
    out[:, 1] += (
        edge
        * (
            0.086 * bed
            + 0.030 * np.sin(x * 9.7 + z * 7.9)
            + 0.021
            - 0.044 * np.exp(-(((x + 0.027) / 0.096) ** 2))
        )
        - crease * trim
    )
    out[:, 1] += (
        0.036 * np.sin(z * 10.6 + x * 5.8) + 0.017 * np.cos(x * 12.8 - z * 9.8)
    ) * smooth((y - 0.21) / 0.28)
    out[:, 0] += (
        0.036 * np.sin(y * 9.8 + z * 9) * (0.25 + 0.75 * smooth((y - 0.13) / 0.34))
        - 0.045 * x * edge
    )
    out[:, 2] += 0.031 * np.sin(x * 13.0 - y * 7.4) - z * (0.075 * edge + 0.58 * crease)
    out[core, 1] -= edge[core] * (0.048 * bed[core] + 0.018)
    links = {}
    for row in t[~core[t[:, 0]]]:
        weld = set(row)
        for i in row:
            weld.update(links.get(i, ()))
        for i in weld:
            links[i] = weld
    groups = sorted({tuple(sorted(v)) for v in links.values()})
    for group in groups:
        ids = list(group)
        move = out[ids] - old[ids]
        out[ids] = old[ids] + 0.62 * move.mean(0) + 0.38 * move
    _, rev = np.unique(old, axis=0, return_inverse=True)
    rev = rev.ravel()
    welds = np.zeros_like(old)
    np.add.at(welds, rev, out)
    out = welds[rev] / np.bincount(rev)[rev, None]
    if filename == "bush.ph.lod2.glb":
        out = old + 0.22 * (out - old)
    p[:] = old.min(0) + (out - out.min(0)) * np.ptp(old, axis=0) / np.ptp(out, axis=0)
    target = unit(
        np.c_[
            0.26 * np.sin(12.7 * x + 2.7 * z) + x,
            0.32 + 0.58 * y,
            z * 1.9 + 0.117 * np.sin(13.5 * z - 7.3 * x),
        ]
    )
    n[:] = unit(n.astype(float) * 0.82 + target * 0.18)
    if ph:
        c[:, :3] = np.rint(c[:, :3] * PHONE_TINT)

    def measure(a):
        return np.linalg.norm(a, axis=1)

    fa, fb = face(old, t), face(p, t)
    scale = measure(fb) / measure(fa)
    dot = (unit(fb) * unit(fa)).sum(1)
    assert np.all(scale > 0.10) and np.all(dot > 0.41)
    assert np.array_equal(p.min(0), old.min(0)) and np.array_equal(p.max(0), old.max(0))
    _, first = np.unique(old, axis=0, return_index=True)
    assert np.array_equal(p[first][rev], p) and len(np.unique(p, axis=0)) == len(first)
    assert np.allclose(np.linalg.norm(n, axis=1), 1, atol=1e-5)
    assert graph(raw)[-1].all()
    print(
        filename,
        "area",
        round(scale.min(), 3),
        round(scale.max(), 3),
        "flips",
        sum(dot <= 0),
        "mindot",
        round(dot.min(), 3),
        "ground",
        (p[:, 1] < 0.04).sum(),
        "contact",
        *graph(raw)[:4],
    )


def run(src, dst):
    if src.resolve() == dst.resolve():
        raise ValueError("Use a separate staging folder.")
    files = sorted(
        src / ("bush." + tier + level + ".glb")
        for tier in ["hd", "ph"]
        for level in ["", ".lod", ".lod1", ".lod2", ".impostor"]
    )
    key = hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()
    if key != "0b63bfc3c599170c0ece119d8dcc4c498bcf8ab194ef225bb3c6d9e680255d31":
        raise ValueError("Expected the ten matching pre-pass bush meshes.")
    template = mesh((src / "bush.hd.glb").read_bytes())[0][0][:54].astype(float)
    outputs = {}
    for f in files:
        original = f.read_bytes()
        raw = bytearray(original)
        if ".impostor." in f.name:
            c = mesh(raw)[0][3]
            c[:, :3] = np.rint(
                c[:, :3] * (PHONE_TINT if ".ph." in f.name else [0.81, 1.0, 1.0])
            )
        else:
            change(raw, f.name, template)
        before = mesh(original)
        after = mesh(raw)
        assert len(original) == len(raw)
        for k, (old, new) in enumerate(zip(before, after, strict=True)):
            for i, (a, b) in enumerate(zip(old, new, strict=True)):
                if k != 0 or i in [2, 4] or (".impostor." in f.name and i != 3):
                    assert np.array_equal(a, b)
                if i == 3:
                    assert np.array_equal(a[:, 3], b[:, 3])
        dest = dst / f.name
        if dest.exists() and dest.read_bytes() != raw:
            raise ValueError(f"Refusing to overwrite unrelated output {dest}")
        outputs[dest] = raw
    dst.mkdir(exist_ok=True, parents=True)
    for f, data in outputs.items():
        f.write_bytes(data)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
