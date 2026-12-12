import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

import opfacet as of
import opgear as og
import opkit as ok
import vsv_gear as g
import vsv_shapes as s
from vsv_shapes import SIDES, X, Y, Z

HEAD = "rigid:DEF-head"
CHEST = "rigid:DEF-spine.003"
COLLAR = ((1.440, 0.150, 0.118, 0.126, 0.0), (1.494, 0.118, 0.104, 0.114, 0.016), (1.534, 0.098, 0.090, 0.104, 0.030), (1.530, 0.080, 0.072, 0.086, 0.030))


def body():
    leg = of.legs(g.apart(of.LEG, 1.03), n=10, swell=1.03)
    t = of.torso()
    p = of.pelvis()
    ok.collar(COLLAR, 17, 16)
    arm = of.sleeves(n=10, swell=1.12)

    return leg, t, p, arm


def on(angle, z, extra):
    return g.boxy(of.CARRIER, math.radians(angle), z, extra, 0.8)


def chest():
    of.carrier(strap_x=0.112)

    for k, angle in enumerate((-31, -2, 27)):
        of.chunk_pouch(f"magp{k}", (0.088, 0.062, 0.138), on(angle, 1.13, 0.058), math.radians(angle * 0.8), "trunk")

    for side, sx in SIDES:
        of.chunk_pouch("side" + side, (0.082, 0.052, 0.12), on(sx * 74, 1.142, 0.03), sx * math.radians(72), "trunk", True, False)
        s.conform("accent_chest" + side, ok.tree_of(*[o for o in ok.PARTS if o.name.startswith("plate_front")]), ((1.3, 7), (1.322, 11), (1.356, 10), (1.372, 5)), 3, 0.012, 0.004, "trunk", sx * 21, 30, 0.006)

    of.chunk_pouch("upper0", (0.07, 0.046, 0.1), on(-37, 1.31, 0.05), math.radians(-30), "trunk")
    of.chunk_pouch("admin", (0.108, 0.03, 0.066), on(0, 1.262, 0.05), 0.0, "trunk", True, False)
    ok.box("radio", (0.052, 0.04, 0.088), on(38, 1.386, 0.07), "trunk", 0.008, yaw=math.radians(30))
    ok.box("accent_radio", (0.03, 0.014, 0.034), on(39, 1.39, 0.098), "trunk", 0.004, yaw=math.radians(30))


def pack():
    ok.box("pack", (0.27, 0.11, 0.31), (0.0, 0.25, 1.268), CHEST, 0.04, taper=0.9)
    ok.box("pack_pocket", (0.2, 0.05, 0.15), (0.0, 0.316, 1.206), CHEST, 0.02, taper=0.94)
    ok.box("pack_flap", (0.206, 0.056, 0.05), (0.0, 0.314, 1.3), CHEST, 0.016)
    ok.box("accent_pack", (0.024, 0.012, 0.1), (0.07, 0.346, 1.206), CHEST, 0.004)
    ok.box("lumbar", (0.19, 0.07, 0.084), (0.0, 0.22, 1.072), "trunk", 0.024)

    for side, sx in SIDES:
        ok.box("pack_side" + side, (0.056, 0.078, 0.176), (sx * 0.156, 0.244, 1.226), CHEST, 0.02)
        ok.flat("pack_strap" + side, [((sx * 0.092, 0.31, 1.41), 0.03), ((sx * 0.094, 0.336, 1.3), 0.03), ((sx * 0.092, 0.35, 1.2), 0.03), ((sx * 0.09, 0.322, 1.118), 0.028)], CHEST, 0.012)


def arm_grid(name, tree, sx, rows, weight, sharp=26, thick=0.024, inset=0.012):
    grid, normals = [], []

    for x, a0, a1, gap in rows:
        line, norm = [], []

        for i in range(6):
            th = math.radians(ok.lerp(a0, a1, i / 5))
            d = Vector((0, -math.sin(th), math.cos(th)))
            origin = Vector((sx * x, 0.064, 1.441))
            r = max((ok.reach(tree, origin + X * sx * dx, d, 0.25) or 0.08) for dx in (-0.016, 0.0, 0.016))
            line.append(origin + d * (r + gap))
            norm.append(d)

        grid.append(line)
        normals.append(norm)

    return ok.slab(name, grid, normals, thick, weight, sharp, inset)


