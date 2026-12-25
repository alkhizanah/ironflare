import math

import numpy as np

from shape import SHEET

FRAME = (24, 26, 30)
SASH = (34, 36, 41)
RAIL = (27, 29, 33)
GLASS = (54, 74, 100)
STEEL = (92, 96, 100)
WHITE = (182, 179, 169)
SHADE = (132, 130, 123)
DARK = (14, 15, 17)
CONCRETE = (92, 90, 84)
TILE = (44, 47, 54)
WOOD = (74, 50, 35)
T = 0.25
QUALITY = {"level": 0}


def tone(rgb, f):
    return tuple(c * f for c in rgb)


def spread(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)] if n > 1 else [(a + b) / 2]


def streaks(m, along, down, h):
    return np.stack([along / 2.4 + m.rng.uniform(0, 1), np.clip(down / max(h, 2.4), 0, 1) * 0.985 + 0.006], 1)


def wall(m, w, h, holes, rgb, code=4, cell=1.1, thick=T, corners=True):
    xs, zs = {-w / 2, w / 2}, {0.0, h}
    for x, z, a, b in holes:
        xs |= {x - a / 2, x + a / 2}
        zs |= {z, z + b}
    if QUALITY["level"] == 0:
        for x, z, a, b in holes:
            if z >= 0.3:
                xs |= {v for e in (x - a / 2, x + a / 2) for v in (e - 0.13, e - 0.055, e + 0.055, e + 0.13) if -w / 2 + 0.05 < v < w / 2 - 0.05}
                zs |= {v for v in (z - 0.65,) if v > 0.05}
        for reach in (0.09, 0.32):
            for vals, top, spans in ((xs, w / 2, [(x - a / 2, x + a / 2) for x, z, a, b in holes]), (zs, h, [(z, z + b) for x, z, a, b in holes])):
                low = -w / 2 if vals is xs else 0.0
                for v in [low + reach, top - reach] + [e for lo, hi in spans for e in (lo - reach, hi + reach)]:
                    if low + 0.05 < v < top - 0.05 and all(abs(v - o) > 0.05 for o in vals):
                        vals.add(v)
    def fill(vals):
        vals = sorted(v for v in vals)
        out = [vals[0]]
        for v in vals[1:]:
            if v - out[-1] < 1e-4:
                continue
            n = max(1, math.ceil((v - out[-1]) / cell))
            base = out[-1]
            out += [base + (v - base) * (i + 1) / n for i in range(n)]
        return np.array(out)
    xs, zs = fill(xs), fill(zs)
    P = np.stack(np.meshgrid(xs, zs, indexing="ij"), -1).reshape(-1, 2)
    P = np.stack([P[:, 0], np.zeros(len(P)), P[:, 1]], 1)
    F = []
    for i in range(len(xs) - 1):
        for k in range(len(zs) - 1):
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[k] + zs[k + 1]) / 2
            if any(abs(cx - x) < a / 2 and z < cz < z + b for x, z, a, b in holes):
                continue
            a, b = i * len(zs) + k, (i + 1) * len(zs) + k
            F += [(a, b, b + 1), (a, b + 1, a + 1)]
    f = np.ones(len(P))
    ground = m.stack[-1][1][2] < 0.3
    for x, z, a, b in holes:
        if z < 0.3:
            continue
        fall = np.clip(1 - (z - P[:, 2]) / 1.05, 0, 1) * (P[:, 2] <= z + 1e-6)
        ends = np.exp(-((P[:, 0] - x + a / 2) / 0.075) ** 2) + np.exp(-((P[:, 0] - x - a / 2) / 0.075) ** 2)
        inside = np.abs(P[:, 0] - x) < a / 2
        f *= 1 - fall ** 1.4 * (0.24 * ends + 0.07 * inside)
    f *= 1 - 0.09 * np.clip(1 - (h - P[:, 2]) / 0.34, 0, 1)
    if ground:
        f *= 1 - 0.24 * np.clip(1 - P[:, 2] / 0.42, 0, 1)
    C = np.array(rgb, float) * (f[:, None] ** np.array((1.0, 1.05, 1.16)))
    m.add(P, [(0, -1, 0)] * len(P), F, C, code, streaks(m, P[:, 0], h - P[:, 2], h) if code in (4, 45) else None)
    e = 0.0
    for x, z, a, b in holes:
        l, r, t = x - a / 2, x + a / 2, z + b
        for pts, n in (
            ([(l, e, z), (l, thick, z), (l, thick, t), (l, e, t)], (1, 0, 0)),
            ([(r, e, z), (r, thick, z), (r, thick, t), (r, e, t)], (-1, 0, 0)),
            ([(l, e, t), (r, e, t), (r, thick, t), (l, thick, t)], (0, 0, -1)),
            ([(l, e, z), (r, e, z), (r, thick, z), (l, thick, z)], (0, 0, 1)),
        ):
            m.quad(pts, n, tone(rgb, 0.93), code)


def pane(m, x0, x1, z0, z1, y, left, tint=1.0):
    u0, u1 = (0.05, 0.47) if left else (0.53, 0.95)
    m.quad([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], (0, -1, 0), tone(GLASS, tint), 37, [(u0, 0.86), (u1, 0.86), (u1, 0.05), (u0, 0.05)])


def sash(m, x0, x1, z0, z1, y, left, bar=0.042, rows=1, lite=False):
    d = 0.03
    drop = "+y" if lite else "+y"
    m.box((x0, x0 + bar), (y, y + d), (z0, z1), SASH, 30, 0.006, drop)
    m.box((x1 - bar, x1), (y, y + d), (z0, z1), SASH, 30, 0.006, drop)
    m.box((x0 + bar, x1 - bar), (y, y + d), (z0, z0 + bar * 1.35), SASH, 30, 0.006, drop + " -x +x")
    m.box((x0 + bar, x1 - bar), (y, y + d), (z1 - bar, z1), SASH, 30, 0.006, drop + " -x +x")
    for i in range(1, rows):
        z = z0 + (z1 - z0) * i / rows
        m.box((x0 + bar, x1 - bar), (y + 0.004, y + d), (z - 0.012, z + 0.012), SASH, 30, 0.004, drop + " -x +x")
    pane(m, x0 + bar - 0.004, x1 - bar + 0.004, z0 + bar, z1 - bar + 0.004, y + 0.018, left)
    if not lite:
        x = x1 - bar / 2 if left else x0 + bar / 2
        z = z0 + (z1 - z0) * 0.47
        m.box((x - 0.009, x + 0.009), (y - 0.012, y + 0.002), (z - 0.05, z + 0.05), DARK, 30, 0.004, "+y")


