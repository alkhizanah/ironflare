import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

import opgear as og
import opkit as ok
import rwm_shapes as w
import vsv_shapes as s
from vsv_shapes import X, Y, Z

HEAD = "rigid:DEF-head"
CHEST = "rigid:DEF-spine.003"
FORE_L = "rigid:DEF-forearm.L"
FORE_R = "rigid:DEF-forearm.R"

TORSO = (
    (0.975, 0.172, 0.128, 0.132, 0.0),
    (1.030, 0.170, 0.132, 0.134, 0.5),
    (1.090, 0.174, 0.134, 0.134, 0.0),
    (1.150, 0.178, 0.136, 0.138, 0.0),
    (1.230, 0.198, 0.150, 0.148, 0.0),
    (1.310, 0.218, 0.156, 0.154, 0.0),
    (1.385, 0.226, 0.144, 0.148, 0.0),
    (1.440, 0.200, 0.114, 0.126, 0.0),
    (1.478, 0.128, 0.086, 0.096, 0.0),
    (1.492, 0.072, 0.066, 0.072, 0.0),
)

PELVIS = ((1.015, 0.168, 0.124, 0.130), (0.972, 0.178, 0.126, 0.136), (0.925, 0.186, 0.116, 0.140), (0.878, 0.146, 0.100, 0.122), (0.840, 0.084, 0.068, 0.088), (0.815, 0.032, 0.040, 0.048))

VEST = (
    (1.060, 0.188, 0.150, 0.156),
    (1.150, 0.192, 0.158, 0.164),
    (1.240, 0.214, 0.172, 0.170),
    (1.330, 0.232, 0.176, 0.174),
    (1.400, 0.222, 0.160, 0.164),
    (1.455, 0.178, 0.124, 0.140),
)


def body():
    width = s.curve(((0.26, 1.04), (0.31, 1.2), (0.36, 1.26), (0.46, 1.04), (0.56, 1.08), (0.7, 1.14), (0.85, 1.12), (0.96, 1.04)))
    leg = ok.legs(s.reshape(s.LEG, lambda z, n: 1 + (width(z) - 1) * (0.1 if n == 4 else 1.0), 0.12), 14)
    t = ok.torso(TORSO)
    p = ok.pelvis(PELVIS)
    ok.collar(((1.452, 0.116, 0.102, 0.108, 0.0), (1.500, 0.092, 0.088, 0.098, 0.012), (1.532, 0.084, 0.082, 0.092, 0.02)))
    thick = s.curve(((0.12, 1.06), (0.2, 1.24), (0.45, 1.15), (0.62, 1.14), (0.68, 1.1), (0.72, 1.06)))
    arm = ok.arms(s.reshape(s.ARM, lambda x, n: thick(x), 0.3), 13)

    return leg, t, p, arm


def vest():
    parts = [
        ok.vest_panel(VEST, "vest_front", (1.064, 1.15, 1.25, 1.33, 1.392, 1.435), (50, 54, 56, 50, 38, 28), 6, 0.022, 0.0, 0, "trunk"),
        ok.vest_panel(VEST, "vest_back", (1.064, 1.17, 1.28, 1.36, 1.42, 1.456), (52, 56, 58, 52, 42, 30), 6, 0.024, 0.0, 180, "trunk"),
    ]

    for side, c in (("L", 84), ("R", -84)):
        parts.append(ok.vest_panel(VEST, "cummer" + side, (1.068, 1.155, 1.235), (34, 36, 32), 4, 0.016, -0.004, c, "trunk"))

    return parts


