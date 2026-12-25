import math

import parts as p
from shape import Mesh

D = 3.4
FY = -D / 2
CREAM = (152, 145, 132)
SAGE = (152, 149, 142)
OCHRE = (152, 145, 131)
MINT = (153, 146, 132)
PINK = (150, 148, 144)
SLATE = (148, 146, 140)
SAND = (150, 143, 130)
CEDAR = (74, 53, 40)
LITE = {"on": False}


def win(x, z, w, h, **o):
    return ("win", x, z, w, h, o)


def door(x, w=0.9, h=2.05, **o):
    return ("door", x, 0.0, w, h, o)


def glass(x, w, h, **o):
    return ("glass", x, 0.0, w, h, o)


def side(m, w, h, rgb, spec=(), code=4):
    p.wall(m, w, h, [(x, z, a, b) for _, x, z, a, b, _ in spec], rgb, code)
    for kind, x, z, a, b, o in spec:
        with m.at(x, 0, z):
            if kind == "win":
                p.window(m, a, b, lite=LITE["on"], **o)
            elif kind == "door":
                p.door(m, a, b, lite=LITE["on"], **o)
            elif kind == "glass":
                p.shopface(m, a, b, **o)
            elif kind == "shutter":
                p.shutter(m, a, b)


def storey(m, w, z, h, rgb, front=(), back=(), left=(), right=(), depth=D, code=4, panel=()):
    for turn, x, y, a, spec in ((0, 0, -depth / 2, w, front), (180, 0, depth / 2, w, back), (-90, -w / 2, 0, depth, left), (90, w / 2, 0, depth, right)):
        with m.at(x, y, z, turn):
            framed = turn in panel
            side(m, a, h, rgb, spec, 45 if framed else code)
            if framed:
                for u, v, e, f in ((-a / 2 + 0.04, -a / 2 + 0.36, 0, h), (a / 2 - 0.36, a / 2 - 0.04, 0, h), (-a / 2 + 0.36, a / 2 - 0.36, h - 0.24, h)):
                    m.box((u, v), (-0.022, 0.0), (e, f), rgb, code, 0.006, "+y -z +z")
    light = p.tone(rgb, 1.08)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * w / 2, sy * depth / 2
            m.box((x - 0.045, x + 0.045), (y - 0.045, y + 0.045), (z, z + h), light, code, 0.012, "-z +z")


def shop2():
    m = Mesh(21)
    w = 4.0
    p.plinth(m, w, D)
    storey(m, w, 0, 3.0, CEDAR, front=[glass(0, 3.0, 2.45)], back=[door(-0.9), win(0.9, 1.1, 0.8, 0.8)], left=[win(0.4, 1.2, 0.7, 0.7)], code=9)
    for x in (-w / 2 + 0.24, w / 2 - 0.24):
        m.box((x - 0.05, x + 0.05), (FY - 0.03, FY + 0.01), (0.14, 3.0), p.tone(CEDAR, 0.8), 22, 0.01, "+y")
    with m.at(w / 2, 0, 0, 90):
        p.meter(m, -0.6, 0, 1.3)
        p.vent(m, 0.7, 2.3)
    with m.at(0, FY, 2.52):
        p.signboard(m, 3.2, 0.42)
    with m.at(0, FY, 2.44):
        p.awning(m, 3.2, 0.6, 0.26, 0.2)
    with m.at(0, FY, 3.05):
        p.hisashi(m, w, 0.55)
    p.band(m, w, D, 3.0, p.tone(CEDAR, 0.8), 0.2, 0.08, 9)
    storey(m, w, 3.2, 2.6, SAGE, front=[win(0, 0.8, 1.7, 1.15, rail=True)], back=[win(0.6, 0.9, 1.2, 1.0, screen=True)], right=[win(-0.3, 1.0, 0.6, 0.7)], code=60)
    p.aircon(m, 1.4, FY - 0.15, 3.35)
    p.pipe(m, w / 2 - 0.15, FY - 0.05, 0.05, 5.66)
    with m.at(0, -FY, 0, 180):
        p.vent(m, 1.3, 2.3)
        p.vent(m, -1.3, 5.2)
        p.shoplight(m, 0.9, 0, 2.3)
    p.gable(m, w, D, 1.4, 5.8, 0.3, SAGE, 60)
    return m, (0, 0, -0.215)


