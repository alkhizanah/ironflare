"""030 · Alpine ranger in metres."""

from pathlib import Path
from collections import defaultdict
from math import sin, cos, tau
from random import Random
import json, os, sys
import numpy as np
import paint

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
T = Path(os.environ["TMPDIR"]) / "ranger_asset"
BASE = json.loads((ROOT / "spec.json").read_text())["030"]
KEYS = ["030", "030-medium", "030-high"]
V = np.asarray
QUAD = [(0, 0), (1, 0), (1, 1), (0, 1)]
UP = (0, 0, 1)


class Ranger:
    def __init__(self, key):
        self.key = key
        self.level = KEYS.index(key)
        self.spec = dict(BASE, cap=int(BASE["cap"] * (1 + self.level * 0.5)))
        self.r = Random(84)
        self.walls = defaultdict(list)
        self.side = 0
        self.origin = (0, 0)
        self.group = "Foundations"

    def turn(self, p):
        x, y, z = p
        a, b = self.origin
        u, v = ((x, y), (-y, x), (-x, -y), (y, -x))[self.side]
        return (float(a + u), float(b + v), float(z))

    def face(self, points, m, uv=None, normal=None):
        if uv is None:
            n = len(points)
            uv = (
                QUAD
                if n == 4
                else [(0.5 + 0.48 * cos(tau * j / n), 0.5 + 0.48 * sin(tau * j / n)) for j in range(n)]
            )
        if normal is not None:
            a, b, c = map(V, points[:3])
            if np.dot(np.cross(b - a, c - a), V(normal)) < 0:
                points = points[::-1]
                uv = uv[::-1]
        self.walls[self.group].append(([self.turn(pt) for pt in points], m, uv))

    def beam(self, a, b, w, h, m="beam", ends="ab"):
        a, b = V(a), V(b)
        u = b - a
        length = float(np.linalg.norm(u))
        u = u / length
        v = np.cross((0, 1, 0) if abs(u[2]) > 0.98 else UP, u)
        v *= w / 2 / np.linalg.norm(v)
        p = np.cross(u, v) * h / w
        section = [-v - p, v - p, v + p, -v + p]
        start = [a + q for q in section]
        stop = [b + q for q in section]
        for i in range(4):
            if str(i) in ends:
                continue
            span = min(1, length / 4.8)
            x = self.r.uniform(0, 1 - span)
            y = self.r.uniform(0.01, 0.23)
            d = min(0.745, (w if i % 2 else h) * 2.55)
            self.face(
                [start[i - 1], start[i], stop[i], stop[i - 1]],
                m,
                [(x, y), (x, y + d), (x + span, y + d), (x + span, y)],
            )
        if "a" in ends:
            self.face(start[::-1], m)
        if "b" in ends:
            self.face(stop, m)

    def block(self, x, y, z, w, d, h, m="granite", skip="d", taper=1, front=None, top=None):
        def shape(r, z):
            return [
                (x + u * w * 0.5 * r, y + v * d * 0.5 * r, z)
                for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]

        a, b = shape(1, z), shape(taper, z + h)
        for j, k in enumerate("frbl"):
            if k in skip:
                continue
            e = (j + 1) % 4
            poly = [a[j], a[e], b[e], b[j]]
            material = front if not j and front else m
            if material == "door":
                uv = [(0, 0), (0, 1), (1, 1), (1, 0)]
            else:
                uv = QUAD
            self.face(poly, material, uv)
        if "t" not in skip:
            self.face(b, top or m)
        if "d" not in skip:
            self.face(a[::-1], m)

    def kiosk(self):
        B = self.beam
        L = self.block
        d = self.level
        self.group = "Masonry plinth and recessed panels"
        L(1.9, 0.27, -1.00017, 4.618, 3.10, 1.04, "rock", "dt")
        # Course steps around the side threshold. The opening is set into the sill.
        L(1.79, 0.27, 0, 4.54, 3.25, 0.432, "stone", "dr", top="snow")
        for y in (-0.878, 1.418):
            L(4.164, y, 0, 0.228, 0.954, 0.432, "pier", "dl", top="snow")
        L(4.165, 0.27, 0.002, 0.49, 1.348, 0.069, "rock", "dl", top="coping")
        for y in [-1.188, 1.728]:
            L(-1.76, y, -0.009, 0.522, 0.488, 0.446, "pier", "d", top="snow")
            B((-1.76, y, 0.398), (-1.76, y, 3.12), 0.219, 0.219, "strut", "")
            B((-1.76, y, 2.22), (-1.086, y, 2.895), 0.145, 0.145, "gold", "")
            B(
                (-1.76, y, 2.245),
                (-1.76, y + (0.60 if y < 0 else -0.60), 2.89),
                0.147,
                0.147,
                "gold",
                "",
            )
        L(1.824, 0.27, 0.429, 4.458, 3.132, 0.099, "chestnut", "dt")
        for y in [-0.829, 1.369]:
            L(4.123, y, 0.428, 0.159, 0.923, 0.101, "chestnut", "dtl")
        for x in [-0.333, 4.133]:
            for y in [-1.214, 1.754]:
                B((x, y, 0.422), (x, y, 2.985), 0.223, 0.223, "chestnut", "")

        def panel(x0, x1, y, z0, z1, m, side=0):
            self.side = side

            def uv(x, z):
                if m == "wall":
                    return ((x - 1.9) / 4.5 + 0.5, (z - 0.49) / 2.39)
                if m == "boards":
                    return ((z - 0.4) / 2.49, (x - (-0.27 if side == 3 else 0.27)) / 3.1 + 0.5)
                if m == "door":
                    return ((z - z0) / (z1 - z0), (x - x0) / (x1 - x0))
                return ((x - x0) / (x1 - x0), (z - z0) / (z1 - z0))

            pts = [(a, y, c) for a, c in [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]]
            self.face(pts, m, [uv(a, c) for a, b, c in pts])
            self.side = 0

        # True openings leave a 12cm rebate at both the service hatch and door.
        for a, b, c, e in [
            (-0.28, 0.47, 0.511, 2.86),
            (3.33, 4.07, 0.511, 2.86),
            (0.47, 3.33, 0.511, 1.23),
            (0.47, 3.33, 2.522, 2.86),
        ]:
            panel(a, b, -1.26, c, e, "wall")
        self.face(
            [(4.066, 1.80, 0.511), (-0.266, 1.80, 0.511), (-0.266, 1.8, 2.86), (4.066, 1.8, 2.86)],
            "wall",
        )
        panel(-1.68, 1.143, -0.38, 0.511, 2.86, "boards", 3)
        panel(-1.135, -0.315, -4.18, 0.511, 2.86, "boards", 1)
        panel(0.796, 1.678, -4.18, 0.511, 2.86, "boards", 1)
        panel(-0.315, 0.796, -4.18, 2.377, 2.86, "boards", 1)
        panel(-0.365, 0.845, -4.106, 0.058, 2.44, "door", 1)
        self.group = "Timber casings and battens"
        for x in np.linspace(0.036, 3.764, 10):
            B((x, 1.822, 0.499), (x, 1.822, 2.84), 0.067, 0.067, "beam", "1")
            if x < 0.455 or x > 3.345:
                B((x, -1.282, 0.499), (x, -1.282, 2.84), 0.067, 0.067, "beam", "3")
            else:
                B((x, -1.282, 0.502), (x, -1.282, 1.16), 0.065, 0.068, "beam", "3")
        for y in np.linspace(-0.88, 1.42, 6):
            B((-0.398, y, 0.49), (-0.398, y, 2.86), 0.048, 0.067, "beam", "2")
            if y < -0.416 or y > 0.912:
                B((4.198, y, 0.49), (4.198, y, 2.86), 0.052, 0.07, "beam", "0")
        for y in [-0.394, 0.874]:
            B((4.167, y, 0.023), (4.167, y, 2.435), 0.184, 0.177, "paint", "")
        B((4.18, -0.551, 2.427), (4.18, 1.031, 2.427), 0.189, 0.158, "paint")
        for z in (0.53, 1.972):
            B((4.138, -0.335, z), (4.138, 0.416, z), 0.056, 0.084, "iron", "b")
            if d:
                B((4.165, -0.315, z - 0.089), (4.165, -0.315, z + 0.089), 0.073, 0.079, "iron")
                for y in (-0.15, 0.311):
                    L(4.169, y, z - 0.018, 0.028, 0.04, 0.035, "rail", "l")
        B((4.145, 0.672, 1.027), (4.145, 0.672, 1.358), 0.082, 0.088, "iron")
        B((4.203, 0.475, 1.226), (4.203, 0.695, 1.226), 0.058, 0.042, "rail")
        if d:
            B((4.144, 0.675, 1.226), (4.25, 0.675, 1.226), 0.05, 0.055, "rail")
        self.group = "Recessed serving window"
        for x in [0.452, 3.348]:
            B((x, -1.248, 1.253), (x, -1.248, 2.596), 0.183, 0.307, "paint", "")
        for x in [1.448, 2.352]:
            B((x, -1.21, 1.272), (x, -1.21, 2.473), 0.068, 0.103, "beam", "")
        for x in [0.996, 1.90, 2.804]:
            panel(x - 0.468, x + 0.468, -1.174, 1.235, 2.46, "glass")
        B((0.51, -1.258, 1.31), (3.29, -1.258, 1.31), 0.196, 0.083, "beam", "")
        B((0.302, -1.538, 1.221), (3.498, -1.538, 1.221), 0.586, 0.135, "sill")
        L(1.90, -1.55, 1.286, 3.22, 0.58, 0.038, "sill", "d", top="frosted")
        for x in (0.67, 1.90, 3.13):
            B((x, -1.348, 0.759), (x, -1.348, 1.196), 0.11, 0.127, "gold", "a")
            B((x, -1.323, 0.793), (x, -1.693, 1.173), 0.093, 0.094, "gold", "")
            B((x, -1.768, 1.117), (x, -1.27, 1.117), 0.11, 0.086, "beam", "a")
        L(1.9, -1.312, 1.881, 2.754, 0.11, 0.70, "rail", "bt", front="shutter")
        B((0.537, -1.38, 1.88), (3.263, -1.38, 1.88), 0.075, 0.068, "zinc", "")
        for j in range(5):
            z = 1.935 + j * 0.128
            B((0.534, -1.37, z), (3.266, -1.37, z), 0.042, 0.027, "zinc", "")
        for x in [0.43, 3.37]:
            B((x, -1.385, 1.731), (x, -2.183, 2.477), 0.039, 0.049, "iron", "")
        B((0.294, -1.851, 2.571), (3.506, -1.851, 2.571), 0.05, 0.061, "iron")
        # Sloping standing-seam steel sheet and turned-down drip.
        self.face(
            [
                (0.307, -2.353, 2.456),
                (3.493, -2.353, 2.456),
                (3.493, -1.235, 2.726),
                (0.307, -1.235, 2.726),
            ],
            "zinc",
        )
        self.face(
            [
                (0.307, -1.235, 2.694),
                (3.493, -1.235, 2.694),
                (3.493, -2.353, 2.424),
                (0.307, -2.353, 2.424),
            ],
            "rail",
        )
        B((0.271, -2.353, 2.447), (3.529, -2.353, 2.447), 0.068, 0.065, "zinc")
        for x in np.linspace(0.312, 3.488, 6):
            B((x, -2.361, 2.463), (x, -1.264, 2.731), 0.027, 0.04, "zinc", "a2")

    def roof(self):
        self.group = "Trimmers and exposed rafter tails"
        B = self.beam
        for y in (-1.197, 1.738):
            B((-1.866, y, 2.868), (4.238, y, 2.868), 0.244, 0.222, "chestnut")
        for x in [-1.76, -0.33, 4.133]:
            B((x, -1.297, 2.872), (x, 1.852, 2.872), 0.213, 0.24, "chestnut")
        self.block(1.18, 0, 3.103, 7.08, 4.682, 0.174, "chestnut", "t")
        for s in (-1, 1):
            B((-2.419, s * 2.305, 3.182), (4.77971, s * 2.305, 3.182), 0.16, 0.178, "gold")
            x = 1.18 + 3.515 * s
            B((x, -2.235, 3.182), (x, 2.235, 3.182), 0.159, 0.178, "gold", "")
            for u in np.linspace(-1.926, 4.286, 7):
                B(
                    (u, s * (1.165 if s < 0 else 1.68), 3.023),
                    (u, s * 2.261, 3.023),
                    0.164,
                    0.166,
                    "gold",
                    "b3",
                )
            for u in np.linspace(-1.848, 1.86, 5):
                B(
                    (1.18 + s * (2.932 if s > 0 else 2.9), u, 3.007),
                    (1.18 + s * 3.49, u, 3.007),
                    0.156,
                    0.198,
                    "beam",
                    "b3",
                )
        self.group = "Staggered slate and metal hips"
        for side in range(4):
            self.side = side
            self.origin = (1.179855, 0)

            def row(i, lip=0):
                t = i / 9
                width = 2.40008 * (1 - t) + (0.0 if side % 2 else 1.199775)
                y = -((1.199775 if side % 2 else 0.0) + 2.40008 * (1 - t))
                z = 3.322 + 1.421 * t + lip
                return (
                    [(-width, y, z), (width, y, z)],
                    [(0.5 - width / 7.2, t), (0.5 + width / 7.2, t)],
                )

            for i in range(9):
                b, u = row(i, -0.057)
                a, c = row(i)
                e, v = row(i + 1, -0.057)
                self.face(b + a[::-1], "rail")
                if side % 2 and i == 8:
                    self.face(a + [e[0]], "slate", c + [v[0]])
                else:
                    self.face(a + e[::-1], "slate", c + v[::-1])
            self.side = 0
            self.origin = (0, 0)
        for s in [-1, 1]:
            for q in [-1, 1]:
                B(
                    (1.179855 + 3.526 * s, 2.327 * q, 3.322),
                    (1.179855 + 1.205 * s, 0, 4.751),
                    0.136,
                    0.076,
                    "coping",
                    "a",
                )
        B((-0.131, 0, 4.74), (2.491, 0, 4.74), 0.211, 0.164, "gold")
        B((-0.155, 0, 4.821), (2.515, 0, 4.821), 0.22, 0.042, "frosted")

    def staff(self):
        self.group = "Scree ballast and carved finial"
        d = self.level
        x, y = -3.44, -1.14
        r = Random(258)
        n = [5, 6, 8][d]
        for j, (cx, cy, cz, w, h) in enumerate(
            [
                (-0.378, -0.117, 0, 0.294, 0.334),
                (-0.285, 0.267, 0, 0.32, 0.367),
                (0.21, 0.285, 0, 0.334, 0.397),
                (0.355, -0.136, 0, 0.325, 0.326),
                (-0.01, -0.302, 0, 0.296, 0.297),
                (-0.215, -0.012, 0.259, 0.306, 0.327),
                (0.104, -0.129, 0.246, 0.285, 0.331),
                (0.147, 0.16, 0.277, 0.281, 0.348),
            ]
        ):
            a = tau * r.random()
            ring = []
            for i in range(n):
                angle = a + tau * i / n
                u, v = cos(angle) * r.uniform(0.88, 1.15), sin(angle) * r.uniform(0.88, 1.16)
                ring.append(
                    [
                        (x + cx + w * (u * k + t), y + cy + w * (v * k + t * 0.4), cz + h * height)
                        for k, t, height in [
                            (0.926, 0, -0.02),
                            (1.072, 0.031, r.uniform(0.29, 0.60)),
                            (0.637, 0.094, r.uniform(0.78, 1.06)),
                        ]
                    ]
                )
            tip = (x + cx + 0.018, y + cy, cz + h * 1.134)
            for i in range(n):
                for k in (0, 1):
                    a, b = ring[i - 1], ring[i]
                    self.face([a[k], b[k], b[k + 1], a[k + 1]], "rock" if k == 0 else "coping")
                self.face([ring[i - 1][2], ring[i][2], tip], "snow" if j > 4 else "rock")
        n = [8, 10, 12][d]

        def tube(a, b, ra, rb, m):
            first, second = [
                [(x + w * cos(tau * i / n), y + w * sin(tau * i / n), z) for i in range(n)]
                for z, w in [(a, ra), (b, rb)]
            ]
            for i in range(n):
                if rb == 0:
                    self.face([first[i - 1], first[i], second[i]], m)
                else:
                    uv = [
                        (0, (i - 1) % n / n),
                        (0, ((i - 1) % n + 1) / n),
                        (1, ((i - 1) % n + 1) / n),
                        (1, (i - 1) % n / n),
                    ]
                    self.face([first[i - 1], first[i], second[i], second[i - 1]], m, uv)
            return first, second

        tube(0.185, 7.202, 0.101, 0.083, "staff")
        a, b = tube(7.172, 7.231, 0.134, 0.134, "beam")
        self.face(a[::-1], "beam")
        self.face(b, "gold")
        tube(7.224, 7.317, 0.039, 0.152, "beam")
        tube(7.317, 7.44659, 0.152, 0, "gold")
        self.group = "Bolted split collars"
        B = self.beam
        B((x - 0.141, y, 6.16), (x - 0.141, y, 7.059), 0.069, 0.084, "iron")
        for z in [6.264, 6.969]:
            a, b = tube(z - 0.039, z + 0.039, 0.108, 0.108, "iron")
            self.face(a[::-1], "iron")
            self.face(b, "iron")
            B((x - 0.19, y, z), (x - 0.059, y, z), 0.167, 0.073, "rail")
            for u in (x - 0.149, x + 0.008):
                B((u, y - 0.119, z), (u, y + 0.119, z), 0.04, 0.04, "zinc")
        self.group = "Stitched forked pennant"
        n = [8, 11, 17][d]
        steps = [2, 4, 6][d]

        def position(i, j, sign):
            u = i / n
            v = j / steps
            cut = max(0, 1 - abs(2 * v - 1)) * u**1.2
            flutter = (0.036 * sin(u * 10.4 - 2.5 * v) + 0.018 * sin(6.5 * u + v)) * u
            cross = 0.026 * sin(v * 8 - u * 12) * u + 0.021 * sin(v * 5)
            return (
                -3.571 - 1.20871 * u + 0.198 * cut,
                y + 0.198 * u * sin(5.3 * u + 0.12) - 0.04 * u + cross + 0.004 * sign,
                6.609 - 0.093 * u + 0.017 * sin(6.24 * u) + (0.826 - 0.492 * u) * (v - 0.5) + flutter,
            )

        for j in range(steps):
            for i in range(n):
                for s in (-1, 1):
                    ij = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                    p = [position(k, l, s) for k, l in ij]
                    self.face(p, "signal", [(k / n, l / steps) for k, l in ij], (0, s, 0))
        if d:
            for j in (0, steps):
                for i in range(n):
                    self.face(
                        [position(k, j, s) for k, s in [(i, 1), (i + 1, 1), (i + 1, -1), (i, -1)]],
                        "iron",
                        normal=(0, 0, 1 if j else -1),
                    )

    def accents(self):
        d = self.level
        if not d:
            return
        self.group = "Lapped stone and timber ends"
        r = Random(135)
        for side, (u, v, length) in enumerate(
            [(1.9, -1.351, 4.712), (4.275, 0.27, 3.231), (1.9, 1.89, 4.712), (-0.475, 0.27, 3.221)]
        ):
            self.origin = (u, v)
            self.side = side
            for i in range(2):
                k = 8 if side % 2 == 0 else 6
                for j in range(k):
                    w = length / k
                    x = (j + 0.5 - k * 0.5) * w
                    if side == 1 and abs(x) < 0.71:
                        continue
                    if side == 1 and abs(x) < 1.0:
                        x += 0.083 * np.sign(x)
                    if d == 1 and (i + j + side) % 3:
                        continue
                    if d == 2 and (i + j + side) % 4 == 0:
                        continue
                    # Small setts sit proud of the bonded stonework.
                    w *= r.uniform(0.68, 0.927)
                    h = r.uniform(0.134, 0.178)
                    z = 0.035 + i * 0.209
                    depth = r.uniform(0.046, 0.09)
                    outline = [
                        (-0.5, 0.19),
                        (-0.34, 0.01),
                        (0.37, 0.012),
                        (0.5, 0.27),
                        (0.465, 0.82),
                        (0.332, 0.985),
                        (-0.37, 0.96),
                        (-0.507, 0.69),
                    ]
                    p = [(x + q * w, -depth * r.uniform(0.66, 0.94), z + t * h) for q, t in outline]
                    point = (x, -depth * 1.17, z + 0.426 * h)
                    for l in range(8):
                        self.face([p[l - 1], p[l], point], "rock", normal=(0, -1, 0))
                    if d:
                        for l in range(8):
                            a, b = p[l - 1], p[l]
                            self.face(
                                [b, a, (a[0], 0.009, a[2]), (b[0], 0.009, b[2])],
                                "rock" if l not in [5, 6] else "coping",
                            )
        self.side = 0
        self.origin = (0, 0)
        for y in [-1.188, 1.728]:
            for z in [0.57, 2.286, 2.801]:
                self.beam((-1.896, y, z), (-1.615, y, z), 0.046, 0.046, "iron")
                self.beam((-1.76, y - 0.133, z), (-1.76, y + 0.133, z), 0.044, 0.045, "iron")
        for i in range(6):
            x = 0.53 + i * 0.551
            self.beam((x, -1.396, 1.88), (x, -1.439, 1.88), 0.031, 0.027, "iron", "b")
        for i in range(4):
            z = 0.75 + i * 0.432
            self.beam((-0.29, -1.325, z), (-0.29, -1.35, z), 0.04, 0.04, "iron", "b")
        for x in [0.414, 3.386]:
            for z in [1.544, 1.75, 2.046]:
                self.beam((x, -1.369, z), (x, -1.429, z), 0.039, 0.046, "iron", "b")

    def generate(self, charts):
        self.kiosk()
        self.roof()
        self.staff()
        self.accents()
        counts = {k: sum(len(p) - 2 for p, s, uv in v) for k, v in self.walls.items()}
        print(self.key, sum(counts.values()), counts, flush=True)
        assert sum(counts.values()) <= self.spec["cap"]
        (T / (self.key + ".json")).write_text(json.dumps([self.spec, charts, self.walls]))


if __name__ == "__main__":
    T.mkdir(exist_ok=True, parents=True)
    charts = paint.generate(T)
    for key in sys.argv[1:] or KEYS:
        Ranger(key).generate(charts)