def front_gear(tree):
    for k, x in enumerate((-0.111, -0.037, 0.037, 0.111)):
        th = math.asin(x / 0.23) * 1.12
        p, n = ok.vest_point(VEST, th, 1.318, 0.03)
        yaw = math.atan2(n.x, -n.y) * 0.65
        at = Vector((x, p.y - 0.006, 1.314))
        w.prism(f"magtall{k}", w.rect(0.064, 0.13, 0.012), at, yaw, ((-0.016, 1.0), (0.022, 1.0), (0.032, 0.86)), "trunk", math.radians(-9))
        w.prism(f"magcap{k}", w.rect(0.07, 0.034, 0.008), at + Vector((math.sin(yaw) * 0.03, -math.cos(yaw) * 0.03, 0.05)), yaw, ((-0.008, 1.0), (0.008, 1.0), (0.012, 0.86)), "trunk", math.radians(-9))
        p, n = ok.vest_point(VEST, th, 1.158, 0.03)
        at = Vector((x, p.y - 0.012, 1.152))
        w.prism(f"magpouch{k}", w.rect(0.068, 0.118, 0.014), at, yaw, ((-0.016, 1.0), (0.026, 1.0), (0.038, 0.82)), "trunk")
        w.prism(f"magflap{k}", w.shield(0.072, 0.066, 0.022), at + Vector((0, -0.036, 0.034)), yaw, ((-0.006, 1.0), (0.012, 0.9)), "trunk")
        ok.box(f"magtab{k}", (0.022, 0.012, 0.03), at + Vector((math.sin(yaw) * 0.052, -math.cos(yaw) * 0.052, 0.012)), "trunk", 0.0, yaw=yaw)

    p, n = ok.vest_point(VEST, 0.0, 1.402, 0.03)
    w.prism("chestbar", w.rect(0.17, 0.028, 0.008), (0.0, p.y - 0.002, 1.404), 0.0, ((-0.008, 1.0), (0.012, 1.0), (0.018, 0.9)), "trunk", math.radians(-22))
    q = ok.surface(tree, (0, 0.012), math.radians(48), 1.132, 0.028)[0]
    w.prism("device", w.rect(0.054, 0.07, 0.012), q, math.radians(42), ((-0.014, 1.0), (0.014, 1.0), (0.022, 0.82)), "trunk")

    for side, sx in s.SIDES:
        path = [(0.102, -0.178, 1.352), (0.116, -0.158, 1.432), (0.132, -0.104, 1.512), (0.142, -0.030, 1.552), (0.140, 0.052, 1.550), (0.128, 0.128, 1.505), (0.108, 0.180, 1.40)]
        ok.flat("shstrap" + side, [((sx * x, y, z), 0.07) for x, y, z in path], "trunk", 0.026)
        ok.box("shclip" + side, (0.058, 0.018, 0.038), (sx * 0.116, -0.188, 1.41), "trunk", 0.005, yaw=sx * 0.2, pitch=math.radians(-34))


def hoses(tree):
    loop = [(-0.058, 0.118, 1.528), (-0.134, 0.032, 1.546), (-0.136, -0.078, 1.522), (-0.104, -0.15, 1.468), (-0.052, -0.192, 1.428), (0.0, -0.204, 1.414), (0.052, -0.192, 1.428), (0.104, -0.15, 1.468), (0.136, -0.078, 1.522), (0.134, 0.032, 1.546), (0.058, 0.118, 1.528)]
    w.hose("bighose", loop, 0.0345, 0.025, CHEST, 34, 6)

    for side, sx in s.SIDES:
        w.hose("feedhose" + side, [(sx * 0.098, -0.13, 1.558), (sx * 0.132, -0.134, 1.542), (sx * 0.142, -0.13, 1.52), (sx * 0.134, -0.126, 1.498)], 0.016, 0.012, CHEST, 6, 5)
        w.cable("hosecap" + side, [(sx * 0.142, -0.116, 1.5), (sx * 0.12, -0.152, 1.478)], 0.032, CHEST, 1, 6, 30)


def belt(tree):
    ok.band_ring("belt", tree, Vector((0, 0.012, 0)), 22, 0.968, 1.032, 0.008, 0.02, "trunk")
    front = ok.surface(tree, (0, 0.012), 0.0, 1.0, 0.036)[0]
    w.buckle("beltbuckle", (0.0, front.y - 0.006, 1.0), 0.0, 0.112, 0.062, "trunk")

    for side, sx in s.SIDES:
        p = ok.surface(tree, (0, 0.012), sx * math.radians(18), 1.0, 0.036)[0]
        ok.box("beltloop" + side, (0.018, 0.024, 0.074), p, "trunk", 0.001, yaw=sx * math.radians(14))

    low = ok.surface(tree, (0, 0.012), 0.0, 0.915, 0.024)[0]
    shape = ((-0.044, -0.066), (0.044, -0.066), (0.084, 0.03), (0.082, 0.056), (-0.082, 0.056), (-0.084, 0.03))
    w.prism("groin", shape, (0.0, low.y - 0.004, 0.91), 0.0, ((-0.02, 1.0), (0.01, 1.0), (0.02, 0.84)), "trunk", math.radians(-9))

    for name, angle, size, z in (("beltpA", 66, (0.074, 0.048, 0.088), 0.995), ("beltpB", -62, (0.064, 0.044, 0.08), 0.995), ("beltpC", 146, (0.1, 0.06, 0.108), 0.982)):
        p = ok.surface(tree, (0, 0.012), math.radians(angle), z, 0.036)[0]
        ok.pouch(name, size, p, math.radians(angle), "trunk", True, False)


