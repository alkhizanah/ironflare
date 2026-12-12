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


def body():
    leg = of.legs(g.apart(of.LEG, 1.04), n=10, swell=1.04)
    t = of.torso()
    p = of.pelvis()
    ok.collar(of.COLLAR)
    arm = of.sleeves(n=10, swell=1.12)

    return leg, t, p, arm


def on(table, angle, z, extra):
    return g.boxy(table, math.radians(angle), z, extra, 0.8)


def chest():
    of.carrier()

    for k, (angle, z, size) in enumerate(((-34, 1.325, (0.088, 0.054, 0.126)), (36, 1.338, (0.08, 0.048, 0.092)), (34, 1.238, (0.092, 0.05, 0.078)))):
        p = on(of.CARRIER, angle, z, 0.052)
        of.chunk_pouch(f"upper{k}", size, p, math.radians(angle * 0.78), "trunk")

    for k, angle in enumerate((-30, -3, 25)):
        p = on(of.CARRIER, angle, 1.122, 0.056)
        of.chunk_pouch(f"magp{k}", (0.082, 0.056, 0.128), p, math.radians(angle * 0.8), "trunk")

    for side, sx in SIDES:
        p = on(of.CARRIER, sx * 76, 1.14, 0.03)
        of.chunk_pouch("side" + side, (0.082, 0.05, 0.118), p, sx * math.radians(74), "trunk", True, False)
        route = []

        for angle, z in ((sx * 34, 1.398), (sx * 20, 1.345), (0, 1.292), (-sx * 18, 1.238), (-sx * 32, 1.19)):
            route.append((on(of.CARRIER, angle, z, 0.042 + (0.006 if side == "L" else 0.0)), 0.028))

        ok.flat("xstrap" + side, route, "trunk", 0.012, Z)

    p = on(of.CARRIER, 2, 1.292, 0.058)
    ok.box("xbuckle", (0.042, 0.018, 0.042), p, "trunk", 0.007, pitch=math.radians(0), roll=math.radians(45))
    ok.box("radio", (0.052, 0.04, 0.09), on(of.CARRIER, -38, 1.392, 0.07), "trunk", 0.008, yaw=math.radians(-30))


def pack():
    ok.box("pack", (0.29, 0.12, 0.33), (0.0, 0.252, 1.262), CHEST, 0.044, taper=0.88)
    ok.box("pack_pocket", (0.22, 0.056, 0.16), (0.0, 0.325, 1.19), CHEST, 0.024, taper=0.94)
    ok.box("pack_flap", (0.226, 0.062, 0.056), (0.0, 0.322, 1.286), CHEST, 0.018)
    ok.box("lumbar", (0.2, 0.074, 0.088), (0.0, 0.222, 1.07), "trunk", 0.026)

    for side, sx in SIDES:
        ok.box("pack_side" + side, (0.062, 0.088, 0.19), (sx * 0.168, 0.244, 1.22), CHEST, 0.022)
        ok.flat("pack_strap" + side, [((sx * 0.09, 0.318, 1.41), 0.032), ((sx * 0.092, 0.34, 1.30), 0.032), ((sx * 0.09, 0.356, 1.2), 0.032), ((sx * 0.088, 0.33, 1.11), 0.03)], CHEST, 0.012)
        ok.box("pack_clip" + side, (0.044, 0.018, 0.03), (sx * 0.09, 0.366, 1.245), CHEST, 0.006)


