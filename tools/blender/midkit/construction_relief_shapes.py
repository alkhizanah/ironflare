import math

import numpy as np

X, Y, Z = np.eye(3)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def rgb(*v):
    return np.array(v, float) / 255


class Shape:
    def __init__(self, key):
        self.parts = []
        self.rng = np.random.default_rng(key)

    def tri(self, p, n, uv, c, layer):
        self.parts.append((np.asarray(p, float), np.asarray(n, float), np.asarray(uv, float), np.broadcast_to(c, (3, 3)), layer))

    def quad(self, p, n, uv, c, layer):
        c = np.broadcast_to(c, (4, 3))

        for t in ((0, 1, 2), (0, 2, 3)):
            a, b, d = (np.asarray(p[i], float) for i in t)

            if np.linalg.norm(np.cross(b - a, d - a)) < 1e-9:
                continue

            face = np.cross(b - a, d - a)
            order = t if face @ sum(np.asarray(n[i], float) for i in t) > 0 else t[::-1]
            self.tri([p[i] for i in order], [n[i] for i in order], [uv[i] for i in order], c[list(order)], layer)

    def tone(self, c, amount):
        k = 1 + self.rng.uniform(-amount, amount)

        return np.asarray(c) * k * (1 + self.rng.uniform(-amount, amount) * np.array([0.2, 0, -0.3]))

    def box(self, a, b, col, layer, grain=0, dens=1.0, skip="", board=0):
        a, b = np.minimum(a, b), np.maximum(a, b)
        names = ("-x", "+x", "-y", "+y", "-z", "+z")
        drift = self.rng.uniform(0, 1, 2)
        slot = int(self.rng.integers(0, 5))

        for axis in range(3):
            for side in (0, 1):
                if names[axis * 2 + side] in skip.split(","):
                    continue

                rest = [k for k in range(3) if k != axis]

                if grain == rest[1]:
                    rest = rest[::-1]

                n = np.zeros(3)
                n[axis] = side * 2 - 1
                pts, uvs = [], []

                for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    q = np.zeros(3)
                    q[axis] = (a, b)[side][axis]
                    q[rest[0]] = (a, b)[u][rest[0]]
                    q[rest[1]] = (a, b)[v][rest[1]]
                    pts.append(q)

                    if board and axis != grain:
                        uvs.append((q[rest[0]] * dens + drift[0], (0.0, 0.19, 0.385, 0.585, 0.785)[slot] + 0.02 + v * 0.155))
                    else:
                        uvs.append((q[rest[0]] * dens + drift[0], q[rest[1]] * dens + drift[1]))

                self.quad(pts, [n] * 4, uvs, col, layer)

    def lathe(self, origin, axis, profile, cols, seg, layer, turns=1, dens=1.0, phase=0.0, crease=42, drift=(0, 0), paint=None):
        origin, axis = np.asarray(origin, float), unit(np.asarray(axis, float))
        e = unit(np.cross(axis, Y if abs(axis[1]) < 0.9 else X))
        f = np.cross(axis, e)
        slopes = []

        for (r0, h0), (r1, h1) in zip(profile, profile[1:]):
            slopes.append(unit(np.array([h1 - h0, r0 - r1])))

        run = np.r_[0, np.cumsum([math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(profile, profile[1:])])]
        limit = math.cos(math.radians(crease))

        for k in range(len(slopes)):
            ends = []

            for near in (k - 1, k + 1):
                if 0 <= near < len(slopes) and slopes[near] @ slopes[k] > limit:
                    ends.append(unit(slopes[near] + slopes[k]))
                else:
                    ends.append(slopes[k])

            for i in range(seg):
                pts, nrm, uvs, tint = [], [], [], []

                for j, end in ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1)):
                    t = phase + math.tau * j / seg
                    out = e * math.cos(t) + f * math.sin(t)
                    r, h = profile[k + end]
                    pts.append(origin + axis * h + out * r)
                    nrm.append(unit(out * ends[end][0] + axis * ends[end][1]))
                    uvs.append((j / seg * turns + drift[0], run[k + end] * dens + drift[1]))
                    col = cols[k] if isinstance(cols, list) else cols
                    tint.append(col if paint is None else paint(col, pts[-1], nrm[-1]))

                self.quad(pts, nrm, uvs, np.array(tint), layer)

    def disc(self, centre, normal, r, col, seg, layer, dens=1.0, drift=(0, 0), phase=0.0, grain=None):
        centre, normal = np.asarray(centre, float), unit(np.asarray(normal, float))
        e = unit(np.cross(normal, Y if abs(normal[1]) < 0.9 else X)) if grain is None else np.asarray(grain, float)
        f = np.cross(normal, e)
        ring, uvs = [], []

        for i in range(seg):
            t = phase + math.tau * i / seg
            d = (e * math.cos(t) + f * math.sin(t)) * r
            ring.append(centre + d)
            uvs.append(((d @ e) * dens + drift[0], (d @ f) * dens + drift[1]))

        for i in range(1, seg - 1):
            self.quad([ring[0], ring[i], ring[i + 1], ring[i + 1]], [normal] * 4, [uvs[0], uvs[i], uvs[i + 1], uvs[i + 1]], col, layer)

    def sheet(self, rows, cols, uvs, layer, close=False, flip=False):
        rows = np.asarray(rows, float)
        cols = np.broadcast_to(cols, rows.shape)
        m, n = rows.shape[:2]
        acc = np.zeros_like(rows)
        cells = []

        for i in range(m - 1):
            for j in range(n if close else n - 1):
                k = (j + 1) % n
                cells.append(((i, j), (i, k), (i + 1, k), (i + 1, j), j + 1))

        for a, b, c, d, _ in cells:
            for t in ((a, b, c), (a, c, d)):
                face = np.cross(rows[t[1]] - rows[t[0]], rows[t[2]] - rows[t[0]]) * (-1 if flip else 1)

                for q in t:
                    acc[q] += face

        _, same = np.unique(np.round(rows.reshape(-1, 3) * 1e4).astype(np.int64), axis=0, return_inverse=True)
        total = np.zeros((same.max() + 1, 3))
        np.add.at(total, same.ravel(), acc.reshape(-1, 3))
        nrm = unit(total[same.ravel()]).reshape(rows.shape)

        for a, b, c, d, right in cells:
            q = [a, b, c, d]
            t = [uvs[a[0]][a[1]], uvs[b[0]][right], uvs[c[0]][right], uvs[d[0]][d[1]]]
            self.quad([rows[i] for i in q], [nrm[i] for i in q], t, np.array([cols[i] for i in q]), layer)

        return nrm

    def done(self):
        self.p = np.array([q[0] for q in self.parts])
        self.n = np.array([q[1] for q in self.parts])
        self.uv = np.array([q[2] for q in self.parts])
        self.c = np.array([q[3] for q in self.parts])
        self.layer = np.array([q[4] for q in self.parts])

        return self


