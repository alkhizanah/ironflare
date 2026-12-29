"""Seven hand-set granite stones and two packing wedges. All layout coordinates in centimetres."""

from math import cos, sin, tau
from random import Random
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from patina import paint

# Successive contact planes. Each boulder rests on a different slope.
JOINTS = [
    (0, 0, 0),
    (22, 0.042, -0.033),
    (42, 0.136, 0.047),
    (57, -0.045, 0.075),
    (70, 0.012, -0.055),
    (91, -0.124, 0.021),
    (105, -0.036, 0.1),
    (117, 0.106, 0.048),
]
# Foundation, staggered lower slabs, pale bridge, two opposed wedges and broken cap.
# Each sequence follows the widest fracture line, CCW viewed from above.
STONES = [
    (0, [(-51, -8), (-28, -32), (11, -46), (39, -36), (49, 4), (34, 38), (-4, 48), (-46, 31)]),
    (1, [(-47, -8), (-31, -33), (-17, -39), (12, -34), (37, -20), (31, 26), (-9, 40), (-38, 24)]),
    (0, [(-32, -12), (-11, -35), (28, -27), (41, -6), (31, 29), (1, 35), (-29, 13)]),
    (2, [(-37, -17), (-33, -29), (-23, -33), (13, -28), (33, -10), (28, 21), (-3, 29), (-24, 19)]),
    (1, [(-29, -7), (-18, -22), (8, -28), (26, -13), (31, 11), (6, 26), (-24, 19)]),
    (1, [(-24, -9), (-16, -18), (13, -21), (22, 0), (17, 18), (-11, 23), (-23, 13)]),
    (0, [(-20, -3), (-14, -16), (0, -21), (20, -13), (25, 3), (13, 17), (-9, 16)]),
]


def plane(index, x, y):
    z, dx, dy = JOINTS[index]
    return z + dx * x + dy * y


