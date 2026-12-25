import math

import numpy as np

import parts as p
from shape import Mesh


def ac():
    m = Mesh(41)
    p.aircon(m, 0, 0, 0, w=0.8, h=0.54, d=0.3)
    return m, (0, 0, 0)


def blockwall():
    m = Mesh(42)
    r = m.rng
    m.box((-2, 2), (-0.085, 0.085), (0, 0.14), (96, 95, 92), 26, 0.016, "-z")
    m.box((-1.985, 1.985), (-0.058, 0.058), (0.13, 1.55), (62, 62, 61), 26, 0, "-z")
    rows, high, long = 7, 0.2, 0.4
    for k in range(rows):
        z = 0.14 + k * high
        x = -2.0 - (long / 2 if k % 2 else 0)
        while x < 1.99:
            a, b = max(x, -2.0), min(x + long, 2.0)
            x += long
            if b - a < 0.05:
                continue
            tint = p.tone((112, 112, 110), r.uniform(0.84, 1.12))
            d = 0.075 + r.uniform(-0.003, 0.003)
            lo, hi = (a + 0.005, b - 0.005), (z + 0.005, z + high - 0.005)
            if k == 5 and -0.9 < (a + b) / 2 < 0.9:
                for u0, u1, w0, w1 in ((lo[0], lo[0] + 0.05, *hi), (lo[1] - 0.05, lo[1], *hi), (lo[0] + 0.05, lo[1] - 0.05, hi[0], hi[0] + 0.045), (lo[0] + 0.05, lo[1] - 0.05, hi[1] - 0.045, hi[1])):
                    m.box((u0, u1), (-d, d), (w0, w1), tint, 50, 0.005)
                for u in p.spread(lo[0] + 0.125, lo[1] - 0.125, 3):
                    m.box((u - 0.009, u + 0.009), (-0.067, 0.067), (hi[0] + 0.04, hi[1] - 0.04), tint, 50, 0.004, "-z +z")
                continue
            m.box(lo, (-d, d), hi, tint, 50, 0.007)
    x = -2.0
    for i in range(10):
        m.box((x + 0.003, x + 0.397), (-0.1, 0.1), (1.542, 1.595), p.tone((144, 146, 147), r.uniform(0.92, 1.05)), 26, 0.014)
        x += 0.4
    return m, (0, 0, 0)


def stonefence():
    m = Mesh(43)
    r = m.rng
    tint = lambda f=1.0: p.tone((134, 128, 118), f * r.uniform(0.94, 1.05))
    for i in range(5):
        a = -2.0 + i * 0.8
        m.box((a + 0.004, a + 0.796), (-0.12, 0.12), (0, 0.255), tint(0.8), 26, 0.016, "-z")
        m.box((a + 0.004, a + 0.796), (-0.145, 0.145), (0.255, 0.325), tint(0.96), 26, 0.016)
    for x in (-1.0, 1.0):
        m.box((x - 0.13, x + 0.13), (-0.13, 0.13), (0.322, 0.86), tint(), 26, 0.02, "-z")
        for sy in (-1, 1):
            m.box((x - 0.075, x + 0.075), sorted((sy * 0.128, sy * 0.142)), (0.42, 0.77), tint(1.04), 26, 0.008)
        m.box((x - 0.16, x + 0.16), (-0.16, 0.16), (0.855, 0.915), tint(1.03), 26, 0.018)
        b, t = 0.155, 0.05
        ring = [(x - b, -b, 0.913), (x + b, -b, 0.913), (x + b, b, 0.913), (x - b, b, 0.913)]
        top = [(x - t, -t, 0.99), (x + t, -t, 0.99), (x + t, t, 0.99), (x - t, t, 0.99)]
        for i, n in enumerate(((0, -1, 1.4), (1, 0, 1.4), (0, 1, 1.4), (-1, 0, 1.4))):
            j = (i + 1) % 4
            m.quad([ring[i], ring[j], top[j], top[i]], n, tint(1.04), 26)
        m.quad(top, (0, 0, 1), tint(1.06), 26)
    for z, rad in ((0.55, 0.045), (0.8, 0.055)):
        for a, b in ((-2.0, -1.12), (-0.88, 0.88), (1.12, 2.0)):
            n = max(2, round((b - a) / 0.44))
            m.box((a, b), (-rad, rad), (z - rad, z + rad), tint(1.02), 26, rad * 0.42)
    for a, b in ((-2.0, -1.13), (-0.87, 0.87), (1.13, 2.0)):
        for x in p.spread(a + 0.2, b - 0.2, max(2, round((b - a) / 0.44))):
            m.box((x - 0.04, x + 0.04), (-0.035, 0.035), (0.59, 0.75), tint(), 26, 0.012, "-z +z")
            m.box((x - 0.04, x + 0.04), (-0.035, 0.035), (0.32, 0.51), tint(), 26, 0.012, "-z +z")
    return m, (0, 0, 0)