def wave(p, k=1.0):
    x, y, z = np.asarray(p, float) * k

    return (math.sin(2.7 * x + 1.3 * z + 0.6) + math.sin(-1.9 * z + 3.1 * y + 2.0) + math.sin(4.3 * x - 3.7 * y + 1.1 * z)) / 3


def pipes(level):
    m = Shape(31)
    seg = (20, 10)[level]
    spots = [(-1.13, 0.66), (0.0, 0.66), (1.13, 0.66), (-0.565, 1.63), (0.565, 1.63)]

    for i, (x, y) in enumerate(spots):
        z = -1.2 + (0.04 if i % 2 else 0.0)
        body = m.tone(rgb(168, 165, 156), 0.07)
        drift = m.rng.uniform(0, 1, 2)

        def stained(col, p, n, top=y):
            wet = max(0.0, wave(p, 1.7)) * 0.16
            soot = 0.12 * max(0.0, -n[1])

            return np.asarray(col) * (1 - wet - soot) * np.array([1.0, 1 - wet * 0.12, 1 - wet * 0.3])

        lip = body * 1.12
        ring = [(0.43, 0.0), (0.56, 0.0), (0.56, 0.24), (0.515, 0.33), (0.515, 2.33), (0.42, 2.33)]
        m.lathe((x, y, z), Z, ring, [lip, body * 1.03, body * 0.94, body, lip], seg, 13, turns=2, dens=0.4, phase=math.pi / 2, drift=drift, paint=stained, crease=30)
        m.lathe((x, y, z), Z, [(0.42, 2.33), (0.43, 0.0)], body * 0.86, seg, 13, turns=2, dens=0.4, phase=math.pi / 2, drift=drift + 0.3, paint=stained)

        if not level:
            m.lathe((x, y, z), Z, [(0.516, 1.28), (0.519, 1.315)], body * 0.62, seg, 13, turns=2, phase=math.pi / 2)

    for z in (-0.75, 0.75):
        wood = m.tone(rgb(132, 108, 78), 0.1)
        m.box((-1.78, 0.0, z - 0.09), (1.78, 0.11, z + 0.09), wood, 15, dens=1.4, skip="-y")

        for s in (-1, 1):
            outline = [(s * 1.5, 0.11), (s * 1.82, 0.11), (s * 1.74, 0.34)]
            wedge = m.tone(rgb(148, 126, 94), 0.1)

            for w in (z - 0.08, z + 0.08):
                n = Z * np.sign(w - z)
                m.quad([(a, b, w) for a, b in outline] + [(outline[2][0], outline[2][1], w)], [n] * 4, [(a, b) for a, b in outline] + [outline[2]], wedge, 15)

            for a, b in ((0, 2), (1, 2)):
                (x0, y0), (x1, y1) = outline[a], outline[b]
                n = unit(np.array([y1 - y0, x0 - x1, 0]))
                n = n if n[0] * (s if a else -s) > 0 else -n
                m.quad([(x0, y0, z - 0.08), (x1, y1, z - 0.08), (x1, y1, z + 0.08), (x0, y0, z + 0.08)], [n] * 4, [(0, 0), (0.25, 0), (0.25, 0.16), (0, 0.16)], wedge * 1.05, 15)

    return m.done()