def thighs(leg, trunk):
    for side, sx in s.SIDES:
        tree = ok.tree_of(leg[side])
        centre = Vector((sx * 0.099, -0.002, 0))
        thigh = f"rigid:DEF-thigh.{side}"

        for k, (z0, z1, tilt) in enumerate(((0.742, 0.792, 0.016), (0.652, 0.694, 0.01))):
            ok.band_ring(f"tstrap{side}{k}", tree, centre, 12, z0, z1, 0.005, 0.018, thigh, tilt * sx)

        a = math.radians(sx * 8)
        d = Vector((math.sin(a), -math.cos(a), 0))
        zc = 0.77
        r = ok.reach(tree, Vector((centre.x, centre.y, zc)), d) + 0.028
        p = Vector((centre.x, centre.y, zc)) + d * r
        w.buckle(f"tclip{side}", p, a, 0.072, 0.054, thigh)

        for k, (angle, z) in enumerate(((52, 0.768), (6, 0.674))):
            q = w.around(tree, (centre.x, centre.y), [(sx * angle, z, 0.026)])[0]
            ok.box(f"tkeeper{side}{k}", (0.034, 0.016, 0.058), q, thigh, 0.0, yaw=sx * math.radians(angle))
        out = centre.x + sx * (ok.reach(tree, Vector((centre.x, centre.y, 0.745)), X * sx) or 0.11)

        if side == "R":
            ok.box("holster_plate", (0.032, 0.11, 0.22), (out - 0.012, -0.004, 0.755), thigh, 0.01)
            ok.box("holster_body", (0.06, 0.082, 0.19), (out - 0.044, -0.01, 0.742), thigh, 0.018, pitch=math.radians(-4), taper=0.86)
            ok.box("holster_hood", (0.064, 0.09, 0.044), (out - 0.044, -0.016, 0.846), thigh, 0.012)
            ok.box("legorange", (0.012, 0.036, 0.13), (out - 0.078, -0.022, 0.75), thigh, 0.004, pitch=math.radians(-4))
        else:
            ok.pouch("legbox", (0.108, 0.07, 0.16), Vector((out + 0.03, -0.004, 0.75)), math.radians(90), thigh, True, False)
            ok.box("legbox_side", (0.032, 0.052, 0.112), (out + 0.028, -0.082, 0.735), thigh, 0.012)
            ok.box("legbox_cap", (0.036, 0.056, 0.026), (out + 0.028, -0.082, 0.796), thigh, 0.008)

        x = centre.x + sx * (ok.reach(tree, Vector((centre.x, centre.y, 0.885)), X * sx) or 0.11)
        ok.hanger("hanger" + side, [((sx * 0.182, 0.0, 0.985), (1, 0, 0)), ((x + sx * 0.022, 0.0, 0.9), (1, 0, 0)), ((out + sx * 0.012, 0.0, 0.835), (1, 0, 0))], 0.052, 0.016, "legs")


def lower_legs(leg):
    w.knees(leg, "kneebase", (1.22, 1.24), ((-0.016, 1.0, 1.0), (0.012, 1.0, 1.0), (0.022, 0.84, 0.86)), 0.508)
    w.knees(leg, "kneecap", (1.04, 1.06), ((0.014, 1.0, 1.0), (0.038, 0.96, 0.96), (0.062, 0.62, 0.66)), 0.512)

    for side, sx in s.SIDES:
        tree = ok.tree_of(leg[side])
        centre = (sx * 0.099, 0.012)
        route = [(sx * 74, 0.506, 0.014), (sx * 62, 0.444, 0.02), (sx * 28, 0.414, 0.024), (sx * 0, 0.406, 0.026), (sx * -28, 0.416, 0.022), (sx * -62, 0.45, 0.016), (sx * -74, 0.506, 0.012)]
        w.hose("shinhose" + side, w.around(tree, centre, route), 0.0185, 0.0135, f"rigid:DEF-shin.{side}", 13, 5)

        for k, angle in enumerate((78, -78)):
            p = w.around(tree, centre, [(sx * angle, 0.512, 0.016)])[0]
            ok.box(f"kneeport{side}{k}", (0.036, 0.036, 0.036), p, f"rigid:DEF-shin.{side}", 0.0, yaw=sx * math.radians(angle))


