import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector

import opgear as og
import opkit as ok
import rwm_shapes as w
import vsv_gear as g
import vsv_shapes as s
from vsv_shapes import X, Y, Z

HEAD = "rigid:DEF-head"
CHEST = "rigid:DEF-spine.003"
SEAT_HEIGHTS = (0.5, 0.68, 0.86, 1.0, 1.13)
SEAT_WEIGHTS = ((0.03, 0.24, 0.73), (0.43, 0.24, 0.33), (0.89, 0.03, 0.08), (0.94, 0.03, 0.03), (0.94, 0.03, 0.03))

TORSO = (
    (0.975, 0.170, 0.126, 0.130, 0.0),
    (1.030, 0.168, 0.130, 0.132, 0.5),
    (1.090, 0.172, 0.132, 0.132, 0.0),
    (1.150, 0.176, 0.134, 0.136, 0.0),
    (1.230, 0.194, 0.146, 0.144, 0.0),
    (1.310, 0.212, 0.152, 0.148, 0.0),
    (1.385, 0.220, 0.140, 0.142, 0.0),
    (1.440, 0.196, 0.112, 0.120, 0.0),
    (1.478, 0.126, 0.086, 0.094, 0.0),
    (1.492, 0.072, 0.066, 0.070, 0.0),
)

PELVIS = ((1.015, 0.166, 0.122, 0.128), (0.972, 0.176, 0.124, 0.134), (0.925, 0.184, 0.114, 0.138), (0.878, 0.144, 0.098, 0.120), (0.840, 0.082, 0.066, 0.086), (0.815, 0.030, 0.038, 0.046))

VEST = (
    (1.080, 0.188, 0.150, 0.152),
    (1.150, 0.190, 0.158, 0.156),
    (1.240, 0.210, 0.170, 0.160),
    (1.330, 0.224, 0.172, 0.160),
    (1.400, 0.210, 0.152, 0.150),
    (1.455, 0.170, 0.118, 0.126),
)


def body():
    width = s.curve(((0.26, 1.04), (0.31, 1.28), (0.36, 1.34), (0.46, 1.08), (0.56, 1.12), (0.68, 1.18), (0.85, 1.1), (0.96, 1.03)))
    leg = ok.legs(s.reshape(s.LEG, lambda z, n: 1 + (width(z) - 1) * (0.1 if n == 4 else 1.0), 0.06), 14)
    t = ok.torso(TORSO)
    p = ok.pelvis(PELVIS)
    ok.collar(((1.450, 0.118, 0.104, 0.108, 0.0), (1.502, 0.096, 0.092, 0.098, 0.012), (1.532, 0.090, 0.088, 0.096, 0.02)))
    thick = s.curve(((0.12, 1.06), (0.2, 1.22), (0.45, 1.18), (0.62, 1.12), (0.68, 1.08), (0.72, 1.05)))
    arm = ok.arms(s.reshape(s.ARM, lambda x, n: thick(x), 0.16), 13)

    return leg, t, p, arm


def vest():
    parts = [
        ok.vest_panel(VEST, "carrier_front", (1.084, 1.16, 1.25, 1.33, 1.39, 1.432), (46, 50, 52, 46, 36, 28), 6, 0.026, 0.0, 0, "trunk"),
        ok.vest_panel(VEST, "carrier_back", (1.084, 1.17, 1.28, 1.36, 1.42), (48, 52, 54, 48, 40), 5, 0.02, 0.0, 180, "trunk"),
    ]

    for side, c in (("L", 83), ("R", -83)):
        parts.append(ok.vest_panel(VEST, "cummer" + side, (1.086, 1.165, 1.245), (36, 38, 33), 4, 0.018, -0.004, c, "trunk"))

    return parts


def at_vest(angle, z, gap):
    p, n = ok.vest_point(VEST, math.radians(angle), z, gap)

    return p, math.atan2(n.x, -n.y)


