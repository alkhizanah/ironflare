import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Matrix, Vector

import opkit as ok
import opgear as og
import opfacet as fc
from opkit import OCT, X, Y, Z, box, lerp, noise, oval, pad, pipe, surface, table, tree_of, tube
from opgear import HEAD

TORSO = (
    (0.975, 0.150, 0.112, 0.118),
    (1.030, 0.148, 0.116, 0.118),
    (1.095, 0.144, 0.112, 0.114),
    (1.170, 0.158, 0.122, 0.120),
    (1.245, 0.178, 0.134, 0.128),
    (1.320, 0.196, 0.140, 0.134),
    (1.390, 0.204, 0.130, 0.134),
    (1.445, 0.186, 0.106, 0.116),
    (1.480, 0.130, 0.086, 0.096),
    (1.499, 0.072, 0.066, 0.074),
)

JACKET = (
    (1.100, 0.168, 0.134, 0.134, 3),
    (1.150, 0.172, 0.138, 0.136, 3),
    (1.240, 0.200, 0.156, 0.148, 3),
    (1.320, 0.218, 0.164, 0.156, 3),
    (1.395, 0.224, 0.152, 0.154, 4),
    (1.448, 0.206, 0.126, 0.138, 5),
    (1.490, 0.150, 0.100, 0.118, 6),
)


def jacket(trunk):
    fc.wrap_shell("jacket", JACKET, "trunk", 18, 43, 0.005, 0.014)
    rows4 = [(r[0], r[1], r[2], r[3]) for r in JACKET]
    collar = ((1.458, 0.136, 0.110, 0.124, 5), (1.502, 0.108, 0.098, 0.114, 5), (1.534, 0.088, 0.084, 0.100, 7))
    fc.wrap_shell("jcollar", collar, "trunk", 16, 61, 0.002, 0.022, back=True)
    path = []

    for z in (0.990, 1.060, 1.150, 1.240, 1.330, 1.420, 1.492):
        rf = table([(r[0], r[2]) for r in JACKET], z)[0] if z >= 1.10 else table([(r[0], r[2]) for r in TORSO], z)[0]
        path.append(((0.0, 0.012 - rf - (0.020 if z >= 1.10 else 0.006), z), (0.0, -1.0, 0.12)))

    og.strap_run("zip", path, 0.018, 0.007, "trunk")
    box("zip_pull", (0.014, 0.010, 0.044), (0.010, path[-2][0][1] - 0.012, 1.396), "trunk", 0.003, pitch=math.radians(-18))

    for side, sx in (("L", 1.0), ("R", -1.0)):
        hem = []

        for angle in (10, 40, 75, 110, 145, 172):
            a = math.radians(angle)
            rx, rf, rb = table(rows4, 1.112)
            ry = rf if math.cos(a) > 0 else rb
            n = Vector((sx * math.sin(a), -math.cos(a), 0))
            hem.append(((sx * math.sin(a) * (rx + 0.012), 0.012 - math.cos(a) * (ry + 0.012), 1.114), tuple(n)))

        og.strap_run("jhem" + side, hem, 0.030, 0.010, "trunk")

        def chest(u, v, sx=sx):
            x = lerp(0.020, 0.168, (u + 1) / 2)
            low = lerp(1.188, 1.228, min(x / 0.062, 1.0)) if x < 0.062 else lerp(1.228, 1.328, (x - 0.062) / 0.106)
            z = lerp(low, 1.440 - 0.08 * x, v)
            p, n = ok.vest_point(rows4, math.asin(max(min(x / 0.226, 1), -1)) * 1.12, z, 0.014)

            return (p.x * sx, p.y, z), (n.x * sx, n.y, 0.1)

        og.panel_grid("chestplate" + side, chest if sx > 0 else (lambda u, v, f=chest: f(-u, v)), 4, 3, 0.010, "trunk", 34, 0.006)


