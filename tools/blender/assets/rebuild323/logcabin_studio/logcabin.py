"""A saddle-notched mountain hut, built at its game datum. Front is -Y, up is Z."""

from math import pi, tau, sin, cos
from random import Random
import bpy
from mathutils import Vector as V
import numpy as np
from grain import material

X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
NAMES = ["Pine", "Heart", "Board", "Gable", "Door", "Granite", "Glass", "Powder", "Steel", "Rime"]
A, B = 2.73, 3.34
SIGNS = (-1, 1)


class Lodge:
    def __init__(self, tier):
        self.tier = tier
        self.xyz = {}
        self.polys = []
        self.maps = []
        self.colors = []
        self.normals = []
        self.seed = Random(90)

    def face(self, points, out, name="Board", uv=None, ns=None, lane=0):
        p = list(map(V, points))
        normal = sum(((a - p[0]).cross(b - p[0]) for a, b in zip(p[1:], p[2:])), V()).normalized()
        if uv is None:
            edge = max([b - a for a, b in zip(p, p[1:] + p[:1])], key=lambda v: v.length)
            cross = normal.cross(edge).normalized()
            along = cross.cross(normal)
            local = np.array([(pt.dot(along), pt.dot(cross)) for pt in p])
            span = np.maximum(0.001, np.ptp(local, axis=0))
            uv = (local - local.min(axis=0)) / span
            if name == "Board":
                seed = self.seed.random()
                extent = np.minimum([0.964, 0.31], span / [7.55, 1.41])
                uv = uv * extent + [
                    (0.98 - extent[0]) * seed,
                    lane / 3 + 0.008 + (0.312 - extent[1]) * seed,
                ]
            elif name == "Powder":
                # Use the entire slope once, leaving a cool shaded band for the drift.
                if abs(normal.y) > 0.95:
                    uv = [(0.5 + pt.x * 0.125, 0.274 + (pt.z - 2.8) * 0.165) for pt in p]
                else:
                    uv = [(0.5 + pt.y * 0.113, 0.233 + abs(pt.x) * 0.199) for pt in p]
            elif name == "Granite":
                uv = local * [0.145, 0.86]
        if normal.dot(out) < 0:
            normal.negate()
            p.reverse()
            uv = uv[::-1]
            if ns is not None:
                ns = ns[::-1]
        self.polys.append([self.xyz.setdefault(tuple(pt), len(self.xyz)) for pt in p])
        self.maps.extend(uv)
        self.colors.append(NAMES.index(name))
        self.normals.extend(ns if ns is not None else [normal] * len(p))

    def wall(self, n):
        self.n = n
        self.u = Z.cross(n)

    def at(self, x, z, d):
        return x * self.u + z * Z + d * self.n

    def beam(self, a, b, l, h, d, e, name="Board", lane=0, omit="b", pitch=0):
        points = [self.at(x, z + pitch * x, y) for y in [d, e] for z in [l, h] for x in [a, b]]
        for tag, idx, n in [
            ("f", [4, 5, 7, 6], self.n),
            ("b", [0, 1, 3, 2], -self.n),
            ("l", [0, 2, 6, 4], -self.u),
            ("r", [1, 3, 7, 5], self.u),
            ("t", [2, 3, 7, 6], Z),
            ("d", [0, 1, 5, 4], -Z),
        ]:
            if tag not in omit:
                self.face([points[i] for i in idx], n, name, lane=lane)

    def wall_log(self, row, key, left, right, z, d, ends):
        # The first and last cuts are independent with varied blade angles,
        # radial checks and a slightly rolled shoulder on the longest high-tier tails.
        n = (7, 10, 12)[self.tier]
        rng = Random(256 + key)
        t = [tau * i / n + (pi / n if n == 12 else 0) for i in range(n)]
        rad = 0.247 + rng.uniform(0.006, 0.028)
        vec = [cos(a) * self.n + sin(a) * Z for a in t]
        rings = []
        for i, x in enumerate((left, right)):
            shear = rng.uniform(-0.081, 0.084)
            ring = [
                self.at(x + shear * rad * sin(a) if i in ends else x, z + rad * sin(a), d + rad * cos(a))
                for a in t
            ]
            rings.append(ring)
        stripe = [0, 1, 4, 2, 3, 5, 3, 2, 4, 0][key % 10]
        offset = rng.uniform(0.014, 0.134)
        for j in range(n):
            i = j - 1
            # Anchor UVs to the parent trunk across window and door openings.
            pts = [rings[0][i], rings[1][i], rings[1][j], rings[0][j]]
            v = (t[i] / tau + 0.5) % 1 - 0.5
            uv = [
                (offset + (0.5 + pt.dot(self.u) / 8) * 0.84, (stripe + 0.5 + 0.887 * w) / 6)
                for pt, w in zip(pts, (v, v, v + 1 / n, v + 1 / n))
            ]
            self.face(pts, vec[i] + vec[j], "Pine", uv, [vec[i], vec[i], vec[j], vec[j]])
        for i in ends:
            sign = SIGNS[i]
            ring = rings[i]
            center = self.at((left, right)[i], z, d)
            angle = rng.uniform(0, tau)
            ux = 0.25 + 0.5 * ((key + i) % 2)
            uy = 0.25 + 0.5 * ((row + i + key // 2) % 2)
            uv = [(ux + 0.225 * cos(a + angle), uy + 0.225 * sin(a + angle)) for a in t]
            if self.tier == 2 and (row + i) % 4 == 0 and (key // 10 + i) % 2 == 0:
                lip = [center + (pt - center) * 0.91 + 0.021 * sign * self.u for pt in ring]
                for j in range(n):
                    self.face(
                        [ring[j - 1], ring[j], lip[j], lip[j - 1]],
                        vec[j] + sign * self.u,
                        "Board",
                        lane=2,
                    )
                ring = lip
            self.face(ring, self.u * sign, "Heart", uv)

    def walls(self):
        for k, n in enumerate([-Y, Y, X, -X]):
            self.wall(n)
            side = k >= 2
            reach, d = (B, A) if side else (A, B)
            for row in range(8 if side else 7):
                z = (0.18 if side else 0.411) + 0.458 * row
                rng = Random(83 * row + 721 * k)
                cuts = [
                    s * (reach + 0.224 + 0.249 * ((row + i + k) % 2) + rng.uniform(-0.039, 0.046))
                    for i, s in enumerate(SIGNS)
                ]
                opening = None
                if k == 0 and row < 5:
                    opening = (-0.786, 0.786)
                if k in (1, 2) and row in (3, 4, 5):
                    c = 0 if k == 1 else -0.84
                    opening = (c - 0.749, c + 0.749)
                if opening:
                    self.wall_log(row, k * 10 + row, cuts[0], opening[0], z, d, [0])
                    self.wall_log(row, k * 10 + row, opening[1], cuts[1], z, d, [1])
                else:
                    self.wall_log(row, k * 10 + row, *cuts, z, d, [0, 1])
            if k == 0:
                self.entrance()
            if k == 1:
                self.window(0, 1.469, d)
            if k == 2:
                self.window(-0.84, 1.24, d)
            if not side:
                self.gable()
        self.wall(-Y)
        self.beam(-2.99, 2.99, -0.9999, 0.186, -3.61, 3.61, "Granite", omit="d")

    def window(self, c, z, d):
        # The lintel and sill overlap the half-round immediately adjacent.
        sill = z + 0.153
        head = z + 1.283
        for s in SIGNS:
            self.beam(
                c + s * 0.69 - 0.077,
                c + s * 0.69 + 0.077,
                z,
                head + 0.079,
                d - 0.025,
                d + 0.341,
                lane=0,
                omit="btd",
            )
        self.beam(c - 0.873, c + 0.873, head, head + 0.235, d - 0.066, d + 0.379, lane=1, omit="b")
        self.beam(c - 0.861, c + 0.861, z - 0.018, sill, d - 0.066, d + 0.405, lane=1)
        for a, b, l, h in [(c - 0.63, c + 0.63, z + 0.68, z + 0.745), (c - 0.033, c + 0.033, sill, head)]:
            self.beam(a, b, l, h, d + 0.117, d + 0.201, lane=0)
        self.face(
            [
                self.at(c + x, h, d + 0.105)
                for x, h in [
                    (-0.665, z + 0.105),
                    (0.665, z + 0.105),
                    (0.665, head + 0.04),
                    (-0.665, head + 0.04),
                ]
            ],
            self.n,
            "Glass",
            [(0, 0), (1, 0), (1, 1), (0, 1)],
        )
        if self.tier:
            for x in [c - 0.613, c + 0.61]:
                self.beam(x - 0.012, x + 0.012, sill, head, d + 0.196, d + 0.241, lane=1, omit="btd")

    def entrance(self):
        for s in SIGNS:
            self.beam(
                s * 0.726 - 0.094, s * 0.726 + 0.094, 0.143, 2.48, B - 0.04, B + 0.334, lane=0, omit="btd"
            )
        self.beam(-0.998, 0.998, 2.422, 2.692, B - 0.102, B + 0.414, lane=1, omit="bt")
        # Rebated front boards, strap hinges and wrought thumb latch.
        nboard = [1, 7, 7][self.tier]
        for i in range(nboard):
            a = -0.68 + 1.36 * i / nboard
            b = a + 1.36 / nboard
            gap = 0.006 * (i % 2)
            self.face(
                [
                    self.at(x, z, B + 0.168 + gap)
                    for x, z in [(a, 0.14), (b, 0.14), (b, 2.469), (a, 2.469)]
                ],
                self.n,
                "Door",
                [(i / nboard, 0), ((i + 1) / nboard, 0), ((i + 1) / nboard, 1), (i / nboard, 1)],
            )
        for z in [0.61, 2.017]:
            self.beam(-0.63, 0.61, z - 0.063, z + 0.063, B + 0.152, B + 0.237, lane=0)
            self.beam(-0.738, -0.245, z - 0.042, z + 0.042, B + 0.214, B + 0.27, "Steel")
            self.beam(-0.738, -0.676, z - 0.106, z + 0.106, B + 0.252, B + 0.365, "Steel")
            if self.tier:
                for x in [-0.54, -0.395, -0.30]:
                    self.beam(
                        x - 0.016,
                        x + 0.016,
                        z - 0.017,
                        z + 0.017,
                        B + 0.26,
                        B + 0.291,
                        "Board",
                        lane=2,
                        omit="blrdt",
                    )
        self.beam(0.364, 0.501, 1.162, 1.468, B + 0.147, B + 0.204, "Steel")
        self.beam(0.198, 0.443, 1.283, 1.335, B + 0.19, B + 0.312, "Steel")

    def gable(self):
        # Weatherboards recede from the rake and its projecting purlins.
        self.face(
            [self.at(x, z, B - 0.018) for x, z in [(-3.01, 3.398), (3.01, 3.398), (0, 6.493)]],
            self.n,
            "Gable",
            [(0, 0), (1, 0), (0.5, 1)],
        )
        self.beam(-2.96, 2.96, 3.26, 3.53, B - 0.07, B + 0.22, lane=2, omit="blrt")
        if self.tier:
            for x in (-1.52, 0, 1.52):
                self.beam(
                    x - 0.051,
                    x + 0.051,
                    3.53,
                    6.37 - abs(x) * 0.974,
                    B - 0.05,
                    B + 0.032,
                    lane=2,
                    omit="btd",
                )
        for x in [-1.88, -0.736, 0, 0.736, 1.88]:
            z = 6.169 - 0.969 * abs(x)
            n = (5, 7, 9)[self.tier]
            a = [tau * i / n for i in range(n)]
            vec = [self.u * cos(t) + Z * sin(t) for t in a]
            low, high = [[self.at(x, z, d) + v * 0.115 for v in vec] for d in [B - 0.04, 4.169]]
            for i in range(n):
                self.face([low[i - 1], high[i - 1], high[i], low[i]], vec[i - 1] + vec[i], lane=2)
            self.face(high, self.n, "Heart", [(0.75 + 0.22 * cos(t), 0.75 + 0.22 * sin(t)) for t in a])

    def drift(self):
        self.wall(-X)
        steps = [6, 11, 14][self.tier]
        cols = []
        rng = Random(729)
        for i in range(steps + 1):
            x = -2.58 + 5.08 * i / steps
            h = (0.605 + 0.175 * cos((x + 1.02) * 1.6) + 0.049 * sin(6.2*x) + rng.uniform(-0.082, 0.084)) * (
                sin(pi * i / steps) ** 0.43 if 0 < i < steps else 0.043
            )
            cols.append(
                [
                    self.at(x, z, d)
                    for d, z in [
                        (2.83, h * 0.83),
                        (2.96 + 0.26 * h, h),
                        (3.05 + 0.538 * h, h * 0.507),
                        (3.12 + 0.689 * h, -0.01),
                    ]
                ]
            )
        for a, b in zip(cols, cols[1:]):
            for i in range(3):
                pts = [a[i], b[i], b[i + 1], a[i + 1]]
                uv = [(0.5 + p.y * 0.18, 0.032 + 0.05 * i) for p in pts[:2]] + [
                    (0.5 + p.y * 0.18, 0.082 + 0.05 * i) for p in pts[2:]
                ]
                normals = [(Z + self.n * tilt).normalized() for tilt in (-0.54, 0.26, 1.31, 2.34)]
                self.face(pts, self.n + Z, "Powder", uv, [normals[k] for k in (i, i, i+1, i+1)])

    def roof(self):
        self.wall(-Y)
        for s in SIGNS:
            a, b = sorted([0, s * 3.654])
            self.beam(
                a, b, 6.338, 6.54, -4.22, 4.22, lane=2, pitch=-0.969 * s, omit=("tl" if s == 1 else "tr")
            )
            for d in [-4.293, 4.204]:
                self.beam(
                    a,
                    b,
                    6.254,
                    6.513,
                    d,
                    d + 0.089,
                    lane=0,
                    pitch=-0.969 * s,
                    omit=("tl" if s == 1 else "tr"),
                )
            self.beam(*sorted([3.608 * s, 3.687 * s]), 2.816, 2.996, -4.247, 4.247, "Steel", omit="t")
            columns = []
            count = [7, 14, 24][self.tier]
            rng = Random(2323 + s)
            for i in range(count + 1):
                y = -4.301 + 8.602 * i / count
                crown = 6.95272 if i == count // 2 else 6.904 + 0.036 * sin(y * 1.83)
                # A compressed toe curls back under its own weight. Roll off
                # both corners before the rake and leave intermittent zinc exposed.
                corner = int(i == 0 or i == count)
                bank = 0.061*sin(4.8*y+s) + 0.031*cos(8.45*y) + rng.uniform(-0.028,0.026)
                extent = 3.7216 if i == count//2 else 3.675 + rng.uniform(-0.034,0.042) - 0.018*corner
                profile = [
                    (0, crown),
                    (0.31, 6.704 + rng.uniform(-0.024, 0.05) - 0.04*corner),
                    (3.46 + rng.uniform(-0.071,0.034), 3.443 + bank - 0.107*corner),
                    (extent, 3.157 + 0.78*bank - 0.046*corner),
                    (3.61 + rng.uniform(-0.038,0.022), 2.938 + bank*0.63),
                ]
                columns.append([V((x * s, y, z)) for x, z in profile])
            # Consistent UV distance through the undercut gives a visible
            # irregular band of hard-packed blue snow above the frozen runoff.
            normals = [Z, (0.86*s*X + Z).normalized(), (s*X+0.87*Z).normalized(),
                       (s*X+0.13*Z).normalized(), (0.55*s*X-0.83*Z).normalized()]
            stripe = (0.234, 0.302, 0.85, 0.937, 0.989)
            for i, (a, b) in enumerate(zip(columns, columns[1:])):
                for j in range(4):
                    out = s * X + Z if j < 3 else s * X - Z
                    points = [a[j], b[j], b[j + 1], a[j + 1]]
                    bands = (j,j,j+1,j+1)
                    uv = [(0.5 + pt.y * 0.114, stripe[k]) for pt,k in zip(points,bands)]
                    self.face(points, out, "Powder", uv, [normals[k] for k in bands])
            for j in [0, -1]:
                edge = columns[j]
                self.face(edge + [V((0, edge[0].y, 6.487))], Y * edge[0].y, "Powder")
            # Thin frozen runoff on the exposed zinc drip edge.
            for i, y in enumerate(
                [-3.92, 1.61, 2.72, -1.93, -1.84, 0.11, -2.89, 3.73, -3.86, 3.57][: 3 + 3 * self.tier]
            ):
                root = V((3.682 * s, y, 2.983))
                tip = root - Z * (0.265 + 0.28 * rng.random())
                n = 3 + self.tier
                rim = [root + 0.03 * (X * cos(tau * j / n) + Y * sin(tau * j / n)) for j in range(n)]
                for j in range(n):
                    self.face(
                        [rim[j - 1], rim[j], tip],
                        rim[j - 1] + rim[j] - root * 2,
                        "Rime",
                        [(0, 1), (1, 1), (0.48, 0)],
                    )
        # Only the end of the ridge timber is visible beneath the snow.
        self.beam(-0.246, 0.246, 6.418, 6.652, -4.30993, 4.30993, lane=0, omit="tdlr")

    def create(self, spec):
        for step in (self.walls, self.drift, self.roof):
            step()
            print(step.__name__, sum(len(p) - 2 for p in self.polys), flush=True)
        points = np.asarray(list(self.xyz))
        assert (
            np.max(abs(points.min(0) - spec["lo"])) < 0.001
            and np.max(abs(points.max(0) - spec["hi"])) < 0.001
        ), (points.min(0), points.max(0))
        mesh = bpy.data.meshes.new("Alpine saddle-notched hut")
        mesh.from_pydata(list(self.xyz), [], self.polys)
        mesh.update()
        assert not mesh.validate(verbose=True)
        for name in NAMES:
            mesh.materials.append(material(name))
        mesh.polygons.foreach_set("material_index", np.asarray(self.colors, dtype="i"))
        mesh.polygons.foreach_set("use_smooth", np.ones(len(self.polys), dtype=bool))
        mesh.uv_layers.new(name="Seasoned logs").data.foreach_set(
            "uv", np.asarray(self.maps, dtype="f").ravel()
        )
        mesh.normals_split_custom_set(self.normals)
        obj = bpy.data.objects.new("Snowbound log cabin", mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        triangles = sum(len(p) - 2 for p in self.polys)
        assert triangles <= int(spec["cap"]*(1+self.tier*0.5)), triangles
        return triangles


def build(spec, tier):
    return Lodge(tier).create(spec)