def guardrail():
    m = Mesh(44)
    steel, zinc = (180, 181, 177), (150, 152, 150)
    prof = []
    for i in range(33):
        t = i / 32
        z = 0.64 + 0.32 * t
        prof.append((-0.055 + 0.036 * math.cos(4 * math.pi * t), z))
    rows = [[(x, y, z) for y, z in prof] for x in np.linspace(-2, 2, 9)]
    m.grid(rows, steel, 30, flip=False)
    m.grid([[(x, y + 0.004, z) for x, y, z in r] for r in rows], p.tone(steel, 0.8), 30, flip=True)
    for z in (0.64, 0.96):
        m.tube([(-2, -0.021, z), (2, -0.021, z)], 0.008, steel, 30, 6)
    for x in (-1.96, 1.96):
        for z in (0.7, 0.76, 0.84, 0.9):
            with m.at(x, -0.055 + 0.036 * math.cos(4 * math.pi * (z - 0.64) / 0.32) - 0.002, z, 0, 90):
                m.lathe([(0.014, 0.0), (0.014, 0.008), (0.007, 0.013), (0, 0.013)], zinc, 30, 6)
    for x in (-1.0, 1.0):
        with m.at(x, 0.03, 0):
            m.lathe([(0.075, 0), (0.075, 0.05), (0.06, 0.062)], (118, 114, 106), 26, 20)
            m.lathe([(0.052, 0.05), (0.052, 0.985), (0.044, 0.997), (0, 1.0)], zinc, 30, 20)
            m.lathe([(0.056, 0.9), (0.056, 0.95)], (190, 170, 96), 30, 20)
            m.box((-0.045, 0.045), (-0.075, -0.04), (0.68, 0.92), p.tone(zinc, 0.8), 30, 0.008)
            for z in (0.76, 0.84):
                with m.at(0, -0.118, z, 0, 90):
                    m.lathe([(0.019, 0), (0.019, 0.006), (0.012, 0.012), (0.012, 0.018), (0, 0.018)], zinc, 30, 6)
    return m, (0, 0, 0)


def bench():
    m = Mesh(45)
    r = m.rng
    wood = lambda: p.tone((146, 108, 72), r.uniform(0.88, 1.1))
    for i in range(5):
        y = -0.225 + i * 0.082
        m.box((-0.8, 0.8), (y, y + 0.07), (0.425, 0.46), wood(), 22, 0.009)
    for i in range(3):
        z = 0.53 + i * 0.115
        y = 0.165 + i * 0.024
        with m.at(0, y, z, 0, -12):
            m.box((-0.8, 0.8), (-0.015, 0.015), (0, 0.1), wood(), 22, 0.009)
    for x in (-0.66, 0.66):
        steel = (47, 48, 50)
        w = 0.024
        m.box((x - w, x + w), (-0.215, -0.175), (0, 0.4), steel, 30, 0.006, "-z")
        m.box((x - w, x + w), (0.14, 0.18), (0, 0.4), steel, 30, 0.006, "-z")
        m.box((x - w, x + w), (-0.25, 0.25), (0, 0.022), steel, 30, 0.006)
        m.box((x - w, x + w), (-0.225, 0.19), (0.392, 0.425), steel, 30, 0.006)
        with m.at(x, 0.176, 0.4, 0, -12):
            m.box((-w, w), (-0.004, 0.03), (0, 0.45), steel, 30, 0.006)
        for i in range(5):
            y = -0.19 + i * 0.082
            with m.at(x, y, 0.4595):
                m.lathe([(0.011, 0), (0.009, 0.004), (0, 0.006)], (96, 98, 100), 30, 10)
    return m, (0, 0, 0)