def strap(trunk):
    front = []

    for x, z in ((0.108, 1.490), (0.112, 1.436), (0.076, 1.366), (0.032, 1.296), (-0.016, 1.226), (-0.064, 1.156), (-0.108, 1.088), (-0.138, 1.020), (-0.150, 0.986)):
        rx, rf = table([(r[0], r[1], r[2]) for r in JACKET], max(z, 1.10))[0:2]
        th = math.asin(max(min(x / rx, 0.97), -0.97))
        y = 0.012 - math.cos(th) * rf - (0.036 if z >= 1.10 else 0.028)
        front.append(((x, y if z < 1.47 else -0.108, z), (x * 1.6, -1.0, 0.25 if z > 1.44 else 0.0)))

    og.strap_run("strap", front, 0.058, 0.016, "trunk")
    back = []

    for x, z in ((0.108, 1.490), (0.118, 1.440), (0.092, 1.366), (0.046, 1.286), (-0.010, 1.206), (-0.062, 1.132), (-0.112, 1.056), (-0.142, 1.004)):
        rx, rb = table([(r[0], r[1], r[3]) for r in JACKET], max(z, 1.10))[0:2]
        th = math.asin(max(min(x / rx, 0.97), -0.97))
        back.append(((x, 0.012 + math.cos(th) * rb + (0.028 if z >= 1.10 else 0.020) if z < 1.47 else 0.108, z), (x * 1.6, 1.0, 0.2 if z > 1.44 else 0.0)))

    og.strap_run("strapback", back, 0.054, 0.014, "trunk")
    box("sbuckle", (0.064, 0.026, 0.052), (front[3][0][0], front[3][0][1] - 0.018, front[3][0][2]), "trunk", 0.009, roll=math.radians(-36))
    fc.block("sbuckle_bar", (0.026, 0.016, 0.030), (front[3][0][0], front[3][0][1] - 0.034, front[3][0][2]), "trunk")
    fc.block("sclip", (0.052, 0.020, 0.034), (front[5][0][0], front[5][0][1] - 0.016, front[5][0][2]), "trunk")
    j = front[2][0]
    fc.chunk_pouch("spouch", (0.052, 0.030, 0.078), (j[0] - 0.012, j[1] - 0.022, j[2] - 0.014), 0.24, "trunk", True, False)


def arm_gear(arm):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(arm[side])
        og.arm_patch("shcup" + side, tree, sx, (0.158, 0.196, 0.244, 0.296), (-92, -58, -24, 10, 44, 78), "body_gear", 1.441, 0.064, 0.002, 0.020, 34, 0.012, 0.012, 0.100)
        og.arm_patch("shbadge" + side, tree, sx, (0.206, 0.236, 0.262), (-12, 14, 40), "body_gear", 1.441, 0.064, 0.026, 0.010, 34, 0.006, 0.004, 0.100)
        og.ring_arm("armband" + side, tree, sx, 0.356, 0.410, 11, "body_gear", 0.002, 0.012, 0.064, 1.437, 0.07, 34)
        centre = Vector((sx * 0.468, 0.064, 1.437))
        shape = [(w * 0.66, u * 0.76) for u, w in OCT]
        pad("elbow" + side, tree, centre, Y, Z, shape, ((-0.012, 1.1, 1.1), (0.014, 1.0, 1.0), (0.034, 0.64, 0.68)), f"rigid:DEF-forearm.{side}", 0.7)
        bone = f"rigid:DEF-forearm.{side}"
        og.arm_patch("forearm" + side, tree, sx, (0.494, 0.536, 0.590, 0.640), (-62, -30, 0, 32, 64), bone, 1.440, 0.064, 0.003, 0.018, 34, 0.010, 0.010, 0.080)
        og.arm_patch("forerib" + side, tree, sx, (0.520, 0.566, 0.612), (-14, 14), bone, 1.440, 0.064, 0.024, 0.010, 34, 0.006, 0.004, 0.080)
        og.ring_arm("wristcuff" + side, tree, sx, 0.640, 0.664, 10, "body_gear", 0.002, 0.012, 0.064, 1.438, 0.05, 36)


