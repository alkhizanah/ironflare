import math
from contextlib import contextmanager

import numpy as np

TILES = ["concrete", "plaster", "plates", "brick", "shutter", "vents", "paving", "asphalt", "quay", "wood", "deck", "fabric", "glass", "tiles", "pipe", "paint", "hazard", "leaves", "gravel", "felt"]
BILLS = {**{f"panel{i}": (i * 256, 0, 256, 512) for i in range(4)}, **{f"bill{i}": (i * 256, 512, 256, 256) for i in range(4)}, "wide0": (0, 768, 512, 256), "wide1": (512, 768, 512, 256)}
LAYER = {n: i for i, n in enumerate(TILES)} | {"windows": 20, "skyline": 21, "machines": 24, "lights": 25, "doors": 26, "shop": 28}
METRES = 2.0
LIGHTS = ("teal", "blue", "warm", "pink", "yellow", "white", "red", "green")
PICS = {f"win{i}": (20, (i % 4) * 256, (i // 4) * 256, 256, 256) for i in range(16)} | {
    "vend": (24, 0, 0, 384, 736), "goods": (24, 384, 0, 640, 512), "fan": (24, 384, 512, 320, 320), "control": (24, 704, 512, 320, 320),
    "hut": (24, 0, 736, 384, 288), "coolers": (24, 384, 832, 640, 192),
    "door0": (26, 0, 0, 384, 832), "door1": (26, 384, 0, 384, 832), "hatch": (26, 768, 0, 256, 256), "rack": (26, 768, 256, 256, 512), "spots": (26, 0, 832, 1024, 192),
    "shop": (28, 0, 0, 1024, 640), "parlour": (28, 0, 640, 512, 384), "cabin": (28, 512, 640, 512, 384),
}
TONES = {
    "slate": (0.50, 0.58, 0.72), "plum": (0.66, 0.46, 0.58), "brown": (0.72, 0.53, 0.42), "steel": (0.30, 0.32, 0.42), "dark": (0.19, 0.20, 0.27),
    "pale": (0.82, 0.82, 0.86), "cream": (1.0, 0.88, 0.70), "teal": (0.34, 0.68, 0.70), "rust": (0.86, 0.48, 0.32), "navy": (0.34, 0.44, 0.66),
    "ochre": (1.0, 0.74, 0.32), "grey": (0.68, 0.70, 0.76), "olive": (0.60, 0.64, 0.44), "red": (0.90, 0.36, 0.34), "wine": (0.62, 0.34, 0.44), "white": (1.0, 1.0, 1.0),
    "ink": (0.22, 0.36, 0.74), "deep": (0.52, 0.22, 0.58), "ox": (0.72, 0.23, 0.22), "bottle": (0.13, 0.52, 0.44), "night": (0.09, 0.09, 0.15),
}


def unit(v):
    v = np.asarray(v, float)

    return v / max(np.linalg.norm(v), 1e-9)


def turn(a):
    c, s = math.cos(a), math.sin(a)

    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def tone(t, k=1.0):
    t = TONES[t] if isinstance(t, str) else t
    t = (t,) * 3 if np.isscalar(t) else t

    return np.minimum(np.asarray(t, float) * k, 1.0)


class Mesh:
    def __init__(self, q):
        self.q = q
        self.p, self.n, self.uv, self.c, self.layer, self.t, self.count = [], [], [], [], [], [], 0
        self.stack = [(np.eye(3), np.zeros(3))]
        self.solids, self.lights, self.places = [], [], {}

    @contextmanager
    def at(self, x=0, y=0, z=0, yaw=0.0, basis=None):
        r, o = self.stack[-1]
        b = turn(math.radians(yaw)) if basis is None else np.asarray(basis, float)
        self.stack.append((r @ b, o + r @ np.array([x, y, z], float)))

        try:
            yield self
        finally:
            self.stack.pop()

    def world(self, p):
        r, o = self.stack[-1]

        return np.asarray(p, float) @ r.T + o

    def push(self, pts, uv, layer, col, normals=None):
        q = self.world(pts)
        r = self.stack[-1][0]

        if normals is None:
            n = np.cross(q[1] - q[0], q[2] - q[0])
            n = np.cross(q[2] - q[0], q[3] - q[0]) if np.linalg.norm(n) < 1e-10 and len(q) > 3 else n
            n = np.tile(unit(n), (len(q), 1))
        else:
            n = np.array([unit(r @ np.asarray(v, float)) for v in normals])

        self.p.append(q)
        self.n.append(n)
        self.uv.append(np.asarray(uv, float))
        self.c.append(np.tile(tone(col), (len(q), 1)))
        self.layer += [layer] * len(q)
        self.t.append(np.array([[self.count, self.count + i, self.count + i + 1] for i in range(1, len(q) - 1)]))
        self.count += len(q)

    def pic(self, pts, name, col=1.0, normals=None, flip=False):
        c = self.world(pts).mean(0)
        flip = flip or (name.startswith("win") and int(abs(c[0] * 1.7 + c[1] * 2.3 + c[2] * 1.1)) % 2 == 1)
        layer, x, y, w, h = PICS[name]
        i = 4
        a, b, c, d = (x + i) / 1024, (y + i) / 1024, (x + w - i) / 1024, (y + h - i) / 1024
        a, c = (c, a) if flip else (a, c)
        self.push(pts, [(a, d), (c, d), (c, b), (a, b)], layer, col, normals)

    def sign(self, pts, name, col=1.0):
        from signs import PLACE

        layer, x, y = PLACE[name]
        e = 0.004
        self.push(pts, [(x / 2 + e, y / 2 + 0.5 - e), (x / 2 + 0.5 - e, y / 2 + 0.5 - e), (x / 2 + 0.5 - e, y / 2 + e), (x / 2 + e, y / 2 + e)], layer, col)

    def bills(self, pts, name, col=1.0):
        x, y, w, h = BILLS[name]
        i = 3
        a, b, c, d = (x + i) / 1024, (y + i) / 1024, (x + w - i) / 1024, (y + h - i) / 1024
        self.push(pts, [(a, d), (c, d), (c, b), (a, b)], 30, col)

    def poly(self, pts, name, col=1.0, off=None, size=METRES, spin=False):
        p = np.asarray(pts, float)
        n = np.cross(p[1] - p[0], p[2] - p[0])
        n = unit(np.cross(p[2] - p[0], p[3] - p[0]) if np.linalg.norm(n) < 1e-10 and len(p) > 3 else n)
        u = np.array([1.0, 0, 0]) if abs(n[1]) > 0.9 else unit(np.cross([0, 1, 0], n))
        v = np.cross(n, u)
        a, b = p @ u, p @ v

        if spin:
            a, b = b, a

        o = off or (0, 0)
        self.push(p, np.stack([(a + o[0]) / size, -(b + o[1]) / size], 1), LAYER[name], col)

    def grid(self, o, u, v, w, h, name, col=1.0, off=(0, 0), us=(), vs=(), size=METRES, spin=False):
        o, u, v = (np.asarray(k, float) for k in (o, u, v))
        xs = sorted({0.0, float(w)} | {float(k) for k in us if 0.02 < k < w - 0.02})
        ys = sorted({0.0, float(h)} | {float(k) for k in vs if 0.02 < k < h - 0.02})

        for a, b in zip(xs, xs[1:]):
            for c, d in zip(ys, ys[1:]):
                uv = [((i + off[0]) / size, -(j + off[1]) / size) for i, j in ((a, c), (b, c), (b, d), (a, d))]
                uv = [(-j, -i) for i, j in uv] if spin else uv
                self.push([o + u * i + v * j for i, j in ((a, c), (b, c), (b, d), (a, d))], uv, LAYER[name], col)

    def box(self, x0, y0, z0, x1, y1, z1, name="paint", col=1.0, b=0.0, skip="", size=METRES, spin=False, edge=1.28, faces=None, cuts=()):
        b = min(b, (x1 - x0) * 0.3, (y1 - y0) * 0.3, (z1 - z0) * 0.3) if self.q >= 3 else 0.0
        off = ((x0 * 1.7 + z0 * 0.9) % METRES, (y0 + x0 * 0.31) % METRES)
        s = {
            "f": ((x0, y0, z1), (1, 0, 0), (0, 1, 0), x1 - x0, y1 - y0),
            "b": ((x1, y0, z0), (-1, 0, 0), (0, 1, 0), x1 - x0, y1 - y0),
            "r": ((x1, y0, z1), (0, 0, -1), (0, 1, 0), z1 - z0, y1 - y0),
            "l": ((x0, y0, z0), (0, 0, 1), (0, 1, 0), z1 - z0, y1 - y0),
            "t": ((x0, y1, z1), (1, 0, 0), (0, 0, -1), x1 - x0, z1 - z0),
            "d": ((x0, y0, z0), (1, 0, 0), (0, 0, 1), x1 - x0, z1 - z0),
        }

        for k, (o, u, v, w, h) in s.items():
            if k in skip:
                continue

            o, u, v = (np.array(a, float) for a in (o, u, v))
            left, right, low, high = (0.0 if e in skip else b for e in {"f": "lrdt", "b": "rldt", "r": "fbdt", "l": "bfdt", "t": "lrfb", "d": "lrbf"}[k])
            o, w, h = o + u * left + v * low, w - left - right, h - low - high
            f = (faces or {}).get(k)

            if f and f in PICS:
                self.pic([o, o + u * w, o + u * w + v * h, o + v * h], f, col)
            else:
                self.grid(o, u, v, w, h, f or name, col, off, size=size, spin=spin, vs=cuts if k in "fbrl" else ())

        if b > 0:
            self.bevel((x0, y0, z0), (x1, y1, z1), b, name, tone(col, edge), skip)

    def bevel(self, lo, hi, b, name, col, skip):
        lo, hi = np.array(lo, float), np.array(hi, float)
        side = {(2, 1): "f", (2, 0): "b", (0, 1): "r", (0, 0): "l", (1, 1): "t", (1, 0): "d"}
        layer = LAYER[name]

        for ax in range(3):
            i, j = (ax + 1) % 3, (ax + 2) % 3

            for si in (0, 1):
                for sj in (0, 1):
                    if side[(i, si)] in skip or side[(j, sj)] in skip:
                        continue

                    pts = []

                    for end, first in ((0, 1), (1, 1), (1, 0), (0, 0)):
                        p = np.zeros(3)
                        p[ax] = hi[ax] - (0 if side[(ax, 1)] in skip else b) if end else lo[ax] + (0 if side[(ax, 0)] in skip else b)
                        p[i] = (hi[i] if si else lo[i]) - (0 if first else b) * (1 if si else -1)
                        p[j] = (hi[j] if sj else lo[j]) - (b if first else 0) * (1 if sj else -1)
                        pts.append(p)

                    out = np.zeros(3)
                    out[i], out[j] = 1 if si else -1, 1 if sj else -1
                    flip = np.dot(np.cross(pts[1] - pts[0], pts[2] - pts[0]), out) < 0
                    run = (hi[ax] - lo[ax]) / METRES
                    uv = [(0.21, 0.30), (0.21 + run, 0.30), (0.21 + run, 0.30 + b / METRES), (0.21, 0.30 + b / METRES)]
                    self.push(pts[::-1] if flip else pts, uv[::-1] if flip else uv, layer, col)

        for sx in (0, 1):
            for sy in (0, 1):
                for sz in (0, 1):
                    if side[(0, sx)] in skip or side[(1, sy)] in skip or side[(2, sz)] in skip:
                        continue

                    c = np.array([hi[0] if sx else lo[0], hi[1] if sy else lo[1], hi[2] if sz else lo[2]])
                    g = np.array([1 if sx else -1, 1 if sy else -1, 1 if sz else -1], float)
                    pts = [c - g * b * (1 - np.eye(3)[a]) for a in range(3)]
                    pts = pts[::-1] if np.dot(np.cross(pts[1] - pts[0], pts[2] - pts[0]), g) < 0 else pts
                    self.push(pts, [(0.2, 0.3), (0.21, 0.3), (0.21, 0.31)], layer, col)

    def slab(self, ring, z0, z1, name, col=1.0, front=True, back=False, edge=None, sides=True, size=METRES, b=0.0):
        ring = [tuple(p) for p in ring]
        b = b if self.q >= 3 else 0.0

        if self.q < 3 and front and not back and z1 - z0 < 0.09:
            self.poly([(x, y, z0 + 0.02) for x, y in ring], name, tone(col, 1.06), size=size)

            return

        inner = inset(ring, b) if b else ring

        if front:
            self.poly([(x, y, z1) for x, y in inner], name, col, size=size)

        if back:
            self.poly([(x, y, z0) for x, y in ring[::-1]], name, col, size=size)

        for (p, q), (i, j) in zip(zip(ring, ring[1:] + ring[:1]), zip(inner, inner[1:] + inner[:1])):
            if sides:
                self.poly([(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1 - b), (p[0], p[1], z1 - b)], name, edge if edge is not None else col, size=size)

            if b:
                self.poly([(p[0], p[1], z1 - b), (q[0], q[1], z1 - b), (j[0], j[1], z1), (i[0], i[1], z1)], name, tone(col, 1.3), size=size)

    def frame(self, x, y, w, h, t, z0, z1, deep, cut=0.0, name="paint", col="steel", inside=None, corners="tl br"):
        inner = cutrect(x, y, w, h, cut, corners)
        outer = cutrect(x - t, y - t, w + 2 * t, h + 2 * t, cut, corners)
        b = min(0.025, t * 0.3) if self.q >= 3 else 0.0
        mid_o, mid_i = inset(outer, b), inset(inner, -b)

        for k in range(len(inner)):
            j = (k + 1) % len(inner)

            def strip(a, za, c, zc, col2):
                self.poly([(*a[k], za), (*a[j], za), (*c[j], zc), (*c[k], zc)], name, col2)

            strip(outer, z0, outer, z1 - b, col)

            if b:
                strip(outer, z1 - b, mid_o, z1, tone(col, 1.35))
                strip(mid_i, z1, inner, z1 - b, tone(col, 1.2))

            strip(mid_o, z1, mid_i, z1, col)
            strip(inner, z1 - b, inner, deep, inside if inside is not None else tone(col, 0.72))

    def tube(self, pts, r, n, name="pipe", col=1.0, caps=False, light=None, closed=False):
        pts = [np.array(p, float) for p in pts]
        rings, dirs, last, run = [], [], None, [0.0]

        for i, p in enumerate(pts):
            a = pts[i - 1] if i or closed else None
            c = pts[(i + 1) % len(pts)] if i + 1 < len(pts) or closed else None
            d = unit((unit(c - p) if c is not None else 0) + (unit(p - a) if a is not None else 0))
            flat = light is not None and abs(d[2]) < 0.5
            ref = last if last is not None else (np.array([0, 1.0, 0]) if abs(d[1]) < 0.9 and not flat else np.array([0, 0, 1.0]))
            s = unit(ref - d * np.dot(ref, d))
            last = s
            t = np.cross(d, s)
            k = 1 / max(0.6, abs(np.dot(d, unit(c - p)))) if a is not None and c is not None else 1.0
            ph = math.pi / n
            v = [s * math.cos(2 * math.pi * j / n + ph) + t * math.sin(2 * math.pi * j / n + ph) for j in range(n)]
            rings.append([p + e * r * k for e in v])
            dirs.append(v)

            if i:
                run.append(run[-1] + np.linalg.norm(p - pts[i - 1]))

        loop = list(range(len(pts) - 1)) + ([len(pts) - 1] if closed else [])

        for i in loop:
            m = (i + 1) % len(pts)
            r0, r1 = run[i], run[i] + np.linalg.norm(pts[m] - pts[i])

            for j in range(n):
                g = (j + 1) % n

                if light is None:
                    v0, v1 = j / n, (j + 1) / n
                    uv = [(v0, r0 / METRES), (v1, r0 / METRES), (v1, r1 / METRES), (v0, r1 / METRES)]
                    layer = LAYER[name]
                else:
                    y = (LIGHTS.index(light) + 0.5) / 8
                    e = [0.030 * math.cos(2 * math.pi * k / n) for k in (j, j + 1)]
                    uv = [(r0, y + e[0]), (r0, y + e[1]), (r1, y + e[1]), (r1, y + e[0])]
                    layer = 25

                self.push([rings[i][j], rings[i][g], rings[m][g], rings[m][j]], uv, layer, col, [dirs[i][j], dirs[i][g], dirs[m][g], dirs[m][j]])

        if caps and not closed:
            for ring in (rings[0][::-1], rings[-1]):
                uv = [(0.5 + 0.03 * math.cos(2 * math.pi * k / n), ((LIGHTS.index(light) + 0.5) / 8 if light else 0.5) + 0.02 * math.sin(2 * math.pi * k / n)) for k in range(n)]
                self.push(ring, uv, 25 if light else LAYER[name], col)

    def lathe(self, prof, n, name="paint", col=1.0, x=0.0, z=0.0, light=None, smooth=True, flat=0.0):
        rings = [[np.array([x + r * math.sin(2 * math.pi * (j + flat) / n), y, z + r * math.cos(2 * math.pi * (j + flat) / n)]) for j in range(n)] for r, y in prof]
        run = 0.0
        big = max(r for r, _ in prof)

        for i, (a, b) in enumerate(zip(prof, prof[1:])):
            step = math.dist(a, b)
            s = unit([b[1] - a[1], a[0] - b[0]])

            for j in range(n):
                m = (j + 1) % n
                nn = [np.array([s[0] * math.sin(2 * math.pi * (k + flat) / n), s[1], s[0] * math.cos(2 * math.pi * (k + flat) / n)]) for k in (j, j + 1, j + 1, j)]
                pts = [rings[i][j], rings[i][m], rings[i + 1][m], rings[i + 1][j]]
                per = 2 * math.pi * big / n / METRES

                if light:
                    y = (LIGHTS.index(light) + 0.5) / 8
                    uv = [(j * per, y + 0.02), ((j + 1) * per, y + 0.02), ((j + 1) * per, y - 0.02), (j * per, y - 0.02)]
                else:
                    uv = [(j * per, -run / METRES), ((j + 1) * per, -run / METRES), ((j + 1) * per, -(run + step) / METRES), (j * per, -(run + step) / METRES)]

                keep = [k for k in range(4) if not (k in (1,) and a[0] < 1e-6) and not (k in (2,) and b[0] < 1e-6)]
                self.push([pts[k] for k in keep], [uv[k] for k in keep], 25 if light else LAYER[name], col, [nn[k] for k in keep] if smooth else None)

            run += step

    def bar(self, a, b, w, h, name="paint", col=1.0, bev=0.0, skip=""):
        a, b = np.array(a, float), np.array(b, float)
        x = unit(b - a)
        up = np.array([0, 1.0, 0]) if abs(x[1]) < 0.98 else np.array([0, 0, 1.0])
        z = unit(np.cross(x, up))
        y = np.cross(z, x)

        with self.at(*a, basis=np.stack([x, y, z], 1)):
            self.box(0, -h / 2, -w / 2, np.linalg.norm(b - a), h / 2, w / 2, name, col, bev, skip)

    def strip(self, a, b, w, light, normal=(0, 0, 1), col=1.0, lift=0.0):
        a, b, n = (np.array(k, float) for k in (a, b, normal))
        x = unit(b - a)
        y = unit(np.cross(n, x)) * w / 2
        a, b = a + unit(n) * lift, b + unit(n) * lift
        row, run = LIGHTS.index(light), np.linalg.norm(b - a) / 1.0
        v0, v1 = (row + 0.94) / 8, (row + 0.06) / 8
        self.push([a - y, b - y, b + y, a + y], [(0.03, v0), (0.03 + run, v0), (0.03 + run, v1), (0.03, v1)], 25, col)

    def bolts(self, pts, r=0.022, d=0.014, col="grey", axis="z"):
        if self.q < 3:
            return

        for p in pts:
            basis = np.eye(3) if axis == "z" else (np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float).T if axis == "x" else np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float).T)

            with self.at(*p, basis=basis):
                ring = [(r * math.cos(k * math.pi / 3), r * math.sin(k * math.pi / 3)) for k in range(6)]
                self.slab(ring, 0, d, "paint", col)

    def solid(self, x0, y0, z0, x1, y1, z1, kind="box"):
        c = self.world([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
        self.solids.append((kind, *np.round(c.min(0), 2).tolist(), *np.round(c.max(0), 2).tolist()))

    def light(self, pos, colour, w, h, power=1.0):
        self.lights.append((tuple(np.round(self.world([pos])[0], 2).tolist()), colour, w, h, power))

    def arrays(self):
        return (*(np.concatenate(k) for k in (self.p, self.n, self.uv, self.c)), np.array(self.layer), np.concatenate(self.t))


def cutrect(x, y, w, h, cut, corners="tl br"):
    c = corners.split()
    out = []
    out += [(x, y + cut), (x + cut, y)] if "bl" in c and cut else [(x, y)]
    out += [(x + w - cut, y), (x + w, y + cut)] if "br" in c and cut else [(x + w, y)]
    out += [(x + w, y + h - cut), (x + w - cut, y + h)] if "tr" in c and cut else [(x + w, y + h)]
    out += [(x + cut, y + h), (x, y + h - cut)] if "tl" in c and cut else [(x, y + h)]

    return out


def inset(ring, d):
    if not d:
        return list(ring)

    out = []

    for k, p in enumerate(ring):
        a, c = np.array(ring[k - 1]), np.array(ring[(k + 1) % len(ring)])
        p = np.array(p)
        e, f = unit(p - a), unit(c - p)
        n, m = np.array([-e[1], e[0]]), np.array([-f[1], f[0]])
        s = n + m
        out.append(tuple(p + s * d / max(0.2, 1 + np.dot(n, m))))

    return out


def octagon(w, d, c):
    a, b = w / 2, d / 2

    return [(-a + c, b), (a - c, b), (a, b - c), (a, -b + c), (a - c, -b), (-a + c, -b), (-a, -b + c), (-a, b - c)]


def prism(m, ring, y0, y1, name, col=1.0, top=True, bottom=False, topname=None, topcol=None, size=METRES, vs=(), run=0.0):
    ring = [np.array([x, 0, z], float) for x, z in ring]

    for a, b in zip(ring, ring[1:] + ring[:1]):
        w = np.linalg.norm(b - a)
        m.grid(a + [0, y0, 0], (b - a) / w, (0, 1, 0), w, y1 - y0, name, col, (run, y0), vs=vs, size=size)
        run += w

    if top:
        m.poly([p + [0, y1, 0] for p in ring], topname or name, col if topcol is None else topcol)

    if bottom:
        m.poly([p + [0, y0, 0] for p in ring[::-1]], topname or name, col if topcol is None else topcol)


def wall(m, x0, y0, w, h, name, col=1.0, holes=(), z=0.0, us=(), vs=(), back=False, size=METRES):
    xs = sorted({x0, x0 + w} | {k for a, _, c, _ in holes for k in (a, a + c)} | {k for k in us if x0 < k < x0 + w})
    old = m.stack[-1]

    if back:
        m.stack[-1] = (old[0] @ turn(math.pi), old[1] + old[0] @ np.array([0, 0, 2 * z]))
        xs = sorted(-x for x in xs)
        holes = [(-a - c, b, c, d) for a, b, c, d in holes]

    for a, b in zip(xs, xs[1:]):
        mid, y = (a + b) / 2, y0
        gaps = sorted((v, v + d) for u, v, c, d in holes if u < mid < u + c)

        for lo, hi in gaps + [(y0 + h, y0 + h)]:
            if lo - y > 1e-4:
                m.grid((a, y, z), (1, 0, 0), (0, 1, 0), b - a, lo - y, name, col, (a, y), vs=[k - y for k in vs], size=size)

            y = hi

    m.stack[-1] = old
