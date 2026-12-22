import ctypes
import os
import subprocess
from pathlib import Path

import numpy as np

import core

ROOT = Path(__file__).resolve().parents[3]
LIB = Path.home() / ".cache" / "battle" / "libmeshopt.so"
FP, UP, SZ = ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_uint), ctypes.c_size_t


def meshopt():
    if not LIB.exists():
        LIB.parent.mkdir(parents=True, exist_ok=True)
        source = ROOT / "tools" / "meshlod" / "meshoptimizer"
        files = [str(p) for p in source.glob("*.cpp")]
        subprocess.run(["zig", "c++", "-shared", "-fPIC", "-O2", "-std=c++11", "-fno-exceptions", "-fno-rtti", "-o", str(LIB), *files], check=True)

    lib = ctypes.CDLL(str(LIB))
    lib.meshopt_simplifyWithAttributes.restype = SZ
    lib.meshopt_simplifyWithAttributes.argtypes = [UP, UP, SZ, FP, SZ, SZ, FP, SZ, FP, SZ, ctypes.c_void_p, SZ, ctypes.c_float, ctypes.c_uint, FP]
    lib.meshopt_optimizeVertexCache.restype = None
    lib.meshopt_optimizeVertexCache.argtypes = [UP, UP, SZ, SZ]

    return lib


def compact(v, f):
    used, index = np.unique(f, return_inverse=True)

    return v[used], index.reshape(-1, 3).astype(np.int32), used


def simplify(v, f, triangles, error=1.0, attributes=None, weights=()):
    lib = meshopt()
    src = np.ascontiguousarray(f, np.uint32).ravel()
    out = np.empty_like(src)
    pos = core.f32(v)
    att = core.f32(attributes) if attributes is not None else np.zeros((len(v), 1), np.float32)
    w = core.f32(weights if len(weights) else [0.0])
    got = ctypes.c_float()
    count = lib.meshopt_simplifyWithAttributes(out.ctypes.data_as(UP), src.ctypes.data_as(UP), len(src), pos.ctypes.data_as(FP), len(pos), 12, att.ctypes.data_as(FP), att.shape[1] * 4, w.ctypes.data_as(FP), len(w), None, int(triangles) * 3, error, 0, ctypes.byref(got))

    return out[:count].reshape(-1, 3).astype(np.int32), got.value


def cache_order(f, count):
    lib = meshopt()
    src = np.ascontiguousarray(f, np.uint32).ravel()
    out = np.empty_like(src)
    lib.meshopt_optimizeVertexCache(out.ctypes.data_as(UP), src.ctypes.data_as(UP), len(src), count)

    return out.reshape(-1, 3).astype(np.int32)


def islands(f, count):
    parent = np.arange(count)

    while True:
        low = np.minimum(np.minimum(parent[f[:, 0]], parent[f[:, 1]]), parent[f[:, 2]])
        new = parent.copy()

        for k in range(3):
            np.minimum.at(new, f[:, k], low)

        new = new[new]

        if (new == parent).all():
            return parent

        parent = new