class Pile:
    def __init__(self, tier):
        self.tier = tier
        self.xyz = []
        self.faces = []
        self.uv = []
        self.mat = []
        self.surfaces = []

    def point(self, p):
        self.xyz.append(Vector(p))
        return len(self.xyz) - 1

    def face(self, mat, ids, uv=None):
        self.faces.append(ids)
        self.mat.append(mat)
        if uv is None:
            a, b, c = [self.xyz[k] for k in ids]
            axis = max(range(3), key=lambda i: abs((b - a).cross(c - a)[i]))
            scale = 39 if mat == 3 else 88
            uv = [
                (
                    self.xyz[k][(axis + 1) % 3] / scale + 0.54,
                    self.xyz[k][(axis + 2) % 3] / (scale * 0.44) + 0.53,
                )
                for k in ids
            ]
        self.uv.extend(uv)

    def stone(self, k, mat, outline):
        start = len(self.faces)
        n = len(outline)
        cx, cy = [sum(row) / n for row in zip(*outline)]
        rng = Random(197 + k)
        columns = []
        for i, (x, y) in enumerate(outline):
            dx, dy = x - cx, y - cy
            # Alternate deep undercuts and upright, split faces.
            lower = rng.uniform(0.84, 1.05)
            upper = rng.uniform(0.81, 1.05)
            sole = lower * rng.uniform(0.65, 0.91)
            crown = upper * rng.uniform(0.71, 0.953)
            column = []
            for s, t in [
                (sole, 0),
                (lower, rng.uniform(0.08, 0.38)),
                (upper, rng.uniform(0.56, 0.94)),
                (crown, 1),
            ]:
                shear = rng.uniform(-0.052, 0.052)
                px = cx + dx * s - dy * shear
                py = cy + dy * s + dx * shear
                low = plane(k, px, py) - (0.34 if k else 0)
                high = plane(k + 1, px, py)
                z = low + (high - low) * t
                column.append(Vector((px, py, z)))
            columns.append(column)
        # Add flake scars along alternate edges, then the smaller chips on remaining ones.
        rim = []
        for i, col in enumerate(columns):
            rim.append(col)
            if self.tier == 2 or self.tier == 1 and i % 2:
                rng = Random(880 + 113 * k + i)
                other = columns[(i + 1) % n]
                cut = []
                t = rng.uniform(0.29, 0.71)
                for row, (a, b) in enumerate(zip(col, other)):
                    v = a.lerp(b, t + rng.uniform(-0.105, 0.105))
                    scuff = rng.uniform(-0.092, 0.056)
                    v.x += (v.x - cx) * scuff
                    v.y += (v.y - cy) * scuff
                    if row in (1, 2):
                        v.z += rng.uniform(-1.9, 1.9)
                    else:
                        v.z = plane(k + (row == 3), v.x, v.y) - (0.34 if row == 0 and k else 0)
                    cut.append(v)
                rim.append(cut)
        n = len(rim)
        sides = [[self.point(v) for v in col] for col in rim]
        lid = self.point((cx, cy, plane(k + 1, cx, cy) + 0.22))
        sole = self.point((cx, cy, plane(k, cx, cy) - (0.34 if k else 0)))
        # A local orthographic projection for each complete break plane avoids
        # streaks across the sloping shoulders and keeps grains at a common scale.
        for i, col in enumerate(sides):
            following = sides[(i + 1) % n]
            a, b = rim[i], rim[(i + 1) % n]
            for j in range(3):
                ids = [col[j], following[j], following[j + 1], col[j + 1]]
                across = ((b[j] - a[j]) + (b[j + 1] - a[j + 1])).normalized()
                up = (a[j + 1] + b[j + 1] - a[j] - b[j]).normalized()
                up = (up - across * up.dot(across)).normalized()
                uv = [
                    (
                        0.153 * k + self.xyz[t].dot(across) / 86 + 0.073 * i,
                        0.51 + (self.xyz[t] - (a[1] + a[2]) * 0.5).dot(up) / 37,
                    )
                    for t in ids
                ]
                tris = (
                    ((0, 1, 2), (2, 3, 0))
                    if (a[j] - b[j + 1]).length < (a[j + 1] - b[j]).length
                    else ((0, 1, 3), (1, 2, 3))
                )
                for tri in tris:
                    self.face(mat, [ids[t] for t in tri], [uv[t] for t in tri])
            self.face(mat, [lid, col[-1], following[-1]])
            self.face(mat, [sole, following[0], col[0]])
        self.surfaces.append(BVHTree.FromPolygons(self.xyz, self.faces[start:], all_triangles=True))

    def chock(self, k, mat, outline, h):
        lower = [self.point((x, y, plane(k, x, y) - 0.9)) for x, y in outline]
        cx, cy = [sum(a) / len(outline) for a in zip(*outline)]
        top = [
            self.point((x * 0.8 + cx * 0.2, y * 0.8 + cy * 0.2, plane(k, x, y) + t * h))
            for (x, y), t in zip(outline, [0.44, 0.91, 1, 0.76, 0.53])
        ]
        for i, j in enumerate([1, 2, 3, 4, 0]):
            self.face(mat, [lower[i], lower[j], top[i]])
            self.face(mat, [top[i], lower[j], top[j]])
            if 0 < i < 4:
                self.face(mat, [lower[0], lower[j], lower[i]])
                self.face(mat, [top[0], top[i], top[j]])

    def drift(self, k, cx, cy, rx, ry, angle, h, n):
        rng = Random(907 + k + int(cx))

        def ground(x, y):
            if k < 0:
                return 0.5
            p = self.surfaces[k].ray_cast((x, y, 145), (0, 0, -1))[0]
            if p is not None:
                return p.z
            return None

        center = self.point((cx, cy, ground(cx, cy) + h))
        edge = []
        n += self.tier * (n // 2) + (self.tier if k == 6 else 0)
        for i in range(n):
            theta = tau * (i + rng.uniform(-0.21, 0.21)) / n
            r = rng.uniform(0.78, 1.17)
            if k == 6 and cos(theta) > 0.78 and sin(theta) < 0:
                r *= 0.42
            dx, dy = rx * r * cos(theta), ry * r * sin(theta)
            x, y = dx * cos(angle) - dy * sin(angle), dx * sin(angle) + dy * cos(angle)
            pair = []
            for f, t in [(1, -0.23), (rng.uniform(0.5, 0.8), rng.uniform(0.49, 0.99))]:
                a, b = cx + f * x, cy + f * y
                # Retract stray snow vertices onto their own stone.
                z = ground(a, b)
                while z is None and f > 0.025:
                    f *= 0.933
                    a, b = cx + f * x, cy + f * y
                    z = ground(a, b)
                assert z is not None
                pair.append(self.point((a, b, z + h * t)))
            edge.append(pair)
        for i, (a, b) in enumerate(edge):
            c, d = edge[(i + 1) % n]
            self.face(3, [a, c, b])
            self.face(3, [c, d, b])
            self.face(3, [b, d, center])

    def assemble(self, spec):
        for i, (m, profile) in enumerate(STONES):
            self.stone(i, m, profile)
        self.chock(1, 1, [(13, -31), (21, -36), (31, -32), (27, -24), (15, -23)], 7.6)
        self.chock(2, 1, [(-38, -12), (-33, -20), (-23, -24), (-22, -14), (-33, -6)], 7.5)
        self.drift(6, -4, 0, 15, 19, 0.15, 5.96, 12)
        self.drift(0, 5, -34, 12, 5, -0.08, 3.7, 5)
        self.drift(1, -20, -25, 8.5, 5.8, 0.43, 3, 5)
        self.drift(3, -25, -15, 8, 4, 1.18, 2.8, 5)
        self.drift(4, 3, 18, 8, 4, 0.08, 2.2, 4)
        self.drift(-1, -46, -15, 11, 6, -1.05, 6.7, 6)
        xyz = np.array(self.xyz)
        xyz = (xyz - xyz.min(0)) / np.ptp(xyz, axis=0)
        xyz = spec["lo"] + xyz * (np.array(spec["hi"]) - spec["lo"])
        mesh = bpy.data.meshes.new("Pass marker")
        mesh.from_pydata(xyz.tolist(), [], self.faces)
        mesh.update()
        for key in ("Granodiorite", "Gneiss", "Feldspar", "Spindrift"):
            mesh.materials.append(paint(key))
        uv = mesh.uv_layers.new(name="Mineral grain")
        mesh.polygons.foreach_set("material_index", np.asarray(self.mat, dtype="i"))
        uv.data.foreach_set("uv", np.asarray(self.uv, dtype="f").ravel())
        mesh.shade_smooth()
        normals = []
        for poly in mesh.polygons:
            for idx in poly.vertices:
                f = poly.normal
                v = mesh.vertices[idx].normal
                blend = 0.76 if poly.material_index == 3 else 0.42
                normals.append(tuple(f.lerp(v, blend).normalized()))
        mesh.normals_split_custom_set(normals)
        obj = bpy.data.objects.new("Alpine cairn", mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        return len(self.faces)


def build(spec, tier):
    return Pile(tier).assemble(spec)
