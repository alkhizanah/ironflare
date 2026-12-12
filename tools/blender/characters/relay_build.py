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

TORSO = (
    (0.975, 0.170, 0.126, 0.130, 0.0),
    (1.030, 0.168, 0.130, 0.132, 0.5),
    (1.090, 0.172, 0.132, 0.132, 0.0),
    (1.150, 0.176, 0.134, 0.136, 0.0),
    (1.230, 0.194, 0.146, 0.146, 0.0),
    (1.310, 0.212, 0.152, 0.152, 0.0),
    (1.385, 0.220, 0.140, 0.146, 0.0),
    (1.440, 0.196, 0.112, 0.124, 0.0),
    (1.478, 0.126, 0.086, 0.096, 0.0),
    (1.492, 0.072, 0.066, 0.072, 0.0),
)

PELVIS = ((1.015, 0.166, 0.122, 0.128), (0.972, 0.176, 0.124, 0.134), (0.925, 0.184, 0.114, 0.138), (0.878, 0.144, 0.098, 0.120), (0.840, 0.082, 0.066, 0.086), (0.815, 0.030, 0.038, 0.046))

VEST = (
    (1.075, 0.186, 0.148, 0.154),
    (1.150, 0.190, 0.156, 0.162),
    (1.240, 0.210, 0.170, 0.168),
    (1.330, 0.226, 0.172, 0.170),
    (1.400, 0.214, 0.154, 0.160),
    (1.455, 0.172, 0.120, 0.136),
)


def body():
    width = s.curve(((0.26, 1.04), (0.31, 1.24), (0.36, 1.3), (0.46, 1.06), (0.56, 1.1), (0.68, 1.16), (0.85, 1.1), (0.96, 1.03)))
    leg = ok.legs(s.reshape(s.LEG, lambda z, n: 1 + (width(z) - 1) * (0.1 if n == 4 else 1.0), 0.08), 14)
    t = ok.torso(TORSO)
    p = ok.pelvis(PELVIS)
    ok.collar(((1.450, 0.124, 0.110, 0.114, 0.0), (1.505, 0.104, 0.100, 0.106, 0.012), (1.546, 0.100, 0.096, 0.104, 0.022)))
    thick = s.curve(((0.12, 1.06), (0.2, 1.22), (0.45, 1.16), (0.62, 1.12), (0.68, 1.08), (0.72, 1.05)))
    arm = ok.arms(s.reshape(s.ARM, lambda x, n: thick(x), 0.22), 13)

    return leg, t, p, arm


def vest():
    parts = [
        ok.vest_panel(VEST, "carrier_front", (1.08, 1.16, 1.25, 1.33, 1.39, 1.432), (46, 50, 52, 46, 36, 28), 6, 0.026, 0.0, 0, "trunk"),
        ok.vest_panel(VEST, "carrier_back", (1.08, 1.17, 1.28, 1.36, 1.42, 1.456), (48, 52, 54, 48, 40, 28), 6, 0.028, 0.0, 180, "trunk"),
    ]

    for side, c in (("L", 83), ("R", -83)):
        parts.append(ok.vest_panel(VEST, "cummer" + side, (1.082, 1.165, 1.245), (36, 38, 33), 4, 0.018, -0.004, c, "trunk"))

    return parts


def at_vest(angle, z, gap):
    p, n = ok.vest_point(VEST, math.radians(angle), z, gap)

    return p, math.atan2(n.x, -n.y)


