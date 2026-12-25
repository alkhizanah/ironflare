import math

import numpy as np

from parts import spread, tone
from shape import Mesh

RUST = (112, 74, 56)
ZINC = (188, 191, 196)
YELLOW = (222, 172, 48)


def nail(m, x, y, z, r=0.007, rgb=(70, 66, 60)):
    with m.at(x, y, z):
        m.lathe([(r, 0), (r * 0.7, 0.0025), (0, 0.003)], rgb, 30, 6)


def plank(m, x, y, z, rgb, wear=0.05, bevel=0.007, code=22, drop=""):
    m.box(x, y, z, tone(rgb, m.rng.uniform(1 - wear * 2, 1 + wear * 2)), code, bevel, drop)


def pallet_base(m, w, d, boards, runners, rgb, top=0.15, code=22):
    for y in runners:
        for x in (-w / 2 + 0.07, 0, w / 2 - 0.07):
            plank(m, (x - 0.07, x + 0.07), (y - 0.06, y + 0.06), (0.022, 0.112), tone(rgb, 0.82), 0.06, 0.008, code)
        plank(m, (-w / 2, w / 2), (y - 0.06, y + 0.06), (0, 0.022), tone(rgb, 0.85), 0.05, 0.005, code)
        plank(m, (-w / 2, w / 2), (y - 0.055, y + 0.055), (0.112, 0.114), tone(rgb, 0.7), 0.05, 0, code)
    n = boards
    pitch = w / n
    for i in range(n):
        x = -w / 2 + (i + 0.5) * pitch
        half = pitch * 0.43
        dx = m.rng.uniform(-0.004, 0.004)
        plank(m, (x - half + dx, x + half + dx), (-d / 2 + m.rng.uniform(0, 0.006), d / 2 - m.rng.uniform(0, 0.006)), (0.114, top - m.rng.uniform(0, 0.003)), rgb, 0.08, 0.006, code)
        for y in runners:
            for s in (-0.5, 0.5):
                nail(m, x + s * half + dx, y + 0.02 * s, top - 0.002)


def strap(m, x0, x1, y0, y1, z0, z1, rgb, t=0.004):
    m.box((x0, x1), (y0 - t, y0), (z0, z1), rgb, 30, 0.0012, "+y")
    m.box((x0, x1), (y1, y1 + t), (z0, z1), rgb, 30, 0.0012, "-y")
    m.box((x0, x1), (y0 - t, y1 + t), (z1, z1 + t), rgb, 30, 0.0012, "-z")
    m.box((x0 - 0.006, x1 + 0.006), (y0 - t * 2.4, y0 - t), (z0 + 0.42, z0 + 0.47), tone(rgb, 1.4), 30, 0.002, "+y")


def pallet():
    m = Mesh(61)
    r = m.rng
    pallet_base(m, 1.2, 1.0, 7, (-0.43, 0, 0.43), (196, 150, 94))
    x0, x1, y0, y1 = -0.55, 0.55, -0.46, 0.46
    m.box((x0 + 0.03, x1 - 0.03), (y0 + 0.03, y1 - 0.03), (0.15, 1.015), (60, 40, 25), 26, 0, "-z")
    rows = 12
    h = (1.03 - 0.152) / rows
    brick = (172, 118, 70)

    def one(a, b, c, d, k):
        z = 0.152 + k * h
        j = r.uniform(-0.003, 0.003, 2)
        m.box((a + 0.0025 + j[0], b - 0.0025 + j[0]), (c + 0.0025 + j[1], d - 0.0025 + j[1]), (z + 0.002, z + h - 0.0015), tone(brick, r.uniform(0.8, 1.18)), 50, 0.005, "" if k == rows - 1 else "-z")

    for k in range(rows):
        long = k % 2 == 0
        nx, ny = (5, 8) if long else (10, 4)
        dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
        for i in range(nx):
            for j in range(ny):
                if k < rows - 1 and 0 < i < nx - 1 and 0 < j < ny - 1:
                    continue
                one(x0 + i * dx, x0 + (i + 1) * dx, y0 + j * dy, y0 + (j + 1) * dy, k)
    for x in (-0.3, 0.3):
        strap(m, x - 0.02, x + 0.02, y0 - 0.006, y1 + 0.006, 0.15, 1.034, (52, 56, 60))
    return m, (0, 0, 0)


