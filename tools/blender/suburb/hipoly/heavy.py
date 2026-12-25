import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lodchain
from parts import tone
from plant import PAINT, bolt, frame, louvre, pipe
from shape import Mesh
from works import bar

KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../src/client/assets/props/construction")
PILE = (74, 79, 83)
BEAM = (116, 71, 38)


def beam(m, axis, at, a, b, h, w, rgb, code=54, tf=0.018, tw=0.012, up=(0, 0, 1), out=(0, 1, 0)):
    up, out, axis, at = (np.array(v, float) for v in (up, out, axis, at))
    f, g = w / 2, h / 2
    prof = [(-f, -g), (f, -g), (f, -g + tf), (tw, -g + tf), (tw, g - tf), (f, g - tf), (f, g), (-f, g), (-f, g - tf), (-tw, g - tf), (-tw, -g + tf), (-f, -g + tf)]
    place = lambda p, t: at + axis * t + out * p[0] + up * p[1]
    for p, q in zip(prof, prof[1:] + prof[:1]):
        n = out * (q[1] - p[1]) - up * (q[0] - p[0])
        m.quad([place(p, a), place(p, b), place(q, b), place(q, a)], n, rgb, code)
    for t, s in ((a, -1), (b, 1)):
        for x0, x1, z0, z1 in ((-f, f, -g, -g + tf), (-f, f, g - tf, g), (-tw, tw, -g + tf, g - tf)):
            m.quad([place(c, t) for c in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))], axis * s, tone(rgb, 1.15), code)


