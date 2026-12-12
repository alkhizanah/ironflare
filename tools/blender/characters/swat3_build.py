import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Matrix, Vector

import realkit as rk
import swat3_head
import opkit as ok
from opkit import OCT, X, Y, Z, PARTS, assemble, band_ring, box, hanger, lerp, pad, pouch, reach, slab, spow, tree_of, tube

WORK = os.path.expanduser(os.environ.get("WORK", "~/.cache/df-patches/char/swat3/work"))
OUT = os.path.expanduser(os.environ.get("OUT", "~/.cache/df-patches/char/swat3/model"))
LOD0, LOD1, LOD2 = 11958, 3000, 998


LEG = (
    (0.962, 0.092, 0.094, 0.088, 0.074, 0.082, 0.004, 0.0, 0.0, 0.00),
    (0.912, 0.102, 0.114, 0.106, 0.084, 0.090, 0.000, 0.0, 0.0, 0.00),
    (0.855, 0.102, 0.108, 0.112, 0.083, 0.097, -0.002, 0.5, 0.010, 0.04),
    (0.805, 0.098, 0.100, 0.108, 0.080, 0.099, -0.002, 0.0, 0.006, 0.02),
    (0.760, 0.105, 0.098, 0.113, 0.082, 0.101, -0.003, 0.5, 0.016, 0.06),
    (0.722, 0.090, 0.088, 0.098, 0.074, 0.099, 0.000, 0.0, -0.012, 0.02),
    (0.680, 0.108, 0.098, 0.112, 0.084, 0.100, -0.004, 0.5, 0.022, 0.07),
    (0.642, 0.084, 0.082, 0.090, 0.070, 0.098, 0.000, 0.0, -0.014, 0.03),
    (0.605, 0.104, 0.092, 0.108, 0.084, 0.101, -0.004, 0.5, 0.020, 0.08),
    (0.568, 0.080, 0.070, 0.086, 0.070, 0.098, 0.000, 0.0, -0.006, 0.02),
    (0.532, 0.080, 0.072, 0.083, 0.069, 0.098, 0.002, 0.5, 0.000, 0.01),
    (0.494, 0.078, 0.086, 0.088, 0.072, 0.099, 0.004, 0.0, 0.006, 0.03),
    (0.458, 0.070, 0.080, 0.078, 0.064, 0.100, 0.006, 0.5, -0.016, 0.04),
    (0.420, 0.092, 0.108, 0.105, 0.080, 0.103, 0.010, 0.0, 0.022, 0.08),
    (0.382, 0.074, 0.088, 0.084, 0.068, 0.101, 0.014, 0.5, -0.018, 0.04),
    (0.348, 0.100, 0.108, 0.114, 0.086, 0.104, 0.018, 0.0, 0.020, 0.09),
    (0.312, 0.098, 0.104, 0.110, 0.084, 0.102, 0.022, 0.5, -0.016, 0.06),
    (0.288, 0.070, 0.080, 0.076, 0.064, 0.100, 0.028, 0.0, 0.006, 0.02),
    (0.262, 0.056, 0.064, 0.056, 0.052, 0.098, 0.030, 0.0, 0.000, 0.00),
)


LEG_BUMPS = {6: (1.7, 0.07, 0.7), 8: (-0.4, 0.07, 0.7), 13: (2.6, 0.07, 0.8), 15: (0.9, 0.07, 0.8)}


TORSO = (
    (0.985, 0.156, 0.118, 0.120, 0.0),
    (1.040, 0.158, 0.122, 0.122, 0.5),
    (1.085, 0.160, 0.122, 0.122, 0.0),
    (1.150, 0.158, 0.120, 0.120, 0.0),
    (1.230, 0.170, 0.130, 0.128, 0.0),
    (1.310, 0.184, 0.132, 0.132, 0.0),
    (1.385, 0.190, 0.122, 0.126, 0.0),
    (1.440, 0.168, 0.100, 0.108, 0.0),
    (1.478, 0.112, 0.078, 0.086, 0.0),
    (1.492, 0.070, 0.064, 0.070, 0.0),
)