def shoulders(arm):
    for side, sx in SIDES:
        tree = ok.tree_of(arm[side])

        for k, (x0, x1, gap, a0, a1) in enumerate(((0.152, 0.22, 0.015, -46, 88), (0.2, 0.27, 0.01, -56, 92), (0.25, 0.322, 0.004, -62, 84))):
            og.arm_patch(f"shplate{side}{k}", tree, sx, (x0 + 0.022, (x0 + x1) / 2 + 0.018, x1 + 0.014), tuple(ok.lerp(a0, a1, i / 5) for i in range(6)), "body_gear", gap=gap, thick=0.022, sharp=28, inset=0.012)

        bone = f"rigid:DEF-forearm.{side}"
        shape = [(w * 0.9, u * 0.95) for u, w in of.HEX]
        ok.pad("elbowpad" + side, tree, Vector((sx * 0.468, 0.064, 1.437)), Y, Z, shape, ((-0.014, 1.0, 1.0), (0.022, 0.96, 0.96), (0.044, 0.62, 0.66)), bone, 0.6)
        og.arm_patch("armguard" + side, tree, sx, (0.49, 0.535, 0.582), tuple(ok.lerp(-100, 70, i / 6) for i in range(7)), bone, gap=0.004, thick=0.02, sharp=28, inset=0.01)
        og.ring_arm("elbowstrap" + side, tree, sx, 0.448, 0.478, 10, bone, 0.004, 0.01)
        og.ring_arm("wristcuff" + side, tree, sx, 0.648, 0.69, 11, bone, 0.002, 0.016)
        og.ring_arm("wristband" + side, tree, sx, 0.658, 0.674, 11, bone, 0.018, 0.006)


def waist(tree):
    of.belt(tree, "body_gear", 0.968, 0.024)
    of.belt_pouches(tree, (("beltpouch", -34, (0.092, 0.066, 0.12), 0.952), ("beltpouchb", -62, (0.082, 0.062, 0.11), 0.948), ("beltpouchc", 46, (0.084, 0.058, 0.104), 0.952), ("beltpouchd", 142, (0.11, 0.07, 0.11), 0.948), ("beltpouche", 214, (0.12, 0.07, 0.116), 0.948), ("beltpouchf", 78, (0.062, 0.046, 0.09), 0.958)))


SCARF = (
    (0.098, 0.108, 0.098, 1.484, 1.490, 1.498, 0.0, 0.0),
    (0.106, 0.124, 0.108, 1.522, 1.532, 1.540, 0.0, 0.0),
    (0.128, 0.152, 0.130, 1.538, 1.550, 1.556, 0.0, 0.3),
    (0.154, 0.186, 0.158, 1.522, 1.540, 1.544, 0.0, 0.8),
    (0.152, 0.184, 0.158, 1.500, 1.518, 1.522, 0.0, 1.0),
    (0.174, 0.222, 0.196, 1.488, 1.508, 1.506, 0.0, 1.0),
    (0.180, 0.236, 0.212, 1.458, 1.480, 1.476, 0.2, 0.9),
    (0.168, 0.222, 0.206, 1.440, 1.462, 1.462, 0.5, 0.55),
    (0.172, 0.232, 0.204, 1.386, 1.448, 1.448, 1.0, 0.45),
    (0.162, 0.220, 0.156, 1.320, 1.428, 1.416, 1.0, 0.25),
    (0.136, 0.172, 0.136, 1.332, 1.430, 1.424, 1.0, 0.0),
    (0.118, 0.134, 0.128, 1.420, 1.448, 1.456, 0.4, 0.0),
)


SLANT = (0.0, 0.0, -0.004, -0.007, 0.012, 0.024, 0.02, 0.01, 0.0, 0.0, 0.0, 0.0)