def front_gear(tree):
    for k, angle in enumerate((-40, -20, 0, 20, 40)):
        p, yaw = at_vest(angle, 1.156, 0.036)
        at = Vector((p.x, p.y - 0.008, 1.154))
        wide = 0.054 if k != 2 else 0.05
        turn = yaw * 0.8
        face = Vector((math.sin(turn), -math.cos(turn), 0))
        w.prism(f"magpouch{k}", w.rect(wide, 0.118, 0.01), at, turn, ((-0.018, 1.0), (0.024, 1.0), (0.034, 0.82)), "trunk")
        w.prism(f"magflap{k}", w.shield(wide + 0.005, 0.054, 0.012), at + face * 0.034 + Vector((0, 0, 0.044)), turn, ((-0.006, 1.0), (0.012, 0.9)), "trunk")
        ok.box(f"magtab{k}", (0.018, 0.012, 0.026), at + face * 0.05 + Vector((0, 0, 0.024)), "trunk", 0.0, yaw=turn)
        ok.box(f"magstrap{k}", (0.012, 0.01, 0.074), at + face * 0.041 + Vector((0, 0, -0.02)), "trunk", 0.0, yaw=turn)
        ok.box(f"magtop{k}", (wide * 0.72, 0.026, 0.05), at + face * 0.002 + Vector((0, 0, 0.083 + 0.006 * (k % 2))), "trunk", 0.004, yaw=turn)

    w.band("magband", tree, 1.233, -52, 52, 10, 0.016, 0.052, "trunk")
    p, yaw = at_vest(0, 1.298, 0.03)
    w.prism("admin", w.rect(0.17, 0.066, 0.012), (0.0, p.y - 0.002, 1.292), 0.0, ((-0.012, 1.0), (0.012, 1.0), (0.019, 0.9)), "trunk", math.radians(-5))
    w.prism("adminflap", w.shield(0.1, 0.032, 0.01), (0.026, p.y - 0.022, 1.308), 0.0, ((-0.004, 1.0), (0.008, 0.9)), "trunk", math.radians(-5))
    w.prism("snappatch", w.rect(0.038, 0.048, 0.008), (-0.05, p.y - 0.022, 1.292), 0.0, ((-0.004, 1.0), (0.007, 0.9)), "trunk", math.radians(-5))
    s.lathe("snapdisc", (-0.05, p.y - 0.028, 1.292), (0.0, -1.0, 0.08), ((0.0, 0.013), (0.005, 0.012), (0.008, 0.006)), 8, "trunk", False, True, sharp=40)
    p, yaw = at_vest(-44, 1.246, 0.03)
    w.hose("sidecord", [p + Vector((0.0, -0.006, 0.036)), p + Vector((-0.006, -0.014, -0.012)), p + Vector((0.0, -0.01, -0.058))], 0.0105, 0.0072, "trunk", 8, 5)

    for side, sx in s.SIDES:
        p, yaw = at_vest(sx * 82, 1.162, 0.03)
        ok.pouch("sidemag" + side, (0.09, 0.046, 0.112), p, sx * math.radians(82), "trunk", True, False)
        path = [(0.104, -0.174, 1.344), (0.122, -0.158, 1.426), (0.142, -0.106, 1.512), (0.154, -0.030, 1.556), (0.152, 0.052, 1.554), (0.136, 0.126, 1.506), (0.112, 0.172, 1.41)]
        ok.flat("shstrap" + side, [((sx * x, y, z), 0.068) for x, y, z in path], "trunk", 0.026)
        ok.box("shclip" + side, (0.06, 0.018, 0.036), (sx * 0.116, -0.188, 1.39), "trunk", 0.005, yaw=sx * 0.24, pitch=math.radians(-32))
        ok.box("shkeeper" + side, (0.078, 0.034, 0.024), (sx * 0.14, -0.122, 1.50), "trunk", 0.004, yaw=sx * 0.2, pitch=math.radians(-48))


def belt(tree):
    ok.band_ring("belt", tree, Vector((0, 0.012, 0)), 22, 0.975, 1.038, 0.01, 0.022, "trunk")
    front = ok.surface(tree, (0, 0.012), 0.0, 1.006, 0.036)[0]
    w.buckle("beltbuckle", (0.0, front.y - 0.006, 1.006), 0.0, 0.092, 0.058, "trunk")

    for name, angle, size, z in (("beltpA", 62, (0.074, 0.048, 0.094), 0.996), ("beltpB", -58, (0.068, 0.044, 0.088), 0.998)):
        p = ok.surface(tree, (0, 0.012), math.radians(angle), z, 0.04)[0]
        ok.pouch(name, size, p, math.radians(angle), "trunk", True, False)


