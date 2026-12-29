"""026 · A-frame larch table with five slats, two integral seats and brushed snow."""

from collections import defaultdict
from pathlib import Path
from random import Random
from math import sin, cos, tau
import json, os, sys
import numpy as np
import paint

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
T = Path(os.environ["TMPDIR"]) / "picnic_asset"
KEYS = ["026", "026-medium", "026-high"]
BASE = json.loads((ROOT / "spec.json").read_text())["026"]
QUAD = [(0, 0), (1, 0), (1, 1), (0, 1)]


def outline(w, h, r):
    l, m = w * 0.5, h * 0.5
    if not r:
        return [(-l, -m), (l, -m), (l, m), (-l, m)]
    return [
        (-l + r, -m),
        (l - r, -m),
        (l, -m + r),
        (l, m - r),
        (l - r, m),
        (-l + r, m),
        (-l, m - r),
        (-l, -m + r),
    ]


class Picnic:
    def __init__(self, key):
        self.key = key
        self.d = KEYS.index(key)
        self.spec = dict(BASE, cap=int(BASE["cap"] * (1 + self.d * 0.5)))
        self.group = "Slats"
        self.groups = defaultdict(list)

    def face(self, p, s, uv=None, normal=None):
        if uv is None:
            n = len(p)
            uv = (
                QUAD
                if n == 4
                else [
                    (0.5 + 0.493 * cos(tau * j / n), 0.5 + 0.493 * sin(tau * j / n)) for j in range(n)
                ]
            )
        if normal is not None:
            a, b, c = map(np.asarray, p[:3])
            if np.dot(np.cross(b - a, c - a), normal) < 0:
                p = p[::-1]
                uv = uv[::-1]
        self.groups[self.group].append(([tuple(map(float, q)) for q in p], s, uv))

    def planks(self):
        for i, (y, w, z) in enumerate(paint.boards):
            self.group = "Five tabletop planks" if i < 5 else "Two-board benches"
            rings = [(-1.08, 0), (1.08, 0)]
            if self.d == 2 or self.d and i in (0, 4, 5, 8):
                rings = [(-1.08, 0.004), (-1.075, 0), (1.075, 0), (1.08, 0.004)]
            prev = None
            for x, taper in rings:
                here = [
                    (x, y + v, z - 0.04 + h)
                    for v, h in outline(w - 2 * taper, 0.08 - 2 * taper, 0.0075)
                ]
                if prev:
                    for j in range(8):
                        k = (j + 1) % 8
                        poly = [prev[j], prev[k], here[k], here[j]]
                        if j in (3, 4, 5):
                            name = "surface" + str(i)
                            uv = [(0.5 + a / 2.16, 0.5 + (b - y) / w) for a, b, c in poly]
                        else:
                            name = "edge" + str((i + (j // 3) * 3) % 4)
                            if j in (2, 6):
                                uv = [(0.5 + a / 2.16, 1 + (c - z) / 0.08) for a, b, c in poly]
                            else:
                                uv = [
                                    (0.5 + q[0] / 2.16, v)
                                    for q, v in zip(poly, (0.25, 0.78, 0.78, 0.25))
                                ]
                        self.face(poly, name, uv)
                prev = here
                if abs(x) == 1.08:
                    self.face(
                        here,
                        "cut" + str(i),
                        [(0.5 + (v - y) / w, 1 + (h - z) / 0.08) for _, v, h in here],
                        (x, 0, 0),
                    )

    def rail(self, x, y, z, depth, h, m):
        section = outline(depth, h, 0.008 if self.d == 2 or self.d and m == "stringer" else 0)
        a, b = [[(x - i, v, z + j) for i, j in section] for v in (-y, y)]
        n = len(a)
        for j in range(n):
            k = (j + 1) % n
            material = "ledge" if j == n // 2 and m == "stringer" else m
            self.face([a[j], a[k], b[k], b[j]], material, [(0, 0), (0, 1), (1, 1), (1, 0)])
        uv = [(0.5 + i / depth, 0.5 + j / h) for i, j in section]
        self.face(a[::-1], "cut3", uv[::-1])
        self.face(b, "cut7", uv)

    def foot(self, x, s):
        # Notched seat rails and cleats are let into the trestle members.
        sy = lambda z: s * (0.58 - 0.34 * z / 0.77)
        shape = outline(0.10, 0.137, 0.007 if self.d else 0)
        a, b = [[(x + u, sy(z) + v, z) for u, v in shape] for z in (-0.01622, 0.76)]
        for i in range(len(a)):
            j = (i + 1) % len(a)
            self.face([a[i], a[j], b[j], b[i]], "leg", [(0, 0), (0, 1), (1, 1), (1, 0)])
        self.face(a[::-1], "cut2")
        self.pin(x + np.sign(x) * 0.05, sy(0.373), 0.373, np.sign(x), 0.0205)
        self.pin(x + np.sign(x) * 0.06, sy(0.719), 0.719, np.sign(x), 0.0189)

    def pin(self, x, y, z, s, r):
        n = [5, 6, 8][self.d]

        def ring(t, k):
            return [
                (x + s * t, y + k * r * cos(s * tau * i / n), z + k * r * sin(s * tau * i / n))
                for i in range(n)
            ]

        a = ring(-0.001, 1)
        b = ring(0.003, 0.942)
        for j in range(n):
            self.face([a[j - 1], a[j], b[j], b[j - 1]], "metal")
        self.face(b, "washer")
        if self.d == 2:
            tip = (x + s * 0.009, y, z)
            c = ring(0.00295, 0.645)
            for j in range(n):
                self.face(
                    [c[j - 1], c[j], tip],
                    "washer",
                    [(0.5 + 0.3 * cos(tau * i / n), 0.5 + 0.3 * sin(tau * i / n)) for i in (j - 1, j)]
                    + [(0.5, 0.5)],
                )

    def framework(self):
        for s in (-1, 1):
            x = 0.78 * s
            self.group = "Splayed trestles and carriage bolts"
            for t in [-1, 1]:
                self.foot(x, t)
            self.group = "Transverse bearing rails"
            self.rail(x, 0.88, 0.374, 0.09, 0.102, "stringer")
            self.rail(x, 0.40, 0.724, 0.12, 0.086, "cleat")
            self.group = "Under-table knee braces"
            # A plumb mitre meets its opposite beneath the centre plank.
            a, b = [
                [
                    (u, v, h + z)
                    for v, h in [(-0.04, -0.044), (0.04, -0.044), (0.04, 0.044), (-0.04, 0.044)]
                ]
                for u, z in ((x * 0.993, 0.375), (0, 0.72))
            ]
            for j in range(4):
                poly = [a[j - 1], a[j], b[j], b[j - 1]]
                self.face(
                    poly,
                    "brace",
                    [(0, 0), (0, 1), (1, 1), (1, 0)],
                    [(0, -1, 0), (-s * 0.44, 0, -1), (0, 1, 0), (s * 0.44, 0, 1)][j],
                )

    def drift(self, i, j, pile):
        y, w, z = paint.boards[i]
        l, r, t, width, h = pile
        self.group = "Powder on boards"
        rng = Random(60 + i * 29 + j * 128)
        n = [7, 10, 12][self.d] if not j else [6, 8, 9][self.d]
        if not self.d and j == 0 and i in (0, 1):
            n -= 1
        c = (l + r) * 0.5
        dx = (r - l) * 0.5
        outer, inner = [], []
        for k in range(n):
            a = tau * k / n
            span = rng.uniform(0.80, 1.093)
            u, v = cos(a) * span, sin(a) * rng.uniform(0.91, 1.08)

            def point(f, g, height):
                q = max(0.039, min(0.961, t + g * width))
                return (c + dx * f, y + w * (q - 0.5), z + height)

            outer.append(point(u, v, -0.0026))
            inner.append(
                point(
                    u * rng.uniform(0.44, 0.759),
                    v * rng.uniform(0.45, 0.711),
                    h * rng.uniform(0.55, 0.967),
                )
            )
        crest = point(rng.uniform(-0.146, 0.145), rng.uniform(-0.219, 0.11), h)

        def snow_face(p):
            uv = [(0.5 + u / 2.16, 0.5 + (v - y) / w) for u, v, h in p]
            self.face(p, "surface" + str(i), uv, (0, 0, 1))

        for k in range(n):
            snow_face([outer[k - 1], outer[k], inner[k], inner[k - 1]])
            snow_face([inner[k - 1], inner[k], crest])

    def scatter(self):
        self.group = "Powder around the supports"
        r = Random(239)

        def wedge(x, y, z, w, d, h, n):
            row = []
            for j in range(n):
                a = tau * j / n
                row.append(
                    (
                        x + w * cos(a) * r.uniform(0.77, 1.08),
                        y + d * sin(a) * r.uniform(0.73, 1.03),
                        z - 0.003,
                    )
                )
            p = (x + w * 0.117, y - d * 0.04, z + h)
            for j in range(n):
                self.face([row[j - 1], row[j], p], "powder", [(0.12, 0.16), (0.98, 0.19), (0.52, 0.89)])

        for s in [-1, 1]:
            for t in [-1, 1]:
                wedge(
                    s * 0.803,
                    t * 0.638,
                    -0.004,
                    0.082,
                    0.063,
                    0.039 + r.uniform(-0.008, 0.011),
                    [7, 9, 12][self.d],
                )
                wedge(s * 0.78, t * 0.486, 0.425, 0.039, 0.077, 0.018, [5, 7, 9][self.d])
        if self.d:
            for i in [0, 3, 5, 6, 8]:
                y, w, z = paint.boards[i]
                b = paint.piles[i][0]
                x = b[1] + r.uniform(0.001, 0.083)
                wedge(x, y + r.uniform(-0.039, 0.036), z, 0.035, 0.022, r.uniform(0.008, 0.016), 6)

    def generate(self, charts):
        self.planks()
        self.framework()
        for i, rows in enumerate(paint.piles):
            for j, pile in enumerate(rows):
                self.drift(i, j, pile)
        self.scatter()
        count = {g: sum(len(p) - 2 for p, _, _ in parts) for g, parts in self.groups.items()}
        print(self.key, sum(count.values()), count, flush=True)
        assert sum(count.values()) <= self.spec["cap"]
        (T / (self.key + ".json")).write_text(json.dumps([self.spec, charts, self.groups]))


if __name__ == "__main__":
    T.mkdir(exist_ok=True, parents=True)
    charts = paint.generate(T)
    for key in sys.argv[1:] or KEYS:
        Picnic(key).generate(charts)