def lamp():
    m = Mesh(46)
    grey, dark = (112, 114, 113), (84, 86, 86)
    px, py = -0.14, 0.81
    m.box((px - 0.18, px + 0.18), (py - 0.17, py + 0.17), (0, 0.1), (109, 103, 94), 26, 0.02, "-z")
    m.box((px - 0.13, px + 0.13), (py - 0.13, py + 0.13), (0.1, 0.122), dark, 30, 0.006, "-z")
    for sx in (-1, 1):
        for sy in (-1, 1):
            with m.at(px + sx * 0.098, py + sy * 0.098, 0.12):
                m.lathe([(0.02, 0), (0.02, 0.014), (0.01, 0.014), (0.01, 0.036), (0, 0.038)], (140, 142, 140), 30, 6)
    with m.at(px, py, 0):
        m.lathe([(0.088, 0.12), (0.088, 0.6), (0.078, 0.625), (0.058, 0.635)], grey, 30, 24)
        m.lathe([(0.058, 0.63), (0.05, 2.6), (0.044, 4.72), (0.036, 4.76), (0, 4.77)], grey, 30, 24)
        m.box((-0.035, 0.035), (-0.094, -0.08), (0.24, 0.5), dark, 30, 0.006, "+y")
        for z in (1.7, 3.2):
            m.lathe([(0.059, z), (0.062, z + 0.01), (0.062, z + 0.04), (0.055, z + 0.05)], dark, 30, 24)
    arm = []
    for i in range(15):
        t = i / 14
        arm.append((px, py - 0.02 - 1.12 * t, 4.45 + 0.46 * math.sin(t * math.pi / 2)))
    m.tube(arm, 0.027, grey, 30, 12)
    head = [(0.0, 0.03), (0.06, 0.05), (0.2, 0.088), (0.45, 0.1), (0.62, 0.075), (0.68, 0.02)]
    ys = -0.3 - np.array([h[0] for h in head])
    top, low = [], []
    for y, (_, w) in zip(ys, head):
        ring = [(px + w * math.cos(a) * 1.25, y, 4.905 + max(0.35 * w, 0.012) * math.sin(a) * 1.8) for a in np.linspace(0, math.pi, 13)]
        top.append(ring)
        low.append([(px + w * 1.25 * s, y, 4.9 - 0.012) for s in np.linspace(1, -1, 13)])
    m.grid(top, grey, 30, flip=False)
    m.grid(low, dark, 30, flip=True)
    for a in (0, 12):
        m.grid([[t[a], l[a]] for t, l in zip(top, low)], grey, 30, flip=a == 0)
    m.box((px - 0.075, px + 0.075), (-0.86, -0.46), (4.868, 4.89), (214, 210, 196), 30, 0.008, "+z")
    m.box((px - 0.05, px + 0.05), (-0.72, -0.5), (4.95, 4.99), dark, 30, 0.012, "-z")
    for z in (3.55, 2.62):
        m.tube([(px, py, z), (0.3, py, z)], 0.012, dark, 30, 8)
        with m.at(0.3, py, z, 90, 90):
            m.lathe([(0, -0.006), (0.018, 0), (0.018, 0.012), (0, 0.018)], dark, 30, 10)
    rows = [[(px + 0.09 + 0.33 * j / 10, py + 0.012 * math.sin(j * 0.7 + i * 0.5), 3.54 - 0.91 * i / 8) for j in range(11)] for i in range(9)]
    m.grid(rows, (62, 88, 128), 14, flip=True)
    m.grid([[(x, y + 0.004, z) for x, y, z in r] for r in rows], (56, 80, 116), 14)
    return m, (0, 0, 0)