def shop3():
    m = Mesh(22)
    w = 4.0
    p.plinth(m, w, D)
    storey(m, w, 0, 3.1, MINT, front=[glass(-0.25, 3.0, 2.5)], back=[door(0.8)], left=[win(0.2, 1.3, 0.6, 0.7)], code=2)
    with m.at(0, FY, 2.62):
        p.signboard(m, 3.6, 0.42)
    with m.at(-0.2, FY, 2.58):
        p.awning(m, 3.4, 0.8, 0.32, 0.22)
    for i, z in enumerate((3.1, 5.9)):
        p.band(m, w, D, z, p.tone(MINT, 0.92), 0.18, 0.05, 2)
        storey(m, w, z + 0.18, 2.62, MINT, front=[win(-0.3, 0.85, 2.4, 1.3, screen=True, panes=3)], back=[win(0.5, 1.0, 1.0, 0.9)], left=[win(0.1, 1.0, 0.6, 0.8)], panel=(180, -90), code=2)
        p.aircon(m, 1.35, FY - 0.15, z + 0.35)
        with m.at(0, -FY, z, 180):
            p.vent(m, 1.2, 2.2)
        with m.at(w / 2, 0, z, 90):
            p.vent(m, 0.6, 2.2)
    x = w / 2 - 0.2
    m.box((x - 0.06, x + 0.06), (FY - 0.6, FY - 0.1), (3.5, 7.1), (47, 65, 2), 30, 0.014)
    for a, b, c, d in ((FY - 0.63, FY - 0.57, 3.4, 7.2), (FY - 0.13, FY - 0.07, 3.4, 7.2)):
        m.box((x - 0.035, x + 0.035), (a, b), (c, d), p.RAIL, 30, 0.008)
    for z in (3.75, 5.3, 6.85):
        m.box((x - 0.018, x + 0.018), (FY - 0.1, FY), (z, z + 0.04), p.RAIL, 30, 0.004, "+y")
    p.flat_roof(m, w, D, 8.7, 0.55, MINT, 2)
    p.aircon(m, -0.8, 0.6, 8.75)
    p.pipe(m, -w / 2 + 0.15, FY - 0.05, 0.05, 8.7)
    p.pipe(m, w / 2 - 0.3, -FY + 0.05, 0.05, 8.7, 0.03)
    with m.at(0, -FY, 0, 180):
        p.meter(m, -0.6, 0, 1.2)
        p.shoplight(m, 0.8, 0, 2.35)
    return m, (0.019, 0, -0.385)


def corner():
    m = Mesh(23)
    w = 4.0
    p.plinth(m, w, D)
    storey(m, w, 0, 3.1, PINK, front=[glass(0, 3.2, 2.5)], right=[glass(-0.1, 2.4, 2.5)], back=[door(-0.8)], left=[win(0.3, 1.3, 0.6, 0.7)], code=2)
    with m.at(0, FY, 2.65):
        p.signboard(m, 3.8, 0.45)
    with m.at(w / 2, 0, 2.65, 90):
        p.signboard(m, 3.0, 0.45, 0.04, False)
    with m.at(0, FY, 2.6):
        p.awning(m, 3.4, 0.2, 0.2, 0.2)
    for i, z in enumerate((3.1, 5.9)):
        p.band(m, w, D, z, p.tone(PINK, 1.04), 0.18, 0.06, 2)
        storey(m, w, z + 0.18, 2.62, PINK, front=[win(-0.6, 0.9, 1.6, 1.2, rail=True), win(1.2, 1.1, 0.7, 0.9)], right=[win(0.2, 0.9, 1.4, 1.2, screen=True)], back=[win(0.4, 1.0, 0.9, 0.9)], left=[win(-0.2, 1.0, 0.6, 0.8)], panel=(180, -90), code=2)
        with m.at(-w / 2, 0, z, -90):
            p.vent(m, 0.8, 2.2)
        with m.at(0, -FY, z, 180):
            p.vent(m, -1.0, 2.2)
    p.aircon(m, -1.4, FY - 0.15, 3.45)
    p.flat_roof(m, w, D, 8.7, 0.7, PINK, 2)
    p.tank(m, 0.8, 0.4, 8.75)
    p.pipe(m, -w / 2 + 0.15, -FY + 0.05, 0.05, 8.7)
    with m.at(0, -FY, 0, 180):
        p.meter(m, 0.4, 0, 1.2)
        p.shoplight(m, -0.8, 0, 2.35)
    return m, (-0.02, 0, -0.089)