def drum(m, x, y, z, rgb, turn=0):
    with m.at(x, y, z, turn):
        prof = [(0.295, 0.0), (0.304, 0.006), (0.304, 0.02), (0.292, 0.028)]
        for a, b in ((0.028, 0.27), (0.33, 0.56), (0.62, 0.835)):
            prof += [(0.29, a + 0.01), (0.291, (a + b) / 2), (0.29, b)]
            if b < 0.8:
                prof += [(0.297, b + 0.012), (0.309, b + 0.022), (0.313, b + 0.03), (0.309, b + 0.038), (0.297, b + 0.048)]
        prof += [(0.292, 0.842), (0.304, 0.85), (0.306, 0.862), (0.3, 0.87), (0.291, 0.868), (0.288, 0.852), (0.284, 0.846), (0.2, 0.85), (0, 0.85)]
        m.lathe(prof, rgb, 30, 40)
        for a, b, c in ((-0.17, -0.14, 0.036), (0.15, 0.17, 0.022)):
            with m.at(a, b, 0.849):
                m.lathe([(c + 0.01, 0), (c + 0.008, 0.006), (c, 0.007), (c, 0.015), (c * 0.55, 0.016), (c * 0.5, 0.009), (0, 0.009)], tone(rgb, 0.75), 30, 12)
        m.box((-0.006, 0.006), (0.286, 0.294), (0.03, 0.84), tone(rgb, 0.92), 30, 0.002, "-y -z +z")


def drums():
    m = Mesh(62)
    wood = (146, 120, 86)
    for s in (-1, 1):
        with m.at(0, s * 0.505, 0):
            pallet_base(m, 2.2, 0.97, 7, (-0.42, 0, 0.42), wood)
    for x, y, rgb, t in ((-0.52, 0.5, (58, 84, 107), 20), (-0.52, -0.5, (134, 75, 57), 130), (0.52, 0.5, (102, 106, 100), 250), (0.52, -0.5, (195, 143, 20), 70)):
        drum(m, x, y, 0.15, rgb, t)
    return m, (0, 0, 0)


def bar(m, a, b, r, rgb=None, sides=8, bend=0.0):
    a, b = np.array(a, float), np.array(b, float)
    rgb = tone(RUST, m.rng.uniform(0.75, 1.2)) if rgb is None else rgb
    n = 1 if bend == 0 else 5
    path = [a + (b - a) * i / n + np.array([0, 0, -bend * math.sin(math.pi * i / n)]) for i in range(n + 1)]
    m.tube(path, r, rgb, 54, sides)


def hoop(m, x0, x1, y0, y1, z, r=0.0095, rgb=None):
    rgb = tone(RUST, m.rng.uniform(0.8, 1.2)) if rgb is None else rgb
    c = 0.035
    path = []
    for cx, cy, a0 in ((x1 - c, y1 - c, 0), (x0 + c, y1 - c, 90), (x0 + c, y0 + c, 180), (x1 - c, y0 + c, 270)):
        for t in (0, 30, 60, 90):
            a = math.radians(a0 + t)
            path.append((cx + c * math.cos(a), cy + c * math.sin(a), z))
    path.append(path[0])
    path.append((x1 - 0.07, y1 - 0.06, z + 0.012))
    m.tube(path, r, rgb, 54, 6)