PELVIS = ((1.015, 0.152, 0.112, 0.116), (0.972, 0.162, 0.114, 0.122), (0.925, 0.168, 0.102, 0.124), (0.878, 0.132, 0.088, 0.108), (0.840, 0.074, 0.060, 0.078), (0.815, 0.028, 0.034, 0.042))
COLLAR = ((1.452, 0.108, 0.098, 0.100, 0.0), (1.500, 0.088, 0.084, 0.092, 0.014), (1.534, 0.082, 0.078, 0.088, 0.022))


ARM = (
    (0.118, 0.060, 0.060, 0.060, 0.060, 0.0, 0.000, 0.00),
    (0.162, 0.084, 0.086, 0.088, 0.078, 0.0, 0.000, 0.00),
    (0.208, 0.090, 0.092, 0.096, 0.082, 0.0, 0.004, 0.02),
    (0.252, 0.080, 0.084, 0.086, 0.078, 0.5, -0.008, 0.03),
    (0.296, 0.090, 0.092, 0.092, 0.090, 0.0, 0.016, 0.07),
    (0.340, 0.074, 0.076, 0.076, 0.072, 0.5, -0.012, 0.03),
    (0.382, 0.082, 0.086, 0.082, 0.088, 0.0, 0.016, 0.07),
    (0.418, 0.062, 0.068, 0.066, 0.064, 0.5, -0.012, 0.03),
    (0.450, 0.080, 0.086, 0.078, 0.092, 0.0, 0.016, 0.09),
    (0.486, 0.062, 0.068, 0.064, 0.066, 0.5, -0.012, 0.03),
    (0.522, 0.082, 0.082, 0.078, 0.088, 0.0, 0.018, 0.08),
    (0.566, 0.068, 0.068, 0.068, 0.068, 0.5, -0.010, 0.04),
    (0.608, 0.072, 0.072, 0.068, 0.076, 0.0, 0.014, 0.07),
    (0.640, 0.055, 0.056, 0.054, 0.058, 0.5, -0.006, 0.03),
    (0.660, 0.067, 0.067, 0.064, 0.070, 0.0, 0.006, 0.05),
    (0.678, 0.052, 0.052, 0.050, 0.052, 0.0, 0.000, 0.00),
    (0.681, 0.062, 0.062, 0.059, 0.061, 0.0, 0.000, 0.00),
    (0.718, 0.059, 0.059, 0.056, 0.058, 0.0, 0.000, 0.00),
    (0.722, 0.040, 0.040, 0.036, 0.036, 0.0, 0.000, 0.00),
)


VEST = (
    (1.045, 0.168, 0.138, 0.144),
    (1.140, 0.176, 0.150, 0.152),
    (1.240, 0.192, 0.160, 0.158),
    (1.330, 0.200, 0.160, 0.158),
    (1.420, 0.178, 0.136, 0.144),
    (1.470, 0.150, 0.110, 0.122),
)


def vest_point(th, z, extra=0.0):
    return ok.vest_point(VEST, th, z, extra)


def vest_panel(name, zs, spans, nu, thick, extra=0.0, centre=0.0):
    return ok.vest_panel(VEST, name, zs, spans, nu, thick, extra, centre)