def head():
    ok.head(og.HEAD_SKULL, og.HEAD_MASK)
    rows = ((1.712, 0.130, 0.140, 0.146, 0.010), (1.742, 0.134, 0.144, 0.152, 0.012), (1.782, 0.126, 0.134, 0.146, 0.012), (1.818, 0.108, 0.114, 0.128, 0.014), (1.846, 0.076, 0.080, 0.094, 0.016), (1.862, 0.034, 0.036, 0.044, 0.016))
    rings = []

    for k, (z, rx, rf, rb, cy) in enumerate(rows):
        ring = oval(0.0, cy, z, rx, rf, rb, 16, 2.2, 0.5 * (k % 2))

        for i, p in enumerate(ring):
            c = math.cos(math.tau * (i + 0.5 * (k % 2)) / 16)
            p.z += (0.012 * max(c, 0) - 0.050 * max(-c, 0) ** 0.9) * (1.0 if k == 0 else 0.45 if k == 1 else 0.0)

        rings.append(ring)

    under = [Vector((v.x * 0.9, 0.012 + (v.y - 0.012) * 0.9, v.z + 0.010)) for v in rings[0]]
    fc.loft("helmet", [under] + rings, HEAD, False, True, 40, 5, True)


    og.arc_band("helmetbrim", lambda th: (1.718 + 0.008 * math.cos(th), 1.738 + 0.008 * math.cos(th), 0.136, 0.152), HEAD, 14, -88, 88, 0.010, 36, 0.93)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        c = (0.0, 0.016, 1.668)
        og.lathe_x("cup" + side, c, sx, ((0.102, 1.0), (0.126, 1.06), (0.146, 0.96), (0.152, 0.70)), og.ngon(12, 0.052, 0.058), HEAD)
        og.lathe_x("cupring" + side, c, sx, ((0.150, 1.0), (0.160, 0.88), (0.162, 0.56)), og.ngon(10, 0.030, 0.032), HEAD, 24, False, True)
        box("rail" + side, (0.014, 0.080, 0.020), (sx * 0.132, -0.040, 1.730), HEAD, 0.005, pitch=math.radians(8))
        box("strap_chin" + side, (0.016, 0.026, 0.082), (sx * 0.104, -0.030, 1.620), HEAD, 0.005, pitch=math.radians(-22))

    fc.goggle("gog_", ((1.650, 0.124, 0.152), (1.668, 0.132, 0.164), (1.696, 0.133, 0.162), (1.716, 0.124, 0.146)), 70, True, 1.050)
    guard = (
        (1.652, 66, 0.108, 0.150, 0.010),
        (1.624, 70, 0.112, 0.162, 0.012),
        (1.592, 64, 0.100, 0.150, 0.008),
        (1.564, 44, 0.076, 0.118, 0.004),
    )
    grid = []

    for j, (z, spread, rx, ry, nose) in enumerate(guard):
        line = []

        for i in range(9):
            u = -1 + i / 4
            a = math.radians(u * spread)
            ridge = nose * max(0.0, 1 - abs(a) / 0.5)
            line.append(((math.sin(a) * rx, 0.006 - math.cos(a) * (ry + ridge), z), (math.sin(a), -math.cos(a), -0.1 * j)))

        grid.append(line)

    fc.cloth_patch("faceguard", grid, HEAD, 91, 0.002, 0.010)
    box("guardvent", (0.050, 0.012, 0.026), (0.0, -0.170, 1.600), HEAD, 0.005, pitch=math.radians(-12))


TINY = ("bootlace", "buckle_bar", "slide_end", "tread", "legbar", "gtab", "thenar", "knuckle", "wristtab", "handpatch", "sbuckle_bar", "sclip", "zip_pull", "beltpouch0_snap", "beltpouch1_snap", "beltpouch2_snap", "beltpouch3_snap", "beltpouch4_snap", "gcuff", "lod2_mitt", "beltloop", "holster_clip", "boottongue", "rail", "gog_arm")
FAR = TINY + ("beltpouch0_tab", "beltpouch1_tab", "beltpouch2_tab", "beltpouch3_tab", "beltpouch4_tab", "kneeplate", "finger", "thumb", "palm", "body_low_collar", "forerib", "shbadge", "strap_chin", "cupring", "gog_low", "legbuckle", "wriststrap", "handpad", "hanger", "guardvent")


def main():
    work, out = ok.paths("apex")
    arm_ob, bones = ok.start()
    leg = fc.legs(fc.LEG, 11, 0.0075, 0.016, 0.97, 37)
    trunk = fc.torso(TORSO, 15, 0.005, 0.010, 39)
    pelvis = fc.pelvis()
    ok.collar(fc.COLLAR, 13, 12)
    arm = fc.sleeves(fc.SLEEVE, 11, 0.0018, 0.003, 41, 0.97)
    chest = tree_of(trunk)
    jacket(chest)
    strap(chest)
    arm_gear(arm)
    waist = tree_of(trunk, pelvis)
    fc.belt(waist)
    fc.belt_pouches(waist, (("beltpouch0", 58, (0.084, 0.056, 0.112), 0.936), ("beltpouch1", -46, (0.088, 0.058, 0.108), 0.930), ("beltpouch2", 150, (0.080, 0.050, 0.086), 0.950), ("beltpouch3", 180, (0.086, 0.052, 0.080), 0.952), ("beltpouch4", -150, (0.080, 0.050, 0.086), 0.950)))
    fc.holster(leg, "R", -1.0, 0.752)
    fc.knees(leg, 0.508, 1.14)
    head()
    fc.boots()
    ok.gloves(arm_ob, 1.14, (1.18, 1.24), 1.14)
    fc.hand_gear("L")
    ok.assemble(arm_ob, bones, "apex", work, out, (11000, 3000, 998), TINY, FAR, keep_culled=("body_low_leg", "body_low_arm", "body_low_collar", "jcollar"))


main()