def wide():
    m = Mesh(24)
    w = 8.0
    p.plinth(m, w, D)
    storey(m, w, 0, 3.0, OCHRE, front=[("shutter", -1.9, 0, 3.2, 2.45, {}), glass(2.0, 3.0, 2.45)], back=[door(-2.5), win(1.5, 1.1, 1.2, 0.9), win(-0.6, 1.2, 0.7, 0.7)], left=[win(0, 1.2, 0.8, 0.8)], right=[win(0.4, 1.2, 0.7, 0.7)])
    with m.at(2.0, FY, 2.5):
        p.signboard(m, 3.2, 0.45)
    with m.at(2.0, FY, 2.44):
        p.awning(m, 3.2, 0.72, 0.28, 0.2)
    with m.at(0, FY, 3.05):
        p.hisashi(m, w, 0.5)
    p.band(m, w, D, 3.0, p.tone(OCHRE, 1.04), 0.2)
    storey(m, w, 3.2, 2.6, OCHRE, front=[win(x, 0.8, 1.5, 1.15, rail=True) for x in (-2.6, 0, 2.6)], back=[win(-2.0, 0.9, 1.2, 1.0), win(2.0, 0.9, 1.2, 1.0, screen=True)], left=[win(0.3, 1.0, 0.6, 0.7)], right=[win(-0.3, 1.0, 0.6, 0.7)])
    p.aircon(m, -1.3, FY - 0.15, 3.3)
    p.aircon(m, 1.3, -FY + 0.15, 3.3, 180)
    p.pipe(m, w / 2 - 0.15, FY - 0.05, 0.05, 5.66)
    p.pipe(m, -w / 2 + 0.15, FY - 0.05, 0.05, 5.66)
    with m.at(0, -FY, 0, 180):
        p.meter(m, 0.6, 0, 1.2)
        p.shoplight(m, -2.5, 0, 2.35)
        for x in (3.3, -3.4):
            p.vent(m, x, 2.3)
            p.vent(m, x, 5.2)
    p.gable(m, w, D, 1.6, 5.8, 0.3, OCHRE, segs=6)
    return m, (0, 0, -0.248)


def konbini():
    m = Mesh(25)
    w = 8.0
    p.plinth(m, w, D)
    storey(m, w, 0, 2.75, (150, 146, 136), front=[glass(-1.0, 5.4, 2.45, cells=2), glass(2.85, 1.6, 2.45)], back=[door(2.6), win(-1.5, 1.4, 1.0, 0.6)], left=[win(0, 1.4, 1.2, 0.6)])
    for z, h, rgb in ((2.75, 0.22, (60, 70, 62)), (2.97, 0.12, (150, 145, 132)), (3.09, 0.22, (40, 46, 56))):
        m.box((-w / 2 - 0.08, w / 2 + 0.08), (FY - 0.08, -FY + 0.08), (z + 0.004, z + h - 0.004), rgb, 30, 0.014)
    for i in range(9):
        x = -w / 2 + i * w / 8
        m.box((x - 0.01, x + 0.01), (FY - 0.086, FY - 0.07), (2.76, 3.3), p.SASH, 30, 0.003, "+y")
    m.quad([(-w / 2, FY, 3.34), (w / 2, FY, 3.34), (w / 2, -FY, 3.34), (-w / 2, -FY, 3.34)], (0, 0, 1), (76, 76, 73), 10)
    for turn, a, b in ((0, w, D), (180, w, D), (90, D, w), (-90, D, w)):
        with m.at(0, 0, 3.31, turn):
            for i in range(round(a / 1.1)):
                n = round(a / 1.1)
                m.box((-a / 2 - 0.05 + (a + 0.1) * i / n + 0.002, -a / 2 - 0.05 + (a + 0.1) * (i + 1) / n - 0.002), (-b / 2 - 0.06, -b / 2 + 0.12), (0, 0.075), (84, 87, 89), 30, 0.012, "-z")
    with m.at(-1.1, FY - 0.09, 2.73):
        p.signboard(m, 3.9, 0.5)
    with m.at(-1.0, FY, 2.72):
        p.awning(m, 5.4, 0.17, 0.2, 0.2)
    for x in (-2.0, -0.9):
        p.aircon(m, x, 0.5, 3.36, 180)
    with m.at(1.6, 0.2, 3.34):
        p.hatch(m)
    with m.at(w / 2, 0, 0, 90):
        p.meter(m, 0.8, 0, 1.2)
        p.vent(m, 0.2, 2.2, 0.1)
        p.vent(m, -0.3, 2.2, 0.1)
    p.pipe(m, w / 2 - 0.2, -FY + 0.05, 0.05, 2.74)
    with m.at(0, -FY, 0, 180):
        p.shoplight(m, 2.6, 0, 2.35)
    return m, (-0.065, 0, -0.058)