def front_gear(tree):
    for k, angle in enumerate((-25, 0, 25)):
        p, yaw = at_vest(angle, 1.148, 0.038)
        at = Vector((p.x, p.y - 0.008, 1.146))
        w.prism(f"magpouch{k}", w.rect(0.07, 0.116, 0.012), at, yaw * 0.75, ((-0.018, 1.0), (0.026, 1.0), (0.036, 0.82)), "trunk")
        w.prism(f"magflap{k}", w.shield(0.074, 0.05, 0.016), at + Vector((math.sin(yaw) * 0.036, -math.cos(yaw) * 0.036, 0.044)), yaw * 0.75, ((-0.006, 1.0), (0.013, 0.9)), "trunk")
        ok.box(f"magtab{k}", (0.024, 0.012, 0.032), at + Vector((math.sin(yaw) * 0.052, -math.cos(yaw) * 0.052, 0.022)), "trunk", 0.0, yaw=yaw * 0.75)

    p, yaw = at_vest(0, 1.322, 0.03)
    w.prism("platepocket", w.rect(0.18, 0.108, 0.016), (0.0, p.y - 0.002, 1.314), 0.0, ((-0.012, 1.0), (0.01, 1.0), (0.016, 0.92)), "trunk", math.radians(-7))
    w.prism("plainpatch", w.rect(0.096, 0.056, 0.006), (0.004, p.y - 0.022, 1.322), 0.0, ((-0.004, 1.0), (0.007, 0.94)), "trunk", math.radians(-7))
    p, yaw = at_vest(0, 1.395, 0.03)
    w.prism("topbar", w.rect(0.15, 0.024, 0.007), (0.0, p.y - 0.002, 1.394), 0.0, ((-0.008, 1.0), (0.013, 0.9)), "trunk", math.radians(-20))
    p, yaw = at_vest(-48, 1.168, 0.028)
    ring = [p + Vector((math.cos(math.tau * k / 8) * 0.021, -0.022, math.sin(math.tau * k / 8) * 0.028 - 0.012)) for k in range(9)]
    w.cable("carabiner", ring, 0.0048, "trunk", 1, 4)
    ok.box("carabiner_loop", (0.024, 0.016, 0.034), p + Vector((0.0, -0.012, 0.022)), "trunk", 0.004, yaw=yaw)
    p, yaw = at_vest(50, 1.17, 0.03)
    ok.pouch("utility", (0.062, 0.038, 0.1), p, yaw, "trunk", True, False)

    for side, sx in s.SIDES:
        p, yaw = at_vest(sx * 88, 1.155, 0.03)
        ok.pouch("sidemag" + side, (0.096, 0.05, 0.116), p, sx * math.radians(86), "trunk", True, False)
        path = [(0.100, -0.176, 1.352), (0.116, -0.156, 1.434), (0.134, -0.100, 1.514), (0.146, -0.028, 1.554), (0.144, 0.052, 1.552), (0.130, 0.128, 1.506), (0.108, 0.180, 1.40)]
        ok.flat("shstrap" + side, [((sx * x, y, z), 0.074) for x, y, z in path], "trunk", 0.028)

        for k, (y, z, tilt) in enumerate(((-0.168, 1.436, -42), (-0.112, 1.532, -18))):
            ok.box(f"shloop{side}{k}", (0.082, 0.026, 0.022), (sx * (0.118 + 0.016 * k), y, z), "trunk", 0.005, pitch=math.radians(tilt - 10 + 34 * k))

        for k, z in enumerate((1.115, 1.195)):
            w.band(f"molle{side}{k}", tree, z, sx * 58, sx * 76, 3, 0.022, 0.006, "trunk")

    for side, sx in s.SIDES:
        ok.box("shclip" + side, (0.058, 0.018, 0.038), (sx * 0.112, -0.19, 1.392), "trunk", 0.005, yaw=sx * 0.2, pitch=math.radians(-34))

    ok.box("radio", (0.062, 0.044, 0.084), (0.142, -0.168, 1.442), "trunk", 0.012, yaw=math.radians(22), pitch=math.radians(-30))
    ok.box("radio_cap", (0.048, 0.034, 0.02), (0.15, -0.166, 1.492), "trunk", 0.005, yaw=math.radians(22), pitch=math.radians(-30))


def belt(tree):
    ok.band_ring("belt", tree, Vector((0, 0.012, 0)), 22, 0.975, 1.036, 0.01, 0.022, "trunk")
    low = ok.surface(tree, (0, 0.012), 0.0, 0.94, 0.034)[0]
    shape = ((-0.054, -0.092), (0.054, -0.092), (0.108, -0.028), (0.102, 0.084), (-0.102, 0.084), (-0.108, -0.028))
    w.prism("dangler", shape, (0.0, low.y - 0.012, 0.952), 0.0, ((-0.026, 1.0), (0.016, 1.0), (0.032, 0.86)), "trunk", math.radians(-7))
    w.prism("dangler_flap", ((-0.098, 0.014), (0.098, 0.014), (0.098, -0.012), (0.056, -0.034), (-0.056, -0.034), (-0.098, -0.012)), (0.0, low.y - 0.05, 1.002), 0.0, ((-0.006, 1.0), (0.008, 0.92)), "trunk", math.radians(-7))

    for name, angle, size, z in (("beltpA", 64, (0.074, 0.048, 0.092), 0.996), ("beltpB", -62, (0.072, 0.046, 0.09), 0.996), ("beltpC", 148, (0.11, 0.066, 0.112), 0.982), ("beltpD", -150, (0.1, 0.062, 0.106), 0.986), ("beltpE", 184, (0.118, 0.054, 0.084), 0.99)):
        p = ok.surface(tree, (0, 0.012), math.radians(angle), z, 0.04)[0]
        ok.pouch(name, size, p, math.radians(angle), "trunk", True, False)