def window(m, w, h, rail=False, panes=2, screen=False, face=0.05, lite=False):
    f = 0.045
    y = face
    for x0, x1, dr in ((-w / 2, -w / 2 + f, "+y -x"), (w / 2 - f, w / 2, "+y +x")):
        m.box((x0, x1), (y, y + 0.1), (0, h), FRAME, 30, 0.007, dr)
    m.box((-w / 2 + f, w / 2 - f), (y, y + 0.1), (h - f, h), FRAME, 30, 0.007, "+y +z -x +x")
    m.box((-w / 2 + f, w / 2 - f), (y, y + 0.1), (0, f), FRAME, 30, 0.007, "+y -z -x +x")
    if not lite:
        m.box((-w / 2 + f, w / 2 - f), (y + 0.048, y + 0.055), (f, f + 0.014), STEEL, 30, 0, "+y -z -x +x")
    inner = w - 2 * f
    pw = inner / panes
    for i in range(panes):
        x0 = -w / 2 + f + pw * i - (0.02 if i else 0)
        x1 = -w / 2 + f + pw * (i + 1) + (0.02 if i < panes - 1 else 0)
        sash(m, x0, x1, f, h - f, y + (0.022 if i % 2 else 0.058), i % 2 == 0, lite=lite)
    s = w / 2 + 0.06
    P = [(-s, 0.05), (-s, -0.085)], [(s, 0.05), (s, -0.085)]
    m.quad([(-s, 0.06, 0.0), (s, 0.06, 0.0), (s, -0.09, -0.022), (-s, -0.09, -0.022)], (0, -0.15, 1), FRAME, 30)
    m.box((-s, s), (-0.095, 0.0), (-0.055, -0.022), FRAME, 30, 0.006, "+y")
    if not lite:
        m.box((-s + 0.02, s - 0.02), (-0.03, 0.0), (-0.075, -0.055), tone(FRAME, 0.8), 30, 0.004, "+y +z")
    if screen:
        m.box((-w / 2 - 0.05, w / 2 + 0.05), (-0.14, 0.02), (h + 0.02, h + 0.15), RAIL, 30, 0.014, "+y")
        if not lite:
            for x in (-w / 2 - 0.02, w / 2 + 0.02):
                m.box((x - 0.018, x + 0.018), (-0.05, 0.02), (0.0, h + 0.03), RAIL, 30, 0.005, "+y")
            m.box((-w / 2 - 0.03, w / 2 + 0.03), (-0.15, -0.135), (h + 0.035, h + 0.055), tone(RAIL, 1.5), 30, 0.003, "+y")
    if rail:
        guard(m, -w / 2 - 0.02, w / 2 + 0.02, h * 0.44, -0.14, lite)


def guard(m, x0, x1, h, y, lite=False):
    sides = 5 if lite else 7
    m.box((x0, x1), (y - 0.02, y + 0.02), (h - 0.016, h + 0.016), RAIL, 30, 0.007)
    m.box((x0, x1), (y - 0.013, y + 0.013), (0.055, 0.08), RAIL, 30, 0.005)
    n = max(3, int((x1 - x0) / 0.115))
    for x in spread(x0 + 0.03, x1 - 0.03, n + 1):
        m.tube([(x, y, 0.08), (x, y, h - 0.014)], 0.0085, RAIL, 30, sides, False)
    for x in (x0 + 0.012, x1 - 0.012):
        for z in (h, 0.068):
            m.box((x - 0.012, x + 0.012), (y, 0.0), (z - 0.012, z + 0.012), RAIL, 30, 0.004, "-y +y")
        if not lite:
            m.box((x - 0.03, x + 0.03), (-0.008, 0.0), (h - 0.05, h + 0.05), RAIL, 30, 0.003, "+y")


def door(m, w, h, rgb=WOOD, code=22, lite=False):
    f = 0.05
    for x0, x1 in ((-w / 2, -w / 2 + f), (w / 2 - f, w / 2)):
        m.box((x0, x1), (0.02, 0.14), (0, h), SASH, 30, 0.008, "+y")
    m.box((-w / 2 + f, w / 2 - f), (0.02, 0.14), (h - f, h), SASH, 30, 0.008, "+y -x +x")
    m.box((-w / 2, w / 2), (0.0, 0.2), (0, 0.022), STEEL, 30, 0.006, "+y -z")
    a, b = -w / 2 + f, w / 2 - f
    m.box((a, b), (0.09, 0.13), (0.022, h - f), rgb, code, 0.004, "+y")
    inset = 0.1
    for z0, z1 in ((0.16, h * 0.42), (h * 0.5, h - f - 0.13)):
        m.box((a + inset, b - inset), (0.082, 0.092), (z0, z1), tone(rgb, 0.84), code, 0.008, "+y")
        if not lite:
            for x0, x1, c0, c1 in ((a + inset - 0.018, a + inset, z0 - 0.018, z1 + 0.018), (b - inset, b - inset + 0.018, z0 - 0.018, z1 + 0.018), (a + inset, b - inset, z0 - 0.018, z0), (a + inset, b - inset, z1, z1 + 0.018)):
                m.box((x0, x1), (0.078, 0.092), (c0, c1), tone(rgb, 1.12), code, 0.004, "+y")
    x = b - 0.055
    m.box((x - 0.022, x + 0.022), (0.078, 0.09), (h * 0.43, h * 0.53), STEEL, 30, 0.004, "+y")
    m.tube([(x, 0.08, h * 0.49), (x, 0.045, h * 0.49), (x - 0.1, 0.045, h * 0.49)], 0.009, STEEL, 30, 6)
    if not lite:
        for z in (0.25, h * 0.5, h - 0.3):
            m.tube([(a + 0.004, 0.085, z), (a + 0.004, 0.085, z + 0.09)], 0.009, STEEL, 30, 6)


def shoplight(m, x, y, z):
    with m.at(x, y, z):
        m.box((-0.04, 0.04), (-0.02, 0), (-0.05, 0.05), RAIL, 30, 0.006, "+y")
        m.tube([(0, 0, 0), (0, -0.1, 0.05), (0, -0.16, 0.02)], 0.01, RAIL, 30, 6)
        with m.at(0, -0.17, -0.09):
            m.lathe([(0.075, 0), (0.07, 0.03), (0.03, 0.09), (0.018, 0.12), (0, 0.12)], RAIL, 30, 12)