def pilewall():
    m = Mesh(101)
    r = m.rng
    pitch = 8 / 13
    zs = [-7.2, -5.9, -4.6, -3.3, -2.0, -0.8, 0.33]
    for k in range(13):
        x0 = -4 + k * pitch
        sheet = tone(PILE, r.uniform(0.86, 1.16))
        c = 0.018
        prof = [(x0, 0.12), (x0 + 0.197 - c, 0.12), (x0 + 0.197 + c * 0.4, 0.12 - c * 0.9), (x0 + 0.308 - c * 0.4, -0.2 + c * 0.9), (x0 + 0.308 + c, -0.2), (x0 + 0.505 - c, -0.2), (x0 + 0.505 + c * 0.4, -0.2 + c * 0.9), (x0 + pitch - c * 0.4, 0.12 - c * 0.9), (x0 + pitch, 0.12)]
        for (xa, ya), (xb, yb) in zip(prof, prof[1:]):
            n = (yb - ya, xa - xb, 0)
            P, C = [], []
            for z in zs:
                t = (z + 7.2) / 7.6
                shade = 0.62 + 0.4 * min(t * 2.2, 1) + 0.12 * math.sin(k * 1.9 + z * 0.9)
                row = tone(sheet, shade)
                P.append([(xa, ya, z), (xb, yb, z)])
                C.append([row, row])
            P, C = np.array(P), np.array(C)
            i = np.arange(len(zs) - 1) * 2
            F = np.concatenate([np.stack([i, i + 1, i + 3], 1), np.stack([i, i + 3, i + 2], 1)])
            m.add(P.reshape(-1, 3), [n] * len(zs) * 2, F, C.reshape(-1, 3), 30)
        x = x0 + 0.4065
        for s in (-1, 1):
            m.tube([(x + s * 0.012, -0.207 - 0.004 * (s > 0), -7.2), (x + s * 0.012, -0.207 - 0.004 * (s > 0), 0.33)], 0.013, tone(sheet, 0.8), 30, 6)
        m.box((x - 0.006, x + 0.03), (-0.226, -0.2), (-7.2, 0.33), tone(sheet, 0.9), 30, 0.006)
        with m.at(x0 + 0.0985, 0.12, 0.17, 0, 90):
            m.lathe([(0.03, 0.001), (0, 0.001)], (26, 20, 17), 54, 14)
    m.box((-4, 4), (-0.235, 0.135), (0.315, 0.335), tone(BEAM, 1.0), 54, 0.004)
    m.box((-4, 4), (-0.1, 0.12), (0.335, 0.4), tone(BEAM, 0.92), 54, 0.008)
    m.box((-4, 4), (-0.235, -0.222), (0.24, 0.4), tone(BEAM, 0.96), 54, 0.004)
    m.box((-4, 4), (0.122, 0.135), (0.24, 0.48), tone(BEAM, 0.96), 54, 0.004)
    for z in (-5.8, -3.4, -1.0):
        h = 0.6 if z < -5 else 0.4
        for y in (-0.33, -0.48):
            beam(m, (1, 0, 0), (0, y, z), -4, 4, h, 0.12, tone(BEAM, r.uniform(0.9, 1.08)))
        for x in (-3.2, -0.6, 2.0, 3.5):
            for s in (-0.12, 0.12):
                m.box((x + s - 0.007, x + s + 0.007), (-0.535, -0.275), (z - h / 2 + 0.02, z + h / 2 - 0.02), tone(BEAM, 0.86), 54, 0.002)
            m.box((x - 0.2, x + 0.2), (-0.575, -0.54), (z - 0.2, z + 0.2), tone(BEAM, 1.06), 54, 0.006)
            m.box((x - 0.12, x + 0.12), (-0.598, -0.575), (z - 0.12, z + 0.12), (72, 60, 52), 54, 0.006)
            with m.at(x, -0.598, z, 0, 90):
                m.lathe([(0.062, 0), (0.062, 0.02), (0.05, 0.026)], (96, 84, 74), 54, 20)
                m.lathe([(0.052, 0.0), (0.052, 0.04), (0.046, 0.046), (0, 0.046)], (84, 74, 66), 30, 6)
                m.lathe([(0.022, 0.04), (0.022, 0.12), (0.018, 0.124), (0, 0.124)], (108, 92, 78), 54, 10)
            for a in (-0.16, 0.16):
                for b in (-0.16, 0.16):
                    bolt(m, x + a, -0.575, z + b, 0.013, (74, 60, 50))
            z0 = z - h / 2
            P = [(x, -0.21, z0 - 0.26), (x, -0.21, z0), (x, -0.5, z0)]
            for s in (-0.06, 0.06):
                for e in (-1, 1):
                    q = [(px + s + e * 0.006, py, pz) for px, py, pz in P]
                    m.add(q, [(e, 0, 0)] * 3, [(0, 1, 2)], (62, 48, 40), 54)
                m.quad([(x + s - 0.006, -0.21, z0 - 0.26), (x + s + 0.006, -0.21, z0 - 0.26), (x + s + 0.006, -0.5, z0), (x + s - 0.006, -0.5, z0)], (0, -0.7, -0.7), (62, 48, 40), 54)
            m.box((x - 0.09, x + 0.09), (-0.52, -0.21), (z0 - 0.012, z0), (62, 48, 40), 54, 0.003)
    for x in (-2.48, 1.52):
        beam(m, (0, 0, 1), (x, -0.65, 0), -3.7, -1.1, 0.2, 0.32, tone(BEAM, 1.04), up=(0, 1, 0), out=(1, 0, 0))
        for z in (-3.45, -2.4, -1.35):
            for s in (-0.12, 0.12):
                bolt(m, x + s, -0.75, z, 0.014, (74, 60, 50))
                bolt(m, x + s, -0.75, z + 0.1, 0.014, (74, 60, 50))
    for z in (-5.2, -2.8):
        for k in range(1, 13, 3):
            x = -4 + k * pitch + 0.0985
            m.tube([(x, 0.118, z), (x, 0.095, z - 0.3), (x + 0.004, 0.115, z - 0.75)], 0.004, (150, 124, 96), 54, 5)
    return m, (0, 0, 0)


def rebarmat():
    m = Mesh(102)
    r = m.rng
    for x in (-2.5, 0, 2.5):
        for y in (-1, 1):
            m.box((x - 0.07, x + 0.07), (y - 0.07, y + 0.07), (0, 0.105), (150, 152, 150), 26, 0.014)
    ys = [-1.5 + 0.25 * i for i in range(13)]
    xs = [-3.0 + 0.25 * i for i in range(25)]
    for x in xs:
        j = r.uniform(-0.01, 0.01, 2)
        bar(m, (x + j[0], -1.6, 0.128), (x + j[1], 1.6, 0.128), 0.0125, sides=8)
    for y in ys:
        j = r.uniform(-0.01, 0.01, 2)
        bar(m, (-3.1, y + j[0], 0.153), (3.1, y + j[1], 0.153), 0.0125, (150, 100, 60) if r.random() < 0.3 else None, sides=8)
    for i, x in enumerate(xs):
        for k, y in enumerate(ys):
            if (i + k) % 2:
                continue
            m.tube([(x - 0.02, y - 0.02, 0.135), (x, y, 0.171), (x + 0.02, y + 0.02, 0.135)], 0.0035, (64, 60, 58), 54, 4, False)
    return m, (0, 0, 0)