def thighs(leg):
    for side, sx in s.SIDES:
        tree = ok.tree_of(leg[side])
        centre = Vector((sx * 0.099, -0.002, 0))
        thigh = f"rigid:DEF-thigh.{side}"

        for k, (z0, z1, tilt) in enumerate(((0.748, 0.798, 0.018), (0.668, 0.704, 0.012))):
            ok.band_ring(f"tstrap{side}{k}", tree, centre, 12, z0, z1, 0.004, 0.015, thigh, tilt * sx)

        a = math.radians(sx * 10)
        d = Vector((math.sin(a), -math.cos(a), 0))
        r = ok.reach(tree, Vector((centre.x, centre.y, 0.772)), d) + 0.028
        for k, (angle, z) in enumerate(((46, 0.772), (4, 0.686))):
            q = w.around(tree, (centre.x, centre.y), [(sx * angle, z, 0.024)])[0]
            ok.box(f"tkeeper{side}{k}", (0.034, 0.016, 0.052), q, thigh, 0.0, yaw=sx * math.radians(angle))

        w.prism(f"tclip{side}", w.rect(0.07, 0.05, 0.012), Vector((centre.x, centre.y, 0.775)) + d * r, a, ((-0.006, 1.0), (0.011, 1.0), (0.016, 0.8)), thigh)
        out = centre.x + sx * (ok.reach(tree, Vector((centre.x, centre.y, 0.75)), X * sx) or 0.11)

        if side == "R":
            ok.box("drop_plate", (0.034, 0.17, 0.2), (out - 0.01, -0.012, 0.762), thigh, 0.012, yaw=math.radians(8))
            ok.pouch("droppouchA", (0.084, 0.064, 0.172), Vector((out - 0.046, 0.022, 0.758)), math.radians(-84), thigh, True, False)
            ok.pouch("droppouchB", (0.07, 0.06, 0.148), Vector((out - 0.03, -0.068, 0.752)), math.radians(-46), thigh, True, False)
            ok.box("droptop", (0.036, 0.062, 0.052), (out - 0.056, 0.02, 0.866), thigh, 0.01, pitch=math.radians(-6))
            ok.box("dropclip", (0.016, 0.018, 0.048), (out - 0.056, -0.064, 0.77), thigh, 0.004, yaw=math.radians(-46))
        else:
            ok.box("holster_plate", (0.032, 0.11, 0.2), (out - 0.008, -0.004, 0.757), thigh, 0.01)
            ok.box("holster_body", (0.052, 0.084, 0.19), (out + 0.03, -0.012, 0.752), thigh, 0.016, pitch=math.radians(-5), taper=0.86)
            ok.box("holster_flap", (0.06, 0.096, 0.052), (out + 0.032, -0.018, 0.844), thigh, 0.012, pitch=math.radians(-5))
            ok.box("holster_clip", (0.014, 0.03, 0.048), (out + 0.034, -0.064, 0.806), thigh, 0.004)

        x = centre.x + sx * (ok.reach(tree, Vector((centre.x, centre.y, 0.885)), X * sx) or 0.11)
        ok.hanger("hanger" + side, [((sx * 0.182, 0.0, 0.99), (1, 0, 0)), ((x + sx * 0.022, 0.0, 0.905), (1, 0, 0)), ((out + sx * 0.012, 0.0, 0.84), (1, 0, 0))], 0.056, 0.016, "legs")

    tree = ok.tree_of(leg["R"])
    og.wrap_patch("velcro", tree, (-0.099, -0.002), (0.585, 0.612, 0.64), (-48, -28, -8, 10), "rigid:DEF-thigh.R", 0.001, 0.012, 38, 0.006)


