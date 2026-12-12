import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Matrix, Vector

import opkit as ok
import opgear as og
import opfacet as fc
from opkit import X, Y, Z, box, lerp, noise, oval, pipe, surface, table, tree_of, tube
from opgear import HEAD

ARM = (
    (0.118, 0.064, 0.064, 0.064, 0.064),
    (0.166, 0.096, 0.096, 0.096, 0.090),
    (0.218, 0.102, 0.102, 0.100, 0.100),
    (0.282, 0.090, 0.092, 0.088, 0.094),
    (0.346, 0.080, 0.084, 0.078, 0.088),
    (0.402, 0.076, 0.082, 0.074, 0.086),
    (0.430, 0.070, 0.090, 0.076, 0.086),
    (0.449, 0.056, 0.078, 0.064, 0.068),
    (0.468, 0.062, 0.094, 0.076, 0.082),
    (0.488, 0.056, 0.080, 0.066, 0.070),
    (0.528, 0.078, 0.086, 0.080, 0.088),
    (0.548, 0.054, 0.054, 0.052, 0.058),
    (0.600, 0.055, 0.055, 0.052, 0.058),
    (0.646, 0.047, 0.047, 0.046, 0.050),
    (0.656, 0.058, 0.058, 0.056, 0.060),
    (0.704, 0.054, 0.054, 0.051, 0.053),
    (0.722, 0.040, 0.040, 0.036, 0.036),
)

TORSO = (
    (0.975, 0.154, 0.116, 0.120),
    (1.030, 0.166, 0.128, 0.128),
    (1.095, 0.154, 0.120, 0.120),
    (1.170, 0.162, 0.124, 0.122),
    (1.245, 0.176, 0.132, 0.128),
    (1.320, 0.192, 0.136, 0.132),
    (1.390, 0.196, 0.126, 0.130),
    (1.445, 0.178, 0.102, 0.112),
    (1.480, 0.126, 0.084, 0.094),
    (1.499, 0.072, 0.066, 0.074),
)

JACKET = (
    (1.058, 0.190, 0.150, 0.152, 30),
    (1.130, 0.188, 0.150, 0.150, 28),
    (1.215, 0.202, 0.160, 0.154, 25),
    (1.300, 0.220, 0.166, 0.162, 22),
    (1.385, 0.226, 0.158, 0.160, 24),
    (1.450, 0.204, 0.128, 0.144, 34),
    (1.492, 0.152, 0.104, 0.124, 46),
)


def jacket():
    fc.wrap_shell("jacket", JACKET, "trunk", 18, 43, 0.007, 0.020)
    edge_rows = []

    for side, sx in (("L", 1.0), ("R", -1.0)):
        rows = []

        for z, w0, w1, push in ((1.516, 0.058, 0.136, 0.008), (1.464, 0.072, 0.176, 0.024), (1.402, 0.068, 0.182, 0.032), (1.344, 0.062, 0.138, 0.022), (1.268, 0.054, 0.076, 0.006)):
            line = []

            for k in range(4):
                x = lerp(w0, w1, k / 3)
                th = math.asin(max(min(x / table([(r[0], r[1]) for r in JACKET], min(z, 1.49))[0], 0.99), -0.99))
                rf = table([(r[0], r[2]) for r in JACKET], min(z, 1.49))[0]
                y = 0.012 - math.cos(th) * (rf + 0.014 + push * (1.0 if k in (1, 2) else 0.4))
                line.append(((sx * x, y, z), (sx * 0.4, -1.0, 0.1)))

            rows.append(line if sx > 0 else line[::-1])

        fc.cloth_patch("lapel" + side, rows, "trunk", 51 + int(sx), 0.004, 0.012)
        path = []

        for z in (1.064, 1.140, 1.220, 1.280):
            rx, rf = table([(r[0], r[1], r[2]) for r in JACKET], z)[0:2]
            gap = math.radians(table([(r[0], r[4]) for r in JACKET], z)[0] + 3)
            path.append(((sx * math.sin(gap) * (rx + 0.018), 0.012 - math.cos(gap) * (rf + 0.020), z), (sx * math.sin(gap), -math.cos(gap), 0.0)))

        og.strap_run("jzip" + side, path, 0.020, 0.008, "trunk")
        x, z = sx * 0.122, 1.300
        p, n = ok.vest_point([(r[0], r[1], r[2], r[3]) for r in JACKET], math.asin(x / 0.222) * 1.1, z, 0.022)
        yaw = math.atan2(n.x, -n.y) * 0.75
        fc.chunk_pouch("chestpocket" + side, (0.092, 0.030, 0.094), (x, p.y - 0.008, z - 0.004), yaw, "trunk", True, False)
        fc.block("pocketsnap" + side, (0.018, 0.012, 0.018), (x + sx * 0.004, p.y - 0.032, z + 0.028), "trunk", yaw)
        p, n = ok.vest_point([(r[0], r[1], r[2], r[3]) for r in JACKET], math.asin(sx * 0.14 / 0.2) * 1.0, 1.145, 0.020)
        fc.chunk_pouch("lowpocket" + side, (0.080, 0.024, 0.066), (sx * 0.136, p.y - 0.004, 1.140), math.atan2(n.x, -n.y) * 0.75, "trunk", True, False)
        og.ring_arm("rollcuff" + side, tree_of(ARMS[side]), sx, 0.508, 0.550, 11, "body_gear", 0.001, 0.012, 0.064, 1.437, 0.06, 36)
        og.ring_arm("rolledge" + side, tree_of(ARMS[side]), sx, 0.538, 0.558, 11, "body_gear", 0.008, 0.006, 0.064, 1.437, 0.06, 36)

    og.arm_patch("shoulderpatch", tree_of(ARMS["R"]), -1.0, (0.232, 0.266, 0.300), (6, 32, 58), "body_gear", 1.441, 0.064, 0.002, 0.012, 36, 0.008, 0.004)
    og.arm_patch("shoulderflap", tree_of(ARMS["L"]), 1.0, (0.176, 0.220, 0.264), (-40, -8, 24, 56), "body_gear", 1.441, 0.064, 0.002, 0.010, 36, 0.008, 0.004)
    collar = ((1.462, 0.150, 0.110, 0.132, 62), (1.505, 0.132, 0.104, 0.130, 58), (1.532, 0.110, 0.090, 0.118, 62))
    fc.wrap_shell("jcollar", collar, "trunk", 14, 61, 0.004, 0.014)