def drop_crumbs(v, f, share=0.004):
    ids = islands(f, len(v))[f[:, 0]]
    a, b, c = (v[f[:, k]] for k in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    names, inverse = np.unique(ids, return_inverse=True)
    total = np.bincount(inverse, area)
    size = np.zeros(len(names))
    volume = np.bincount(inverse, np.einsum("ij,ij->i", a, np.cross(b, c)) / 6)
    keep = (total > share * total.max()) & (volume > 0)
    f = f[keep[inverse]]
    v, f, _ = compact(v, f)

    return v, f


def face_normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    length = np.linalg.norm(n, axis=1, keepdims=True)

    return n / np.maximum(length, 1e-20), length[:, 0] / 2


def corner_normals(v, f, crease):
    n, area = face_normals(v, f)
    order = np.argsort(f.ravel(), kind="stable")
    corner_vertex = f.ravel()[order]
    start = np.searchsorted(corner_vertex, np.arange(len(v) + 1))
    limit = np.cos(np.radians(crease))
    out = np.empty((len(f) * 3, 3))
    count = np.diff(start)

    for size in np.unique(count[count > 0]):
        at = np.flatnonzero(count == size)
        corners = order[start[at][:, None] + np.arange(size)]
        faces = corners // 3
        normals = n[faces]
        same = np.einsum("aij,akj->aik", normals, normals) > limit
        total = np.einsum("aik,akj->aij", same * area[faces][:, None, :], normals)
        out[corners] = total / np.maximum(np.linalg.norm(total, axis=-1, keepdims=True), 1e-20)

    return out.reshape(-1, 3, 3)


def weld(v, f, normals, uv):
    key = np.concatenate([v[f].reshape(-1, 3), np.round(normals.reshape(-1, 3), 3), np.round(uv.reshape(-1, 2), 6)], 1).astype(np.float32)
    _, first, index = np.unique(key, axis=0, return_index=True, return_inverse=True)
    corner = f.ravel()[first]

    return v[corner], normals.reshape(-1, 3)[first], uv.reshape(-1, 2)[first], index.reshape(-1, 3).astype(np.int32)


def face_pairs(f):
    edges = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    owner = np.tile(np.arange(len(f)), 3)
    key = edges[:, 0].astype(np.int64) * (int(f.max()) + 1) + edges[:, 1]
    order = np.argsort(key, kind="stable")
    same = np.flatnonzero(key[order][1:] == key[order][:-1])
    a, b = order[same], order[same + 1]

    return owner[a], owner[b], edges[a]


def components(count, a, b):
    parent = np.arange(count)

    while True:
        new = parent.copy()
        np.minimum.at(new, a, parent[b])
        np.minimum.at(new, b, parent[a])
        new = new[new]

        if (new == parent).all():
            return np.unique(parent, return_inverse=True)[1]

        parent = new


def charts(v, f, hold=0.55, small=0.004):
    n, area = face_normals(v, f)
    a, b, e = face_pairs(f)
    length = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
    rim = np.bincount(a, length, len(f)) + np.bincount(b, length, len(f))
    axes = np.array([[x, y, z] for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], float)
    axes /= np.linalg.norm(axes, axis=1, keepdims=True)
    want = n @ axes.T
    label = want.argmax(1)

    for sweep in range(24):
        vote = np.zeros((len(f), len(axes)))
        np.add.at(vote, (a, label[b]), length)
        np.add.at(vote, (b, label[a]), length)
        fresh = (want + 0.05 * (np.abs(axes).max(1) > 0.99) + hold * vote / np.maximum(rim, 1e-12)[:, None]).argmax(1)
        turn = (np.arange(len(f)) + sweep) % 2 == 0
        label = np.where(turn, fresh, label)

    for _ in range(40):
        same = label[a] == label[b]
        chart = components(len(f), a[same], b[same])
        size = np.bincount(chart, area)
        tiny = size < small * area.sum()
        edge = np.flatnonzero(chart[a] != chart[b])

        if not tiny.any() or not len(edge):
            break

        x = np.concatenate([chart[a[edge]], chart[b[edge]]])
        y = np.concatenate([chart[b[edge]], chart[a[edge]]])
        w = np.concatenate([length[edge], length[edge]])
        fit = np.zeros((len(size), 3))

        for c in range(3):
            fit[:, c] = np.bincount(chart, n[:, c] * area, len(size))

        fit /= np.maximum(np.linalg.norm(fit, axis=1, keepdims=True), 1e-20)
        names = np.zeros(len(size), int)
        names[chart] = label
        gain = np.where(tiny[x] & (size[y] >= size[x]), w * np.clip(0.35 + (fit[x] * axes[names[y]]).sum(1), 0, 2), 0)

        if gain.max() <= 0:
            break

        order = np.lexsort((gain, x))
        last = np.flatnonzero(np.r_[x[order][1:] != x[order][:-1], True])
        pick = order[last]
        pick = pick[gain[pick] > 0]
        target = np.arange(len(size))
        target[x[pick]] = y[pick]
        moved = target[chart] != chart
        label = np.where(moved, names[target[chart]], label)

    same = label[a] == label[b]

    return components(len(f), a[same], b[same])


def flatten(v, f, chart):
    chart = chart.copy()
    n, area = face_normals(v, f)

    for _ in range(12):
        count = chart.max() + 1
        fit = np.stack([np.bincount(chart, n[:, c] * area, count) for c in range(3)], 1)
        fit /= np.maximum(np.linalg.norm(fit, axis=1, keepdims=True), 1e-20)
        side = np.where(np.abs(fit[:, 2:]) < 0.8, [[0.0, 0.0, 1.0]], [[0.0, 1.0, 0.0]])
        u = np.cross(side, fit)
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        w = np.cross(fit, u)
        p = v[f]
        uv = np.stack([np.einsum("ijk,ik->ij", p, u[chart]), np.einsum("ijk,ik->ij", p, w[chart])], -1)
        d1, d2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        back = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0] <= 0.12 * 2 * area
        res = 700
        low = np.full((count, 2), np.inf)
        np.minimum.at(low, np.repeat(chart, 3), uv.reshape(-1, 2))
        flat = uv - low[chart][:, None]
        k = 0.98 / flat.max()
        hidden = np.zeros(len(f), bool)

        for c in np.flatnonzero(np.bincount(chart) > 3):
            mine = np.flatnonzero((chart == c) & ~back)

            if len(mine) < 4:
                continue

            part = flat[mine] * k * min(1.0, 1.0)
            span = part.max()
            part = part / span * 0.98
            size = int(np.clip(res * span * 2, 48, res))
            tri, _ = core.uv_raster(part.reshape(-1, 2), np.arange(len(mine) * 3).reshape(-1, 3), size)
            centre = part.mean(1)
            at = np.clip((centre * size).astype(int), 0, size - 1)
            got = tri[at[:, 1], at[:, 0]]
            other = (got >= 0) & (got != np.arange(len(mine)))
            shares = (f[mine][:, :, None] == f[mine[np.maximum(got, 0)]][:, None, :]).any((1, 2))
            hidden[mine[other & ~shares]] = True

        bad = back | hidden

        if not bad.any():
            break

        a, b, _ = face_pairs(f)
        group = chart * 2 + bad
        same = group[a] == group[b]
        chart = components(len(f), a[same], b[same])

    return uv, chart
