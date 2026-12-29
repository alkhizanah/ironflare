"""034 · Alpine skis in metres."""

from pathlib import Path
from collections import defaultdict
from math import sin, cos, tau, pi
from random import Random
import json, os, sys
import numpy as np
import paint

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
T = Path(os.environ["TMPDIR"]) / "skis_asset"
BASE = json.loads((ROOT / "spec.json").read_text())["034"]
KEYS = ["034", "034-medium", "034-high"]
V = np.asarray
QUAD = [(0, 0), (1, 0), (1, 1), (0, 1)]
UP = (0, 0, 1)


class Skis:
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

    # All transverse section rings are made in local ski coordinates.
    def blade(self, i, s):
        n = self.level
        number = i * 2 + int(s > 0)
        x = self.bases[i] + s * 0.055
        tilt = self.tilts[i]
        height = [1.674, 1.664, 1.6792][i]
        self.group = "Bent ash pair " + str(i + 1)
        camber = [0.019, 0.015, 0.022][i]
        shovel = [0.0515, 0.0523, 0.05][i]
        waist = [0.039, 0.036, 0.0378][i]
        tail = [0.046, 0.045, 0.044][i]
        # Packed tail, running length, blade shoulder, then the elliptical spoon.
        profile = [
            (0.014, tail, camber, 0.022),
            (0.725, waist, camber - 0.009, 0.025),
            (1.348, shovel * 0.949, camber, 0.019),
        ]
        if n:
            profile.insert(1, (0.403, waist * 0.953 + tail * 0.078, camber - 0.005, 0.023))
        if n == 2:
            profile.insert(-1, (1.132, waist * 0.41 + shovel * 0.636, camber - 0.005, 0.022))
        steps = [5, 7, 9][n]
        for j in range(1, steps + 1):
            t = j / steps
            z = 1.348 + (height - 1.348) * (1 - (1 - t) ** 1.79)
            bend = (1 - cos(t * pi * 0.5)) ** 1.11
            q = max(0, (t - 0.34) / 0.66)
            width = shovel * (cos(q**1.35 * 1.494) * 0.91 + 0.09)
            profile.append((z, width, camber - [0.132, 0.148, 0.152][i] * bend, 0.018 - 0.005 * t))
        prev = None
        last = 0.0
        for j, (z, width, y, t) in enumerate(profile):
            z1, _, y1, _ = profile[min(len(profile) - 1, j + 1)]
            z0, _, y0, _ = profile[max(0, j - 1)]
            angle = np.arctan2(-(y1 - y0), z1 - z0)
            dy = t * cos(angle) * 0.5
            dz = t * sin(angle) * 0.5
            # Set the running face above the inner surface as the nose rolls forward.
            ring = [
                (x + z * tilt + u * width, y + dy * v, z + dz * (v - 1))
                for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]
            if prev:
                for k in range(4):
                    l = (k + 1) % 4
                    p = [prev[k], prev[l], ring[l], ring[k]]
                    m = "ash" + str(number) if k == 0 else "ash" + str(i + 6) if k == 2 else "edge"
                    uv = [(a, b) for a, b in [(last, 0), (last, 1), (z / height, 1), (z / height, 0)]]
                    self.face(p, m, uv)
            prev = ring
            last = z / height
        self.face(prev, "edge")
        self.bind(i, s, x)

    def bind(self, i, s, x):
        self.group = "Hardware and saddle leather"
        d = self.level
        tilt = self.tilts[i]
        y = [0.019, 0.015, 0.022][i] - 0.009 - 0.0125

        def xyz(u, v, z):
            return (x + z * tilt + u, y - v, z)

        def plate(z, w, h, t, m):
            p = [xyz(k * w, t, z + l * h) for k, l in [(-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 1)]]
            q = [(u, y + 0.005, b) for u, v, b in p]
            self.face(p, m)
            for j in range(4):
                if not d and j == 1 and m == "toe":
                    continue
                self.face(
                    [q[j - 1], q[j], p[j], p[j - 1]],
                    "metal",
                    normal=[(-1, 0, 0), (0, 0, -1), (1, 0, 0), (0, 0, 1)][j],
                )

        plate(0.501, 0.062, 0.063, 0.021, "heel")
        plate(0.75, 0.047, 0.157, 0.018, "toe")
        count = [4, 6, 8][d]
        prev = None
        for j in range(count + 1):
            u = pi * j / count
            side = -cos(u)
            v = 0.003 + 0.078 * sin(u) ** 0.76
            z = 0.761 + 0.021 * sin(u)
            a = xyz(side * 0.045, v, z - 0.024)
            b = xyz(side * 0.045, v, z + 0.024)
            c = xyz(side * 0.036, v * 0.887, z + 0.022)
            e = xyz(side * 0.036, v * 0.887, z - 0.022)
            if j:
                a0, b0, c0, e0 = prev
                self.face(
                    [a0, a, b, b0],
                    "hide",
                    [((j - 1) / count, 0), (j / count, 0), (j / count, 1), ((j - 1) / count, 1)],
                )
                if not d:
                    self.face([b0, b, c, c0], "metal", normal=(0, 0, 1))
                if d:
                    self.face([b0, b, c, c0], "metal", normal=(0, 0, 1))
                    self.face([e, e0, c0, c], "grip")
                if d == 2:
                    self.face([a0, e0, e, a], "metal", normal=(0, 0, -1))
            prev = a, b, c, e
        if d:
            # Aged steel toe plate has a domed shoulder above the strap.
            outline = [
                (-0.0235, 0.88),
                (0.0235, 0.88),
                (0.022, 0.904),
                (0.013, 0.918),
                (-0.013, 0.918),
                (-0.022, 0.904),
            ]
            self.face([xyz(u, 0.0195, z) for u, z in outline], "metal")
        if d == 2:
            for u in [-0.015, 0.015]:
                pts = [
                    xyz(u + 0.006 * cos(k * tau / 5), 0.022, 0.533 + 0.006 * sin(k * tau / 5))
                    for k in range(5)
                ]
                self.face(pts, "chrome")

    def pole(self, i, s):
        x = self.bases[i] + s * 0.17
        n = self.level
        tip = [(-0.71969, -0.299), (-0.145, 0.242), (0.345, 0.72399)][i][int(s > 0)]
        self.group = "Forged poles and bindings"

        def pos(z):
            return x + (tip - x) * (z - 0.02) / 1.11, -0.081 + 0.044 * (z - 0.02) / 1.11

        def sleeve(z0, z1, r0, r1, N, m):
            ring = []
            for j in range(N):
                t = tau * j / N + 0.276
                ring.append(
                    [
                        (pos(z)[0] + r * cos(t), pos(z)[1] + r * sin(t), z)
                        for z, r in [(z0, r0), (z1, r1)]
                    ]
                )
            for j in range(N):
                a, b = ring[j - 1], ring[j]
                self.face([a[0], b[0], b[1], a[1]], m, [(0, 0), (0, 1), (1, 1), (1, 0)])
            if m == "grip":
                self.face([v[1] for v in ring], "metal")

        sleeve(0.0, 1.009, 0.0077, 0.0095, [4, 5, 6][n], "shaft")
        sleeve(0.978, 1.135, 0.0174, 0.0204, [5, 6, 6][n], "grip")
        # A narrow loop returns to the grip, with an open gap even in silhouette.
        t = tip
        points = [
            (0.007, 1.119),
            (0.028, 1.035),
            (0.04, 0.953),
            (0.026, 0.934),
            (0.012, 0.948),
            (0.008, 1.044),
        ]
        last = None
        for j, (w, z) in enumerate(points):
            p = [(t + s * (w + offset), -0.04 + 0.003 * sin(32 * z), z) for offset in [-0.004, 0.004]]
            if j:
                self.face(last + p[::-1], "grip", normal=(0, -1, 0))
            last = p
        self.group = "Snow baskets"
        x0, y0 = pos(0.129)
        nseg = [7, 7, 10][n]

        def f(u, r, z):
            return (x0 + cos(u) * r, y0 + sin(u) * r, 0.132 + z + 0.009 * sin(u))

        for j in range(nseg):
            a, b = tau * j / nseg, tau * (j + 1) / nseg
            self.face(
                [f(a, 0.049, -0.005), f(b, 0.049, -0.005), f(b, 0.049, 0.005), f(a, 0.049, 0.005)],
                "metal",
            )
            if n:
                self.face(
                    [f(a, 0.049, 0.005), f(b, 0.049, 0.005), f(b, 0.039, 0.005), f(a, 0.039, 0.005)],
                    "grip",
                )
        for u in [pi * 0.25, pi * 0.75]:
            self.face(
                [
                    f(u - 0.105, 0.05, 0.001),
                    f(u + 0.105, 0.05, 0.001),
                    f(u + pi - 0.105, 0.05, 0.001),
                    f(u + pi + 0.105, 0.05, 0.001),
                ],
                "metal",
            )

    def mound(self, i):
        self.group = "Powder and compressed snow"
        x = self.bases[i]
        y = -0.01003
        n = [8, 12, 16][self.level]
        r = Random(61 + i)
        rows = []
        for j in range(n):
            t = j * tau / n
            u = 0.234 * cos(t) * r.uniform(0.91, 1.021)
            v = 0.15865 * sin(t) * (1.0 if j in (n // 4, 3 * n // 4) else r.uniform(0.8, 0.974))
            dx = r.uniform(0.54, 0.795)
            rows.append([(x + u, y + v, 0.0), (x + dx * u, y + dx * v, r.uniform(0.037, 0.069))])
        top = (x + 0.025, y - 0.008, 0.081)
        for j in range(n):
            a, b = rows[j - 1], rows[j]
            self.face([a[0], b[0], b[1], a[1]], "snow")
            self.face([a[1], b[1], top], "snow")

    def generate(self, charts):
        self.bases = [-0.48, 0.02, 0.5]
        self.tilts = [-0.052408, 0.08749, 0.03492]
        for i in range(3):
            self.mound(i)
            for s in (-1, 1):
                self.blade(i, s)
                self.pole(i, s)
        counts = {k: sum(len(p) - 2 for p, s, uv in v) for k, v in self.walls.items()}
        print(self.key, sum(counts.values()), counts, flush=True)
        assert sum(counts.values()) <= self.spec["cap"]
        (T / (self.key + ".json")).write_text(json.dumps([self.spec, charts, self.walls]))


if __name__ == "__main__":
    T.mkdir(exist_ok=True, parents=True)
    charts = paint.generate(T)
    for key in sys.argv[1:] or KEYS:
        Skis(key).generate(charts)
