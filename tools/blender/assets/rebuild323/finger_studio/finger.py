"""Blank alpine trail blades on a chamfered larch post. Local front is -Y."""

from math import radians, sin, cos, tau
from random import Random
import bpy
from mathutils import Vector
import numpy as np
from finish import material

LARCH, PAINT, EDGE, SNOW, BLUE, IRON, ZINC = range(7)
# Blade centre, azimuth about Z, board height. Headings are measured from +X.
BLADES = [(2.16, 162, 0.20), (1.88, -18, 0.20), (1.60, -140, 0.195), (1.38, 42, 0.18)]


def square(r, c):
    if not c:
        return [(-r, -r), (r, -r), (r, r), (-r, r)]
    return [
        (-r + c, -r),
        (r - c, -r),
        (r, -r + c),
        (r, r - c),
        (r - c, r),
        (-r + c, r),
        (-r, r - c),
        (-r, -r + c),
    ]


class Marker:
    def __init__(self, tier):
        self.tier = tier
        self.xyz = []
        self.faces = []
        self.mat = []
        self.uv = []

    def vertex(self, p):
        self.xyz.append(Vector(p))
        return len(self.xyz) - 1

    def face(self, ids, mat, uv=None):
        ids = list(ids)
        if uv is None:
            a, b, c = [self.xyz[i] for i in ids[:3]]
            normal = (b - a).cross(c - a)
            axis = max(range(3), key=lambda i: abs(normal[i]))
            sc = 0.53 if mat == SNOW else 0.208
            uv = [
                (0.53 + self.xyz[i][(axis + 1) % 3] / sc, 0.46 + self.xyz[i][(axis + 2) % 3] / sc)
                for i in ids
            ]
        self.faces.append(ids)
        self.mat.append(mat)
        self.uv.extend(uv)

    def tower(self, levels, mat, base=False, top=False):
        rings = []
        for z, r, c in levels:
            rings.append([self.vertex((x, y, z)) for x, y in square(r, c)])
        if base:
            self.face(rings[0][::-1], mat)
        if top:
            self.face(rings[-1], mat)
        n = len(rings[0])
        for a, b in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                if mat == LARCH:
                    lo = (i // 2) * 0.25 + 0.01
                    hi = lo + (0.034 if i % 2 else 0.229)
                    uv = [(0.01, lo), (0.01, hi), (0.99, hi), (0.99, lo)]
                elif mat == EDGE:
                    uv = [(0.008, 0.51), (0.992, 0.51), (0.992, 0.982), (0.008, 0.982)]
                else:
                    uv = [(0.008, 0.015), (0.992, 0.015), (0.992, 0.985), (0.008, 0.985)]
                self.face([a[i], a[j], b[j], b[i]], mat, uv)

    def bank(self, top=False):
        rng = Random(35 if top else 803)
        n = ([8, 12, 16] if top else [10, 13, 20])[self.tier]
        levels = [(1, 2.394), (0.79, 2.439)] if top else [(1, 0), (0.77, 0.123), (0.425, 0.207)]
        if self.tier == 2 and not top:
            levels.insert(1, (0.92, 0.041))
        rings = []
        for row, (radius, z) in enumerate(levels):
            ring = []
            for i in range(n):
                t = tau * (i + rng.uniform(-0.18, 0.18)) / n + (tau / 8 if top else 0)
                r = radius * rng.uniform(0.891, 1.044)
                x, y = cos(t) * r, sin(t) * r
                dz = rng.uniform(-1, 1) * (0.009 if top else 0.024) if row else 0
                if top:
                    if row == 0:
                        t = tau * i / n + tau / 8
                        x, y = cos(t), sin(t)
                        r = 0.115 / max(abs(x), abs(y))
                        x *= r
                        y *= r
                    else:
                        x *= 0.116
                        y *= 0.113
                else:
                    x *= 0.544
                    y *= 0.474
                ring.append(self.vertex((x, y, z + dz)))
            rings.append(ring)
        peak = self.vertex((-0.009, 0.007, 2.4634) if top else (-0.025, -0.015, 0.258))
        for i in range(n):
            j = (i + 1) % n
            for a, b in zip(rings, rings[1:]):
                self.face([a[i], a[j], b[j]], SNOW)
                self.face([a[i], b[j], b[i]], SNOW)
            self.face([rings[-1][i], rings[-1][j], peak], SNOW)

    def bracket(self, coord, z):
        # A forge-bent strap encircles the shaft. Two flat cheeks sandwich
        # the blade and a through-bolt bears on both cheeks.
        c = 0.013 if self.tier else 0
        self.tower([(z - 0.03, 0.086, c), (z + 0.03, 0.086, c)], IRON)
        for s in [-1, 1]:

            def pt(x, y, h):
                return coord(x, y * s, h)

            corners = [(0.069, -0.03), (0.193, -0.03), (0.193, 0.03), (0.069, 0.03)]
            a, b = [[pt(x, y, h) for x, h in corners] for y in [0.024, 0.036]]

            def side(ids):
                uv = [(0.007, 0.013), (0.994, 0.013), (0.994, 0.984), (0.007, 0.984)]
                self.face(ids if s < 0 else ids[::-1], IRON, uv if s < 0 else uv[::-1])

            side(b)
            for i, j in [(0, 1), (1, 2), (2, 3)]:
                side([a[i], a[j], b[j], b[i]])
            n = 6 if self.tier else 5

            def head(r, y):
                return [pt(0.16 + r * cos(tau * i / n), y, -s * r * sin(tau * i / n)) for i in range(n)]

            rim = head(0.017, 0.035)
            if self.tier:
                fast = head(0.014, 0.047)
                for i in range(n):
                    j = (i + 1) % n
                    self.face([rim[i], rim[j], fast[j], fast[i]], ZINC)
                self.face(fast, ZINC)
            else:
                center = pt(0.16, 0.046, 0)
                for i in range(n):
                    self.face([rim[i], rim[(i + 1) % n], center], ZINC)

    def blade(self, position, angle, h, k, spec):
        a = radians(angle)
        dx, dy = cos(a), sin(a)
        if self.tier == 2:
            reach = 0.004 * min(abs(dx), abs(dy))
        else:
            reach = 0

        def coord(u, v, z):
            return self.vertex((dx * u - dy * v, dy * u + dx * v, position + z))

        # Solve for the end plane directly so the tips match the game envelope
        # without stretching the square shaft or distorting any heading.
        radius = [-spec["lo"][0], spec["hi"][0], -spec["lo"][1], spec["hi"][1]][k] + reach
        end = (radius - 0.025 * abs(dy)) / abs(dx) if k < 2 else (radius - 0.025 * abs(dx)) / abs(dy)
        start = 0.067
        cut = 0.072
        profile = [(start, -h / 2), (end, -h / 2), (end, h / 2 - cut), (end - cut, h / 2), (start, h / 2)]

        def band(side, bevel=0):
            return [
                coord(x + bevel * (1 if i in [0, 4] else -1), side, z + bevel * (1 if i < 2 else -1))
                for i, (x, z) in enumerate(profile)
            ]

        bevel = 0.004 if self.tier == 2 else 0
        front = band(-0.025, bevel)
        back = band(0.025, bevel)
        uv = [
            (0.006 + 0.988 * (x - start) / (end - start), (k + 0.006 + 0.988 * (z / h + 0.5)) * 0.25)
            for x, z in profile
        ]
        self.face(front, PAINT, uv)
        self.face(back[::-1], PAINT, uv[::-1])
        rings = [front, back] if not bevel else [front, band(-0.021), band(0.021), back]
        for a, b in zip(rings, rings[1:]):
            for i in range(5):
                j = (i + 1) % 5
                self.face(
                    [a[i], b[i], b[j], a[j]],
                    EDGE,
                    [(0, 0.034), (0.05, 0.034), (0.05, 0.455), (0, 0.455)]
                    if i == 1
                    else [(0, 0.55), (0, 0.97), (0.98, 0.97), (0.98, 0.55)],
                )
        self.bracket(coord, position)
        # Leave a narrow weather-exposed dark edge beneath the broken snow lip.
        seg = [3, 5, 6][self.tier]
        rng = Random(502 + k)
        sections = []
        for i in range(seg + 1):
            t = i / seg
            x = 0.106 + (end - cut - 0.116) * t
            f = 0.38 if i in [0, seg] else rng.uniform(0.65, 1.32)
            w = rng.uniform(0.025, 0.032)
            peak = f * rng.uniform(0.021, 0.035)
            section = [(-w, -0.002), (-0.013, peak), (0.014, peak * 0.91), (w, -0.002)]
            sections.append(
                [
                    coord(
                        x + (rng.uniform(-0.01, 0.01) if j in [1, 2] and 0 < i < seg else 0), y, h / 2 + v
                    )
                    for j, (y, v) in enumerate(section)
                ]
            )
        for a, b in zip(sections, sections[1:]):
            for i in range(3):
                self.face([a[i], b[i], b[i + 1], a[i + 1]], SNOW)
        self.face(sections[0], SNOW)
        self.face(sections[-1][::-1], SNOW)

    def assemble(self, spec):
        self.tower([(0.098, 0.08, 0.012), (2.348, 0.08, 0.012)], LARCH)
        self.tower([(0.951, 0.098, 0.011), (1.069, 0.098, 0.011)], BLUE, True, True)
        levels = [(2.322, 0.11, 0.011), (2.4, 0.11, 0.011)]
        if self.tier:
            levels = [(2.322, 0.094, 0.011), (2.344, 0.11, 0.011), (2.4, 0.11, 0.011)]
        self.tower(levels, EDGE, True)
        self.bank()
        self.bank(True)
        for k, (z, angle, h) in enumerate(BLADES):
            self.blade(z, angle, h, k, spec)
        mesh = bpy.data.meshes.new("Larch waymarker")
        mesh.from_pydata([tuple(p) for p in self.xyz], [], self.faces)
        mesh.update()
        for key in ("Larch", "Paint", "Endgrain", "Powder", "Collar", "Straps", "Zinc"):
            mesh.materials.append(material(key))
        uv = mesh.uv_layers.new(name="Timber and whitewash")
        mesh.polygons.foreach_set("material_index", np.asarray(self.mat, dtype="i"))
        uv.data.foreach_set("uv", np.asarray(self.uv, dtype="f").ravel())
        mesh.shade_smooth()
        normals = []
        for face in mesh.polygons:
            for index in face.vertices:
                normal = face.normal
                if face.material_index == SNOW:
                    normal = normal.lerp(mesh.vertices[index].normal, 0.8).normalized()
                normals.append(tuple(normal))
        mesh.normals_split_custom_set(normals)
        obj = bpy.data.objects.new("Winter fingerpost", mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        return sum(len(f) - 2 for f in self.faces)


def build(spec, tier):
    return Marker(tier).assemble(spec)
