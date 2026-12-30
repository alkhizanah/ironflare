import json
import math
import struct
import sys
from pathlib import Path
import numpy as np

out = Path(__file__).resolve().parents[2] / "src/client/assets/cars/veloce"
colors = [
    ("Porcelain", "d8dcdf", 0.66, 0.175),
    ("Rubber", "232529", 0.0, 0.68),
    ("Champagne", "b6916e", 0.84, 0.255),
    ("Obsidian", "13171c", 0.24, 0.46),
    ("Titanium", "928e8b", 0.79, 0.33),
    ("Nickel", "d6dbe0", 0.92, 0.16),
    ("Tungsten", "414349", 0.72, 0.27),
    ("Carbon", "292e36", 0.42, 0.405),
    ("Diamond", "fff1d8", 0.13, 0.12),
    ("Sunset", "ff9d43", 0.19, 0.20),
    ("Ruby", "ff2717", 0.21, 0.16),
    ("Eclipse", "35404d", 0.42, 0.105),
]
pi = math.pi
cs, sn = math.cos, math.sin
V = np.asarray


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def lerp(a, b, t):
    return (1 - t) * V(a) + t * V(b)


def sample(arr, x):
    a = V(arr, float)
    if a[0, 0] > a[-1, 0]:
        a = a[::-1]
    x = np.clip(x, a[0, 0], a[-1, 0])
    i = max(0, min(len(a) - 2, np.searchsorted(a[:, 0], x) - 1))
    p, q = a[i : i + 2]
    h = q[0] - p[0]
    t = (x - p[0]) / h

    def slope(k):
        left = a[max(0, k - 1)]
        r = a[min(k + 1, len(a) - 1)]
        return (r[1:] - left[1:]) / (r[0] - left[0])

    return lerp(p[1:], q[1:], t * t * (3 - 2 * t)) + h * t * (1 - t) * ((1 - t) * slope(i) - t * slope(i + 1))


def curved(points, steps=2):
    points = V(points, float)
    slope = np.gradient(points, axis=0)
    rows = []
    for i in range(len(points) - 1):
        for j in range(steps):
            t = j / steps
            rows.append(
                lerp(points[i], points[i + 1], t * t * (3 - 2 * t))
                + t * (1 - t) * ((1 - t) * slope[i] - t * slope[i + 1])
            )
    return V([*rows, points[-1]])


def glmat(i, palette=colors):
    name, h, m, r = palette[i]
    c = [int(h[j : j + 2], 16) / 255 for j in (0, 2, 4)]
    a = {
        "name": name,
        "pbrMetallicRoughness": {
            "baseColorFactor": [*c, 0.79 if i == 11 else 1],
            "metallicFactor": m,
            "roughnessFactor": r,
        },
    }
    if i in (8, 9, 10):
        a["emissiveFactor"] = c
    if i == 11:
        a.update(alphaMode="BLEND", doubleSided=True)
    return a


class Model:
    def __init__(self):
        self.parts = [[] for _ in colors]

    def count(self):
        return sum(len(i) for p in self.parts for _, _, i in p)

    def add(self, m, p, n, ix, mirror=True):
        self.parts[m].append((p, n, ix))
        if mirror:
            self.parts[m].append((p * [-1, 1, 1], n * [-1, 1, 1], ix[:, ::-1]))

    def grid(self, rows, m, d=None, mirror=True, skip=None, join=False):
        p = V(rows, float)
        nrow, ncol, _ = p.shape
        p = p.reshape(-1, 3)
        tri = []
        for i in range(nrow - 1):
            for j in range(ncol - 1):
                if skip and skip(i, j):
                    continue
                a = i * ncol + j
                b = a + ncol
                tri.extend(((a, b, b + 1), (a, b + 1, a + 1)))
        if not tri:
            return
        ix = V(tri)
        u, v, w = p[ix].transpose(1, 0, 2)
        norm = np.cross(v - u, w - u)
        valid = np.linalg.norm(norm, axis=1) > 1e-9
        ix = ix[valid]
        norm = norm[valid]
        if len(ix) == 0:
            return
        if d is not None and norm.sum(axis=0) @ d < 0:
            ix = ix[:, ::-1]
            norm = -norm
        n = np.zeros_like(p)
        for i in range(3):
            np.add.at(n, ix[:, i], unit(norm))
        if join:
            a = n.reshape(nrow, ncol, 3)
            a[:, 0, :] += a[:, -1, :]
            a[:, -1, :] = a[:, 0, :]
        if mirror:
            n[abs(p[:, 0]) < 0.00001, 0] = 0
        used, inv = np.unique(ix, return_inverse=True)
        self.add(m, p[used], unit(n[used]), inv.reshape(-1, 3), mirror)

    def save(self, name, glass=False, *, folder=out, palette=colors, model="Veloce", brand="Elysium", uv_span=4.76):
        mats = [11] if glass else range(11)
        a = {
            "asset": {"version": "2.0", "generator": f"Ironflare {brand} {model}"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0, "name": model}],
            "meshes": [{"primitives": []}],
            "materials": [glmat(i, palette) for i in mats],
            "accessors": [],
            "bufferViews": [],
        }
        data = bytearray()

        def pack(buf, t, idx=False, mm=False):
            buf = np.array(buf, dtype="<u2" if idx else "<f4")
            while len(data) % 4:
                data.append(0)
            b = buf.tobytes()
            view = {"buffer": 0, "byteOffset": len(data), "byteLength": len(b), "target": 34963 if idx else 34962}
            data.extend(b)
            att = {
                "bufferView": len(a["bufferViews"]),
                "componentType": 5123 if idx else 5126,
                "count": len(buf),
                "type": t,
            }
            if mm:
                att.update(min=buf.min(0).tolist(), max=buf.max(0).tolist())
            a["bufferViews"].append(view)
            a["accessors"].append(att)
            return len(a["accessors"]) - 1

        for matid, m in enumerate(mats):
            if not self.parts[m]:
                continue
            allp = []
            alln = []
            alli = []
            k = 0
            for p, n, i in self.parts[m]:
                allp.append(p)
                alln.append(n)
                alli.append(i + k)
                k += len(p)
            p = np.vstack(allp)
            n = np.vstack(alln)
            if m == 0:
                joints = {}
                for i, v in enumerate(p.round(5)):
                    joints.setdefault(tuple(v), []).append(i)
                for ids in joints.values():
                    if len(ids) < 2:
                        continue
                    normals = n[ids]
                    n[ids] = unit((normals @ normals.T > 0.495) @ normals)
            ix = np.vstack(alli).flatten()
            x, y, z = p.T
            uv = np.stack([0.5 + z / uv_span, 0.5 + np.arctan2(x, y - 0.42) / (2 * pi)], axis=1)
            n[np.linalg.norm(n, axis=1) < 0.1] = [0, 1, 0]
            assert np.isfinite(p).all() and np.isfinite(n).all() and len(p) < 65536
            a["meshes"][0]["primitives"].append(
                {
                    "attributes": {
                        "POSITION": pack(p, "VEC3", mm=True),
                        "NORMAL": pack(n, "VEC3"),
                        "TEXCOORD_0": pack(uv, "VEC2"),
                    },
                    "indices": pack(ix, "SCALAR", True),
                    "material": matid,
                }
            )
        while len(data) % 4:
            data.append(0)
        a["buffers"] = [{"byteLength": len(data)}]
        h = json.dumps(a, separators=(",", ":")).encode()
        h += b" " * (-len(h) % 4)
        (folder / (name + ".glb")).write_bytes(
            struct.pack("<4sIII4s", b"glTF", 2, 28 + len(h) + len(data), len(h), b"JSON")
            + h
            + struct.pack("<I4s", len(data), b"BIN\x00")
            + data
        )
        print(name, self.count(), len(data))


up = (0, 1, 0)
down = (0, -1, 0)
side = (1, 0, 0)
front = (0, 0, 1)
rear = (0, 0, -1)


