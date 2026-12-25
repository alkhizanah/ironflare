import json
import math
import struct

import numpy as np

SCALE = {4: 0.34, 45: 0.34, 9: 0.42, 39: 0.5, 10: 0.5, 26: 0.95, 30: 1.0, 12: 1.0, 8: 1.0, 22: 1.0, 14: 1.0, 46: 1.0, 50: 0.83, 60: 0.6, 2: 0.4}
SHEET = 62.24


def corner_table():
    signs = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    at = {}
    for s in signs:
        for a in range(3):
            at[(s, a)] = len(at)
    polys = []
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        for sa in (-1, 1):
            ring = []
            for sb, sc in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                s = [0, 0, 0]
                s[a], s[b], s[c] = sa, sb, sc
                ring.append(at[(tuple(s), a)])
            polys.append((ring, {(a, sa)}))
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        for sb in (-1, 1):
            for sc in (-1, 1):
                lo, hi = [0, 0, 0], [0, 0, 0]
                lo[a], hi[a] = -1, 1
                lo[b] = hi[b] = sb
                lo[c] = hi[c] = sc
                polys.append(([at[(tuple(lo), b)], at[(tuple(hi), b)], at[(tuple(hi), c)], at[(tuple(lo), c)]], {(b, sb), (c, sc)}))
    for s in signs:
        polys.append(([at[(s, 0)], at[(s, 1)], at[(s, 2)]], {(i, s[i]) for i in range(3)}))
    order = sorted(at.items(), key=lambda kv: kv[1])
    return np.array([k[0] for k, _ in order], float), np.array([k[1] for k, _ in order]), polys


CS, CA, CP = corner_table()
SIDES = {"-x": (0, -1), "+x": (0, 1), "-y": (1, -1), "+y": (1, 1), "-z": (2, -1), "+z": (2, 1)}


