import math

import numpy as np

from parts import QUALITY, tone
from plant import frame, pipe
from shape import Mesh

STONE = (164, 157, 146)
RUN, RISE = 12.0, 5.4


def ramp(x):
    return (6 - x) * RISE / RUN


def stairs():
    m = Mesh(201)
    r = m.rng
    n = 36
    go, up = RUN / n, RISE / n
    for i in range(n):
        x1 = 6 - i * go
        x0, z = x1 - go, (i + 0.5) * up
        tint = tone(STONE, r.uniform(0.95, 1.04))
        m.box((x0 - 0.02, x1 + 0.022), (-1.28, 1.28), (z - 0.05, z), tint, 26, 0.009)
        m.quad([(x1, -1.28, z - up), (x1, 1.28, z - up), (x1, 1.28, z - 0.05), (x1, -1.28, z - 0.05)], (1, 0, 0), tone(tint, 0.86), 26)
        m.box((x1 - 0.075, x1 + 0.012), (-1.16, 1.16), (z - 0.002, z + 0.006), (104, 101, 95), 26, 0.003, "-z")
        for x in (x1 - 0.06, x1 - 0.034, x1 - 0.008):
            m.box((x - 0.005, x + 0.005), (-1.15, 1.15), (z + 0.004, z + 0.01), (84, 81, 76), 26, 0.0015, "-z")
    seg = 6
    for s in (-1, 1):
        a, b = sorted((s * 1.28, s * 1.4))
        for k in range(seg):
            x0, x1 = -6 + k * RUN / seg + 0.006, -6 + (k + 1) * RUN / seg - 0.006
            tint = tone(STONE, r.uniform(0.95, 1.04))
            low = lambda x: max(ramp(x) - 0.5, 0.0)
            xs = [x0, x1] if not x0 < 4.889 < x1 else [x0, 4.889, x1]
            for y, d in ((a, -1), (b, 1)):
                for p, q in zip(xs, xs[1:]):
                    cut = [p + (q - p) * t / 4 for t in range(5)]
                    for u, v in zip(cut, cut[1:]):
                        rows = [(low(u), low(v), 0.84), (low(u) * 0.6 + ramp(u) * 0.4 + 0.1, low(v) * 0.6 + ramp(v) * 0.4 + 0.1, 0.97), (ramp(u) + 0.82, ramp(v) + 0.82, 1.0)]
                        for (l0, l1, c0), (h0, h1, c1) in zip(rows, rows[1:]):
                            C = np.array([tone(tint, c0), tone(tint, c0), tone(tint, c1), tone(tint, c1)])
                            m.add([(u, y, l0), (v, y, l1), (v, y, h1), (u, y, h0)], [(0, d, 0)] * 4, [(0, 1, 2), (0, 2, 3)], C, 26)
            for p, q in zip(xs, xs[1:]):
                m.quad([(p, a, low(p)), (q, a, low(q)), (q, b, low(q)), (p, b, low(p))], (0, 0, -1), tone(tint, 0.7), 26)
            for x in (x0, x1):
                m.quad([(x, a, low(x)), (x, b, low(x)), (x, b, ramp(x) + 0.82), (x, a, ramp(x) + 0.82)], (-1 if x == x0 else 1, 0, 0), tone(tint, 0.8), 26)
            for x in (x0 + 0.35, (x0 + x1) / 2, x1 - 0.35):
                for h in (0.12, 0.55):
                    with m.at(x, s * 1.4, ramp(x) + h, 0 if s < 0 else 180, 90):
                        m.lathe([(0.027, 0.0), (0.024, 0.003), (0.019, 0.001), (0, 0.001)], tone(tint, 0.55), 26, 14)
            c, d = sorted((s * 1.24, s * 1.44))
            slab = [(c, 0.0), (d, 0.0), (d, 0.068), (d - 0.014, 0.085), (c + 0.014, 0.085), (c, 0.068)]
            for (y0, h0), (y1, h1) in zip(slab, slab[1:] + slab[:1]):
                n0 = (0, h1 - h0, y0 - y1)
                m.quad([(x0, y0, ramp(x0) + 0.82 + h0), (x1, y0, ramp(x1) + 0.82 + h0), (x1, y1, ramp(x1) + 0.82 + h1), (x0, y1, ramp(x0) + 0.82 + h1)], n0, tone(tint, 1.04), 26)
            for x, e in ((x0, -1), (x1, 1)):
                m.add([(x, y, ramp(x) + 0.82 + h) for y, h in slab], [(e, 0, 0)] * 6, [(0, i, i + 1) for i in range(1, 5)], tone(tint, 0.85), 26)
        steel, dark, y = (150, 153, 154), (78, 82, 86), s * 1.34
        path = [(x, y, ramp(x) + 1.17) for x in np.linspace(-5.97, 5.72, 9)] + [(5.8, y, 1.23), (5.875, y, 1.16), (5.885, y, 1.05), (5.885, y, 0.95)]
        m.tube(path, 0.03, steel, 30, 14)
        for x in np.linspace(-5.4, 5.35, 12):
            z = ramp(x) + 0.905
            pipe(m, (x, y, z), (x, y, z + 0.25), 0.0125, steel, 30, 10)
            m.box((x - 0.045, x + 0.045), (y - 0.035, y + 0.035), (z - 0.03, z + 0.024), tone(steel, 0.86), 30, 0.004)
        for face, out in ((s * 1.4, s), (s * 1.28, -s)):
            sheet, tip = face + out * 0.006, face + out * 0.034
            for k in range(seg):
                x0, x1 = -6 + k * RUN / seg + 0.09, min(-6 + (k + 1) * RUN / seg - 0.09, 5.86)
                m.quad([(x0, sheet, ramp(x0) + 0.14), (x1, sheet, ramp(x1) + 0.14), (x1, sheet, ramp(x1) + 0.79), (x0, sheet, ramp(x0) + 0.79)], (0, out, 0), dark, 30)
                ends = ((x0 + 0.02, 0.026), (x1 - 0.02, 0.026))
                bars = [(x, 0.012) for x in np.arange(x0 + 0.16, x1 - 0.08, 0.14)] if QUALITY["level"] < 2 else []
                for x, w in (*ends, *bars):
                    p, q = x - w, x + w
                    m.quad([(p, tip, ramp(p) + 0.12), (q, tip, ramp(q) + 0.12), (q, tip, ramp(q) + 0.8), (p, tip, ramp(p) + 0.8)], (0, out, 0), steel, 30)
                    for e, d in ((p, -1), (q, 1)):
                        m.quad([(e, sheet, ramp(e) + 0.12), (e, tip, ramp(e) + 0.12), (e, tip, ramp(e) + 0.8), (e, sheet, ramp(e) + 0.8)], (d, 0, 0), tone(steel, 0.84), 30)
                for h in (0.12, 0.76):
                    rim = face + out * 0.042
                    m.quad([(x0, rim, ramp(x0) + h), (x1, rim, ramp(x1) + h), (x1, rim, ramp(x1) + h + 0.045), (x0, rim, ramp(x0) + h + 0.045)], (0, out, 0), tone(steel, 1.04), 30)
                    for g, up in ((h, -1), (h + 0.045, 1)):
                        m.quad([(x0, sheet, ramp(x0) + g), (x1, sheet, ramp(x1) + g), (x1, rim, ramp(x1) + g), (x0, rim, ramp(x0) + g)], (0, 0, up), tone(steel, 0.9), 30)
    rows = [[(x, y, max(ramp(x) - 0.42, 0)) for y in (-1.28, 1.28)] for x in np.linspace(-6, 5.06, 12)]
    m.grid(rows, tone(STONE, 0.6), 26, flip=True)
    m.grid(rows, tone(STONE, 0.6), 26)
    for x in np.linspace(-5.4, 4.0, 5):
        m.quad([(x, -1.28, ramp(x) - 0.6), (x, 1.28, ramp(x) - 0.6), (x, 1.28, ramp(x) - 0.4), (x, -1.28, ramp(x) - 0.4)], (1, 0, 0), tone(STONE, 0.66), 26)
        m.quad([(x - 0.16, -1.28, ramp(x) - 0.6), (x - 0.16, 1.28, ramp(x) - 0.6), (x - 0.16, 1.28, ramp(x) - 0.33), (x - 0.16, -1.28, ramp(x) - 0.33)], (-1, 0, 0), tone(STONE, 0.66), 26)
        m.quad([(x - 0.16, -1.28, ramp(x) - 0.6), (x, -1.28, ramp(x) - 0.6), (x, 1.28, ramp(x) - 0.6), (x - 0.16, 1.28, ramp(x) - 0.6)], (0, 0, -1), tone(STONE, 0.6), 26)
    return m, (0, 0, 0)