def aircon(m, x, y, z, turn=0, w=0.8, h=0.56, d=0.3, lite=False, pipes=True, scale=1.0):
    with m.at(x, y, z, turn):
        front = -d / 2
        m.box((-w / 2, w / 2), (front, d / 2), (0.045, h), WHITE, 30, 0.018)
        m.box((-w / 2 - 0.006, w / 2 + 0.006), (front - 0.006, d / 2 + 0.006), (h - 0.045, h + 0.004), WHITE, 30, 0.012, "-z")
        for sx in (-1, 1):
            m.box((sx * w * 0.34 - 0.03, sx * w * 0.34 + 0.03), (front - 0.02, d / 2), (0, 0.05), SHADE, 30, 0.006)
        cx, cz, r = w * 0.16, h * 0.53, h * 0.37
        seg = 18 if lite else 28
        ang = np.arange(seg + 1) * 2 * math.pi / seg
        def ring(rad, yy):
            return np.stack([cx + rad * np.cos(ang), np.full(seg + 1, yy), cz + rad * np.sin(ang)], 1)
        m.grid(np.stack([ring(r * 1.1, front - 0.0015), ring(r * 1.07, front - 0.014), ring(r * 1.0, front - 0.014), ring(r * 0.985, front - 0.002)]), tone(WHITE, 0.92), 30, flip=True)
        hub = np.stack([ring(r * 0.985, front - 0.002), ring(0.001, front - 0.002)])
        m.add(hub.reshape(-1, 3), [(0, -1, 0)] * (2 * seg + 2), [(i, i + 1, i + 1 + seg + 1) for i in range(seg)], DARK, 30)
        for i in range(3):
            a = i * 2 * math.pi / 3 + 0.4
            blade = []
            for t in spread(0.2, 0.92, 4):
                blade.append([(cx + r * t * math.cos(a + s * 0.42 + t * 0.35), front - 0.0045 - 0.004 * (s + 1), cz + r * t * math.sin(a + s * 0.42 + t * 0.35)) for s in (-1, 0, 1)])
            m.grid(blade, (52, 54, 58), 30, flip=True)
        rings = 4 if lite else 7
        for i in range(1, rings + 1):
            rad = r * i / (rings + 0.35)
            a, b = ring(rad - 0.0035, front - 0.0165), ring(rad + 0.0035, front - 0.0165)
            m.grid(np.stack([ring(rad - 0.0045, front - 0.011), a, b, ring(rad + 0.0045, front - 0.011)]), tone(WHITE, 0.86), 30, flip=False)
        m.add(np.concatenate([[(cx, front - 0.021, cz)], ring(0.042, front - 0.0185)]), [(0, -1, 0)] * (seg + 2), [(0, i + 1, i + 2) for i in range(seg)], WHITE, 30)
        for i in range(4 if lite else 8):
            a = i * math.pi / (2 if lite else 4) + 0.2
            c, s = math.cos(a), math.sin(a)
            o = np.array([-s, 0, c]) * 0.004
            p, q = np.array([cx + 0.04 * c, front - 0.018, cz + 0.04 * s]), np.array([cx + r * 1.02 * c, front - 0.016, cz + r * 1.02 * s])
            m.quad([p - o, q - o, q + o, p + o], (0, -1, 0), tone(WHITE, 0.86), 30)
        px0, px1 = -w * 0.46, -w * 0.33
        m.box((px0, px1), (front - 0.006, front + 0.01), (h * 0.14, h * 0.86), tone(WHITE, 0.94), 30, 0.004, "+y")
        if not lite:
            for i in range(9):
                z0 = h * 0.2 + i * h * 0.065
                m.quad([(px0 + 0.014, front - 0.0125, z0), (px1 - 0.014, front - 0.0125, z0), (px1 - 0.014, front - 0.0065, z0 + 0.018), (px0 + 0.014, front - 0.0065, z0 + 0.018)], (0, -1, 0.35), SHADE, 30)
            for i in range(11):
                z0 = h * 0.16 + i * h * 0.066
                for sx in (-1, 1):
                    xx = sx * (w / 2 + 0.0005)
                    m.quad([(xx + sx * 0.007, front + 0.04, z0), (xx + sx * 0.007, d / 2 - 0.05, z0), (xx, d / 2 - 0.05, z0 + 0.02), (xx, front + 0.04, z0 + 0.02)], (sx, 0, 0.3), SHADE, 30)
        if pipes:
            sx = w / 2
            m.box((sx, sx + 0.035), (0.0, 0.1), (0.1, 0.24), tone(WHITE, 0.8), 30, 0.006, "-x")
            for k, yy in enumerate((0.03, 0.07)):
                m.tube([(sx + 0.03, yy, 0.15 + k * 0.05), (sx + 0.06, yy, 0.15 + k * 0.05), (sx + 0.075, yy + 0.02, 0.2 + k * 0.05), (sx + 0.075, d / 2 - 0.01, h * 0.8 + k * 0.03)], 0.013, tone(WHITE, 0.72), 30, 6)


def bracket(m, x, y, z, reach):
    m.tube([(x, y, z), (x, y + reach, z)], 0.012, RAIL, 30, 5)
    m.tube([(x, y + 0.02, z), (x, y + reach, z - reach * 0.8)], 0.01, RAIL, 30, 5)


def pipe(m, x, y, z0, z1, r=0.035, rgb=STEEL, hopper=True):
    m.tube([(x, y, z0 + 0.12), (x, y, z1 - 0.1)], r, rgb, 30, 9, False)
    m.tube([(x, y, z0 + 0.16), (x, y, z0 + 0.09), (x, y - 0.05, z0 + 0.03), (x, y - 0.1, z0 + 0.02)], r, rgb, 30, 9)
    n = max(2, int((z1 - z0) / 1.3))
    for z in spread(z0 + 0.5, z1 - 0.35, n):
        m.tube([(x, y, z), (x, y, z + 0.035)], r + 0.009, tone(rgb, 0.8), 30, 9)
        m.box((x - 0.012, x + 0.012), (y, y + 0.06), (z + 0.006, z + 0.03), tone(rgb, 0.7), 30, 0.003, "+y -y")
    if hopper:
        m.box((x - 0.09, x + 0.09), (y - 0.055, y + 0.055), (z1 - 0.13, z1), rgb, 30, 0.012)