def tabard(leg, pelvis):
    tree = ok.tree_of(leg["L"], leg["R"], pelvis)
    cols = (-0.15, -0.11, -0.058, 0.0, 0.05, 0.1, 0.142)
    bottom = (0.79, 0.742, 0.716, 0.7, 0.728, 0.756, 0.806)
    grid, normals = [], []

    for k, t in enumerate((0.0, 0.26, 0.55, 0.8, 1.0)):
        row, rn = [], []
        level = max(ok.lerp(0.74, 0.992, t), 0.82)
        depth = max((r for r in (ok.reach(tree, Vector((x, 0.012, level)), -Y, 0.5) for x in (-0.1, -0.06, 0.06, 0.1)) if r is not None), default=0.13)

        for x, low in zip(cols, bottom):
            z = ok.lerp(low, 0.992, t)
            flare = 0.034 * (1 - t) + 0.034
            y = 0.012 - depth - flare + 1.25 * x * x
            row.append(Vector((x * (1.04 - 0.04 * t), y, z)))
            rn.append(Vector((x * 1.8, -1.0, 0.0)).normalized())

        grid.append(row)
        normals.append(rn)

    ob = ok.slab("tabard", grid, normals, 0.012, "keep", 34, 0.006)
    w.cloth_weights(ob, None, ((0.72, {"DEF-thigh.*": 0.82, "DEF-hips": 0.18}), (0.85, {"DEF-thigh.*": 0.55, "DEF-hips": 0.45}), (0.99, {"DEF-hips": 1.0})))

    for side, sx in s.SIDES:
        grid, normals = [], []

        for k, t in enumerate((0.0, 0.4, 0.72, 1.0)):
            row, rn = [], []

            for j, (a, low) in enumerate(((58, 0.80), (86, 0.76), (114, 0.79), (138, 0.82))):
                z = ok.lerp(low, 0.988, t)
                d = Vector((math.sin(math.radians(sx * a)), -math.cos(math.radians(a)), 0))
                r = ok.reach(tree, Vector((sx * 0.02, 0.012, max(z, 0.82))), d, 0.5) or 0.16
                row.append(Vector((sx * 0.02, 0.012, z)) + d * (r + 0.028 + 0.036 * (1 - t)))
                rn.append(d)

            grid.append(row)
            normals.append(rn)

        ob = ok.slab("coatside" + side, grid, normals, 0.011, "keep", 34, 0.006)
        w.cloth_weights(ob, None, ((0.78, {f"DEF-thigh.{side}": 0.72, "DEF-hips": 0.28}), (0.88, {f"DEF-thigh.{side}": 0.45, "DEF-hips": 0.55}), (0.99, {"DEF-hips": 1.0})))


def cape():
    rows = (
        (0.0, 0.50, 0.318, 0.246),
        (0.14, 0.60, 0.304, 0.242),
        (0.28, 0.72, 0.286, 0.234),
        (0.42, 0.86, 0.262, 0.222),
        (0.55, 1.00, 0.244, 0.232),
        (0.68, 1.13, 0.246, 0.222),
        (0.80, 1.27, 0.254, 0.222),
        (0.91, 1.39, 0.236, 0.214),
        (1.0, 1.475, 0.17, 0.162),
    )
    ragged = (0.085, -0.03, 0.07, -0.01, -0.075, 0.045, -0.04, 0.05, -0.085, 0.015, -0.02, 0.06, -0.055, 0.1)
    cols = len(ragged)
    grid, normals = [], []

    for j, (t, z, half, back) in enumerate(rows):
        row, rn = [], []

        for i in range(cols):
            u = -1 + 2 * i / (cols - 1)
            zz = z + ragged[i] * max(0.0, 1 - t / 0.2)
            x = u * half
            fold = 0.014 * math.sin(i * 2.3 + 0.6) * (1 - t * 0.7)
            y = back - (0.115 - 0.085 * max(0.0, t - 0.55) / 0.45) * abs(u) ** 2.4 + fold
            row.append(Vector((x, y, zz)))
            rn.append(Vector((u * 0.7, 1.0, 0.0)).normalized())

        grid.append(row)
        normals.append(rn)

    ob = w.sheet("cape", grid, [[n.normalized() for n in row] for row in normals], 0.008, "keep")
    w.cloth_weights(ob, None, (
        (0.50, {"DEF-thigh.*": 0.55, "DEF-hips": 0.45}),
        (0.72, {"DEF-thigh.*": 0.40, "DEF-hips": 0.60}),
        (0.94, {"DEF-hips": 1.0}),
        (1.10, {"DEF-spine.001": 1.0}),
        (1.24, {"DEF-spine.002": 1.0}),
        (1.34, {"DEF-spine.003": 1.0}),
    ))
    g.seat_split(("cape",), SEAT_HEIGHTS, SEAT_WEIGHTS)