def parlour():
    m = Mesh(26)
    w = 8.0
    p.plinth(m, w, D)
    storey(m, w, 0, 3.2, SLATE, front=[glass(0, 5.0, 2.6, cells=2)], back=[door(-2.5), door(2.5)], left=[win(0, 1.3, 0.8, 0.8)], right=[win(0, 1.3, 0.8, 0.8)], code=39)
    storey(m, w, 3.2, 5.6, SLATE, back=[win(x, z, 1.0, 1.0) for x in (-2.0, 2.0) for z in (1.2, 4.0)], left=[win(0, 2.5, 0.8, 0.8)], right=[win(0, 2.5, 0.8, 0.8)], code=39)
    p.band(m, w, D, 3.1, p.tone(SLATE, 1.05), 0.18, 0.06, 39)
    p.band(m, w, D, 5.95, p.tone(SLATE, 1.05), 0.16, 0.05, 39)
    x0, x1, z0, z1 = -w / 2 + 0.2, w / 2 - 0.2, 3.7, 8.3
    n, k = 8, 5
    for i in range(n):
        for j in range(k):
            a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            c, d = z0 + (z1 - z0) * j / k, z0 + (z1 - z0) * (j + 1) / k
            m.box((a + 0.008, b - 0.008), (FY - 0.17, FY), (c + 0.008, d - 0.008), p.tone(SLATE, m.rng.uniform(0.93, 1.05)), 39, 0.014, "+y")
    m.box((x0 - 0.02, x1 + 0.02), (FY - 0.13, FY), (z0 - 0.02, z1 + 0.02), (44, 45, 46), 30, 0.01, "+y")
    for a, b, c, d in ((x0 - 0.06, x1 + 0.06, z1, z1 + 0.07), (x0 - 0.06, x1 + 0.06, z0 - 0.07, z0), (x0 - 0.06, x0, z0, z1), (x1, x1 + 0.06, z0, z1)):
        m.box((a, b), (FY - 0.2, FY), (c, d), p.SASH, 30, 0.014, "+y")
    with m.at(0, FY, 2.86):
        p.awning(m, 5.4, 0.72, 0.28, 0.22)
    p.flat_roof(m, w, D, 8.8, 0.5, SLATE, 39)
    for x in (-2.2, 2.2):
        p.aircon(m, x, 0.5, 8.86, 180)
    for x in (-w / 2 + 0.2, w / 2 - 0.2):
        p.pipe(m, x, -FY + 0.05, 0.05, 8.8)
    with m.at(0, -FY, 0, 180):
        for x in (-2.5, 2.5):
            p.shoplight(m, x, 0, 2.35)
        for z in (2.6, 5.4, 8.2):
            p.vent(m, 0.2, z)
        p.meter(m, 0.6, 0, 1.2)
    return m, (0, 0, -0.338)