def vest():
    vest_panel("plate_front", (1.048, 1.14, 1.25, 1.34, 1.39, 1.425), (50, 54, 56, 50, 36, 30), 6, 0.026)
    vest_panel("plate_back", (1.048, 1.16, 1.28, 1.36, 1.42, 1.452), (52, 56, 58, 52, 42, 30), 6, 0.028, 0.0, 180)

    for side, c in (("L", 84), ("R", -84)):
        vest_panel("cummer" + side, (1.052, 1.15, 1.245), (38, 40, 36), 4, 0.016, -0.004, c)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        path = [(0.098, -0.150, 1.368, 0.062), (0.112, -0.122, 1.448, 0.068), (0.122, -0.052, 1.528, 0.074), (0.124, 0.030, 1.540, 0.076), (0.116, 0.108, 1.500, 0.072), (0.098, 0.162, 1.405, 0.062)]
        rings = []

        for k, (x, y, z, w) in enumerate(path):
            a = Vector(path[max(k - 1, 0)][:3])
            b = Vector(path[min(k + 1, len(path) - 1)][:3])
            t = (b - a).normalized()
            up = Vector((0, t.z, -t.y)).normalized()

            if up.dot(Vector((0, y - 0.012, z - 1.36))) < 0:
                up = -up

            c = Vector((sx * x, y, z))
            rings.append([c + X * (-w / 2) - up * 0.012, c + X * (-w / 2 + 0.008) + up * 0.014, c + X * (w / 2 - 0.008) + up * 0.014, c + X * (w / 2) - up * 0.012])

        tube("strap" + side, rings, [0] * len(rings), "body_gear", True, True, True, 38)
        box("strapbuckle" + side, (0.05, 0.016, 0.034), (sx * 0.104, -0.168, 1.402), "body_gear", 0.005, pitch=math.radians(-24))

    for k, x in enumerate((-0.117, -0.039, 0.039, 0.117)):
        th = math.asin(max(min(x / 0.2, 1), -1)) * 1.12
        p, n = vest_point(th, 1.145, 0.026)
        yaw = math.atan2(n.x, -n.y) * 0.7
        pouch(f"magp{k}", (0.072, 0.056, 0.146), (x, p.y - 0.018, 1.122), yaw, "body_gear")

    pouch("admin", (0.15, 0.028, 0.082), (0.0, -0.172, 1.283), 0.0, "body_gear", True, False)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        pouch("side" + side, (0.092, 0.052, 0.128), (sx * 0.2, -0.032, 1.128), sx * math.radians(84), "body_gear")

    pouch("radio", (0.056, 0.042, 0.078), (0.128, -0.158, 1.292), math.radians(28), "body_gear", False, True)
    box("radio_body", (0.046, 0.032, 0.046), (0.134, -0.158, 1.35), "body_gear", 0.007, math.radians(28))
    rings = [[Vector((0.148 + k * 0.012 + r * math.cos(i * math.tau / 5), -0.154 + k * 0.01 + r * math.sin(i * math.tau / 5), 1.368 + k * 0.1)) for i in range(5)] for k, r in ((0, 0.007), (1, 0.0035))]
    tube("antenna", rings, [0, 0], "body_gear", False, True, True, 60)
    box("hydro", (0.208, 0.054, 0.252), (0.0, 0.19, 1.232), "body_gear", 0.022, taper=0.9)
    box("hydro_flap", (0.176, 0.028, 0.076), (0.0, 0.214, 1.3), "body_gear", 0.008)
    box("hydro_pocket", (0.15, 0.026, 0.1), (0.0, 0.218, 1.168), "body_gear", 0.009)
    rings = [[Vector((x, y + dy, z + dz)) for dy, dz in ((-0.008, -0.008), (0.008, -0.008), (0.008, 0.008), (-0.008, 0.008))] for x, y, z in ((-0.05, 0.158, 1.432), (-0.034, 0.178, 1.468), (0.034, 0.178, 1.468), (0.05, 0.158, 1.432))]
    tube("drag", rings, [0] * 4, "body_gear", True, True, True, 40)


def belt(tree):
    band_ring("belt", tree, Vector((0, 0.012, 0)), 24, 0.936, 0.998, 0.004, 0.016, "body_gear")

    def surface(angle, z):
        d = Vector((math.sin(angle), -math.cos(angle), 0))

        return Vector((0, 0.012, z)) + d * (reach(tree, Vector((0, 0.012, z)), d) + 0.022)

    front = surface(0, 0.967)
    box("buckle", (0.09, 0.02, 0.054), (0, front.y - 0.004, 0.967), "body_gear", 0.008)

    for sx in (-1, 1):
        box(f"buckle_bar{sx + 1}", (0.018, 0.026, 0.032), (sx * 0.022, front.y - 0.008, 0.967), "body_gear", 0.004)

    for name, angle, size, z in (("pmag", 38, (0.07, 0.048, 0.096), 0.945), ("sidepouch", -44, (0.062, 0.044, 0.086), 0.95), ("dump", 142, (0.115, 0.072, 0.13), 0.928), ("ifak", 192, (0.13, 0.062, 0.106), 0.93)):
        a = math.radians(angle)
        p = surface(a, 0.962)
        d = Vector((math.sin(a), -math.cos(a), 0))
        at = p + d * (size[1] * 0.36)
        pouch(name, size, (at.x, at.y, z), a, "body_gear")