def awning():
    m = Mesh(47)
    red, white = np.array((172, 74, 72.0)), np.array((206, 199, 186.0))
    n, sub = 12, 8
    high, low, back, front = 1.29, 0.31, 0.56, -0.56
    w = 4.0 / n
    for i in range(n):
        a = -2.0 + i * w
        rgb, other = (white, red) if i % 2 else (red, white)
        xs = [a + w * j / sub for j in range(sub + 1)]
        soft = np.array([0.24 if j in (0, sub) else 0.0 for j in range(sub + 1)])[:, None]
        stripe = rgb * (1 - soft) + other * soft
        dye = lambda rows, k: np.stack([stripe * (k * (1.05 - 0.09 * r / (rows - 1))) for r in range(rows)])
        sag = lambda s, t: -0.028 * math.sin(math.pi * t) - 0.012 * math.sin(math.pi * s) * math.sin(math.pi * t)
        top = [[(x, back + (front - back) * k / 8, high + (low - high) * k / 8 + sag(j / sub, k / 8)) for j, x in enumerate(xs)] for k in range(9)]
        m.grid(top, dye(9, 1.0), 14, flip=True)
        m.grid([[(x, y, z - 0.008) for x, y, z in r] for r in top], dye(9, 0.7), 14, flip=False)
        fall = []
        for k in range(5):
            t = k / 4
            fall.append([(x, front - 0.004 - 0.012 * math.sin(math.pi * j / sub) * t, low - t * (0.17 + 0.12 * math.sin(math.pi * j / sub) ** 0.7)) for j, x in enumerate(xs)])
        m.grid(fall, dye(5, 0.98), 14, flip=True)
        m.grid([[(x, y + 0.007, z) for x, y, z in r] for r in fall], dye(5, 0.7), 14, flip=False)
        m.tube(fall[-1], 0.005, p.tone(rgb, 0.85), 14, 5, False)
    steel = (52, 53, 55)
    m.box((-2.0, 2.0), (0.53, 0.583), (1.24, 1.328), steel, 30, 0.01)
    m.tube([(-1.98, front + 0.012, low - 0.012), (1.98, front + 0.012, low - 0.012)], 0.016, steel, 30, 10)
    for x in (-1.92, 0.0, 1.92):
        m.tube([(x, 0.55, 0.1), (x, front + 0.03, low - 0.03)], 0.014, steel, 30, 8)
        m.tube([(x, 0.55, 1.17), (x, front + 0.03, low - 0.05)], 0.012, steel, 30, 8)
        m.box((x - 0.035, x + 0.035), (0.545, 0.575), (0.03, 0.17), steel, 30, 0.006)
    return m, (0, 0, 0)


def shutter():
    m = Mesh(48)
    w, h = 3.72, 2.18
    n = 28
    prof = []
    for i in range(n):
        z = 0.05 + h * i / n
        for t, y in ((0.0, 0.0), (0.12, -0.02), (0.32, -0.032), (0.55, -0.034), (0.78, -0.024), (0.93, -0.004), (0.97, 0.004)):
            prof.append((y, z + t * h / n))
    for half in (0, 1):
        x0, x1 = (-w / 2, 0) if half == 0 else (0, w / 2)
        m.grid([[(x, y, z) for y, z in prof] for x in p.spread(x0, x1, 5)], (124, 125, 124), 30, flip=False)
    m.quad([(-w / 2, 0.03, 0.05), (w / 2, 0.03, 0.05), (w / 2, 0.03, h + 0.05), (-w / 2, 0.03, h + 0.05)], (0, 1, 0), (100, 100, 99), 30)
    frame = (146, 146, 141)
    for sx in (-1, 1):
        m.box(sorted((sx * 1.84, sx * 2.0)), (-0.13, 0.13), (0, 2.2), frame, 30, 0.012, "-z")
        m.box(sorted((sx * 1.835, sx * 1.86)), (-0.07, -0.05), (0.02, 2.18), (70, 71, 72), 30, 0.003)
    m.box((-1.93, 1.93), (-0.27, 0.27), (2.17, 2.58), frame, 30, 0.02)
    for sx in (-1, 1):
        m.box(sorted((sx * 1.9, sx * 2.0)), (-0.3, 0.3), (2.14, 2.61), frame, 30, 0.02)
    for x in (-0.95, 0, 0.95):
        m.box((x - 0.012, x + 0.012), (-0.282, -0.268), (2.18, 2.57), p.tone(frame, 0.82), 30, 0.004)
    for x in p.spread(-1.8, 1.8, 9):
        with m.at(x, -0.27, 2.23, 0, 90):
            m.lathe([(0.011, 0), (0.009, 0.004), (0, 0.006)], (104, 105, 104), 30, 8)
    m.box((-1.86, 1.86), (-0.05, 0.03), (0.012, 0.1), (64, 63, 63), 30, 0.01)
    for x in (-0.62, 0.62):
        m.tube([(x - 0.07, -0.05, 0.07), (x - 0.07, -0.085, 0.07), (x + 0.07, -0.085, 0.07), (x + 0.07, -0.05, 0.07)], 0.008, (150, 151, 150), 30, 8)
    with m.at(0, -0.05, 0.06, 0, 90):
        m.lathe([(0.03, 0), (0.03, 0.006), (0.012, 0.01), (0, 0.01)], (150, 151, 150), 30, 16)
    m.box((-2.0, 2.0), (-0.15, 0.15), (0, 0.014), (92, 90, 86), 26, 0.004, "-z")
    return m, (0, 0, 0)


