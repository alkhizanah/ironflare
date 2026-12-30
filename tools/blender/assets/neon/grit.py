import math
import random

import numpy as np

from meshkit import inset, tone
from pieces import acunit, piece


def sag(a, b, drop, n, wob=0.0, seed=0):
    r = random.Random(seed)
    a, b = np.array(a, float), np.array(b, float)

    return [tuple(a + (b - a) * t + np.array([0, -4 * drop * t * (1 - t), wob * math.sin(t * 9 + seed)]) + np.array([0, r.uniform(-0.01, 0.01), 0])) for t in (i / n for i in range(n + 1))]


def led(m, x, y, z, colour):
    m.box(x - 0.055, y - 0.055, z, x + 0.055, y + 0.055, z + 0.03, "paint", "night", 0.006, "b")
    m.strip((x - 0.035, y, z + 0.032), (x + 0.035, y, z + 0.032), 0.07, colour, col=0.5)


def lit(m, a, b, r, colour, col=1.0, n=8):
    m.tube([a, b], r, n, light=colour, col=col)


def holder(m, x, y, z, up=False):
    if up:
        m.box(x - 0.035, y - 0.03, 0, x + 0.035, y + 0.03, z + 0.035, "paint", "steel", 0.008, "b")
    else:
        m.box(x - 0.03, y - 0.035, 0, x + 0.03, y + 0.035, z + 0.035, "paint", "steel", 0.008, "b")


@piece("tube_h", group="pod", note="light fitting: glass tube 1.5 long in a metal tray, back at z=0")
def tubeh(m):
    m.box(-0.86, -0.07, 0, 0.86, 0.09, 0.07, "plates", "steel", 0.012, "b")
    m.box(-0.86, 0.07, 0.07, 0.86, 0.10, 0.20, "plates", "dark", 0.008, "b")

    for x in (-0.80, 0.80):
        m.box(x - 0.05, -0.05, 0.07, x + 0.05, 0.06, 0.16, "paint", "dark", 0.01, "b")

    lit(m, (-0.75, 0, 0.12), (0.75, 0, 0.12), 0.026, "white")

    if m.q >= 3:
        m.tube([(0.86, 0.02, 0.03), (1.0, 0.0, 0.03), (1.06, 0.12, 0.02), (1.06, 0.5, 0.02)], 0.014, 5, "pipe", "dark")
        m.bolts([(-0.6, 0.0, 0.07), (0.6, 0.0, 0.07)], 0.014)

    m.light((0, 0, 0.2), "white", 1.5, 0.08, 1.0)


@piece("tube_v", group="pod", note="light fitting: upright glass tube 1.5 long, back at z=0, foot at y=0")
def tubev(m):
    m.box(-0.08, -0.06, 0, 0.08, 1.66, 0.06, "plates", "steel", 0.012, "b")

    for y in (0, 1.6):
        m.box(-0.055, y - 0.05, 0.06, 0.055, y + 0.05, 0.16, "paint", "dark", 0.01, "b")

    lit(m, (0, 0.05, 0.12), (0, 1.55, 0.12), 0.026, "white")
    m.light((0, 0.8, 0.2), "white", 0.08, 1.5, 1.0)


@piece("duct_v", group="pod", note="air duct up a wall 3.2 high, 0.62 wide, 0.4 deep")
def ductv(m):
    m.box(-0.31, 0, 0.05, 0.31, 3.2, 0.42, "plates", (0.44, 0.45, 0.47), 0.012, "btd", cuts=(0.8, 1.6, 2.4))

    for y in (0.03, 1.07, 2.14):
        m.box(-0.36, y, 0.03, 0.36, y + 0.07, 0.47, "paint", (0.34, 0.35, 0.37), 0.01, "b")
        m.box(-0.44, y + 0.16, 0, 0.44, y + 0.22, 0.04, "paint", "steel", 0.006, "b")

    m.bolts([(x, y, 0.47) for y in (0.065, 1.105, 2.175) for x in (-0.27, 0, 0.27)], 0.016)


@piece("duct_top", group="pod", note="end of a wall duct: bends out into a hood")
def ducttop(m):
    m.box(-0.31, 0, 0.05, 0.31, 0.5, 0.42, "plates", (0.44, 0.45, 0.47), 0.012, "bd")
    m.box(-0.36, 0.02, 0.03, 0.36, 0.09, 0.47, "paint", (0.34, 0.35, 0.37), 0.01, "b")
    m.box(-0.34, 0.1, 0.42, 0.34, 0.54, 0.92, "plates", (0.42, 0.43, 0.45), 0.012, "bf")
    m.poly([(-0.30, 0.13, 0.86), (0.30, 0.13, 0.86), (0.30, 0.50, 0.86), (-0.30, 0.50, 0.86)], "vents", "grey", size=1.2)
    m.box(-0.40, 0.54, 0.36, 0.40, 0.58, 1.02, "paint", "steel", 0.008)


@piece("duct_h", group="pod", note="air duct along a wall 4 long, 0.46 high, 0.45 deep, on brackets")
def ducth(m):
    m.box(-2, 0, 0.06, 2, 0.46, 0.50, "plates", (0.42, 0.43, 0.45), 0.014, "blr", edge=1.2)

    for x in (-1.96, -0.68, 0.62, 1.88):
        m.box(x - 0.035, -0.05, 0.03, x + 0.035, 0.51, 0.55, "paint", (0.32, 0.33, 0.35), 0.008, "b")

    for x in (-1.32, 1.25):
        m.bar((x, -0.03, 0.0), (x, -0.03, 0.52), 0.05, 0.05, "paint", "steel")
        m.bar((x, -0.40, 0.02), (x, -0.05, 0.46), 0.04, 0.04, "paint", "steel")

    m.box(-0.28, -0.03, 0.16, 0.30, 0.0, 0.42, "vents", "grey", 0, "t", size=0.9)
    m.box(-0.25, 0.10, 0.5, 0.25, 0.37, 0.515, "vents", "grey", 0, "b", size=0.8)


