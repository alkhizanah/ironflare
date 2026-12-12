import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Matrix, Vector

import opkit as ok
import opgear as og
import opfacet as fc
from opkit import X, Y, Z, box, lerp, noise, oval, pipe, surface, tree_of, tube
from opgear import HEAD


def vest():
    fc.carrier()

    for k, x in enumerate((-0.108, 0.0, 0.108)):
        th = math.asin(max(min(x / 0.205, 1), -1)) * 1.12
        p, n = ok.vest_point(fc.CARRIER, th, 1.150, 0.030)
        yaw = math.atan2(n.x, -n.y) * 0.7
        fc.chunk_pouch(f"magp{k}", (0.096, 0.068, 0.164), (x, p.y - 0.026, 1.146), yaw, "trunk")

    fc.chunk_pouch("upperL", (0.078, 0.036, 0.086), (0.060, -0.194, 1.288), 0.22, "trunk")
    fc.chunk_pouch("upperR", (0.062, 0.032, 0.068), (-0.056, -0.194, 1.276), -0.18, "trunk", True, False)
    box("radio", (0.058, 0.046, 0.108), (-0.132, -0.172, 1.300), "trunk", 0.012, math.radians(-30))
    box("radio_knob", (0.018, 0.018, 0.026), (-0.142, -0.168, 1.366), "trunk", 0.005, math.radians(-30))
    box("radio_band", (0.070, 0.058, 0.020), (-0.132, -0.172, 1.316), "trunk", 0.006, math.radians(-30))
    pipe("antenna", (((-0.122, -0.172, 1.352), 0.009), ((-0.134, -0.158, 1.420), 0.007), ((-0.152, -0.140, 1.492), 0.006)), "trunk", 4)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        fc.chunk_pouch("side" + side, (0.092, 0.056, 0.122), (sx * 0.214, -0.040, 1.140), sx * math.radians(80), "trunk")
        fc.chunk_pouch("flank" + side, (0.072, 0.044, 0.100), (sx * 0.200, 0.078, 1.130), sx * math.radians(118), "trunk", True, False)

    box("pack", (0.270, 0.104, 0.318), (0.0, 0.236, 1.268), "trunk", 0.040, taper=0.90)
    box("pack_flap", (0.232, 0.052, 0.092), (0.0, 0.282, 1.378), "trunk", 0.022)
    box("pack_pocket", (0.196, 0.050, 0.150), (0.0, 0.292, 1.228), "trunk", 0.018)
    box("pack_pocketlid", (0.208, 0.062, 0.042), (0.0, 0.294, 1.300), "trunk", 0.012)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        box("pack_side" + side, (0.050, 0.070, 0.170), (sx * 0.150, 0.232, 1.226), "trunk", 0.016)
        fc.block("pack_strap" + side, (0.028, 0.016, 0.250), (sx * 0.064, 0.320, 1.268), "trunk")
        fc.block("pack_clip" + side, (0.044, 0.018, 0.030), (sx * 0.064, 0.330, 1.340), "trunk")

    box("lumbar", (0.300, 0.092, 0.108), (0.0, 0.200, 1.052), "trunk", 0.034)
    box("lumbar_flap", (0.270, 0.030, 0.040), (0.0, 0.240, 1.086), "trunk", 0.010)


def scarf():
    rows = ((1.452, 0.140, 0.128, 0.128), (1.486, 0.130, 0.122, 0.122), (1.510, 0.116, 0.110, 0.116), (1.533, 0.090, 0.086, 0.102), (1.526, 0.072, 0.068, 0.084))
    rings = []

    for j, (z, rx, rf, rb) in enumerate(rows):
        centre = Vector((0.0, 0.014, z))
        ring = oval(0.0, 0.014, z, rx, rf, rb, 14, 2.2, 0.5 * (j % 2))

        if j in (1, 2):
            ring = [centre + (p - centre) * (1 + 0.07 * noise(i, j, 71)) + Z * (0.006 * noise(j, i, 73)) for i, p in enumerate(ring)]

        rings.append(ring)

    fc.loft("scarf_ring", rings, "trunk", False, False, 34, 71)
    drape = ((1.508, 0.142, -0.138), (1.478, 0.146, -0.186), (1.436, 0.118, -0.224), (1.384, 0.074, -0.238), (1.318, 0.014, -0.228))
    rows = []

    for j, (z, w, y) in enumerate(drape):
        rows.append([((u * w, y + 0.060 * u * u * (1 - j / 6), z + 0.016 * abs(u) * (j > 0)), (u * 0.5, -1.0, 0.15)) for u in (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0)])

    fc.cloth_patch("scarf_drape", rows, "trunk", 77, 0.012, 0.016)