def shoulders(arm):
    w.shoulders(arm, "pauldron", (0.158, 0.2, 0.26, 0.298), -72, 82, 0.004, 0.026)
    w.shoulders(arm, "pauldron_lip", (0.268, 0.3, 0.322), -58, 66, 0.022, 0.014, n=5)
    w.shoulders(arm, "armplate", (0.332, 0.37, 0.41), -42, 50, 0.001, 0.016, n=4)
    tree = ok.tree_of(arm["L"])
    og.arm_patch("shorange", tree, 1.0, (0.184, 0.21, 0.244, 0.262), (-6, 12, 32, 48), "body_gear", gap=0.034, thick=0.009, inset=0.014)


def arms_gear(arm):
    left, right = ok.tree_of(arm["L"]), ok.tree_of(arm["R"])
    og.ring_arm("bandR", right, -1.0, 0.504, 0.556, 12, FORE_R, 0.004, 0.012)
    og.ring_arm("bandR_low", right, -1.0, 0.566, 0.588, 10, FORE_R, 0.002, 0.009)
    og.arm_patch("guardL", left, 1.0, (0.486, 0.53, 0.58, 0.636), (-46, -14, 22, 56), FORE_L, gap=0.006, thick=0.022, inset=0.01)
    og.arm_patch("armmark", left, 1.0, (0.53, 0.556, 0.584), (-22, 0, 22), FORE_L, gap=0.03, thick=0.007, inset=0.004)
    og.arm_patch("guardR", right, -1.0, (0.602, 0.636, 0.668), (-40, -10, 24, 50), FORE_R, gap=0.004, thick=0.016, inset=0.008)

    for side, sx in s.SIDES:
        tree = left if sx > 0 else right
        og.ring_arm("wrist" + side, tree, sx, 0.642, 0.676, 10, f"rigid:DEF-forearm.{side}", 0.003, 0.011)
        shape = [(u_ * 0.74, v * 0.8) for v, u_ in ok.OCT]
        ok.pad("elbow" + side, tree, Vector((sx * 0.462, 0.064, 1.437)), Y, Z, shape, ((-0.012, 1.0, 1.0), (0.016, 0.96, 0.96), (0.032, 0.6, 0.66)), f"rigid:DEF-forearm.{side}", 0.7)


def backpack():
    w.prism("pack", w.rect(0.246, 0.30, 0.05), (0.0, 0.205, 1.262), math.pi, ((-0.012, 1.0), (0.052, 1.0), (0.072, 0.84)), CHEST)
    w.prism("pack_low", w.rect(0.17, 0.092, 0.024), (0.0, 0.282, 1.162), math.pi, ((-0.006, 1.0), (0.02, 1.0), (0.032, 0.8)), CHEST)

    for side, sx in s.SIDES:
        x = sx * 0.062
        base = Vector((x, 0.294, 1.215))
        s.lathe("tank" + side, base, Z, ((0.0, 0.014), (0.012, 0.034), (0.17, 0.034), (0.19, 0.022), (0.202, 0.012)), 8, CHEST, True, True, sharp=40)
        w.hose("tankhose" + side, [(x, 0.292, 1.412), (x * 1.2, 0.262, 1.488), (x, 0.19, 1.535), (x * 0.9, 0.13, 1.528)], 0.019, 0.0145, CHEST, 7, 5)