@piece("drain", group="pod", note="drain pipe 3.2 high with sleeves and clamps")
def drain(m):
    m.tube([(0, 0, 0.12), (0, 3.2, 0.12)], 0.062, 8, "pipe", (0.42, 0.34, 0.30))

    for y in (0.10, 1.55, 2.95):
        m.lathe([(0.062, y - 0.07), (0.084, y - 0.06), (0.084, y + 0.06), (0.062, y + 0.07)], 8, "pipe", (0.36, 0.28, 0.25), 0, 0.12)

    for y in (0.7, 2.3):
        m.box(-0.13, y, 0, 0.13, y + 0.045, 0.03, "paint", "steel", 0.006, "b")
        m.box(-0.08, y, 0.03, 0.08, y + 0.045, 0.20, "paint", "steel", 0.006, "b")


@piece("drain_set", group="pod", note="three pipes of different size up a wall 3.2 high, one bends into the wall")
def drainset(m):
    for x, r, c in ((-0.24, 0.05, (0.40, 0.30, 0.25)), (0.0, 0.085, (0.36, 0.37, 0.39)), (0.25, 0.035, (0.30, 0.33, 0.31))):
        top = 3.2 if x < 0.2 else 2.1
        path = [(x, 0, 0.13), (x, top, 0.13)] if x < 0.2 else [(x, 0, 0.13), (x, top - 0.2, 0.13), (x + 0.05, top - 0.04, 0.10), (x + 0.2, top, 0.0)]
        m.tube(path, r, 8, "pipe", c)

        for y in (0.4, 1.9) if x > 0.2 else (0.4, 1.7, 2.9):
            m.lathe([(r, y - 0.05), (r * 1.35, y - 0.04), (r * 1.35, y + 0.04), (r, y + 0.05)], 8, "pipe", (0.30, 0.27, 0.26), x, 0.13)

    for y in (0.95, 2.45):
        m.box(-0.38, y, 0, 0.36, y + 0.05, 0.045, "paint", "steel", 0.008, "b")
        m.box(-0.32, y - 0.005, 0.2, 0.32, y + 0.055, 0.235, "paint", "steel", 0.006)

    m.lathe([(0.02, 1.22), (0.09, 1.22), (0.09, 1.25), (0.02, 1.25)], 10, "paint", "red", 0.0, 0.27)


@piece("wires_4", group="pod", note="loose cables along a wall 4 long, hung from clips, with a box")
def wires(m):
    r = random.Random(4)

    for k in range(6):
        y = 0.10 + 0.045 * k
        marks = [-2, -0.75 + r.uniform(-0.1, 0.1), 0.55, 2]

        for a, b in zip(marks, marks[1:]):
            line = sag((a, y, 0.05 + 0.012 * k), (b, y, 0.05 + 0.012 * k), r.uniform(0.05, 0.30), 5, 0.012, k)
            radius = r.choice((0.010, 0.014, 0.021))
            colour = r.choice(("night", "dark", (0.16, 0.10, 0.09), (0.09, 0.11, 0.14)))

            for (x, y0, z), (u, y1, v) in zip(line, line[1:]):
                m.poly([(x, y0 - radius, z), (u, y1 - radius, v), (u, y1 + radius, v), (x, y0 + radius, z)], "paint", colour)

    for x in (-1.98, -0.75, 0.55, 1.98):
        m.box(x - 0.02, 0.04, 0, x + 0.02, 0.40, 0.09, "paint", "steel", 0, "b")

    m.box(0.72, -0.10, 0, 1.08, 0.34, 0.16, "paint", (0.38, 0.40, 0.40), 0.008, "b")
    m.box(0.76, -0.06, 0.16, 1.04, 0.30, 0.175, "paint", (0.33, 0.35, 0.35), 0, "b")
    m.tube([(0.9, -0.10, 0.06), (0.9, -0.7, 0.05), (0.94, -0.82, 0.05), (1.3, -0.86, 0.05)], 0.02, 6, "pipe", "steel")


@piece("junction", group="pod", note="meter boxes with conduits, 1.1 x 1.5")
def junction(m):
    for x, y, w, h, d, c in ((-0.5, 0.3, 0.46, 0.62, 0.20, (0.40, 0.41, 0.40)), (0.05, 0.36, 0.34, 0.42, 0.15, (0.30, 0.34, 0.36)), (0.08, -0.15, 0.28, 0.36, 0.13, (0.42, 0.36, 0.28))):
        m.box(x, y, 0, x + w, y + h, d, "paint", c, 0.014, "b")
        m.box(x + 0.03, y + 0.04, d, x + w - 0.03, y + h - 0.04, d + 0.012, "paint", tuple(k * 0.86 for k in c), 0.004, "b")
        m.box(x + w - 0.075, y + h * 0.45, d + 0.012, x + w - 0.05, y + h * 0.62, d + 0.035, "paint", "dark", 0)

    m.lathe([(0.0, 0.0), (0.075, 0.0), (0.075, 0.03), (0.0, 0.03)], 12, "paint", "night", -0.27, 0.0) if False else None

    for x, y0, y1 in ((-0.42, 0.92, 2.0), (-0.34, 0.92, 2.0), (-0.22, 0.92, 1.6), (0.14, 0.78, 2.0), (0.26, 0.78, 1.8), (-0.30, -0.9, 0.3), (0.2, -0.9, -0.15)):
        m.tube([(x, y0, 0.05), (x, y1, 0.05)], 0.017, 6, "pipe", "grey")

    m.tube([(-0.04, 0.5, 0.05), (0.05, 0.5, 0.05)], 0.02, 6, "pipe", "grey")

    for y in (1.25, 1.7, -0.5):
        m.box(-0.5, y, 0, 0.34, y + 0.03, 0.075, "paint", "steel", 0.004, "b")

    led(m, -0.40, 0.82, 0.212, "red")
    led(m, 0.30, 0.42, 0.162, "teal")