def meter(m, x, y, z):
    with m.at(x, y, z):
        m.box((-0.15, 0.15), (-0.12, 0), (0, 0.4), (110, 113, 114), 30, 0.014, "+y")
        m.box((-0.11, 0.11), (-0.128, -0.115), (0.17, 0.36), (70, 73, 76), 30, 0.008, "+y")
        with m.at(0, -0.128, 0.265, 0, 90):
            m.lathe([(0.075, 0), (0.075, 0.018), (0.062, 0.026), (0, 0.028)], (130, 138, 140), 30, 16)
        m.tube([(-0.08, -0.05, 0), (-0.08, -0.05, -0.35), (-0.08, 0.0, -0.4)], 0.014, STEEL, 30, 7, False)
        m.tube([(0.06, -0.05, 0.4), (0.06, -0.05, 0.95), (0.06, 0.0, 1.0)], 0.014, STEEL, 30, 7, False)


def vent(m, x, z, r=0.075):
    with m.at(x, 0, z, 0, 90):
        m.lathe([(r * 1.25, 0), (r * 1.25, 0.012), (r, 0.02), (r, 0.07)], STEEL, 30, 14)
    a = [i * math.pi / 8 for i in range(9)]
    m.grid([[(x + r * 1.04 * math.cos(t), y, z + r * 1.04 * math.sin(t)) for t in a] for y in (-0.02, -0.085)], STEEL, 30, flip=True)
    m.add([(x, -0.03, z)] + [(x + r * math.cos(i * math.pi / 7), -0.03, z + r * math.sin(i * math.pi / 7)) for i in range(15)], [(0, -1, 0)] * 16, [(0, i, i + 1) for i in range(1, 15)], DARK, 30)


def band(m, w, d, z, rgb, h=0.2, out=0.08, code=4):
    for turn, a, b in ((0, w, d), (180, w, d), (90, d, w), (-90, d, w)):
        with m.at(0, 0, z, turn):
            y = -b / 2
            s = a / 2 + out
            prof = [(0.0, 0.0), (-out * 0.45, 0.0), (-out * 0.62, h * 0.16), (-out * 0.62, h * 0.6), (-out, h * 0.72), (-out, h * 0.94), (-out * 0.86, h), (0.0, h + 0.02)]
            for (y0, z0), (y1, z1) in zip(prof[:-1], prof[1:]):
                e0, e1 = a / 2 - y0, a / 2 - y1
                n = (0, -(z1 - z0), (y1 - y0))
                if abs(n[1]) + abs(n[2]) < 1e-6:
                    continue
                n = (0, -(z1 - z0), (y1 - y0)) if z1 > z0 else (0, 0, -1) if z0 < h * 0.5 else (0, 0, 1)
                cuts = max(1, int(a / 2.0))
                for i in range(cuts):
                    f0, f1 = i / cuts * 2 - 1, (i + 1) / cuts * 2 - 1
                    m.quad([(e0 * f0, y + y0, z0), (e0 * f1, y + y0, z0), (e1 * f1, y + y1, z1), (e1 * f0, y + y1, z1)], n, rgb, code)


def plinth(m, w, d, rgb=CONCRETE):
    m.box((-w / 2 - 0.05, w / 2 + 0.05), (-d / 2 - 0.05, d / 2 + 0.05), (-0.02, 0.16), rgb, 10, 0.02, "-z")


def slopes(m, w, half, z_top, z_eave, rgb=TILE, code=26, pitch=0.265, step=0.25, sides=(-1, 1), th=0.05, segs=7):
    run = math.hypot(half, z_top - z_eave)
    if QUALITY["level"]:
        for side in sides:
            with m.at(0, 0, z_top, 0 if side < 0 else 180):
                with m.at(0, 0, 0, 0, math.degrees(math.atan2(z_top - z_eave, half))):
                    n = max(2, round(w))
                    m.grid([[(-w / 2 + w * i / n, y, 0.03) for y in (0, -run / 2, -run)] for i in range(n + 1)], tone(rgb, 1.15), 3, [[((i * w / n) / (4 * pitch), v / (5 * step)) for v in (0, run / 2, run)] for i in range(n + 1)], flip=True)
        return
    rows = max(2, round(run / step))
    cols = max(3, round(w / pitch))
    pw, ph = w / cols, run / rows
    prof = []
    for i in range(segs + 1):
        t = i / segs
        prof.append((t, 0.042 * math.sin(min(t / 0.36, 1) * math.pi) ** 1.2 if t < 0.36 else -0.016 * math.sin((t - 0.36) / 0.64 * math.pi)))
    prof = np.array(prof)
    nx = -np.gradient(prof[:, 1], prof[:, 0] * pw)
    for side in sides:
        ang = math.degrees(math.atan2(z_top - z_eave, half))
        with m.at(0, 0, z_top, 0 if side < 0 else 180):
            with m.at(0, 0, 0, 0, ang):
                for r in range(rows):
                    y1, y0 = -r * ph + (0.02 if r else 0), -(r + 1) * ph
                    for c in range(cols):
                        x = -w / 2 + c * pw + prof[:, 0] * pw
                        j = m.rng.uniform(-0.003, 0.003)
                        tint = tone(rgb, m.rng.uniform(0.86, 1.16))
                        k = segs + 1
                        lo = np.stack([x, np.full(k, y0), prof[:, 1] + 0.034 + j], 1)
                        hi = np.stack([x, np.full(k, y1), prof[:, 1] + 0.004], 1)
                        lip = lo.copy()
                        lip[:, 2] -= 0.032
                        lip[:, 1] += 0.004
                        nose = lo.copy()
                        nose[:, 1] += 0.008
                        N = np.stack([nx, np.full(k, -0.12), np.ones(k)], 1)
                        i = np.arange(segs)
                        F = np.concatenate([np.stack([i, i + 1, i + 1 + k], 1), np.stack([i, i + 1 + k, i + k], 1)])
                        m.add(np.concatenate([lo, hi]), np.concatenate([N, N]), F, tint, code)
                        m.add(np.concatenate([lip, lo]), [(0, -1, 0.15)] * (2 * k), F, tone(tint, 0.7), code)
                for c in range(cols):
                    x = -w / 2 + (c + 0.18) * pw
                    a = np.arange(9) * 2 * math.pi / 8
                    y = -rows * ph
                    rim = np.stack([x + 0.046 * np.cos(a), np.full(9, y - 0.012), 0.04 + 0.046 * np.sin(a)], 1)
                    rim2 = rim + (0, 0.03, 0)
                    m.add(np.concatenate([[(x, y - 0.012, 0.04)], rim]), [(0, -1, 0)] * 10, [(0, i + 1, i + 2) for i in range(8)], rgb, code)
                    m.grid(np.stack([rim, rim2]), rgb, code, flip=False)