def wheel(m, x, y, z, r0, w, s):
    with m.at(x, y, z, 90 * s, 90):
        rub, hub = (48, 48, 48), (150, 150, 144)
        m.lathe([(0, 0), (r0 * 0.62, 0), (r0 * 0.66, w * 0.05), (r0 * 0.94, w * 0.05), (r0, w * 0.18), (r0, w * 0.82), (r0 * 0.94, w * 0.95), (r0 * 0.66, w * 0.95), (r0 * 0.62, w * 0.8), (r0 * 0.5, w * 0.66), (r0 * 0.24, w * 0.7), (r0 * 0.24, w * 0.95), (0, w * 0.97)], rub, 26, 32)
        m.lathe([(r0 * 0.61, w * 0.82), (r0 * 0.49, w * 0.68), (r0 * 0.25, w * 0.72), (r0 * 0.25, w * 0.97), (r0 * 0.2, w), (0, w)], hub, 30, 28)
        for i in range(24):
            a = i * 15
            with m.at(0, 0, 0, a):
                m.box((r0 * 0.985, r0 * 1.015), (-r0 * 0.05, r0 * 0.05), (w * 0.14, w * 0.86), rub, 26, 0.002)


def mixer():
    m = Mesh(103)
    steel = (74, 76, 76)
    for s in (-1, 1):
        for y in (-0.44, 0.33):
            a, b = np.array((s * 0.38, y, 0.05 if y < 0 else 0.17)), np.array((s * 0.36, -0.005, 0.75))
            pipe(m, a, b, 0.022, steel, 30, 12)
        m.box((s * 0.38 - 0.06, s * 0.38 + 0.06), (-0.5, -0.38), (0, 0.045), (52, 52, 50), 26, 0.01)
        pipe(m, (s * 0.365, -0.29, 0.26), (s * 0.365, 0.28, 0.26), 0.016, steel, 30, 10)
        wheel(m, s * 0.385, 0.33, 0.17, 0.165, 0.11, s)
        with m.at(s * 0.33, 0, 0.75, 90 * s, 90):
            m.lathe([(0.07, 0), (0.07, 0.05), (0.045, 0.055), (0.045, 0.14), (0.03, 0.145), (0, 0.145)], (150, 112, 28), 30, 20)
            for i in range(6):
                with m.at(0.056 * math.cos(i * math.pi / 3), 0.056 * math.sin(i * math.pi / 3), 0.05):
                    m.lathe([(0.009, 0), (0.009, 0.008), (0, 0.009)], steel, 30, 6)
    pipe(m, (-0.42, 0.33, 0.17), (0.42, 0.33, 0.17), 0.02, steel, 30, 10)
    pipe(m, (-0.36, 0.0, 0.26), (0.36, 0.0, 0.26), 0.018, steel, 30, 10)
    m.box((0.18, 0.45), (-0.21, 0.15), (0.21, 0.51), PAINT, 30, 0.03)
    with m.at(0.315, 0, 0):
        louvre(m, -0.09, 0.09, -1, 0.212, 0.27, 0.46, 6, (66, 68, 68))
    with m.at(-0.48, 0, 0.75, -90, 90):
        m.lathe([(0.15, 0.0), (0.16, 0.003), (0.16, 0.012), (0.145, 0.015), (0.145, 0.006), (0.04, 0.006), (0.04, 0.03), (0, 0.03)], (120, 108, 96), 30, 30)
        for i in range(5):
            with m.at(0, 0, 0, i * 72):
                m.box((0.03, 0.15), (-0.01, 0.01), (0.002, 0.014), (120, 108, 96), 30, 0.003)
    with m.at(0, 0.02, 0.79, 0, 28):
        body, ring = (196, 158, 68), (120, 122, 118)
        m.lathe([(0, -0.34), (0.2, -0.335), (0.31, -0.29), (0.37, -0.2), (0.385, -0.1), (0.385, 0.02)], body, 30, 40)
        m.lathe([(0.385, 0.05), (0.375, 0.1), (0.245, 0.4)], body, 30, 40)
        m.lathe([(0.385, 0.02), (0.402, 0.022), (0.402, 0.048), (0.385, 0.05)], ring, 30, 40)
        for i in range(44):
            with m.at(0, 0, -0.005, i * 360 / 44):
                m.box((0.384, 0.412), (-0.013, 0.013), (-0.018, 0.022), (84, 82, 76), 30, 0.004)
        m.lathe([(0.243, 0.4), (0.262, 0.402), (0.27, 0.412), (0.262, 0.424), (0.238, 0.424), (0.232, 0.41)], ring, 30, 40)
        m.lathe([(0.232, 0.41), (0.36, 0.1), (0.37, 0.0), (0.33, -0.2), (0.2, -0.3), (0, -0.31)], (84, 82, 78), 26, 40)
        for i in range(3):
            with m.at(0, 0, 0, i * 120 + 20):
                m.quad([(0.35, -0.01, -0.12), (0.24, 0.03, -0.14), (0.16, 0.05, 0.3), (0.268, -0.01, 0.32)], (0.1, -1, 0.1), (112, 106, 98), 30)
                m.quad([(0.35, -0.002, -0.12), (0.24, 0.038, -0.14), (0.16, 0.058, 0.3), (0.268, -0.002, 0.32)], (-0.1, 1, -0.1), (112, 106, 98), 30)
        for z, c in ((0.16, 0.352), (0.3, 0.292)):
            m.lathe([(c - 0.002, z - 0.012), (c + 0.006, z - 0.01), (c + 0.002, z + 0.01), (c - 0.008, z + 0.012)], tone(body, 0.85), 30, 40)
    return m, (0, 0, 0)