def drums(level):
    m = Shape(41)
    seg = (13, 9)[level]

    for zc, d in ((-0.5, 1.0), (0.52, 0.96)):
        for i in range(3):
            z = zc - d / 2 + 0.07 + i * (d - 0.14) / 2
            wood = m.tone(rgb(116, 98, 74), 0.1)

            if level:
                m.box((-1.1, 0.0, z - 0.06), (1.1, 0.11, z + 0.06), wood, 11, skip="-y,+y")
                continue

            m.box((-1.1, 0.0, z - 0.06), (1.1, 0.035, z + 0.06), wood, 11, skip="-y")

            for x in (-1.03, 0.0, 1.03):
                side = "-x" if x > 0 else "+x"
                m.box((x - 0.07, 0.035, z - 0.06), (x + 0.07, 0.11, z + 0.06), wood * 0.92, 11, grain=2, skip="-y,+y," + side)

        count = (7, 1)[level]
        step = 2.2 / count

        for i in range(count):
            xa = -1.1 + step * i
            wood = m.tone(rgb(136, 114, 84), 0.17)
            m.box((xa + (0.02 if count > 1 else 0), 0.11, zc - d / 2), (xa + step - (0.02 if count > 1 else 0), 0.15, zc + d / 2), wood, 11, grain=2, dens=1.2, skip="-y")

    paints = [rgb(46, 74, 98), rgb(88, 94, 90), rgb(118, 66, 50), rgb(170, 134, 62)]
    rust = rgb(92, 58, 42)

    for i, (x, z) in enumerate(((-0.52, -0.5), (0.52, -0.5), (-0.52, 0.5), (0.52, 0.5))):
        base = paints[i]
        layer = 3 if i < 2 else 15

        def aged(col, p, n):
            low = max(0.0, 1 - (p[1] - 0.15) / 0.22)
            spot = max(0.0, wave(p, 3.1))
            k = min(0.7, low * 0.45 + spot * 0.4)

            return np.asarray(col) * (1 - k) + rust * k

        if level:
            prof = [(0.295, 0.0), (0.318, 0.31), (0.318, 0.59), (0.3, 0.87), (0.275, 0.845)]
            cols = [base, base, base, base * 1.2]
        else:
            prof = [(0.29, 0.0), (0.295, 0.27), (0.32, 0.31), (0.295, 0.35), (0.295, 0.55), (0.32, 0.59), (0.295, 0.63), (0.302, 0.87), (0.275, 0.845)]
            cols = [base, base * 1.12, base * 0.86, base, base * 1.12, base * 0.86, base, base * 1.25]

        turn = m.rng.uniform(0, 1)
        m.lathe((x, 0.15, z), Y, prof, cols, seg, layer, turns=2, dens=1.1, phase=turn * math.tau, drift=(turn, turn * 0.7), paint=aged, crease=60 if level else 50)
        m.disc((x, 0.995, z), Y, 0.276, base * 0.72 + rust * 0.3, seg, layer, dens=1.3, drift=(turn, 0.3), phase=-turn * math.tau)

        if not level:
            for ox, oz, r in ((0.13, 0.08, 0.04), (-0.15, -0.09, 0.025)):
                m.disc((x + ox, 1.02 if r > 0.03 else 1.008, z + oz), Y, r, rgb(60, 60, 58), 5, 0)

    return m.done()