ALU = (165, 167, 165)
TIN = (186, 190, 190)


def eave(x):
    return 2.38 + (1.92 - abs(x)) * 2.03 / 1.92


def milk(m, P, n, across, down):
    m.quad(P, n, (200, 206, 204), 41, [(u, v + 2) for u, v in zip(across, down)])


def roofpane(m, s, x0, x1, y0, y1, lift):
    P = [(s * x0, y0, eave(x0) + lift), (s * x0, y1, eave(x0) + lift), (s * x1, y1, eave(x1) + lift), (s * x1, y0, eave(x1) + lift)]
    a, b = (13.0 + (x0 - 1.92) * 1.455, 13.0 + (x1 - 1.92) * 1.455)
    milk(m, P, (s * 2.03, 0, 1.92), (y0 + 6, y1 + 6, y1 + 6, y0 + 6), (a, a, b, b))


def rafter(m, y, w, h, rgb=ALU, x1=0.0):
    for s in (-1, 1):
        a, b = 1.93, x1
        P = lambda x, d, side: (s * x, y + side * w / 2, eave(x) + d)
        for d, n in ((h, (s * 2.03, 0, 1.92)), (-0.04, (-s * 2.03, 0, -1.92))):
            m.quad([P(a, d, -1), P(a, d, 1), P(b, d, 1), P(b, d, -1)], n, tone(rgb, 1.04 if d > 0 else 0.8), 30)
        for e in (-1, 1):
            m.quad([P(a, -0.04, e), P(a, h, e), P(b, h, e), P(b, -0.04, e)], (0, e, 0), tone(rgb, 0.92), 30)
        m.quad([P(a, -0.04, -1), P(a, -0.04, 1), P(a, h, 1), P(a, h, -1)], (s, 0, -0.4), tone(rgb, 0.86), 30)


