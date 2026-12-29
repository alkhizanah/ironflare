"""A winter's firewood. One log deep and cut to uneven lengths."""

import bpy
from math import tau, cos, sin
from mathutils import Vector
import numpy as np
from random import Random
from wood import material

# Round diameters in cm. Contact centres follow the local thickness of each log.
ROWS = [
    [18.7, 20.4, 18.6, 20.2, 21.8, 18.5, 18.4, 21.7, 17.5],
    [21.6, 18.1, 18.2, 21.2, 20.7, 17.8, 20.6, 18.9],
    [17.1, 20.3, 21.3, 16.6, 22.4, 18.4, 19.7, 20.3, 17.9],
    [21.4, 18.5, 20.1, 18.6, 14.3, 18.1, 22.6, 20.1],
]
CUT, BARK, WOOD, SNOW, IRON, PIN = range(6)


class Rack:
    def __init__(self, tier):
        self.tier = tier
        self.vertices = []
        self.faces = []
        self.normals = []
        self.materials = []
        self.uv = []

    def add(self, p):
        self.vertices.append(Vector(p))
        return len(self.vertices) - 1

    def face(self, ids, mat, uv=None, ns=None):
        ids = list(ids)
        a, b, c = [self.vertices[i] for i in ids[:3]]
        norm = (b - a).cross(c - a).normalized()
        if uv is None:
            i = max(range(3), key=lambda i: abs(norm[i]))
            uv = [
                (0.56 + self.vertices[q][(i + 1) % 3], 0.4 + self.vertices[q][(i + 2) % 3]) for q in ids
            ]
        self.uv.extend(uv)
        self.materials.append(mat)
        self.faces.append(ids)
        self.normals.extend(ns if ns else [norm] * len(ids))

    def log(self, x, z, diameter, k, row):
        rng = Random(1202 + k * 13)
        n = [5, 7, 9][self.tier]
        r = diameter * 0.005
        phase = rng.uniform(0, tau)
        rx = r * [1.193, 1.119, 1.085][self.tier]
        rz = rx * rng.uniform(0.955, 1.057)
        # Each end has its own setback, saw angle and taper. The lengthwise
        # grain points into the rack, connecting the two corresponding ends.
        ends = [
            -0.279 + rng.uniform(-0.011, 0.018) + 0.067 * ((11 * k + 3 * row) % 7) / 6,
            0.244 + rng.uniform(-0.009, 0.016) - 0.056 * ((k + row // 2) % 2),
        ]
        sleeve = []
        normals = []
        coords = []
        for i in range(n):
            t = phase + tau * i / n
            d = 1 + 0.032 * sin(3 * t + 1.7 * k) + 0.027 * cos(2 * t + k)
            coords.append((cos(t) * d, sin(t) * d))
            normals.append(Vector((cos(t), 0, sin(t))))
        for j, y in enumerate(ends):
            dx, dz = rng.uniform(-0.09, 0.09), rng.uniform(-0.085, 0.085)
            taper = rng.uniform(0.976, 1.018)
            ring = []
            uv = []
            twist = j * (0.32, 0.129, 0.087)[self.tier]
            for a, b in coords:
                a, b = a * cos(twist) - b * sin(twist), b * cos(twist) + a * sin(twist)
                ring.append(
                    self.add((x + rx * a * taper, y + dx * a * r + dz * b * r, z + rz * b * taper))
                )
                tile = k if j == 0 else (k * 7 + 5) % 36
                extent = (0.468, 0.445, 0.427)[self.tier]
                uv.append(((tile % 6 + 0.5 + extent * a) / 6, (tile // 6 + 0.5 + extent * b) / 6))
            self.face(ring[::-1] if j else ring, CUT, uv[::-1] if j else uv)
            sleeve.append(ring)
        for i in range(n):
            j = (i + 1) % n
            a, b = sleeve
            u = (k * 0.275) % 1
            vs = 0.063 * k
            t0, t1 = vs + i / n, vs + (i + 1) / n
            self.face(
                [a[i], b[i], b[j], a[j]],
                BARK,
                [(u, t0), (u + 0.79, t0), (u + 0.79, t1), (u, t1)],
                [normals[i], normals[i], normals[j], normals[j]],
            )

    def stack(self):
        index = 0
        for row, diameters in enumerate(ROWS):
            size = 0.01 * sum(diameters)
            span = [1.733, 1.559, 1.73, 1.57][row]
            left = -span * 0.5
            for i, d in enumerate(diameters):
                width = span * 0.01 * d / size
                x = left + width * 0.5
                left += width
                dz = 0.008 * sin(index * 9.021) + 0.004 * cos(index * 5.8)
                z = [0.232, 0.403, 0.574, 0.741][row] + dz
                if row == 0:
                    z = 0.137 + d * 0.0049
                z += {
                    9: 0.01,
                    18: 0.008,
                    29: 0.008,
                    10: -0.017,
                    14: -0.021,
                    17: -0.015,
                    19: -0.007,
                    24: -0.011,
                    25: -0.012,
                    26: -0.009,
                    28: -0.006,
                    30: -0.019,
                    31: -0.007,
                    32: 0.008,
                }.get(index, 0)
                if index == 29:
                    x -= 0.014
                self.log(x, z, d, index, row)
                index += 1

    def beam(self, a, b, up, width, height, strip, seed, bevel=0, kind=WOOD, cap=False):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        side = Vector(up).cross(axis).normalized()
        up = axis.cross(side)
        p, q = width / 2, height / 2
        profile = [(-p, -q), (p, -q), (p, q), (-p, q)]
        if bevel:
            h = bevel
            profile = [
                (-p + h, -q),
                (p - h, -q),
                (p, -q + h),
                (p, q - h),
                (p - h, q),
                (-p + h, q),
                (-p, q - h),
                (-p, -q + h),
            ]
        rings = [[self.add(o + side * x + up * y) for x, y in profile] for o in (a, b)]
        n = len(profile)
        rng = Random(817 + seed)
        for i, (x, y) in enumerate(profile):
            if kind == IRON and i == (3 if a.x < 0 else 1):
                continue
            j = (i + 1) % n
            u = rng.random()
            v = strip * 0.25 + 0.013
            length = (a - b).length * 0.92
            span = 0.222 if not bevel or i % 2 == 0 else 0.034
            if kind == IRON:
                u, v, length, span = 0.005, 0.012, 0.99, 0.976
            ids = [rings[0][i], rings[0][j], rings[1][j], rings[1][i]]
            self.face(ids, kind, [(u, v), (u, v + span), (u + length, v + span), (u + length, v)])
        if cap:
            for j, ring in enumerate(rings):
                self.face(ring if j else ring[::-1], kind)

    def bolt(self, s, y, z):
        n = [5, 5, 6][self.tier]
        rim = []
        top = []
        for i in range(n):
            t = tau * i / n
            rim.append(self.add((s * 0.974, y + 0.022 * cos(t), z + s * 0.022 * sin(t))))
            if self.tier:
                top.append(self.add((s * 0.984, y + 0.018 * cos(t), z + s * 0.018 * sin(t))))
        if not self.tier:
            pole = self.add((s * 0.985, y, z))

        def uv(k):
            p = self.vertices[k]
            return 0.5 + (p.y - y) / 0.049, 0.5 + (p.z - z) / 0.049

        for i in range(n):
            j = (i + 1) % n
            ids = [rim[i], rim[j], top[j], top[i]] if self.tier else [rim[i], rim[j], pole]
            self.face(ids, PIN, [uv(k) for k in ids])
        if self.tier:
            self.face(top, PIN, [uv(k) for k in top])

    def tip(self, x, y, z):
        n = [4, 8, 8][self.tier]
        apex = self.add((x - 0.002, y + 0.004, z + 0.032))
        band = []
        for i in range(n):
            t = tau * i / n + tau / 8
            a, b = cos(t), sin(t)
            h = 0.0535 / max(abs(a), abs(b))
            band.append(self.add((x + h * a, y + h * b, z + 0.002 * sin(2 * t + 3 * y))))
        for i in range(n):
            self.face([band[i], band[(i + 1) % n], apex], SNOW)

    def lid(self):
        self.beam(
            (-0.866, -0.015, 0.888), (0.866, -0.015, 0.888), (0, -0.136, 1), 0.551, 0.032, 1, 38, cap=True
        )
        sections = [4, 6, 13][self.tier]
        cols = []
        for i in range(sections + 1):
            x = 0.865 * (2 * i / sections - 1)
            edge = 0.009 * sin(31 * x) + 0.005 * cos(13 * x)
            fold = 0.008 * cos(40 * x + 2) + 0.004 * sin(54 * x)
            shape = [
                (-0.296 + edge * 0.32, 0.864 + fold * 0.21),
                (-0.263 + edge, 0.898 + edge * 0.74),
                (0.221 + fold, 0.978 + fold * 0.54),
                (0.264 + fold * 0.17, 0.94 + fold * 0.21),
            ]
            cols.append([self.add((x, y, z)) for y, z in shape])
        self.face(cols[0], SNOW)
        self.face(cols[-1][::-1], SNOW)
        for a, b in zip(cols, cols[1:]):
            for i in range(3):
                self.face([a[i], b[i], b[i + 1], a[i + 1]], SNOW)

    def frame(self):
        bevel = [0, 0.008, 0.011][self.tier]
        for s in (-1, 1):
            x = 0.91 * s
            for y, z in [(-0.225, 0.93), (0.205, 1.001)]:
                self.beam(
                    (x, y, 0.02),
                    (x, y, z),
                    (0, 1, 0),
                    0.108,
                    0.105,
                    0 if s < 0 else 1,
                    round(10 * x + 20 * y),
                    bevel,
                )
                self.tip(x, y, z)
            self.beam(
                (s * 0.911, -0.2, 0.197),
                (s * 0.911, 0.192, 0.84),
                (1, 0, 0),
                0.073,
                0.078,
                3,
                10 + s,
                0.005 if self.tier == 2 else 0,
            )
            self.beam((x, -0.21, 0.098), (x, 0.206, 0.098), (0, 0, 1), 0.096, 0.086, 2, 20 + s)
            self.beam(
                (s * 0.964, -0.251, 0.53),
                (s * 0.964, 0.232, 0.53),
                (0, 0, 1),
                0.025,
                0.077,
                1,
                30 + s,
                kind=IRON,
                cap=True,
            )
            for y in [-0.212, 0.195]:
                self.bolt(s, y, 0.53)
            self.beam(
                (-0.915, s * 0.179, 0.1),
                (0.915, s * 0.179, 0.1),
                (0, 0, 1),
                0.092,
                0.081,
                2,
                40 + s,
                0.006 if self.tier == 2 else 0,
            )
        self.lid()

    def mesh(self, spec):
        self.frame()
        self.stack()
        pos = np.array(self.vertices)
        pos = (pos - pos.min(0)) / np.ptp(pos, axis=0)
        pos = spec["lo"] + pos * (np.asarray(spec["hi"]) - spec["lo"])
        mesh = bpy.data.meshes.new("Split spruce")
        mesh.from_pydata(pos.tolist(), [], self.faces)
        mesh.update()
        for key in ("Rounds", "Rind", "Spruce", "Snow", "Iron", "Pins"):
            mesh.materials.append(material(key))
        uv = mesh.uv_layers.new(name="Sapwood")
        mesh.polygons.foreach_set("material_index", np.asarray(self.materials, dtype="i"))
        uv.data.foreach_set("uv", np.asarray(self.uv, dtype="f").ravel())
        mesh.shade_smooth()
        mesh.normals_split_custom_set(self.normals)
        obj = bpy.data.objects.new("Cordwood rack", mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        return sum(len(f) - 2 for f in self.faces)


def build(spec, tier):
    return Rack(tier).mesh(spec)