def mantle(arm):
    for side, sx in s.SIDES:
        tree = ok.tree_of(arm[side])

        for name, xs, a0, a1, gaps, thick in (("mantle", (0.165, 0.22, 0.285, 0.35), -92, 98, (0.012, 0.02, 0.03, 0.042), 0.016), ("mantletop", (0.126, 0.186, 0.246), -72, 76, (0.042, 0.048, 0.054), 0.014)):
            grid, normals = [], []

            for x, gap in zip(xs, gaps):
                row, rn = [], []

                for k in range(7):
                    a = math.radians(ok.lerp(a0, a1, k / 6))
                    d = Vector((0, -math.sin(a), math.cos(a)))
                    origin = Vector((sx * x, 0.064, 1.441))
                    r = max((ok.reach(tree, origin + X * sx * dx, d, 0.25) or 0.09) for dx in (-0.016, 0.0, 0.016))
                    point = x + (0.03 if k == 3 and x == xs[-1] else 0.0)
                    row.append(Vector((sx * point, 0.064, 1.441)) + d * (r + gap))
                    rn.append(d)

                grid.append(row)
                normals.append(rn)

            ok.slab(name + side, grid, normals, thick, "body_gear", 36, 0.008)

    og.arm_patch("patchframe", ok.tree_of(arm["R"]), -1.0, (0.205, 0.245, 0.29), (4, 34, 64), "body_gear", gap=0.062, thick=0.008, inset=0.004)
    og.arm_patch("shoulderpatch", ok.tree_of(arm["R"]), -1.0, (0.218, 0.246, 0.276), (14, 34, 54), "body_gear", gap=0.072, thick=0.006, inset=0.004)

    for side, sx in s.SIDES:
        og.arm_patch("mantlelip" + side, ok.tree_of(arm[side]), sx, (0.33, 0.352, 0.376), (-80, -38, 4, 46, 88), "body_gear", gap=0.034, thick=0.012, inset=0.004)


def cowl():
    rolls = (
        (1.462, 1.522, 0.204, 0.222, 0.164, 0.026, 0.012, 0.0),
        (1.502, 1.562, 0.172, 0.210, 0.144, 0.032, 0.014, 2.1),
        (1.540, 1.596, 0.140, 0.178, 0.126, 0.034, 0.012, 4.3),
    )
    n = 14

    for k, (z0, z1, rx, rf, rb, dip, wave, phase) in enumerate(rolls):
        rings = []

        for j, (t, shrink) in enumerate(((0.0, 0.03), (0.24, 0.0), (0.78, 0.008), (1.0, 0.032))):
            ring = []

            for i in range(n):
                th = math.tau * (i + 0.5 * (j % 2)) / n
                si, c = math.sin(th), math.cos(th)
                ry = rf if c > 0 else rb
                wobble = 1 + 0.06 * ok.noise(i, j + 4 * k, 7)
                z = ok.lerp(z0, z1, t) + wave * math.sin(th + phase) - dip * max(c, 0) ** 2
                ring.append(Vector((si * (rx - shrink) * wobble, 0.012 - c * (ry - shrink) * wobble, z)))

            rings.append(ring)

        ok.tube(f"cowl{k}", rings, [0.5 * (j % 2) for j in range(4)], CHEST, False, False, True, 30)

    grid, normals = [], []

    for j, (z, half, depth) in enumerate(((1.466, 0.15, 0.198), (1.428, 0.128, 0.226), (1.39, 0.096, 0.234), (1.354, 0.054, 0.228), (1.322, 0.008, 0.218))):
        row, rn = [], []

        for i in range(7):
            u = -1 + 2 * i / 6
            zz = z + (0.02 * abs(u) if j < 3 else 0.0)
            y = -depth + 0.07 * abs(u) ** 2 + (0.006 if i % 2 else -0.004)
            row.append(Vector((u * half, y, zz)))
            rn.append(Vector((u * 0.8, -1.0, 0.2)).normalized())

        grid.append(row)
        normals.append(rn)

    ok.slab("drape", grid, normals, 0.012, CHEST, 30, 0.006)
    grid, normals = [], []

    for j, (z, half, depth) in enumerate(((1.53, 0.16, 0.156), (1.462, 0.206, 0.194), (1.39, 0.178, 0.206), (1.322, 0.07, 0.202))):
        row, rn = [], []

        for i in range(7):
            u = -1 + 2 * i / 6
            y = depth - 0.07 * abs(u) ** 2
            row.append(Vector((u * half, y + 0.012, z)))
            rn.append(Vector((u * 0.8, 1.0, 0.2)).normalized())

        grid.append(row)
        normals.append(rn)

    ok.slab("yoke", grid, normals, 0.014, CHEST, 30, 0.006)