def thighs(leg):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(leg[side])
        centre = Vector((sx * 0.099, -0.002, 0))

        for k, (z0, z1, tilt) in enumerate(((0.792, 0.832, 0.012), (0.704, 0.742, 0.008))):
            band_ring(f"legstrap{side}{k}", tree, centre, 14, z0, z1, 0.003, 0.01, "legs", tilt * sx)
            a = math.radians(sx * 20)
            d = Vector((math.sin(a), -math.cos(a), 0))
            zc = (z0 + z1) / 2 + tilt * sx * math.sin(a)
            r = reach(tree, Vector((centre.x, centre.y, zc)), d) + 0.018
            p = Vector((centre.x, centre.y, zc)) + d * r
            box(f"legbuckle{side}{k}", (0.062, 0.018, 0.046), p, "legs", 0.007, a)

        for k, (z0, z1) in enumerate(((0.575, 0.6), (0.452, 0.478))):
            band_ring(f"kneestrap{side}{k}", tree, Vector((sx * 0.098, 0.0, 0)), 14, z0, z1, 0.002, 0.008, "legs")

        out = lambda z: centre.x + sx * (reach(tree, Vector((centre.x, centre.y, z)), X * sx) or 0.1)

        if side == "R":
            box("platform", (0.026, 0.116, 0.18), (out(0.76) - 0.012, -0.002, 0.765), "rigid:DEF-thigh.R", 0.009)
            box("holster", (0.056, 0.078, 0.158), (out(0.76) - 0.036, -0.012, 0.748), "rigid:DEF-thigh.R", 0.018, pitch=math.radians(-5), taper=0.82)
            box("holster_hood", (0.062, 0.084, 0.036), (out(0.76) - 0.036, -0.019, 0.836), "rigid:DEF-thigh.R", 0.01, pitch=math.radians(-5))
            box("grip", (0.034, 0.044, 0.095), (out(0.76) - 0.036, 0.012, 0.888), "rigid:DEF-thigh.R", 0.011, pitch=math.radians(-26))
            box("slide_end", (0.032, 0.05, 0.03), (out(0.76) - 0.036, -0.032, 0.868), "rigid:DEF-thigh.R", 0.006, pitch=math.radians(-12))
            x = out(0.76)
            hanger("hangerR", [((-0.172, 0.0, 0.955), (1, 0, 0)), ((x - 0.022, 0.0, 0.9), (1, 0, 0)), ((x - 0.016, 0.0, 0.84), (1, 0, 0))], 0.048, 0.014, "legs")
        else:
            x = out(0.755)
            box("platformL", (0.022, 0.112, 0.15), (x + 0.008, -0.004, 0.758), "rigid:DEF-thigh.L", 0.009)
            pouch("legpouch", (0.096, 0.054, 0.122), (x + 0.037, -0.006, 0.752), math.radians(90), "rigid:DEF-thigh.L")
            hanger("hangerL", [((0.172, 0.0, 0.955), (1, 0, 0)), ((x + 0.016, 0.0, 0.9), (1, 0, 0)), ((x + 0.012, 0.0, 0.825), (1, 0, 0))], 0.048, 0.014, "legs")


def knees(leg):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(leg[side])
        centre = Vector((sx * 0.098, 0.0, 0.528))
        soft = [(u * 1.14, w * 1.1) for u, w in OCT]
        pad("kneesoft" + side, tree, centre, -Y, Z, soft, ((-0.016, 1.0, 1.0), (0.014, 1.0, 1.0), (0.022, 0.86, 0.88)), f"rigid:DEF-shin.{side}", 0.9)
        pad("kneecap" + side, tree, centre + Z * 0.002, -Y, Z, OCT, ((0.016, 0.98, 0.98), (0.038, 0.94, 0.95), (0.056, 0.64, 0.7)), f"rigid:DEF-shin.{side}", 0.75)