def spool(level):
    m = Shape(51)
    seg = (24, 12)[level]
    r = 0.841

    for s in (-1, 1):
        wood = m.tone(rgb(158, 126, 88), 0.08)
        drift = m.rng.uniform(0, 1, 2)
        m.lathe((0, 0.85, 0), X, [(r, s * 0.565), (r, s * 0.7)][::s], wood * 0.86, seg, 11, turns=5, dens=1.0, drift=drift)
        face = s * 0.7
        m.disc((face, 0.85, 0), X * s, r, wood, seg, 4, dens=1.15, drift=drift, grain=Y)
        m.disc((s * 0.565, 0.85, 0), -X * s, r, wood * 0.8, seg, 4, dens=1.15, drift=drift + 0.4, grain=Y)
        steel = rgb(92, 96, 96)
        hub = (12, 8)[level]
        m.disc((s * 0.708, 0.85, 0), X * s, 0.24, steel, hub, 15, dens=2.2, drift=drift)

        if level:
            continue

        m.lathe((0, 0.85, 0), X, [(0.24, face), (0.24, s * 0.708)][::s], steel * 0.7, hub, 15, turns=2)
        m.disc((s * 0.714, 0.85, 0), X * s, 0.075, rgb(26, 24, 22), 8, 0)

        for k in range(6):
            a = k * math.tau / 6 + 0.26
            m.disc((s * 0.709, 0.85 + math.sin(a) * 0.46, math.cos(a) * 0.46), X * s, 0.035, rgb(108, 84, 66), 6, 15, dens=2)

    turns = (7, 5)[level]
    width = 1.13
    prof, cols = [], []

    for k in range(turns):
        prof += [(0.545, -0.565 + width * k / turns), (0.6, -0.565 + width * (k + 0.5) / turns)]
        cols += [rgb(44, 44, 43) * (0.9 + 0.25 * m.rng.uniform()), rgb(58, 57, 55) * (0.9 + 0.25 * m.rng.uniform())]

    prof.append((0.545, 0.565))
    m.lathe((0, 0.85, 0), X, prof, cols, (18, 10)[level], 0, turns=3, dens=1.5, crease=20)

    for s in (-1, 1):
        wood = m.tone(rgb(118, 96, 70), 0.08)
        outline = [(s * 0.42, 0.0), (s * 0.82, 0.0), (s * 0.82, 0.3), (s * 0.42, 0.05)]

        for a in range(1, 4):
            (z0, y0), (z1, y1) = outline[a], outline[(a + 1) % 4]
            n = unit(np.array([0, z1 - z0, y0 - y1]) * -s)
            n = n if n @ np.array([0, (y0 + y1) / 2 - 0.12, (z0 + z1) / 2 - s * 0.66]) > 0 else -n
            m.quad([(-0.5, y0, z0), (-0.5, y1, z1), (0.5, y1, z1), (0.5, y0, z0)], [n] * 4, [(0, 0), (0, 0.4), (1, 0.4), (1, 0)], wood, 11)

        for x in (-0.5, 0.5):
            m.quad([(x, b, a) for a, b in outline], [X * np.sign(x)] * 4, [(a, b) for a, b in outline], wood * 0.9, 11)

    return m.done()


