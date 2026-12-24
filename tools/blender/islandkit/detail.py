import math

import arch
import ck


def stain(x0, x1, z0, z1, col, y=-0.004):
    return ck.Part([arch.flat(x0, x1, z0, z1, y, col)])


def pipes():
    out = ck.Part()
    top = 3.46
    out += ck.box(-0.13, -0.2, top - 0.22, 0.13, 0.0, top, "iron_lt", c=0.015, d=1, skip="b", taper=(0.7, 0.75))
    out += ck.bar((0.0, -0.13, top - 0.2), (0.0, -0.11, 0.22), 0.055, "grey", sides=6, caps=(False, False))
    out += ck.tube([(0.0, -0.11, 0.24), (0.0, -0.16, 0.1), (0.0, -0.3, 0.05)], 0.058, 6, "grey_dk", caps=(False, True), smooth=False, d=1)

    out += ck.box(0.28, -0.17, 1.12, 0.66, 0.0, 1.62, "steel", c=0.02, skip="b")
    out += ck.box(0.31, -0.175, 1.16, 0.63, -0.168, 1.58, "steel_lt", d=0)
    out += ck.box(0.4, -0.19, 1.3, 0.54, -0.17, 1.42, "glass", d=0)
    out += ck.tube([(0.47, -0.05, 1.62), (0.47, -0.05, 2.62), (0.52, -0.05, 2.72), (1.35, -0.05, 2.72)], 0.018, 4, "iron_dk", caps=(False, False), smooth=False, d=1)
    out += ck.tube([(0.47, -0.05, 1.12), (0.47, -0.05, 0.3)], 0.022, 4, "iron_dk", caps=(False, False), d=1)
    out += stain(-0.16, 0.12, 0.0, 0.85, "wall_dk", -0.003)
    out += stain(-0.1, 0.06, 0.85, 2.1, "wall", -0.003)
    out += stain(0.24, 0.72, 0.96, 1.12, "wall_dk", -0.003)

    return out


def ac():
    out = ck.Part()
    z = 2.36
    for x in (-0.28, 0.28):
        out += ck.box(x - 0.025, -0.4, z - 0.04, x + 0.025, 0.0, z, "iron", d=1, skip="b")
        out += ck.bar((x, -0.36, z - 0.02), (x, -0.005, z - 0.36), 0.015, "iron", sides=4, d=1)

    out += ck.box(-0.42, -0.36, z, 0.42, -0.04, z + 0.56, "wall_lt", c=0.025)
    out += ck.box(-0.36, -0.365, z + 0.06, 0.08, -0.35, z + 0.5, "grey_dk", d=0)

    out += ck.cyl((0.24, -0.2, z + 0.56), 0.05, 0.06, "iron_lt", sides=6, d=0)
    out += ck.tube([(0.3, -0.12, z), (0.3, -0.05, z - 0.2), (0.3, -0.04, 0.3)], 0.016, 4, "iron_dk", caps=(False, True), smooth=False, d=1)
    out += stain(0.22, 0.38, 0.0, 0.32, "wall_dk", -0.003)
    out += stain(-0.5, 0.5, z - 0.6, z - 0.42, "wall_dk", -0.003)

    return out


def wire():
    out = ck.Part()
    half = 2.15

    def line(y, z, sag, tone):
        pts = []
        n = 8 if ck.LOD == 0 else 4

        for i in range(n + 1):
            u = i / n
            x = -half + 2 * half * u
            pts.append((x, y, z - sag * 4 * u * (1 - u)))

        return ck.tube(pts, 0.013, 3, tone, caps=(False, False), d=2)

    out += line(-0.12, 3.25, 0.32, "iron_dk")
    out += line(-0.2, 3.12, 0.42, "iron")

    for x in (-half, half):
        out += ck.box(x - 0.03, -0.24, 3.0, x + 0.03, 0.0, 3.32, "iron", d=2, skip="b")
        out += ck.cyl((x, -0.16, 3.2), 0.035, 0.08, "wall_lt", sides=5, d=0)

    out += ck.box(-0.12, -0.34, 2.68, 0.12, -0.12, 2.82, "iron", c=0.01, d=1)
    out += ck.box(-0.08, -0.31, 2.52, 0.08, -0.15, 2.68, "glass_warm", d=1, taper=(1.25, 1.25))
    out += ck.bar((0.0, -0.21, 2.82), (0.0, -0.16, 2.94), 0.012, "iron_dk", sides=3, d=1)

    return out


def tank():
    out = ck.Part()

    for x in (-0.5, 0.5):
        for y in (-0.38, 0.38):
            out += ck.bar((x, y, 0.0), (x * 0.9, y * 0.9, 0.62), 0.03, "iron", sides=4, caps=(False, True), d=1)

    out += ck.box(-0.62, -0.46, 0.58, 0.62, 0.46, 0.66, "iron_lt", c=0.01, d=1)
    out += ck.tube([(-0.72, 0.0, 1.06), (0.72, 0.0, 1.06)], 0.42, 10, "wall_lt", caps=(True, True), smooth=True)

    for x in (-0.36, 0.36):
        out += ck.tube([(x - 0.03, 0.0, 1.06), (x + 0.03, 0.0, 1.06)], 0.432, 10, "steel", caps=(False, False), d=1)

    out += ck.cyl((0.0, 0.0, 1.45), 0.11, 0.08, "steel", sides=6, d=1)
    out += ck.tube([(0.72, 0.1, 0.96), (0.82, 0.1, 0.9), (0.82, 0.1, 0.0)], 0.025, 4, "grey_dk", caps=(False, False), smooth=False, d=1)
    out += ck.bar((-0.9, 0.55, 0.0), (-0.9, 0.55, 2.6), 0.022, "iron", sides=4, d=1)
    out += ck.bar((-1.2, 0.55, 2.3), (-0.6, 0.55, 2.3), 0.012, "iron_lt", sides=3, d=1)
    out += ck.bar((-1.1, 0.55, 2.0), (-0.7, 0.55, 2.0), 0.012, "iron_lt", sides=3, d=1)
    out += ck.bar((-0.9, 0.4, 2.15), (-0.9, 0.72, 2.15), 0.012, "iron_lt", sides=3, d=1)
    out += ck.box(-0.98, 0.47, 0.0, -0.82, 0.63, 0.06, "stone", d=1, skip="d")
    out += ck.cyl((0.95, -0.55, 0.0), 0.07, 0.55, "grey", sides=6, d=1)
    out += ck.cyl((0.95, -0.55, 0.55), 0.12, 0.08, "iron_lt", sides=6, rt=0.02, d=1, smooth=False)

    return out