@piece("span_12", group="pod", note="cables across a street, 12 long on X, sag about 1")
def span(m):
    r = random.Random(11)

    for k in range(9):
        y, z = r.uniform(-0.5, 0.5), r.uniform(-0.35, 0.35)
        m.tube(sag((-6, y, z), (6, y + r.uniform(-0.5, 0.5), z + r.uniform(-0.5, 0.5)), r.uniform(0.35, 1.25), 14, 0.03, k), r.choice((0.012, 0.016, 0.022, 0.034)), 5, "paint", r.choice(("night", (0.10, 0.09, 0.10), (0.13, 0.10, 0.09))))

    for x in (-3.4, -0.4, 2.6):
        m.box(x - 0.05, -1.25, -0.10, x + 0.05, -0.75, 0.10, "paint", "night", 0.01) if x == -0.4 else None


@piece("span_lamp_12", group="pod", note="cable across a street with three hanging lamps, 12 long on X")
def spanlamp(m):
    a, b = (-6, 0, 0), (6, 0.3, 0)
    line = sag(a, b, 0.7, 16)
    m.tube(line, 0.016, 5, "paint", "night")
    m.tube(sag(a, b, 0.86, 16, 0.02, 3), 0.012, 5, "paint", "night")

    for i in (4, 8, 12):
        x, y, z = line[i]
        m.tube([(x, y, z), (x, y - 0.28, z)], 0.009, 5, "paint", "night")
        m.lathe([(0.03, y - 0.26), (0.05, y - 0.30), (0.17, y - 0.42), (0.18, y - 0.45)], 12, "paint", (0.18, 0.19, 0.20), x, z)
        m.lathe([(0.165, y - 0.44), (0.03, y - 0.32)], 12, "paint", (0.5, 0.5, 0.48), x, z)
        m.lathe([(0.0, y - 0.50), (0.04, y - 0.47), (0.045, y - 0.42), (0.02, y - 0.36)], 8, "paint", 1.0, x, z, light="warm")
        m.light((x, y - 0.5, z), "warm", 0.16, 0.16, 5.0)


@piece("ac_rack", group="pod", note="two air units on a steel frame with hoses and a drip tray, 1.3 wide, 2.1 high")
def acrack(m):
    for y in (0.12, 1.14):
        with m.at(0, y, 0.02):
            acunit(m)

    for x in (-0.62, 0.62):
        m.bar((x, -0.05, 0.05), (x, 2.12, 0.05), 0.05, 0.05, "paint", "steel")
        m.bar((x, -0.05, 0.56), (x, 2.12, 0.56), 0.05, 0.05, "paint", "steel")
        m.bar((x, 2.10, 0.03), (x, 2.10, 0.58), 0.05, 0.05, "paint", "steel")
        m.bar((x, 0.0, 0.03), (x, 0.0, 0.58), 0.05, 0.05, "paint", "steel")

    led(m, 0.40, 0.88, 0.47, "teal")
    led(m, 0.40, 1.90, 0.47, "red")
    m.light((0.40, 0.88, 0.51), "teal", 0.07, 0.07, 0.10)
    m.light((0.40, 1.90, 0.51), "red", 0.07, 0.07, 0.10)
    m.box(-0.66, -0.06, 0.02, 0.66, -0.02, 0.62, "plates", (0.40, 0.33, 0.28), 0.008)

    for k, (x, c) in enumerate(((0.48, "night"), (0.54, (0.34, 0.33, 0.30)))):
        m.tube([(x, 0.4, 0.50), (x + 0.14, 0.34, 0.46), (x + 0.20, 0.05, 0.24), (x + 0.16, -0.5, 0.05), (x + 0.16, -1.2, 0.05)], 0.018, 6, "paint", c)


@piece("escape", group="pod", note="fire escape landing 3.8 wide, 1.1 deep, 3.2 high with a ladder up, floor at y=0")
def escape(m):
    c = (0.26, 0.24, 0.24)

    for z in (0.08, 1.10):
        m.bar((-1.9, -0.05, z), (1.9, -0.05, z), 0.05, 0.10, "paint", c)

    for k in range(13):
        z = 0.14 + k * 0.074
        m.box(-1.88, -0.03, z, 1.88 if z < 0.45 else 1.0, 0.0, z + 0.028, "paint", c, 0, "")

    for x in (-1.9, -0.6, 0.7, 1.9):
        m.bar((x, -0.05, 0.02), (x, -0.05, 1.12), 0.05, 0.08, "paint", c)
        m.bar((x, -0.62, 0.02), (x, -0.08, 1.02), 0.04, 0.05, "paint", c)

    for y in (0.52, 1.02):
        m.bar((-1.9, y, 1.10), (1.9, y, 1.10), 0.035, 0.035, "pipe", c)

        for x in (-1.9, 1.9):
            m.bar((x, y, 0.0), (x, y, 1.10), 0.035, 0.035, "pipe", c)

    for k in range(23):
        x = -1.9 + 3.8 * k / 22
        m.box(x - 0.009, -0.02, 1.09, x + 0.009, 1.02, 1.108, "paint", c, 0, "td")

    for s in (0.52, 0.96):
        m.bar((1.72, 0.0, s), (0.42, 3.2, s), 0.045, 0.10, "paint", c)

    for k in range(12):
        t = (k + 0.6) / 12
        m.box(1.72 - 1.3 * t - 0.10, 3.2 * t, 0.54, 1.72 - 1.3 * t + 0.10, 3.2 * t + 0.025, 0.94, "deck", c, 0)


@piece("cage", group="pod", note="window cage 1.5 x 1.4, bars, back at z=0")
def cage(m):
    c = (0.24, 0.23, 0.24)

    for y in (0.0, 0.7, 1.4):
        m.bar((-0.75, y, 0.24), (0.75, y, 0.24), 0.028, 0.028, "paint", c)

        for x in (-0.75, 0.75):
            m.bar((x, y, 0), (x, y, 0.25), 0.028, 0.028, "paint", c)

    for k in range(11):
        x = -0.75 + 0.15 * k
        m.box(x - 0.009, 0.0, 0.232, x + 0.009, 1.4, 0.25, "paint", c, 0, "td")


