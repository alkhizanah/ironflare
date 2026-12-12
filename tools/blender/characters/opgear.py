import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Matrix, Vector

import realkit as rk
import opkit as ok
from opkit import X, Y, Z, add, box, lerp, oval, reach, slab, tube

HEAD_SKULL = ((1.560, 0.046, 0.052, 0.060), (1.597, 0.076, 0.084, 0.088), (1.652, 0.096, 0.102, 0.102), (1.712, 0.100, 0.106, 0.108), (1.757, 0.088, 0.092, 0.098), (1.784, 0.052, 0.055, 0.060))
HEAD_MASK = ((1.674, 0.110, 0.126, 0.0), (1.640, 0.108, 0.138, 0.012), (1.602, 0.096, 0.124, 0.006), (1.570, 0.076, 0.100, 0.0), (1.552, 0.050, 0.064, 0.0))
HEAD = "rigid:DEF-head"
CHEST = "rigid:DEF-spine.003"


def wrap_patch(name, tree, centre, zs, angles, weight, gap=0.004, thick=0.014, sharp=40, inset=0.007, floor=0.08, swell=0.0):
    grid, normals = [], []

    for j, z in enumerate(zs):
        row, rn = [], []

        for i, a in enumerate(angles):
            th = math.radians(a)
            d = Vector((math.sin(th), -math.cos(th), 0))
            origin = Vector((centre[0], centre[1], z))
            r = max((reach(tree, origin + Z * dz, d, 0.4) or floor) for dz in (-0.012, 0.0, 0.012))
            bulge = swell * math.sin(math.pi * i / (len(angles) - 1)) * math.sin(math.pi * j / (len(zs) - 1))
            row.append(origin + d * (r + gap + bulge))
            rn.append(d)

        grid.append(row)
        normals.append(rn)

    return slab(name, grid, normals, thick, weight, sharp, inset)


def arm_patch(name, tree, side, xs, angles, weight, z=1.441, y=0.064, gap=0.003, thick=0.012, sharp=40, inset=0.006, swell=0.0, floor=0.075):
    grid, normals = [], []

    for j, x in enumerate(xs):
        row, rn = [], []

        for i, a in enumerate(angles):
            th = math.radians(a)
            d = Vector((0, -math.sin(th), math.cos(th)))
            origin = Vector((side * x, y, z))
            r = max((reach(tree, origin + X * side * dx, d, 0.22) or floor) for dx in (-0.016, 0.0, 0.016))
            bulge = swell * math.sin(math.pi * i / (len(angles) - 1)) * math.sin(math.pi * j / (len(xs) - 1))
            row.append(origin + d * (r + gap + bulge))
            rn.append(d)

        grid.append(row)
        normals.append(rn)

    return slab(name, grid, normals, thick, weight, sharp, inset)


def ring_arm(name, tree, side, x0, x1, n, weight, gap=0.002, thick=0.012, y=0.064, z=1.438, floor=0.05, sharp=42):
    rows = [[], [], [], []]

    for i in range(n):
        th = math.tau * (i + 0.5) / n
        d = Vector((0, -math.sin(th), math.cos(th)))
        samples = [reach(tree, Vector((side * lerp(x0, x1, k / 3), y, z)), d, 0.2) for k in range(4)]
        r = max([s for s in samples if s is not None] or [floor]) + gap

        for row, (x, rr) in enumerate(((x0, r - 0.01), (x0 + 0.004, r + thick), (x1 - 0.004, r + thick), (x1, r - 0.01))):
            rows[row].append(Vector((side * x, y, z)) + d * rr)

    return tube(name, rows, [0] * 4, weight, False, False, True, sharp)


def lathe_x(name, centre, side, profile, outline, weight, sharp=24, cap0=True, cap1=True):
    c = Vector(centre)
    rings = [[c + Vector((side * x, u * k, w * k)) for u, w in outline] for x, k in profile]

    return tube(name, rings, [0] * len(rings), weight, cap0, cap1, True, sharp)


def ngon(n, ru, rw, off=0.5):
    return [(math.cos(math.tau * (i + off) / n) * ru, math.sin(math.tau * (i + off) / n) * rw) for i in range(n)]


def arc_band(name, rows, weight, n, a0, a1, cy=0.008, sharp=45, back=0.97):
    rings = [[], [], [], []]

    for i in range(n + 1):
        th = math.radians(lerp(a0, a1, i / n))
        s, c = math.sin(th), math.cos(th)
        z0, z1, rx, ry = rows(th)

        for k, (z, m) in enumerate(((z0, back), (z0 + 0.002, 1.0), (z1 - 0.002, 1.0), (z1, back))):
            rings[k].append(Vector((s * rx * m, cy - c * ry * m, z)))

    return tube(name, rings, [0] * 4, weight, False, False, False, sharp)


def lens(name, rows, n, spread, weight=HEAD, cy=0.006, notch=0.016, droop=0.008):
    out = []

    for j, (z, rx, ry) in enumerate(rows):
        ring = []

        for i in range(n + 1):
            a = math.radians(lerp(-spread, spread, i / n))
            lift = notch * max(0.0, 1 - abs(a) / 0.42) if j == 0 else 0.0
            sag = -droop * (abs(a) / 1.4) ** 3 * (1 - j / max(len(rows) - 1, 1))
            ring.append(Vector((math.sin(a) * rx, cy - math.cos(a) * ry, z + lift + sag)))

        out.append(ring)

    tube(name, out, [0] * len(rows), weight, False, False, False, 60)

    return out


def rim(name, base, dz, h, weight=HEAD, cy=0.006, deep=1.035, sharp=40):
    inner = [Vector((p.x * 0.99, cy + (p.y - cy) * 0.99, p.z + dz)) for p in base]
    front = [Vector((p.x * deep, cy + (p.y - cy) * deep, p.z + dz + h * 0.25)) for p in base]
    front2 = [Vector((p.x * deep, cy + (p.y - cy) * deep, p.z + dz + h * 0.8)) for p in base]
    back = [Vector((p.x * 0.97, cy + (p.y - cy) * 0.97, p.z + dz + h)) for p in base]

    return tube(name, [inner, front, front2, back], [0] * 4, weight, False, False, False, sharp)


def panel_grid(name, fn, nu, nv, thick, weight, sharp=42, inset=0.007):
    grid, normals = [], []

    for j in range(nv + 1):
        row, rn = [], []

        for i in range(nu + 1):
            p, n = fn(-1 + 2 * i / nu, j / nv)
            row.append(Vector(p))
            rn.append(Vector(n).normalized())

        grid.append(row)
        normals.append(rn)

    return slab(name, grid, normals, thick, weight, sharp, inset)


def strap_run(name, path, width, thick, weight, sharp=40):
    rings = []

    for k, (p, n) in enumerate(path):
        p, n = Vector(p), Vector(n).normalized()
        a = Vector(path[max(k - 1, 0)][0])
        b = Vector(path[min(k + 1, len(path) - 1)][0])
        t = (b - a).normalized()
        side = t.cross(n).normalized()
        rings.append([p - side * width / 2 - n * 0.006, p - side * (width / 2 - 0.006) + n * thick, p + side * (width / 2 - 0.006) + n * thick, p + side * width / 2 - n * 0.006])

    return tube(name, rings, [0] * len(rings), weight, True, True, True, sharp)
