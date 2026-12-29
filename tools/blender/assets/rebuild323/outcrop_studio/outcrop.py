"""Wind-scoured granite. Coordinates in cm, in the original rock's local frame."""

from random import Random

import bpy
from mathutils import Vector as V
import numpy as np
from granite import paint

# Stations along the rib, looking from above. On each course, points 3,4,5
# form the broken west lip, recessed throat and east lip of the fissure.
SCARP = [
    [
        (-79, -12),
        (-66, -42),
        (-28, -56),
        (8, -49),
        (21, -29),
        (37, -53),
        (80, -50),
        (103, -35),
        (114, 4),
        (102, 47),
        (66, 73),
        (12, 79),
        (-43, 64),
        (-70, 38),
    ],
    [
        (-83, -4, 55),
        (-55, -38, 73),
        (-20, -61, 66),
        (16, -64, 66),
        (25, -20, 72),
        (49, -43, 77),
        (83, -40, 79),
        (103, -29, 70),
        (110, 16, 87),
        (86, 52, 63),
        (62, 79, 77),
        (17, 87, 60),
        (-39, 68, 47),
        (-67, 44, 68),
    ],
    [
        (-64, -2, 114),
        (-44, -43, 129),
        (1, -46, 114),
        (46, -47, 121),
        (41, -1, 116),
        (70, -25, 119),
        (78, -17, 124),
        (92, -2, 115),
        (94, 19, 127),
        (79, 48, 141),
        (53, 68, 118),
        (12, 76, 119),
        (-40, 52, 106),
        (-62, 27, 128),
    ],
    [
        (-28, 3, 163),
        (-12, -13, 174),
        (19, -16, 190),
        (39, -23, 161),
        (39, 17, 153),
        (62, -3, 156),
        (73, 7, 160),
        (81, 18, 148),
        (79, 32, 166),
        (65, 47, 178),
        (39, 61, 182),
        (6, 53, 170),
        (-18, 43, 161),
        (-32, 22, 154),
    ],
    [
        (6, 14, 186),
        (14, 2, 196),
        (32, -2, 202),
        (46, -3, 198),
        (44, 16, 175),
        (69, 17, 190),
        (74, 23, 193),
        (75, 30, 198),
        (69, 37, 195),
        (54, 44, 194),
        (40, 49, 199),
        (29, 46, 197),
        (12, 38, 196),
        (8, 28, 193),
    ],
]
BUTTRESS = [
    [
        (-133, -44),
        (-120, -65),
        (-99, -74),
        (-62, -68),
        (-44, -47),
        (-49, -4),
        (-70, 21),
        (-104, 23),
        (-131, -6),
    ],
    [
        (-146, -41, 61),
        (-130, -63, 45),
        (-108, -73, 58),
        (-65, -70, 84),
        (-38, -39, 60),
        (-50, -1, 55),
        (-69, 25, 71),
        (-106, 25, 50),
        (-139, 1, 77),
    ],
    [
        (-141, -45, 100),
        (-130, -54, 109),
        (-111, -62, 112),
        (-75, -51, 128),
        (-52, -31, 113),
        (-58, 1, 119),
        (-80, 19, 108),
        (-112, 22, 117),
        (-132, -2, 108),
    ],
    [
        (-126, -30, 125),
        (-114, -35, 127),
        (-103, -42, 123),
        (-78, -37, 130),
        (-68, -21, 125),
        (-74, 0, 127),
        (-86, 11, 131),
        (-106, 5, 136),
        (-122, -12, 132),
    ],
]
LEDGE = [
    [(-1, -66), (32, -86), (73, -95), (110, -88), (136, -72), (131, -30), (99, -12), (38, -20)],
    [
        (0, -61, 21),
        (17, -92, 28),
        (65, -101, 22),
        (111, -94, 34),
        (141, -64, 38),
        (129, -33, 37),
        (93, -15, 39),
        (32, -32, 39),
    ],
    [
        (9, -57, 39),
        (28, -92, 43),
        (64, -99, 48),
        (114, -92, 51),
        (139, -67, 49),
        (113, -35, 59),
        (91, -21, 65),
        (38, -41, 46),
    ],
]
FOOT = [
    [(-83, 61), (-44, 46), (-7, 53), (3, 83), (-24, 108), (-63, 110), (-85, 88)],
    [
        (-67, 73, 28),
        (-47, 62, 36),
        (-28, 72, 32),
        (-19, 83, 23),
        (-35, 94, 28),
        (-51, 93, 32),
        (-64, 86, 27),
    ],
]