def rebar():
    m = Mesh(63)
    r = m.rng
    for x in (-0.75, 0.75):
        plank(m, (x - 0.1, x + 0.1), (-1, 1), (0, 0.12), (120, 92, 66), 0.04, 0.012)
    k = 0
    for row, (z, ys) in enumerate(((0.16, 7), (0.245, 6), (0.33, 5))):
        for i in range(ys):
            y = -0.42 + (i - (ys - 1) / 2) * 0.1
            for dy, dz in ((0, 0.014), (-0.022, -0.012), (0.022, -0.012)):
                o = r.uniform(-0.05, 0.05)
                bar(m, (-0.92 + o, y + dy, z + dz), (0.92 + o, y + dy + r.uniform(-0.006, 0.006), z + dz), 0.0125, bend=0.004)
                k += 1
    for x in (-0.4, 0.4):
        path = [(x, -0.8, 0.125), (x, -0.8, 0.19), (x, -0.7, 0.28), (x, -0.63, 0.372), (x, -0.21, 0.372), (x, -0.14, 0.28), (x, -0.04, 0.19), (x, -0.04, 0.125)]
        for a, b in zip(path[:-1], path[1:]):
            a, b = np.array(a), np.array(b)
            d = b - a
            n = np.array([0, -d[2], d[1]]) / np.linalg.norm(d)
            m.quad([a + (-0.022, 0, 0), a + (0.022, 0, 0), b + (0.022, 0, 0), b + (-0.022, 0, 0)], n, (96, 104, 110), 6)
        m.box((x - 0.03, x + 0.03), (-0.45, -0.39), (0.368, 0.382), (120, 126, 130), 6, 0.004)
    for x0, y0, top in ((-0.78, 0.22, 1.98), (0.22, 0.18, 1.7)):
        x1, y1 = x0 + 0.56, y0 + 0.56
        for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            bar(m, (x, y, 0.12), (x + r.uniform(-0.008, 0.008), y, top + 0.02), 0.0165, sides=10)
        for x, y in (((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1), (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)):
            bar(m, (x, y, 0.12), (x, y + r.uniform(-0.008, 0.008), top - 0.02), 0.0125, sides=10)
        z = 0.2
        while z < top - 0.1:
            tilt = r.uniform(-0.006, 0.006)
            hoop(m, x0 - 0.02, x1 + 0.02, y0 - 0.02, y1 + 0.02, z + tilt)
            for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
                m.box((x - 0.021, x + 0.021), (y - 0.021, y + 0.021), (z + tilt - 0.004, z + tilt + 0.012), (58, 52, 48), 54, 0.004)
            z += 0.15
    return m, (0, 0, 0)


def sandbags():
    m = Mesh(64)
    r = m.rng
    tan = (112, 102, 83)
    for row in range(5):
        z = 0.12 + row * 0.24
        d = 0.58 - row * 0.035
        n = 6 if row % 2 == 0 else 7
        for i in range(n):
            if n == 6:
                a, b = -2 + i * 4 / 6, -2 + (i + 1) * 4 / 6
            else:
                a, b = max(-2, -2 - 1 / 3 + i * 4 / 6), min(2, -2 - 1 / 3 + (i + 1) * 4 / 6)
            w = b - a
            rgb = tone(tan, r.uniform(0.82, 1.2))
            nu, nv = 22, 12
            ph = r.uniform(0, 6, 3)
            rows = []
            for k in range(nu + 1):
                t = k / nu
                s = 2 * t - 1
                e = max(1 - abs(s) ** 5, 0) ** 0.5
                flat = 0.34 + 0.66 * e
                ring = []
                for j in range(nv + 1):
                    q = 2 * math.pi * (j % nv) / nv
                    c, sn = math.cos(q), math.sin(q)
                    fold = 1 + 0.02 * math.sin(3 * q + ph[0] + 7 * t) + 0.05 * (1 - e) * math.sin(6 * q + ph[1])
                    y = math.copysign(abs(c) ** 0.8, c) * d / 2 * (0.78 + 0.22 * e) * fold
                    h = math.copysign(abs(sn) ** 0.72, sn) * 0.127 * flat * fold
                    ring.append((a + 0.004 + (w - 0.008) * t, y, z + h + 0.004 * math.sin(9 * t + ph[2])))
                rows.append(ring)
            m.grid(rows, rgb, 46, flip=True)
            for side, x in ((0, a + 0.012), (1, b - 0.012)):
                m.box((x - 0.009, x + 0.009), (-d * 0.38, d * 0.38), (z - 0.03, z + 0.035), tone(rgb, 0.8), 46, 0.007)
            m.tube([(a + 0.05, -d * 0.44, z + 0.028), (a + w * 0.5, -d * 0.5, z + 0.034), (b - 0.05, -d * 0.44, z + 0.028)], 0.004, tone(rgb, 0.62), 46, 5)
    return m, (0, 0, 0)


def bag():
    m = Mesh(65)
    cloth, web = (176, 170, 154), (128, 119, 99)
    nu, nv = 48, 18
    r = m.rng
    ph = r.uniform(0, 6, 4)
    rows = []
    for j in range(nv + 1):
        t = j / nv
        belly = 0.44 + 0.048 * math.sin(math.pi * min(t * 1.08, 1)) ** 0.7 - 0.02 * t
        base = min(1, 0.86 + 1.2 * t)
        ring = []
        for i in range(nu + 1):
            u = 2 * math.pi * (i % nu) / nu
            c, s = math.cos(u), math.sin(u)
            f = (abs(c) ** 4.5 + abs(s) ** 4.5) ** (-1 / 4.5)
            wrinkle = 0.007 * math.sin(11 * u + ph[0]) * t ** 2 + 0.006 * math.sin(5 * u + 9 * t + ph[1]) + 0.004 * math.sin(17 * u - 5 * t + ph[2])
            rad = belly * base * f * 0.92 + wrinkle
            ring.append((rad * c, rad * s, 0.94 * t ** 0.9 + 0.012 * math.sin(4 * u + ph[3]) * t))
        rows.append(ring)
    m.grid(rows, cloth, 46, flip=True)
    rim = rows[-1]
    inner = [(x * 0.965, y * 0.965, z - 0.05) for x, y, z in rim]
    m.grid([rim, inner], tone(cloth, 0.7), 46, flip=True)
    heap = [inner]
    for k, f in enumerate((0.8, 0.6, 0.4, 0.2, 0.0)):
        heap.append([(x * f, y * f, 0.88 + 0.09 * (1 - f) + 0.007 * f * math.sin(4 * math.pi * 2 * i / nu + k * 2)) for i, (x, y, z) in enumerate(inner)])
    m.grid(heap, (150, 124, 86), 60, flip=True)
    m.grid([[(x * 1.012, y * 1.012, z + d) for x, y, z in rim] for d in (0.004, -0.035)], tone(cloth, 0.86), 46)
    q = nu // 4
    for corner in range(4):
        ends = []
        for i in (corner * q + 3, corner * q + q - 4):
            out = np.array([math.cos(2 * math.pi * (i + 0.5) / nu), math.sin(2 * math.pi * (i + 0.5) / nu), 0]) * 0.007
            strip = [[np.array(row[i]) + out, np.array(row[i + 1]) + out] for row in rows[6:]]
            m.grid(strip, web, 46, flip=True)
            ends.append((strip[-1][0] + strip[-1][1]) / 2)
        a, b = ends
        c = np.array([math.cos(math.pi / 4 + corner * math.pi / 2), math.sin(math.pi / 4 + corner * math.pi / 2), 0])
        path = [a * (1 - t) + b * t - c * 0.04 * math.sin(math.pi * t) + np.array((0, 0, 0.17 * math.sin(math.pi * t) ** 0.6)) for t in np.linspace(0, 1, 13)]
        lo, hi = [p - (0, 0, 0.022) for p in path], [p + (0, 0, 0.022) for p in path]
        m.grid([lo, hi], web, 46)
        m.grid([lo, hi], tone(web, 0.8), 46, flip=True)
    return m, (0, 0, 0)


def ibc():
    m = Mesh(66)
    skin, tube = (213, 213, 200), (201, 204, 210)
    for y in (-0.42, 0.42):
        for x in (-0.52, 0, 0.52):
            m.box((x - 0.07, x + 0.07), (y - 0.07, y + 0.07), (0.045, 0.135), (62, 63, 61), 2, 0.012)
        m.box((-0.6, 0.6), (y - 0.08, y + 0.08), (0, 0.045), (133, 134, 137), 6, 0.01)
    for x in (-0.52, 0.52):
        m.box((x - 0.08, x + 0.08), (-0.34, 0.34), (0, 0.045), (133, 134, 137), 6, 0.01)
    m.box((-0.6, 0.6), (-0.5, 0.5), (0.13, 0.18), (154, 157, 161), 6, 0.014)
    prof = [(0.98, 0.182), (1.0, 0.21), (1.0, 0.34), (0.985, 0.36), (0.985, 0.38), (1.0, 0.4), (1.0, 0.62), (0.985, 0.64), (0.985, 0.66), (1.0, 0.68), (1.0, 0.92), (0.985, 0.98), (0.93, 1.03), (0.8, 1.055), (0.4, 1.075), (0.0, 1.08)]
    nu = 56
    rows = []
    for k, z in prof:
        ring = []
        for i in range(nu + 1):
            u = 2 * math.pi * (i % nu) / nu
            c, s = math.cos(u), math.sin(u)
            f = (abs(c) ** 9 + abs(s) ** 9) ** (-1 / 9)
            ring.append((0.545 * k * f * c, 0.445 * k * f * s, z))
        rows.append(ring)
    m.grid(rows, skin, 2, flip=True)
    t = 0.0105
    for sy in (-1, 1):
        for x in (-0.57, -0.38, -0.19, 0, 0.19, 0.38, 0.57):
            if sy < 0 and abs(x - 0.38) < 0.01:
                m.tube([(x, sy * 0.472, 0.4), (x, sy * 0.472, 1.03)], t, tube, 6, 8)
                continue
            m.tube([(x, sy * 0.472, 0.18), (x, sy * 0.472, 1.03)], t, tube, 6, 8)
    for sx in (-1, 1):
        for y in (-0.31, -0.155, 0, 0.155, 0.31):
            m.tube([(sx * 0.57, y, 0.18), (sx * 0.57, y, 1.03)], t, tube, 6, 8)
    for z in (0.26, 0.45, 0.6, 0.74, 0.89, 1.03):
        c = 0.05
        path = []
        for cx, cy, a0 in ((0.578 - c, 0.48 - c, 0), (-0.578 + c, 0.48 - c, 90), (-0.578 + c, -0.48 + c, 180), (0.578 - c, -0.48 + c, 270)):
            for d in (0, 30, 60, 90):
                a = math.radians(a0 + d)
                path.append((cx + c * math.cos(a), cy + c * math.sin(a), z))
        path.append(path[0])
        m.tube(path, t * 1.05, tube, 6, 8, False)
    m.box((-0.3, 0.12), (-0.492, -0.484), (0.52, 0.7), (140, 142, 142), 30, 0.003)
    for x in (-0.27, 0.09):
        for z in (0.55, 0.67):
            with m.at(x, -0.492, z, 0, 90):
                m.lathe([(0.009, 0), (0.006, 0.004), (0, 0.005)], (90, 92, 92), 30, 8)
    with m.at(0.3, -0.43, 0.28, 0, 90):
        m.lathe([(0.062, 0), (0.062, 0.022), (0.05, 0.026), (0.042, 0.034), (0.042, 0.062), (0.054, 0.064), (0.056, 0.08), (0.05, 0.085), (0, 0.085)], (62, 60, 58), 30, 24)
    m.box((0.285, 0.315), (-0.5, -0.47), (0.315, 0.345), (150, 40, 32), 30, 0.006)
    m.box((0.24, 0.36), (-0.498, -0.482), (0.335, 0.35), (150, 40, 32), 30, 0.005)
    with m.at(0.18, 0.1, 1.07):
        m.lathe([(0.115, 0), (0.115, 0.022), (0.102, 0.028), (0.106, 0.034), (0.106, 0.08), (0.098, 0.09), (0.03, 0.09), (0.03, 0.082), (0, 0.082)], (52, 54, 55), 30, 32)
        for i in range(16):
            with m.at(0, 0, 0, i * 22.5):
                m.box((0.103, 0.111), (-0.006, 0.006), (0.038, 0.078), (46, 48, 49), 30, 0.002, "-x")
    return m, (0, 0, 0)


def precast():
    m = Mesh(67)
    r = m.rng
    tiers = ((0.08, -2.0, 2.0, -2.0, 2.0, 0.93), (0.34, -1.88, 2.0, -1.88, 2.0, 1.0), (0.6, -2.0, 1.0, -2.0, 1.9, 1.1))
    for z, a0, b0, a1, b1, f in tiers:
        for x in (-1.32, 1.32):
            plank(m, (x - 0.125, x + 0.125), (-0.72, 0.72), (z - 0.08, z), (126, 100, 70), 0.08, 0.008)
        for a, b, y0 in ((a0, b0, -0.74), (a1, b1, 0.02)):
            tint = tone((166, 165, 158), f * r.uniform(0.95, 1.04))
            y1, h = y0 + 0.72, 0.18
            holes = [y0 + 0.15, y0 + 0.36, y0 + 0.57]
            c = 0.014
            top = [(a, y0 + c), (b, y0 + c), (b, y1 - c), (a, y1 - c)]
            m.quad([(x, y, z + h) for x, y in top], (0, 0, 1), tint, 26)
            m.quad([(x, y, z) for x, y in top], (0, 0, -1), tone(tint, 0.8), 26)
            for s, y in ((-1, y0), (1, y1)):
                yy = y - s * c
                m.quad([(a, y, z + c), (b, y, z + c), (b, y, z + h - c), (a, y, z + h - c)], (0, s, 0), tint, 26)
                m.quad([(a, y, z + h - c), (b, y, z + h - c), (b, yy, z + h), (a, yy, z + h)], (0, s, 1), tone(tint, 1.05), 26)
                m.quad([(a, y, z + c), (b, y, z + c), (b, yy, z), (a, yy, z)], (0, s, -1), tone(tint, 0.85), 26)
                m.box((a + 0.02, b - 0.02), sorted((y, y - s * 0.004)), (z + 0.085, z + 0.1), tone(tint, 0.72), 26, 0)
            for s, x in ((-1, a), (1, b)):
                n = 20
                span = [y0 + 0.0] + [(holes[0] + holes[1]) / 2, (holes[1] + holes[2]) / 2] + [y1]
                for hy, l, rr in zip(holes, span[:-1], span[1:]):
                    inner, outer, deep = [], [], []
                    for i in range(n + 1):
                        u = 2 * math.pi * i / n + math.pi / 4
                        cu, su = math.cos(u), math.sin(u)
                        k = 1 / max(abs(cu), abs(su))
                        oy = hy + (rr - hy if cu > 0 else hy - l) * cu * k
                        oz = z + h / 2 + h / 2 * su * k
                        outer.append((x, oy, oz))
                        inner.append((x, hy + 0.056 * cu, z + h / 2 + 0.056 * su))
                        deep.append((x - s * 0.22, hy + 0.056 * cu, z + h / 2 + 0.056 * su))
                    P = np.array(outer + inner)
                    F = [(i, i + 1, i + n + 2) for i in range(n)] + [(i, i + n + 2, i + n + 1) for i in range(n)]
                    m.add(P, [(s, 0, 0)] * len(P), F, tone(tint, 0.95), 26)
                    m.grid([inner, deep], tone(tint, 0.42), 26, flip=s > 0)
                    m.add(np.array(deep), [(s, 0, 0)] * (n + 1), [(0, i, i + 1) for i in range(1, n)], (24, 24, 24), 26)
            if z > 0.5:
                for x in (a + 0.5, b - 0.5):
                    y = (y0 + y1) / 2
                    m.tube([(x - 0.07, y, z + h - 0.02), (x - 0.066, y, z + h + 0.035), (x - 0.035, y, z + h + 0.062), (x + 0.035, y, z + h + 0.062), (x + 0.066, y, z + h + 0.035), (x + 0.07, y, z + h - 0.02)], 0.0105, (84, 70, 58), 54, 9)
    return m, (0, 0, 0)


def wrap():
    m = Mesh(68)
    r = m.rng
    pallet_base(m, 1.04, 0.84, 7, (-0.35, 0, 0.35), (136, 112, 80))
    film = (186, 190, 186)
    for z0, z1, w, d in ((0.15, 0.505, 0.98, 0.78), (0.505, 0.855, 0.95, 0.755), (0.855, 1.19, 0.92, 0.735)):
        ph = r.uniform(0, 6, 4)
        nu, nv = 72, 12
        rows = []
        for j in range(nv + 1):
            t = j / nv
            edge = min(t, 1 - t) * nv
            pinch = {0: 0.93, 1: 0.985}.get(round(edge), 1.0)
            course = 1 - 0.012 * (abs(math.sin(math.pi * t * 3)) < 0.35)
            ring = []
            for i in range(nu + 1):
                u = 2 * math.pi * (i % nu) / nu
                c, s = math.cos(u), math.sin(u)
                f = (abs(c) ** 10 + abs(s) ** 10) ** (-1 / 10)
                k = pinch * course * (0.985 + 0.007 * math.sin(9 * u + ph[0] + 3 * t) + 0.006 * math.sin(23 * u + 14 * t + ph[1]))
                ring.append((w / 2 * f * c * k, d / 2 * f * s * k, z0 + (z1 - z0) * t + 0.003 * math.sin(13 * u + ph[2])))
            rows.append(ring)
        m.grid(rows, tone(film, r.uniform(0.94, 1.06)), 46, flip=True)
        top = rows[-1]
        m.add(np.array([(0, 0, z1 + 0.004)] + top), [(0, 0, 1)] * (nu + 2), [(0, i + 1, i + 2) for i in range(nu)], film, 46)
    for i in range(5):
        x = -0.32 + i * 0.16
        plank(m, (x - 0.07, x + 0.07), (-0.3, 0.3), (1.19, 1.21), (191, 157, 116), 0.08, 0.004)
    for x in (-0.24, 0.24):
        strap(m, x - 0.022, x + 0.022, -0.394, 0.394, 0.15, 1.212, (138, 113, 68), 0.004)
    return m, (0, 0, 0)


def fence():
    m = Mesh(69)
    for x in (-1.72, 1.72):
        prof = [(-0.54, 0.0), (0.54, 0.0), (0.54, 0.05), (0.36, 0.125), (0.09, 0.15), (-0.09, 0.15), (-0.36, 0.125), (-0.54, 0.05)]
        rub = (63, 60, 57)
        for (y0, z0), (y1, z1) in zip(prof, prof[1:] + prof[:1]):
            n = (0, z1 - z0, y0 - y1) if z0 or z1 else (0, 0, -1)
            m.quad([(x - 0.13, y0, z0), (x + 0.13, y0, z0), (x + 0.13, y1, z1), (x - 0.13, y1, z1)], n, rub, 26)
        for s in (-1, 1):
            P = [(x + s * 0.13, y, z) for y, z in prof]
            m.add(P, [(s, 0, 0)] * 8, [(0, i, i + 1) for i in range(1, 7)], rub, 26)
            m.box((x - 0.05, x + 0.05), (s * 0.3 - 0.07, s * 0.3 + 0.07), (0.138, 0.146), tone(rub, 0.7), 26, 0.003)
            m.box(sorted((x + s * 0.13, x + s * 0.135)), (-0.36, -0.24), (0.05, 0.08), (116, 82, 31), 30, 0.002)
        with m.at(x + math.copysign(0.23, x), 0, 0.12):
            m.lathe([(0.042, 0), (0.042, 0.03), (0.033, 0.036)], tone(rub, 0.8), 26, 14)
    for a, b in ((-1.95, -0.05), (0.05, 1.95)):
        c = 0.07
        path = [(a, 0, 0.13), (a, 0, 1.99 - c)] + [(a + c - c * math.cos(t), 0, 1.99 - c + c * math.sin(t)) for t in (0.4, 0.8, 1.2, math.pi / 2)] + [(b - c + c * math.sin(t), 0, 1.99 - c + c * math.cos(t)) for t in (0, 0.4, 0.8, 1.2)] + [(b, 0, 1.99 - c), (b, 0, 0.13)]
        m.tube(path, 0.021, ZINC, 6, 12)
        m.tube([(a, 0, 0.24), (b, 0, 0.24)], 0.021, ZINC, 6, 12)
        n = 24
        for i in range(1, n):
            x = a + (b - a) * i / n
            m.tube([(x, 0.004, 0.24), (x, 0.004, 1.985)], 0.0036, tone(ZINC, 0.92), 6, 5, False)
        prof = []
        for z0 in (0.62, 1.1, 1.58):
            prof += [(z0 - 0.045, 0.0), (z0, -0.028), (z0 + 0.045, 0.0)]
        for y, z in [(0, 0.42), (0, 0.84), (0, 1.33), (0, 1.8)] + [(p[1], p[0]) for p in prof]:
            m.tube([(a, y - 0.004, z), (b, y - 0.004, z)], 0.0036, ZINC, 6, 5, False)
    for z in (0.62, 1.55):
        m.box((-0.085, 0.085), (-0.031, 0.031), (z - 0.022, z + 0.022), (150, 152, 156), 6, 0.006)
        with m.at(0, -0.031, z, 0, 90):
            m.lathe([(0.013, 0), (0.013, 0.01), (0.006, 0.01), (0.006, 0.02), (0, 0.021)], (120, 122, 126), 6, 6)
    return m, (0, 0, 0)


def spool():
    m = Mesh(70)
    r = m.rng
    zc, R = 0.855, 0.83
    for s in (-1, 1):
        rot = 90 if s > 0 else -90
        P = 13
        with m.at(0, 0, 0):
            for i in range(P):
                y0, y1 = -R + 2 * R * i / P, -R + 2 * R * (i + 1) / P
                tint = tone((146, 117, 82), r.uniform(0.82, 1.14))
                ys = np.linspace(y0 + 0.003, y1 - 0.003, 5)
                h = np.sqrt(np.maximum(R * R - ys ** 2, 0.0004))
                for x, n in ((s * 0.7, s), (s * 0.565, -s)):
                    m.grid([[(x, y, zc - q) for y, q in zip(ys, h)], [(x, y, zc + q) for y, q in zip(ys, h)]], tint, 22, flip=n > 0)
        ang = np.linspace(0, 2 * math.pi, 65)
        for x, n in ((s * 0.69, s), (s * 0.575, -s)):
            m.add([(x, (R - 0.01) * math.cos(a), zc + (R - 0.01) * math.sin(a)) for a in ang[:-1]], [(n, 0, 0)] * 64, [(0, i, i + 1) for i in range(1, 63)], (62, 48, 34), 22)
        for x0, x1, rad in ((0.565, 0.7, R),):
            m.grid([[(s * x, rad * math.cos(a), zc + rad * math.sin(a)) for a in ang] for x in (x0, x1)], (120, 95, 66), 22, flip=s > 0)
        with m.at(s * 0.7, 0, zc, 90 * s, 90):
            m.lathe([(R - 0.02, 0.0), (R - 0.02, 0.006), (R - 0.07, 0.006), (R - 0.07, 0.0)], (96, 92, 88), 30, 48)
            m.lathe([(0.24, 0), (0.24, 0.01), (0.23, 0.012), (0.1, 0.012), (0.085, 0.02), (0.075, 0.02), (0.075, 0.0)], (74, 76, 76), 30, 36)
            m.lathe([(0.075, 0.004), (0, 0.004)], (20, 19, 18), 30, 24)
            for i in range(8):
                a = i * math.pi / 4 + 0.2
                for rad in (0.165, 0.43):
                    with m.at(rad * math.cos(a), rad * math.sin(a), 0.01 if rad < 0.2 else 0):
                        m.lathe([(0.032, 0), (0.032, 0.004), (0.02, 0.004), (0.02, 0.014), (0, 0.015)], (118, 96, 76), 30, 6)
    turns, seg = 15, 44
    lay = 1.1 / turns
    for layer, rad in ((0, 0.555),):
        path = []
        for i in range(turns * seg + 1):
            a = 2 * math.pi * i / seg
            t = i / seg
            path.append((-0.55 + lay * 0.5 + lay * (t - 0.5 * (1 - 0)) * (1.1 - lay) / 1.1 + lay * 0.5, rad * math.cos(a), zc + rad * math.sin(a)))
        m.tube(path, lay * 0.49, (46, 46, 47), 30, 8)
    m.grid([[(x, 0.53 * math.cos(a), zc + 0.53 * math.sin(a)) for a in ang] for x in (-0.56, 0.56)], (22, 22, 22), 30, flip=True)
    for s in (-1, 1):
        tint = (97, 79, 58)
        ys = np.linspace(0.14, 0.64, 9)
        zs = zc - np.sqrt(R * R - ys ** 2)
        for c in (-0.63, 0, 0.63):
            x0, x1 = c - 0.09, c + 0.09
            m.grid([[(x0, s * y, z) for y, z in zip(ys, zs)], [(x1, s * y, z) for y, z in zip(ys, zs)]], tint, 22, flip=s < 0)
            m.quad([(x0, s * 0.64, 0), (x1, s * 0.64, 0), (x1, s * 0.64, zs[-1]), (x0, s * 0.64, zs[-1])], (0, s, 0), tint, 22)
            for e, x in ((-1, x0), (1, x1)):
                edge = [(x, s * 0.14, 0), (x, s * 0.64, 0)] + [(x, s * y, z) for y, z in zip(ys[::-1], zs[::-1])]
                m.add(edge, [(e, 0, 0)] * len(edge), [(1, i, i + 1) for i in range(2, len(edge) - 1)] + [(0, 1, len(edge) - 1)], tone(tint, 1.1), 24)
    return m, (0, 0, 0)


def timber():
    m = Mesh(71)
    r = m.rng
    for x in (-1.625, 1.625):
        for y in (-0.82, 0, 0.82):
            plank(m, (x - 0.125, x + 0.125), (y - 0.08, y + 0.08), (0, 0.108), (101, 80, 53), 0.08, 0.008)
        plank(m, (x - 0.075, x + 0.075), (-0.9, 0.9), (0.02, 0.1), (100, 80, 51), 0.05, 0.006)
    pitch = 0.2525
    for k in range(5):
        z = 0.112 + k * 0.1655
        for i in range(8):
            if k == 4 and i < 3:
                continue
            y = -1.0 + i * pitch
            o = r.uniform(-0.09, 0.09)
            rgb = tone((198, 154, 100), r.uniform(0.84, 1.1))
            j = r.uniform(-0.003, 0.003)
            for half in (0, 1):
                w = 0.115
                yy = y + 0.002 + half * (w + 0.001)
                oo = o + r.uniform(-0.02, 0.02)
                m.box((-2 + oo, 2 + oo), (yy, yy + w - 0.002), (z + 0.002, z + 0.158 + j), tone(rgb, r.uniform(0.93, 1.06)), 22, 0.007, "-x +x")
                for s in (-1, 1):
                    x = s * 2 + oo
                    m.quad([(x, yy + 0.006, z + 0.006), (x, yy + w - 0.008, z + 0.006), (x, yy + w - 0.008, z + 0.153 + j), (x, yy + 0.006, z + 0.153 + j)], (s, 0, 0), tone(rgb, 1.14), 24)
    for x in (-1, 1):
        t = (56, 60, 65)
        m.box((x - 0.024, x + 0.024), (-1.014, -1.008), (0.1, 0.775), t, 30, 0.001)
        m.box((x - 0.024, x + 0.024), (1.014, 1.02), (0.1, 0.945), t, 30, 0.001)
        m.box((x - 0.024, x + 0.024), (-0.245, 1.02), (0.938, 0.943), t, 30, 0.001)
        m.box((x - 0.024, x + 0.024), (-1.014, -0.25), (0.772, 0.777), t, 30, 0.001)
        m.box((x - 0.024, x + 0.024), (-0.25, -0.244), (0.772, 0.943), t, 30, 0.001)
        m.box((x - 0.032, x + 0.032), (-1.022, -1.012), (0.4, 0.46), tone(t, 1.5), 30, 0.002)
    return m, (0, 0, 0)


def pipes():
    m = Mesh(72)
    r = m.rng
    for y in (-0.75, 0.75):
        plank(m, (-1.78, 1.78), (y - 0.09, y + 0.09), (0, 0.105), (128, 104, 74), 0.04, 0.01)
        for s in (-1, 1):
            P = [(s * 1.82, 0.105), (s * 1.5, 0.105), (s * 1.82, 0.34)]
            tint = (144, 122, 91)
            for e in (-1, 1):
                m.add([(x, y + e * 0.08, z) for x, z in P], [(0, e, 0)] * 3, [(0, 1, 2)], tint, 22)
            m.quad([(P[1][0], y - 0.08, P[1][1]), (P[1][0], y + 0.08, P[1][1]), (P[2][0], y + 0.08, P[2][1]), (P[2][0], y - 0.08, P[2][1])], (-s, 0, 1.3), tint, 22)
            m.quad([(P[0][0], y - 0.08, 0.105), (P[0][0], y + 0.08, 0.105), (P[2][0], y + 0.08, 0.34), (P[2][0], y - 0.08, 0.34)], (s, 0, 0), tint, 22)
    for x, z, o in ((-1.13, 0.66, 0.03), (0, 0.66, 0), (1.13, 0.66, 0.03), (-0.565, 1.63, 0), (0.565, 1.63, 0.03)):
        rgb = tone((146, 146, 144), r.uniform(0.93, 1.06))
        with m.at(x, -1.17 + o, z, 0, -90):
            m.lathe([(0.43, 0.012), (0.442, 0.0), (0.498, 0.0), (0.512, 0.014), (0.512, 1.0)], rgb, 26, 48)
            m.lathe([(0.512, 1.0), (0.512, 2.02), (0.522, 2.05), (0.56, 2.1), (0.56, 2.3), (0.548, 2.33), (0.482, 2.33), (0.47, 2.318), (0.47, 2.2), (0.43, 2.19)], rgb, 26, 48)
            m.lathe([(0.43, 2.19), (0.43, 1.1), (0.43, 0.012)], tone(rgb, 0.62), 26, 48)
            for q in (0.62, 1.28):
                m.lathe([(0.5125, q), (0.5165, q + 0.004), (0.5165, q + 0.012), (0.5125, q + 0.016)], tone(rgb, 1.05), 26, 48)
    return m, (0, 0, 0)


ALL = {f.__name__: f for f in (pallet, drums, rebar, sandbags, bag, ibc, precast, wrap, fence, spool, timber, pipes)}