class Mesh:
    def __init__(self, seed=1):
        self.P, self.N, self.U, self.C, self.F = [], [], [], [], []
        self.count = 0
        self.stack = [(np.eye(3), np.zeros(3))]
        self.rng = np.random.default_rng(seed)

    def at(self, x=0, y=0, z=0, turn=0, tilt=0, roll=0):
        return Placed(self, x, y, z, turn, tilt, roll)

    def add(self, P, N, F, rgb, code, uv=None, scale=None):
        P, N = np.asarray(P, float), np.asarray(N, float)
        F = np.asarray(F, int)
        if not len(F):
            return
        R, t = self.stack[-1]
        P, N = P @ R.T + t, N @ R.T
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        face = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        keep = np.linalg.norm(face, axis=1) > 1e-9
        F, face = F[keep].copy(), face[keep]
        back = (face * N[F].sum(1)).sum(1) < 0
        F[back] = F[back][:, ::-1]
        if uv is None:
            s = SCALE.get(code, 1.0) if scale is None else scale
            a = np.abs(N)
            side = (a[:, 0] > a[:, 1]) & (a[:, 0] > a[:, 2])
            top = (a[:, 2] >= a[:, 0]) & (a[:, 2] > a[:, 1])
            uv = np.stack([np.where(side, P[:, 1], P[:, 0]), np.where(top, P[:, 1], -P[:, 2])], 1) * s
            if code in (4, 45):
                low, tall = P[:, 2].min(), max(np.ptp(P[:, 2]), 1e-6)
                uv = np.stack([uv[:, 0] / s / 2.4, np.where(top, 0.4 + (P[:, 1] % 1.2) / 2.4, 0.97 - (P[:, 2] - low) * min(1 / 2.4, 0.6 / tall))], 1)
        C = np.empty((len(P), 4))
        C[:, :3] = rgb
        C[:, 3] = code
        self.P.append(P); self.N.append(N); self.U.append(np.asarray(uv, float)); self.C.append(C); self.F.append(F + self.count)
        self.count += len(P)

    def box(self, x, y, z, rgb, code=30, bevel=0.006, drop="", uv=None):
        lo, hi = np.array([x[0], y[0], z[0]], float), np.array([x[1], y[1], z[1]], float)
        b = min(bevel, (hi - lo).min() * 0.45)
        gone = {SIDES[d] for d in drop.split()}
        mid, half = (lo + hi) / 2, (hi - lo) / 2
        if b <= 0:
            polys = [p for p in CP[:6] if not p[1] & gone]
            P = mid + CS * half
        else:
            polys = [p for p in CP if not p[1] & gone]
            inset = np.full((24, 3), b)
            inset[np.arange(24), CA] = 0
            P = mid + CS * (half - inset)
        N = np.zeros((24, 3))
        N[np.arange(24), CA] = CS[np.arange(24), CA]
        used = sorted({i for ring, _ in polys for i in ring})
        back = {v: k for k, v in enumerate(used)}
        F = []
        for ring, _ in polys:
            r = [back[i] for i in ring]
            F += [(r[0], r[i], r[i + 1]) for i in range(1, len(r) - 1)]
        P, N = P[used], N[used]
        self.add(P, N, F, rgb, code, None if uv is None else uv(P, N))

    def quad(self, pts, normal, rgb, code, uv=None):
        self.add(pts, [normal] * 4, [(0, 1, 2), (0, 2, 3)], rgb, code, uv)

    def grid(self, P, rgb, code, uv=None, smooth=True, flip=False):
        P = np.asarray(P, float)
        a, b = P.shape[:2]
        du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
        N = np.cross(du, dv) * (-1 if flip else 1)
        i = np.arange(a * b).reshape(a, b)
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        F = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
        rgb = np.asarray(rgb, float)
        self.add(P.reshape(-1, 3), N.reshape(-1, 3), F, rgb.reshape(-1, 3) if rgb.ndim == 3 else rgb, code, None if uv is None else np.asarray(uv).reshape(-1, 2))

    def tube(self, path, r, rgb, code=30, sides=8, caps=True):
        path = np.asarray(path, float)
        d = np.gradient(path, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        up = np.array([0, 0, 1.0]) if abs(d[0][2]) < 0.9 else np.array([1.0, 0, 0])
        rings, normals = [], []
        ang = np.arange(sides) * 2 * math.pi / sides + math.pi / sides
        for p, t in zip(path, d):
            up = up - t * up.dot(t)
            up /= np.linalg.norm(up)
            side = np.cross(t, up)
            n = np.outer(np.cos(ang), side) + np.outer(np.sin(ang), up)
            rings.append(p + n * r)
            normals.append(n)
        m = len(path)
        F = []
        for i in range(m - 1):
            for k in range(sides):
                q = (k + 1) % sides
                a, b, c, e = i * sides + k, i * sides + q, (i + 1) * sides + q, (i + 1) * sides + k
                F += [(a, b, c), (a, c, e)]
        self.add(np.concatenate(rings), np.concatenate(normals), F, rgb, code)
        if caps:
            fan = [(0, i, i + 1) for i in range(1, sides - 1)]
            self.add(rings[0], [-d[0]] * sides, fan, rgb, code)
            self.add(rings[-1], [d[-1]] * sides, fan, rgb, code)

    def lathe(self, profile, rgb, code=30, sides=16, crease=35):
        ang = np.arange(sides) * 2 * math.pi / sides
        ca, sa = np.cos(ang), np.sin(ang)
        prof = np.asarray(profile, float)
        for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
            n = np.array([z1 - z0, -(r1 - r0)])
            if np.linalg.norm(n) < 1e-9:
                continue
            n /= np.linalg.norm(n)
            P = np.concatenate([np.stack([r0 * ca, r0 * sa, np.full(sides, z0)], 1), np.stack([r1 * ca, r1 * sa, np.full(sides, z1)], 1)])
            N = np.tile(np.stack([n[0] * ca, n[0] * sa, np.full(sides, n[1])], 1), (2, 1))
            k = np.arange(sides)
            q = (k + 1) % sides
            self.add(P, N, np.concatenate([np.stack([k, q, q + sides], 1), np.stack([k, q + sides, k + sides], 1)]), rgb, code)

    def arrays(self):
        return np.concatenate(self.P), np.concatenate(self.N), np.concatenate(self.U), np.concatenate(self.C), np.concatenate(self.F)


class Placed:
    def __init__(self, m, x, y, z, turn, tilt, roll):
        self.m, self.t = m, np.array([x, y, z], float)
        a, b, c = math.radians(turn), math.radians(tilt), math.radians(roll)
        rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
        ry = np.array([[math.cos(c), 0, math.sin(c)], [0, 1, 0], [-math.sin(c), 0, math.cos(c)]])
        self.R = rz @ rx @ ry

    def __enter__(self):
        R, t = self.m.stack[-1]
        self.m.stack.append((R @ self.R, R @ self.t + t))
        return self.m

    def __exit__(self, *_):
        self.m.stack.pop()


def weld(P, N, U, C, F):
    key = np.concatenate([np.round(P * 4096), np.round(N * 127), np.round(U * 4096), np.round(C * 4)], 1).astype(np.int64)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    F = inverse.reshape(-1)[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    order = np.full(len(first), -1)
    seen = F.reshape(-1)
    _, at = np.unique(seen, return_index=True)
    ranked = seen[np.sort(at)]
    order[ranked] = np.arange(len(ranked))
    return P[first][ranked], N[first][ranked], U[first][ranked], C[first][ranked], order[F]


def settle(P, N, U, C, F):
    T = P[F]
    face = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    size = np.linalg.norm(face, axis=1)
    flat = np.linalg.norm(N, axis=1) < 0.5
    if flat.any():
        _, spot = np.unique(np.round(P, 4), axis=0, return_inverse=True)
        spot = spot.reshape(-1)
        pull = np.zeros((spot.max() + 1, 3))
        for k in range(3):
            np.add.at(pull, spot[F[:, k]], face)
        N = N.copy()
        N[flat] = pull[spot[flat]]
        still = np.linalg.norm(N, axis=1) < 1e-9
        N[still] = (0, 1, 0)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
    unit = face / np.maximum(size, 1e-12)[:, None]
    lean = np.einsum("ij,ikj->ik", unit, N[F])
    span = np.ptp(P, axis=0).max()
    turned = (lean < -0.25) & (size > 8e-5 * span * span)[:, None]
    t, k = np.nonzero(turned)
    if len(t) and len(P) + len(t) <= 65535:
        old = F[t, k]
        F = F.copy()
        F[t, k] = len(P) + np.arange(len(t))
        P, U, C = np.concatenate([P, P[old]]), np.concatenate([U, U[old]]), np.concatenate([C, C[old]])
        N = np.concatenate([N, unit[t]])
    return P, N, U, C, F


def save(path, name, arrays, shift, placed=False):
    P, N, U, C, F = arrays
    P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1) + shift
    N = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1)
    P, N, U, C, F = settle(P, N, U, C, F)
    P = np.round(P * 4096) / 4096
    N = np.round(N * 127) / 127
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    N = np.round(N * 1024) / 1024
    layered = (C[:, 3] < 62) & (C[:, 3] != 41)
    U = U.copy()
    if layered.any() and not placed:
        U[layered] += np.maximum(np.ceil(1.05 - U[layered].min(0)), 0)
    U = np.round(U * 2048) / 2048
    rgb = np.clip(np.round(C[:, :3]), 0, 255) * 257
    a = np.where(C[:, 3] == SHEET, 248 * 257, np.round(C[:, 3] / 64 * 65535))
    color = np.concatenate([rgb, a[:, None]], 1).astype("<u2")
    assert len(P) <= 65535, f"{name} has {len(P)} vertices"
    index = F.astype("<u2").reshape(-1)
    blobs = [P.astype("<f4").tobytes(), N.astype("<f4").tobytes(), U.astype("<f4").tobytes(), color.tobytes(), index.tobytes()]
    views, body = [], b""
    for i, b in enumerate(blobs):
        views.append({"buffer": 0, "byteOffset": len(body), "byteLength": len(b), "target": 34963 if i == 4 else 34962})
        body += b + b"\0" * (-len(b) % 4)
    q = P.astype("<f4")
    acc = [
        {"bufferView": 0, "componentType": 5126, "count": len(P), "type": "VEC3", "min": q.min(0).tolist(), "max": q.max(0).tolist()},
        {"bufferView": 1, "componentType": 5126, "count": len(P), "type": "VEC3"},
        {"bufferView": 2, "componentType": 5126, "count": len(P), "type": "VEC2"},
        {"bufferView": 3, "componentType": 5123, "normalized": True, "count": len(P), "type": "VEC4"},
        {"bufferView": 4, "componentType": 5123, "count": len(index), "type": "SCALAR"},
    ]
    doc = {
        "asset": {"version": "2.0", "generator": "ironflare suburb hipoly"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": name}],
        "materials": [{"name": "kit", "doubleSided": True, "pbrMetallicRoughness": {"metallicFactor": 0}}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}],
        "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(body)}],
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    raw = struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(body)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(body), 0x004E4942) + body
    open(path, "wb").write(raw)
    return len(F), len(P), len(raw)