def gable(m, w, d, rise, z, overhang=0.3, wall_rgb=(140, 129, 111), wall_code=4, rgb=TILE, segs=7):
    half = d / 2 + overhang
    drop = overhang * rise / (d / 2)
    top, eave = z + rise, z - drop
    full = w + 0.04
    slopes(m, full, half - 0.02, top + 0.03, eave + 0.04, rgb, segs=segs)
    th = 0.09
    under = tone(rgb, 0.75)
    for s in (-1, 1):
        m.quad([(-full / 2, 0, top - th), (full / 2, 0, top - th), (full / 2, s * half, eave - th + 0.02), (-full / 2, s * half, eave - th + 0.02)], (0, s * 0.5, -1), (56, 40, 30), 22)
        m.box((-full / 2, full / 2), sorted((s * half, s * (half - 0.03))), (eave - th - 0.03, eave + 0.05), under, 26, 0.006)
        gutter = [(half + 0.012 + 0.05 * math.sin(a) + 0.045, eave - 0.03 - 0.05 * math.cos(a)) for a in [i * math.pi / 8 - math.pi / 2 for i in range(9)]]
        m.grid([[(x, s * y, zz) for y, zz in gutter] for x in (-full / 2, full / 2)], (46, 40, 36), 30, flip=s > 0)
        m.grid([[(x, s * (y if i in (0, 8) else half + 0.057 + (y - half - 0.057) * 0.86), zz + (0 if i in (0, 8) else 0.006)) for i, (y, zz) in enumerate(gutter)] for x in (-full / 2, full / 2)], (30, 26, 24), 30, flip=s < 0)
        for x in spread(-w / 2 + 0.3, w / 2 - 0.3, max(3, int(w / 0.8))):
            m.box((x - 0.01, x + 0.01), sorted((s * half, s * (half + 0.1))), (eave - 0.03, eave - 0.018), (40, 36, 33), 30, 0.002)
            m.box((x - 0.035, x + 0.035), sorted((s * d / 2, s * (half - 0.04))), (eave - th - 0.02, eave - 0.05), (62, 45, 34), 22, 0.006)
    n = max(3, round(full / 0.3))
    m.box((-full / 2 + 0.01, full / 2 - 0.01), (-0.1, 0.1), (top - 0.12, top + 0.15), tone(rgb, 0.7), 26, 0, "-z")
    for k, (hw, z0) in enumerate(((0.15, 0.03), (0.13, 0.065), (0.11, 0.1))):
        for i in range(n):
            a = -full / 2 + i * full / n
            m.box((a + 0.003, a + full / n - 0.003), (-hw, hw), (top + z0, top + z0 + 0.033), tone(rgb, m.rng.uniform(0.85, 1.1)), 26, 0.007, "-z")
    for i in range(n):
        a = -full / 2 + i * full / n
        arc = [(0.085 * math.cos(t), 0.08 * math.sin(t)) for t in [j * math.pi / 8 for j in range(9)]]
        m.grid([[(x, y * f, top + 0.128 + zz * f) for y, zz in arc] for x, f in ((a - 0.004, 1.09), (a + 0.05, 1.09), (a + 0.052, 1.0), (a + full / n + 0.01, 1.0))], tone(rgb, m.rng.uniform(0.95, 1.2)), 26, flip=True)
    for s in (-1, 1):
        x = s * full / 2
        m.box(sorted((x - s * 0.02, x + s * 0.07)), (-0.19, 0.19), (top - 0.06, top + 0.17), rgb, 26, 0.02)
        with m.at(x + s * 0.02, 0, top + 0.17, 0, 0, s * 90):
            m.lathe([(0, -0.06), (0.1, -0.06), (0.115, -0.045), (0.115, 0.045), (0.1, 0.06), (0, 0.06)], rgb, 26, 14)
        for q in (-1, 1):
            a, b = np.array([x, 0, top + 0.055]), np.array([x, q * (half - 0.02), eave + 0.075])
            cnt = max(3, round(np.linalg.norm(b - a) / 0.26))
            for i in range(cnt):
                p0, p1 = a + (b - a) * i / cnt, a + (b - a) * ((i + 1) / cnt + 0.012)
                m.tube([p0, p0 + (p1 - p0) * 0.86, p0 + (p1 - p0) * 0.88, p1], 0.047, tone(rgb, m.rng.uniform(0.9, 1.15)), 26, 7)
            m.quad([(x + s * 0.03, 0, top + 0.03), (x + s * 0.03, q * half, eave + 0.05), (x + s * 0.03, q * half, eave - 0.11), (x + s * 0.03, 0, top - 0.13)], (s, 0, 0), under, 26)
            m.quad([(x + s * 0.03, 0, top - 0.13), (x + s * 0.03, q * half, eave - 0.11), (x - s * 0.02, q * half, eave - 0.11), (x - s * 0.02, 0, top - 0.13)], (0, 0, -1), under, 26)
        gx = s * w / 2
        rowsz = [0, 0.33, 0.66, 1]
        for q in (-1, 1):
            for i in range(3):
                za, zb = rise * rowsz[i], rise * rowsz[i + 1]
                ya, yb = d / 2 * (1 - rowsz[i]), d / 2 * (1 - rowsz[i + 1])
                m.quad([(gx, 0, z + za), (gx, q * ya, z + za), (gx, q * yb, z + zb), (gx, 0, z + zb)], (s, 0, 0), wall_rgb, wall_code)
        with m.at(gx, 0, z + rise * 0.42, 90 * s):
            m.box((-0.2, 0.2), (-0.03, 0), (0, 0.3), FRAME, 30, 0.006, "+y")
            for i in range(6):
                m.quad([(-0.17, -0.05, 0.03 + i * 0.042), (0.17, -0.05, 0.03 + i * 0.042), (0.17, -0.028, 0.065 + i * 0.042), (-0.17, -0.028, 0.065 + i * 0.042)], (0, -1, 0.6), SASH, 30)


