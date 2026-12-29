"""Harbour net heap: folded net sheets, a rope and floats in place of the built blob pile.

python3 tools/blender/islandkit/nets.py OUTPUT_FOLDER

Writes nets.glb, its two LODs and flat AO. Run it after every other islands pass, it replaces
what build.py makes under the same names.
"""
import json, struct, sys, math, random
from pathlib import Path
import numpy as np

NET, FLOAT, WOOD = (28, 120, 32)

class M:

    def __init__(s):
        s.p = []
        s.n = []
        s.u = []
        s.c = []
        s.i = []

    def v(s, p, n, u, c, a):
        s.p.append(p)
        s.n.append(n / (np.linalg.norm(n) + 1e-09))
        s.u.append(u)
        s.c.append((*np.clip(c, 0, 255), a))

        return len(s.p) - 1

    def q(s, a, b, c, d):
        s.i += [(a, b, c), (a, c, d)]

def hashv(*k):
    r = random.Random(repr(k))

    return r.random()

def chaikin(pts, k):
    for _ in range(k):
        out = [pts[0]]

        for a, b in zip(pts, pts[1:]):
            out += [a * 0.75 + b * 0.25, a * 0.25 + b * 0.75]
        pts = out + [pts[-1]]

    return np.array(pts)

def resample(pts, n):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    t = np.linspace(0, d[-1], n)

    return (np.stack([np.interp(t, d, pts[:, k]) for k in range(3)], 1), t)

def bundle(m, ctrl, n, sides, r, tones, seed, arc=(-28, 208), squash=0.92):
    P, t = resample(chaikin([np.array(p, float) for p in ctrl], 2), n)
    rows = []
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    ang = np.radians(np.linspace(arc[0], arc[1], sides + 1))

    for k in range(n):
        side = np.cross([0, 1, 0], T[k])
        side /= np.linalg.norm(side)
        up = np.cross(T[k], side)
        row = []
        end = min(1, 0.55 + 0.45 * min(t[k], t[-1] - t[k]) / 0.12)
        w = r * (1 + 0.2 * math.sin(t[k] * 7.3 + seed) + 0.1 * math.sin(t[k] * 17.1 + seed * 2.1)) * end

        for h, a in enumerate(ang):
            f = 1 + 0.13 * (hashv(seed, round(float(t[k]) * 3), h) - 0.5) * 2
            d = side * math.cos(a) * 1.12 + up * math.sin(a) * squash
            p = P[k] + d * w * f
            p[1] = max(p[1], 0.03)
            top = max(0, math.sin(a))
            fold = 0.8 if (h + k) % 2 else 1.12
            lit = (0.2 + 0.95 * top ** 0.8) * fold * (0.8 + 0.35 * min(1, p[1] / 0.34))
            tone = np.array(tones[0]) * (1 - top) + np.array(tones[1]) * top
            nrm = side * math.cos(a) + up * math.sin(a) + T[k] * (0.28 if (h + k) % 2 else -0.28)
            u = (t[k] * 8 + seed * 0.37, (a - math.pi / 2) * r * 1.05 * 8)
            row.append(m.v(p, nrm, u, tone * lit, NET))
        rows.append(row)

    for a, b in zip(rows, rows[1:]):
        for h in range(sides):
            m.q(a[h], a[h + 1], b[h + 1], b[h])

def cord(m, ctrl, n, r, col, sides=3):
    P, t = resample(chaikin([np.array(p, float) for p in ctrl], 2), n)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    rows = []

    for k in range(n):
        side = np.cross([0, 1, 0], T[k])
        side /= np.linalg.norm(side) + 1e-09
        up = np.cross(T[k], side)
        row = []

        for h in range(sides + 1):
            a = 2 * math.pi * h / sides + math.pi / 2
            d = side * math.cos(a) + up * math.sin(a)
            tw = 1.12 if k % 2 else 0.74
            row.append(m.v(P[k] + d * r, d, (t[k] * 3, h * 0.3), np.array(col) * (0.62 + 0.45 * max(0, d[1])) * tw, FLOAT))
        rows.append(row)

    for a, b in zip(rows, rows[1:]):
        for h in range(sides):
            m.q(a[h], a[h + 1], b[h + 1], b[h])