def insulator(m, x, y, z):
    with m.at(x, y, z):
        m.lathe([(0.014, -0.02), (0.014, 0.02)], (70, 71, 72), 30, 8)
        m.lathe([(0.026, 0.015), (0.058, 0.022), (0.06, 0.03), (0.032, 0.052), (0.052, 0.06), (0.053, 0.068), (0.029, 0.09), (0.045, 0.098), (0.045, 0.106), (0.024, 0.122), (0.03, 0.134), (0.028, 0.15), (0.014, 0.158), (0, 0.16)], (168, 164, 154), 30, 18)


def clamp(m, z, r, rgb):
    m.lathe([(r, z - 0.03), (r + 0.011, z - 0.03), (r + 0.011, z + 0.03), (r, z + 0.03)], rgb, 30, 24)
    for sx in (-1, 1):
        m.box(sorted((sx * (r + 0.004), sx * (r + 0.05))), (-0.014, 0.014), (z - 0.026, z + 0.026), rgb, 30, 0.004)
        with m.at(sx * (r + 0.03), -0.014, z, 0, 90):
            m.lathe([(0.011, 0), (0.011, 0.009), (0, 0.011)], (150, 151, 150), 30, 6)


def pole():
    m = Mesh(49)
    steel, dark = (118, 119, 119), (96, 97, 96)
    m.box((-0.21, 0.21), (-0.21, 0.21), (0, 0.12), (109, 108, 106), 30, 0.022, "-z")
    radius = lambda z: 0.165 - 0.05 * z / 7.75
    m.lathe([(radius(z), z) for z in (0.1, 0.42, 1.0, 2.0, 3.2, 4.4, 5.6, 6.8, 7.75)], (124, 121, 113), 26, 28)
    m.lathe([(radius(0.12) + 0.01, 0.12), (radius(0.42) + 0.012, 0.41), (radius(0.42), 0.42)], (38, 37, 35), 30, 28)
    for a, b in ((0.68, 0.98), (1.24, 1.54)):
        m.lathe([(radius(a), a), (radius(a) + 0.006, a + 0.004), (radius(b) + 0.006, b - 0.004), (radius(b), b)], (126, 100, 44), 30, 28)
    m.lathe([(0.115, 7.74), (0.118, 7.76), (0.1, 7.815), (0.06, 7.842), (0, 7.85)], steel, 30, 24)
    m.box((-0.12, 0.12), (-0.174, -0.144), (1.92, 2.48), (109, 110, 110), 30, 0.01)
    for z in (1.98, 2.42):
        for x in (-0.09, 0.09):
            with m.at(x, -0.174, z, 0, 90):
                m.lathe([(0.011, 0), (0.009, 0.005), (0, 0.007)], dark, 30, 8)
    for i in range(9):
        z = 2.2 + i * 0.45
        s = -1 if i % 2 == 0 else 1
        r = radius(z)
        m.tube([(s * (r - 0.01), 0, z), (s * (r + 0.17), 0, z), (s * (r + 0.183), 0, z + 0.012), (s * (r + 0.186), 0, z + 0.036)], 0.0095, steel, 30, 8)
        with m.at(s * r, 0, z, 90 * s, 90):
            m.lathe([(0.022, 0), (0.022, 0.01), (0.012, 0.014)], dark, 30, 6)
    m.tube([(0.1, 0, 4.91), (0.18, -0.12, 4.92), (0.2, -0.5, 4.93), (0.2, -0.8, 4.92)], 0.024, steel, 30, 12)
    clamp(m, 4.91, radius(4.91), dark)
    top, low = [], []
    for y, w in ((-0.75, 0.03), (-0.78, 0.055), (-0.86, 0.075), (-1.1, 0.08), (-1.2, 0.066), (-1.245, 0.03)):
        top.append([(0.2 + w * math.cos(a), y, 4.9 + w * math.sin(a)) for a in np.linspace(0, math.pi, 13)])
        low.append([(0.2 + w * s, y, 4.898) for s in np.linspace(1, -1, 13)])
    m.grid(top, steel, 30)
    m.grid(low, dark, 30, flip=True)
    m.box((0.145, 0.255), (-1.17, -0.88), (4.862, 4.892), (212, 208, 194), 30, 0.012, "+z")
    can = (112, 113, 113)
    with m.at(0, -0.42, 0):
        m.lathe([(0.0, 5.6), (0.17, 5.6), (0.19, 5.615), (0.19, 5.65), (0.182, 5.665), (0.182, 6.17), (0.19, 6.185), (0.19, 6.21)], can, 30, 32)
        m.lathe([(0.205, 6.2), (0.213, 6.21), (0.213, 6.235), (0.2, 6.25), (0.08, 6.268), (0, 6.27)], can, 30, 32)
        for i in range(18):
            a = i * 2 * math.pi / 18
            if abs(math.cos(a + math.pi / 2 * 0)) < 0.2 and math.sin(a) > 0:
                continue
            with m.at(0, 0, 0, math.degrees(a)):
                m.box((0.18, 0.262), (-0.006, 0.006), (5.72, 6.1), p.tone(can, 0.94), 30, 0.004, "-x")
        for x in (-0.08, 0.08):
            with m.at(x, 0, 6.255):
                m.lathe([(0.03, 0), (0.036, 0.012), (0.022, 0.024), (0.034, 0.034), (0.02, 0.046), (0.03, 0.055), (0.014, 0.072), (0, 0.074)], (168, 164, 154), 30, 16)
        m.box((-0.05, 0.05), (-0.196, -0.18), (5.9, 6.02), (150, 151, 148), 30, 0.004, "+y")
    for z in (5.78, 6.13):
        m.box((-0.04, 0.04), (-0.27, -0.09), (z - 0.03, z + 0.03), dark, 30, 0.008)
        clamp(m, z, radius(z), dark)
    for sx in (-1, 1):
        m.tube([(sx * 0.08, -0.42, 6.32), (sx * 0.2, -0.36, 6.47), (sx * 0.42, -0.2, 6.62), (sx * 0.62, -0.045, 6.66)], 0.008, (24, 24, 25), 30, 7)
    for z, a, b, spots, brace in ((6.65, -0.188, 1.312, (0.25, 1.25), (1.08, 6.14)), (7.2, -0.238, 1.662, (0.15, 0.6, 1.6), (1.37, 6.69)), (7.75, -0.138, 0.962, (0.3, 0.95), (0.79, 7.24))):
        y0 = -0.045
        m.box((a, b), (-0.05, -0.044), (z - 0.046, z + 0.046), steel, 30, 0.002)
        for s in (-1, 1):
            m.box((a, b), (-0.048, 0.03), sorted((z + s * 0.05, z + s * 0.042)), steel, 30, 0.003)
        m.box((a, a + 0.007), (-0.048, 0.03), (z - 0.046, z + 0.046), steel, 30, 0.002)
        m.box((b - 0.007, b), (-0.048, 0.03), (z - 0.046, z + 0.046), steel, 30, 0.002)
        clamp(m, z, radius(z), dark)
        m.tube([(radius(brace[1]) - 0.01, 0, brace[1]), (brace[0], 0, z - 0.045)], 0.014, dark, 30, 8)
        with m.at(brace[0], -0.052, z, 0, 90):
            m.lathe([(0.015, 0), (0.015, 0.01), (0, 0.013)], (150, 151, 150), 30, 6)
        for x in spots:
            insulator(m, x, 0, z + 0.05)
    return m, (0, 0, 0)


def wires(seed, length, lines):
    m = Mesh(seed)
    n = max(16, round(length / 0.5))
    for x, top, sag, r, rgb in lines:
        path = [(x, length / 2 - length * i / n, top - sag * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]
        m.tube(path, r, rgb, 30, 6, False)
    return m, (0, 0, 0)


STRUNG = ((0.25, 6.841), (1.25, 6.841), (0.15, 7.391), (0.6, 7.391), (1.6, 7.391), (0.3, 7.941), (0.95, 7.941))


def span():
    return wires(50, 16.38, [(0.2, 4.923, 0.413, 0.019, (5, 5, 5))] + [(x, z, 0.336, 0.0095, (12, 12, 12)) for x, z in STRUNG])


def longspan():
    return wires(51, 32.76, [(0.2, 4.923, 0.546, 0.019, (5, 5, 5))] + [(x, z, 0.8, 0.0095, (12, 12, 12)) for x, z in STRUNG])


def drop():
    return wires(52, 10.0, [(0.0, 0.0, 0.24, 0.0095, (12, 12, 12))])


ALL = {f.__name__: f for f in (ac, blockwall, stonefence, guardrail, bench, lamp, awning, shutter, pole, span, longspan, drop)}
