import json
import math

import bmesh
import bpy
import numpy as np

JOINT = {
    "root": (0, 0, 0), "DEF-hips": (0, 0.917, -0.05), "DEF-spine.001": (0, 1.051, -0.016), "DEF-spine.002": (0, 1.174, 0), "DEF-spine.003": (0, 1.315, -0.005),
    "DEF-neck": (0, 1.488, -0.011), "DEF-head": (0, 1.569, 0.005), "DEF-shoulder.L": (0.019, 1.458, 0.071), "DEF-upper_arm.L": (0.192, 1.441, -0.065),
    "DEF-forearm.L": (0.466, 1.441, -0.07), "DEF-hand.L": (0.739, 1.441, -0.065),
    "DEF-f_index.01.L": (0.859, 1.439, -0.035), "DEF-f_index.02.L": (0.899, 1.439, -0.035), "DEF-f_index.03.L": (0.934, 1.439, -0.035),
    "DEF-f_middle.01.L": (0.861, 1.441, -0.06), "DEF-f_middle.02.L": (0.903, 1.441, -0.062), "DEF-f_middle.03.L": (0.937, 1.441, -0.064),
    "DEF-f_ring.01.L": (0.858, 1.441, -0.083), "DEF-f_ring.02.L": (0.897, 1.441, -0.084), "DEF-f_ring.03.L": (0.928, 1.441, -0.085),
    "DEF-f_pinky.01.L": (0.847, 1.439, -0.106), "DEF-f_pinky.02.L": (0.887, 1.439, -0.109), "DEF-f_pinky.03.L": (0.914, 1.439, -0.111),
    "DEF-thumb.01.L": (0.766, 1.418, -0.032), "DEF-thumb.02.L": (0.8, 1.399, -0.014), "DEF-thumb.03.L": (0.839, 1.377, 0.006),
    "DEF-thigh.L": (0.089, 0.932, 0.001), "DEF-shin.L": (0.089, 0.532, -0.001), "DEF-foot.L": (0.089, 0.104, -0.036), "DEF-toe.L": (0.089, 0.015, 0.113),
}
BEVEL_FROM = 27
MATS = ["armour", "gun", "steel", "rubber", "accent", "lens", "frame", "enamel", "titanium", "epdm", "graphite", "signal", "chrome", "ash", "loom", "carbon"]
H, S1, S2, C, N, HD = "DEF-hips", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-neck", "DEF-head"
CL, UA, FA, HA = "DEF-shoulder.L", "DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L"
TH, SH, FT, TO = "DEF-thigh.L", "DEF-shin.L", "DEF-foot.L", "DEF-toe.L"


def v(*a):
    return np.array(a, np.float64)


def unit(a):
    a = np.asarray(a, np.float64)

    return a / max(np.linalg.norm(a), 1e-12)


def basis(n, up=(0, 1, 0)):
    n = unit(n)
    up = np.asarray(up, np.float64)

    if abs(n @ unit(up)) > 0.98:
        up = v(0, 0, 1) if abs(n[2]) < 0.9 else v(1, 0, 0)

    u = unit(np.cross(up, n))

    return u, np.cross(n, u), n


class Limb:
    def __init__(self, a, b, out, x=0.0, z=0.0):
        self.a, self.b = np.asarray(a, np.float64), np.asarray(b, np.float64)
        self.axis = unit(self.b - self.a)
        self.length = np.linalg.norm(self.b - self.a)
        self.o = unit(np.asarray(out, np.float64) - self.axis * (np.asarray(out) @ self.axis))
        f = np.cross(self.axis, self.o)
        self.f = f if f[2] > 0 else -f

    def at(self, t, o=0.0, f=0.0):
        return self.a + self.axis * t + self.o * o + self.f * f

    def shell(self, rows, angles, square=0.0, off=(0, 0)):
        grid = []

        for t, r in rows:
            row = []

            for k, a in enumerate(angles):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                rad = r[k] if isinstance(r, (list, tuple)) else r

                if square:
                    rad = rad * ((abs(c) ** (2 + square) + abs(s) ** (2 + square)) ** (-1 / (2 + square)))

                row.append(self.at(t, rad * c + off[0], rad * s + off[1]))

            grid.append(row)

        return grid


