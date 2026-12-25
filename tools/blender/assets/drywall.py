import json
import struct
import sys
from pathlib import Path

import numpy as np

OUT = Path(sys.argv[1])
SEED = 41
HALF, TOP, DEEP = 1.985, 1.352, 0.372
SHEET = (0.379, 0.804, 0.118, 0.19)
WAVES = np.random.default_rng(SEED).uniform(0, 6.28, (24, 3))


def noise(p, k):
    a, b, c = WAVES[k % 24]

    return np.sin(p[:, 0] * 9 + a) * np.cos(p[:, 1] * 11 + b) + 0.6 * np.sin(p[:, 2] * 17 + p[:, 0] * 14 + c)


def bed(row, x, beds):
    if row == 0:
        return np.zeros_like(x) - 0.04

    a, b, c = WAVES[(row * 5) % 24]

    return beds[row] + 0.022 * np.sin(x * 2.3 + a) + 0.014 * np.sin(x * 5.1 + b)


def patch(nu, nv, origin, du, dv):
    u, v = np.meshgrid(np.linspace(-1, 1, nu + 1), np.linspace(-1, 1, nv + 1))
    p = np.asarray(origin, float) + u.reshape(-1, 1) * np.asarray(du, float) + v.reshape(-1, 1) * np.asarray(dv, float)
    f = []

    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            f += [(a, a + 1, a + nu + 2), (a, a + nu + 2, a + nu + 1)]

    return p, np.array(f)


def cube(nx, ny, nz, faces):
    parts = {
        "front": ((0, 0, 1), (1, 0, 0), (0, 1, 0), nx, ny),
        "back": ((0, 0, -1), (-1, 0, 0), (0, 1, 0), nx, ny),
        "right": ((1, 0, 0), (0, 0, -1), (0, 1, 0), nz, ny),
        "left": ((-1, 0, 0), (0, 0, 1), (0, 1, 0), nz, ny),
        "top": ((0, 1, 0), (1, 0, 0), (0, 0, -1), nx, nz),
        "bottom": ((0, -1, 0), (1, 0, 0), (0, 0, 1), nx, nz),
    }
    ps, fs, n = [], [], 0

    for name in faces:
        o, du, dv, nu, nv = parts[name]
        p, f = patch(nu, nv, o, du, dv)
        ps.append(p)
        fs.append(f + n)
        n += len(p)

    p = np.concatenate(ps)
    keys, back = np.unique(np.round(p, 5), axis=0, return_inverse=True)

    return keys, back.reshape(-1)[np.concatenate(fs)]


class Mesh:
    def __init__(self):
        self.p, self.n, self.t, self.c, self.f, self.count = [], [], [], [], [], 0

    def add(self, p, n, t, c, f):
        self.p.append(p)
        self.n.append(n)
        self.t.append(t)
        self.c.append(c)
        self.f.append(f + self.count)
        self.count += len(p)