def steps(m, x0, run, z0, fh, up, count=14):
    y0, y1 = -1.65, -0.75
    ends = (x0, x0 + run) if up else (x0 + run, x0)
    for i in range(count):
        t = (i + 0.5) / count
        x = ends[0] + (ends[1] - ends[0]) * t
        z = z0 + (i + 1) * fh / count
        half = run / count / 2 + 0.012
        m.box((x - half, x + half), (y0, y1), (z - 0.045, z), (62, 64, 67), 30, 0.008)
        nose = x - math.copysign(half - 0.02, ends[1] - ends[0])
        m.box((nose - 0.012, nose + 0.012), (y0 + 0.02, y1 - 0.02), (z, z + 0.006), p.STEEL, 30, 0.002, "-z")
    for y in (y0, y1):
        a, b = (ends[0], y, z0 + 0.02), (ends[1], y, z0 + fh - 0.06)
        dz = 0.11
        m.quad([(a[0], y, a[2] - dz), (b[0], y, b[2] - dz), (b[0], y, b[2] + dz), (a[0], y, a[2] + dz)], (0, -1 if y == y0 else 1, 0), p.RAIL, 30)
        off = 0.03 if y == y0 else -0.03
        m.quad([(a[0], y + off, a[2] - dz), (b[0], y + off, b[2] - dz), (b[0], y + off, b[2] + dz), (a[0], y + off, a[2] + dz)], (0, 1 if y == y0 else -1, 0), p.RAIL, 30)
        for s, n in ((dz, 1), (-dz, -1)):
            m.quad([(a[0], y, a[2] + s), (b[0], y, b[2] + s), (b[0], y + off, b[2] + s), (a[0], y + off, a[2] + s)], (0, 0, n), p.RAIL, 30)
    y = y0 - 0.02
    m.tube([(ends[0], y, z0 + 1.0), (ends[1], y, z0 + fh + 1.0)], 0.02, p.RAIL, 30, 8)
    for i in range(count + 1):
        t = i / count
        x = ends[0] + (ends[1] - ends[0]) * t
        z = z0 + fh * t
        m.tube([(x, y, z + (0.02 if i == 0 else -0.04)), (x, y, z + 0.99)], 0.009, p.RAIL, 30, 5, False)


def balcony(m, w, depth, rgb, code, cloth, lite):
    m.box((-w / 2, w / 2), (-depth, 0), (-0.14, 0.0), p.CONCRETE, 10, 0.015, "+y")
    m.box((-w / 2 + 0.05, w / 2 - 0.05), (-depth + 0.05, -depth + 0.09), (-0.155, -0.14), p.tone(p.CONCRETE, 0.7), 10, 0.004, "+z")
    h = 0.95
    n = 1
    for sx in (-1, 1):
        x = sx * (w / 2 - 0.03)
        m.box((x - 0.03, x + 0.03), (-depth, 0), (0, h), rgb, code, 0.012, "+y -z")
    m.box((-w / 2 + 0.06, w / 2 - 0.06), (-depth, -depth + 0.06), (0, 0.42), rgb, code, 0.012, "-z -x +x")
    with m.at(0, -depth + 0.03, 0.42):
        cnt = int((w - 0.12) / 0.1)
        for i in range(cnt + 1):
            x = -(w - 0.12) / 2 + (w - 0.12) * i / cnt
            m.box((x - 0.009, x + 0.009), (-0.014, 0.014), (0, h - 0.42), p.RAIL, 30, 0.004, "-z +z")
    m.box((-w / 2 - 0.02, w / 2 + 0.02), (-depth - 0.02, -depth + 0.08), (h, h + 0.05), p.RAIL, 30, 0.012)
    for sx in (-1, 1):
        m.box(sorted((sx * (w / 2 + 0.02), sx * (w / 2 - 0.08))), (-depth + 0.08, 0), (h, h + 0.05), p.RAIL, 30, 0.012, "+y -y")
    if cloth:
        y = -depth * 0.55
        m.tube([(-w / 2 + 0.1, y, 1.55), (w / 2 - 0.1, y, 1.55)], 0.013, p.STEEL, 30, 7)
        for sx in (-1, 1):
            m.tube([(sx * (w / 2 - 0.14), y, 1.55), (sx * (w / 2 - 0.14), 0, 1.72)], 0.01, p.STEEL, 30, 6)
        tones = ((150, 146, 136), (58, 66, 84), (146, 116, 104), (150, 140, 104))
        for i in range(4):
            x = -w / 2 + 0.42 + i * 0.42
            rows = []
            for j, dz in enumerate((0.0, -0.22, -0.46)):
                rows.append([(x - 0.17 + 0.34 * k / 6, y + 0.014 * math.sin(k * 1.9 + i) * (j + 0.4), 1.56 + dz) for k in range(7)])
            m.grid(rows, tones[i], 46, flip=True)
            m.grid([[(a, b + 0.006, c) for a, b, c in r] for r in rows], p.tone(tones[i], 0.8), 46)
            for s in (-0.12, 0.12):
                m.box((x + s - 0.008, x + s + 0.008), (y - 0.02, y + 0.02), (1.535, 1.59), p.WHITE, 30, 0.003)