HOOD = (
    ((0.046, -0.094, 1.510), (0.082, -0.106, 1.552), (0.100, -0.118, 1.624), (0.088, -0.130, 1.702), (0.048, -0.142, 1.758), (0.0, -0.155, 1.816)),
    ((0.076, -0.056, 1.510), (0.120, -0.066, 1.554), (0.129, -0.077, 1.628), (0.112, -0.085, 1.710), (0.060, -0.092, 1.768), (0.0, -0.092, 1.818)),
    ((0.102, 0.002, 1.510), (0.140, 0.000, 1.552), (0.137, -0.002, 1.630), (0.115, -0.002, 1.710), (0.064, -0.004, 1.758), (0.0, -0.004, 1.794)),
    ((0.100, 0.078, 1.508), (0.134, 0.088, 1.546), (0.121, 0.092, 1.614), (0.098, 0.090, 1.682), (0.052, 0.086, 1.718), (0.0, 0.083, 1.750)),
    ((0.048, 0.150, 1.494), (0.070, 0.166, 1.532), (0.059, 0.168, 1.576), (0.044, 0.164, 1.618), (0.023, 0.159, 1.640), (0.0, 0.155, 1.658)),
)


def hood_ring(k, scale=1.0, shift=0.0):
    half = HOOD[k]
    points = [(-x, y, z) for x, y, z in half] + [(x, y, z) for x, y, z in half[-2::-1]]
    ring = []

    for x, y, z in points:
        centre = Vector((0.0, y, 1.658))
        p = centre + (Vector((x, y, z)) - centre) * scale
        ring.append(p + Vector((0.0, shift, 0.0)))

    return ring


def hood():
    rings = [hood_ring(4, 0.84, -0.006), hood_ring(3, 0.88, -0.004), hood_ring(2, 0.89), hood_ring(1, 0.90), hood_ring(0, 0.915, 0.008), hood_ring(0, 0.945, -0.002), hood_ring(0, 1.008, -0.004), hood_ring(0, 1.026, 0.008)]
    rings += [hood_ring(k) for k in range(1, len(HOOD))]
    ok.tube("hood", rings, [0] * len(rings), HEAD, True, True, False, 22)