def normals(p, f):
    g = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    n = np.zeros_like(p)

    for k in range(3):
        np.add.at(n, f[:, k], g)

    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def stone(mesh, rng, corners, z0, z1, grid, faces, k, face_z):
    p, f = cube(*grid, faces)
    power = 5.0
    r = p / (np.abs(p) ** power).sum(1, keepdims=True) ** (1 / power)
    r = r * 0.55 + 0.45 * np.clip(p, -0.94, 0.94) * [1, 1, 1]
    u, v = (r[:, 0] + 1) / 2, (r[:, 1] + 1) / 2
    (x00, y00), (x10, y10), (x11, y11), (x01, y01) = corners
    x = (x00 * (1 - u) + x10 * u) * (1 - v) + (x01 * (1 - u) + x11 * u) * v
    y = (y00 * (1 - u) + y10 * u) * (1 - v) + (y01 * (1 - u) + y11 * u) * v
    z = z0 + (z1 - z0) * (r[:, 2] + 1) / 2
    q = np.stack([x, y, z], 1)
    bump = noise(q * 1.6, k) * 0.006 + noise(q * 3.7, k + 7) * 0.0035
    n = normals(q, f)
    q = q + n * bump[:, None]
    lean = rng.uniform(-0.05, 0.05, 2)
    out = np.clip(p[:, 2] * np.sign(z1 - z0), 0, 1) if face_z else np.zeros(len(p))
    q[:, 2] += np.sign(z1 - z0) * out * (lean[0] * p[:, 0] + lean[1] * p[:, 1]) * 0.35
    q[:, 0] = np.clip(q[:, 0], -1.999, 1.999)
    q[:, 2] = np.clip(q[:, 2], -0.384, 0.384)
    q[:, 1] = np.minimum(q[:, 1], 1.36)

    if np.sign(z1 - z0) < 0:
        f = f[:, ::-1]

    n = normals(q, f)
    size = np.array([SHEET[2] / 1.05, SHEET[3] / 1.05])
    a = np.stack([q[:, 0] + 0.6 * q[:, 2], q[:, 1] - 0.5 * q[:, 2]], 1)
    a = (a - a.min(0)) * size
    base = np.array(SHEET[:2]) + rng.random(2) * np.maximum(np.array(SHEET[2:]) - a.max(0), 0)
    t = base + a
    t = np.clip(t, np.array(SHEET[:2]), np.array(SHEET[:2]) + np.array(SHEET[2:]))
    edge = np.abs(p[:, 2] - 1) / 2 if face_z else np.clip(-p[:, 1], 0, 1) * 0.6
    ao = 1 - 0.5 * np.clip(edge, 0, 1)
    ground = 0.72 + 0.28 * np.clip(q[:, 1] / 0.3, 0, 1)
    tone = rng.uniform(0.80, 1.04)
    warm = rng.uniform(-0.05, 0.05)
    c = np.stack([np.full(len(p), 0.86 + warm * 0.4), np.full(len(p), 0.88), np.full(len(p), 0.90 - warm)], 1) * (tone * ao * ground)[:, None]
    mesh.add(q, n, t, c, f)


def layout(rng, side):
    beds = [0.0]

    while beds[-1] < 0.93:
        beds.append(beds[-1] + rng.uniform(0.125, 0.235))

    beds[-1] = 1.13
    beds = np.array(beds)
    beds[1:-1] *= 1.0
    rows = len(beds) - 1
    taken = [[] for _ in range(rows)]
    out = []

    for r in range(0, rows - 1):
        for x in np.arange(-1.6, 1.5, 0.62):
            if rng.random() > 0.3 or beds[r + 2] - beds[r] > 0.42:
                continue

            a = x + rng.uniform(0, 0.25)
            b = a + rng.uniform(0.3, 0.48)

            if any(a < d + 0.2 and b > c - 0.2 for rr in (r, r + 1) for c, d in taken[rr]):
                continue

            taken[r].append((a, b))
            taken[r + 1].append((a, b))
            out.append((a, b, r, r + 2))

    for r in range(rows):
        ends = -HALF + (0.055 if r % 2 else 0), HALF - (0 if r % 2 else 0.055)
        stops = sorted(taken[r])
        cursor = ends[0]

        for a, b in stops + [(ends[1], ends[1])]:
            while a - cursor > 0.02:
                wide = rng.uniform(0.2, 0.46) if rng.random() < 0.85 else rng.uniform(0.13, 0.2)

                if a - cursor - wide < 0.14:
                    wide = a - cursor if a - cursor < 0.52 else (a - cursor) / 2

                out.append((cursor, cursor + wide, r, r + 1))
                cursor += wide

            cursor = b

    return beds, out


