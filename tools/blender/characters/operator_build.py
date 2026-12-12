import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Matrix, Vector

import realkit as rk
import operator_head
import opkit as ok
from opkit import OCT, X, Y, Z, PARTS, assemble, band_ring, box, hanger, lerp, pad, pipe, pouch, reach, slab, spow, tree_of, tube

WORK, OUT = ok.paths("operator")
LOD0, LOD1, LOD2 = 15000, int(os.environ.get("LOD1", "4800")), int(os.environ.get("LOD2", "1500"))


LEG_BASE = (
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


LEG_K, LEG_O = 0.93, 0.95
LEG = tuple((r[0], r[1] * (1.0 if r[0] > 0.72 else LEG_K if r[0] > 0.56 else 0.88), r[2] * 0.95, r[3] * LEG_O, r[4] * LEG_O) + tuple(r[5:]) for r in LEG_BASE)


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
COLLAR = ((1.452, 0.108, 0.098, 0.100, 0.0), (1.482, 0.100, 0.090, 0.096, 0.010), (1.502, 0.096, 0.086, 0.094, 0.016))


ARM_BASE = (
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


ARM_K = 0.86
ARM = tuple((r[0],) + tuple(v * (ARM_K if r[0] < 0.62 else 1.0) for v in r[1:5]) + tuple(r[5:]) for r in ARM_BASE)


VEST = (
    (1.045, 0.168, 0.138, 0.136),
    (1.140, 0.176, 0.150, 0.144),
    (1.240, 0.192, 0.160, 0.150),
    (1.330, 0.200, 0.160, 0.150),
    (1.420, 0.178, 0.128, 0.136),
    (1.470, 0.150, 0.088, 0.116),
)


def vest_point(th, z, extra=0.0):
    return ok.vest_point(VEST, th, z, extra)


def vest_panel(name, zs, spans, nu, thick, extra=0.0, centre=0.0):
    return ok.vest_panel(VEST, name, zs, spans, nu, thick, extra, centre)


def vest():
    vest_panel("plate_front", (1.10, 1.17, 1.26, 1.34, 1.41, 1.456), (50, 54, 56, 50, 34, 24), 6, 0.036)
    vest_panel("plate_back", (1.10, 1.18, 1.28, 1.36, 1.43, 1.472), (52, 56, 58, 52, 40, 26), 6, 0.028, 0.0, 180)

    for side, c in (("L", 84), ("R", -84)):
        vest_panel("cummer" + side, (1.10, 1.17, 1.245), (38, 40, 36), 4, 0.016, -0.004, c)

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
        box("strapbuckle" + side, (0.062, 0.018, 0.052), (sx * 0.112, -0.126, 1.478), "body_gear", 0.005, pitch=math.radians(-32))
        box("strappad" + side, (0.07, 0.03, 0.026), (sx * 0.116, -0.104, 1.53), "body_gear", 0.008, pitch=math.radians(-50))
        ring = []

        for k in range(7):
            a = math.radians(lerp(-180, 0, k / 6))
            ring.append(((sx * 0.128 + math.cos(a) * 0.017, -0.15, 1.432 + math.sin(a) * 0.02), 0.0032))

        ring += [((sx * 0.128 + 0.017, -0.15, 1.44), 0.0032), ((sx * 0.128 - 0.017, -0.15, 1.44), 0.0032)]
        pipe("dring" + side, ring, "body_gear", 4, True, True, 60)
        box("dringtab" + side, (0.03, 0.012, 0.022), (sx * 0.128, -0.148, 1.448), "body_gear", 0.003)

    for k, x in enumerate((-0.084, 0.0, 0.084)):
        th = math.asin(max(min(x / 0.2, 1), -1)) * 1.12
        p, n = vest_point(th, 1.185, 0.026)
        yaw = math.atan2(n.x, -n.y) * 0.7
        pouch(f"magp{k}", (0.076, 0.048, 0.15), (x, p.y - 0.018, 1.172), yaw, "body_gear")

    for side, sx in (("L", 1.0), ("R", -1.0)):
        pouch("side" + side, (0.092, 0.052, 0.128), (sx * 0.2, -0.032, 1.172), sx * math.radians(84), "body_gear")

    for k, x in enumerate((-0.082, 0.0, 0.082)):
        th = math.pi + math.asin(max(min(x / 0.2, 1), -1)) * 1.1
        p, n = vest_point(th, 1.18, 0.028)
        pouch(f"bpouch{k}", (0.074, 0.03, 0.11), (x, p.y + 0.005, 1.175), math.pi, "body_gear")

    p, n = vest_point(0.0, 1.372, 0.026)
    box("idpanel", (0.092, 0.01, 0.04), (0.0, p.y - 0.004, 1.372), "body_gear", 0.004, pitch=math.radians(-6))
    p, n = vest_point(math.pi, 1.385, 0.028)
    box("backpatch", (0.11, 0.01, 0.07), (0.0, p.y + 0.003, 1.385), "body_gear", 0.004, pitch=math.radians(8))
    pouch("bradio", (0.044, 0.034, 0.088), (-0.118, p.y + 0.006, 1.29), math.pi + math.radians(-14), "body_gear", False, True)
    rings = [[Vector((-0.13 + r * math.cos(i * math.tau / 5), p.y + 0.01 + r * math.sin(i * math.tau / 5), 1.33 + k * 0.08)) for i in range(5)] for k, r in ((0, 0.006), (1, 0.003))]
    tube("bantenna", rings, [0, 0], "body_gear", False, True, True, 60)


def belt(tree):
    band_ring("belt", tree, Vector((0, 0.012, 0)), 24, 1.022, 1.078, 0.004, 0.016, "body_gear")

    def surface(angle, z):
        d = Vector((math.sin(angle), -math.cos(angle), 0))

        return Vector((0, 0.012, z)) + d * (reach(tree, Vector((0, 0.012, z)), d) + 0.022)

    front = surface(0, 1.05)
    box("buckle", (0.09, 0.022, 0.054), (0, front.y - 0.004, 1.05), "body_gear", 0.008)

    for sx in (-1, 1):
        box(f"buckle_bar{sx + 1}", (0.018, 0.026, 0.032), (sx * 0.022, front.y - 0.008, 1.05), "body_gear", 0.004)

    for name, angle, size, z in (("pmag", 38, (0.07, 0.04, 0.096), 1.03), ("sidepouch", -44, (0.062, 0.036, 0.086), 1.035), ("dump", 122, (0.08, 0.024, 0.09), 1.03), ("ifak", 236, (0.09, 0.024, 0.08), 1.03)):
        a = math.radians(angle)
        p = surface(a, 1.045)
        d = Vector((math.sin(a), -math.cos(a), 0))
        at = p + d * (size[1] * 0.36)
        pouch(name, size, (at.x, at.y, z), a, "body_gear")


def thighs(leg):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(leg[side])
        centre = Vector((sx * 0.099, -0.002, 0))

        for k, (z0, z1, tilt) in enumerate(((0.852, 0.89, 0.012), (0.77, 0.806, 0.008))):
            band_ring(f"legstrap{side}{k}", tree, centre, 14, z0, z1, 0.003, 0.01, "legs", tilt * sx)
            a = math.radians(sx * 20)
            d = Vector((math.sin(a), -math.cos(a), 0))
            zc = (z0 + z1) / 2 + tilt * sx * math.sin(a)
            r = reach(tree, Vector((centre.x, centre.y, zc)), d) + 0.018
            p = Vector((centre.x, centre.y, zc)) + d * r
            box(f"legbuckle{side}{k}", (0.062, 0.018, 0.046), p, "legs", 0.007, a)
            a = math.radians(sx * 158)
            d = Vector((math.sin(a), -math.cos(a), 0))
            zc = (z0 + z1) / 2 + tilt * sx * math.sin(a)
            r = reach(tree, Vector((centre.x, centre.y, zc)), d) + 0.018
            box(f"legbuckle{side}{k}b", (0.056, 0.016, 0.042), Vector((centre.x, centre.y, zc)) + d * r, "legs", 0.006, a)

        for k, (z0, z1) in enumerate(((0.632, 0.657), (0.51, 0.536))):
            band_ring(f"kneestrap{side}{k}", tree, Vector((sx * 0.098, 0.0, 0)), 14, z0, z1, 0.002, 0.008, "legs")

        out = lambda z: centre.x + sx * (reach(tree, Vector((centre.x, centre.y, z)), X * sx) or 0.1)

        if side == "R":
            box("platform", (0.026, 0.116, 0.18), (out(0.83) - 0.012, -0.002, 0.835), "rigid:DEF-thigh.R", 0.009)
            box("holster", (0.056, 0.078, 0.158), (out(0.83) - 0.036, -0.012, 0.818), "rigid:DEF-thigh.R", 0.018, pitch=math.radians(-5), taper=0.82)
            box("holster_hood", (0.062, 0.084, 0.036), (out(0.83) - 0.036, -0.019, 0.906), "rigid:DEF-thigh.R", 0.01, pitch=math.radians(-5))
            box("grip", (0.034, 0.044, 0.095), (out(0.83) - 0.036, 0.012, 0.958), "rigid:DEF-thigh.R", 0.011, pitch=math.radians(-26))
            box("slide_end", (0.032, 0.05, 0.03), (out(0.83) - 0.036, -0.032, 0.938), "rigid:DEF-thigh.R", 0.006, pitch=math.radians(-12))
            x = out(0.83)
            hanger("hangerR", [((-0.172, 0.0, 1.035), (1, 0, 0)), ((x - 0.022, 0.0, 0.97), (1, 0, 0)), ((x - 0.016, 0.0, 0.91), (1, 0, 0))], 0.048, 0.014, "legs")
        else:
            x = out(0.825)
            box("platformL", (0.022, 0.112, 0.15), (x + 0.008, -0.004, 0.828), "rigid:DEF-thigh.L", 0.009)
            pouch("legpouch", (0.096, 0.054, 0.122), (x + 0.037, -0.006, 0.822), math.radians(90), "rigid:DEF-thigh.L")
            hanger("hangerL", [((0.172, 0.0, 1.035), (1, 0, 0)), ((x + 0.016, 0.0, 0.97), (1, 0, 0)), ((x + 0.012, 0.0, 0.895), (1, 0, 0))], 0.048, 0.014, "legs")


def knees(leg):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(leg[side])
        centre = Vector((sx * 0.098, 0.0, KNEE_Z))
        soft = [(u * KNEE[0] * 1.12, w * KNEE[1] * 1.08) for u, w in OCT]
        cap = [(u * KNEE[0], w * KNEE[1]) for u, w in OCT]
        pad("kneesoft" + side, tree, centre, -Y, Z, soft, ((-0.016, 1.0, 1.0), (0.014, 1.0, 1.0), (0.022, 0.86, 0.88)), f"mix:DEF-thigh.{side}=0.4,DEF-shin.{side}=0.6", 0.9)
        pad("kneecap" + side, tree, centre + Z * 0.004, -Y, Z, cap, ((0.008, 0.98, 0.98), (0.018, 1.0, 1.0), (0.024, 0.92, 0.92), (0.03, 0.86, 0.86), (0.036, 0.6, 0.64)), f"mix:DEF-thigh.{side}=0.4,DEF-shin.{side}=0.6", 0.7)


def elbows(arm):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(arm[side])
        centre = Vector((sx * 0.487, 0.064, 1.437))
        shape = [(w * 0.72, u * 0.78) for u, w in OCT]
        pad("elbow" + side, tree, centre, Y, Z, shape, ((-0.012, 1.0, 1.0), (0.012, 0.96, 0.96), (0.026, 0.6, 0.66)), f"rigid:DEF-forearm.{side}", 0.7)
        grid, normals = [], []

        for x in (0.15, 0.19, 0.24, 0.285):
            row, rn = [], []

            for k in range(6):
                a = math.radians(lerp(-78, 78, k / 5))
                d = Vector((0, -math.sin(a), math.cos(a)))
                origin = Vector((sx * x, 0.064, 1.441))
                r = max((reach(tree, origin + X * sx * dx, d, 0.2) or 0.07) for dx in (-0.016, 0.0, 0.016))
                row.append(origin + d * (r + 0.002))
                rn.append(d)

            grid.append(row)
            normals.append(rn)

        slab("shoulderpad" + side, grid, normals, SHOULDER_THICK, "body_gear", 40, 0.014)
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
KNEE = (1.16, 1.12)
KNEE_Z = 0.589
UV_BOOST = (("head", 2.6), ("helmet", 2.4), ("visor", 2.6), ("cup", 2.0), ("shroud", 2.4), ("rail", 1.6), ("plate", 1.7), ("magp", 1.9), ("bpouch", 1.7), ("idpanel", 2.4), ("backpatch", 2.4), ("sleevepatch", 2.6), ("shoulderpad", 1.6), ("strap", 1.6), ("kneecap", 2.0), ("boot", 1.6), ("shaft", 1.4), ("palm", 2.0), ("finger", 2.0), ("thumb", 2.0), ("knuckle", 2.0), ("holster", 1.6), ("buckle", 1.8), ("sole", 0.6))
SHOULDER_THICK = 0.016


HEAD_TOP = 1.822
HEAD_H = 0.271
SKULL = ((1.705, 0.094, -0.116, 0.108), (1.668, 0.095, -0.128, 0.102), (1.640, 0.092, -0.140, 0.080), (1.614, 0.084, -0.148, 0.048), (1.594, 0.075, -0.150, 0.016), (1.578, 0.062, -0.147, -0.016), (1.567, 0.044, -0.138, -0.044))
JAW = ((1.632, 0.090, 0.152, 0.0), (1.612, 0.086, 0.160, 0.003), (1.593, 0.077, 0.161, 0.004), (1.578, 0.064, 0.157, 0.003), (1.568, 0.046, 0.148, 0.0))
SHELL = ((0.000, 0.110, 0.132, 0.120), (0.012, 0.110, 0.131, 0.119), (0.042, 0.108, 0.126, 0.116), (0.074, 0.098, 0.114, 0.106), (0.098, 0.082, 0.094, 0.088), (0.112, 0.060, 0.068, 0.064), (0.121, 0.028, 0.032, 0.030))
CUP_C = (0.02, 1.664)
CUP_X = ((0.086, 1.0), (0.096, 1.04), (0.1, 1.0), (0.12, 0.97), (0.127, 0.78))
GOGGLE = (1.640, 1.700, 0.150, 40)


def boxy(rx, ry, n, power, off=0.5):
    out = []

    for i in range(n):
        th = math.tau * (i + off) / n
        s, c = math.sin(th), math.cos(th)
        out.append((spow(s, 2 / power) * rx, spow(c, 2 / power) * ry))

    return out


def skull():
    rings = []

    for z, rx, front, back in SKULL:
        cy, ry = (front + back) / 2, (back - front) / 2
        rings.append([Vector((x, cy - y, z)) for x, y in boxy(rx, ry, 14, 3.2)])

    tube("head", rings, [0] * len(rings), "rigid:DEF-head", True, True, True, 20)


def jaw(n=13, spread=84):
    rings = []

    for z, rx, ry, nose in JAW:
        ring = []

        for i in range(n):
            a = math.radians(lerp(-spread, spread, i / (n - 1)))
            k = max(0.0, 1 - abs(a) / 0.55)
            ring.append(Vector((spow(math.sin(a), 0.7) * rx, 0.006 - spow(math.cos(a), 0.6) * ry - nose * k, z)))

        rings.append(ring)

    tube("headmask", rings, [0] * len(rings), "rigid:DEF-head", False, False, False, 28)


def helmet():
    n = 20
    rings = []

    def rim(th):
        c, s = math.cos(th), math.sin(th)

        return 1.700 - 0.003 * max(c, 0) + 0.008 * abs(s) ** 4 * max(c + 0.4, 0) - 0.018 * max(-c, 0) ** 0.8

    for k, (h, rx, rf, rb) in enumerate(SHELL):
        ring = []

        for i in range(n):
            th = math.tau * (i + 0.5) / n
            s, c = math.sin(th), math.cos(th)
            ry = rf if c > 0 else rb
            z = lerp(rim(th), 1.704, min(h / 0.072, 1.0)) + h
            lip = 0.01 * max(c, 0) ** 4 if k == 0 else 0.0
            ring.append(Vector((spow(s, 0.86) * rx, 0.008 - spow(c, 0.86) * (ry + lip), z)))

        rings.append(ring)

    under = [Vector((v.x * 0.88, 0.008 + (v.y - 0.008) * 0.88, v.z + 0.012)) for v in rings[0]]
    tube("helmet", [under] + rings, [0] * (len(SHELL) + 1), "rigid:DEF-head", False, True, True, 14)
    front = [i for i in range(n) if math.cos(math.tau * (i + 0.5) / n) > 0.2]
    front.sort(key=lambda i: math.sin(math.tau * (i + 0.5) / n))
    ridge = [[Vector((rings[0][i].x * f, 0.008 + (rings[0][i].y - 0.008) * f, rings[0][i].z + dz)) for i in front] for f, dz in ((1.0, 0.0), (1.04, 0.003), (1.04, 0.011), (1.0, 0.014))]
    tube("helmet_brim", ridge, [0] * 4, "rigid:DEF-head", False, False, False, 30)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        rows = []

        for k in range(7):
            a = math.radians(lerp(-58, 66, k / 6))
            rx, ry = 0.111, (0.131 if a < 0 else 0.12)
            z = 1.712 + 0.006 * math.cos(a)
            c = Vector((sx * abs(math.cos(a)) ** 0.86 * rx, 0.008 + math.copysign(abs(math.sin(a)) ** 0.86, math.sin(a)) * ry, z))
            n = Vector((c.x, (c.y - 0.008) * (rx / ry) ** 2, 0)).normalized()
            rows.append([c + n * dn + Z * dz for dn, dz in ((-0.002, -0.011), (0.012, -0.009), (0.012, 0.009), (-0.002, 0.011))])

        tube("rail" + side, rows, [0] * len(rows), "rigid:DEF-head", True, True, True, 40)

        box("railclip" + side, (0.016, 0.022, 0.03), (sx * 0.12, -0.06, 1.71), "rigid:DEF-head", 0.004)
        outline = [(math.cos(math.tau * (i + 0.5) / 10) * 0.044, math.sin(math.tau * (i + 0.5) / 10) * 0.048) for i in range(10)]
        c = Vector((0, CUP_C[0], CUP_C[1]))
        cup = [[c + Vector((sx * x, u * ku, w * ku)) for u, w in outline] for x, ku in CUP_X]
        tube("cup" + side, cup, [0] * len(cup), "rigid:DEF-head", True, True, True, 24)
        box("cuparm" + side, (0.014, 0.028, 0.06), (sx * 0.116, 0.022, 1.712), "rigid:DEF-head", 0.004)
        box("cupclip" + side, (0.006, 0.03, 0.046), (sx * 0.129, CUP_C[0], CUP_C[1]), "rigid:DEF-head", 0.003)

    box("shroud", (0.066, 0.022, 0.066), (0, -0.14, 1.742), "rigid:DEF-head", 0.005, pitch=math.radians(-24))
    box("shroud_window", (0.036, 0.012, 0.036), (0, -0.152, 1.742), "rigid:DEF-head", 0.003, pitch=math.radians(-24))
    back = []

    for k in range(11):
        a = math.radians(lerp(96, 264, k / 10))
        rx, ry = 0.114, 0.124
        c = Vector((math.sin(a) * rx, 0.008 - math.cos(a) * ry, 1.672))
        n = Vector((c.x / rx ** 2, (c.y - 0.008) / ry ** 2, 0)).normalized()
        back.append([c + n * dn + Z * dz for dn, dz in ((0.0, -0.014), (0.006, -0.012), (0.006, 0.012), (0.0, 0.014))])

    tube("helmet_strap", back, [0] * len(back), "rigid:DEF-head", False, False, True, 40)
    box("helmet_buckle", (0.036, 0.012, 0.036), (0, 0.008 + 0.124 + 0.008, 1.672), "rigid:DEF-head", 0.004)

    for sx in (-1, 1):
        box(f"shroudarm{sx + 1}", (0.03, 0.01, 0.01), (sx * 0.04, -0.128, 1.722), "rigid:DEF-head", 0.003, yaw=sx * math.radians(-24), roll=sx * math.radians(-28))

    box("helmet_top", (0.05, 0.05, 0.008), (0, 0.04, 1.818), "rigid:DEF-head", 0.003, pitch=math.radians(-14))
    z0, z1, radius, sweep = GOGGLE
    n = 12
    lens = []

    for j, (z, out) in enumerate(((z0, 0.0), ((z0 + z1) / 2, 0.012), (z1, 0.002))):
        ring = []

        for i in range(n + 1):
            a = math.radians(lerp(-sweep, sweep, i / n))
            notch = 0.02 * max(0.0, 1 - abs(a) / 0.36) if j == 0 else 0.0
            ring.append(Vector((math.sin(a) * (radius * 0.68 + out), 0.006 - math.cos(a) * (radius + out), z + notch)))

        lens.append(ring)

    tube("visor", lens, [0] * 3, "rigid:DEF-head", False, False, False, 60)

    for name, row, dz, h in (("visor_gasket", 2, -0.004, 0.016), ("visor_rim", 0, -0.012, 0.016)):
        ring = lens[row]
        layers = [[Vector((p.x * f, 0.006 + (p.y - 0.006) * f, p.z + dz + h * k)) for p in ring] for f, k in ((0.97, 0.0), (1.11, 0.2), (1.11, 0.85), (0.96, 1.0))]
        tube(name, layers, [0] * 4, "rigid:DEF-head", False, False, False, 40)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        a = math.radians(sweep)
        p = Vector((sx * math.sin(a) * radius * 0.68, 0.006 - math.cos(a) * radius, (z0 + z1) / 2))
        q = Vector((sx * 0.1, 0.0, (z0 + z1) / 2 + 0.004))
        rings = [[c + Vector((0, 0, dz)) + Vector((sx * dx, 0, 0)) for dz, dx in ((-0.011, 0.0), (0.011, 0.0), (0.011, 0.006), (-0.011, 0.006))] for c in (p, (p + q) / 2 + Vector((sx * 0.006, 0, 0)), q)]
        tube("visor_strap" + side, rings, [0] * 3, "rigid:DEF-head", False, False, True, 40)
        box("visor_frame" + side, (0.016, 0.024, z1 - z0 + 0.026), p + Vector((sx * 0.004, -0.004, -0.003)), "rigid:DEF-head", 0.005, yaw=sx * a)


def glove_armor():
    for side, sx in (("L", 1.0), ("R", -1.0)):
        palm = next(o for o in PARTS if o.name == "palm" + side)
        pts = [v.co for v in palm.data.vertices]
        hand = [p for p in pts if 0.735 < abs(p.x) < 0.8]
        top = max(p.z for p in hand)
        y0, y1 = min(p.y for p in hand), max(p.y for p in hand)
        tip = max(abs(p.x) for p in pts)
        print("HAND", side, round(top, 3), round(y0, 3), round(y1, 3), round(tip, 3))
        yc = (y0 + y1) / 2
        box("gplate" + side, (0.046, (y1 - y0) * 0.78, 0.01), (sx * 0.762, yc, top + 0.002), f"rigid:DEF-hand.{side}", 0.004)

        for k in range(4):
            y = lerp(y0 + 0.012, y1 - 0.012, k / 3)
            box(f"gknuck{side}{k}", (0.018, (y1 - y0) * 0.2, 0.012), (sx * (tip - 0.028), y, top - 0.002), f"rigid:DEF-hand.{side}", 0.003)

        box("cufftab" + side, (0.034, 0.03, 0.008), (sx * 0.668, 0.067, 1.441 + 0.064), f"rigid:DEF-forearm.{side}", 0.003)


def boot_gear():
    for side, sx in (("L", 1.0), ("R", -1.0)):
        box("boottab" + side, (0.026, 0.012, 0.056), (sx * 0.1, 0.03 + 0.078 + 0.005, 0.282), f"boot:{side}", 0.003)


def uniform_gear(leg):
    box("zip", (0.012, 0.008, 0.02), (0, -0.112, 1.47), "rigid:DEF-spine.003", 0.003)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(leg[side])
        z = 0.41
        r = reach(tree, Vector((sx * 0.098, 0.0, z)), X * sx) or 0.07
        x = sx * (0.098 + r + 0.009)
        box("body_low_pocket" + side, (0.016, 0.1, 0.13), (x - sx * 0.003, 0.004, z), f"rigid:DEF-shin.{side}", 0.006)
        box("body_low_pocketflap" + side, (0.02, 0.106, 0.04), (x, 0.004, z + 0.052), f"rigid:DEF-shin.{side}", 0.005)


TINY = ("dring", "gknuck", "zip", "cufftab", "helmet_buckle", "antenna", "bootlace", "buckle_bar", "slide_end", "drag", "gtab", "thenar", "knuckle", "visor_strap", "cupclip", "railclip", "shroudarm", "shroud_window", "helmet_top", "railrear", "hydro_pocket", "radio_body", "magp0_tab", "magp1_tab", "magp2_tab", "pmag_tab", "sidepouch_tab", "dump_tab", "ifak_tab", "sideL_tab", "sideR_tab", "legpouch_tab", "radio_tab", "bpouch0_tab", "bpouch1_tab", "bpouch2_tab", "backpatch", "bantenna", "bradio_tab", "boottongue", "gcuff", "lod2_mitt")


FAR = TINY + ("helmet_strap", "gplate", "boottab", "body_low_pocketflap", "rail", "shroud", "hanger", "legbuckle", "kneestrap", "bootcollar", "admin", "sidepouch", "radio", "magp0_flap", "magp1_flap", "magp2_flap", "pmag", "dump_flap", "ifak_flap", "bpouch0_flap", "bpouch1_flap", "bpouch2_flap", "idpanel", "strappad", "visor_frame", "bradio", "sideL_flap", "sideR_flap", "legpouch", "platform", "holster_hood", "grip", "elbow", "kneesoft", "shoulderpad", "sleevepatch", "visor_gasket", "buckle", "finger", "thumb", "palm", "body_low_collar", "cummer")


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
    skull()
    jaw()
    helmet()
    ok.gloves(arm_ob)
    glove_armor()
    boot_gear()
    uniform_gear(leg)
    assemble(arm_ob, B, "operator", WORK, OUT, (LOD0, LOD1, LOD2), TINY, FAR, lift_parts=operator_head.PARTS, lift=operator_head.LIFT, uv_boost=UV_BOOST, margin=0.006)


main()