def lower_legs(leg):
    w.knees(leg, "kneebase", (1.2, 1.22), ((-0.016, 1.0, 1.0), (0.012, 1.0, 1.0), (0.022, 0.84, 0.86)), 0.508)
    w.knees(leg, "kneecap", (1.0, 1.0), ((0.014, 1.0, 1.0), (0.042, 0.94, 0.94), (0.06, 0.66, 0.7)), 0.51)

    for side, sx in s.SIDES:
        tree = ok.tree_of(leg[side])
        bone = f"rigid:DEF-shin.{side}"
        front = ok.reach(tree, Vector((sx * 0.098, 0.0, 0.505)), -Y, 0.3)
        w.prism("kneeplate" + side, w.rect(0.054, 0.056, 0.007), (sx * 0.098, -(front + 0.062), 0.497), 0.0, ((-0.008, 1.0), (0.008, 1.0), (0.012, 0.84)), bone)

        for k, (z0, z1) in enumerate(((0.572, 0.598), (0.428, 0.452))):
            ok.band_ring(f"kstrap{side}{k}", tree, Vector((sx * 0.098, 0.0, 0)), 11, z0, z1, 0.002, 0.012, "legs" if k == 0 else bone)


def arms_gear(arm):
    left, right = ok.tree_of(arm["L"]), ok.tree_of(arm["R"])

    for side, sx in s.SIDES:
        tree = left if sx > 0 else right
        og.arm_patch("sleevepocket" + side, tree, sx, (0.214, 0.248, 0.296, 0.33), (-46, -16, 18, 48), "body_gear", gap=0.002, thick=0.018, inset=0.008)
        og.arm_patch("armpatch" + side, tree, sx, (0.234, 0.262, 0.298), (-24, 0, 26), "body_gear", gap=0.019, thick=0.007, inset=0.004)
        og.ring_arm("wrist" + side, tree, sx, 0.636, 0.678, 10, f"rigid:DEF-forearm.{side}", 0.003, 0.014)
        shape = [(u_ * 0.76, v * 0.84) for v, u_ in ok.OCT]
        ok.pad("elbow" + side, tree, Vector((sx * 0.462, 0.064, 1.437)), Y, Z, shape, ((-0.012, 1.0, 1.0), (0.014, 0.96, 0.96), (0.028, 0.62, 0.68)), f"rigid:DEF-forearm.{side}", 0.7)

    w.shoulders(arm, "shcap", (0.16, 0.19, 0.212), -52, 62, 0.001, 0.012, n=5)


def back_gear(tree):
    w.prism("pack", w.rect(0.23, 0.27, 0.05), (0.0, 0.208, 1.262), math.pi, ((-0.012, 1.0), (0.04, 1.0), (0.062, 0.84)), CHEST)
    w.prism("packpocket", w.rect(0.17, 0.11, 0.024), (0.0, 0.272, 1.204), math.pi, ((-0.006, 1.0), (0.018, 1.0), (0.03, 0.82)), CHEST)

    for k, z in enumerate((1.30, 1.35)):
        ok.box(f"packweb{k}", (0.19, 0.016, 0.024), (0.0, 0.272, z), CHEST, 0.005)

    ok.box("radioback", (0.07, 0.052, 0.17), (-0.15, 0.21, 1.29), CHEST, 0.014, yaw=math.radians(-14))
    w.cable("antenna", [(-0.154, 0.215, 1.37), (-0.162, 0.226, 1.43), (-0.17, 0.236, 1.472)], 0.0105, CHEST, 1, 5)
    ok.box("grab", (0.11, 0.032, 0.03), (0.0, 0.186, 1.448), "trunk", 0.01)


def boots():
    rows = tuple((y * (1.05 if y < 0 else 1.02), hw * 1.15, top * 1.05) for y, hw, top in ok.BOOT)
    ok.boots(
        rows,
        sole_rows=((0.0, 0.96), (0.016, 1.045), (0.034, 1.045), (0.04, 0.965), (0.056, 0.995)),
        shaft=((0.13, 0.070, 0.087, 0.036), (0.19, 0.070, 0.078, 0.034), (0.238, 0.075, 0.083, 0.032), (0.296, 0.081, 0.091, 0.030)),
        cuff=((0.268, 0.083, 0.093), (0.277, 0.09, 0.10), (0.302, 0.088, 0.098), (0.309, 0.076, 0.086)),
        tread=0.01,
        x=0.104,
    )

    for side, sx in s.SIDES:
        x = sx * 0.104
        ok.box("bheel" + side, (0.11, 0.03, 0.088), (x, 0.128, 0.1), f"boot:{side}", 0.012)