def cone(level):
    m = Shape(61)
    black = rgb(44, 43, 42)
    lo, hi, r0, r1 = 0.0, 0.055, 0.175, 0.155

    for k in range(4):
        a, b = k * math.pi / 2 - math.pi / 4, (k + 1) * math.pi / 2 - math.pi / 4
        w = math.sqrt(2)
        p = lambda r, y, t: (math.cos(t) * r * w, y, math.sin(t) * r * w)
        n = np.array([math.cos((a + b) / 2), 0, math.sin((a + b) / 2)])
        m.quad([p(r0, lo, a), p(r0, lo, b), p(r0, 0.035, b), p(r0, 0.035, a)], [n] * 4, [(0, 0), (0.6, 0), (0.6, 0.1), (0, 0.1)], black, 0)
        m.quad([p(r0, 0.035, a), p(r0, 0.035, b), p(r1, hi, b), p(r1, hi, a)], [unit(n + Y)] * 4, [(0, 0), (0.6, 0), (0.6, 0.1), (0, 0.1)], black * 1.5, 0)

    m.quad([(-r1, hi, -r1), (r1, hi, -r1), (r1, hi, r1), (-r1, hi, r1)], [Y] * 4, [(0, 0), (0.6, 0), (0.6, 0.6), (0, 0.6)], rgb(66, 62, 57), 0)
    orange, white = rgb(202, 86, 40), rgb(206, 203, 194)

    def soiled(col, p, n):
        k = max(0.0, 0.3 - p[1]) * 1.1 + max(0.0, wave(p, 7)) * 0.1

        return np.asarray(col) * (1 - k) + rgb(112, 92, 72) * k

    m.lathe((0, 0, 0), Y, [(0.128, 0.055), (0.0975, 0.29), (0.071, 0.495), (0.036, 0.75)], [orange, white, orange], 16, 1, turns=1, dens=1, paint=soiled)
    m.disc((0, 0.75, 0), Y, 0.036, rgb(70, 32, 20), 8, 1)

    return m.done()


def spoil(level):
    m = Shape(71)
    spokes = 32
    levels = [1.0, 0.88, 0.74, 0.58, 0.4, 0.2, 0.0]
    rows, cols, uvs = [], [], []

    for k, r in enumerate(levels):
        row, tint, at = [], [], []

        for i in range(spokes):
            a = math.tau * i / spokes
            edge = 1 - 0.035 * math.sin(3 * a + 1) - 0.025 * math.sin(7 * a + 0.4)
            gully = 0.07 * math.sin(5 * a + 3.4 * r + math.sin(3 * a)) * math.sin(math.pi * r)
            x, z = math.cos(a) * 1.68 * r * edge, math.sin(a) * 1.6 * r * edge
            slope = 1 + 0.08 * math.sin(a + 0.7) + 0.06 * math.sin(2 * a - 0.4)
            y = 1.6 * float(np.interp(r ** slope, [0, 0.2, 0.4, 0.6, 0.8, 0.9, 1], [1, 0.985, 0.91, 0.69, 0.33, 0.15, 0]))
            y = y + (gully + 0.09 * wave((x * 1.5, 0, z * 1.5), 1.3)) * (0 < r < 1)
            damp = 0.5 + 0.5 * wave((x, y * 0.6, z), 1.4)
            row.append((x + 0.02 * (1 - r), max(y, 0.0), z))
            tint.append(rgb(118, 101, 82) * (0.8 + 0.3 * damp) * (1.0 - 0.14 * (r > 0.95)) * np.array([1, 1 - 0.02 * damp, 1 - 0.05 * damp]))
            at.append((0.6 + 0.17 * x, 0.5 + 0.3 * z + 0.12 * y))

        at.append(at[0])
        rows.append(row)
        cols.append(tint)
        uvs.append(at)

    rows = np.array(rows)
    rows[..., 1] *= 1.6 / rows[..., 1].max()
    m.sheet(rows, np.array(cols), uvs, 18, close=True, flip=True)

    return m.done()


