"""038 · Alpine toboggan in metres."""

from pathlib import Path
from collections import defaultdict
from math import sin, cos, tau, hypot
from random import Random
import json, os, sys
import numpy as np
import paint

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
T = Path(os.environ["TMPDIR"]) / "toboggan_asset"
BASE = json.loads((ROOT / "spec.json").read_text())["038"]
KEYS = ["038", "038-medium", "038-high"]
V = np.asarray
QUAD = [(0, 0), (1, 0), (1, 1), (0, 1)]
UP = (0, 0, 1)


class Toboggan:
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

    def timber(
        self, origin, u, v, w, length, width, height, m, caps, rounding=0, upper=None, side=None
    ):
        # Caps can be omitted at a buried shoulder, e.g. a stanchion.
        u, v, w = map(V, [u, v, w])
        a, b = width * 0.5, height * 0.5
        r = 0.0038
        ring = [(-a, -b), (a, -b), (a, b), (-a, b)]
        if rounding == 1:
            ring = [(-a, -b), (a, -b), (a, b - r), (a - r, b), (-a + r, b), (-a, b - r)]
        if rounding == 2:
            ring = [
                (-a + r, -b),
                (a - r, -b),
                (a, -b + r),
                (a, b - r),
                (a - r, b),
                (-a + r, b),
                (-a, b - r),
                (-a, -b + r),
            ]
        near, far = [
            [V(origin) + u * t + v * y + w * z for y, z in ring] for t in [-length / 2, length / 2]
        ]
        for k, (y, z) in enumerate(ring):
            if upper == "batten" and k == 0:
                continue
            i = (k + 1) % len(ring)
            y2, z2 = ring[i]
            p = [near[k], near[i], far[i], far[k]]
            if z > 0 and z2 > 0 and upper:
                name = upper
                uv = [
                    (0, 0.5 + y / width),
                    (0, 0.5 + y2 / width),
                    (1, 0.5 + y2 / width),
                    (1, 0.5 + y / width),
                ]
            elif y == y2 and side:
                name = side
                uv = [
                    (0, 0.5 + z / height),
                    (0, 0.5 + z2 / height),
                    (1, 0.5 + z2 / height),
                    (1, 0.5 + z / height),
                ]
            else:
                name = m
                uv = [(0, 0), (0, 1), (1, 1), (1, 0)]
            self.face(p, name, uv)
        if caps:
            uv = [(0.5 + y / width, 0.5 + z / height) for y, z in ring]
            self.face(near[::-1], caps, uv[::-1])
            self.face(far, caps, uv)

    def deck(self):
        d = self.level
        longitudinal = [(0, 1, 0), (-1, 0, 0), (0, 0, 1)]
        self.group = "Amber seat slats"
        for i in range(5):
            self.timber(
                ((i - 2) * 0.074, 0.07, 0.185),
                *longitudinal,
                0.78,
                0.062,
                0.03,
                "edge",
                "end" + str(i),
                1 + int(d > 0),
                "seat" + str(i),
            )
        self.group = "Outer rails and uprights"
        for i, s in enumerate([-1, 1]):
            self.timber(
                (s * 0.204, 0.07, 0.181),
                *longitudinal,
                0.78,
                0.041,
                0.038,
                "edge",
                "end0",
                d,
                "lip" + str(i),
                "rail",
            )
            for y in (-0.25, 0.31):
                self.timber(
                    (s * 0.2, y, 0.10),
                    (0, 0, 1),
                    (1, 0, 0),
                    (0, 1, 0),
                    0.139,
                    0.041,
                    0.064,
                    "support",
                    None,
                    1 if d == 2 else 0,
                )
        self.group = "Cross battens"
        for y in (-0.25, 0.31):
            self.timber(
                (0, y, 0.206),
                (1, 0, 0),
                (0, 1, 0),
                (0, 0, 1),
                0.444,
                0.041,
                0.017,
                "edge",
                "end2",
                int(d > 0),
                "batten",
            )
        self.group = "Through bar"
        n = [6, 8, 10][d]
        bar = [
            [(u, -0.429 + 0.014 * cos(j * tau / n), 0.211 + 0.014 * sin(j * tau / n)) for j in range(n)]
            for u in (-0.204, 0.204)
        ]
        for j in range(n):
            self.face(
                [bar[0][j - 1], bar[0][j], bar[1][j], bar[1][j - 1]],
                "bar",
                [(0, 0), (0, 1), (1, 1), (1, 0)],
            )

    def runners(self):
        # Outer lip and inside face share every bend station.
        d = self.level
        curve = [(0.4787, 0.01769, 0), (-0.244, 0.01769, 0)]

        def arc(a, b, c, n):
            p = V(curve[-1][:2])
            a, b, c = map(V, (a, b, c))
            for j in range(1, n + 1):
                t = j / n
                s = 1 - t
                v = p * s**3 + 3 * a * s * s * t + 3 * b * s * t * t + c * t**3
                slope = s * s * (a - p) + 2 * s * t * (b - a) + t * t * (c - b)
                curve.append((*v, np.arctan2(slope[1], -slope[0])))

        arc((-0.362, 0.01769), (-0.443, 0.078), (-0.443, 0.169), [4, 6, 9][d])
        arc((-0.443, 0.22), (-0.418, 0.258), (-0.379, 0.258), [3, 5, 6][d])
        arc((-0.334, 0.258), (-0.328, 0.181), (-0.273, 0.181), [3, 4, 5][d])
        lengths = [0.0]
        for p, q in zip(curve, curve[1:]):
            lengths.append(lengths[-1] + hypot(p[0] - q[0], p[1] - q[1]))
        for sign in (-1, 1):
            self.group = "Bentwood runners"
            prev = None
            last = 0.0
            for k, (y, z, theta) in enumerate(curve):
                neck = np.clip((z - 0.105) / 0.076, 0.0, 1.0)
                reveal = np.clip((y + 0.439) / 0.093, 0, 1) * neck
                x = (0.2 + 0.004 * reveal) * sign
                w = 0.02501 - 0.0056 * neck + 0.00076 * reveal
                h = 0.01949 if y < -0.36 or z < 0.145 else 0.0178
                section = [(-w, -h), (w, -h), (w, h), (-w, h)]

                def corner(u, v):
                    return (x + u, y + v * sin(theta), z + v * cos(theta))

                row = [corner(u, v) for u, v in section]
                t = lengths[k] / lengths[-1]
                if prev is None:
                    self.face(row[::-1], "end0")
                else:
                    for i in range(4):
                        j = (i + 1) % 4
                        if i == 1:
                            b, c = 0, 1
                        elif i == 3:
                            b, c = 1, 0
                        else:
                            b, c = 0, 1
                        m = "steel" if not i and t < 0.70 else "crown" if i % 2 == 0 else "runner"
                        self.face(
                            [prev[i], prev[j], row[j], row[i]],
                            m,
                            [(last, b), (last, c), (t, c), (t, b)],
                        )
                prev = row
                last = t
            self.face(prev, "end3")

    def line(self):
        # Parallel transport in the plane normal to the bowed drawcord.
        self.group = "Spliced hemp pull"
        d = self.level
        segments = [10, 12, 16][d]
        n = [3, 4, 5][d]
        prev = None
        trail = []
        for j in range(segments + 1):
            a = (j / segments - 0.5) * 2.41
            t = sin(a) / sin(1.205)
            q = (1 - cos(a)) / (1 - cos(1.205))
            trail.append((1 - q) * (0.63 + 0.894 * t))
        reach = (0.50278 - 0.456 - 0.0065) / max(trail)
        for j in range(segments + 1):
            a = (j / segments - 0.5) * 2.41
            t = sin(a) / sin(1.205)
            q = (1 - cos(a)) / (1 - cos(1.205))
            p = V([0.179 * t, -0.456 - reach * trail[j], 0.063 + 0.146 * q])
            dt = cos(a) / sin(1.205)
            dq = sin(a) / (1 - cos(1.205))
            tangent = V(
                [0.179 * dt, reach * (dq * (0.63 + 0.894 * t) - 0.894 * dt * (1 - q)), 0.146 * dq]
            )
            tangent /= np.linalg.norm(tangent)
            u = V([0, -1, 0]) - tangent * np.dot(tangent, [0, -1, 0])
            u /= np.linalg.norm(u)
            v = np.cross(tangent, u)
            ring = [p + 0.0065 * (u * cos(tau * i / n) + v * sin(tau * i / n)) for i in range(n)]
            if prev:
                for k in range(n):
                    self.face(
                        [prev[k - 1], prev[k], ring[k], ring[k - 1]],
                        "hemp",
                        [
                            ((j - 1) / segments, 0),
                            ((j - 1) / segments, 1),
                            (j / segments, 1),
                            (j / segments, 0),
                        ],
                    )
            prev = ring
        self.group = "Hitches"
        for sign in [-1, 1]:
            # Six faces at Low, with rounded shoulders on the upper tiers.
            section = [
                (-0.0249, -0.454),
                (-0.018, -0.459),
                (0.018, -0.459),
                (0.0249, -0.454),
                (0.0249, -0.408),
                (-0.0249, -0.408),
            ]
            if d:
                section = [
                    (-0.0249, -0.448),
                    (-0.022, -0.456),
                    (-0.017, -0.46),
                    (0.019, -0.46),
                    (0.0249, -0.453),
                    (0.0249, -0.417),
                    (0.021, -0.407),
                    (-0.021, -0.407),
                    (-0.0249, -0.415),
                ]
            n = len(section)
            a, b = [
                [
                    (
                        sign * 0.2 + x,
                        y + u * 0.003,
                        0.206 + u * 0.0088 - 0.33 * (y + 0.434) + 0.09 * sign * x,
                    )
                    for x, y in section
                ]
                for u in [-1, 1]
            ]
            for j in range(n):
                self.face([a[j - 1], a[j], b[j], b[j - 1]], "tie")
            if d:
                # Short stopper knot protruding from the inside of the hitch.
                x = 0.18 * sign
                p = (x, -0.474, 0.211)
                ring = [
                    (x + 0.016 * cos(j * tau / 8), -0.451, 0.208 + 0.018 * sin(j * tau / 8))
                    for j in range(8)
                ]
                for j in range(8):
                    self.face([ring[j - 1], ring[j], p], "tie", normal=(0, -1, 0))
                if d == 2:
                    x = 0.192 * sign
                    p = (x, -0.466, 0.206)
                    ring = [
                        (x + 0.012 * cos(j * tau / 8), -0.457, 0.206 + 0.014 * sin(j * tau / 8))
                        for j in range(8)
                    ]
                    for j in range(8):
                        self.face([ring[j - 1], ring[j], p], "tie", normal=(0, -1, 0))

    def remaining_powder(self):
        # The individual tufts sit only over worn patches in the shared UVs.
        if not self.level:
            return
        self.group = "Settled crystals"
        spots = [
            (-0.206, 0.413, 0.015, 0.031, 0.006),
            (0.204, 0.149, 0.012, 0.025, 0.004),
            (-0.21, 0.278, 0.012, 0.024, 0.004),
            (0.205, -0.086, 0.01, 0.018, 0.005),
            (-0.15, 0.439, 0.018, 0.011, 0.004),
        ]
        r = Random(71)
        for x, y, w, h, t in spots[: 1 if self.level == 1 else 5]:
            peak = (x + w * 0.17, y - h * 0.21, 0.20 + t)
            rim = []
            for j in range(7):
                a = j * tau / 7
                rim.append(
                    (
                        x + w * cos(a) * r.uniform(0.7, 1.05),
                        y + h * sin(a) * r.uniform(0.7, 1.075),
                        0.1992,
                    )
                )
            for j in range(7):
                self.face([rim[j - 1], rim[j], peak], "ice")

    def generate(self, charts):
        self.deck()
        self.runners()
        self.line()
        self.remaining_powder()
        counts = {k: sum(len(p) - 2 for p, s, uv in v) for k, v in self.walls.items()}
        print(self.key, sum(counts.values()), counts, flush=True)
        assert sum(counts.values()) <= self.spec["cap"]
        (T / (self.key + ".json")).write_text(json.dumps([self.spec, charts, self.walls]))


if __name__ == "__main__":
    T.mkdir(exist_ok=True, parents=True)
    charts = paint.generate(T)
    for key in sys.argv[1:] or KEYS:
        Toboggan(key).generate(charts)