def build(level):
    rng = np.random.default_rng(SEED)
    mesh = Mesh()
    core_z = 0.29
    p, f = cube(1, 1, 1, ["front", "back", "right", "left", "top"])
    q = p * [1.9, 0.58, core_z] + [0, 0.52, 0]
    hard, order = q[f].reshape(-1, 3), np.arange(len(f) * 3).reshape(-1, 3)
    mesh.add(hard, np.repeat(np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]), 3, 0) / np.linalg.norm(np.repeat(np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]), 3, 0), axis=1, keepdims=True), np.tile([[0.42, 0.9]], (len(hard), 1)), np.full((len(hard), 3), 0.3), order)
    k = 0
    grid, cap = {0: ((4, 3, 1), (5, 3, 4)), 1: ((1, 1, 1), (2, 1, 2))}[level]

    for side in (1, -1):
        beds, cells = layout(rng, side)

        for a, b, r0, r1 in cells:
            gap = 0.004
            j = rng.uniform(-0.02, 0.02, 4)
            xs = np.array([a + gap, b - gap, b - gap, a + gap])
            xs[[0, 3]] += [j[0], -j[0]] if a > -1.9 else [0, 0]
            xs[[1, 2]] += [j[1], -j[1]] if b < 1.9 else [0, 0]
            lo, hi = bed(r0, xs[:2], beds) + gap, bed(r1, xs[2:], beds) - gap
            corners = [(xs[0], lo[0]), (xs[1], lo[1]), (xs[2], hi[0]), (xs[3], hi[1])]
            proud = rng.uniform(0.325, DEEP) - 0.02 * (r0 / 6)
            stone(mesh, rng, corners, side * 0.24, side * proud, grid, ["front", "right", "left", "top", "bottom"], k, True)
            k += 1

    for end in (-1, 1):
        y = 0.0

        while y < 1.0:
            high = min(rng.uniform(0.16, 0.26), 1.12 - y)
            split = rng.uniform(-0.1, 0.1)

            for z0, z1 in ((-0.26, split), (split, 0.26)):
                x0, x1 = end * 1.75, end * rng.uniform(1.93, 1.975)
                a, b = min(x0, x1), max(x0, x1)
                stone(mesh, rng, [(a, y), (b, y), (b, y + high), (a, y + high)], z0 + 0.004, z1 - 0.004, (1, 2, 2) if level == 0 else (1, 1, 1), ["left" if end < 0 else "right", "top", "front", "back"], k, False)
                k += 1

            y += high

    x = -HALF

    while x < HALF - 0.02:
        wide = rng.uniform(0.3, 0.58)

        if HALF - x - wide < 0.26:
            wide = HALF - x if HALF - x < 0.66 else (HALF - x) / 2

        split = rng.random() < 0.45
        spans = [(-0.375, rng.uniform(-0.08, 0.08))] if split else [(-rng.uniform(0.34, 0.378), rng.uniform(0.34, 0.378))]

        if split:
            spans.append((spans[0][1], 0.375))

        for z0, z1 in spans:
            high = rng.uniform(1.235, TOP)
            tilt = rng.uniform(-0.02, 0.02)
            low = 1.075
            corners = [(x + 0.005 + rng.uniform(0, 0.02), low), (x + wide - 0.005 - rng.uniform(0, 0.02), low), (x + wide - 0.005 - rng.uniform(0, 0.03), high + tilt), (x + 0.005 + rng.uniform(0, 0.03), high - tilt)]
            stone(mesh, rng, corners, z0 + 0.004, z1 - 0.004, cap, ["front", "back", "right", "left", "top", "bottom"], k, False)
            k += 1

        x += wide

    return mesh


def write(path, mesh):
    p, n, t, c = (np.concatenate(v) for v in (mesh.p, mesh.n, mesh.t, mesh.c))
    f = np.concatenate(mesh.f).reshape(-1)
    c = np.concatenate([np.clip(np.rint(c * 255), 0, 255), np.full((len(c), 1), 255)], 1).astype("u1")
    blobs = [p.astype("<f4"), n.astype("<f4"), t.astype("<f4"), c, f.astype("<u2")]
    assert len(p) < 65536
    raw, views = b"", []

    for i, b in enumerate(blobs):
        d = b.tobytes()
        views.append({"buffer": 0, "byteOffset": len(raw), "byteLength": len(d), "target": 34963 if i == 4 else 34962})
        raw += d + b"\0" * (-len(d) % 4)

    kinds = [("VEC3", 5126), ("VEC3", 5126), ("VEC2", 5126), ("VEC4", 5121), ("SCALAR", 5123)]
    acc = [{"bufferView": i, "componentType": k[1], "count": len(blobs[i]), "type": k[0]} for i, k in enumerate(kinds)]
    acc[0].update(min=p.min(0).astype("f4").tolist(), max=p.max(0).astype("f4").tolist())
    acc[3]["normalized"] = True
    j = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}], "materials": [{"name": "kit", "pbrMetallicRoughness": {"metallicFactor": 0}}], "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}], "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(raw)}]}
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(raw)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(raw), b"BIN\0") + raw)
    print(path.name, len(f) // 3, "tris", path.stat().st_size, p.min(0), p.max(0))


write(OUT / "swall.isle.pc.glb", build(0))
write(OUT / "swall.isle.pc.lod1.glb", build(1))