def bandana():
    shape = ((1.668, 114, 0.118, 0.136), (1.642, 108, 0.122, 0.150), (1.612, 94, 0.114, 0.144), (1.584, 66, 0.098, 0.130), (1.554, 30, 0.070, 0.108))
    rows = []

    for j, (z, spread, rx, ry) in enumerate(shape):
        line = []

        for i in range(9):
            u = -1 + i / 4
            a = math.radians(u * spread)
            ridge = 0.012 * max(0.0, 1 - abs(a) / 0.5) if j in (1, 2) else 0.0
            line.append(((math.sin(a) * (rx + ridge * 0.3), 0.006 - math.cos(a) * (ry + ridge), z - 0.010 * (1 - abs(u)) * (j == 4)), (math.sin(a), -math.cos(a), -0.12 * j)))

        rows.append(line)

    fc.cloth_patch("bandana", rows, HEAD, 81, 0.005, 0.007)
    box("knot", (0.056, 0.030, 0.040), (0.0, 0.124, 1.636), HEAD, 0.012)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        pipe("tail" + side, (((sx * 0.014, 0.130, 1.630), (0.016, 0.008)), ((sx * 0.028, 0.136, 1.608), (0.016, 0.007)), ((sx * 0.034, 0.132, 1.592), (0.005, 0.003))), HEAD, 4)

    og.arc_band("bandana_back", lambda th: (1.600 + 0.010 * abs(math.cos(th)), 1.668 - 0.006 * abs(math.cos(th)), 0.108, 0.120), HEAD, 10, 96, 264, 0.008, 40, 0.94)


def facewrap():
    shape = ((1.652, 118, 0.116, 0.142), (1.670, 120, 0.120, 0.150), (1.692, 116, 0.118, 0.146), (1.720, 110, 0.114, 0.136), (1.746, 104, 0.108, 0.126))
    rows = []

    for j, (z, spread, rx, ry) in enumerate(shape):
        line = []

        for i in range(9):
            u = -1 + i / 4
            a = math.radians(u * spread)
            bridge = 0.012 * max(0.0, 1 - abs(a) / 0.3) if j in (0, 1) else 0.0
            line.append(((math.sin(a) * rx, 0.006 - math.cos(a) * (ry + bridge), z - 0.006 * abs(u) * (j < 2)), (math.sin(a), -math.cos(a), 0.05)))

        rows.append(line)

    fc.cloth_patch("facewrap", rows, HEAD, 87, 0.004, 0.007)


def cap():
    rows = ((1.730, 0.120, 0.136, 0.132, 0.008), (1.754, 0.124, 0.140, 0.138, 0.010), (1.790, 0.118, 0.132, 0.132, 0.012), (1.826, 0.096, 0.108, 0.114, 0.014), (1.848, 0.062, 0.068, 0.078, 0.016), (1.856, 0.020, 0.022, 0.026, 0.016))
    rings = []

    for k, (z, rx, rf, rb, cy) in enumerate(rows):
        ring = oval(0.0, cy, z, rx, rf, rb, 14, 2.2)

        for i, p in enumerate(ring):
            c = math.cos(math.tau * i / 14)
            p.z += (0.006 * max(c, 0) - 0.020 * max(-c, 0) ** 1.5) * (1.0 if k < 2 else 0.4 if k < 3 else 0.0)

        rings.append(ring)

    tube("cap", rings, [0] * len(rows), HEAD, False, True, True, 36)
    box("cap_button", (0.028, 0.028, 0.014), (0.0, 0.016, 1.858), HEAD, 0.005)
    box("cap_patch", (0.062, 0.010, 0.042), (0.0, -0.124, 1.772), HEAD, 0.004, pitch=math.radians(-20))

    def brim(u, v):
        a = math.radians(u * (54 - 18 * v * v))
        r = 0.130 + 0.086 * v * (1 - 0.18 * u * u)
        z = 1.740 - 0.018 * u * u + 0.008 * v - 0.008 * v * v

        return (math.sin(a) * r * (1.0 - 0.10 * v), 0.008 - math.cos(a) * (r + 0.006), z), (0.0, -0.15, 1.0)

    og.panel_grid("brim", brim, 8, 3, 0.012, HEAD, 36, 0.004)
    og.arc_band("cap_strap", lambda th: (1.7300, 1.7470, 0.122, 0.136), HEAD, 8, 132, 228, 0.008, 40, 0.95)