NVG_TILT = 0.36
NVG = (("nvA", 0.029, 0.104, 1.846, 9), ("nvB", -0.029, 0.104, 1.846, -9), ("nvC", 0.07, 0.074, 1.816, 36), ("nvD", -0.07, 0.074, 1.816, -36))


def headgear():
    n = 18
    rows = ((0.000, 0.137, 0.150, 0.146), (0.010, 0.134, 0.146, 0.142), (0.040, 0.130, 0.141, 0.138), (0.070, 0.114, 0.124, 0.124), (0.095, 0.082, 0.090, 0.092), (0.108, 0.040, 0.044, 0.046))
    rings = []

    def rim(th):
        c = math.cos(th)

        return 1.724 + 0.008 * max(c, 0) - 0.056 * max(-c, 0) ** 1.2 + 0.01 * abs(math.sin(th)) ** 6

    for h, rx, rf, rb in rows:
        ring = []

        for i in range(n):
            th = math.tau * i / n
            si, c = math.sin(th), math.cos(th)
            ry = rf if c > 0 else rb
            z = ok.lerp(rim(th), 1.72, min(h / 0.076, 1.0)) + h
            lip = 0.008 * max(c, 0) ** 4 if h == 0 else 0.0
            ring.append(Vector((ok.spow(si, 0.88) * rx, 0.008 - ok.spow(c, 0.88) * (ry + lip), z)))

        rings.append(ring)

    under = [Vector((v.x * 0.86, 0.008 + (v.y - 0.008) * 0.86, v.z + 0.012)) for v in rings[0]]
    ok.tube("helmet", [under] + rings, [0] * (len(rows) + 1), HEAD, False, True, True, 34)

    for side, sx in s.SIDES:
        ok.box("rail" + side, (0.02, 0.112, 0.026), (sx * 0.134, -0.012, 1.746), HEAD, 0.006, pitch=math.radians(5))
        ok.box("railclip" + side, (0.026, 0.03, 0.038), (sx * 0.136, -0.062, 1.748), HEAD, 0.007)
        s.lathe("cup" + side, (sx * 0.096, 0.012, 1.662), (sx, 0.0, 0.0), ((0.0, 0.05), (0.022, 0.056), (0.042, 0.052), (0.056, 0.036), (0.062, 0.016)), 8, HEAD, False, True, (0.86, 1.14), sharp=30)
        ok.box("cupyoke" + side, (0.016, 0.022, 0.07), (sx * 0.142, 0.012, 1.708), HEAD, 0.005)
        ok.flat("chinstrapA" + side, [((sx * 0.128, -0.03, 1.722), 0.012), ((sx * 0.112, -0.074, 1.656), 0.012), ((sx * 0.078, -0.11, 1.598), 0.013), ((sx * 0.04, -0.127, 1.576), 0.016)], HEAD, 0.008)

    ok.box("chincup", (0.086, 0.018, 0.022), (0.0, -0.126, 1.574), HEAD, 0.008, pitch=math.radians(18))
    w.cable("micboom", [(-0.14, -0.012, 1.646), (-0.128, -0.09, 1.612), (-0.088, -0.138, 1.598), (-0.046, -0.152, 1.594)], 0.0075, HEAD, 2, 4)
    ok.box("mic", (0.03, 0.018, 0.018), (-0.038, -0.154, 1.594), HEAD, 0.006)
    ok.box("shroud", (0.056, 0.018, 0.04), (0.0, -0.142, 1.762), HEAD, 0.006, pitch=math.radians(-24))
    ok.box("nvarm", (0.034, 0.022, 0.062), (0.0, -0.152, 1.796), HEAD, 0.006, pitch=math.radians(-14))
    for side, sx in s.SIDES:
        ok.box("nvwing" + side, (0.058, 0.016, 0.016), (sx * 0.026, -0.136, 1.822), HEAD, 0.004, yaw=sx * math.radians(26), roll=-sx * math.radians(24))
        ok.box("nvpod" + side, (0.052, 0.034, 0.024), (sx * 0.05, -0.108, 1.826), HEAD, 0.006, yaw=sx * math.radians(24), roll=sx * math.radians(30))

    for name, x, depth, z, yaw in NVG:
        a = math.radians(yaw)
        axis = Vector((math.sin(a) * math.cos(NVG_TILT), -math.cos(a) * math.cos(NVG_TILT), math.sin(NVG_TILT)))
        base = Vector((x, -depth, z))
        s.lathe(name + "_tube", base, axis, ((0.0, 0.012), (0.01, 0.019), (0.044, 0.017), (0.05, 0.0225), (0.074, 0.023)), 8, HEAD, True, False, sharp=34)
        s.lathe(name + "_lens", base + axis * 0.072, axis, ((0.0, 0.023), (0.006, 0.0175), (0.002, 0.007)), 8, HEAD, False, True, sharp=40)

    w.prism("rearpouch", w.rect(0.1, 0.052, 0.016), (0.0, 0.148, 1.718), math.pi, ((-0.014, 1.0), (0.012, 1.0), (0.022, 0.78)), HEAD, math.radians(12))