@piece("cabinet", group="cover", note="street cabinet 1.3 x 0.5 x 1.35")
def cabinet(m):
    c = (0.34, 0.38, 0.36)
    m.box(-0.70, 0, -0.30, 0.70, 0.12, 0.30, "concrete", "steel", 0.02, "d")
    m.box(-0.65, 0.12, -0.25, 0.65, 1.32, 0.25, "paint", c, 0.02, "d")
    m.box(-0.69, 1.32, -0.29, 0.69, 1.38, 0.30, "plates", c, 0.014)

    for x in (-0.62, 0.02):
        m.box(x, 0.18, 0.25, x + 0.60, 1.26, 0.27, "paint", tuple(k * 0.9 for k in c), 0.008, "b")
        m.box(x + 0.12, 0.30, 0.27, x + 0.48, 0.52, 0.275, "vents", "grey", 0, "b", size=0.7)
        m.box(x + (0.52 if x < 0 else 0.05), 0.70, 0.27, x + (0.55 if x < 0 else 0.08), 0.90, 0.31, "paint", "night", 0.006, "b")

    m.bills([(0.10, 0.62, 0.274), (0.50, 0.62, 0.274), (0.50, 1.06, 0.274), (0.10, 1.06, 0.274)], "bill1", 0.7)


def bag(m, x, z, r, h, seed, col):
    g = random.Random(seed)
    n = 11
    prof = [(0.75, 0.0), (1.0, 0.22), (0.97, 0.45), (0.72, 0.72), (0.30, 0.90), (0.10, 0.97), (0.16, 1.08)]
    rings = []

    for i, (k, y) in enumerate(prof):
        ring = []

        for j in range(n):
            a = 2 * math.pi * j / n
            q = r * k * (1 + 0.13 * math.sin(a * 3 + seed + i) + g.uniform(-0.09, 0.09))
            ring.append(np.array([x + q * math.sin(a), y * h * (1 + g.uniform(-0.03, 0.03)), z + q * math.cos(a)]))

        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            q = (j + 1) % n
            m.push([a[j], a[q], b[q]], [(0.3, 0.3), (0.36, 0.3), (0.36, 0.36)], 15, col)
            m.push([a[j], b[q], b[j]], [(0.3, 0.3), (0.36, 0.36), (0.3, 0.36)], 15, col)


@piece("trash", group="cover", note="rubbish bags and boxes against a wall, 1.8 wide, 0.7 deep, back at z=-0.35")
def trash(m):
    for x, z, r, h, s, c in ((-0.55, -0.02, 0.30, 0.52, 1, (0.07, 0.07, 0.08)), (0.02, 0.08, 0.26, 0.44, 2, (0.08, 0.08, 0.10)), (-0.22, -0.18, 0.25, 0.66, 3, (0.06, 0.07, 0.07)), (0.30, -0.14, 0.27, 0.50, 5, (0.10, 0.10, 0.11))):
        bag(m, x, z, r, h, s, c)

    with m.at(0.80, 0, -0.05, 18):
        m.box(-0.22, 0, -0.17, 0.22, 0.30, 0.17, "wood", (0.50, 0.38, 0.27), 0.008, "d")
        m.poly([(-0.22, 0.30, 0.17), (0.22, 0.30, 0.17), (0.25, 0.26, 0.33), (-0.19, 0.24, 0.32)], "wood", (0.55, 0.42, 0.30))

    with m.at(-0.95, 0, 0.18, -34):
        m.box(-0.16, 0, -0.13, 0.16, 0.20, 0.13, "wood", (0.46, 0.35, 0.25), 0.006, "d")

    with m.at(0.45, 0, 0.36, 12):
        m.box(-0.30, 0, -0.2, 0.30, 0.012, 0.2, "wood", (0.45, 0.35, 0.26), 0, "d")


@piece("litter", group="small", note="paper, cans and bottles on the ground, 2.4 x 2.4")
def litter(m):
    g = random.Random(21)

    for k in range(13):
        x, z, a = g.uniform(-1.2, 1.2), g.uniform(-1.2, 1.2), g.uniform(0, 360)

        with m.at(x, 0, z, a):
            if k % 3 == 0:
                w, d = g.uniform(0.05, 0.10), g.uniform(0.07, 0.14)
                p = [(-w, 0.008, d), (w, 0.012, d), (w, 0.02 + g.uniform(0, 0.03), -d), (-w, 0.006, -d)]
                m.poly(p, "paint", g.choice(((0.62, 0.60, 0.55), (0.50, 0.47, 0.40), (0.55, 0.55, 0.57), (0.34, 0.24, 0.17))))
            elif k % 3 == 1:
                c = g.choice(((0.45, 0.10, 0.08), (0.12, 0.22, 0.30), (0.40, 0.40, 0.42)))
                m.tube([(-0.055, 0.03, 0), (0.055, 0.03, 0)], 0.028, 8, "paint", c, caps=True)
            else:
                m.poly([(-0.05, 0.006, 0.04), (0.06, 0.006, 0.05), (0.05, 0.006, -0.04), (-0.03, 0.006, -0.06)], "paint", g.choice(((0.5, 0.48, 0.44), (0.20, 0.13, 0.09), (0.12, 0.12, 0.13))))


def housing(m, x0, y0, x1, y1, d, col="steel"):
    m.box(x0, y0, 0, x1, y1, d, "plates", col, 0.02, "f", edge=1.25)
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    inner = inset(ring, 0.05)

    for k in range(4):
        j = (k + 1) % 4
        m.poly([(*ring[k], d), (*ring[j], d), (*inner[j], d), (*inner[k], d)], "paint", col)
        m.poly([(*inner[k], d), (*inner[j], d), (*inner[j], d - 0.05), (*inner[k], d - 0.05)], "paint", "dark")

    return inner