def thighs(leg):
    for side, sx in s.SIDES:
        tree = ok.tree_of(leg[side])
        centre = Vector((sx * 0.099, -0.002, 0))
        thigh = f"rigid:DEF-thigh.{side}"

        for k, (z0, z1, tilt) in enumerate(((0.724, 0.762, 0.018), (0.640, 0.674, 0.012))):
            ok.band_ring(f"tstrap{side}{k}", tree, centre, 12, z0, z1, 0.004, 0.016, thigh, tilt * sx)
            a = math.radians(sx * (4 if k else 14))
            d = Vector((math.sin(a), -math.cos(a), 0))
            zc = (z0 + z1) / 2
            r = ok.reach(tree, Vector((centre.x, centre.y, zc)), d) + 0.028
            w.prism(f"tclip{side}{k}", w.rect(0.062, 0.044, 0.01), Vector((centre.x, centre.y, zc)) + d * r, a, ((-0.006, 1.0), (0.01, 1.0), (0.015, 0.78)), thigh)

        out = centre.x + sx * (ok.reach(tree, Vector((centre.x, centre.y, 0.75)), X * sx) or 0.11)

        if side == "R":
            ok.box("drop_plate", (0.034, 0.15, 0.24), (out - 0.014, -0.012, 0.75), thigh, 0.012, yaw=math.radians(6))
            ok.pouch("droppouchA", (0.092, 0.07, 0.15), Vector((out - 0.056, 0.012, 0.80)), math.radians(-82), thigh, True, True)
            ok.pouch("droppouchB", (0.062, 0.052, 0.17), Vector((out - 0.036, -0.07, 0.732)), math.radians(-44), thigh, True, False)
            ok.box("holster_butt", (0.03, 0.044, 0.07), (out - 0.036, -0.066, 0.848), thigh, 0.008, pitch=math.radians(-22))
            ok.pouch("droppouchC", (0.05, 0.034, 0.07), Vector((out - 0.07, -0.026, 0.7)), math.radians(-70), thigh, True, False)
            ok.box("dropstrap", (0.014, 0.018, 0.12), (out - 0.096, 0.012, 0.79), thigh, 0.0)
        else:
            ok.box("holster_plate", (0.032, 0.11, 0.2), (out - 0.006, 0.006, 0.752), thigh, 0.01)
            ok.box("holster_body", (0.054, 0.082, 0.21), (out + 0.034, 0.0, 0.738), thigh, 0.016, pitch=math.radians(-5), taper=0.84)
            ok.box("holster_flap", (0.062, 0.094, 0.05), (out + 0.036, -0.006, 0.84), thigh, 0.012, pitch=math.radians(-5))

        x = centre.x + sx * (ok.reach(tree, Vector((centre.x, centre.y, 0.885)), X * sx) or 0.11)
        ok.hanger("hanger" + side, [((sx * 0.182, 0.0, 0.99), (1, 0, 0)), ((x + sx * 0.022, 0.0, 0.905), (1, 0, 0)), ((out + sx * 0.012, 0.0, 0.835), (1, 0, 0))], 0.056, 0.016, "legs")


def lower_legs(leg):
    w.knees(leg, "kneebase", (1.14, 1.2), ((-0.016, 1.0, 1.0), (0.012, 1.0, 1.0), (0.022, 0.86, 0.88)), 0.506)

    for side, sx in s.SIDES:
        tree = ok.tree_of(leg[side])
        bone = f"rigid:DEF-shin.{side}"
        front = ok.reach(tree, Vector((sx * 0.098, 0.0, 0.505)), -Y, 0.3)
        centre = (sx * 0.098, -(front + 0.034), 0.504)
        w.prism("kneecap" + side, w.rect(0.112, 0.138, 0.026), centre, 0.0, ((-0.016, 1.0), (0.024, 1.0), (0.044, 0.74)), bone)
        w.prism("kneeplate" + side, w.rect(0.072, 0.036, 0.008), (centre[0], centre[1] - 0.04, 0.55), 0.0, ((-0.008, 1.0), (0.012, 1.0), (0.017, 0.82)), bone)
        w.prism("kneepanel" + side, w.rect(0.064, 0.07, 0.01), (centre[0], centre[1] - 0.046, 0.488), 0.0, ((-0.006, 1.0), (0.006, 1.0), (0.01, 0.84)), bone)

        for k, (z0, z1) in enumerate(((0.534, 0.56), (0.446, 0.472))):
            ok.band_ring(f"kstrap{side}{k}", tree, Vector((sx * 0.098, 0.0, 0)), 11, z0, z1, 0.002, 0.012, "legs" if k == 0 else bone)
            q = w.around(tree, (sx * 0.098, 0.0), [(sx * 74, (z0 + z1) / 2, 0.016)])[0]
            ok.box(f"kclip{side}{k}", (0.02, 0.038, 0.034), q, "legs" if k == 0 else bone, 0.004, yaw=sx * math.radians(-16))


def arms_gear(arm):
    left, right = ok.tree_of(arm["L"]), ok.tree_of(arm["R"])

    for side, sx in s.SIDES:
        tree = left if sx > 0 else right
        bone = f"rigid:DEF-forearm.{side}"
        og.ring_arm("bracer" + side, tree, sx, 0.572, 0.668, 11, bone, -0.001, 0.007)
        og.ring_arm("wriststrap" + side, tree, sx, 0.644, 0.664, 10, bone, 0.008, 0.007)
        og.arm_patch("bracerplate" + side, tree, sx, (0.56, 0.596, 0.63), (-40, -8, 26, 52), bone, gap=0.01, thick=0.009, inset=0.006)
        shape = [(u_ * 0.62, v * 0.7) for v, u_ in ok.OCT]
        ok.pad("elbow" + side, tree, Vector((sx * 0.462, 0.064, 1.437)), Y, Z, shape, ((-0.012, 1.0, 1.0), (0.008, 0.96, 0.96), (0.017, 0.62, 0.68)), f"rigid:DEF-forearm.{side}", 0.7)

    og.arm_patch("bracerpatch", right, -1.0, (0.574, 0.598, 0.62), (-16, 4, 28), "rigid:DEF-forearm.R", gap=0.02, thick=0.006, inset=0.004)