def greenhouse():
    m = Mesh(202)
    r = m.rng
    Y0, Y1 = -2.93, 3.0
    bays = np.linspace(Y0, Y1, 7)
    m.box((-1.82, 1.82), (-2.86, 2.94), (0, 0.03), (96, 84, 72), 26, 0, "-z")
    for s in (-1, 1):
        for a, b in zip(bays, bays[1:]):
            m.box(sorted((s * 1.78, s * 1.92)), (a + 0.004, b - 0.004), (0, 0.45), tone((130, 126, 118), r.uniform(0.94, 1.05)), 26, 0.012, "-z")
        m.box(sorted((s * 1.74, s * 1.94)), (Y0 - 0.05, Y1 + 0.06), (0.45, 0.5), ALU, 30, 0.008)
        for i, y in enumerate(bays):
            m.box(sorted((s * 1.82, s * 1.9)), (y - 0.034, y + 0.034), (0.5, 2.3), ALU, 30, 0.008, "-z +z")
            m.box(sorted((s * 1.9, s * 1.908)), (y - 0.016, y + 0.016), (0.52, 2.28), TIN, 30, 0.002)
            for z in (0.58, 1.3, 2.2):
                with m.at(s * 1.908, y, z, 90 * s, 90):
                    m.lathe([(0.011, 0), (0.011, 0.004), (0.006, 0.007), (0, 0.007)], (112, 114, 114), 30, 8)
        for y in (bays[1:] + bays[:-1]) / 2:
            m.box(sorted((s * 1.845, s * 1.885)), (y - 0.013, y + 0.013), (0.5, 2.3), ALU, 30, 0.004, "-z +z")
        m.box(sorted((s * 1.825, s * 1.895)), (Y0, Y1), (1.35, 1.395), ALU, 30, 0.006)
        m.box(sorted((s * 1.805, s * 1.91)), (Y0 - 0.03, Y1 + 0.03), (2.27, 2.36), ALU, 30, 0.01)
        gutter = [(1.9, 2.36), (1.9, 2.285), (1.945, 2.27), (1.965, 2.3), (1.965, 2.365)]
        rows = [[(s * x, y, z) for x, z in gutter] for y in (Y0 - 0.04, Y1 + 0.04)]
        m.grid(rows, TIN, 30, flip=s > 0)
        m.grid(rows, tone(TIN, 0.7), 30, flip=s < 0)
        m.tube([(s * 1.935, Y1 + 0.02, 2.28), (s * 1.935, Y1 + 0.03, 2.1), (s * 1.935, Y1 + 0.03, 0.06)], 0.022, TIN, 30, 12)
        for z in (0.6, 1.4, 2.0):
            m.box(sorted((s * 1.9, s * 1.962)), (Y1 + 0.004, Y1 + 0.056), (z, z + 0.022), tone(TIN, 0.8), 30, 0.003)
    halves = np.linspace(Y0, Y1, 13)
    for s in (-1, 1):
        for a, b in zip(halves, halves[1:]):
            for z0, z1 in ((0.49, 1.36), (1.38, 2.29)):
                milk(m, [(s * 1.862, a, z0), (s * 1.862, b, z0), (s * 1.862, b, z1), (s * 1.862, a, z1)], (s, 0, 0), (a + 6, b + 6, b + 6, a + 6), (z0, z0, z1, z1))
    for d, y, spans in ((-1, Y0, ((-1.86, -1.2), (-1.2, -0.55), (-0.55, 0.0), (0.0, 0.55), (0.55, 1.2), (1.2, 1.86))), (1, Y1, ((-1.86, -0.96), (-0.96, 0.0), (0.0, 0.96), (0.96, 1.86)))):
        for a, b in spans:
            for z0, z1 in ((0.0 if d < 0 and abs(a + b) < 0.6 else 0.45, 1.36), (1.36, 2.36)):
                milk(m, [(a, y, z0), (b, y, z0), (b, y, z1), (a, y, z1)], (0, d, 0), (a + 20, b + 20, b + 20, a + 20), (z0, z0, z1, z1))
    for i, (a, b) in enumerate(zip(bays, bays[1:])):
        c = (a + b) / 2
        for s in (-1, 1):
            vent = s > 0 and i in (1, 4)
            for y0, y1 in ((a, c), (c, b)):
                roofpane(m, s, 1.92, 0.0, y0 - 0.002, y1 + 0.002, 0.004)
            if vent:
                m.box((0.765, 0.815), (a + 0.04, b - 0.04), (eave(0.79) - 0.02, eave(0.79) + 0.025), ALU, 30, 0.005)
                hinge, tip = np.array((0.03, eave(0.0) + 0.03)), np.array((0.95, eave(0.0) - 0.48))
                for y0, y1 in ((a + 0.05, c), (c, b - 0.05)):
                    milk(m, [(tip[0], y0, tip[1]), (tip[0], y1, tip[1]), (hinge[0], y1, hinge[1]), (hinge[0], y0, hinge[1])], (0.5, 0, 0.9), (y0 + 6, y1 + 6, y1 + 6, y0 + 6), (11.6, 11.6, 10.3, 10.3))
                    m.quad([(tip[0], y0, tip[1] - 0.01), (tip[0], y1, tip[1] - 0.01), (hinge[0], y1, hinge[1] - 0.01), (hinge[0], y0, hinge[1] - 0.01)], (-0.5, 0, -0.9), (150, 168, 176), 2)
                for y in (a + 0.05, c, b - 0.05):
                    m.tube([(hinge[0], y, hinge[1]), (tip[0], y, tip[1])], 0.014, ALU, 30, 6)
                m.tube([(tip[0], a + 0.04, tip[1]), (tip[0], b - 0.04, tip[1])], 0.016, ALU, 30, 6)
                m.tube([(0.8, c, eave(0.8) + 0.02), (0.9, c, tip[1] + 0.03)], 0.008, (90, 92, 92), 30, 6)
        rafter(m, c, 0.026, 0.02, tone(ALU, 0.95))
    for y in bays:
        rafter(m, y, 0.062, 0.045)
    for s in (-1, 1):
        for x in (0.66, 1.28):
            m.box(sorted((s * (x - 0.014), s * (x + 0.014))), (Y0, Y1), (eave(x) - 0.03, eave(x) + 0.012), tone(ALU, 0.94), 30, 0.003)
    m.box((-0.05, 0.05), (Y0 - 0.04, Y1 + 0.04), (4.4, 4.47), TIN, 30, 0.016)
    for x in (-0.4, 0.4):
        pipe(m, (x * 4.4, Y0 + 0.1, 2.31), (x * 4.4, Y1 - 0.1, 2.31), 0.012, ALU, 30, 8)
    for y, d in ((Y0, -1), (Y1, 1)):
        for k, x in enumerate((-1.82, -0.55, 0.55, 1.82) if d < 0 else (-1.82, -0.96, 0.0, 0.96, 1.82)):
            m.box((x - 0.034, x + 0.034), (y - 0.036, y + 0.036), (0.0 if abs(x) < 0.6 and d < 0 else 0.45, 2.32), ALU, 30, 0.008, "-z")
        m.box((-1.93, 1.93), (y - 0.04, y + 0.04), (2.27, 2.35), ALU, 30, 0.01)
        for x in (-1.2, -0.6, 0.0, 0.6, 1.2):
            m.box((x - 0.02, x + 0.02), (y - 0.028, y + 0.028), (2.35, eave(x) - 0.03), ALU, 30, 0.005, "-z +z")
        edge = [-1.86, -1.2, -0.6, 0.0, 0.6, 1.2, 1.86]
        for k, (p, q) in enumerate(zip(edge, edge[1:])):
            P = [(p, y, 2.35), (q, y, 2.35), (q, y, eave(q) - 0.02), (p, y, eave(p) - 0.02)]
            milk(m, P, (0, d, 0), (p + 20, q + 20, q + 20, p + 20), [c for _, _, c in P])
        for a, b in ((-1.92, -0.55), (0.55, 1.92)) if d < 0 else ((-1.92, 1.92),):
            m.box((a, b), sorted((y - 0.03, y + d * 0.03 + 0.0)) if d < 0 else (y - 0.1, y + 0.04), (0, 0.45), (128, 124, 116), 26, 0.012, "-z")
            m.box((a, b), (y - 0.045, y + 0.045), (0.45, 0.49), ALU, 30, 0.006)
            m.box((a, b), (y - 0.03, y + 0.03), (1.35, 1.39), ALU, 30, 0.005)
    m.box((-0.52, 0.52), (-2.97, -2.93), (0, 0.03), (63, 59, 56), 30, 0.006)
    m.box((-1.52, 0.52), (-3.05, -2.97), (2.1, 2.17), ALU, 30, 0.01)
    frame(m, -0.5, 0.4, -3.04, -3.0, 0.05, 2.05, 0.07, ALU, 30, 0.008)
    m.box((-0.43, 0.33), (-3.035, -3.005), (0.88, 0.95), ALU, 30, 0.006)
    m.box((-0.43, 0.33), (-3.028, -3.012), (0.12, 0.88), tone(TIN, 0.9), 30, 0.004)
    for x in np.linspace(-0.36, 0.26, 8):
        m.box((x - 0.012, x + 0.012), (-3.036, -3.028), (0.14, 0.86), tone(TIN, 0.98), 30, 0.003, "+y")
    m.tube([(0.36, -3.04, 1.0), (0.36, -3.075, 1.02), (0.36, -3.075, 1.18), (0.36, -3.04, 1.2)], 0.009, (70, 72, 74), 30, 8)
    return m, (0, 0, 0)


ALL = {f.__name__: f for f in (stairs, greenhouse)}