def block(floors, seed):
    m = Mesh(seed)
    w, fh = 12.0, 2.8
    body_front, body_back = -0.7, 1.2
    depth = body_back - body_front
    cy = (body_front + body_back) / 2
    units = (-4.5, -1.5, 1.5, 4.5)
    lite = floors > 3
    LITE["on"] = lite
    p.plinth(m, w, 4.0)
    m.quad([(-w / 2, -2.0, 0.161), (w / 2, -2.0, 0.161), (w / 2, body_front, 0.161), (-w / 2, body_front, 0.161)], (0, 0, 1), p.CONCRETE, 10)
    m.quad([(-w / 2, body_back, 0.161), (w / 2, body_back, 0.161), (w / 2, 2.0, 0.161), (-w / 2, 2.0, 0.161)], (0, 0, 1), p.CONCRETE, 10)
    for f in range(floors):
        z = f * fh
        front = []
        for ux in units:
            front += [door(ux - 0.55, 0.85, 2.0, rgb=(72, 76, 80), code=30), win(ux + 0.6, 1.1, 0.8, 0.8)]
        back = [win(ux, 0.15, 1.8, 2.0) for ux in units]
        for turn, x, y, a, spec in ((0, 0, body_front, w, front), (180, 0, body_back, w, back), (-90, -w / 2, cy, depth, [win(0, 1.0, 0.6, 0.8)] if f else []), (90, w / 2, cy, depth, [])):
            with m.at(x, y, z, turn):
                side(m, a, fh, SAND, spec, 39)
        with m.at(0, body_front, z):
            for ux in units:
                m.box((ux + 0.12, ux + 0.36), (-0.09, 0), (1.25, 1.62), (98, 101, 103), 30, 0.01, "+y")
                m.tube([(ux + 0.24, -0.04, 1.62), (ux + 0.24, -0.04, 2.5)], 0.011, p.STEEL, 30, 6, False)
                p.vent(m, ux + 1.2, 2.3, 0.06)
        if f:
            m.box((-w / 2, w / 2), (-1.7, body_front), (z - 0.16, z), p.CONCRETE, 10, 0.015, "+y")
            m.box((-w / 2, w / 2), (-1.7, -1.62), (z, z + 0.55), SAND, 39, 0.014, "-z")
            with m.at(0, -1.66, z + 0.55):
                p.rails(m, w - 0.04, 0.45, gap=0.13, sides=5)
            for ux in units:
                m.box((ux - 0.02, ux + 0.02), (-1.7, body_front), (z - 0.22, z - 0.16), p.CONCRETE, 10, 0.006, "+y +z")
        with m.at(0, body_back, z + 0.02 if f else 0.18, 180):
            for ux in units:
                with m.at(ux, 0, 0):
                    balcony(m, 2.6, 0.75, SAND, 39, (f + int(ux)) % 3 == 0, lite)
                    if (f + int(ux)) % 2 == 0:
                        p.aircon(m, 0.75, -0.25, 0, lite=True)
        with m.at(0, cy, 0):
            p.band(m, w, depth, z + fh - 0.14, p.tone(SAND, 1.05), 0.14, 0.04, 39)
    for f in range(1, floors):
        steps(m, -w / 2 + 0.2 if f % 2 else w / 2 - 0.2 - 3.6, 3.6, (f - 1) * fh, fh, bool(f % 2))
    top = floors * fh
    with m.at(0, cy, 0):
        p.flat_roof(m, w, depth, top, 0.5, SAND, 39, False)
    m.box((-w / 2, w / 2), (-1.7, body_front), (top - 0.14, top), p.CONCRETE, 10, 0.015, "+y")
    m.box((-w / 2, w / 2), (-1.7, -1.62), (top, top + 0.5), SAND, 39, 0.014, "-z")
    p.tank(m, -4.0, cy, top + 0.05)
    p.aircon(m, 3.5, cy, top + 0.05, 180, lite=True)
    with m.at(1.0, cy, top + 0.05):
        p.hatch(m)
    for x in (-w / 2 + 0.12, 0.0, w / 2 - 0.12):
        p.pipe(m, x, body_back + 0.05, 0.05, top, 0.035)
    LITE["on"] = False
    return m, (0.025, 0, 0)