def flag(m, name, w, h, colour, power):
    m.box(-0.13, 0, 0.42, 0.13, h, 0.42 + w, "plates", "steel", 0.02, "lr", edge=1.3)

    for s in (-1, 1):
        x = 0.13 * s
        z0, z1 = 0.42, 0.42 + w
        ring = [(z0, 0), (z1, 0), (z1, h), (z0, h)]
        inner = inset(ring, 0.055)
        turn = lambda p, o: (x - o * s, p[1], p[0])

        for k in range(4):
            j = (k + 1) % 4
            a, b, c, d = ring[k], ring[j], inner[j], inner[k]
            q = [turn(a, 0), turn(b, 0), turn(c, 0), turn(d, 0)]
            m.poly(q[::-1] if s > 0 else q, "paint", "steel")
            q = [turn(d, 0), turn(c, 0), turn(c, 0.03), turn(d, 0.03)]
            m.poly(q[::-1] if s > 0 else q, "paint", "dark")

        (a0, b0), (a1, b1) = inner[0], inner[2]
        q = [(x - 0.03 * s, b0, a1), (x - 0.03 * s, b0, a0), (x - 0.03 * s, b1, a0), (x - 0.03 * s, b1, a1)]
        m.bills(q if s > 0 else [q[1], q[0], q[3], q[2]], name)
        m.light((x + 0.25 * s, h / 2, 0.42 + w / 2), colour, 0.9 * w, 0.9 * h, power)

    for y in (h * 0.16, h * 0.84):
        m.bar((0, y, 0), (0, y, 0.44), 0.06, 0.06, "paint", "steel")
        m.box(-0.12, y - 0.12, 0, 0.12, y + 0.12, 0.035, "paint", "dark", 0.01, "b")

    m.tube([(0.05, h, 0.5), (0.06, h + 0.18, 0.35), (0.06, h + 0.30, 0.05), (0.06, h + 0.9, 0.03)], 0.016, 5, "paint", "night")


piece("flag_a", group="pod", note="lit box sign on arms, 0.75 x 2.2, two sides")(lambda m: flag(m, "panel0", 0.75, 2.2, "teal", 2.2))
piece("flag_b", group="pod", note="lit box sign on arms, 0.75 x 2.2, two sides")(lambda m: flag(m, "panel1", 0.75, 2.2, "red", 1.35))
piece("flag_c", group="pod", note="lit box sign on arms, 0.6 x 1.6, two sides")(lambda m: flag(m, "panel2", 0.6, 1.6, "white", 2.0))
piece("flag_d", group="pod", note="lit box sign on arms, 0.7 x 2.8, two sides")(lambda m: flag(m, "panel3", 0.7, 2.8, "warm", 2.2))