def ribbon(path, axis, r, m, d, mir=True):
    p = V(path)
    off = V(axis) * V(r).reshape(-1, 1)
    grid([p - off, p + off], m, d, mir)


def tube(path, r, m, k=5, axis=up, mirror=True):
    p = V(path, float)
    if desktop and m in (8, 10):
        p = curved(p, 3)
        if np.ndim(r):
            r = curved(r, 3)
        k = 8
    tang = unit(np.gradient(p, axis=0))
    a = unit(np.cross(tang, axis))
    b = np.cross(tang, a)
    angles = np.arange(k + 1) * 2 * pi / k
    r = np.broadcast_to(r, (len(p),)).reshape(-1, 1)
    rows = [p + r * (a * cs(t) + b * sn(t)) for t in angles]
    grid(V(rows).transpose(1, 0, 2)[:, ::-1], m, None, mirror, join=True)


def closepath(path):
    return V([*path, path[0]])


def box(c, h, m, mirror=True):
    for i in range(3):
        for f in [-1, 1]:
            d = np.eye(3)[i] * f
            a, b = np.eye(3)[i - 1], np.eye(3)[i - 2]
            grid([[c + V(h) * (d + a * u + b * v) for u in [-1, 1]] for v in [-1, 1]], m, d, mirror)


def part(label):
    global last
    print(label, body.count() - last, end=" ")
    last = body.count()


profile = [
    (2.31, 0.933, 0.362, 0.486, 0.531),
    (2.23, 0.954, 0.423, 0.558, 0.574),
    (2.10, 0.974, 0.49, 0.626, 0.619),
    (1.965, 0.986, 0.551, 0.686, 0.66),
    (1.77, 1.001, 0.606, 0.765, 0.722),
    (1.55, 1.009, 0.649, 0.829, 0.79),
    (1.36, 1.011, 0.683, 0.852, 0.816),
    (1.19, 1.006, 0.715, 0.836, 0.8),
    (0.95, 0.993, 0.746, 0.798, 0.762),
    (0.72, 0.946, 0.756, 0.768, 0.723),
    (0.48, 0.87, 0.759, 0.74, 0.68),
    (0.22, 0.827, 0.758, 0.728, 0.668),
    (-0.09, 0.815, 0.763, 0.711, 0.665),
    (-0.36, 0.851, 0.782, 0.715, 0.654),
    (-0.67, 0.946, 0.8, 0.778, 0.685),
    (-0.94, 0.98, 0.813, 0.844, 0.722),
    (-1.14, 1.00, 0.811, 0.889, 0.766),
    (-1.35, 1.012, 0.808, 0.925, 0.828),
    (-1.55, 1.015, 0.793, 0.936, 0.853),
    (-1.75, 1.012, 0.77, 0.921, 0.836),
    (-1.96, 0.998, 0.745, 0.875, 0.80),
    (-2.10, 0.976, 0.729, 0.829, 0.774),
    (-2.23, 0.961, 0.716, 0.786, 0.748),
    (-2.30, 0.954, 0.707, 0.746, 0.704),
]
ports = [
    (2.31, 0.337, 0.427, 0.0),
    (1.87, 0.32, 0.339, 0),
    (1.813, 0.35, 0.38, 0.009),
    (1.77, 0.363, 0.458, 0.026),
    (1.65, 0.397, 0.567, 0.068),
    (1.44, 0.467, 0.651, 0.107),
    (1.17, 0.566, 0.706, 0.116),
    (1.084, 0.605, 0.70, 0.079),
    (1.01, 0.636, 0.676, 0.025),
    (0.95, 0.64, 0.656, 0),
    (0.7, 0.62, 0.67, 0),
    (0.0, 0.615, 0.69, 0),
    (-0.75, 0.538, 0.637, 0),
    (-0.94, 0.554, 0.595, 0.026),
    (-1.08, 0.475, 0.569, 0.073),
    (-1.24, 0.402, 0.474, 0.06),
    (-1.31, 0.38, 0.407, 0.012),
    (-1.36, 0.357, 0.401, 0),
    (-1.60, 0.385, 0.414, 0),
    (-1.64, 0.393, 0.477, 0.035),
    (-1.78, 0.297, 0.545, 0.095),
    (-1.96, 0.228, 0.548, 0.1),
    (-2.08, 0.205, 0.433, 0.054),
    (-2.15, 0.203, 0.243, 0),
    (-2.30, 0.204, 0.25, 0),
]


def bendz(x, z):
    return (
        z
        - 0.37 * max((z - 1.77) / 0.54, 0) ** 1.28 * (x / 0.933) ** 3.45
        + 0.201 * max((-z - 1.96) / 0.34, 0) ** 1.25 * (x / 0.954) ** 3.9
    )


def upper(z):
    w, h, t, e = sample(profile, z)
    left, r, depth = sample(ports, z)
    crest = max(0.807 * w, r + 0.32 * (w - r))

    def height(x):
        f = x / crest
        return h + (t - h) * f**2.35 + 0.018 * sn(pi * f) - 0.012 * sn(2 * pi * f) * min(1, depth * 18)

    shape = [
        (0, h),
        (0.54 * left, height(0.54 * left)),
        (0.885 * left, height(0.885 * left)),
        (left, height(left)),
        (r, height(r)),
        (r + 0.295 * (crest - r), height(r + 0.295 * (crest - r)) + 0.008),
        (crest, t),
        (0.57 * crest + 0.43 * w, 0.91 * t + 0.09 * e),
        (0.154 * crest + 0.846 * w, 0.49 * t + 0.51 * e),
        (w, e),
    ]
    return V([(x, y, bendz(x, z)) for x, y in shape])


def arch(z0, n):
    return [z0 + 0.41 * cs(pi * i / n) for i in range(n + 1)]


