import json
import math
import os
import struct

import numpy as np

from parts import QUALITY
from shape import Mesh

HOME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../src/client/assets/props/construction")
KIND = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4", 5120: "i1", 5122: "<i2"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read(name):
    raw = open(os.path.join(HOME, name + ".glb"), "rb").read()
    size = struct.unpack("<I", raw[12:16])[0]
    doc = json.loads(raw[20:20 + size])

    def pick(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        kind = np.dtype(KIND[a["componentType"]])
        w = WIDE[a["type"]]
        at = 28 + size + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        out = np.ndarray((a["count"], w), kind, raw, at, (v.get("byteStride", kind.itemsize * w), kind.itemsize)).astype(float)
        return out / np.iinfo(kind).max if a.get("normalized") else out

    parts, base = [[] for _ in range(5)], 0
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            q = prim["attributes"]
            P, N, U, C = (pick(q[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"))
            for box, v in zip(parts, (P[:, [0, 2, 1]] * (1, -1, 1), N[:, [0, 2, 1]] * (1, -1, 1), U, C * (255, 255, 255, 64), pick(prim["indices"]).astype(int).reshape(-1, 3) + base)):
                box.append(v)
            base += len(P)
    return [np.concatenate(v) for v in parts]


def pieces(P, F):
    _, spot = np.unique(np.round(P, 3), axis=0, return_inverse=True)
    spot = spot.reshape(-1)
    up = np.arange(spot.max() + 1)

    def top(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a

    for a, b, c in spot[F]:
        a = top(a)
        up[top(b)] = a
        up[top(c)] = a
    root = np.array([top(a) for a in spot[F[:, 0]]])
    return [F[root == k] for k in np.unique(root)]


def stick(m, a, b, r, ca, cb, code, uv, ribs, dark):
    d = b - a
    span = np.linalg.norm(d)
    d /= span
    seat = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
    side = np.cross(d, seat)
    side /= np.linalg.norm(side)
    top = np.cross(side, d)
    if ribs:
        n = max(2, int(span / 0.16))
        cut = [(0, r)] + [(span * (i + t) / n, r * w) for i in range(n) for t, w in ((0.35, 0.95), (0.65, 1.3))] + [(span, r)]
        sides = 6
    else:
        sleeve = min(0.05, span * 0.12)
        big = r * (1.0 if dark else 1.28)
        cut = [(0, big), (sleeve, big), (sleeve, r), (span - sleeve, r), (span - sleeve, big), (span, big)]
        sides = 12 if r > 0.03 else 10
    ang = np.arange(sides) * 2 * math.pi / sides
    turn = np.outer(np.cos(ang), side) + np.outer(np.sin(ang), top)
    P = np.concatenate([a + d * t + turn * w for t, w in cut])
    N = np.concatenate([turn] * len(cut))
    C = np.concatenate([np.repeat((ca + (cb - ca) * (t / span))[None], sides, 0) for t, _ in cut])
    F = []
    for i in range(len(cut) - 1):
        for k in range(sides):
            q = (k + 1) % sides
            F += [(i * sides + k, i * sides + q, (i + 1) * sides + q), (i * sides + k, (i + 1) * sides + q, (i + 1) * sides + k)]
    m.add(P, N, F, C, code, None if uv is None else np.repeat(uv[None], len(P), 0))
    for at, way, c in ((0, -1, ca), (span, 1, cb)):
        w = cut[0][1] if way < 0 else cut[-1][1]
        m.add(a + d * at + turn * w, [d * way] * sides, [(0, i, i + 1) for i in range(1, sides - 1)], c, code, None if uv is None else np.repeat(uv[None], sides, 0))


def ribbed(P, N, U, C, own):
    v = np.unique(own)
    along = int(np.argmax(np.ptp(P[v][:, :2], axis=0)))
    out = 1 - along
    low = v[P[v][:, 2] < P[v][:, 2].mean()]
    high = v[P[v][:, 2] > P[v][:, 2].mean()]
    face = np.sign(N[v][:, out].mean())
    rows = []
    for ids in (low, high):
        s = np.round(P[ids][:, along], 3)
        keys = np.unique(s)
        rows.append(np.array([np.concatenate([P[ids][s == k].mean(0), U[ids][s == k].mean(0), C[ids][s == k].mean(0)]) for k in keys]))
    if len(rows[0]) != len(rows[1]) or len(rows[0]) < 6:
        return None
    done = []
    for row in rows:
        line = [row[0]]
        for i in range(1, len(row) - 1):
            a, b, c = row[i - 1], row[i], row[i + 1]
            pa, pb = b + (a - b) * min(0.45, 0.02 / np.linalg.norm((a - b)[:3])), b + (c - b) * min(0.45, 0.02 / np.linalg.norm((c - b)[:3]))
            line += [(1 - t) ** 2 * pa + 2 * t * (1 - t) * b + t * t * pb for t in (0, 0.33, 0.67, 1)]
        done.append(np.array(line + [row[-1]]))
    G = np.stack(done)
    k = G.shape[1]
    run = np.gradient(G[0, :, :3], axis=0)
    n = np.zeros((k, 3))
    n[:, out], n[:, along] = np.abs(run[:, along]) * face, -run[:, out] * face * np.sign(run[:, along])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    F = []
    for i in range(k - 1):
        F += [(i, i + 1, k + i + 1), (i, k + i + 1, k + i)]
    F = np.array(F)
    flat = G.reshape(-1, 9)
    n = np.concatenate([n, n])
    c = np.cross(flat[F[:, 1], :3] - flat[F[:, 0], :3], flat[F[:, 2], :3] - flat[F[:, 0], :3])
    F[(c * n[F[:, 0]]).sum(1) < 0] = F[(c * n[F[:, 0]]).sum(1) < 0][:, ::-1]
    return flat[:, :3], n, flat[:, 3:5], flat[:, 5:9], F


def refine(name):
    P, N, U, C, F = read(name)
    if QUALITY["level"] > 0:
        return P, N, U, C, F
    m = Mesh(9)
    kept, extra, base = [], [[] for _ in range(5)], len(P)
    for own in pieces(P, F):
        v = np.unique(own)
        Q = P[v] - P[v].mean(0)
        axes = np.linalg.svd(Q, full_matrices=False)[2]
        L = Q @ axes.T
        size = np.ptp(L, axis=0)
        c = C[v].mean(0)
        rust = c[0] > 1.35 * c[2] and c[3] > 50 and c[0] < 200
        warm = c[0] / max(c[2], 1)
        timber = round(c[3]) in (22, 52) and warm < 2.3 or name == "cabins" and warm < 2
        if not timber and len(own) in (8, 10, 12) and len(v) >= 8 and 0.022 < size[2] and size[1] < 0.1 and size[1] < 1.35 * size[2] and size[0] > 7 * size[1]:
            mid = P[v].mean(0) + axes.T @ ((L.max(0) + L.min(0)) / 2)
            a, b = mid - axes[0] * size[0] / 2, mid + axes[0] * size[0] / 2
            ends = L[:, 0] > 0
            layered = c[3] < 62 and round(c[3]) != 41 and name not in SHEETS
            r = size[2] / 2
            stick(m, a, b, r if rust else r * 1.06, C[v][~ends][:, :3].mean(0), C[v][ends][:, :3].mean(0), int(round(c[3])), None if layered else U[v].mean(0), rust and size[1] < 0.055, c[:3].max() < 110)
            continue
        if len(own) in (40, 104) and size[2] < 0.06 and size[1] > 1.5:
            fine = ribbed(P, N, U, C, own)
            if fine is not None:
                for box, val in zip(extra, (*fine[:4], fine[4] + base)):
                    box.append(val)
                base += len(fine[0])
                continue
        kept.append(own)
    out = [[P], [N], [U], [C], [np.concatenate(kept)]]
    for box, val in zip(out, extra):
        box += val
    if m.P:
        made = list(m.arrays()[:4])
        for box, val in zip(out, made):
            box.append(val)
        out[4].append(m.arrays()[4] + base)
    P, N, U, C, F = (np.concatenate(v) for v in out)
    used = np.unique(F)
    back = np.full(len(P), -1)
    back[used] = np.arange(len(used))
    return P[used], N[used], U[used], C[used], back[F]


class Ready:
    def __init__(self, name):
        self.data = refine(name)

    def arrays(self):
        return self.data


STEPS = ((0.020, 0), (0.080, 1), (0.200, 2), (0.500, 2))
NAMES = ("tower", "tower2", "box_red", "box_blue", "box_green", "silo", "starter", "frame", "cabins", "pedbar")
SHEETS = ("box_red", "box_blue", "box_green", "pedbar")
ALL = {n: (lambda n=n: (Ready(n), (0, 0, 0))) for n in NAMES}