def scarf(n=24):
    rings = []

    for i in range(n + 1):
        th = math.tau * ((i % n) + 0.4) / n
        sn, cs = math.sin(th), math.cos(th)
        wf, wb = max(cs, 0.0) ** 2, max(-cs, 0.0) ** 2
        turn = math.atan2(sn, cs)
        open_front = max(1.0 - abs(turn - 0.16) / 1.05, 0.0)
        ring = []

        for k, (rx, rf, rb, zf, zs, zb, drape, fold) in enumerate(SCARF):
            if drape:
                low = min(abs(turn - 0.16) / 0.95, 1.0) ** 0.85
                zf = ok.lerp(zf, zs, low * drape)

            z = zf * wf + zb * wb + zs * (1.0 - wf - wb)
            swell = 1.0 + fold * (0.048 * math.sin(3 * th + 1.35 * k + 0.6) + 0.022 * math.sin(5 * th - 0.9 * k))
            z += SLANT[k] * math.sin(th + 0.25) + fold * 0.006 * math.sin(4 * th - 0.85 * k)
            ry = rf if cs > 0 else rb
            point = Vector((ok.spow(sn, 0.9) * rx * swell, 0.012 - ok.spow(cs, 0.9) * ry * swell, z))

            if drape and cs > 0 and z < 1.47:
                extra = (0.092, 0.086, 0.036, 0.012)[min(max(k - 7, 0), 3)] if k < 11 else 0.008
                chest = on(of.CARRIER, math.degrees(th), z, extra * swell + 0.012 * open_front * (extra > 0.05))
                point = point.lerp(chest, min(wf * 1.7, 1.0) * drape)

            ring.append(point)

        rings.append(ring)

    ob = ok.tube("scarf", rings, [0] * len(rings), "trunk", False, False, True, 34)
    mesh = ob.data
    middle = [sum(r, Vector()) / len(r) for r in rings]
    out = 0.0

    for poly in mesh.polygons:
        c = poly.center
        j = min(range(n), key=lambda q: (middle[q] - c).length)
        out += poly.normal.dot(c - middle[j]) * poly.area

    if out < 0:
        mesh.flip_normals()


def flatten_straps():
    for o in ok.PARTS:
        if not o.name.startswith(("strapL", "strapR", "strappad")):
            continue

        for v in o.data.vertices:
            if v.co.z > 1.44:
                v.co.z = 1.44 + (v.co.z - 1.44) * 0.45


def legs_gear(leg):
    of.holster(leg, "R", -1.0, 0.752)
    of.leg_rig(leg, "L", 1.0, 0.74, 2)
    of.knees(leg, 0.505, 1.12)


def head():
    skull = ((1.556, 0.042, 0.050, 0.054), (1.590, 0.074, 0.080, 0.086), (1.642, 0.096, 0.096, 0.100), (1.700, 0.100, 0.102, 0.106), (1.748, 0.088, 0.088, 0.098), (1.776, 0.050, 0.050, 0.060))
    mask = ((1.668, 0.108, 0.114, 0.0), (1.646, 0.112, 0.130, 0.020), (1.616, 0.106, 0.132, 0.022), (1.588, 0.090, 0.122, 0.014), (1.564, 0.066, 0.100, 0.008), (1.553, 0.036, 0.068, 0.0))
    ok.head(skull, mask, 9, 104)
    visor = ((1.652, 0.108, 0.120), (1.664, 0.119, 0.136), (1.694, 0.122, 0.143), (1.718, 0.117, 0.132), (1.728, 0.106, 0.112))
    s.arc("visor", visor, 8, 74, HEAD, sharp=48)
    z, rx, ry = visor[0]
    pts = [(Vector((math.sin(a) * (rx + 0.008), 0.006 - math.cos(a) * (ry + 0.012) - 0.0, z - 0.002 - 0.012 * max(0.0, 1 - abs(a) / 0.5) * -1)), 0.008) for a in (math.radians(ok.lerp(-80, 80, i / 10)) for i in range(11))]
    ok.pipe("gog_low", pts, HEAD, 5)
    ok.box("mask_ridge", (0.056, 0.03, 0.036), (0.0, -0.14, 1.607), HEAD, 0.012, pitch=math.radians(14), taper=0.7)
    ok.box("mask_chin", (0.048, 0.026, 0.024), (0.0, -0.121, 1.573), HEAD, 0.009, pitch=math.radians(24))

    for side, sx in SIDES:
        s.lathe("mask_vent" + side, (sx * 0.066, -0.098, 1.607), (sx * 0.62, -0.78, 0.0), ((0.0, 0.026), (0.018, 0.025), (0.024, 0.017), (0.02, 0.008)), 8, HEAD, False, True, sharp=28)

    rim = lambda th: 1.716 + 0.016 * max(math.cos(th), 0) - 0.034 * max(-math.cos(th), 0) ** 0.8 + 0.016 * abs(math.sin(th)) ** 4
    g.helmet("helm", (0.136, 0.154, 0.146), rim, 14)

    for side, sx in SIDES:
        s.lathe("helm_cup" + side, (sx * 0.096, 0.014, 1.662), X * sx, ((0.0, 0.05), (0.022, 0.058), (0.046, 0.056), (0.06, 0.044), (0.066, 0.022)), 7, HEAD, True, True, (1.0, 0.9), sharp=26)
        ok.box("helm_cupplate" + side, (0.014, 0.05, 0.036), (sx * 0.164, 0.016, 1.662), HEAD, 0.006)
        ok.box("helm_band" + side, (0.018, 0.024, 0.07), (sx * 0.132, 0.014, 1.722), HEAD, 0.006)
        ok.box("helm_rail" + side, (0.018, 0.092, 0.026), (sx * 0.132, -0.044, 1.746), HEAD, 0.006, pitch=math.radians(10))
        ok.box("helm_clip" + side, (0.014, 0.03, 0.03), (sx * 0.118, 0.072, 1.74), HEAD, 0.005, yaw=sx * math.radians(24))
        ok.pipe("helm_strap" + side, [((sx * 0.118, -0.03, 1.636), 0.0105), ((sx * 0.092, -0.074, 1.59), 0.0105), ((sx * 0.036, -0.11, 1.566), 0.0105)], HEAD, 4)

    ok.box("helm_shroud", (0.056, 0.02, 0.038), (0, -0.152, 1.768), HEAD, 0.007, pitch=math.radians(-26))
    ok.box("helm_mount", (0.034, 0.022, 0.022), (0, -0.165, 1.776), HEAD, 0.005, pitch=math.radians(-26))
    ok.box("helm_top", (0.07, 0.082, 0.012), (0, 0.03, 1.818), HEAD, 0.005, pitch=math.radians(-12))
    ok.box("helm_counter", (0.084, 0.03, 0.05), (0, 0.142, 1.722), HEAD, 0.012, pitch=math.radians(18))