ARMS = {}


def hoodie():
    path = []

    for z in (1.030, 1.100, 1.180, 1.260, 1.340, 1.420):
        rf = table([(r[0], r[2]) for r in TORSO], z)[0]
        path.append(((0.0, 0.012 - rf - 0.006, z), (0.0, -1.0, 0.12)))

    og.strap_run("hzip", path, 0.014, 0.005, "trunk")
    box("hpocket", (0.196, 0.026, 0.092), (0.0, -0.124, 1.074), "trunk", 0.012, taper=1.16)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        pipe("cord" + side, (((sx * 0.028, -0.150, 1.440), 0.008), ((sx * 0.036, -0.158, 1.368), 0.008), ((sx * 0.040, -0.156, 1.292), 0.008)), "trunk", 4)
        box("aglet" + side, (0.017, 0.017, 0.040), (sx * 0.040, -0.158, 1.270), "trunk", 0.004)


def hood():
    rows = (
        (1.556, 0.114, 0.104, 0.114, 76),
        (1.614, 0.132, 0.134, 0.140, 66),
        (1.690, 0.138, 0.158, 0.154, 60),
        (1.758, 0.132, 0.176, 0.158, 52),
        (1.812, 0.108, 0.172, 0.146, 34),
        (1.850, 0.072, 0.136, 0.122, 0),
        (1.872, 0.032, 0.078, 0.088, 0),
    )
    fc.wrap_shell("hood", rows, HEAD, 16, 67, 0.006, 0.014, 0.016, 2.1, back=True)
    top = [Vector((0.034 * math.sin(math.tau * i / 10), 0.016 - 0.078 * math.cos(math.tau * i / 10) if math.cos(math.tau * i / 10) > 0 else 0.016 - 0.088 * math.cos(math.tau * i / 10), 1.870)) for i in range(10)]
    tip = [Vector((0.006 * math.sin(math.tau * i / 10), -0.030 - 0.010 * math.cos(math.tau * i / 10), 1.896)) for i in range(10)]
    tube("hoodtip", [top, tip], [0, 0], HEAD, False, True, True, 34)
    edge = []

    for z, rx, rf, rb, gap in rows[:-2]:
        a = math.radians(gap)
        edge.append(Vector((math.sin(a) * (rx + 0.003), 0.016 - math.cos(a) * (rf + 0.004), z)))

    ring = [(p, 0.013) for p in edge] + [(Vector((0.030, 0.016 - 0.148, 1.833)), 0.013), (Vector((0.0, 0.016 - 0.142, 1.848)), 0.013), (Vector((-0.030, 0.016 - 0.148, 1.833)), 0.013)] + [(Vector((-p.x, p.y, p.z)), 0.013) for p in edge[::-1]]
    pipe("hoodrim", ring, HEAD, 5)
    drape = ((1.446, 0.158, 0.104, 0.158, 70), (1.492, 0.146, 0.100, 0.160, 66), (1.530, 0.112, 0.090, 0.136, 70))
    fc.wrap_shell("hooddrape", drape, "trunk", 14, 71, 0.006, 0.016, back=True)