def sandbags(level):
    m = Shape(81)
    tones = [rgb(178, 163, 134), rgb(165, 150, 122), rgb(186, 172, 146), rgb(152, 141, 118)]
    wide = 4.0 / 6

    for row in range(5):
        y = row * 0.24
        d = 0.292 - row * 0.016
        items = [(-2.0 + i * wide, -2.0 + (i + 1) * wide) for i in range(6)]

        if row % 2:
            items = [(-2.0, -2.0 + wide / 2)] + [(-2.0 + wide * (i + 0.5), -2.0 + wide * (i + 1.5)) for i in range(5)] + [(2.0 - wide / 2, 2.0)]

        for a, b in items:
            col = m.tone(tones[int(m.rng.integers(0, 4))], 0.07)
            dz, sag, lean = m.rng.uniform(-0.012, 0.012), m.rng.uniform(-0.012, 0.0), m.rng.uniform(-0.1, 0.1)
            top = 0.24 + (0.0 if row == 4 else 0.012)
            section = [(0.62, 0.0), (1.0, 0.42), (0.68, 0.95), (-0.68, 0.95), (-1.0, 0.42), (-0.62, 0.0)] if not level else [(0.7, 0.0), (1.0, 0.45), (0.0, 1.0), (-1.0, 0.45), (-0.7, 0.0)]
            stations = [(-0.008, 0.86, 0.8), (0.17, 1.0, 1.0), (0.83, 1.0, 1.0), (1.008, 0.86, 0.8)] if not level else [(-0.008, 0.88, 0.84), (0.5, 1.0, 1.0), (1.008, 0.88, 0.84)]
            rows, tint, uvs = [], [], []
            drift = m.rng.uniform(0, 1)

            for t, w, h in stations:
                x = min(max(a + (b - a) * t, -2.0), 2.0)
                ring, shade, at = [], [], []

                for j, (u, v) in enumerate(section):
                    crown = 1 + (0.05 if 0 < t < 1 else 0)
                    yy = y + top * (0.45 + (min(v * crown, 1.0) - 0.45) * h) + sag * (v > 0.5) + lean * 0.02 * u
                    ring.append((x, max(yy, y), u * d * w + dz))
                    shade.append(col * (0.72 + 0.34 * v) * (0.8 if t in (stations[0][0], stations[-1][0]) else 1.0))
                    at.append((t * (b - a) * 1.6 + drift, 0.08 + j / (len(section) - 1) * 0.84))

                rows.append(ring)
                tint.append(shade)
                uvs.append(at)

            m.sheet(rows, np.array(tint), uvs, 23, flip=True)

            for end in (0, -1):
                ring = rows[end]
                n = X * (1 if end else -1)

                if level and -1.99 < ring[0][0] < 1.99:
                    continue

                for j in range(1, len(ring) - 1):
                    q = [ring[0], ring[j], ring[j + 1], ring[j + 1]]
                    m.quad(q, [n] * 4, [(v[2] * 1.6, v[1] * 1.6) for v in q], np.array(tint[end])[[0, j, j + 1, j + 1]] * 0.8, 23)

    return m.done()