def boots():
    rows = tuple((y * (1.06 if y < 0 else 1.02), hw * 1.17, top * 1.05) for y, hw, top in ok.BOOT)
    ok.boots(
        rows,
        sole_rows=((0.0, 0.96), (0.016, 1.045), (0.034, 1.045), (0.04, 0.965), (0.056, 0.995)),
        shaft=((0.13, 0.071, 0.088, 0.036), (0.19, 0.071, 0.079, 0.034), (0.238, 0.077, 0.085, 0.032), (0.296, 0.083, 0.093, 0.030)),
        cuff=((0.272, 0.086, 0.096), (0.281, 0.094, 0.104), (0.306, 0.092, 0.102), (0.313, 0.078, 0.088)),
        tread=0.01,
        x=0.104,
    )

    for side, sx in s.SIDES:
        x = sx * 0.104
        bone = f"boot:{side}"
        ok.band_ring("bstrapA" + side, ok.tree_of(*[o for o in ok.PARTS if o.name == "shaft" + side]), Vector((x, 0.032, 0)), 12, 0.19, 0.222, 0.004, 0.012, bone)
        ok.band_ring("bstrapB" + side, ok.tree_of(*[o for o in ok.PARTS if o.name in ("shaft" + side, "boottongue" + side)]), Vector((x, 0.026, 0)), 12, 0.136, 0.164, 0.006, 0.012, bone)
        w.buckle("bclip" + side, (x + sx * 0.088, 0.01, 0.206), sx * math.radians(80), 0.044, 0.036, bone)


def snout():
    rows = ((1.668, 0.056, 0.030, -0.116), (1.632, 0.060, 0.044, -0.132))
    axis = Vector((0.0, -1.0, -0.30)).normalized()
    base = Vector((0.0, -0.092, 1.612))
    rings = []

    for h, rx, rz in ((0.0, 0.066, 0.058), (0.036, 0.055, 0.05), (0.074, 0.035, 0.036), (0.082, 0.026, 0.027)):
        up = Vector((0.0, -axis.z, axis.y)).normalized()

        if up.z < 0:
            up = -up

        c = base + axis * h
        rings.append([c + X * (math.cos(math.tau * (i + 0.5) / 8) * rx) + up * (math.sin(math.tau * (i + 0.5) / 8) * rz) for i in range(8)])

    w.loose(ok.tube("snout", rings, [0] * len(rings), HEAD, False, True, True, 34))

    for k, roll in enumerate((38, -38)):
        ok.box(f"brace{k}", (0.074, 0.01, 0.01), (0.0, -0.176 - 0.0015 * k, 1.592), HEAD, 0.001, pitch=math.radians(-17), roll=math.radians(roll))

    s.lathe("valve", (0.0, -0.13, 1.575), (0.0, -0.86, -0.5), ((0.0, 0.028), (0.026, 0.027), (0.033, 0.019), (0.036, 0.01)), 8, HEAD, False, True, sharp=34)

    for side, sx in s.SIDES:
        origin = Vector((sx * 0.05, -0.108, 1.572))
        axis = (sx * 0.72, -0.62, -0.31)
        s.lathe("canister" + side, origin, axis, ((0.0, 0.028), (0.014, 0.041), (0.044, 0.041), (0.047, 0.037)), 10, HEAD, False, False, sharp=34)
        s.lathe("canring" + side, origin, axis, ((0.045, 0.036), (0.047, 0.047), (0.062, 0.047), (0.064, 0.036)), 10, HEAD, False, False, sharp=34)
        s.lathe("canface" + side, origin, axis, ((0.062, 0.04), (0.083, 0.043), (0.09, 0.038), (0.087, 0.026), (0.09, 0.013)), 10, HEAD, False, True, sharp=34)


def helmet():
    n = 18
    rows = ((0.000, 0.124, 0.140, 0.138), (0.010, 0.121, 0.137, 0.135), (0.042, 0.115, 0.128, 0.130), (0.074, 0.099, 0.108, 0.114), (0.098, 0.070, 0.076, 0.082), (0.110, 0.034, 0.036, 0.040))
    rings = []

    def rim(th):
        c = math.cos(th)

        return 1.708 + 0.038 * max(c, 0) ** 0.5 - 0.092 * max(-c, 0) ** 0.7 - 0.068 * abs(math.sin(th)) ** 4

    for h, rx, rf, rb in rows:
        ring = []

        for i in range(n):
            th = math.tau * i / n
            si, c = math.sin(th), math.cos(th)
            ry = rf if c > 0 else rb
            z = ok.lerp(rim(th), 1.712, min(h / 0.076, 1.0)) + h
            ring.append(Vector((ok.spow(si, 0.86) * rx, 0.008 - ok.spow(c, 0.86) * ry, z)))

        rings.append(ring)

    under = [Vector((v.x * 0.86, 0.008 + (v.y - 0.008) * 0.86, v.z + 0.012)) for v in rings[0]]
    ok.tube("helmet", [under] + rings, [0] * (len(rows) + 1), HEAD, False, True, True, 34)

    for side, sx in s.SIDES:
        w.prism("eartab" + side, w.rect(0.058, 0.082, 0.016), (sx * 0.122, 0.004, 1.672), sx * math.radians(90), ((-0.008, 1.0), (0.016, 1.0), (0.028, 0.76)), HEAD)