def elbows(arm):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(arm[side])
        centre = Vector((sx * 0.487, 0.064, 1.437))
        shape = [(w * 0.72, u * 0.78) for u, w in OCT]
        pad("elbow" + side, tree, centre, Y, Z, shape, ((-0.012, 1.0, 1.0), (0.012, 0.96, 0.96), (0.026, 0.6, 0.66)), f"rigid:DEF-forearm.{side}", 0.7)
        grid, normals = [], []

        for x in (0.158, 0.195, 0.248, 0.286):
            row, rn = [], []

            for k in range(6):
                a = math.radians(lerp(-62, 62, k / 5))
                d = Vector((0, -math.sin(a), math.cos(a)))
                origin = Vector((sx * x, 0.064, 1.441))
                r = max((reach(tree, origin + X * sx * dx, d, 0.2) or 0.07) for dx in (-0.016, 0.0, 0.016))
                row.append(origin + d * (r + 0.002))
                rn.append(d)

            grid.append(row)
            normals.append(rn)

        slab("shoulderpad" + side, grid, normals, 0.014, "body_gear", 40, 0.008)
        grid, normals = [], []

        for x in (0.3, 0.335, 0.37):
            row, rn = [], []

            for k in range(4):
                a = math.radians(lerp(-40, 40, k / 3))
                d = Vector((0, -math.sin(a), math.cos(a)))
                origin = Vector((sx * x, 0.064, 1.437))
                r = max((reach(tree, origin + X * sx * dx, d, 0.2) or 0.07) for dx in (-0.016, 0.0, 0.016))
                row.append(origin + d * (r + 0.001))
                rn.append(d)

            grid.append(row)
            normals.append(rn)

        slab("sleevepatch" + side, grid, normals, 0.007, "body_gear", 40, 0.004)


HEAD_C = Vector((0, 0.006, 0))