def bag(level):
    m = Shape(91)
    count = (12, 8)[level]
    cloth = rgb(178, 172, 156)
    profile = [(0.4, 0.0), (0.465, 0.12), (0.488, 0.4), (0.462, 0.7), (0.448, 0.84)] if not level else [(0.41, 0.0), (0.488, 0.4), (0.448, 0.84)]

    def ring(half, y, power=4.5):
        out = []

        for i in range(count):
            a = math.tau * (i + 0.5) / count
            c, s = math.cos(a), math.sin(a)
            k = half / (abs(c) ** power + abs(s) ** power) ** (1 / power)
            fold = 1 + (0.02 * math.sin(5 * a + y * 6) if 0 < y < 0.8 else 0)
            out.append((c * k * fold, y, s * k * fold * 1.02))

        return out

    rows = [ring(*q) for q in profile]
    tint = np.array([[cloth * (0.78 + 0.22 * min(1, y / 0.3)) * (0.94 + 0.06 * (i % 2)) for i in range(count)] for _, y in profile])
    uvs = [[(i / count * 2, y * 0.7 + 0.1) for i in range(count + 1)] for _, y in profile]
    m.sheet(rows, tint, uvs, 23, close=True, flip=True)
    sand = rgb(166, 142, 104)
    inner = [ring(0.448, 0.84), ring(0.41, 0.79)]
    m.sheet(inner, np.array([[cloth * 0.95] * count, [cloth * 0.7] * count]), [[(i / count * 5, k * 0.06) for i in range(count + 1)] for k in range(2)], 23, close=True, flip=True)
    heap = ring(0.41, 0.79)

    for i in range(count):
        a, b = heap[i], heap[(i + 1) % count]
        top = (0.03, 0.97, -0.02)
        n = [unit(np.array([v[0], 0.9, v[2]])) for v in (a, b)] + [Y, Y]
        m.quad([a, b, top, top], n, [(v[0] * 1.3, v[2] * 1.3) for v in (a, b, top, top)], np.array([sand * 0.8, sand * 0.8, sand * 1.1, sand * 1.1]), 23)

    web = rgb(152, 142, 118)

    for sx in (-1, 1):
        for sz in (-1, 1):
            a, b, c, d = (sx * 0.448, 0.72, sz * 0.3), (sx * 0.4, 1.09, sz * 0.27), (sx * 0.27, 1.114, sz * 0.4), (sx * 0.3, 0.72, sz * 0.458)
            loop = [(a, b), (b, c), (c, d)] if not level else [(a, b), (c, d)]

            for p, q in loop:
                p, q = np.array(p), np.array(q)
                along = unit(q - p)
                out = unit(np.array([sx, 0.0, sz]))
                side = unit(np.cross(along, out)) * 0.032

                for w in (1, -1):
                    m.quad([p - side, p + side, q + side, q - side], [out * w] * 4, [(0, 0), (0.1, 0), (0.1, 0.6), (0, 0.6)], web * (1 if w > 0 else 0.7), 23)

    return m.done()


def puddle(level):
    m = Shape(101)
    n = 12
    rings = []

    for k, (size, y) in enumerate(((1.0, 0.026), (0.72, 0.038))):
        ring = []

        for i in range(n):
            a = math.tau * i / n
            r = size * (1 + 0.13 * math.sin(3 * a + 1) + 0.07 * math.sin(2 * a + 2.4 + k))
            ring.append((0.072 + math.cos(a) * 1.99 * r, y, -0.033 + math.sin(a) * 1.745 * r))

        rings.append(ring)

    edge, wet = rgb(126, 119, 107), rgb(74, 71, 66)
    pool = [wet + (rgb(118, 124, 128) - wet) * max(0.0, math.sin(math.tau * i / n - 0.5)) * 0.75 for i in range(n)]

    for i in range(n):
        j = (i + 1) % n
        m.quad([rings[0][i], rings[0][j], rings[1][j], rings[1][i]], [Y] * 4, [(0, 0)] * 4, np.array([edge, edge, pool[j], pool[i]]), 127)

    for i in range(1, n - 1):
        m.quad([rings[1][0], rings[1][i], rings[1][i + 1], rings[1][i + 1]], [Y] * 4, [(0, 0)] * 4, np.array([pool[0], pool[i], pool[i + 1], pool[i + 1]]), 127)

    return m.done()


SHAPES = {"puddle": puddle, "pipes": pipes, "drums": drums, "spool": spool, "cone": cone, "spoil": spoil, "sandbags": sandbags, "bag": bag}