def lights():
    m = Mesh(104)
    for x in (-0.585, 0.585):
        m.box((x - 0.035, x + 0.035), (-0.055, 0.055), (0, 0.022), (46, 46, 44), 26, 0.006)
        pipe(m, (x, 0, 0.022), (x, 0, 0.26), 0.02, (92, 94, 92), 30, 12)
        m.box((x - 0.03, x + 0.03), (-0.03, 0.03), (0.19, 0.28), (54, 54, 52), 30, 0.006)
    for sx in (-1, 1):
        for sy in (-1, 1):
            with m.at(sx * 0.34, 0, 0, 0 if sy < 0 else 180):
                wheel(m, 0, -0.345, 0.17, 0.158, 0.14, 0)
    m.box((-0.55, 0.55), (-0.34, 0.34), (0.19, 0.645), (176, 130, 20), 30, 0.035)
    m.box((-0.47, 0.47), (-0.28, 0.28), (0.64, 0.7), tone(PAINT, 0.78), 30, 0.016)
    for s in (-1, 1):
        frame(m, -0.4, 0.4, *sorted((s * 0.338, s * 0.35)), 0.25, 0.58, 0.02, tone(PAINT, 0.7), 30, 0.003)
        louvre(m, -0.33, 0.08, s, 0.342, 0.3, 0.52, 6, (52, 50, 46))
        with m.at(0.24, s * 0.34, 0.42, 0 if s < 0 else 180, 90):
            m.lathe([(0.03, 0), (0.03, 0.012), (0.018, 0.014), (0.018, 0.022), (0, 0.022)], (80, 80, 76), 30, 16)
    with m.at(0, 0, 0.7):
        m.lathe([(0.1, 0), (0.1, 0.014), (0.062, 0.018), (0.062, 0.1), (0.05, 0.115)], (88, 74, 58), 30, 24)
        m.lathe([(0.045, 0.05), (0.045, 0.79)], (150, 154, 152), 30, 24)
        m.lathe([(0.062, 0.36), (0.062, 0.42), (0.047, 0.425)], (92, 90, 86), 30, 24)
        for i in range(4):
            with m.at(0.082 * math.cos(i * math.pi / 2 + 0.78), 0.082 * math.sin(i * math.pi / 2 + 0.78), 0.014):
                m.lathe([(0.012, 0), (0.012, 0.01), (0, 0.011)], (70, 70, 68), 30, 6)
    m.box((-0.2, 0.2), (-0.13, 0.15), (1.48, 2.39), (72, 71, 67), 30, 0.03)
    m.box((-0.18, 0.18), (-0.142, -0.125), (1.5, 2.37), (44, 44, 43), 30, 0.008)
    for x in (-0.21, 0.196):
        m.box((x, x + 0.014), (-0.12, 0.14), (1.5, 2.37), (96, 94, 88), 30, 0.004)
    for z, on in ((1.63, (40, 92, 58)), (1.905, (142, 104, 30)), (2.18, (122, 40, 32))):
        with m.at(0, -0.14, z, 0, 90):
            m.lathe([(0.12, 0), (0.122, 0.012), (0.108, 0.016), (0.1, 0.012)], (36, 36, 35), 30, 32)
            m.lathe([(0.1, 0.008), (0.088, 0.02), (0.06, 0.03), (0.03, 0.035), (0, 0.036)], on, 37, 32)
        rows = []
        for t in np.linspace(math.radians(-22), math.radians(202), 25):
            q = 0.4 + 0.6 * max(math.sin(t), 0)
            rows.append([(0.114 * math.cos(t), -0.14, z + 0.114 * math.sin(t)), (0.112 * math.cos(t), -0.14 - 0.12 * q, z + 0.112 * math.sin(t) - 0.012)])
        m.grid(rows, (40, 40, 39), 30, flip=True)
        m.grid(rows, (24, 24, 24), 30)
    m.tube([(0.0, 0.15, 1.6), (0.0, 0.19, 1.5), (0.0, 0.13, 1.3), (0.03, 0.055, 1.05), (0.02, 0.055, 0.82)], 0.012, (30, 30, 30), 26, 8)
    return m, (0, 0, 0)