def hisashi(m, w, depth, rgb=TILE, segs=6):
    depth = max(depth, 0.75)
    a = math.radians(24)
    out, drop = depth * math.cos(a), depth * math.sin(a)
    slopes(m, w, out - 0.02, 0.09, 0.09 - drop, rgb, sides=(-1,), segs=segs, pitch=0.25, step=0.25)
    m.quad([(-w / 2, 0, 0.03), (w / 2, 0, 0.03), (w / 2, -out, 0.03 - drop), (-w / 2, -out, 0.03 - drop)], (0, 0, -1), (56, 40, 30), 22)
    m.box((-w / 2, w / 2), (-out - 0.005, -out + 0.03), (-drop - 0.02, 0.085 - drop), tone(rgb, 0.8), 26, 0.006)
    for s in (-1, 1):
        x = s * w / 2
        m.quad([(x, 0, 0.1), (x, -out, 0.1 - drop), (x, -out, 0.0 - drop), (x, 0, -0.02)], (s, 0, 0), tone(rgb, 0.8), 26)
        m.tube([(x - s * 0.03, 0, 0.13), (x - s * 0.03, -out, 0.13 - drop)], 0.04, rgb, 26, 7)
    m.box((-w / 2, w / 2), (-0.09, 0.0), (0.07, 0.17), tone(rgb, 0.95), 26, 0.02, "+y")
    for x in spread(-w / 2 + 0.25, w / 2 - 0.25, max(2, round(w / 1.2))):
        m.box((x - 0.03, x + 0.03), (-0.06, 0), (-0.42, 0.0), (52, 36, 26), 22, 0.007, "+y")
        k = 0.72
        p, q = np.array([x, -0.03, -0.36]), np.array([x, -out * k, 0.0 - drop * k])
        m.tube([p, q], 0.026, (52, 36, 26), 22, 4)
        m.tube([(x, 0, 0.0), (x, -out * 0.96, -drop * 0.96)], 0.024, (52, 36, 26), 22, 4)


GOODS = ((236, 226, 204), (206, 92, 74), (222, 186, 118), (150, 176, 172), (232, 214, 176), (176, 122, 84), (212, 206, 196), (126, 148, 112))


def goods(m, x0, x1, h):
    r = m.rng
    for z, deep in ((0.272, 0.108), (0.452, 0.15), (0.612, 0.15)):
        z *= h
        if deep > 0.12:
            m.box((x0, x1), (deep - 0.008, 0.232), (z - 0.018, z), (188, 176, 158), 44, 0.003, "+y")
            for x in (x0 + 0.03, x1 - 0.03):
                m.box((x - 0.008, x + 0.008), (deep + 0.01, 0.232), (z - 0.075, z - 0.018), (96, 92, 86), 30, 0.002, "+y")
        x = x0 + 0.05
        while x < x1 - 0.12:
            c = GOODS[int(r.integers(len(GOODS)))]
            kind = r.random()
            n = int(r.integers(2, 5))
            if kind < 0.45:
                w, t = r.uniform(0.07, 0.12), r.uniform(0.1, 0.2)
                for i in range(min(n, 3)):
                    if x + w > x1 - 0.04:
                        break
                    with m.at(x + w / 2, deep + 0.034, z, r.uniform(-7, 7)):
                        m.box((-w / 2, w / 2), (-0.028, 0.03), (0, t), tone(c, r.uniform(0.92, 1.05)), 44, 0.004, "-z")
                        m.box((-w / 2 + 0.008, w / 2 - 0.008), (-0.0295, -0.026), (t * 0.3, t * 0.62), (238, 232, 218), 44, 0.001, "+y")
                    x += w + 0.008
            else:
                s, t = r.uniform(0.024, 0.032), r.uniform(0.16, 0.24)
                for i in range(n):
                    if x + 2 * s > x1 - 0.04:
                        break
                    with m.at(x + s, deep + 0.036, z):
                        if kind < 0.75:
                            m.lathe([(s, 0), (s, t * 0.58), (s * 0.4, t * 0.76), (s * 0.4, t * 0.92)], tone(c, 0.8), 44, 10)
                            m.lathe([(s * 0.48, t * 0.9), (s * 0.48, t), (0, t)], (228, 220, 204), 44, 10)
                        else:
                            m.lathe([(s * 1.1, 0), (s * 1.1, t * 0.5), (s * 0.95, t * 0.52), (0, t * 0.52)], c, 44, 12)
                    x += 2 * s + 0.012
            x += r.uniform(0.03, 0.14)


def shopface(m, w, h, cells=1):
    each = w / cells
    for k in range(cells):
        x0 = -w / 2 + k * each
        def uv(P, N):
            return np.stack([0.004 + np.clip((P[:, 0] - x0) / each, 0, 1) * 0.492, 0.0014 + np.clip(1 - P[:, 2] / h, 0, 1) * 0.1636], 1)
        def slab(a, b, y, lo, hi, back=0.235, bevel=0.007, drop="+y"):
            m.box((x0 + a * each, x0 + b * each), (y, back), (lo * h, hi * h), (255, 255, 255), SHEET, bevel, drop, uv)
        def face(a, b, y, lo, hi):
            P = np.array([(x0 + a * each, y, lo * h), (x0 + b * each, y, lo * h), (x0 + b * each, y, hi * h), (x0 + a * each, y, hi * h)])
            m.quad(P, (0, -1, 0), (255, 255, 255), SHEET, uv(P, None))
        face(0, 1, 0.235, 0, 1)
        slab(0, 0.02, 0.1, 0, 1)
        slab(0.98, 1, 0.1, 0, 1)
        slab(0.484, 0.514, 0.095, 0, 1)
        slab(0.02, 0.484, 0.12, 0.802, 0.835, drop="+y -x +x")
        slab(0.514, 0.98, 0.12, 0.802, 0.835, drop="+y -x +x")
        slab(0.02, 0.98, 0.11, 0.968, 1.0, drop="+y -x +x")
        for a, b, y in ((0.02, 0.262, 0.17), (0.246, 0.484, 0.145)):
            slab(a, a + 0.017, y, 0.02, 0.802, y + 0.035)
            slab(b - 0.017, b, y, 0.02, 0.802, y + 0.035)
            slab(a + 0.017, b - 0.017, y, 0.255, 0.278, y + 0.035, drop="+y -x +x")
            slab(a + 0.017, b - 0.017, y, 0.782, 0.802, y + 0.035, drop="+y -x +x")
            slab(a + 0.017, b - 0.017, y, 0.02, 0.05, y + 0.035, drop="+y -x +x")
            slab(a + 0.017, b - 0.017, y + 0.014, 0.05, 0.255, y + 0.035, drop="+y -x +x")
        slab(0.738, 0.752, 0.135, 0.27, 0.802)
        slab(0.514, 0.98, 0.1, 0.25, 0.272, drop="+y -x +x")
        slab(0.514, 0.98, 0.13, 0.0, 0.25, drop="+y -x +x")
        goods(m, x0 + 0.53 * each, x0 + 0.965 * each, h)
    m.box((-w / 2 - 0.04, w / 2 + 0.04), (0.0, 0.24), (-0.005, 0.018), STEEL, 30, 0.005, "+y -z")
    for s in (-1, 1):
        m.box(sorted((s * w / 2, s * (w / 2 + 0.07))), (-0.03, 0.04), (0, h + 0.06), SASH, 30, 0.01, "+y")
    m.box((-w / 2 - 0.07, w / 2 + 0.07), (-0.03, 0.04), (h, h + 0.07), SASH, 30, 0.01, "+y")