ARM_U = Limb(JOINT[UA], JOINT[FA], (0, 1, 0))
ARM_F = Limb(JOINT[FA], JOINT[HA], (0, 1, 0))
LEG_U = Limb(JOINT[TH], JOINT[SH], (1, 0, 0))
LEG_F = Limb(JOINT[SH], JOINT[FT], (1, 0, 0))


class Kit:
    def __init__(self, name):
        self.name = name
        self.parts = []
        self.decals = []

    def add(self, name, bone, mat, V, F, bevel=0.0025, mirror=None, crease=28, weights=None, wear=1.0, line=0.0, smooth=42, glow=False, dirt=1.0, dense=1.0, inside=None, soft=None):
        side = bone.endswith(".L")
        mirror = side if mirror is None else mirror
        self.parts.append(dict(name=name, bone=bone, mat=MATS.index(mat), V=np.asarray(V, np.float64), F=[tuple(f) for f in F], bevel=bevel, mirror=mirror, crease=crease, weights=weights, wear=wear, line=line, smooth=smooth, glow=glow, dirt=dirt, dense=dense, inside=inside, soft=soft))

        return name

    def decal(self, part, kind, at, n, up=(0, 1, 0), size=(0.01, 0.01), depth=0.001, **more):
        self.decals.append(dict(part=part, kind=kind, at=list(map(float, at)), n=list(map(float, unit(n))), up=list(map(float, up)), size=list(map(float, size)), depth=depth, **more))

    def bolts(self, part, points, n, r=0.0045, depth=0.0014):
        for p in points:
            self.decal(part, "bolt", p, n, size=(r, r), depth=depth)

    def box(self, name, bone, mat, c, size, axes=None, taper=(1, 1), shift=(0, 0), **k):
        c, s = np.asarray(c, np.float64), np.asarray(size, np.float64) / 2
        u, w, d = axes or (v(1, 0, 0), v(0, 1, 0), v(0, 0, 1))
        V = []

        for y in (-1, 1):
            tx, tz = (taper if y > 0 else (1, 1))
            sx, sz = (shift if y > 0 else (0, 0))

            for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                V.append(c + u * (x * s[0] * tx + sx) + w * y * s[1] + d * (z * s[2] * tz + sz))

        return self.add(name, bone, mat, V, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], **k)

    def prism(self, name, bone, mat, outline, at, n, up=(0, 1, 0), depth=0.02, scale=1.0, **k):
        u, w, d = basis(n, up)
        at = np.asarray(at, np.float64)
        pts = np.asarray(outline, np.float64)
        mid = pts.mean(0)
        far = mid + (pts - mid) * scale
        V = [at + u * p[0] + w * p[1] for p in pts] + [at + u * p[0] + w * p[1] + d * depth for p in far]
        m = len(pts)
        F = [tuple(range(m)), tuple(range(2 * m - 1, m - 1, -1))] + [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)]

        return self.add(name, bone, mat, V, F, **k)

    def loft(self, name, bone, mat, rings, caps=(True, True), **k):
        m = len(rings[0])
        V = [p for r in rings for p in r]
        F = []

        for i in range(len(rings) - 1):
            for j in range(m):
                a, b = i * m + j, i * m + (j + 1) % m
                F.append((a, b, b + m, a + m))

        if caps[0]:
            F.append(tuple(range(m)))

        if caps[1]:
            F.append(tuple((len(rings) - 1) * m + j for j in range(m)))

        return self.add(name, bone, mat, V, F, **k)

    def plate(self, name, bone, mat, grid, thick=0.012, inward=(0, 1.2, 0), back=False, **k):
        G = np.asarray(grid, np.float64)
        nu, nv = G.shape[:2]
        n = np.zeros_like(G)

        for i in range(nu - 1):
            for j in range(nv - 1):
                q = np.cross(G[i + 1, j + 1] - G[i, j], G[i, j + 1] - G[i + 1, j])

                for a, b in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    n[i + a, j + b] += q / max(np.linalg.norm(q), 1e-12)

        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-12)

        if (n * (np.asarray(inward) - G)).sum() > 0:
            n = -n

        idx = np.arange(nu * nv).reshape(nu, nv)
        V = list(G.reshape(-1, 3))
        F = [(idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]) for i in range(nu - 1) for j in range(nv - 1)]
        rim = [(i, 0) for i in range(nu)] + [(nu - 1, j) for j in range(1, nv)] + [(i, nv - 1) for i in range(nu - 2, -1, -1)] + [(0, j) for j in range(nv - 2, 0, -1)]
        base = len(V)

        for i, j in rim:
            V.append(G[i, j] - n[i, j] * thick)

        m = len(rim)

        for q in range(m):
            a, b = idx[rim[q]], idx[rim[(q + 1) % m]]
            F.append((a, base + q, base + (q + 1) % m, b))

        if back:
            inner = {rim[q]: base + q for q in range(m)}

            for i in range(nu):
                for j in range(nv):
                    if (i, j) not in inner:
                        inner[i, j] = len(V)
                        V.append(G[i, j] - n[i, j] * thick)

            F += [(inner[i, j], inner[i, j + 1], inner[i + 1, j + 1], inner[i + 1, j]) for i in range(nu - 1) for j in range(nv - 1)]

        return self.add(name, bone, mat, V, F, inside=inward, soft=nu * nv, **k)

    def lathe(self, name, bone, mat, at, n, profile, seg=12, caps=(True, True), up=(0, 1, 0), **k):
        u, w, d = basis(n, up)
        at = np.asarray(at, np.float64)
        rings = []

        for h, r in profile:
            rings.append([at + d * h + (u * math.cos(2 * math.pi * (j + 0.5) / seg) + w * math.sin(2 * math.pi * (j + 0.5) / seg)) * r for j in range(seg)])

        k.setdefault("bevel", 0)
        k.setdefault("crease", 40)

        return self.loft(name, bone, mat, rings, caps=caps, **k)

    def rod(self, name, bone, mat, a, b, r, seg=8, r2=None, **k):
        a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)

        return self.lathe(name, bone, mat, a, b - a, [(0, r), (np.linalg.norm(b - a), r2 or r)], seg, **k)

    def ball(self, name, bone, mat, at, r, seg=10, rings=6, axis=(0, 1, 0), squash=1.0, **k):
        prof = []

        for i in range(rings + 1):
            a = math.pi * i / rings
            prof.append((-math.cos(a) * r * squash, max(math.sin(a) * r, 0.0004)))

        k.setdefault("smooth", 80)

        return self.lathe(name, bone, mat, at, axis, prof, seg, **k)

    def tube(self, name, bone, mat, points, r, seg=5, steps=2, blend=None, **k):
        P = [np.asarray(p, np.float64) for p in points]
        path = []

        for i in range(len(P) - 1):
            a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]

            for s in range(steps):
                t = s / steps
                path.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))

        path.append(P[-1])
        rings = []
        u = None
        W = []

        for i, p in enumerate(path):
            d = unit(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)])

            if u is None:
                u = basis(d)[0]

            u = unit(u - d * (u @ d))
            w = np.cross(d, u)
            rings.append([p + (u * math.cos(2 * math.pi * j / seg) + w * math.sin(2 * math.pi * j / seg)) * r for j in range(seg)])

            if blend:
                t = i / (len(path) - 1)
                W += [(blend[0], blend[1], t * t * (3 - 2 * t))] * seg

        k.setdefault("bevel", 0)
        k.setdefault("smooth", 80)

        return self.loft(name, bone, mat, rings, weights=W or None, wear=k.pop("wear", 0.2), **k)