def awning():
    out = ck.Part()
    w = 0.74
    z0, z1, depth = 2.62, 2.28, 0.95
    stripes = 5

    for i in range(stripes):
        x0 = -w + 2 * w * i / stripes
        x1 = -w + 2 * w * (i + 1) / stripes
        tone = "canvas" if i % 2 == 0 else "blue"
        out += ck.quad([(x0, 0.0, z0), (x1, 0.0, z0), (x1, -depth, z1), (x0, -depth, z1)], tone, double=True)
        out += ck.quad([(x0, -depth, z1), (x1, -depth, z1), (x1, -depth, z1 - 0.22), ((x0 + x1) / 2, -depth, z1 - 0.3), (x0, -depth, z1 - 0.22)], ck.shade(tone, 0.9), double=True, d=1)

    for x in (-w, w):
        out += ck.quad([(x, 0.0, z0), (x, -depth, z1), (x, -depth, z1 - 0.22), (x, 0.0, z0 - 0.06)], ck.shade("canvas", 0.85), double=True, d=1)
        out += ck.bar((x * 0.96, -0.02, z0 - 0.62), (x * 0.96, -depth + 0.04, z1 - 0.02), 0.016, "iron", sides=4, d=1)

    out += ck.box(-w - 0.04, -0.09, z0 - 0.02, w + 0.04, 0.0, z0 + 0.08, "iron", c=0.01, d=1, skip="b")
    out += stain(-w, w, z0 - 0.75, z0 - 0.02, "wall_dk", -0.003)

    return out


def crate(x, y, z, turn, tone):
    out = ck.Part()
    hx, hy, h = 0.34, 0.24, 0.24
    part = ck.Part()

    if True:
        part += ck.box(-hx, -hy, 0.0, hx, hy, h, tone, c=0.02, skip="d")
        part += ck.box(-hx + 0.05, -hy - 0.006, 0.07, hx - 0.05, -hy, h - 0.07, ck.shade(tone, 0.8), d=1)
        part += ck.box(-hx + 0.05, hy, 0.07, hx - 0.05, hy + 0.006, h - 0.07, ck.shade(tone, 0.8), d=1)
        return part.rot(turn).move(x, y, z)

    part += ck.box(-hx, -hy, 0.0, hx, hy, 0.03, ck.shade(tone, 0.82), d=1)

    for sy in (-1, 1):
        for k in range(2):
            zz = 0.035 + k * 0.105
            part += ck.box(-hx, sy * hy - 0.012, zz, hx, sy * hy + 0.012, zz + 0.09, tone if k % 2 else ck.shade(tone, 1.08), d=1, skip="d")

    for sx in (-1, 1):
        part += ck.box(sx * hx - 0.012, -hy, 0.035, sx * hx + 0.012, hy, h, ck.shade(tone, 0.94), d=1, skip="d")

    part += ck.box(-hx + 0.012, -hy + 0.012, 0.03, hx - 0.012, hy - 0.012, h - 0.04, "shadow", d=1, skip="d")
    out += part.rot(turn).move(x, y, z)

    return out


def crates():
    out = ck.Part()
    out += ck.box(-0.62, -0.42, 0.0, 0.62, 0.42, 0.12, "wood_dk", c=0.012, d=2, skip="d")

    for x in (-0.5, 0.0, 0.5):
        out += ck.box(x - 0.06, -0.42, 0.0, x + 0.06, 0.42, 0.1, "wood", d=1, skip="d")

    out += crate(-0.28, -0.08, 0.12, 0.0, "wood_lt")
    out += crate(0.3, -0.06, 0.12, 4.0, "blue")
    out += crate(-0.24, -0.1, 0.36, 2.0, "teal")
    out += crate(0.2, 0.02, 0.36, -6.0, "wood")
    out += crate(-0.05, -0.04, 0.6, 9.0, "wood_lt")
    out += crate(0.95, 0.12, 0.0, 28.0, "terra")
    out += ck.torus((-0.95, -0.1, 0.05), 0.24, 0.045, "rope", segs=10, sides=4, axis="Z", d=1)
    out += ck.torus((-0.95, -0.1, 0.13), 0.2, 0.045, "rope_dk", segs=10, sides=4, axis="Z", d=1)

    return out


SMALL = {"reach": 0.5, "ao": 0.55, "grime": 0.18, "grime_h": 0.35}
WALL = {"reach": 0.6, "ao": 0.6, "grime": 0.0, "under": 0.3}

ALL = {
    "pipes": (pipes, WALL),
    "ac": (ac, WALL),
    "wire": (wire, {"reach": 0.4, "ao": 0.3, "grime": 0.0, "ground": False}),
    "tank": (tank, SMALL),
    "awning": (awning, WALL),
    "crates": (crates, SMALL),
}