def glass(m, pts, colour, z, r=0.022, dark=False, closed=False):
    p = [(x, y, z) for x, y in pts]

    if dark:
        m.tube(p, r, 7, "glass", (0.5, 0.52, 0.55), closed=closed)
    else:
        m.tube(p, r, 8, light=colour, closed=closed)

    for x, y in pts[:: max(1, len(pts) // 4)]:
        m.box(x - 0.012, y - 0.012, 0.10, x + 0.012, y + 0.012, z, "paint", "grey", 0, "fb")


@piece("neon_ring", group="pod", note="wall box 1.3 x 1.3 with two glass rings, holders and wire")
def neonring(m):
    housing(m, -0.65, 0, 0.65, 1.3, 0.10, "dark")
    m.poly([(-0.6, 0.05, 0.05), (0.6, 0.05, 0.05), (0.6, 1.25, 0.05), (-0.6, 1.25, 0.05)], "plates", (0.20, 0.20, 0.23))
    circle = lambda r, a0, a1, n: [(r * math.cos(a0 + (a1 - a0) * k / n), 0.65 + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]
    glass(m, circle(0.46, 0.25, 6.0, 22), "teal", 0.16)
    glass(m, circle(0.31, 3.4, 9.2, 16), "teal", 0.16, dark=True)
    glass(m, [(-0.16, 0.56), (0, 0.76), (0.16, 0.56)], "white", 0.16)
    m.tube([(0.44, 0.7, 0.14), (0.52, 0.8, 0.12), (0.60, 1.30, 0.06), (0.60, 1.9, 0.03)], 0.012, 5, "paint", "night")
    m.light((0, 0.65, 0.3), "teal", 0.9, 0.9, 1.6)


@piece("neon_wave", group="pod", note="wall box 2.2 x 0.8 with glass waves, one dark")
def neonwave(m):
    housing(m, -1.1, 0, 1.1, 0.8, 0.10, "dark")
    m.poly([(-1.05, 0.05, 0.05), (1.05, 0.05, 0.05), (1.05, 0.75, 0.05), (-1.05, 0.75, 0.05)], "plates", (0.22, 0.20, 0.21))
    wave = lambda y, a: [(-0.92 + 1.84 * k / 26, y + a * math.sin(k / 26 * 12.6)) for k in range(27)]
    glass(m, wave(0.56, 0.08), "pink", 0.16)
    glass(m, wave(0.40, 0.08), "pink", 0.16, dark=True)
    glass(m, wave(0.24, 0.08), "warm", 0.16)
    m.tube([(0.92, 0.6, 0.14), (1.02, 0.7, 0.10), (1.02, 1.3, 0.03)], 0.012, 5, "paint", "night")
    m.light((0, 0.4, 0.3), "pink", 1.8, 0.5, 1.6)


@piece("neon_bars", group="pod", note="tall wall box 0.6 x 3 with upright tubes, one dark")
def neonbars(m):
    housing(m, -0.3, 0, 0.3, 3.0, 0.12, "dark")
    m.poly([(-0.25, 0.05, 0.07), (0.25, 0.05, 0.07), (0.25, 2.95, 0.07), (-0.25, 2.95, 0.07)], "plates", (0.22, 0.21, 0.22))

    for x, a, b, d in ((-0.14, 0.2, 2.8, False), (0.0, 0.5, 2.8, True), (0.14, 0.2, 2.3, False)):
        glass(m, [(x, a), (x, (2 * a + b) / 3), (x, (a + 2 * b) / 3), (x, b)], "red", 0.17, 0.024, d)

    m.light((0, 1.5, 0.35), "red", 0.4, 2.6, 1.8)


def shaped(m, name, x0, x1, h, paths, light):
    housing(m, x0, 0, x1, h, 0.10, "dark")
    m.poly([(x0 + 0.05, 0.05, 0.05), (x1 - 0.05, 0.05, 0.05), (x1 - 0.05, h - 0.05, 0.05), (x0 + 0.05, h - 0.05, 0.05)], "plates", (0.20, 0.20, 0.22))

    for p, c, d in paths:
        glass(m, p, c, 0.17, 0.026, d)

    m.tube([(x1 - 0.12, h * 0.7, 0.14), (x1 - 0.03, h * 0.8, 0.12), (x1 - 0.05, h + 0.1, 0.05), (x1 - 0.05, h + 0.7, 0.03)], 0.012, 5, "paint", "night")
    m.tube([(x0 + 0.12, 0.2, 0.10), (x0 + 0.05, 0.1, 0.12), (x0 + 0.1, -0.3, 0.03)], 0.012, 5, "paint", "night")

    for x in (x0 + 0.18, x1 - 0.18):
        m.box(x - 0.05, h, 0, x + 0.05, h + 0.22, 0.05, "paint", "steel", 0.01, "b")

    m.light(*light)


def curve(f, n):
    return [f(k / n) for k in range(n + 1)]


@piece("neon_drop", group="pod", note="wall box 1.1 x 1.5 with a glass drop and two arcs")
def neondrop(m):
    drop = curve(lambda t: (0.34 * math.sin(6.2832 * t) * max(math.sin(3.1416 * t), 0.0) ** 0.8, 0.78 + 0.46 * math.cos(6.2832 * t)), 26)
    inner = curve(lambda t: (0.17 * math.cos(3.5 + 1.7 * t), 0.62 + 0.17 * math.sin(3.5 + 1.7 * t)), 7)
    under = curve(lambda t: (-0.38 + 0.76 * t, 0.17 + 0.05 * math.cos(6.2832 * t)), 12)
    shaped(m, "drop", -0.55, 0.55, 1.5, [(drop, "green", False), (inner, "white", False), (under, "green", False)], ((0, 0.75, 0.32), "green", 0.7, 1.1, 1.8))


@piece("neon_arrow", group="pod", note="wall box 2.6 x 0.8 with four glass arrows, one dark")
def neonarrow(m):
    one = lambda x: [(x - 0.13, 0.66), (x + 0.02, 0.53), (x + 0.15, 0.40), (x + 0.02, 0.27), (x - 0.13, 0.14)]
    shaped(m, "arrow", -1.3, 1.3, 0.8, [(one(x), c, d) for x, c, d in ((-0.92, "teal", False), (-0.44, "teal", False), (0.04, "teal", True), (0.52, "teal", False), (0.98, "blue", False))], ((0, 0.4, 0.32), "teal", 2.2, 0.55, 1.9))


@piece("neon_cup", group="pod", note="wall box 1.5 x 1.5 with a glass bowl and steam")
def neoncup(m):
    bowl = [(-0.50, 0.70)] + curve(lambda t: (-0.46 * math.cos(3.1416 * t), 0.62 - 0.40 * math.sin(3.1416 * t)), 14) + [(0.50, 0.70)]
    rim = [(-0.56, 0.78), (-0.2, 0.78), (0.2, 0.78), (0.56, 0.78)]
    steam = lambda x: curve(lambda t: (x + 0.05 * math.sin(6.2832 * t), 0.92 + 0.40 * t), 10)
    shaped(m, "cup", -0.75, 0.75, 1.5, [(bowl, "pink", False), (rim, "pink", False), (steam(-0.22), "warm", False), (steam(0.0), "warm", True), (steam(0.22), "warm", False)], ((0, 0.75, 0.32), "pink", 1.0, 1.1, 1.8))


@piece("lightbox", group="pod", note="shop light box 2.8 x 0.62, lit panel behind bars")
def lightbox(m):
    inner = housing(m, -1.4, 0, 1.4, 0.62, 0.22, "steel")
    (a, b), (c, d) = inner[0], inner[2]
    m.bills([(a, b, 0.17), (c, b, 0.17), (c, d, 0.17), (a, d, 0.17)], "panel2", (1.0, 0.74, 0.44))

    for x in (-0.7, 0.0, 0.7):
        m.box(x - 0.02, 0.02, 0.18, x + 0.02, 0.60, 0.22, "paint", "dark", 0.005, "b")

    for x in (-1.1, 1.1):
        m.bar((x, 0.62, 0.05), (x, 0.95, 0.0), 0.04, 0.04, "paint", "steel")

    m.light((0, 0.31, 0.42), "warm", 2.5, 0.5, 1.7)


@piece("pendant", group="pod", note="lamp under a pod floor: 1 m cord, metal shade, top at y=0")
def pendant(m):
    m.box(-0.07, -0.06, -0.07, 0.07, 0, 0.07, "paint", "steel", 0.01, "t")
    m.tube([(0, -0.05, 0), (0.01, -0.45, 0), (0, -0.78, 0)], 0.011, 5, "paint", "night")
    m.lathe([(0.03, -0.76), (0.06, -0.80), (0.21, -0.93), (0.22, -0.97)], 14, "paint", (0.20, 0.21, 0.22))
    m.lathe([(0.205, -0.96), (0.04, -0.83)], 14, "paint", (0.5, 0.5, 0.48))
    m.lathe([(0.0, -1.03), (0.045, -1.0), (0.05, -0.94), (0.02, -0.88)], 8, "paint", 1.0, light="warm")
    m.light((0, -1.02, 0), "warm", 0.16, 0.16, 4.0)


@piece("drift", group="small", note="rubbish blown against a wall, 2.6 long on X, wall at z=0")
def drift(m):
    g = random.Random(77)

    for k in range(34):
        x = g.gauss(0, 0.55)
        z = abs(g.gauss(0, 0.13)) + 0.05
        s = g.uniform(0.7, 1.2)

        with m.at(x, 0, z, g.uniform(0, 360)):
            if k % 4 == 0:
                m.tube([(-0.05 * s, 0.028, 0), (0.05 * s, 0.028, 0)], 0.026, 7, "paint", g.choice(((0.42, 0.10, 0.08), (0.12, 0.22, 0.30), (0.40, 0.40, 0.42))), caps=True)
            else:
                w, d = g.uniform(0.05, 0.13) * s, g.uniform(0.06, 0.15) * s
                m.poly([(-w, 0.006, d), (w * 0.8, 0.014, d * 0.9), (w, 0.02 + g.uniform(0, 0.07), -d), (-w * 0.7, 0.008, -d)], "paint", g.choice(((0.50, 0.48, 0.44), (0.40, 0.36, 0.30), (0.34, 0.24, 0.17), (0.20, 0.13, 0.09), (0.16, 0.17, 0.18))))

    with m.at(0.55, 0, 0.17, 12):
        m.box(-0.24, 0, -0.14, 0.24, 0.16, 0.14, "wood", (0.44, 0.33, 0.24), 0.006, "d")

    bag(m, -0.45, 0.20, 0.20, 0.32, 6, (0.07, 0.07, 0.08))


@piece("screen", group="pod", note="picture screen 2.6 x 1.3 in a frame on brackets")
def screen(m):
    inner = housing(m, -1.3, 0, 1.3, 1.3, 0.18, "steel")
    (a, b), (c, d) = inner[0], inner[2]
    m.bills([(a, b, 0.14), (c, b, 0.14), (c, d, 0.14), (a, d, 0.14)], "wide0")

    for x in (-0.8, 0.8):
        m.box(x - 0.05, 1.3, 0, x + 0.05, 1.55, 0.05, "paint", "steel", 0.01, "b")

    m.light((0, 0.65, 0.4), "blue", 2.3, 1.1, 1.8)


@piece("bill", group="pod", note="two old posters on a wall")
def bills(m):
    m.bills([(-0.55, 0.0, 0.012), (-0.02, 0.02, 0.012), (-0.03, 0.78, 0.012), (-0.56, 0.76, 0.012)], "bill0", 0.5)
    m.bills([(0.05, -0.02, 0.012), (0.58, 0.0, 0.014), (0.55, 0.74, 0.012), (0.03, 0.76, 0.012)], "bill2", 0.45)


@piece("gutter", group="small", note="strip of dirt and leaves along a kerb, 4 long")
def gutter(m):
    r = random.Random(3)

    for k in range(4):
        x = -2 + k
        y = r.uniform(-0.008, 0.008)
        m.box(x + 0.006, 0, -0.13, x + 0.994, 0.075 + y, 0.13 + r.uniform(-0.01, 0.01), "concrete", tone(r.uniform(0.44, 0.58)), 0.022, "d")

        for s in (-1, 1):
            z = s * 0.143
            a, b = x + 0.03, x + 0.97
            q = [(a, 0.012, z), (b, 0.012, z), (b, 0.062 + y, z), (a, 0.062 + y, z)]
            worn = (0.66, 0.36, 0.07) if k % 2 == 0 else (0.20, 0.19, 0.19)
            m.poly(q if s > 0 else q[::-1], "paint", worn)
            c, d = (s * 0.055, s * 0.108) if s > 0 else (s * 0.108, s * 0.055)
            m.poly([(a, 0.079 + y, d), (b, 0.079 + y, d), (b, 0.079 + y, c), (a, 0.079 + y, c)], "paint", worn)


@piece("gantry", group="pod", note="pipe and service bridge over a street, 12 long on X, 1.6 deep, 1.7 high")
def gantry(m):
    c = (0.30, 0.29, 0.31)

    for z in (-0.75, 0.75):
        for y in (0.0, 1.5):
            m.bar((-6, y, z), (6, y, z), 0.12, 0.16, "plates", c, 0.012)

        for k in range(8):
            x = -6 + 1.5 * k
            up = k % 2 == 0
            m.bar((x, 0.05 if up else 1.45, z), (x + 1.5, 1.45 if up else 0.05, z), 0.07, 0.07, "paint", c)
            m.bar((x, 0, z), (x, 1.5, z), 0.07, 0.07, "paint", c)

    for k in range(9):
        x = -6 + 1.5 * k
        m.bar((x, 0.0, -0.75), (x, 0.0, 0.75), 0.08, 0.10, "paint", c)

    for z, y, r, col in ((-0.42, 0.24, 0.17, (0.38, 0.36, 0.34)), (0.0, 0.20, 0.12, (0.40, 0.28, 0.22)), (0.36, 0.26, 0.20, (0.32, 0.35, 0.36)), (0.1, 0.55, 0.07, (0.30, 0.32, 0.30))):
        m.tube([(-6, y, z), (6, y, z)], r, 10, "pipe", col)

        for x in (-4.2, -1.1, 2.0, 5.0):
            m.tube([(x - 0.05, y, z), (x + 0.05, y, z)], r * 1.28, 10, "pipe", tuple(k * 0.8 for k in col), caps=True)

    m.box(-6, -0.14, -0.72, 6, -0.10, 0.72, "deck", c, 0)
    m.box(-0.62, -0.42, -0.3, 0.62, -0.12, 0.3, "plates", c, 0.02)
    lit(m, (-0.5, -0.45, 0), (0.5, -0.45, 0), 0.03, "white")
    m.light((0, -0.6, 0), "white", 1.0, 0.1, 5.0)


@piece("blade_n", group="pod", note="tall service sign on a truss: 2.6 out, 9.4 high, two lit panels, one dead, tubes")
def bladen(m):
    c = (0.28, 0.27, 0.28)

    for z in (0.45, 2.65):
        for x in (-0.22, 0.22):
            m.bar((x, 0, z), (x, 9.4, z), 0.07, 0.07, "paint", c)

    for y in np.arange(0, 9.5, 1.34):
        for x in (-0.22, 0.22):
            m.bar((x, y, 0.45), (x, y, 2.65), 0.05, 0.05, "paint", c)

            if y < 9:
                m.bar((x, y, 0.45), (x, y + 1.34, 2.65), 0.03, 0.03, "paint", c)

        for z in (0.45, 2.65):
            m.bar((-0.22, y, z), (0.22, y, z), 0.05, 0.05, "paint", c)

    for y in (1.0, 4.6, 8.2):
        for x in (-0.22, 0.22):
            m.bar((x, y, 0), (x, y, 0.45), 0.09, 0.09, "paint", "steel")

        m.box(-0.4, y - 0.2, 0, 0.4, y + 0.2, 0.05, "plates", "dark", 0.012, "b")

    for name, y0, h, dead, colour in (("panel0", 0.25, 3.7, False, "teal"), ("panel1", 4.25, 2.0, True, "red"), ("panel2", 6.5, 2.65, False, "white")):
        m.box(-0.30, y0, 0.62, 0.30, y0 + h, 2.48, "plates", "steel", 0.02, "lr", edge=1.3)

        for s in (-1, 1):
            x = 0.30 * s

            for za, zb, ya, yb in ((0.62, 0.72, y0, y0 + h), (2.38, 2.48, y0, y0 + h), (0.72, 2.38, y0, y0 + 0.1), (0.72, 2.38, y0 + h - 0.1, y0 + h)):
                m.box(x - (0 if s > 0 else 0.03), ya, za, x + (0.03 if s > 0 else 0), yb, zb, "paint", "steel", 0, "l" if s > 0 else "r")

            q = [(x - 0.02 * s, y0 + 0.1, 2.38), (x - 0.02 * s, y0 + 0.1, 0.72), (x - 0.02 * s, y0 + h - 0.1, 0.72), (x - 0.02 * s, y0 + h - 0.1, 2.38)]
            m.bills(q if s > 0 else [q[1], q[0], q[3], q[2]], name, 0.16 if dead else 1.0)

            if not dead:
                m.light((x + 0.4 * s, y0 + h / 2, 1.55), colour, 1.5, h * 0.9, 3.2)

    for x in (-0.33, 0.33):
        for a, b in ((0.3, 1.8), (2.2, 3.9), (6.6, 7.7)):
            m.tube([(x, a, 2.60), (x, b, 2.60)], 0.026, 8, light="teal")

            for y in (a, b):
                m.box(x - 0.045, y - 0.05, 2.54, x + 0.045, y + 0.05, 2.65, "paint", "dark", 0)

    for k, z in enumerate((0.52, 0.57)):
        m.tube([(0.1, 9.4, z), (0.12, 9.9, 0.2 + z / 4), (0.12, 10.8, 0.04)], 0.018, 5, "paint", "night")

    m.tube([(-0.30, 4.2, 1.6), (-0.34, 3.9, 0.9), (-0.34, 3.2, 0.5), (-0.30, 0.0, 0.47)], 0.02, 5, "paint", "night")


def slits(m, n, w, h, gap):
    full = n * w + (n + 1) * gap
    housing(m, -full / 2, 0, full / 2, h + 2 * gap, 0.16, "dark")

    for k in range(n):
        x = -full / 2 + gap + k * (w + gap)
        m.pic([(x, gap, 0.125), (x + w, gap, 0.125), (x + w, gap + h, 0.125), (x, gap + h, 0.125)], "win%d" % k)

        for s in (x - gap / 2, x + w + gap / 2):
            m.box(s - 0.022, gap * 0.6, 0.11, s + 0.022, h + gap * 1.4, 0.185, "paint", "steel", 0.006, "tb")

    m.box(-full / 2 - 0.06, h + 2 * gap, 0, full / 2 + 0.06, h + 2 * gap + 0.05, 0.34, "plates", "steel", 0.01, "b")
    m.box(-full / 2 - 0.03, -0.05, 0, full / 2 + 0.03, 0, 0.22, "paint", "dark", 0.01, "b")

    for x in (-full / 2 + 0.05, full / 2 - 0.05):
        for y in (0.06, h + 2 * gap - 0.06):
            m.box(x - 0.018, y - 0.018, 0.16, x + 0.018, y + 0.018, 0.172, "paint", "grey", 0.004, "b")

    m.light((0, h / 2, 0.4), "warm", full * 0.8, h, 0.55)


piece("slot_4", group="pod", note="slit window with four deep panes, 2.3 x 0.7")(lambda m: slits(m, 4, 0.44, 0.44, 0.10))
piece("slot_2", group="pod", note="slit window with two panes, 1.3 x 0.9")(lambda m: slits(m, 2, 0.48, 0.62, 0.10))


def beacon(m, colour, second):
    m.box(-0.13, 0, 0, 0.13, 0.36, 0.12, "plates", "steel", 0.012, "b")
    m.box(-0.10, 0.03, 0.12, 0.10, 0.17, 0.13, "paint", "dark", 0.005, "b")

    for y in (0.055, 0.09, 0.125):
        m.box(-0.08, y, 0.13, 0.08, y + 0.012, 0.137, "paint", "night", 0, "b")

    for x, c in ((-0.055, colour), (0.055, second)):
        m.box(x - 0.042, 0.215, 0.12, x + 0.042, 0.315, 0.15, "paint", "night", 0.006, "b")
        m.strip((x - 0.028, 0.265, 0.152), (x + 0.028, 0.265, 0.152), 0.075, c, col=0.5)
        m.light((x, 0.265, 0.165), c, 0.07, 0.07, 0.10)

    m.tube([(0.05, 0.36, 0.05), (0.05, 0.75, 0.03), (0.35, 0.95, 0.03), (0.35, 1.5, 0.02)], 0.014, 6, "pipe", "dark")


piece("beacon_red", group="pod", note="small control box with two red lamps")(lambda m: beacon(m, "red", "red"))
piece("beacon_mix", group="pod", note="small control box, one cyan and one red lamp")(lambda m: beacon(m, "teal", "red"))
piece("beacon_warm", group="pod", note="small control box with two orange lamps")(lambda m: beacon(m, "warm", "warm"))