def face():
    shape = (
        (1.556, 34, 0.066, 0.100),
        (1.588, 74, 0.092, 0.128),
        (1.622, 96, 0.108, 0.142),
        (1.652, 104, 0.114, 0.146),
        (1.674, 106, 0.114, 0.138),
        (1.704, 104, 0.112, 0.140),
        (1.738, 96, 0.106, 0.128),
        (1.772, 84, 0.090, 0.108),
    )
    rows = []

    for j, (z, spread, rx, ry) in enumerate(shape):
        line = []

        for i in range(8):
            u = -1 + i / 3.5
            a = math.radians(u * spread)
            ridge = 0.012 * max(0.0, 1 - abs(a) / 0.34) if j in (2, 3) else 0.0
            lift = 0.009 * noise(i, j, 85) if 0 < j < len(shape) - 1 else 0.0
            line.append(((math.sin(a) * rx, 0.006 - math.cos(a) * (ry + ridge), z - 0.012 * (1 - abs(u)) * (j == 0) + lift), (math.sin(a), -math.cos(a), 0.0)))

        rows.append(line)

    fc.cloth_patch("facecloth", rows, HEAD, 83, 0.007, 0.008)
    lower = ((1.554, 40, 0.074, 0.108, 0.000), (1.590, 76, 0.100, 0.140, -0.004), (1.626, 94, 0.116, 0.154, 0.000), (1.668, 100, 0.121, 0.153, 0.012))
    rows = []

    for j, (z, spread, rx, ry, vee) in enumerate(lower):
        line = []

        for i in range(7):
            u = -1 + i / 3
            a = math.radians(u * spread)
            nose = 0.016 * max(0.0, 1 - abs(a) / 0.45) if j >= 2 else 0.0
            line.append(((math.sin(a) * rx, 0.006 - math.cos(a) * (ry + nose), z + vee * max(0.0, 1 - abs(u + 0.2) * 1.8) + (0.040 * u - 0.016) * (j == 3) + (0.018 * u - 0.008) * (j == 2) + 0.005 * noise(i, j, 87) * (0 < j < 3)), (math.sin(a), -math.cos(a), 0.0)))

        rows.append(line)

    fc.cloth_patch("facefold", rows, HEAD, 89, 0.004, 0.007)
    drape = ((1.512, 0.092, -0.118), (1.484, 0.100, -0.160), (1.446, 0.076, -0.180), (1.400, 0.042, -0.184), (1.356, 0.008, -0.176))
    rows = []

    for j, (z, w, y) in enumerate(drape):
        rows.append([((u * w, y + 0.044 * u * u * (1 - j / 6), z + 0.012 * abs(u) * (j > 0)), (u * 0.5, -1.0, 0.15)) for u in (-1.0, -0.5, 0.0, 0.5, 1.0)])

    fc.cloth_patch("facedrape", rows, "trunk", 89, 0.008, 0.012)


TINY = ("bootlace", "buckle_bar", "slide_end", "tread", "legbar", "gtab", "thenar", "knuckle", "wristtab", "handpatch", "pack_clip", "pocketsnap", "aglet", "legpouch0_snap", "legpouch1_snap", "beltpouch0_snap", "beltpouch1_snap", "beltpouch2_snap", "gcuff", "lod2_mitt", "beltloop", "holster_clip", "boottongue")
FAR = TINY + ("legpouch0_tab", "legpouch1_tab", "beltpouch0_tab", "beltpouch1_tab", "beltpouch2_tab", "pack_strap", "kneeplate", "finger", "thumb", "palm", "body_low_collar", "chestpocketL_flap", "chestpocketR_flap", "lowpocket", "cord", "hzip", "jzip", "rolledge", "legbuckle", "wriststrap", "handpad", "hanger")


def main():
    work, out = ok.paths("block")
    arm_ob, bones = ok.start()
    leg = fc.legs()
    trunk = fc.torso(TORSO)
    pelvis = fc.pelvis()
    ok.collar(fc.COLLAR, 13, 12)
    ARMS.update(fc.sleeves(ARM, 11, 0.0022, 0.004, 13))
    jacket()
    hoodie()
    hood()
    ok.head(og.HEAD_SKULL, og.HEAD_MASK)
    face()
    waist = tree_of(trunk, pelvis)
    fc.belt(waist)
    fc.belt_pouches(waist, (("beltpouch0", 80, (0.076, 0.050, 0.100), 0.940), ("beltpouch1", -132, (0.086, 0.052, 0.096), 0.940), ("beltpouch2", 140, (0.096, 0.056, 0.092), 0.945)))
    fc.holster(leg, "R", -1.0, 0.748)
    fc.leg_rig(leg, "L", 1.0, 0.742, 2)
    fc.knees(leg, 0.508, 1.10)
    fc.backpack("trunk", 0.226, 1.262, (0.250, 0.102, 0.300))
    fc.boots()
    ok.gloves(arm_ob, 1.14, (1.18, 1.24), 1.14)
    fc.hand_gear("L")
    ok.assemble(arm_ob, bones, "block", work, out, (11000, 3000, 998), TINY, FAR, keep_culled=("body_low_leg", "body_low_arm", "hood"))


main()