def buoy(m, c, r, seg, rings, col, yaw):
    c = np.array(c, float)
    rows = []
    ax = np.array([math.cos(yaw), 0.18, math.sin(yaw)])
    ax /= np.linalg.norm(ax)
    s = np.cross([0, 1, 0], ax)
    s /= np.linalg.norm(s)
    w = np.cross(ax, s)

    def vert(d, shape):
        n = d
        p = c + shape
        up = 0.5 + 0.5 * n[1]
        shade = 0.34 + 0.8 * up ** 1.3
        hot = max(0, n @ np.array([-0.3, 0.86, -0.41])) ** 9

        return m.v(p, n, (n[0] * 0.18 + 0.5, n[2] * 0.18 + 0.5), np.array(col) * shade + np.array([70, 62, 54]) * hot, FLOAT)
    a0 = vert(ax, ax * r * 1.12)
    a1 = vert(-ax, -ax * r * 1.12)

    for k in range(1, rings + 1):
        th = math.pi * k / (rings + 1)
        rows.append([vert(ax * math.cos(th) + (s * math.cos(2 * math.pi * h / seg) + w * math.sin(2 * math.pi * h / seg)) * math.sin(th), (ax * math.cos(th) * 1.12 + (s * math.cos(2 * math.pi * h / seg) + w * math.sin(2 * math.pi * h / seg)) * math.sin(th)) * r) for h in range(seg)])

    for h in range(seg):
        g = (h + 1) % seg
        m.i.append((a0, rows[0][h], rows[0][g]))
        m.i.append((a1, rows[-1][g], rows[-1][h]))

        for x, y in zip(rows, rows[1:]):
            m.q(x[h], y[h], y[g], x[g])

ARC = (-5, 185)
OCH = ((92, 82, 44), (176, 160, 98))
GRN = ((40, 66, 48), (92, 128, 92))
BLU = ((34, 58, 76), (84, 122, 146))
RED = (198, 84, 58)
ROPE = (168, 142, 92)

def flake(cx, cz, hx, hz, rows, yaw, h0, h1, seed, wob=0.05):
    pts = []
    c, s = (math.cos(yaw), math.sin(yaw))

    for k in range(rows):
        z = -hz + 2 * hz * k / (rows - 1)
        reach = hx * math.sqrt(max(0.12, 1 - (z / (hz * 1.18)) ** 2))
        xs = np.linspace(-1, 1, 5) * (1 if k % 2 == 0 else -1)

        for f in xs:
            e = reach * (0.9 + 0.16 * hashv(seed, k, f > 0))
            x = f * e
            zz = z + wob * math.sin(f * 3.1 + k * 1.7 + seed)
            y = h0 + (h1 - h0) * max(0, 1 - abs(f) ** 2.4) * max(0, 1 - (abs(z) / (hz * 1.25)) ** 2) + 0.022 * math.sin(k * 2.4 + seed)
            pts.append((cx + x * c + zz * s, y, cz - x * s + zz * c))

    return pts

PATCH = [(-0.22, 0.08, 0.5, 0.36, 0.55), (0.42, -0.12, 0.36, 0.21, -0.75)]

def dome(x, z):
    return 0.035 + 0.37 * max(0, 1 - (x / 0.93) ** 2) ** 0.62 * max(0, 1 - (z / 0.68) ** 2) ** 0.62 * (1 + 0.1 * math.sin(x * 5 + 1) * math.cos(z * 4))

def deep(seed, x, z):
    a = math.sin(x * 5.1 + seed * 1.7 + z * 3.3) * 0.5 + math.sin(x * 8.7 - z * 6.1 + seed) * 0.3 + math.sin(z * 11.3 + seed * 2.9 + x * 2.1) * 0.35

    return min(1, max(0.12, 0.55 + 0.62 * a))