class Formation:
    def __init__(self):
        self.xyz = []
        self.faces = []
        self.slot = []

    def point(self, p):
        self.xyz.append(V((*p, 0) if len(p) == 2 else p))
        return len(self.xyz) - 1

    def face(self, a, b, c, snow=False):
        self.faces.append((a, b, c))
        self.slot.append(int(snow))

    def strip(self, base, top, closed=True, snow=False):
        for j in range(0 if closed else 1, len(base)):
            a, b = base[j - 1], base[j]
            c, d = top[j], top[j - 1]
            # Use the shorter diagonal to retain ledges instead of spiky fans.
            if (self.xyz[a] - self.xyz[c]).length < (self.xyz[b] - self.xyz[d]).length:
                self.face(a, b, c, snow)
                self.face(a, c, d, snow)
            else:
                self.face(a, b, d, snow)
                self.face(d, b, c, snow)

    def stone(self, rings, apex):
        prev = None
        for stations in rings:
            ring = list(map(self.point, stations))
            if prev:
                self.strip(prev, ring)
            prev = ring
        center = self.point(apex)
        for j, pt in enumerate(ring):
            if rings is SCARP and j in (5, 6, 7, 8):
                continue
            self.face(ring[j - 1], pt, center)
        if rings is SCARP:
            for i in range(5, 8):
                self.face(ring[4], ring[i], ring[i + 1])
            self.face(ring[4], ring[8], center)

    def bank(self, rows):
        prev = None
        for stations in rows:
            row = list(map(self.point, stations))
            if prev:
                n = min(len(prev), len(row))
                self.strip(prev[:n], row[:n], False, True)
            prev = row

    def snow(self):
        # Scalloped drift rising from the gap through to the lip of the right shelf.
        self.bank(
            [
                [(-69, -63, 0), (-48, -82, 0), (-31, -97, 0), (-9, -104, 0), (41, -93, 0)],
                [
                    (-58, -57, 8),
                    (-39, -64, 13),
                    (-21, -73, 19),
                    (-4, -83, 22),
                    (18, -89, 34),
                    (38, -90, 36),
                    (55, -94, 40),
                    (77, -91, 42),
                    (94, -91, 43),
                    (119, -82, 42),
                    (133, -62, 41),
                ],
                [
                    (-56, -45, 9),
                    (-36, -61, 18),
                    (-17, -60, 24),
                    (6, -65, 42),
                    (22, -82, 42),
                    (41, -86, 53),
                    (54, -89, 55),
                    (79, -94, 57),
                    (99, -89, 58),
                    (117, -80, 57),
                    (129, -60, 49),
                ],
                [
                    (-48, -25, 0),
                    (-34, -35, 3),
                    (-9, -39, 20),
                    (13, -33, 35),
                    (29, -46, 49),
                    (44, -39, 54),
                    (64, -34, 75),
                    (85, -36, 72),
                    (100, -35, 59),
                    (111, -36, 47),
                    (114, -39, 40),
                ],
            ]
        )
        # A sparse patch collected by the sheltered rear toe. Its edge sinks into the stone.
        patch = [self.point((x, y, z - 2.7)) for x, y, z in FOOT[-1]]
        center = self.point((-52, 79, 39))
        for i, v in enumerate(patch):
            self.face(patch[i - 1], v, center, True)
        self.bank(
            [
                [(-134, -43, 0), (-128, -71, 0), (-111, -77, 0), (-88, -81, 0), (-60, -67, 0)],
                [(-132, -41, 6), (-118, -61, 9), (-97, -67, 5), (-86, -64, 11), (-63, -64, 6)],
            ]
        )
        a, b, c, d, e = map(
            self.point, [(46, -95, 0), (83, -102, 0), (111, -91, 0), (95, -82, 7), (72, -81, 6)]
        )
        for tri in [(a, b, e), (e, b, d), (b, c, d)]:
            self.face(*tri, True)

    def model(self):
        self.stone(SCARP, (35, 18, 190))
        self.stone(BUTTRESS, (-100, -18, 138))
        self.stone(LEDGE, (80, -52, 63))
        self.stone(FOOT, (-48, 79, 36))
        self.snow()
        print("Base triangles:", len(self.faces), flush=True)

    def refine(self, limit):
        # Split shared edges in both neighbours, carrying each island's own UVs.
        rng = Random(372)
        while len(self.faces) < limit - 1:
            edges = {}
            for i, face in enumerate(self.faces):
                for k in range(3):
                    e = tuple(sorted((face[k], face[k - 1])))
                    edges.setdefault(e, []).append((i, k))

            def weight(item):
                (a, b), near = item
                v, w = self.xyz[a], self.xyz[b]
                if min(v.z, w.z) < 0.01 and max(v.z, w.z) < 0.01:
                    return 0
                # Chip the visible outline and exposed lip before splitting the broad planes.
                ridge = max(v.z, w.z) > 150 or (min(v.x, w.x) > 25 and max(v.y, w.y) < -35)
                priority = 1.7 if ridge else 1
                if self.slot[near[0][0]]:
                    priority = 1.92
                return (w - v).length * priority * rng.uniform(0.65, 1.28)

            (a, b), adj = max(edges.items(), key=weight)
            v, w = self.xyz[a], self.xyz[b]
            t = rng.uniform(0.34, 0.66)
            direction = V()
            for i, k in adj:
                p, q, r = (self.xyz[j] for j in self.faces[i])
                direction += (q - p).cross(r - p).normalized()
            mid = v.lerp(w, t)
            offset = (
                (0.053 if self.slot[i] else 0.119) * min(56, (v - w).length) * rng.uniform(-0.67, 1.04)
            )
            mid += direction.normalized() * offset
            for j in range(3):
                mid[j] = max(self.low[j], min(self.high[j], mid[j]))
            index = self.point(mid)
            for i, k in adj:
                f, uv = self.faces[i], self.uv[i]
                s = t if f[k - 1] == a else 1 - t
                inner = (1 - s) * uv[k - 1] + s * uv[k]
                self.faces[i] = (f[k - 1], index, f[k - 2])
                self.uv[i] = np.array([uv[k - 1], inner, uv[k - 2]])
                self.face(index, f[k], f[k - 2], self.slot[i])
                self.uv.append(np.array([inner, uv[k], uv[k - 2]]))

    def make(self, spec, tier):
        self.model()
        self.low = np.min(self.xyz, axis=0)
        self.high = np.max(self.xyz, axis=0)
        materials, self.uv = paint(self.xyz, self.faces, self.slot)
        self.refine((0, 470, 626)[tier])
        pts = (np.asarray(self.xyz) - self.low) / (self.high - self.low)
        pts = spec["lo"] + pts * (np.asarray(spec["hi"]) - spec["lo"])
        mesh = bpy.data.meshes.new("Granite spur")
        mesh.from_pydata(pts.tolist(), [], self.faces)
        mesh.update()
        assert not mesh.validate(verbose=True)
        for mat in materials:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", np.asarray(self.slot, dtype="i"))
        mesh.uv_layers.new(name="Weathered surface").data.foreach_set(
            "uv", np.asarray(self.uv, dtype="f").ravel()
        )
        mesh.shade_smooth()
        normals = []
        for poly in mesh.polygons:
            n = poly.normal
            for i in poly.vertices:
                v = mesh.vertices[i].normal
                strength = 0.89 if poly.material_index else 0.48
                strength *= min(1, max(0, n.dot(v) + 0.32))
                normals.append(n.lerp(v, strength).normalized())
        mesh.normals_split_custom_set(normals)
        obj = bpy.data.objects.new("Jointed granite and spindrift", mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        return len(self.faces)


def build(spec, tier):
    return Formation().make(spec, tier)