def ring(y, pts):
    half = [v(p[0], y if len(p) < 3 else p[2], p[1]) for p in pts]

    return half + [v(-p[0], p[1], p[2]) for p in reversed(half) if p[0] > 1e-5]


def ready(part):
    V, F, N = np.asarray(part["V"]), np.asarray(part["F"]), np.asarray(part["N"])
    _, first, index = np.unique(np.round(V * 20000).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    f = index.ravel()[F]
    good = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    _, once = np.unique(np.sort(f, 1), axis=0, return_index=True)
    good &= np.isin(np.arange(len(f)), once)
    f, F = f[good], F[good]
    around = {}

    for tri, own in zip(f, F):
        for i in range(3):
            j = (i + 1) % 3
            around.setdefault((min(tri[i], tri[j]), max(tri[i], tri[j])), []).append({tri[i]: N[own[i]], tri[j]: N[own[j]]})

    hard = {e for e, n in around.items() if len(n) == 2 and min(n[0][q] @ n[1][q] for q in e) < 0.94}
    part["weights"] = [part["weights"][i] for i in first]
    me = bpy.data.meshes.new(part["name"])
    me.from_pydata((V[first] * (1, 1, -1))[:, [0, 2, 1]].tolist(), [], f.tolist())
    me.attributes.new("src", "INT", "POINT").data.foreach_set("value", np.arange(len(first)))

    for p in me.polygons:
        p.use_smooth = True

    me.normals_split_custom_set((N[F.ravel()] * (1, 1, -1))[:, [0, 2, 1]].tolist())
    bm = bmesh.new()
    bm.from_mesh(me)
    part["edges"] = []

    for e in bm.edges:
        if len(e.link_faces) == 2:
            bend = math.degrees(e.calc_face_angle_signed(0))

            if abs(bend) > 14 and tuple(sorted(q.index for q in e.verts)) in hard:
                a, b = (q.co for q in e.verts)
                part["edges"].append((a.x, a.z, -a.y, b.x, b.z, -b.y, bend))

    bm.free()
    part["card"] = np.asarray(part["card"])[first]
    ob = bpy.data.objects.new(part["name"], me)
    bpy.context.scene.collection.objects.link(ob)

    return ob


def finish(part):
    if "N" in part:
        return ready(part)

    bm = bmesh.new()
    lay = bm.verts.layers.int.new("src")
    vs = [bm.verts.new((p[0], -p[2], p[1])) for p in part["V"]]

    for i, q in enumerate(vs):
        q[lay] = i

    for f in part["F"]:
        bm.faces.new([vs[i] for i in f])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if part["inside"] is not None and any(e.is_boundary for e in bm.edges):
        p = part["inside"]
        big = max(bm.faces, key=lambda f: f.calc_area())
        q = big.calc_center_median()
        core = q.copy()
        core.xyz = (p[0], -p[2], p[1])

        if big.normal.dot(q - core) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)

    part["edges"] = []

    for e in bm.edges:
        if len(e.link_faces) == 2:
            bend = math.degrees(e.calc_face_angle_signed(0))

            if part["bevel"] > 0 and part["crease"] <= abs(bend) <= BEVEL_FROM:
                e.smooth = False

            if abs(bend) > 9:
                a, b = (q.co for q in e.verts)
                part["edges"].append((a.x, a.z, -a.y, b.x, b.z, -b.y, bend))

    if part["bevel"] > 0:
        edges = [e for e in bm.edges if len(e.link_faces) == 2 and math.degrees(e.calc_face_angle(0)) > max(part["crease"], BEVEL_FROM) and (part["soft"] is None or min(q[lay] for q in e.verts) < part["soft"])]

        if edges:
            bmesh.ops.bevel(bm, geom=edges, offset=part["bevel"], offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True, material=-1)

    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new(part["name"])
    bm.to_mesh(me)
    bm.free()

    for p in me.polygons:
        p.use_smooth = True

    if part["bevel"] <= 0:
        me.set_sharp_from_angle(angle=math.radians(part["smooth"]))

    ob = bpy.data.objects.new(part["name"], me)
    bpy.context.scene.collection.objects.link(ob)

    if part["bevel"] > 0:
        m = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
        m.keep_sharp = True
        m.weight = 60

    return ob