def helmet():
    n = 18
    verts_rings = []
    rows = ((0.000, 0.138, 0.154, 0.144), (0.009, 0.134, 0.149, 0.140), (0.040, 0.130, 0.144, 0.136), (0.072, 0.114, 0.126, 0.122), (0.098, 0.082, 0.092, 0.090), (0.112, 0.040, 0.046, 0.046))

    def rim(th):
        c = math.cos(th)

        return 1.708 + 0.012 * max(c, 0) - 0.046 * max(-c, 0) ** 0.8 - 0.004 * abs(math.sin(th))

    for k, (h, rx, rf, rb) in enumerate(rows):
        ring = []

        for i in range(n):
            th = math.tau * i / n
            s, c = math.sin(th), math.cos(th)
            ry = rf if c > 0 else rb
            base = rim(th)
            z = lerp(base, 1.708, min(h / 0.076, 1.0)) + h
            lip = 0.012 * max(c, 0) ** 4 if k == 0 else 0.0
            ring.append(Vector((spow(s, 0.88) * rx, 0.008 - spow(c, 0.88) * (ry + lip), z)))

        verts_rings.append(ring)

    under = [Vector((v.x * 0.86, 0.008 + (v.y - 0.008) * 0.86, v.z + 0.012)) for v in verts_rings[0]]
    tube("helmet", [under] + verts_rings, [0] * (len(rows) + 1), "rigid:DEF-head", False, True, True, 34)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        box("rail" + side, (0.016, 0.1, 0.022), (sx * 0.13, -0.034, 1.722), "rigid:DEF-head", 0.005, pitch=math.radians(8))
        box("railrear" + side, (0.015, 0.058, 0.018), (sx * 0.122, 0.062, 1.718), "rigid:DEF-head", 0.004, yaw=sx * math.radians(14), pitch=math.radians(-20))
        outline = [(math.cos(math.tau * (i + 0.5) / 8) * 0.044, math.sin(math.tau * (i + 0.5) / 8) * 0.052) for i in range(8)]
        c = Vector((0, 0.014, 1.648))
        rings = [[c + Vector((sx * x, u * ku, w * ku)) for u, w in outline] for x, ku in ((0.092, 1.06), (0.112, 1.06), (0.114, 0.98), (0.142, 0.92), (0.154, 0.6))]
        tube("cup" + side, rings, [0] * len(rings), "rigid:DEF-head", True, True, True, 24)

    box("shroud", (0.048, 0.016, 0.032), (0, -0.142, 1.756), "rigid:DEF-head", 0.006, pitch=math.radians(-24))
    box("helmet_top", (0.062, 0.07, 0.01), (0, 0.032, 1.815), "rigid:DEF-head", 0.004, pitch=math.radians(-12))
    n = 12
    lens, top, bottom = [], [], []

    for j, (z, out) in enumerate(((1.652, 0.0), (1.680, 0.008), (1.708, 0.002))):
        ring = []

        for i in range(n + 1):
            a = math.radians(lerp(-80, 80, i / n))
            notch = 0.016 * max(0.0, 1 - abs(a) / 0.42) if j == 0 else 0.0
            droop = -0.008 * (abs(a) / 1.4) ** 3 * (1 - j)
            ring.append(Vector((math.sin(a) * (0.121 + out), 0.006 - math.cos(a) * (0.141 + out), z + notch + droop)))

        lens.append(ring)

    tube("visor", lens, [0] * 3, "rigid:DEF-head", False, False, False, 60)

    for name, row, dz, h in (("visor_gasket", 2, 0.0, 0.011), ("visor_rim", 0, -0.009, 0.01)):
        base = lens[row]
        inner = [Vector((p.x * 0.99, 0.006 + (p.y - 0.006) * 0.99, p.z + dz)) for p in base]
        front = [Vector((p.x * 1.03, 0.006 + (p.y - 0.006) * 1.03, p.z + dz + h * 0.3)) for p in base]
        front2 = [Vector((p.x * 1.03, 0.006 + (p.y - 0.006) * 1.03, p.z + dz + h * 0.8)) for p in base]
        back = [Vector((p.x * 0.97, 0.006 + (p.y - 0.006) * 0.97, p.z + dz + h)) for p in base]
        tube(name, [inner, front, front2, back], [0] * 4, "rigid:DEF-head", False, False, False, 40)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        box("visor_arm" + side, (0.012, 0.052, 0.034), (sx * 0.118, -0.036, 1.68), "rigid:DEF-head", 0.004, yaw=sx * math.radians(-12))


TINY = ("antenna", "bootlace", "buckle_bar", "slide_end", "drag", "gtab", "thenar", "knuckle", "visor_arm", "strapbuckle", "helmet_top", "railrear", "visor_rim", "hydro_pocket", "radio_body", "magp0_tab", "magp1_tab", "magp2_tab", "magp3_tab", "pmag_tab", "sidepouch_tab", "dump_tab", "ifak_tab", "sideL_tab", "sideR_tab", "legpouch_tab", "radio_tab", "boottongue", "gcuff", "lod2_mitt")


FAR = TINY + ("rail", "shroud", "hanger", "legbuckle", "kneestrap", "bootcollar", "admin", "sidepouch", "radio", "magp0_flap", "magp1_flap", "magp2_flap", "magp3_flap", "pmag", "dump_flap", "ifak_flap", "hydro_flap", "sideL_flap", "sideR_flap", "legpouch", "platform", "holster_hood", "grip", "elbow", "kneesoft", "shoulderpad", "sleevepatch", "visor_gasket", "buckle", "finger", "thumb", "palm", "body_low_collar", "cummer")


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    arm_ob, B = ok.start()
    leg = ok.legs(LEG, 16, LEG_BUMPS)
    t = ok.torso(TORSO)
    p = ok.pelvis(PELVIS)
    ok.collar(COLLAR)
    arm = ok.arms(ARM)
    vest()
    belt(tree_of(t, p))
    thighs(leg)
    knees(leg)
    elbows(arm)
    ok.boots()
    ok.head()
    helmet()
    ok.gloves(arm_ob)
    assemble(arm_ob, B, "swat", WORK, OUT, (LOD0, LOD1, LOD2), TINY, FAR, lift_parts=swat3_head.PARTS, lift=swat3_head.LIFT)


main()