def armour(arm):
    for side, sx in SIDES:
        tree = ok.tree_of(arm[side])
        arm_grid("pauld" + side, tree, sx, ((0.128, -52, 58, 0.016), (0.162, -80, 90, 0.034), (0.236, -86, 96, 0.04), (0.292, -66, 76, 0.026)), "body_gear", 24, 0.028, 0.014)
        plate = ok.PARTS[-1]
        top = ok.tree_of(plate)
        arm_grid("accent_pauld" + side, top, sx, ((0.17, -34, 44, 0.002), (0.19, -50, 62, 0.004), (0.236, -40, 52, 0.003), (0.254, -24, 34, 0.002)), "body_gear", 24, 0.012, 0.006)
        d = Vector((sx * 0.18, -0.6, 0.78)).normalized()
        origin = Vector((sx * 0.215, 0.064, 1.44))
        r = ok.reach(top, origin, d, 0.35) or 0.15
        s.lathe("glow_pauld" + side, origin + d * (r + 0.004), d, ((0.0, 0.042), (0.012, 0.04), (0.017, 0.028), (0.014, 0.016)), 6, "body_gear", False, True, sharp=24)
        bone = f"rigid:DEF-forearm.{side}"
        shape = [(w * 0.92, u * 0.98) for u, w in of.HEX]
        ok.pad("elbowpad" + side, tree, Vector((sx * 0.468, 0.064, 1.437)), Y, Z, shape, ((-0.014, 1.0, 1.0), (0.024, 0.96, 0.96), (0.048, 0.62, 0.66)), bone, 0.6)
        rim = [(w * 0.62, u * 0.66) for u, w in of.HEX]
        ok.pad("accent_elbow" + side, tree, Vector((sx * 0.468, 0.064, 1.437)), Y, Z, rim, ((0.04, 1.0, 1.0), (0.058, 0.86, 0.86), (0.062, 0.5, 0.54)), bone, 0.5)
        arm_grid("armguard" + side, tree, sx, ((0.496, -96, 84, 0.004), (0.532, -112, 96, 0.016), (0.59, -104, 90, 0.014), (0.626, -80, 70, 0.004)), bone, 24, 0.022, 0.01)
        guard = ok.tree_of(ok.PARTS[-1])
        arm_grid("accent_arm" + side, guard, sx, ((0.522, -30, 6, 0.002), (0.556, -44, 8, 0.003), (0.6, -28, 4, 0.002)), bone, 24, 0.01, 0.005)
        og.ring_arm("elbowstrap" + side, tree, sx, 0.444, 0.474, 10, bone, 0.004, 0.01)
        og.ring_arm("wristcuff" + side, tree, sx, 0.648, 0.692, 11, bone, 0.002, 0.015)
        arm_grid("accent_bicep" + side, tree, sx, ((0.34, -62, -14, 0.001), (0.372, -70, -6, 0.002), (0.404, -48, -22, 0.001)), "body_gear", 24, 0.008, 0.004)


def waist(tree):
    of.belt(tree, "body_gear", 0.968, 0.024)
    of.belt_pouches(tree, (("beltpouch", -42, (0.116, 0.072, 0.114), 0.95), ("beltpouchb", -76, (0.078, 0.056, 0.104), 0.95), ("beltpouchc", 52, (0.074, 0.052, 0.1), 0.952), ("beltpouchd", 144, (0.1, 0.066, 0.108), 0.948), ("beltpouche", 214, (0.11, 0.066, 0.11), 0.948)))
    p = ok.surface(tree, (0, 0.012), math.radians(-42), 0.952, 0.102)[0]
    ok.box("accent_pouch", (0.044, 0.012, 0.06), p, "body_gear", 0.004, yaw=math.radians(-42))