def signboard(m, w, h, depth=0.1, lamps=True):
    def uv(P, N):
        return np.stack([0.006 + np.clip((P[:, 0] + w / 2) / w, 0, 1) * 0.488, 0.1685 + np.clip(1 - P[:, 2] / h, 0, 1) * 0.0325], 1)
    m.box((-w / 2, w / 2), (-depth, 0), (0, h), (235, 235, 235), SHEET, 0.012, "+y", uv)
    f = 0.03
    for x0, x1, z0, z1 in ((-w / 2 - 0.012, w / 2 + 0.012, h - f, h + 0.014), (-w / 2 - 0.012, w / 2 + 0.012, -0.014, f), (-w / 2 - 0.012, -w / 2 + f, f, h - f), (w / 2 - f, w / 2 + 0.012, f, h - f)):
        m.box((x0, x1), (-depth - 0.016, -depth + 0.02), (z0, z1), SASH, 30, 0.007, "+y")
    for x in spread(-w * 0.36, w * 0.36, max(2, round(w / 1.1))) if lamps else ():
        with m.at(x, -depth * 0.4, h + 0.01):
            m.tube([(0, 0, 0), (0, 0, 0.1), (0, -0.09, 0.17), (0, -0.22, 0.15)], 0.0095, RAIL, 30, 6)
            with m.at(0, -0.25, 0.1, 0, 28):
                m.lathe([(0.062, 0), (0.058, 0.02), (0.03, 0.06), (0.012, 0.075), (0, 0.075)], RAIL, 30, 12)


def awning(m, w, depth, fall=0.3, valance=0.2):
    n = max(12, round(w / 0.1))
    n -= n % 2
    x = np.linspace(-w / 2, w / 2, n + 1)
    lobes = max(4, round(w / 0.36))
    path = [(0.0, 0.0, 0.0), (0.33, 0.36, 0.17), (0.66, 0.69, 0.42), (1.0, 1.0, 0.7)]
    rows, uv = [], []
    for t, yy, v in path:
        ribs = 0.012 * np.cos(np.linspace(0, 1, n + 1) * lobes * math.pi) * math.sin(math.pi * t)
        rows.append(np.stack([x, np.full(n + 1, -depth * yy), -fall * t + ribs - 0.02 * math.sin(math.pi * t)], 1))
        uv.append(np.stack([0.004 + (x + w / 2) / w * 0.492, np.full(n + 1, 0.2095 + v * 0.02)], 1))
    m.grid(rows, (255, 255, 255), SHEET, uv, flip=True)
    m.grid([r - (0, 0, 0.006) for r in rows], (150, 150, 150), SHEET, uv, flip=False)
    hem = 0.05 * np.abs(np.sin(np.linspace(0, 1, n + 1) * lobes * math.pi))
    wave = 0.012 * np.sin(np.linspace(0, 1, n + 1) * lobes * 2 * math.pi)
    top = rows[-1]
    drop = np.stack([x, top[:, 1] - 0.006 + wave * 0.5, top[:, 2] - valance * 0.5], 1)
    end = np.stack([x, top[:, 1] - 0.004 + wave, top[:, 2] - valance + 0.05 - hem], 1)
    vuv = [np.stack([0.004 + (x + w / 2) / w * 0.492, np.full(n + 1, v)], 1) for v in (0.2235, 0.232, 0.2405)]
    m.grid([top, drop, end], (245, 245, 245), SHEET, vuv, flip=True)
    back = np.array([0, 0.008, 0])
    m.grid([top + back, drop + back, end + back], (150, 150, 150), SHEET, vuv, flip=False)
    for s in (-1, 1):
        side = s * w / 2
        m.tube([(side, 0, 0.0), (side, -depth, -fall)], 0.014, STEEL, 30, 6)
        m.tube([(side - s * 0.03, 0.0, -fall - 0.12), (side - s * 0.03, -depth * 0.96, -fall - 0.02)], 0.011, STEEL, 30, 6)
    m.tube([(-w / 2, -depth, -fall), (w / 2, -depth, -fall)], 0.014, STEEL, 30, 6)
    m.box((-w / 2, w / 2), (-0.09, 0.0), (0.0, 0.1), WHITE, 30, 0.02, "+y")


def shutter(m, w, h, rgb=(58, 61, 65)):
    n = int(h / 0.085)
    prof = []
    for i in range(n):
        z = 0.08 + i * (h - 0.08) / n
        s = (h - 0.08) / n
        prof += [(0.105, z), (0.082, z + s * 0.22), (0.078, z + s * 0.55), (0.098, z + s * 0.92)]
    prof.append((0.105, h))
    xs = [-w / 2 + 0.05, w / 2 - 0.05]
    for (y0, z0), (y1, z1) in zip(prof[:-1], prof[1:]):
        m.quad([(xs[0], y0, z0), (xs[1], y0, z0), (xs[1], y1, z1), (xs[0], y1, z1)], (0, -(z1 - z0), y1 - y0), rgb, 30)
    m.box((xs[0], xs[1]), (0.06, 0.12), (0.0, 0.085), tone(rgb, 0.8), 30, 0.008, "+y")
    for s in (-1, 1):
        m.box(sorted((s * w / 2, s * (w / 2 - 0.07))), (0.03, 0.14), (0, h), tone(rgb, 0.7), 30, 0.01, "+y")
        m.box((s * w * 0.2 - 0.07, s * w * 0.2 + 0.07), (0.045, 0.062), (0.03, 0.055), STEEL, 30, 0.006, "+y")
    m.box((-w / 2 - 0.05, w / 2 + 0.05), (-0.16, 0.02), (h, h + 0.28), tone(rgb, 1.15), 30, 0.03, "+y")
    for x in spread(-w / 2 + 0.1, w / 2 - 0.1, max(3, round(w / 0.8))):
        m.box((x - 0.012, x + 0.012), (-0.166, -0.15), (h + 0.03, h + 0.25), tone(rgb, 0.95), 30, 0.004, "+y")