def head():
    skull = ((1.556, 0.042, 0.050, 0.054), (1.590, 0.072, 0.080, 0.084), (1.642, 0.094, 0.096, 0.098), (1.700, 0.098, 0.100, 0.104), (1.746, 0.086, 0.088, 0.096), (1.776, 0.050, 0.052, 0.060))
    face = ((1.724, 0.110, 0.122, 0.0), (1.690, 0.116, 0.133, 0.0), (1.654, 0.112, 0.132, 0.012), (1.616, 0.096, 0.124, 0.014), (1.584, 0.070, 0.108, 0.008), (1.568, 0.036, 0.076, 0.0))
    ok.head(skull, face, 9, 82)
    s.arc("hoodback", ((1.576, 0.084, 0.094, 0.01), (1.612, 0.104, 0.110, 0.008), (1.66, 0.110, 0.116, 0.008), (1.715, 0.110, 0.118, 0.008)), 9, 112, HEAD, 180.0, sharp=40)
    headgear()


TINY = ("bootlace", "boottongue", "thenar", "knuckle", "gtab", "gcuff", "lod2_mitt", "carabiner", "railclip", "micboom", "mic", "radio_cap", "shloop", "magtab", "tkeeper", "dropclip", "holster_clip", "cupyoke", "bheel")
FAR = TINY + ("finger", "thumb", "palm", "body_low_collar", "bootcollar", "magflap", "plainpatch", "topbar", "tclip", "tstrap", "kstrap", "kneebase", "kneeplate", "shclip", "antenna", "beltp", "elbow", "wrist", "shcap", "armpatch", "molle", "hanger", "packweb", "packpocket", "chinstrap", "chincup", "nvarm", "shroud", "rail", "velcro", "utility", "droptop", "droppouchB", "dangler_flap", "rearpouch", "grab", "radioback", "cummer", "nvA_lens", "nvB_lens", "nvC_lens", "nvD_lens", "nvwing", "nvpod", "sidemag", "sleevepocket", "radio", "holster_plate", "drop_plate")


def main():
    work, out = ok.paths("relay")
    arm_ob, bones = ok.start()
    leg, t, p, arm = body()
    tree = ok.tree_of(t, p)
    plates = vest()
    outer = ok.tree_of(t, p, *plates)
    front_gear(outer)
    belt(tree)
    thighs(leg)
    lower_legs(leg)
    arms_gear(arm)
    back_gear(outer)
    boots()
    head()
    ok.gloves(arm_ob, 1.18, (1.22, 1.3), 1.2, ((0.696, 0.062, 0.058), (0.716, 0.078, 0.074), (0.746, 0.074, 0.060), (0.758, 0.058, 0.040)))
    ok.assemble(arm_ob, bones, "relay", work, out, (11000, 3000, 1000), TINY, FAR, lift_parts=("head", "helm", "hoodback", "rail", "cup", "chinstrap", "chincup", "mic", "shroud", "nv", "rearpouch"), lift=0.014)


main()