def sheet(m, cx, cz, hx, hz, yaw, across, along, tones, seed, ground, amp, puff):
    c, s = (math.cos(yaw), math.sin(yaw))
    rows = []
    pos = []

    for i in range(across + 1):
        v = -1 + 2 * i / across + 0.75 / across * (hashv(seed, 'z', i) - 0.5) * 2 * (0 < i < across)
        half = math.sqrt(max(0, 1 - abs(v) ** 2.6)) * 0.8 + 0.2
        row = []
        e0 = 0.9 + 0.18 * hashv(seed, i // 2, 0)
        e1 = 0.9 + 0.18 * hashv(seed, i // 2, 1)
        ridge = i % 2

        for k in range(along + 1):
            f = -1 + 2 * k / along
            x = f * hx * half * (e0 if f < 0 else e1)
            z = v * hz + hz * (0.3 * (f * f - 0.4) * (1 if seed % 2 else -1) + 0.13 * math.sin(f * 2.6 + seed + v * 2) + 0.07 * math.sin(f * 5.5 + seed * 2)) * (1 - v * v)
            wx = cx + x * c + z * s
            wz = cz - x * s + z * c
            rim = min(1, (1 - abs(f)) * 2.4) * min(1, (1 - abs(v)) * 4.5)
            dp = deep(seed, wx, wz)
            am = amp * (0.35 + 1.0 * dp) * (0.35 + 0.65 * rim)
            if ground:
                for ex, ez, ax, az, ya in PATCH:
                    dx, dz = (wx - ex, wz - ez)
                    px = dx * math.cos(ya) - dz * math.sin(ya)
                    pz = dx * math.sin(ya) + dz * math.cos(ya)
                    if (px / ax) ** 2 + (pz / az) ** 2 < 1:
                        am = -0.028 if ridge else 0.045
            if ground:
                y = max(0.03, dome(wx, wz) * (1 if rim > 0 else 0) + (am if ridge else -am) * (1 if rim > 0 else 0))
                y = y if rim > 0 else 0.035 if ridge else 0.012
            else:
                y = dome(wx, wz) + (puff + (am if ridge else -am) if rim > 0 else -0.035 if not ridge else 0.02)
            row.append((np.array([wx, y, wz]), ridge, rim))
        pos.append(row)
    arc = 0
    idx = []

    for i, row in enumerate(pos):
        if i:
            arc += float(np.mean([np.linalg.norm(p[0] - q[0]) for p, q in zip(row, pos[i - 1])]))
        d = 0
        out = []

        for k, (p, ridge, rim) in enumerate(row):
            if k:
                d += float(np.linalg.norm(p - row[k - 1][0]))
            i0, i1 = (max(0, i - 2), min(across, i + 2))
            k0, k1 = (max(0, k - 1), min(along, k + 1))
            n = np.cross(pos[i1][k][0] - pos[i0][k][0], pos[i][k1][0] - pos[i][k0][0])
            n = n / (np.linalg.norm(n) + 1e-09)
            n = n if n[1] > 0 else -n
            dp = deep(seed, p[0], p[2])
            lit = (0.8 + (0.32 if ridge else -0.5) * dp) * (0.62 + 0.45 * min(1, p[1] / 0.36)) * (0.88 + 0.24 * hashv(seed, i, k, 't'))
            out.append(m.v(p, n + np.array([0, 0.25, 0]), (d * 3.1 + seed * 0.31, arc * 3.1), (np.array(tones[1]) * (1 - 0.55 * (not ridge) * dp) + np.array(tones[0]) * (0.55 * (not ridge) * dp)) * lit * 0.86, NET))
        idx.append(out)

    for x, y in zip(idx, idx[1:]):
        for k in range(along):
            if (k + seed) % 2:
                m.i += [(x[k], y[k], y[k + 1]), (x[k], y[k + 1], x[k + 1])]
            else:
                m.i += [(x[k], y[k], x[k + 1]), (x[k + 1], y[k], y[k + 1])]

def open_weave(m, level):
    # A single layer of real, see-through knotted mesh, pulled across the
    # near shoulder. Crossings sample the same curved surface in both axes.
    # Pay for the open diamonds by simplifying the covered sheet underneath.
    size = (6, 4, 2)[level]
    def knot(i, j):
        u, v = (i + j) / size - 1, (i - j) / size
        x, z = -0.14 + 0.69 * u, 0.30 + 0.43 * v - 0.15 * u
        return np.array([x, max(0.012, dome(x, z) + 0.105 - 0.105 * (v * v + u * u)), z])
    for axis in range(2):
        for i in range(size + 1):
            last = None
            for j in range(size + 1):
                a, b = (i, j) if axis else (j, i)
                p = knot(a, b)
                n = np.cross(knot(a + 0.1, b) - p, knot(a, b + 0.1) - p)
                if n[1] < 0:
                    n = -n
                n /= np.linalg.norm(n)
                edge = knot(a + axis, b + 1 - axis) - p
                width = 0.009 if i in (0, size) else 0.0058
                across = edge * (width / np.linalg.norm(edge))
                tint = np.array((204, 184, 119)) * (0.84 + 0.22 * n[1])
                pair = [m.v(p + across * side, n, (0.4, 0.5), tint, FLOAT) for side in (-1, 1)]
                if last:
                    m.q(*last, *pair[::-1])
                last = pair


def make(l):
    m = M()
    sheet(m, 0, 0, 0.9, 0.68, 0.0, *[(12, 5), (10, 4), (6, 3)][l], OCH, 1, True, 0.052, 0)
    sheet(m, -0.22, 0.08, 0.5, 0.36, 0.55, *[(8, 4), (6, 3), (4, 2)][l], GRN, 4, False, 0.042, 0.055)
    sheet(m, 0.42, -0.12, 0.36, 0.2, -0.75, *[(4, 4), (4, 3), (3, 2)][l], BLU, 9, False, 0.036, 0.054)
    open_weave(m, l)
    top = lambda x, z, u: (x, dome(x, z) + u, z)
    line = [top(-0.86, -0.2, 0.03), top(-0.5, -0.28, 0.12), top(-0.14, -0.16, 0.16),
            top(0.14, 0.06, 0.15), top(0.4, 0.26, 0.14), top(0.66, 0.22, 0.10), top(0.88, 0.05, 0.04)]
    n = (9, 6, 4)[l]
    cord(m, line, n, 0.018, ROPE)
    points, _ = resample(chaikin([np.array(p) for p in line], 2), n)
    # Position the floats on the sampled polyline actually submitted at this LOD.
    for k, t in enumerate((0.13, 0.32, 0.52, 0.70, 0.87)):
        u = t * (n - 1)
        a, b = points[int(u):int(u) + 2]
        centre = a + (b - a) * (u % 1)
        buoy(m, centre, 0.069, (6, 5, 4)[l], (2, 1, 1)[l],
             RED if k != 2 else (214, 206, 190), math.atan2(b[2] - a[2], b[0] - a[0]))
    return m

def write(m, out):
    P = np.array(m.p)
    s = max(np.abs(P).max() / 32767, 1e-09)
    I = np.array(m.i)
    n = len(P)
    fn = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    vn = np.array(m.n)[I].sum(1)
    bad = (fn * vn).sum(1) < 0
    I[bad] = I[bad][:, [0, 2, 1]]
    Q = np.round(P / s).astype('<i2')
    U = np.array(m.u)
    U = U - np.floor(U.min(0))
    u = np.round((U + 28) / 64 * 65535).astype('<u2')
    N = np.array(m.n)
    N = np.round(N * 127).astype('i1')
    C = np.array(m.c)
    C[:, 3] = [x[3] for x in m.c]
    C = np.round(C).astype('u1')
    bufs = [np.c_[Q, np.zeros(n, '<i2')].astype('<i2').tobytes(), np.c_[N, np.zeros(n, 'i1')].astype('i1').tobytes(), u.tobytes(), C.tobytes(), I.astype('<u2').tobytes()]
    views = []
    offset = 0

    for k, b in enumerate(bufs):
        view = {'buffer': 0, 'byteOffset': offset, 'byteLength': len(b), 'target': 34963 if k == 4 else 34962}

        if k < 2:
            view['byteStride'] = (8, 4)[k]

        views.append(view)
        offset += len(b)

    accessors = [
        {'bufferView': 0, 'componentType': 5122, 'count': n, 'type': 'VEC3', 'min': Q.min(0).tolist(), 'max': Q.max(0).tolist(), 'normalized': False},
        {'bufferView': 1, 'componentType': 5120, 'count': n, 'type': 'VEC3', 'normalized': True},
        {'bufferView': 2, 'componentType': 5123, 'count': n, 'type': 'VEC2', 'normalized': True},
        {'bufferView': 3, 'componentType': 5121, 'normalized': True, 'count': n, 'type': 'VEC4'},
        {'bufferView': 4, 'componentType': 5123, 'count': I.size, 'type': 'SCALAR'},
    ]
    body = b''.join(bufs)
    body += b'\x00' * (-len(body) % 4)
    j = {
        'extensionsUsed': ['KHR_mesh_quantization'],
        'extensionsRequired': ['KHR_mesh_quantization'],
        'asset': {'version': '2.0', 'generator': 'dronefire islandkit'},
        'scene': 0,
        'scenes': [{'nodes': [0]}],
        'nodes': [{'mesh': 0, 'scale': [float(s)] * 3}],
        'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2, 'COLOR_0': 3}, 'indices': 4, 'material': 0}]}],
        'materials': [{'name': 'kit', 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0, 'roughnessFactor': 1}}],
        'buffers': [{'byteLength': len(body)}],
        'bufferViews': views,
        'accessors': accessors,
    }
    h = json.dumps(j, separators=(',', ':')).encode()
    h += b' ' * (-len(h) % 4)
    open(out, 'wb').write(struct.pack('<III', 1179937895, 2, 28 + len(h) + len(body)) + struct.pack('<II', len(h), 1313821514) + h + struct.pack('<II', len(body), 5130562) + body)
    print(out, 'verts', n, 'tris', len(I), 'min', P.min(0).round(3), 'max', P.max(0).round(3), 'flipped', int(bad.sum()))

def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)

    for level, suffix in enumerate(('', '.lod1', '.lod2')):
        path = out / f'nets{suffix}.glb'
        mesh = make(level)
        write(mesh, path)
        path.with_suffix('.ao').write_bytes(b'\x02' + b'\xf0' * len(mesh.p))


if __name__ == '__main__':
    main()