TINY = ("buckle_bar", "bootlace", "boottongue", "thenar", "knuckle", "gtab", "gcuff", "lod2_mitt", "wristtab", "handpatch", "beltloop", "xbuckle", "pack_clip", "helm_clip", "helm_mount", "helm_strap", "mask_chin", "tread", "upper0_snap", "upper1_snap", "upper2_snap", "magp0_snap", "magp1_snap", "magp2_snap", "beltpouch_snap", "beltpouchb_snap", "beltpouchc_snap", "beltpouchd_snap", "beltpouche_snap", "beltpouchf_snap", "legpouch0_snap", "legpouch1_snap", "wristband")
FAR = TINY + ("finger", "thumb", "palm", "body_low_collar", "bootcollar", "toecap", "heelcup", "strappad", "strapbuckle", "legbar", "legbuckle", "kneestrap", "kneeplate", "elbowstrap", "mask_vent", "helm_cupplate", "helm_rail", "helm_shroud", "helm_top", "upper0_tab", "upper1_tab", "upper2_tab", "magp0_tab", "magp1_tab", "magp2_tab", "beltpouch_tab", "beltpouchb_tab", "beltpouchc_tab", "beltpouchd_tab", "beltpouche_tab", "beltpouchf", "legpouch0_tab", "legpouch1_tab", "holster_clip", "handpad", "wriststrap", "pack_strap", "radio", "hanger", "cummer")


def main():
    work, out = ok.paths("vagrant")
    arm_ob, bones = ok.start()
    leg, t, p, arm = body()
    tree = ok.tree_of(t, p)
    chest()
    pack()
    shoulders(arm)
    waist(tree)
    scarf()
    flatten_straps()
    legs_gear(leg)
    of.boots()
    head()
    ok.gloves(arm_ob, 1.14, (1.18, 1.26), 1.16)
    of.hand_gear(wrist=False)
    g.prune(("tread", "legbar", "mask_vent", "helm_clip", "pack_clip", "beltloop", "wristband", "elbowstrap", "kneeplate", "beltpouchf", "helm_band", "handpatch"), ("_snap",))
    g.pin_straps()
    ok.assemble(arm_ob, bones, "vagrant", work, out, (11000, 3000, 1000), TINY, FAR, keep1=("gcuff",), keep_culled=("body_low_leg", "body_low_arm", "scarf"))


main()