def head():
    skull = ((1.556, 0.042, 0.050, 0.054), (1.590, 0.072, 0.080, 0.084), (1.642, 0.094, 0.096, 0.098), (1.700, 0.098, 0.100, 0.104), (1.746, 0.086, 0.088, 0.096), (1.776, 0.050, 0.052, 0.060))
    mask = ((1.664, 0.116, 0.120, 0.004), (1.634, 0.114, 0.128, 0.014), (1.600, 0.100, 0.126, 0.016), (1.570, 0.074, 0.108, 0.008), (1.553, 0.040, 0.068, 0.0))
    ok.head(skull, mask, 9, 108)
    s.arc("hoodback", ((1.578, 0.086, 0.096, 0.01), (1.612, 0.106, 0.112, 0.008), (1.66, 0.112, 0.120, 0.008), (1.705, 0.112, 0.122, 0.008)), 9, 112, HEAD, 180.0, sharp=40)
    lens = og.lens("visor", ((1.640, 0.118, 0.138), (1.660, 0.127, 0.156), (1.704, 0.129, 0.158), (1.728, 0.122, 0.142)), 14, 72, notch=0.022, droop=0.014)
    og.rim("gframe_low", lens[0], -0.015, 0.019, deep=1.06)
    og.rim("gframe_top", lens[-1], -0.003, 0.018, deep=1.06)

    for side, sx in s.SIDES:
        ok.box("gframe_end" + side, (0.022, 0.05, 0.082), (sx * 0.122, -0.044, 1.683), HEAD, 0.0, yaw=sx * math.radians(-20))

    snout()
    helmet()


TINY = ("bootlace", "boottongue", "thenar", "knuckle", "gtab", "gcuff", "lod2_mitt", "dring", "beltloop", "legbox_cap", "bclip", "magtab", "tkeeper", "kneeport", "pauldron_lip")
FAR = TINY + ("finger", "thumb", "palm", "body_low_collar", "bootcollar", "bstrap", "magflap", "magcap", "shclip", "shinhose", "chestbar", "device", "tclip", "tstrap", "kstrap", "kneebase", "beltp", "beltbuckle", "elbow", "wrist", "bandR_low", "guardR", "hanger", "feedhose", "hosecap", "tankhose", "packside", "packbar", "pack_low", "gframe", "valve", "brace", "cummer", "groin", "legbox_side", "tankring", "holster_hood", "bighose", "canface", "tank", "eartab", "magtall", "armplate", "armmark", "holster_plate")


def main():
    work, out = ok.paths("warden")
    arm_ob, bones = ok.start()
    leg, t, p, arm = body()
    tree = ok.tree_of(t, p)
    plates = vest()
    outer = ok.tree_of(t, p, *plates)
    front_gear(outer)
    hoses(outer)
    belt(tree)
    thighs(leg, tree)
    lower_legs(leg)
    shoulders(arm)
    arms_gear(arm)
    backpack()
    boots()
    head()
    ok.gloves(arm_ob, 1.18, (1.22, 1.3), 1.2, ((0.696, 0.062, 0.058), (0.716, 0.078, 0.074), (0.746, 0.074, 0.060), (0.758, 0.058, 0.040)))
    ok.assemble(arm_ob, bones, "warden", work, out, (11000, 3000, 1000), TINY, FAR, lift_parts=("head", "helm", "hoodback", "eartab", "visor", "gframe", "snout", "brace", "valve", "canister", "canring", "canface"), lift=0.019)


main()