def boots():
    rows = tuple((y * (1.05 if y < 0 else 1.02), hw * 1.16, top * 1.05) for y, hw, top in ok.BOOT)
    ok.boots(
        rows,
        sole_rows=((0.0, 0.96), (0.016, 1.045), (0.034, 1.045), (0.04, 0.965), (0.056, 0.995)),
        shaft=((0.13, 0.070, 0.087, 0.036), (0.19, 0.071, 0.079, 0.034), (0.238, 0.077, 0.085, 0.032), (0.296, 0.083, 0.093, 0.030)),
        cuff=((0.268, 0.085, 0.095), (0.277, 0.093, 0.103), (0.302, 0.091, 0.101), (0.309, 0.078, 0.088)),
        tread=0.01,
        x=0.104,
    )

    for side, sx in s.SIDES:
        x = sx * 0.104
        bone = f"boot:{side}"
        ok.band_ring("bstrapA" + side, ok.tree_of(*[o for o in ok.PARTS if o.name == "shaft" + side]), Vector((x, 0.032, 0)), 11, 0.196, 0.224, 0.003, 0.011, bone)
        ok.box("bclip" + side, (0.018, 0.04, 0.036), (x + sx * 0.086, 0.01, 0.21), bone, 0.004)
        ok.box("bheel" + side, (0.11, 0.03, 0.088), (x, 0.128, 0.1), bone, 0.012)


def head():
    skull = ((1.562, 0.032, 0.036, 0.042), (1.592, 0.056, 0.060, 0.068), (1.640, 0.072, 0.074, 0.080), (1.682, 0.072, 0.072, 0.080), (1.712, 0.056, 0.056, 0.064), (1.730, 0.030, 0.030, 0.036))
    mask = ((1.718, 0.040, 0.044, 0.0), (1.692, 0.068, 0.076, 0.0), (1.658, 0.080, 0.090, 0.004), (1.620, 0.072, 0.086, 0.004), (1.588, 0.058, 0.074, 0.0), (1.560, 0.032, 0.052, 0.0))
    ok.head(skull, mask, 7, 100)
    hood()


TINY = ("bootlace", "boottongue", "thenar", "knuckle", "gtab", "gcuff", "lod2_mitt", "magtab", "snapdisc", "sidecord", "shkeeper", "holster_butt", "bclip", "bheel", "bracerpatch", "adminflap", "kclip", "magstrap", "dropstrap", "kneepanel")
FAR = TINY + ("finger", "thumb", "palm", "body_low_collar", "bootcollar", "bstrap", "magflap", "admin", "snappatch", "shclip", "tclip", "tstrap", "kstrap", "kneebase", "kneeplate", "beltp", "beltbuckle", "elbow", "bracerplate", "mantletop", "shoulderpatch", "hanger", "droppouchB", "holster_flap", "cummer", "coatside", "yoke", "magtop", "magband", "patchframe", "wriststrap", "droppouchC", "mantlelip", "snapdisc")


def main():
    work, out = ok.paths("moss")
    arm_ob, bones = ok.start()
    leg, t, p, arm = body()
    tree = ok.tree_of(t, p)
    plates = vest()
    outer = ok.tree_of(t, p, *plates)
    front_gear(outer)
    belt(tree)
    tabard(leg, p)
    cape()
    cowl()
    mantle(arm)
    thighs(leg)
    lower_legs(leg)
    arms_gear(arm)
    boots()
    head()
    ok.gloves(arm_ob, 1.18, (1.22, 1.3), 1.2, ((0.696, 0.062, 0.058), (0.716, 0.078, 0.074), (0.746, 0.074, 0.060), (0.758, 0.058, 0.040)))
    ok.assemble(arm_ob, bones, "moss", work, out, (11000, 3000, 1000), TINY, FAR, lift_parts=("head", "hood"), lift=0.006)


main()