def legs_gear(leg):
    of.holster(leg, "R", -1.0, 0.748)
    tree = ok.tree_of(leg["R"])
    out = -0.103 - (ok.reach(tree, Vector((-0.103, 0.0, 0.76)), -X) or 0.11)
    bone = "rigid:DEF-thigh.R"
    ok.box("accent_holster", (0.034, 0.08, 0.17), (out - 0.092, -0.03, 0.746), bone, 0.012, pitch=math.radians(-6), taper=0.86)
    ok.box("accent_holster_cap", (0.022, 0.05, 0.036), (out - 0.1, -0.03, 0.842), bone, 0.007, pitch=math.radians(-6))
    of.leg_rig(leg, "L", 1.0, 0.742, 1)
    tree = ok.tree_of(leg["L"])
    out = 0.103 + (ok.reach(tree, Vector((0.103, 0.0, 0.76)), X) or 0.11)
    ok.box("accent_radio_leg", (0.012, 0.05, 0.11), (out + 0.082, -0.004, 0.74), "rigid:DEF-thigh.L", 0.004)
    of.knees(leg, 0.505, 1.1)

    for side, sx in SIDES:
        tree = ok.tree_of(leg[side])
        grid, normals = [], []

        for z, a0, a1 in ((0.425, 66, 92), (0.39, 54, 104), (0.335, 62, 108), (0.29, 78, 100)):
            line, norm = [], []

            for i in range(4):
                th = math.radians(sx * ok.lerp(a0, a1, i / 3))
                d = Vector((math.sin(th), -math.cos(th), 0))
                origin = Vector((sx * 0.104, 0.016, z))
                r = max((ok.reach(tree, origin + Z * dz, d, 0.3) or 0.1) for dz in (-0.014, 0.0, 0.014))
                line.append(origin + d * (r + 0.002))
                norm.append(d)

            grid.append(line)
            normals.append(norm)

        ok.slab("accent_calf" + side, grid, normals, 0.012, f"rigid:DEF-shin.{side}", 24, 0.006)


def boots():
    of.boots()

    for side, sx in SIDES:
        ok.box("accent_boot" + side, (0.014, 0.11, 0.016), (sx * 0.19, -0.05, 0.092), f"boot:{side}", 0.004, pitch=math.radians(-12))


def face_ring(z, rx, rf, rb, nose, jitter, seed, n=16):
    ring = []

    for i in range(n):
        th = math.tau * (i + (0.5 if seed % 2 else 0.0)) / n
        sn, cs = math.sin(th), math.cos(th)
        ry = rf if cs > 0 else rb
        wrapped = math.atan2(sn, cs)
        push = nose * math.exp(-(wrapped / 0.3) ** 2)
        k = 1 + jitter * ok.noise(i, seed, 17)
        ring.append(Vector((ok.spow(sn, 0.9) * rx * k, 0.008 - ok.spow(cs, 0.9) * (ry * k + push), z + 0.004 * ok.noise(i, seed, 23))))

    return ring