def apartment():
    return block(3, 30)


def tower():
    return block(6, 33)


def barhut():
    m = Mesh(29)
    w, d = 4.0, 3.0
    p.plinth(m, w, d)
    storey(m, w, 0, 2.35, CEDAR, front=[glass(0, 2.4, 2.0)], back=[win(0.8, 1.1, 0.8, 0.6)], left=[win(0, 1.2, 0.7, 0.6)], depth=d, code=9)
    for sx in (-1, 1):
        for i in range(5):
            x = sx * (1.36 + i * 0.13)
            m.box((x - 0.018, x + 0.018), (-d / 2 - 0.035, -d / 2), (0.16, 2.3), p.tone(CEDAR, 0.75), 22, 0.006, "+y")
    y = -d / 2 - 0.08
    m.tube([(-1.35, y, 2.03), (1.35, y, 2.03)], 0.02, (74, 58, 40), 22, 8)
    for i in range(5):
        x = -0.88 + i * 0.44
        rows, uv = [], []
        for j, zz in enumerate((2.04, 1.8, 1.55, 1.3)):
            rows.append([(x - 0.205 + 0.41 * k / 8, y - 0.012 + 0.014 * math.sin(k * 1.35 + i * 2) * (j * 0.4 + 0.2), zz) for k in range(9)])
            uv.append([(0.004 + (i + k / 8) / 5 * 0.492, 0.2065 + j * 0.0112) for k in range(9)])
        m.grid(rows, (255, 255, 255), 62.24, uv, flip=True)
        m.grid([[(a, b + 0.006, c) for a, b, c in r] for r in rows], (170, 170, 170), 62.24, uv)
    with m.at(1.55, -d / 2 - 0.3, 1.2):
        prof = [(0.0, 0.0), (0.12, 0.0), (0.14, 0.02)]
        for i in range(11):
            t = (i + 0.5) / 11
            r = 0.2 * math.sin(math.pi * (0.2 + 0.6 * t)) ** 0.6
            prof += [(r - 0.006, 0.02 + (t - 0.045) * 0.5), (r + 0.004, 0.02 + t * 0.5)]
        prof += [(0.14, 0.53), (0.12, 0.55), (0, 0.55)]
        m.lathe(prof, (170, 140, 104), 30, 20)
        for z in (-0.03, 0.54):
            with m.at(0, 0, z):
                m.lathe([(0, 0), (0.145, 0), (0.145, 0.045), (0, 0.045)], p.DARK, 30, 18)
        m.tube([(0, 0, 0.58), (0, 0, 0.8), (0, 0.3, 0.9)], 0.01, p.DARK, 30, 6)
    with m.at(w / 2, 0, 0, 90):
        p.meter(m, 0.7, 0, 1.0)
        p.vent(m, -0.6, 1.9, 0.1)
    p.pipe(m, w / 2 - 0.12, d / 2 + 0.05, 0.05, 2.1, 0.03)
    p.gable(m, w, d, 0.95, 2.35, 0.45, CEDAR, 9)
    return m, (0, 0, -0.024)


def roof():
    m = Mesh(31)
    for turn, x, y, a in ((0, 0, FY, 4.0), (180, 0, -FY, 4.0), (-90, -2.0, 0, D), (90, 2.0, 0, D)):
        with m.at(x, y, 0, turn):
            p.wall(m, a, 0.4, [], CREAM)
    p.gable(m, 4.0, D, 1.6, 0.4, 0.3, CREAM)
    return m, (0, 0, 0)


ALL = {f.__name__: f for f in (shop2, shop3, corner, wide, konbini, parlour, apartment, tower, barhut, roof)}