def shell():
    global zs, top, env
    n = 32 if desktop else [16, 10, 7][lod]
    f = arch(1.36, n)
    r = arch(-1.55, n)
    zs = (
        [[2.31, 2.23, 2.10, 1.965, 1.86, 1.813], [2.31, 2.13, 1.94, 1.813], [2.31, 2.08, 1.85]][lod]
        + f
        + [
            [0.81, 0.68, 0.55, 0.45, 0.32, 0.15, 0, -0.20, -0.34, -0.48, -0.66, -0.82, -0.94, -1.05],
            [0.78, 0.55, 0.4, 0.15, -0.15, -0.36, -0.65, -0.94],
            [0.74, 0.45, 0, -0.36, -0.77],
        ][lod]
        + r
        + [[-2.06, -2.14, -2.23, -2.3], [-2.09, -2.21, -2.3], [-2.14, -2.3]][lod]
    )
    if desktop:
        zs = [
            t
            for z, nxt in zip(zs, zs[1:])
            for t in ([z, (z + nxt) * 0.5] if (z > 1.771 or -1.04 < z <= 0.951 or z < -1.959) else [z])
        ] + [zs[-1]]
    top = V([upper(z) for z in zs])
    env = top[:, -1]
    selected = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [0, 2, 3, 4, 6, 7, 9], [0, 3, 4, 6, 9]][lod]

    def skip(i, j):
        z = (zs[i] + zs[i + 1]) / 2
        if z < 0.855 and z > -0.84 and selected[j] < 2 and lod != 2:
            return True
        return selected[j] == 3 and cut(z)

    def cut(z):
        return lod < 2 and (1.016 < z < 1.828 or -1.31 < z < -0.921 or -2.14 < z < -1.63)

    if desktop:
        loft = curved(top.transpose(1, 0, 2)).transpose(1, 0, 2)
        for i in [0, -1]:
            loft[i, 1::2] = (top[i, :-1] + top[i, 1:]) * 0.5
        indices = [0, 1, 2, 4, 6, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18]
        selected = [v // 2 for v in indices]
        grid(loft[:, indices], 0, up, skip=skip)
    else:
        grid(top[:, selected], 0, up, skip=skip)
    if lod != 2:
        holes = []
        for i in range(len(zs) - 1):
            if cut((zs[i] + zs[i + 1]) / 2):
                if holes and holes[-1][-1] == i:
                    holes[-1].append(i + 1)
                else:
                    holes.append([i, i + 1])
        for ids in holes:
            a = top[ids, 3]
            b = top[ids, 4]
            r = closepath([*a, *b[::-1]])
            s = r.mean(axis=0)
            mid = lerp(r, s, 0.056) - [0, 0.017, 0]
            end = lerp(r, s, 0.22) - [0, 0.105, 0]
            if desktop:
                rounded = lerp(r, mid, 0.33) + [0, 0.0015, 0]
                grid([r, rounded], 0, up)
                grid([rounded, mid], 6, up)
            else:
                grid([r, mid], 6, up)
            grid([mid, end], 3, up)
            grid([end, np.tile(s - [0, 0.109, 0], (len(end), 1))], 3, up)
            if lod == 0:
                for j in ids[len(ids) // 3 : -1 : 3]:
                    v, u = top[j, 3:5] - [0, 0.037, 0]
                    ribbon([v, u], (0.0, 0.32, 1), 0.013, 6, up)
                    ribbon([v + [0, 0.006, 0.012], u + [0, 0.006, 0.012]], up, 0.003, 4, front)
        for ix in (0, 1):
            ends = [i for i, z in enumerate(zs) if -0.84 < z < 0.855]
            p = top[min(ends) : max(ends) + 1, 2]
            if ix == 0:
                grid([p, p - [0.05, 0.25, 0]], 3, (-1, 0, 0))
            else:
                for k, d in [(min(ends), rear), (max(ends), front)]:
                    p = top[k, :3]
                    grid([p, p - [0, 0.28, 0]], 3, d)
    part("bonnet")
    for z0 in [1.36, -1.55]:
        ids = [i for i, z in enumerate(zs) if abs(z - z0) < 0.410001]
        rims = []
        for i in ids:
            z = zs[i]
            y = 0.37 + math.sqrt(max(0, 0.41**2 - (z - z0) ** 2))
            x = 1.009 + 0.005 * (y - 0.37) / 0.41
            rims.append([x, y, z])
        arc = V(rims)
        e = env[ids]
        lip = arc.copy()
        lip[:, 1] += 0.018
        lip[:, 0] -= 0.004
        mid = lerp(e, lip, 0.5)
        mid[1:-1, 0] = np.minimum(1.015, mid[1:-1, 0] + 0.003)
        grid([e, mid, lip] if lod == 0 else [e, lip], 0, side)
        if desktop:
            rolled = lerp(lip, arc, 0.62)
            rolled[:, 0] = np.minimum(rolled[:, 0] + 0.0028, 1.015)
            grid([lip, rolled, arc], 0, side)
            grid([arc, arc - [0.014, 0.0015, 0]], 7, down)
        else:
            grid([lip, arc], 0, side)
        well = arc - [0.30, 0, 0]
        grid([arc - [0.014, 0.0015, 0] if desktop else arc, well], 3, down)
        grid([well, np.tile([0.709, 0.37, z0], (len(well), 1))], 1, side)
        grid([[well[0], well[-1]], [[0.709, 0.104, z0 + 0.372], [0.709, 0.104, z0 - 0.372]]], 3, side)
        for k, sign in [(0, 1), (-1, -1)]:
            p = arc[k]
            end = [0.99, 0.121, p[2] - 0.028 * sign]
            grid([[p, end], [well[k], V(end) - [0.28, 0, 0]]], 3, (0, 0, -sign))
    part("arches")


def sides():
    for sg in [1, -1]:
        ids = [i for i, z in enumerate(zs) if (z >= 1.76999 if sg == 1 else z <= -1.95999)]
        if sg < 0:
            ids = ids[::-1]
        A = env[ids]
        count = len(A)
        if sg == 1:
            edge = [
                [0.933, 0.531, 1.94],
                [0.919, 0.488, 2.016],
                [0.898, 0.412, 2.075],
                [0.87, 0.259, 2.11],
                [0.831, 0.136, 2.124],
                [0.797, 0.096, 2.125],
            ]
        else:
            edge = [
                [0.954, 0.704, -2.099],
                [0.904, 0.67, -2.131],
                [0.916, 0.574, -2.143],
                [0.92, 0.38, -2.159],
                [0.913, 0.266, -2.16],
                [0.881, 0.229, -2.161],
            ]
        edge[0] = A[0]
        az = A[-1, 2]
        B = V(
            [
                A[-1],
                lerp(A[-1], [1.005, 0.388, az], 0.5),
                [1.005, 0.388, az],
                [1.009, 0.37, az],
                [1.003, 0.252, az - 0.013 * sg],
                [0.99, 0.121, az - 0.028 * sg],
            ]
        )
        rows = []
        for i in range(count):
            u = i / (count - 1)
            e = lerp(edge, B, u)
            e[0] = A[i]
            e[1:, 0] += (0.038 if sg > 0 else 0.021) * sn(pi * u)
            e[1:, 1] += (
                V([0.11, 0.099, 0.036, 0.006, 0]) if sg > 0 else V([0.106, 0.066, 0.016, -0.01, -0.028])
            ) * np.sin(pi * u)
            rows.append(e)
        grid(rows, 0, side)
        border = V(rows)[:, -1]
        if sg > 0:
            lip = border.copy()
            lip[:, 0] += 0.012
            lip[:, 1] = 0.088
            lip[:, 2] += 0.018
            grid([border, lip], 7, side)
            grid([lip, lip - [0.117, 0.008, 0.006]], 7, down)
        else:
            lip = border.copy()
            lip[:, 0] -= 0.037
            lip[:, 1] = 0.116
            grid([border, lip], 7, side)
            grid([lip, lip - [0.231, 0.005, 0]], 7, down)
        if sg > 0:
            global faceEdge
            faceEdge = V(edge)
        else:
            global tailEdge
            tailEdge = V(edge)
    ids = [i for i, z in enumerate(zs) if -1.1401 <= z <= 0.95001]
    a = env[ids]
    inner = [
        (0.95, 1.005, 0.388),
        (0.82, 0.91, 0.535),
        (0.69, 0.869, 0.645),
        (0.5, 0.835, 0.684),
        (0.26, 0.806, 0.672),
        (-0.10, 0.803, 0.659),
        (-0.36, 0.832, 0.626),
        (-0.55, 0.871, 0.543),
        (-0.8, 0.929, 0.356),
        (-1.02, 0.983, 0.174),
        (-1.08, 0.992, 0.138),
        (-1.14, 1.005, 0.135),
    ]

    def lip(z):
        return [*sample(inner, z), z]

    p = V([lip(zs[i]) for i in ids])
    p[-1] = [1.005, 0.388, -1.14]
    p[-2] = [0.99, 0.146, -1.053]
    mid = lerp(a, p, 0.49)
    mid[:, 0] += 0.009
    mid[0] = lerp(a[0], p[0], 0.5)
    mid[-1] = lerp(a[-1], p[-1], 0.5)
    grid(curved([a, mid, p]) if desktop else [a, mid, p], 0, side)
    q = V(p) - [0.017, 0.012, 0.002]
    q[0] = [1.009, 0.37, 0.95]
    q[-1] = [1.009, 0.37, -1.14]
    q[-2] = [0.989, 0.135, -1.053]
    grid([p[:-1], q[:-1]], 0, side)
    low = V([[0.99, 0.121, 0.978], [0.99, 0.121, -1.168]])
    floor = [
        (0.95, 0.99, 0.121),
        (0.72, 0.843, 0.146),
        (0.45, 0.786, 0.165),
        (0.25, 0.771, 0.181),
        (-0.05, 0.789, 0.198),
        (-0.25, 0.797, 0.226),
        (-0.54, 0.861, 0.269),
        (-0.776, 0.918, 0.312),
        (-0.894, 0.935, 0.256),
        (-1.056, 0.983, 0.127),
        (-1.14, 0.99, 0.121),
    ]
    s = V([[*sample(floor, z), z] for z in q[:, 2]])
    s[0], s[-1] = low
    s[-2] = [0.986, 0.125, -1.055]

    def recess(t, d, zoff=0):
        r = lerp(q, s, t)
        f = np.clip((r[:, 2] + 1.05) * 3.5, 0, 1) * np.clip((0.95 - r[:, 2]) * 4.0, 0, 1)
        r[:, 0] -= f * d
        r[:, 2] += f * zoff
        return r

    rim = recess(0.061, 0.073)
    fold = recess(0.157, 0.085)
    shoulder = recess(0.27, 0.106)
    chin = recess(0.74, 0.116)
    step = recess(0.9, 0.057)
    grid([q[:-1], rim[:-1]], 3, side)
    flank = V([rim, fold, shoulder, chin, step, s] if lod == 0 else [rim, chin, s])[:, :-1]
    if desktop:
        flank = curved(flank)
        path = V([*flank[7, 4:16], flank[6, 16], flank[5, 17], flank[4, 18], *flank[3::-1, 18]]) + [0.001, 0, 0]
        tube(path, 0.0017, 6, 4, side)
        index = ids[18]
        seam = V([rim[18], q[18], p[18], mid[18], a[18], *top[index, 8:4:-1]])
        tube(seam + [0.001, 0.0008, 0], 0.0017, 6, 6, front)
    grid(flank, 0, side)
    grid([[p[-2], p[-1]], [q[-2], q[-1]], [s[-2], s[-1]]], 0, side)
    lower = s.copy()
    lower[:, 1] = 0.111
    lower[:, 0] += 0.016
    grid([s, lower], 3, side)
    grid([lower, lower - [0.2, 0.005, 0]], 7, down)
    lead = V(
        [
            [
                a[0],
                [1.005, 0.623, 0.95],
                [1.005, 0.555, 0.95],
                [1.005, 0.517, 0.95],
                [1.005, 0.388, 0.95],
                q[0],
                low[0],
            ],
            [
                [0.978, 0.751, 0.87],
                [0.997, 0.641, 0.857],
                [0.994, 0.55, 0.87],
                [0.99, 0.54, 0.866],
                [0.99, 0.398, 0.869],
                [0.986, 0.231, 0.846],
                [0.983, 0.122, 0.824],
            ],
            [
                [0.943, 0.724, 0.74],
                [0.972, 0.652, 0.727],
                [0.977, 0.574, 0.829],
                [0.98, 0.527, 0.832],
                [0.97, 0.416, 0.783],
                [0.958, 0.218, 0.687],
                [0.948, 0.134, 0.652],
            ],
            [
                [0.911, 0.695, 0.61],
                [0.936, 0.652, 0.592],
                [0.941, 0.607, 0.665],
                [0.931, 0.533, 0.754],
                [0.934, 0.409, 0.705],
                [0.918, 0.218, 0.551],
                [0.906, 0.149, 0.511],
            ],
            [
                [0.87, 0.673, 0.504],
                [0.897, 0.65, 0.493],
                [0.908, 0.626, 0.537],
                [0.922, 0.537, 0.738],
                [0.914, 0.405, 0.664],
                [0.89, 0.224, 0.475],
                [0.868, 0.167, 0.445],
            ],
            [
                [0.843, 0.666, 0.459],
                [0.87, 0.654, 0.444],
                [0.895, 0.641, 0.479],
                [0.913, 0.54, 0.735],
                [0.889, 0.418, 0.613],
                [0.872, 0.245, 0.463],
                [0.851, 0.18, 0.411],
            ],
        ]
    )
    if desktop:
        lead = curved(lead)
        lead[:, :, 0] = np.minimum(lead[:, :, 0], 1.015)
    grid(lead[:, :3], 0, side)
    grid(lead[:, 3:], 0, side)
    bend = lead[-1]
    scoop = V(
        [
            [0.895, 0.641, 0.479],
            [0.915, 0.618, 0.596],
            [0.946, 0.592, 0.741],
            [0.961, 0.56, 0.816],
            [0.969, 0.533, 0.885],
            [0.954, 0.52, 0.848],
            [0.913, 0.54, 0.735],
        ]
    )
    grid([scoop, lerp(scoop, [0.781, 0.565, 0.675], 0.36), np.tile([0.78, 0.555, 0.693], (len(scoop), 1))], 3, side)
    grid([lead[1:, 2], lead[1:, 3]], 3, side)
    grid([lead[:2, 2], lead[:2, 3]], 0, side)
    spine = V([*scoop[4:6], [0.925, 0.524, 0.645], [0.886, 0.54, 0.472], [0.866, 0.554, 0.445]])
    grid([spine, spine - [0.101, 0.002, 0]], 3, up)
    ribbon(spine, up, [0.003, 0.011, 0.013, 0.009, 0.002], 6, side)
    ribbon(spine + [0.001, 0.005, 0], up, [0.002, 0.004, 0.005, 0.003, 0.001], 5, side)
    for path in [bend[:3], bend[3:], lead[:, -1]]:
        grid([path, path - [0.096, 0.007, 0.009]], 7, rear)
    skirt = V(
        [
            [0.992, 0.111, 0.998],
            [0.98, 0.106, 0.75],
            [0.91, 0.104, 0.439],
            [0.851, 0.106, 0.133],
            [0.832, 0.111, -0.108],
            [0.9, 0.112, -0.504],
            [0.983, 0.11, -0.946],
            [0.99, 0.12, -1.171],
        ]
    )
    rail = skirt.copy()
    rail[:, 1] = [0.125, 0.13, 0.128, 0.148, 0.169, 0.221, 0.154, 0.132]
    if desktop:
        rail, skirt = curved(rail, 3), curved(skirt, 3)
        grid([rail, skirt, skirt - [0.007, 0.012, 0], skirt - [0.032, 0.022, 0]], 7, side)
    else:
        grid([rail, skirt, skirt - [0.032, 0.022, 0]], 7, side)
    grid([rail, rail - [0.129, 0.004, 0]], 6, up)
    grid([skirt - [0.032, 0.022, 0], skirt - [0.23, 0.022, 0]], 3, down)
    if lod < 2:
        ribbon(skirt, up, 0.004, 2, side)
        tip = V(
            [
                [0.856, 0.121, -0.105],
                [0.904, 0.138, -0.414],
                [0.974, 0.213, -0.784],
                [0.991, 0.221, -0.918],
                [0.99, 0.126, -1.08],
            ]
        )
        grid([tip, tip * [1, 0, 1] + [0, 0.112, 0]], 6, side)
        grid([tip, tip - [0.053, 0.012, 0]], 7, up)
    part("flanks")


canopy = [
    (1.883, 0.123, 0.594, 0.575, 0.67),
    (1.837, 0.211, 0.616, 0.60, 0.69),
    (1.68, 0.277, 0.688, 0.641, 0.73),
    (1.43, 0.35, 0.763, 0.682, 0.764),
    (1.226, 0.435, 0.857, 0.728, 0.796),
    (0.966, 0.519, 0.964, 0.77, 0.805),
    (0.735, 0.568, 1.049, 0.79, 0.801),
    (0.491, 0.601, 1.119, 0.797, 0.8),
    (0.275, 0.626, 1.161, 0.807, 0.8),
    (0.024, 0.629, 1.18, 0.826, 0.801),
    (-0.21, 0.61, 1.171, 0.851, 0.795),
    (-0.405, 0.577, 1.148, 0.887, 0.785),
    (-0.575, 0.522, 1.125, 0.935, 0.781),
    (-0.715, 0.455, 1.102, 0.968, 0.783),
    (-0.855, 0.397, 1.079, 0.951, 0.777),
    (-1.065, 0.339, 1.038, 0.906, 0.76),
    (-1.282, 0.285, 0.994, 0.857, 0.754),
    (-1.54, 0.239, 0.941, 0.828, 0.738),
    (-1.764, 0.195, 0.888, 0.792, 0.714),
    (-1.90, 0.143, 0.833, 0.765, 0.69),
    (-1.929, 0.104, 0.792, 0.756, 0.654),
]


def cabinrow(z):
    w, h, e, f = sample(canopy, z)
    return V(
        [
            [w * sn(t * pi / 2), e + (h - e) * max(cs(t * pi / 2), 0) ** f, z]
            for t in [0, 0.146, 0.301, 0.44, 0.553, 0.664, 0.755, 0.838, 0.914, 0.969, 1]
        ]
    )


def cabin():
    pts = [p[0] for p in canopy]
    rows = V([cabinrow(z) for z in pts])
    if lod == 0:
        glass.grid(rows, 11, up)
    if lod > 0:
        grid(rows[::2, ::2] - [0, 0.008, 0], 3, up)
        if lod == 1:
            left = rows[:, 10]
            grid([left, left + [0.044, -0.109, 0]], 0, side)
            tube(rows[5:16:2, 6], [0.007, 0.011, 0.01, 0.01, 0.009, 0.005], 0, 3, up)
        part("canopy")
        return
    else:
        left = rows[:, 10]
        right = left.copy()
        for i, (x, y, z) in enumerate(left):
            r = upper(z)
            right[i] = [x + 0.047, np.interp(x + 0.047, r[:, 0], r[:, 1]) - 0.017, z]
        rim = lerp(left, right, 0.235)
        rim[:, 1] += 0.003
        grid([left, rim], 6, up)
        grid([rim, right], 0, side)
        for end in [0, -1]:
            p = rows[end]
            grid([p, p - [0, 0.047, 0]], 6, (0, 0, 1 if end == 0 else -1))
        spine = rows[6:14, 7]
        tube(spine + [0.004, 0.002, 0], 0.006, 3, 4, up)
        pillar = V(
            [
                rows[i, j]
                for i, j in [(4, 10), (5, 9), (6, 8), (7, 7), (8, 6), (9, 6), (10, 6), (11, 6), (12, 6), (13, 6)]
            ]
        )
        tube(
            pillar + [0.004, 0.002, 0], [0.003, 0.007, 0.009, 0.011, 0.011, 0.009, 0.009, 0.008, 0.006, 0.004], 0, 5, up
        )
        arc = rows[4:9, 9].copy()
        for i in range(len(arc)):
            arc[i] = rows[i + 4, 10 - i]
        tube(arc + [0.002, 0.002, 0], 0.006, 3, 4, up)
        tube(rows[11, 6:] + [0.001, 0.001, 0], 0.005, 3, 4, front)
        hatch = rows[13:20, 6] + [0.002, 0.003, 0]
        tube(hatch, 0.008, 6, 4, up)
        if lod == 0:
            for i in [14, 15, 16, 17]:
                p = rows[i, 6:9] + [0.003, 0.004, 0]
                ribbon(p, front, 0.013, 7, up)
            ribbon(rows[14:18, 0] + [0, 0.004, 0], side, [0.003, 0.01, 0.009, 0.002], 2, up, False)
            lining = rows[:, [0, 3, 5, 7, 9, 10]].copy()
            lining[:, :, 1] -= 0.012
            lining[:, :, 0] *= 0.984
            lining[3:8, :3, 1] -= V([0.017, 0.035, 0.067, 0.069, 0.04])[:, None]
            grid(lining, 3, up)
        box([0.252, 0.476, 0], [0.264, 0.04, 0.735], 3)
        for z, y, w in [(-0.228, 0.665, 0.168), (-0.31, 0.886, 0.111)]:
            cross = [
                (-0.89, 0.044),
                (-1, 0.008),
                (-0.94, -0.045),
                (-0.68, -0.067),
                (0.68, -0.067),
                (0.94, -0.045),
                (1, 0.008),
                (0.89, 0.044),
                (0.68, 0.019),
                (-0.68, 0.019),
                (-0.89, 0.044),
            ]
            p = V(
                [
                    [[0.273 + x * w * s, y + t, z + dz - 0.34 * t] for x, dz in cross]
                    for t, s in [(-0.132, 0.93), (0.062, 1), (0.115, 0.78)]
                ]
            )
            grid(p, 1, front, join=True)
            grid([p[-1], np.tile([0.273, y + 0.115, z - 0.037], (len(cross), 1))], 7, up)
        box([0.225, 0.708, 0.579], [0.234, 0.067, 0.132], 7)
        if lod == 0:
            path = V(
                [
                    [0.273 + 0.127 * cs(t), 0.768 + 0.103 * sn(t), 0.357 + 0.024 * sn(t)]
                    for t in np.linspace(0, 2 * pi, 15)
                ]
            )
            tube(path, 0.017, 1, 4, front, False)
            box([0.273, 0.766, 0.357], [0.042, 0.032, 0.033], 6, False)
    part("canopy")


def nose():
    rim = top[0]
    lip = V(
        [
            [0, 0.287, 2.258],
            [0.180, 0.294, 2.25],
            [0.329, 0.305, 2.236],
            [0.369, 0.315, 2.233],
            [0.456, 0.325, 2.205],
            [0.553, 0.367, 2.168],
            [0.756, 0.399, 2.088],
            [0.833, 0.422, 2.047],
            [0.887, 0.456, 2.020],
            [0.919, 0.488, 2.016],
        ]
    )
    grid([rim, lerp(rim, lip, 0.42) + [0, 0, 0.006], lip], 0, front)
    mouth = V(
        [
            [0, 0.274, 2.25],
            [0.19, 0.269, 2.248],
            [0.34, 0.26, 2.228],
            [0.421, 0.223, 2.20],
            [0.493, 0.181, 2.184],
            [0.54, 0.168, 2.169],
            [0.741, 0.172, 2.134],
            [0.788, 0.185, 2.117],
            [0.82, 0.23, 2.106],
            [0.837, 0.271, 2.103],
        ]
    )
    grid([lip, lerp(lip, mouth, 0.57) - [0, 0, 0.074], mouth], 3, front)
    arc = V(
        [
            lip[-1],
            faceEdge[2],
            faceEdge[3],
            faceEdge[4],
            faceEdge[5],
            [0.73, 0.089, 2.21],
            [0.513, 0.083, 2.295],
            [0.448, 0.081, 2.31],
            [0.341, 0.144, 2.315],
            [0.245, 0.177, 2.333],
            [0, 0.178, 2.348],
        ]
    )
    inside = V(
        [
            lip[-1],
            [0.889, 0.398, 2.061],
            [0.84, 0.255, 2.105],
            [0.808, 0.179, 2.123],
            [0.779, 0.144, 2.146],
            [0.73, 0.13, 2.17],
            [0.51, 0.118, 2.254],
            [0.423, 0.138, 2.258],
            [0.336, 0.194, 2.274],
            [0.213, 0.202, 2.294],
            [0, 0.202, 2.299],
        ]
    )
    grid([arc, inside], 7, front)
    center = [0.626, 0.302, 1.884]
    bowl = V([*inside[::-1], *lip[::-1], inside[-1]])
    grid([bowl, lerp(bowl, center, 0.36) - [0, 0, 0.118], np.tile(center, (len(bowl), 1))], 3, front)
    base = V(
        [
            [0, 0.065, 2.334],
            [0.21, 0.066, 2.325],
            [0.45, 0.061, 2.31],
            [0.751, 0.076, 2.245],
            [0.937, 0.087, 2.087],
            [0.988, 0.099, 1.935],
            [0.989, 0.1, 1.719],
        ]
    )
    grid([base, base - [0, 0.018, 0.009]], 7, front)
    grid([base[3:6], V([arc[5], arc[4], [0.96, 0.102, 1.918]])], 7, up)
    grid([base, base - [0.0, 0.013, 0.28]], 7, up)
    grid([base, base - [0, 0.01, 0.18]], 3, down)
    grid([arc[4:], arc[4:] - [0, 0.019, 0.17]], 6, down)
    ribbon(arc[4:] + [0, 0, 0.002], up, 0.003, 2, front)
    grid([[[0, 0.067, 2.317], [0.355, 0.068, 2.293]], [[0, 0.176, 2.252], [0.355, 0.141, 2.216]]], 3, front)
    if lod < 2:
        box([0, 0.123, 2.301], [0.006, 0.054, 0.012], 4, False)
        cavity = V(
            [
                [0.411, 0.29, 2.15],
                [0.512, 0.361, 2.105],
                [0.64, 0.395, 2.092],
                [0.746, 0.358, 2.106],
                [0.761, 0.307, 2.11],
                [0.733, 0.214, 2.117],
                [0.6, 0.184, 2.157],
                [0.49, 0.19, 2.182],
                [0.411, 0.238, 2.15],
                [0.411, 0.29, 2.15],
            ]
        )
        c = V([0.60, 0.266, 2.028])
        grid([cavity, lerp(cavity, c, 0.159) - [0, 0, 0.011]], 6, front)
        grid([lerp(cavity, c, 0.159) - [0, 0, 0.011], np.tile(c, (len(cavity), 1))], 3, front)
        for i in range(2):
            path = V(
                [
                    [0.445, 0.197 + 0.068 * i, 2.153],
                    [0.634, 0.205 + 0.056 * i, 2.128],
                    [0.747, 0.224 + 0.045 * i, 2.113],
                ]
            )
            grid([path, path - [0, 0.017, 0.06]], 6, up)
        vane = V([[0.865, 0.091, 2.159], [0.901, 0.155, 2.084], [0.939, 0.163, 1.986], [0.974, 0.104, 1.802]])
        grid([vane, vane * [1, 0, 1] + [0, 0.083, 0]], 7, side)
    line = V(
        [
            [0.382, 0.376, 2.304],
            [0.427, 0.385, 2.299],
            [0.617, 0.416, 2.245],
            [0.745, 0.442, 2.183],
            [0.843, 0.468, 2.101],
            [0.906, 0.491, 2.031],
        ]
    )
    tip = V(
        [
            [0.672, 0.429, 2.226],
            [0.715, 0.455, 2.191],
            [0.777, 0.52, 2.128],
            [0.821, 0.582, 2.065],
            [0.864, 0.636, 1.968],
            [0.906, 0.671, 1.897],
        ]
    )
    blade = V(
        [
            [0.897, 0.497, 2.035],
            [0.857, 0.504, 2.055],
            [0.817, 0.514, 2.077],
            [0.811, 0.54, 2.076],
            [0.833, 0.587, 2.014],
            [0.867, 0.631, 1.961],
            [0.907, 0.673, 1.896],
        ]
    )
    ret = V(
        [
            [0.715, 0.429, 2.167],
            [0.769, 0.407, 2.167],
            [0.807, 0.381, 2.176],
            [0.83, 0.344, 2.174],
            [0.83, 0.302, 2.177],
            [0.815, 0.233, 2.187],
            [0.792, 0.176, 2.205],
            [0.764, 0.151, 2.223],
            [0.723, 0.139, 2.237],
            [0.62, 0.13, 2.268],
            [0.509, 0.125, 2.289],
        ]
    )
    for path, r in [
        (line, [0.002, 0.009, 0.012, 0.014, 0.014, 0.009]),
        (tip, [0.003, 0.009, 0.009, 0.008, 0.006, 0.002]),
        (ret, [0.004, 0.006, 0.007, 0.007, 0.007, 0.007, 0.007, 0.007, 0.007, 0.007, 0.003]),
    ]:
        p = path + [0, 0, -0.008]
        if path is ret:
            grid([p, p - [0.045, 0, 0.134]], 3, up)
            dr = unit(np.cross(np.gradient(p, axis=0), [0, 0, 1])) * 0.019
            grid([p + dr, p - dr], 3, front)
        else:
            ribbon(p, up, V(r) * 2.2, 3, front)
        tube(path, r, 8, 5 if lod == 0 else 3, front)
    ribbon(line[-3:] + [0, 0.013, 0.002], up, 0.003, 9, front)
    grid([blade, np.tile([0.876, 0.557, 2.022], (len(blade), 1))], 3, front)
    hinge = V(
        [
            lip[6],
            lip[7],
            lip[8],
            lip[9],
            faceEdge[2],
            lerp(faceEdge[2], faceEdge[3], 0.7),
            faceEdge[3],
            faceEdge[4],
            faceEdge[5],
            arc[5],
            arc[6],
        ]
    )
    casing = ret.copy()
    casing[:, 2] -= 0.008
    grid([hinge, casing], 7, front)
    grid([hinge - [0, 0, 0.005], casing - [0, 0, 0.005]], 3, rear)
    grid([arc[4:7], arc[4:7] - [0, 0.008, 0.075]], 7, up)
    if lod < 2:
        ribbon(blade, up, 0.005, 5, front)
        ribbon([[0.846, 0.562, 2.061], [0.901, 0.575, 2.022]], up, 0.011, 6, front)

        emblem = V([[0, 0.392, 2.279], [0.023, 0.415, 2.255], [0.026, 0.438, 2.23], [0, 0.443, 2.224]])
        tube(emblem, 0.003, 4, 3, side)
    if desktop:
        optics()
    part("nose")


def honeycomb():
    radius = 0.018
    pitch = math.sqrt(3) * radius
    for row in range(3):
        y = 0.507 + 1.5 * radius * row
        for col in range(10 - row % 2):
            x = 0.271 + (col + 0.5 * (row % 2)) * pitch
            z = -2.247 + 0.157 * (x - 0.271)
            center = V([x, y, z])
            rim = V([[radius * sn(a), radius * cs(a), radius * sn(a) * 0.157] for a in np.linspace(0, 2 * pi, 7)])
            grid([center + rim, center + 0.84 * rim + [0, 0, 0.0015]], 6, rear)
    for row in range(6):
        for col in range(2):
            x = 0.819 + col * 0.032 + (row % 2) * 0.016
            y = 0.439 + 0.027 * row
            center = V([x, y, -2.153])
            grid([center + rim, center + 0.82 * rim + [0, 0, 0.002]], 6, rear)


def optics():
    center = V([0.875, 0.563, 2.053])
    outer = V([[0.027 * cs(t), 0.0105 * sn(t) + 0.004 * cs(t), -0.018 * cs(t)] for t in np.linspace(0, 2 * pi, 17)])
    grid([center + outer, center + 0.88 * outer + [0, 0, 0.003]], 5, front)
    grid([center + 0.88 * outer + [0, 0, 0.003], center + 0.69 * outer + [0, 0, 0.0035]], 6, front)
    grid([center + 0.69 * outer + [0, 0, 0.0035], np.tile(center + [0, 0, 0.007], (len(outer), 1))], 4, front)
    for y in [0.245, 0.298, 0.348]:
        vane = curved([[0.512, y - 0.017, 2.128], [0.628, y, 2.129], [0.721, y + 0.002, 2.125]], 3)
        grid([vane, vane - [0, 0.011, 0.038]], 6, up)
        ribbon(vane, up, 0.002, 4, front)
    for x in [0.072, 0.132, 0.192, 0.252, 0.299]:
        tooth = V([[x, 0.072, 2.308 - 0.121 * x], [x, 0.159 - 0.04 * x, 2.267 - 0.117 * x]])
        grid([tooth, tooth + [0.004, 0.001, 0], tooth + [0.009, -0.001, -0.029]], 6, front)


def tail():
    q = top[-1]
    cheek = V(
        [
            [0, 0.609, -2.248],
            [0.106, 0.608, -2.241],
            [0.182, 0.594, -2.233],
            [0.221, 0.565, -2.219],
            [0.293, 0.563, -2.217],
            [0.435, 0.578, -2.203],
            [0.69, 0.591, -2.159],
            [0.783, 0.617, -2.148],
            [0.865, 0.639, -2.13],
            [0.904, 0.67, -2.131],
        ]
    )
    grid([q, lerp(q, cheek, 0.54) + [0, 0, -0.007], cheek], 6, rear)
    inner = V(
        [
            [0, 0.475, -2.267],
            [0.062, 0.47, -2.269],
            [0.119, 0.484, -2.274],
            [0.161, 0.491, -2.279],
            [0.246, 0.492, -2.279],
            [0.446, 0.49, -2.258],
            [0.556, 0.47, -2.235],
            [0.628, 0.408, -2.215],
            [0.712, 0.294, -2.19],
            [0.82, 0.262, -2.171],
        ]
    )
    grid([cheek, lerp(cheek, inner, 0.52) + [0, 0, 0.106], inner], 3, rear)
    outside = V(
        [
            tailEdge[1],
            tailEdge[2],
            tailEdge[3],
            tailEdge[4],
            tailEdge[5],
            [0.819, 0.224, -2.164],
            [0.74, 0.23, -2.171],
            [0.683, 0.28, -2.188],
            [0.588, 0.401, -2.233],
            [0.553, 0.44, -2.249],
            [0.51, 0.455, -2.257],
            [0.365, 0.46, -2.27],
            [0.204, 0.459, -2.284],
            [0.13, 0.441, -2.285],
            [0.089, 0.419, -2.279],
            [0.05, 0.417, -2.28],
            [0, 0.417, -2.28],
        ]
    )
    opening = V(
        [
            [0.864, 0.637, -2.152],
            [0.889, 0.575, -2.155],
            [0.89, 0.382, -2.172],
            [0.885, 0.286, -2.179],
            [0.861, 0.263, -2.183],
            [0.816, 0.261, -2.18],
            [0.751, 0.275, -2.189],
            [0.713, 0.315, -2.201],
            [0.623, 0.434, -2.239],
            [0.567, 0.479, -2.251],
            [0.51, 0.486, -2.263],
            [0.352, 0.492, -2.276],
            [0.194, 0.491, -2.284],
            [0.138, 0.486, -2.288],
            [0.096, 0.477, -2.292],
            [0.056, 0.474, -2.289],
            [0, 0.474, -2.289],
        ]
    )
    grid([outside[:10], lerp(outside[:10], opening[:10], 0.61) + [0, 0, -0.007], opening[:10]], 0, rear)
    grid([outside[9:], opening[9:]], 7, rear)
    center = [0.805, 0.47, -1.991]
    hole = closepath([*opening[:10], *cheek[6:9]])
    grid([hole, lerp(hole, center, 0.36) + [0, 0, 0.081], np.tile(center, (len(hole), 1))], 3, rear)
    lower = V(
        [
            [0.926, 0.144, -2.085],
            [0.816, 0.145, -2.16],
            [0.731, 0.167, -2.186],
            [0.647, 0.255, -2.223],
            [0.555, 0.371, -2.278],
            [0.513, 0.392, -2.292],
            [0.452, 0.401, -2.298],
            [0.274, 0.402, -2.315],
            [0.19, 0.394, -2.315],
            [0.153, 0.371, -2.326],
            [0.135, 0.346, -2.321],
            [0.092, 0.208, -2.307],
            [0, 0.192, -2.305],
        ]
    )
    grid([outside[4:], lower], 7, rear)
    under = lower.copy()
    under[:, 1] = np.minimum(under[:, 1] - 0.025, 0.176)
    under[:, 2] += 0.36
    under[:, 0] *= 0.91
    grid([lower, lerp(lower, under, 0.23) + [0, -0.046, 0], under], 3, rear)
    grid([under, under * [1, 0, 1] + [0, 0.106, 0.011]], 7, rear)
    tunnel = V(
        [
            [0.96, 0.147, -2.091],
            [0.786, 0.139, -2.19],
            [0.654, 0.112, -2.226],
            [0.593, 0.097, -2.255],
            [0.471, 0.104, -2.281],
            [0.327, 0.104, -2.282],
            [0.187, 0.103, -2.274],
            [0.093, 0.119, -2.261],
            [0, 0.164, -2.263],
        ]
    )
    throat = lower[[0, 1, 2, 4, 6, 7, 9, 11, 12]]
    innerwall = lerp(throat, tunnel, 0.135) + [0, 0, 0.024]
    grid([throat, innerwall], 7, rear)
    grid([innerwall, lerp(innerwall, tunnel, 0.55) + [0, 0, 0.06], tunnel], 3, rear)
    grid([tunnel, tunnel + [0, 0.008, 0.294]], 7, down)
    grid([tunnel[:3], tunnel[:3] + [0, 0.055, 0.125]], 6, rear)
    lip = V([[0.946, 0.152, -2.093], [0.863, 0.168, -2.146], [0.743, 0.173, -2.19], [0.646, 0.133, -2.219]])
    grid([lip, lip + [0, -0.017, 0.001]], 7, rear)
    grid([lip, lip + [0, 0.012, 0.128]], 7, up)
    if lod < 2:
        ribbon(lower + [0, 0, -0.002], up, 0.004, 6, rear)
        vent = closepath([[0, 0.404, -2.296], [0.065, 0.408, -2.289], [0.034, 0.22, -2.328], [0, 0.212, -2.32]])
        grid([vent, np.tile([0.028, 0.327, -2.304], (len(vent), 1))], 3, rear)
        rib = V(
            [
                [0.39, 0.118, -1.88],
                [0.394, 0.093, -2.27],
                [0.394, 0.104, -2.313],
                [0.393, 0.35, -2.303],
                [0.39, 0.236, -2.01],
            ]
        )
        grid([rib, np.tile([0.393, 0.166, -2.17], (len(rib), 1))], 7, side)
        grid([rib, rib - [0.014, 0, 0]], 6, rear)
        for x in [0.293, 0.494, 0.576, 0.64]:
            p = V([[x, 0.132, -1.866], [x + 0.031, 0.116, -2.066], [x + 0.058, 0.137, -2.21]])
            grid([p, p + [0, 0.068, 0]], 6, side)
    lights = V(
        [
            [0.308, 0.687, -2.299],
            [0.398, 0.693, -2.296],
            [0.58, 0.702, -2.277],
            [0.716, 0.706, -2.247],
            [0.802, 0.705, -2.213],
            [0.865, 0.701, -2.174],
        ]
    )
    brow = V(
        [
            [0.309, 0.685, -2.29],
            [0.453, 0.675, -2.277],
            [0.616, 0.672, -2.26],
            [0.757, 0.675, -2.221],
            [0.847, 0.683, -2.18],
            [0.875, 0.699, -2.154],
        ]
    )
    arc = V(
        [
            [0.866, 0.656, -2.17],
            [0.807, 0.62, -2.185],
            [0.773, 0.595, -2.197],
            [0.763, 0.565, -2.201],
            [0.768, 0.516, -2.202],
            [0.781, 0.45, -2.2],
            [0.797, 0.409, -2.2],
            [0.827, 0.37, -2.193],
            [0.88, 0.3, -2.19],
        ]
    )
    ribbon(lights + [0, 0, 0.013], up, [0.003, 0.031, 0.042, 0.041, 0.036, 0.029], 3, rear)
    tube(lights, [0.002, 0.009, 0.011, 0.011, 0.01, 0.006], 10, 5 if lod == 0 else 3, up)
    tube(arc, 0.0065, 10, 4 if lod == 0 else 3, rear)
    if lod == 0:
        ribbon(lights + [0, 0.001, -0.011], up, 0.002, 9, rear)
        for i in range(1, 11):
            t = i / 11
            a = sample([[p[0], *p[1:]] for p in brow], 0.415 + 0.434 * t)
            p = [0.415 + 0.434 * t, *a]
            ribbon([p, V(p) + [0.017, 0.017, -0.002]], side, 0.003, 2, rear)
        if desktop:
            honeycomb()
        for i in range(0 if desktop else 9):
            x = 0.282 + i * 0.037
            p = V(
                [
                    [x, 0.502, -2.235 + 0.073 * (x - 0.282)],
                    [x + 0.021, 0.536, -2.208 + 0.073 * (x - 0.282)],
                    [x, 0.571, -2.215 + 0.073 * (x - 0.282)],
                ]
            )
            ribbon(p, side, 0.0035, 6, rear)
        for y in [0.515, 0.547]:
            ribbon([[0.259, y, -2.204], [0.555, y + 0.004, -2.17]], up, 0.005, 6, rear)
    cover = V(
        [
            [0, 0.624, -2.275],
            [0.146, 0.621, -2.271],
            [0.184, 0.613, -2.266],
            [0.227, 0.57, -2.265],
            [0.191, 0.525, -2.269],
            [0.153, 0.514, -2.272],
            [0, 0.513, -2.279],
        ]
    )
    center = V([0.106, 0.558, -2.274])
    if desktop:
        tube(curved(cover, 2) - [0, 0, 0.002], 0.0031, 4, 5, rear)
    grid([cover, lerp(cover, center, 0.132) - [0, 0, 0.004]], 6, rear)
    grid([lerp(cover, center, 0.13), np.tile(center, (len(cover), 1))], 3, rear)
    for x in [0.06, 0.152]:
        p = V(
            [
                [x + 0.038 * cs(t), 0.562 + 0.029 * sn(t), -2.296 + 0.021 * x]
                for t in np.linspace(0, 2 * pi, 25 if desktop else [11, 7, 5][lod])
            ]
        )
        q = lerp(p, [x, 0.562, -2.296], 0.16)
        grid([p, p + [0, 0, 0.049]], 6, up)
        if desktop:
            grid([p, lerp(p, q, 0.24) - [0, 0, 0.003], lerp(p, q, 0.8) - [0, 0, 0.0035], q], 4, rear)
            pipe = lerp(q, [x, 0.562, -2.296], 0.08) + [0, 0, 0.009]
            grid([q, pipe], 6, rear)
            q = pipe
        else:
            grid([p, q], 4, rear)
        grid([q, np.tile([x, 0.562, -2.275], (len(q), 1))], 3, rear)
    wing = V(
        [
            [0, 0.952, -2.35],
            [0.213, 0.946, -2.345],
            [0.376, 0.929, -2.329],
            [0.55, 0.906, -2.301],
            [0.687, 0.88, -2.253],
            [0.794, 0.857, -2.208],
            [0.84, 0.831, -2.168],
            [0.862, 0.786, -2.146],
            [0.877, 0.715, -2.134],
        ]
    )
    leading = V(
        [
            [0, 0.898, -2.036],
            [0.183, 0.891, -2.033],
            [0.345, 0.886, -2.017],
            [0.494, 0.873, -1.978],
            [0.645, 0.858, -1.934],
            [0.77, 0.836, -1.868],
            [0.824, 0.815, -1.853],
            [0.85, 0.792, -1.94],
            [0.877, 0.72, -2.087],
        ]
    )
    if desktop:
        wing = curved(wing, 4)
        leading = curved(leading, 4)
    mid = lerp(wing, leading, 0.34) + [0, 0.011, 0]
    if desktop:
        grid(curved([wing, mid, leading]), 0, up)
        grid([leading, leading - [0, 0.006, 0], leading - [0, 0.009, 0.012]], 0, front)
    else:
        grid([wing, mid, leading], 0, up)
    grid([leading, wing - [0, 0.012, 0]], 6, down)
    grid([wing, wing - [0, 0.012, 0]], 4, rear)
    if lod < 2:
        tube(
            [[0.444, 0.715, -2.153], [0.444, 0.812, -2.159], [0.444, 0.892, -2.19]], [0.024, 0.013, 0.025], 6, 6, front
        )
    if desktop:
        center_strip = [[-0.155, 0.939, -2.348], [0.0, 0.943, -2.349], [0.155, 0.939, -2.348]]
        ribbon(center_strip, up, 0.0025, 10, rear, False)
        ribbon([[-0.041, 0.939, -2.349], [0.041, 0.939, -2.349]], up, 0.002, 9, rear, False)
        tube(lower + [0, 0, -0.003], 0.0033, 6, 5, rear)
        tube(arc + [0.017, 0.005, 0.021], 0.003, 6, 5, rear)
        support = V(
            [
                [[0.444 + r * cs(t), y, z + 1.5 * r * sn(t)] for t in np.linspace(0, 2 * pi, 11)]
                for y, z, r in [
                    (0.716, -2.153, 0.032),
                    (0.738, -2.154, 0.031),
                    (0.743, -2.154, 0.024),
                    (0.752, -2.155, 0.021),
                    (0.822, -2.164, 0.014),
                    (0.872, -2.185, 0.023),
                    (0.888, -2.189, 0.036),
                ]
            ]
        )
        grid(support, 6, None, join=True)
        ribbon([[0.411, 0.736, -2.186], [0.477, 0.736, -2.186]], up, 0.002, 4, rear)
    part("tail")


def floorpan():
    sec = [
        [2.288, 0.371, 0.072],
        [2.179, 0.808, 0.081],
        [1.789, 0.956, 0.102],
        [1.728, 0.666, 0.098],
        [1.256, 0.624, 0.102],
        [0.954, 0.693, 0.098],
        [0.834, 0.958, 0.092],
        [0.576, 0.899, 0.091],
        [0.12, 0.793, 0.089],
        [-0.393, 0.794, 0.089],
        [-0.972, 0.958, 0.092],
        [-1.151, 0.649, 0.097],
        [-1.655, 0.564, 0.11],
        [-1.971, 0.647, 0.137],
        [-1.989, 0.947, 0.148],
        [-2.086, 0.902, 0.146],
        [-2.19, 0.571, 0.146],
        [-2.289, 0.122, 0.182],
    ]
    rows = V([[[0, h, z], [w * 0.71, h, z], [w, h + 0.007, z]] for z, w, h in sec])
    grid(rows, 7, down)
    grid([rows[:, -1], rows[:, -1] + [0, 0.115, 0]], 3, side)
    if lod == 0:
        for x, z1, z2 in [
            (0.14, 1.995, 1.677),
            (0.315, 2.135, 1.791),
            (0.137, 0.34, -0.74),
            (0.335, -0.046, -0.74),
            (0.482, -0.13, -0.756),
            (0.296, -1.342, -2.1),
            (0.439, -1.265, -2.152),
            (0.549, -1.337, -2.08),
        ]:
            path = V([[x, 0.087, z1], [x, 0.074, (z1 + z2) * 0.5], [x, 0.081, z2]])
            tube(path, 0.012, 6, 3, up)
        rib = V(
            [
                [0, 0.083, -0.719],
                [0.645, 0.085, -0.719],
                [0.584, 0.09, -1.014],
                [0.244, 0.09, -1.014],
                [0.149, 0.095, -1.452],
                [0, 0.095, -1.452],
            ]
        )
        grid([rib, np.tile([0.128, 0.083, -0.932], (len(rib), 1))], 4, down)
        for z in [1.36, -1.55]:
            for sign in [1, -1]:
                tube([[0.449, 0.121, z + 0.241 * sign], [0.761, 0.252, z + 0.059 * sign]], 0.026, 4, 5, up)
            box([0.684, 0.237, z], [0.05, 0.081, 0.13], 6)
    part("undertray")


if __name__ == "__main__":
    out.mkdir(parents=True, exist_ok=True)
    for desktop, lod in [(True, 0)] if "--desktop" in sys.argv else [(False, 0), (False, 1), (False, 2), (True, 0)]:
        body = Model()
        glass = Model()
        last = 0
        grid = body.grid
        shell()
        sides()
        cabin()
        nose()
        tail()
        floorpan()
        if desktop:
            assert body.count() == 24832
            body.save("body")
            continue
        if lod == 0:
            assert body.count() + glass.count() <= 10500
            glass.save("glass", True)
        body.save(["body.phone", "body.lod1", "body.lod2"][lod])