def head():
    rows = ((1.5545, 0.034, 0.062, 0.050, 0.004, 0.0), (1.570, 0.068, 0.096, 0.080, 0.006, 0.025), (1.592, 0.090, 0.110, 0.094, 0.006, 0.03), (1.620, 0.102, 0.114, 0.104, 0.012, 0.025), (1.648, 0.106, 0.112, 0.108, 0.020, 0.02), (1.668, 0.108, 0.112, 0.110, 0.014, 0.016), (1.692, 0.108, 0.114, 0.112, 0.004, 0.018), (1.722, 0.106, 0.112, 0.112, 0.0, 0.02), (1.752, 0.094, 0.100, 0.102, 0.0, 0.015), (1.778, 0.060, 0.064, 0.070, 0.0, 0.0))
    rings = [face_ring(z, rx, rf, rb, nose, jitter, k) for k, (z, rx, rf, rb, nose, jitter) in enumerate(rows)]
    ok.tube("face_mask", rings, [0.5 if k % 2 else 0.0 for k in range(len(rows))], HEAD, True, True, True, 24)
    s.arc("face_flap", ((1.556, 0.056, 0.086), (1.575, 0.084, 0.116), (1.604, 0.104, 0.130), (1.632, 0.110, 0.134), (1.652, 0.110, 0.132)), 8, 74, HEAD, sharp=22)

    for side, sx in SIDES:
        ok.flat("face_tie" + side, [((sx * 0.108, -0.046, 1.644), 0.016), ((sx * 0.118, 0.006, 1.652), 0.016), ((sx * 0.11, 0.062, 1.66), 0.016)], HEAD, 0.006, Z)

    s.loft("cap_crown", ((1.728, 0.116, 0.126, 0.124, 0.008), (1.752, 0.120, 0.128, 0.128, 0.008), (1.784, 0.112, 0.116, 0.122, 0.01), (1.810, 0.090, 0.090, 0.100, 0.012), (1.828, 0.056, 0.054, 0.064, 0.014), (1.835, 0.020, 0.018, 0.024, 0.014)), 12, HEAD, 2.2, False, True, 24, 0.0, 0.015, 5)
    s.arc("cap_band", ((1.724, 0.117, 0.129), (1.730, 0.123, 0.135), (1.750, 0.123, 0.134), (1.756, 0.118, 0.127)), 14, 180, HEAD, cy=0.008, sharp=40)
    grid, normals = [], []

    for k, (reach_y, z, span) in enumerate(((0.0, 1.748, 60), (0.03, 1.744, 52), (0.058, 1.732, 36))):
        line, norm = [], []

        for i in range(9):
            a = math.radians(ok.lerp(-span, span, i / 8))
            line.append(Vector((math.sin(a) * (0.12 + reach_y * 0.1), 0.008 - math.cos(a) * 0.128 - reach_y * math.cos(a * 0.9), z - 0.012 * (abs(a) / 1.1) ** 2)))
            norm.append(Vector((0, -0.2, 1)).normalized())

        grid.append(line)
        normals.append(norm)

    ok.slab("cap_brim", grid, normals, 0.012, HEAD, 30, 0.006)
    ok.box("cap_button", (0.026, 0.026, 0.012), (0.0, 0.014, 1.836), HEAD, 0.005)
    ok.box("cap_strapback", (0.07, 0.014, 0.02), (0.0, 0.138, 1.744), HEAD, 0.004)

    for side, sx in SIDES:
        s.arc("accent_cap" + side, ((1.758, 0.1225, 0.1315), (1.7625, 0.1235, 0.1325), (1.772, 0.1195, 0.1275)), 6, 24, HEAD, centre=sx * 96, cy=0.008, sharp=40)


TINY = ("buckle_bar", "bootlace", "boottongue", "thenar", "knuckle", "gtab", "gcuff", "lod2_mitt", "wristtab", "handpatch", "beltloop", "pack_clip", "tread", "magp0_snap", "magp1_snap", "magp2_snap", "upper0_snap", "beltpouch_snap", "beltpouchb_snap", "beltpouchc_snap", "beltpouchd_snap", "beltpouche_snap", "legpouch0_snap", "face_tie", "cap_button", "cap_strapback", "accent_radio", "accent_holster_cap")
FAR = TINY + ("finger", "thumb", "palm", "body_low_collar", "bootcollar", "toecap", "heelcup", "strappad", "strapbuckle", "legbar", "legbuckle", "kneestrap", "kneeplate", "elbowstrap", "magp0_tab", "magp1_tab", "magp2_tab", "upper0", "admin", "beltpouch_tab", "beltpouchb_tab", "beltpouchc", "beltpouchd_tab", "beltpouche_tab", "legpouch0_tab", "holster_clip", "handpad", "wriststrap", "pack_strap", "radio", "hanger", "cummer", "accent_bicep", "accent_boot", "accent_pouch", "accent_pack")


def main():
    work, out = ok.paths("volt")
    arm_ob, bones = ok.start()
    leg, t, p, arm = body()
    tree = ok.tree_of(t, p)
    chest()
    pack()
    armour(arm)
    waist(tree)
    legs_gear(leg)
    boots()
    head()
    ok.gloves(arm_ob, 1.14, (1.18, 1.26), 1.16)
    of.hand_gear(wrist=False)
    g.prune(("tread", "legbar", "beltloop", "elbowstrap", "pack_clip", "accent_bicep", "accent_boot", "accent_holster_cap", "face_tie"), ("_snap",))
    g.pin_straps()
    ok.assemble(arm_ob, bones, "volt", work, out, (11000, 3000, 1000), TINY, FAR, keep1=("gcuff",), keep_culled=("body_low_leg", "body_low_arm"))


main()