def heap(name, seed, code, pebbles):
    m = Mesh(seed)
    r = m.rng
    _, _, p, _, col, _, idx = lodchain.mesh(os.path.join(KIT, name + ".glb"))
    P = np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
    T = P[idx.reshape(-1, 3)]
    C = col[idx.reshape(-1, 3)][..., :3].mean(1) * 255
    a, b, c = T[:, 0, :2], T[:, 1, :2], T[:, 2, :2]
    det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])

    def drop(q):
        with np.errstate(divide="ignore", invalid="ignore"):
            u = ((b[:, 1] - c[:, 1]) * (q[0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (q[1] - c[:, 1])) / det
            v = ((c[:, 1] - a[:, 1]) * (q[0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (q[1] - c[:, 1])) / det
        ok = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        if not ok.any():
            return None
        z = u * T[:, 0, 2] + v * T[:, 1, 2] + (1 - u - v) * T[:, 2, 2]
        return z[ok].max()

    mid = np.array([(P[:, 0].min() + P[:, 0].max()) / 2, (P[:, 1].min() + P[:, 1].max()) / 2])
    nu, nv = 112, 34
    ph = r.uniform(0, 6, 12)
    H = np.zeros((nv + 1, nu))
    XY = np.zeros((nv + 1, nu, 2))
    ways = [np.array([math.cos(2 * math.pi * i / nu), math.sin(2 * math.pi * i / nu)]) for i in range(nu)]
    reach = np.zeros(nu)
    for i, d in enumerate(ways):
        lo, hi = 0.2, 3.0
        for _ in range(18):
            q = (lo + hi) / 2
            if drop(mid + d * q) is None:
                hi = q
            else:
                lo = q
        reach[i] = lo * 0.999
    edge = reach.copy()
    for _ in range(40):
        edge = np.minimum((np.roll(edge, 1) + 2 * edge + np.roll(edge, -1)) / 4, reach)
    for i, d in enumerate(ways):
        for j in range(nv + 1):
            XY[j, i] = mid + d * edge[i] * (j / nv)
            z = drop(XY[j, i])
            H[j, i] = z if z is not None else H[j - 1, i]
    top = H.max()
    for _ in range(9):
        wide = (np.roll(H, 1, 1) + np.roll(H, -1, 1) + np.roll(H, 3, 1) + np.roll(H, -3, 1) + H * 2) / 6
        tall = wide.copy()
        tall[1:-1] = (wide[:-2] + 2 * wide[1:-1] + wide[2:]) / 4
        tall[-1] = H[-1]
        H = tall
    H *= top / H.max()
    J = np.arange(nv + 1)[:, None] / nv
    slope = np.sin(np.pi * np.clip(J, 0, 1)) ** 0.7
    rill = 0.0
    for size, amp in ((0.9, 0.055), (0.42, 0.034), (0.19, 0.018), (0.09, 0.009)):
        grid = r.uniform(-1, 1, (64, 64))
        q = XY / size + 32
        k = np.floor(q).astype(int)
        f = q - k
        f = f * f * (3 - 2 * f)
        kx, ky = k[..., 0] % 63, k[..., 1] % 63
        low = grid[kx, ky] * (1 - f[..., 0]) + grid[kx + 1, ky] * f[..., 0]
        high = grid[kx, ky + 1] * (1 - f[..., 0]) + grid[kx + 1, ky + 1] * f[..., 0]
        rill = rill + amp * (low * (1 - f[..., 1]) + high * f[..., 1])
    H += slope * rill - slope * 0.03
    base = np.array({"sand": (148, 122, 87), "spoil": (86, 73, 57)}[name], float)
    lum = 1 + rill * slope * 1.5 + r.normal(0, 0.025, H.shape)
    lum = np.repeat(lum[..., None], 3, 2) * (0.9 + 0.16 * J[..., None])
    G = np.concatenate([np.concatenate([XY, H[..., None]], 2), np.concatenate([XY[:, :1], H[:, :1, None]], 2)], 1)
    L = np.concatenate([lum, lum[:, :1]], 1)
    m.grid(G, base * L, code, flip=False)
    n = np.cross(G[1, 0] - G[0, 0], G[1, 1] - G[1, 0])
    if n[2] < 0:
        m.N[-1] = -m.N[-1]
        m.F[-1] = m.F[-1][:, ::-1]
    for _ in range(pebbles):
        j = int(nv * r.beta(3.2, 1.3))
        i = r.integers(nu)
        s = r.uniform(0.012, 0.04) * (1.6 if r.random() < 0.12 else 1)
        with m.at(*XY[j, i], H[j, i] + s * 0.25, r.uniform(0, 360), r.uniform(-30, 30)):
            e = r.uniform(0.65, 1.1, 2)
            m.box((-s, s), (-s * e[0], s * e[0]), (-s * 0.7 * e[1], s * 0.7 * e[1]), tone(base, r.uniform(0.75, 1.3)), code, s * 0.4)
    return m, (0, 0, 0)


def sand():
    return heap("sand", 105, 60, 150)


def spoil():
    return heap("spoil", 106, 36, 260)


def core():
    m = Mesh(107)
    r = m.rng
    ply = (118, 86, 58)
    for z0, z1, c in ((0.0, 3.25, (160, 164, 138)), (3.32, 6.4, (172, 174, 148))):
        for i in range(4):
            x0, x1 = -1.996 + i, -1.004 + i
            m.box((x0, x1), (-0.15, 0.15), (z0, z1), tone(c, r.uniform(0.95, 1.04)), 10, 0.009)
            for s in (-1, 1):
                for x in (x0 + 0.245, x0 + 0.745):
                    for z in (z0 + 0.55, z0 + 1.55, z0 + 2.55):
                        with m.at(x, s * 0.15, z, 0 if s < 0 else 180, 90):
                            m.lathe([(0.034, 0.0), (0.03, 0.004), (0.024, 0.002), (0.02, 0.0006), (0, 0.0006)], tone(c, 0.5), 10, 18)
                for z in (z0 + 0.8, z0 + 1.6, z0 + 2.4):
                    m.box((x0 + 0.004, x1 - 0.004), sorted((s * 0.149, s * 0.154)), (z - 0.012, z + 0.012), tone(c, 0.62), 10, 0.001)
                m.box((x0 + 0.482, x0 + 0.506), sorted((s * 0.149, s * 0.154)), (z0 + 0.01, z1 - 0.01), tone(c, 0.62), 10, 0.001)
    m.box((-2, 2), (-0.125, 0.125), (3.24, 3.33), (132, 131, 120), 10, 0)
    for s in (-1, 1):
        for x in (-1.5, 0.0, 1.5):
            m.box((x - 0.13, x + 0.13), sorted((s * 0.148, s * 0.16)), (3.03, 3.2), ply, 52, 0.003)
            for a in (-0.09, 0.09):
                bolt(m, x + a, s * 0.16, 3.115, 0.009, (90, 86, 80), 0 if s < 0 else 180)
    for i in range(16):
        x = -1.875 + i * 0.25
        for y in (-0.095, 0.095):
            bar(m, (x, y, 6.36), (x, y, 6.6), 0.0095, sides=8)
    return m, (0, 0, 0)


def framebay():
    m = Mesh(108)
    r = m.rng
    red = (106, 69, 42)
    H = 3.07
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 1.84, sy * 1.84
            m.box((x - 0.16, x + 0.16), (y - 0.16, y + 0.16), (0, 0.028), (58, 55, 52), 34, 0.004)
            beam(m, (0, 0, 1), (x, y, 0), 0.028, H, 0.24, 0.2, tone(red, r.uniform(0.92, 1.08)), 30, 0.014, 0.008, up=(0, 1, 0), out=(1, 0, 0))
            for a in (-0.13, 0.13):
                for b in (-0.13, 0.13):
                    bolt(m, x + a, y + b, 0.028, 0.016, (70, 66, 62), 0, 0)
            m.box((x - 0.012, x + 0.012), (y - 0.115, y + 0.115), (0.028, 0.12), tone(red, 0.9), 30, 0.002)
            for z in (2.86, 2.93, 3.0):
                for d in (-0.05, 0.05):
                    bolt(m, x + d, y - sy * 0.12, z, 0.0105, (80, 74, 70), 180 if sy < 0 else 0)
    for s in (-1, 1):
        beam(m, (1, 0, 0), (0, s * 1.84, 2.95), -1.74, 1.74, 0.24, 0.15, tone(red, r.uniform(0.94, 1.06)), 30, 0.014, 0.007)
        beam(m, (0, 1, 0), (s * 1.84, 0, 2.95), -1.72, 1.72, 0.24, 0.15, tone(red, r.uniform(0.94, 1.06)), 30, 0.014, 0.007, out=(1, 0, 0))
        for t in (-1, 1):
            for a, b in (((s * 1.84, t * 1.76, 2.24), (s * 1.84, t * 1.13, 2.84)), ((t * 1.76, s * 1.84, 2.24), (t * 1.13, s * 1.84, 2.84))):
                a, b = np.array(a), np.array(b)
                d = (b - a) / np.linalg.norm(b - a)
                side = np.array((1.0, 0, 0)) if abs(d[0]) < 0.1 else np.array((0, 1.0, 0))
                beam(m, d, a, 0, np.linalg.norm(b - a), 0.09, 0.08, tone(red, 1.06), 30, 0.008, 0.006, up=np.cross(side, d), out=side)
    for x in (-0.62, 0.62):
        beam(m, (0, 1, 0), (x, 0, 2.97), -1.76, 1.76, 0.16, 0.1, tone(red, 0.98), 30, 0.011, 0.006, out=(1, 0, 0))
        for s in (-1, 1):
            m.box((x + 0.008, x + 0.016), sorted((s * 1.68, s * 1.82)), (2.91, 3.03), (60, 58, 56), 30, 0.002)
            for z in (2.94, 3.0):
                bolt(m, x + 0.016, s * 1.75, z, 0.009, (84, 80, 76), 90)
    deck = (58, 61, 64)
    for k in range(8):
        x0 = -1.74 + k * 0.295
        w = 0.295
        prof = [(x0, 3.068), (x0 + w * 0.12, 3.068), (x0 + w * 0.2, 3.096), (x0 + w * 0.62, 3.096), (x0 + w * 0.7, 3.068), (x0 + w, 3.068)]
        tint = tone(deck, r.uniform(0.86, 1.14))
        for (xa, za), (xb, zb) in zip(prof, prof[1:]):
            for drop, n in ((0.0, 1), (0.004, -1)):
                m.quad([(xa, -1.74, za - drop), (xb, -1.74, zb - drop), (xb, 1.74, zb - drop), (xa, 1.74, za - drop)], (n * (za - zb), 0, n * (xb - xa)), tint if n > 0 else tone(tint, 0.7), 30)
        for y in (-1.66, -0.6, 0.6, 1.66):
            with m.at(x0 + w * 0.85, y, 3.068):
                m.lathe([(0.02, 0), (0.02, 0.004), (0.011, 0.004), (0.011, 0.012), (0, 0.013)], (104, 102, 98), 30, 10)
    return m, (0, 0, 0)


def vault():
    m = Mesh(109)
    r = m.rng
    green = (108, 118, 100)
    for x in (-0.72, 0.72):
        m.box((x - 0.14, x + 0.14), (-0.58, 0.58), (0, 0.13), (98, 96, 93), 30, 0.012)
        for s in (-1, 1):
            m.box((x - 0.09, x + 0.09), sorted((s * 0.574, s * 0.582)), (0.035, 0.095), (28, 28, 27), 26, 0)
    m.box((-0.98, 0.98), (-0.55, 0.55), (0.13, 1.21), green, 30, 0.022)
    for s in (-1, 1):
        for x in (-0.9, -0.3, 0.3, 0.9):
            m.box((x - 0.03, x + 0.03), sorted((s * 0.545, s * 0.566)), (0.17, 1.16), tone(green, 0.72), 30, 0.006)
        m.box((-0.94, 0.94), sorted((s * 0.545, s * 0.57)), (0.31, 0.4), tone(green, 0.74), 30, 0.008)
    m.box((-1.01, 1.01), (-0.585, 0.585), (1.19, 1.29), tone(green, 1.14), 30, 0.012)
    P = [[(x, y, z) for y, z in ((-0.58, 1.285), (-0.5, 1.34), (-0.1, 1.49), (0.0, 1.5), (0.1, 1.49), (0.5, 1.34), (0.58, 1.285))] for x in (-1.005, 1.005)]
    m.grid(P, tone(green, 1.2), 30)
    for e in (-1, 1):
        q = [(e * 1.005, 0, 1.285)] + [(e * 1.005, y, z) for _, y, z in P[0]]
        m.add(q, [(e, 0, 0)] * len(q), [(0, i, i + 1) for i in range(1, len(q) - 1)], tone(green, 1.05), 30)
    for x in (-0.968, -0.33, 0.33, 0.968):
        rows = []
        for y, z in ((-0.585, 1.285), (-0.5, 1.345), (-0.1, 1.496), (0, 1.506), (0.1, 1.496), (0.5, 1.345), (0.585, 1.285)):
            rows.append([(x - 0.032, y, z), (x - 0.028, y, z + 0.016), (x + 0.028, y, z + 0.016), (x + 0.032, y, z)])
        m.grid(np.transpose(rows, (1, 0, 2)), tone(green, 0.76), 30)
    for x in (-0.5, 0.5):
        frame(m, x - 0.14, x + 0.14, -0.578, -0.548, 0.94, 1.16, 0.022, (122, 124, 122), 30, 0.004)
        m.box((x - 0.12, x + 0.12), (-0.557, -0.548), (0.96, 1.14), (84, 86, 84), 30, 0.003)
        m.box((x - 0.045, x + 0.045), (-0.58, -0.555), (0.975, 1.045), (176, 132, 26), 30, 0.01)
        m.tube([(x - 0.026, -0.568, 1.04), (x - 0.026, -0.568, 1.085), (x, -0.568, 1.105), (x + 0.026, -0.568, 1.085), (x + 0.026, -0.568, 1.04)], 0.007, (150, 152, 150), 30, 8)
        m.box((x - 0.035, x + 0.035), (-0.59, -0.58), (1.12, 1.2), (110, 112, 110), 30, 0.004)
    for s in (-1, 1):
        m.tube([(s * 0.975, -0.18, 0.86), (s * 1.0, -0.18, 0.94), (s * 1.0, 0.18, 0.94), (s * 0.975, 0.18, 0.86)], 0.011, (196, 196, 192), 30, 10)
        for y in (-0.18, 0.18):
            m.box(sorted((s * 0.975, s * 0.988)), (y - 0.035, y + 0.035), (0.8, 0.9), (118, 120, 118), 30, 0.004)
            bolt(m, s * 0.988, y, 0.825, 0.007, (90, 90, 88), 90 * s)
        for z in (0.3, 0.55, 1.08):
            for y in (-0.48, 0.48):
                m.box(sorted((s * 0.975, s * 0.986)), (y - 0.03, y + 0.03), (z - 0.05, z + 0.05), tone(green, 0.76), 30, 0.004)
    return m, (0, 0, 0)


ALL = {f.__name__: f for f in (pilewall, rebarmat, mixer, lights, sand, spoil, core, vault, framebay)}