def flat_roof(m, w, d, z, parapet, rgb, code=4, plant=True):
    top = (70, 70, 68)
    n, k = max(2, round(w / 1.2)), max(2, round(d / 1.2))
    for i in range(n):
        for j in range(k):
            x0, x1 = -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n
            y0, y1 = -d / 2 + d * j / k, -d / 2 + d * (j + 1) / k
            m.quad([(x0, y0, z + 0.05), (x1, y0, z + 0.05), (x1, y1, z + 0.05), (x0, y1, z + 0.05)], (0, 0, 1), tone(top, m.rng.uniform(0.94, 1.05)), 10)
        if i:
            m.box((-w / 2 + w * i / n - 0.05, -w / 2 + w * i / n + 0.05), (-d / 2 + 0.2, d / 2 - 0.2), (z + 0.045, z + 0.06), tone(top, 0.86), 10, 0.004, "-z")
    for turn, a, b in ((0, w, d), (180, w, d), (90, d, w), (-90, d, w)):
        with m.at(0, 0, z, turn):
            y = -b / 2
            seg = max(1, round(a / 1.1))
            for i in range(seg):
                x0, x1 = -a / 2 + a * i / seg, -a / 2 + a * (i + 1) / seg
                m.quad([(x0, y, 0), (x1, y, 0), (x1, y, parapet), (x0, y, parapet)], (0, -1, 0), rgb, code, streaks(m, np.array((x0, x1, x1, x0)), np.array((parapet, parapet, 0, 0)), 2.4) if code in (4, 45) else None)
                m.quad([(x0, y + 0.18, 0), (x1, y + 0.18, 0), (x1, y + 0.18, parapet), (x0, y + 0.18, parapet)], (0, 1, 0), tone(rgb, 0.92), code)
                m.box((x0 + 0.002, x1 - 0.002), (y - 0.035, y + 0.215), (parapet, parapet + 0.055), (74, 77, 80), 30, 0.012)
                m.box((x1 - 0.03, x1 + 0.03), (y - 0.039, y + 0.219), (parapet + 0.012, parapet + 0.059), (62, 65, 68), 30, 0.006, "-z")
            m.box((-a / 2 + 0.18, a / 2 - 0.18), (y + 0.18, y + 0.25), (0.05, 0.13), tone(top, 0.9), 10, 0.02, "-z +y")
    if plant:
        with m.at(w * 0.22, d * 0.12, z + 0.05):
            hatch(m)


def hatch(m):
    m.box((-0.36, 0.36), (-0.36, 0.36), (0, 0.22), CONCRETE, 10, 0.015, "-z")
    m.box((-0.42, 0.42), (-0.42, 0.42), (0.2, 0.27), (96, 99, 101), 30, 0.018)
    m.box((-0.3, 0.3), (-0.3, 0.3), (0.262, 0.285), (108, 111, 113), 30, 0.012, "-z")
    m.tube([(-0.08, -0.42, 0.235), (-0.08, -0.47, 0.235), (0.08, -0.47, 0.235), (0.08, -0.42, 0.235)], 0.008, STEEL, 30, 6)


def tank(m, x, y, z):
    with m.at(x, y, z):
        for sx in (-0.34, 0.34):
            for sy in (-0.34, 0.34):
                m.tube([(sx, sy, 0), (sx, sy, 0.8)], 0.028, STEEL, 30, 8)
                m.box((sx - 0.07, sx + 0.07), (sy - 0.07, sy + 0.07), (0, 0.02), STEEL, 30, 0.004, "-z")
        for s in (-0.34, 0.34):
            m.tube([(-0.34, s, 0.1), (0.34, s, 0.72)], 0.014, STEEL, 30, 6)
            m.tube([(s, -0.34, 0.72), (s, 0.34, 0.1)], 0.014, STEEL, 30, 6)
        m.box((-0.46, 0.46), (-0.46, 0.46), (0.79, 0.86), STEEL, 30, 0.012)
        prof = [(0.0, 0.0), (0.4, 0.0)]
        for i in range(5):
            a = 0.03 + i * 0.15
            prof += [(0.418, a), (0.418, a + 0.09), (0.436, a + 0.105), (0.436, a + 0.135)]
        prof += [(0.42, 0.79), (0.36, 0.88), (0.2, 0.96), (0.14, 0.965), (0.14, 0.995), (0, 1.0)]
        with m.at(0, 0, 0.86):
            m.lathe(prof, (168, 166, 157), 30, 28)
        for s in (-0.13, 0.13):
            m.tube([(s, -0.47, 0.0), (s, -0.47, 1.62), (s, -0.4, 1.7)], 0.012, STEEL, 30, 6)
        for i in range(6):
            m.tube([(-0.13, -0.47, 0.22 + i * 0.26), (0.13, -0.47, 0.22 + i * 0.26)], 0.009, STEEL, 30, 6)
        m.tube([(0.2, 0.3, 0.86), (0.2, 0.3, 0.12), (0.2, 0.55, 0.08), (0.2, 0.8, 0.08)], 0.024, STEEL, 30, 8)


def rails(m, w, h, y=0.0, gap=0.11, sides=6):
    m.tube([(-w / 2, y, h), (w / 2, y, h)], 0.022, RAIL, 30, 8)
    m.box((-w / 2, w / 2), (y - 0.012, y + 0.012), (0.07, 0.095), RAIL, 30, 0.004)
    n = max(3, int(w / gap))
    for i in range(n + 1):
        x = -w / 2 + i * w / n
        if i % 10 == 0 or i == n:
            m.box((x - 0.016, x + 0.016), (y - 0.016, y + 0.016), (0, h), RAIL, 30, 0.004, "-z")
        else:
            m.tube([(x, y, 0.09), (x, y, h - 0.01)], 0.008, RAIL, 30, sides, False)