def head():
    ok.head(og.HEAD_SKULL, og.HEAD_MASK)
    facewrap()
    bandana()
    cap()


TINY = ("antenna", "bootlace", "buckle_bar", "slide_end", "tread", "legbar", "gtab", "thenar", "knuckle", "wristtab", "handpatch", "radio_knob", "radio_band", "cap_button", "pack_clip", "magp0_snap", "magp1_snap", "magp2_snap", "upperL_snap", "upperL_tab", "sideL_snap", "sideR_snap", "legpouch0_snap", "beltpouch0_snap", "beltpouch1_snap", "beltpouch2_snap", "beltpouch3_snap", "gcuff", "lod2_mitt", "beltloop", "tail", "holster_clip", "boottongue")
FAR = TINY + ("magp0_tab", "magp1_tab", "magp2_tab", "sideL_tab", "sideR_tab", "legpouch0_tab", "beltpouch0_tab", "beltpouch1_tab", "beltpouch2_tab", "beltpouch3_tab", "magp0_flap", "magp1_flap", "magp2_flap", "pack_strap", "lumbar_flap", "radio", "upperL_flap", "upperR", "flank", "kneeplate", "finger", "thumb", "palm", "body_low_collar", "cap_patch", "sleevepatch", "strappad", "strapbuckle", "hanger", "legbuckle", "wriststrap", "handpad", "knot")


def main():
    work, out = ok.paths("ace")
    arm_ob, bones = ok.start()
    leg = fc.legs()
    trunk = fc.torso()
    pelvis = fc.pelvis()
    ok.collar(fc.COLLAR, 13, 12)
    arm = fc.sleeves()
    vest()
    scarf()
    waist = tree_of(trunk, pelvis)
    fc.belt(waist)
    fc.belt_pouches(waist, (("beltpouch0", 48, (0.070, 0.050, 0.100), 0.944), ("beltpouch1", 74, (0.062, 0.044, 0.088), 0.940), ("beltpouch2", -122, (0.090, 0.056, 0.104), 0.940), ("beltpouch3", 150, (0.110, 0.060, 0.096), 0.945)))
    fc.holster(leg, "R", -1.0, 0.748)
    fc.leg_rig(leg, "L", 1.0, 0.742, 1)
    fc.knees(leg, 0.508, 1.08)
    og.arm_patch("sleevepatch", tree_of(arm["R"]), -1.0, (0.222, 0.248, 0.286, 0.312), (-6, 18, 44, 68), "body_gear", 1.441, 0.064, 0.002, 0.012, 36, 0.009, 0.005, 0.085)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        og.ring_arm("cuffrib" + side, tree_of(arm[side]), sx, 0.650, 0.682, 11, "body_gear", 0.001, 0.007, 0.064, 1.438, 0.052, 40)
    head()
    fc.boots()
    ok.gloves(arm_ob, 1.14, (1.18, 1.24), 1.14)
    fc.hand_gear("L")
    ok.assemble(arm_ob, bones, "ace", work, out, (11000, 3000, 998), TINY, FAR, keep_culled=("body_low_leg", "body_low_arm"))


main()
