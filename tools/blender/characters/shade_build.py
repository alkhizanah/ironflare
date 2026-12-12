import json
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
HEMS = []
SEAT_HEIGHTS = (0.6, 0.74, 0.9, 1.05, 1.18)
SEAT_WEIGHTS = ((0.08, 0.29, 0.63), (0.63, 0.14, 0.23), (0.94, 0.03, 0.03), (0.94, 0.03, 0.03), (0.84, 0.13, 0.03))

TORSO = (
    (0.975, 0.176, 0.132, 0.138),
    (1.030, 0.180, 0.140, 0.142),
    (1.095, 0.180, 0.142, 0.142),
    (1.160, 0.186, 0.146, 0.146),
    (1.235, 0.204, 0.156, 0.154),
    (1.312, 0.220, 0.160, 0.160),
    (1.385, 0.226, 0.148, 0.154),
    (1.440, 0.204, 0.120, 0.132),
    (1.478, 0.134, 0.090, 0.100),
    (1.492, 0.074, 0.066, 0.074),
)

PELVIS = ((1.015, 0.172, 0.128, 0.134), (0.972, 0.182, 0.130, 0.140), (0.925, 0.188, 0.118, 0.142), (0.878, 0.150, 0.102, 0.124), (0.840, 0.086, 0.070, 0.090), (0.815, 0.032, 0.040, 0.048))

SKIRT = (
    (0.500, 0.272, 0.180, 0.222),
    (0.660, 0.266, 0.180, 0.210),
    (0.840, 0.250, 0.178, 0.196),
    (0.950, 0.224, 0.172, 0.178),
    (1.060, 0.198, 0.158, 0.158),
)

CLOAK = (
    (1.030, 0.206, 0.164, 0.172),
    (1.180, 0.222, 0.170, 0.188),
    (1.320, 0.244, 0.180, 0.198),
    (1.420, 0.236, 0.162, 0.186),
    (1.476, 0.170, 0.120, 0.150),
)


def body():
    leg = g.legs(((0.26, 1.04), (0.33, 1.18), (0.45, 1.12), (0.55, 1.1), (0.7, 1.18), (0.85, 1.16), (0.96, 1.06)))
    t = s.loft("body_low_torso", TORSO, 14, "body", 2.4, False, True, 30, 0.0, 0.04, 7)
    p = ok.pelvis(PELVIS)
    ok.collar(((1.436, 0.170, 0.124, 0.136, 0.0), (1.492, 0.136, 0.112, 0.124, 0.026), (1.534, 0.122, 0.102, 0.116, 0.046), (1.530, 0.106, 0.090, 0.102, 0.046)), 17, 22)
    arm = of.sleeves(swell=1.2)

    return leg, t, p, arm


def oversleeves(arm):
    for side, sx in SIDES:
        tree = ok.tree_of(arm[side])
        n = 12
        rows = ((0.306, 0.010, 0.0), (0.332, 0.030, 1.0), (0.286, 0.026, 0.25), (0.226, 0.020, 0.0), (0.172, 0.014, 0.0), (0.124, 0.002, 0.0))
        rings = []

        for x, gap, jag in rows:
            ring = []

            for i in range(n):
                th = math.tau * (i + 0.5) / n
                d = Vector((0, -math.sin(th), math.cos(th)))
                origin = Vector((sx * min(x, 0.31), 0.064, 1.438))
                r = max((ok.reach(tree, origin + X * sx * dx, d, 0.25) or 0.08) for dx in (-0.018, 0.0, 0.018))
                grow = gap * (1.0 - 0.7 * max(d.z, 0.0))
                shift = jag * (0.03 * (i % 2) + 0.016 * abs(ok.noise(i, 3, 2 if sx > 0 else 5)) - 0.03 * max(-d.z, 0.0))
                ring.append(Vector((sx * (x + shift), 0.064, 1.438)) + d * (r + grow))

            rings.append(ring)

        ok.tube("coatcap" + side, rings, [0] * len(rows), "body_gear", False, False, True, 28)
        x = sx * 0.222
        d = Vector((sx * 0.25, -0.55, 0.8)).normalized()
        origin = Vector((x, 0.064, 1.438))
        r = ok.reach(ok.tree_of(ok.PARTS[-1]), origin, d, 0.3) or 0.12
        s.lathe("rig_shpatch" + side, origin + d * (r - 0.004), d, ((0.0, 0.04), (0.01, 0.038), (0.013, 0.027)), 10, "body_gear", False, True, sharp=30)
        og.ring_arm("wrist" + side, tree, sx, 0.646, 0.694, 12, f"rigid:DEF-forearm.{side}", 0.003, 0.012)
        og.ring_arm("armband" + side, tree, sx, 0.532, 0.566, 12, "body_gear", 0.0, 0.008)


def trace(grid, sides=True):
    lines = [grid[-1]]

    if sides:
        lines += [[row[0] for row in grid], [row[-1] for row in grid]]

    for line in lines:
        HEMS.append([(p.x, p.z, -p.y) for p in line])


def panel(name, a0, a1, top, bottom, nu, nv, thigh, extra=0.0, table=SKIRT, low=0.62, fold=0.009, thick=0.014):
    grid = []
    seed = sum(ord(ch) for ch in name) % 89

    for j in range(nv + 1):
        v = j / nv
        row = []

        for i in range(nu + 1):
            inner = 1.0 if 0 < i < nu else 0.0
            u = (i + inner * 0.32 * ok.noise(i, 3, seed)) / nu
            end = ok.table(tuple((a, b) for a, b in bottom), u)[0]
            drift = 0.022 * ok.noise(i, j, seed + 5) * inner if 0 < j < nv else 0.0
            z = ok.lerp(top, end, v) + drift
            th = math.radians(ok.lerp(a0, a1, u) + 3.5 * ok.noise(j, i, seed + 11) * inner)
            wave = fold * (1.6 * ok.noise(i, 7, seed + 2) * inner * min(v * 1.5, 1.0) + 0.9 * ok.noise(i, j, seed + 9) * min(v * 2, 1.0))
            row.append(g.boxy(table, th, z, extra + wave + 0.012 * v * v))

        grid.append(row)

    trace(grid)

    return g.cloth_sheet(name, grid, thick, g.drape(thigh, 1.0, low), 24)


def cloak_weights(co):
    if co.z >= 1.30:
        return {"DEF-spine.003": 1.0}

    if co.z >= 1.14:
        k = (co.z - 1.14) / 0.16

        return {"DEF-spine.003": k, "DEF-spine.002": 1 - k}

    if co.z >= 1.02:
        k = (co.z - 1.02) / 0.12

        return {"DEF-spine.002": k, "DEF-hips": 1 - k}

    return g.drape(0.32, 1.0, 0.55)(co)


def cloak():
    rows = (
        (1.466, 158, 202, CLOAK, 0.0),
        (1.43, 130, 230, CLOAK, 0.014),
        (1.33, 118, 242, CLOAK, 0.014),
        (1.19, 120, 240, CLOAK, 0.018),
        (1.05, 124, 236, CLOAK, 0.028),
        (0.90, 124, 236, SKIRT, 0.020),
        (0.74, 122, 238, SKIRT, 0.026),
        (0.60, 122, 238, SKIRT, 0.034),
    )
    columns = (0.0, 0.11, 0.17, 0.31, 0.45, 0.52, 0.68, 0.74, 0.9, 1.0)
    depth = (0.0, 0.026, -0.006, 0.004, 0.03, -0.004, 0.002, 0.022, -0.008, 0.004)
    drops = (-0.075, -0.02, -0.062, 0.004, -0.095, -0.03, -0.07, -0.012, -0.084, -0.045)
    grid = []

    for j, (z, a0, a1, table, extra) in enumerate(rows):
        row = []

        for i, u in enumerate(columns):
            inner = 1.0 if 0 < i < len(columns) - 1 else 0.0
            skew = 0.07 * ok.noise(i, j, 41) * inner * (j > 0)
            th = math.radians(ok.lerp(a0, a1, u + skew))
            wave = depth[(i + j // 3) % len(depth)] * min(max((j - 1) / 4, 0.0), 1.0) + 0.011 * ok.noise(i, j, 4) * (j > 0)
            drop = drops[i] if j == len(rows) - 1 else 0.045 * ok.noise(i, j, 8) * (j > 1) * inner
            row.append(g.boxy(table, th, z + drop, extra + wave))

        grid.append(row)

    trace(grid)

    g.cloth_sheet("cloak_back", grid, 0.012, cloak_weights, 22)


def coat(tree):
    panel("coat_tabard", 0, 31, 1.065, ((0.0, 0.600), (0.45, 0.566), (1.0, 0.626)), 3, 5, 0.72, 0.036, low=0.6, fold=0.005)
    panel("coat_frontR", -62, 4, 1.065, ((0.0, 0.680), (0.4, 0.730), (0.75, 0.786), (1.0, 0.760)), 6, 4, 0.82, 0.006, low=0.72, fold=0.005)
    panel("coat_frontL", 27, 64, 1.065, ((0.0, 0.790), (1.0, 0.700)), 3, 4, 0.82, 0.0, low=0.72, fold=0.004)

    for side, sx in SIDES:
        a, b = (62, 130) if sx > 0 else (-130, -62)
        ends = ((0.0, 0.700), (0.5, 0.605), (1.0, 0.640)) if sx > 0 else ((0.0, 0.640), (0.5, 0.605), (1.0, 0.700))
        panel("coat_side" + side, a, b, 1.065, ends, 5, 5, 0.62, 0.016, fold=0.007)

    cloak()
    s.conform("coat_placket", tree, ((1.07, 8), (1.2, 8.5), (1.34, 7.5), (1.432, 6), (1.458, 4.5)), 2, 0.018, 0.004, "trunk", 9, 28, 0.006)

    for k, (angle, length) in enumerate(((-6, 0.12), (17, 0.1))):
        path = []

        for z, extra in ((1.466, 0.024), (1.466 - length * 0.55, 0.036), (1.466 - length, 0.03)):
            path.append((ok.surface(tree, (0, 0.012), math.radians(angle), z, extra - 0.004)[0], 0.018))

        ok.flat(f"rig_cord{k}", path, "trunk", 0.012)
        ok.box(f"rig_cordtip{k}", (0.022, 0.016, 0.034), path[-1][0] + Vector((0, -0.004, -0.012)), "trunk", 0.003)


def on(tree, angle, z, extra):
    return ok.surface(tree, (0, 0.012), math.radians(angle), z, extra)[0]


def patch(name, centre, axis, radius, weight):
    s.lathe(name, centre, axis, ((-0.01, radius), (0.008, radius * 0.96), (0.012, radius * 0.7)), 12, weight, False, True, sharp=30)


def rig(tree):
    for side, sx in SIDES:
        path = [(on(tree, sx * a, z, extra), w) for a, z, extra, w in ((30, 1.105, 0.026, 0.044), (31, 1.2, 0.026, 0.05), (33, 1.3, 0.028, 0.058), (37, 1.39, 0.028, 0.06))]
        path += [(Vector((sx * x, y, z)), w) for x, y, z, w in ((0.136, -0.12, 1.474, 0.06), (0.146, -0.045, 1.538, 0.064), (0.146, 0.05, 1.544, 0.064), (0.134, 0.14, 1.502, 0.058), (0.11, 0.196, 1.42, 0.05))]
        ok.flat("rig_strap" + side, path, "trunk", 0.022)
        p = on(tree, sx * 35, 1.372, 0.052)
        ok.box("rig_buckle" + side, (0.062, 0.022, 0.05), p, "trunk", 0.007, yaw=sx * math.radians(26), pitch=math.radians(-16))

        for k, z in enumerate((1.322, 1.296)):
            ok.box(f"rig_loop{side}{k}", (0.066, 0.016, 0.014), on(tree, sx * 33.5, z, 0.048), "trunk", 0.004, yaw=sx * math.radians(26))

        p = on(tree, sx * 62, 1.082, 0.05)
        ok.pouch("rig_sidepouch" + side, (0.112, 0.062, 0.134), p, sx * math.radians(60), "trunk", True, True)
        p = on(tree, sx * 98, 1.092, 0.042)
        ok.pouch("rig_hippouch" + side, (0.082, 0.048, 0.108), p, sx * math.radians(96), "trunk", True, False)

    p = on(tree, -35, 1.252, 0.056)
    ok.pouch("rig_chest", (0.082, 0.042, 0.136), p, math.radians(-28), "trunk", True, True)
    ok.box("rig_chesttop", (0.06, 0.03, 0.03), p + Vector((0, 0.0, 0.088)), "trunk", 0.008, yaw=math.radians(-28))
    ok.band_ring("rig_belt", tree, Vector((0, 0.012, 0)), 22, 1.082, 1.13, 0.02, 0.012, "trunk")
    p = on(tree, 5, 1.106, 0.05)
    ok.box("rig_bbuckle", (0.074, 0.022, 0.058), p, "trunk", 0.008, yaw=math.radians(5))
    ok.box("rig_bbar", (0.014, 0.012, 0.044), p + Vector((0, -0.014, 0)), "trunk", 0.003, yaw=math.radians(5))

    for k, angle in enumerate((-18, 23)):
        ok.box(f"rig_keeper{k}", (0.016, 0.018, 0.062), on(tree, angle, 1.106, 0.044), "trunk", 0.004, yaw=math.radians(angle))

    p = on(tree, 31, 1.298, 0.036)
    patch("rig_patch", p, Vector((math.sin(math.radians(31)), -math.cos(math.radians(31)), 0.08)), 0.04, "trunk")
    route = []

    for angle, z in ((144, 1.462), (160, 1.39), (176, 1.31), (192, 1.23), (208, 1.16), (224, 1.105)):
        route.append((g.boxy(CLOAK, math.radians(angle), z, 0.038), 0.05))

    ok.flat("rig_cstrap", route, "trunk", 0.012, Z)
    patch("rig_cpatch", g.boxy(CLOAK, math.radians(180), 1.292, 0.052), Vector((0, 1, 0.05)), 0.062, "trunk")


def shelf(name, tree, sx, rows, weight, gap, jag=0.0, thick=0.016, n=5):
    grid, normals = [], []

    for j, (x, a0, a1) in enumerate(rows):
        line, norm = [], []

        for i in range(n):
            th = math.radians(ok.lerp(a0, a1, i / (n - 1)))
            d = Vector((0, -math.sin(th), math.cos(th)))
            shift = jag * (0.018 * (i % 3 - 1) + 0.012 * ok.noise(i, 2, 7)) if j == len(rows) - 1 else 0.0
            origin = Vector((sx * (x + shift), 0.064, 1.438))
            r = max((ok.reach(tree, origin + X * sx * dx, d, 0.3) or 0.09) for dx in (-0.018, 0.0, 0.018))
            line.append(origin + d * (r + gap))
            norm.append(d)

        grid.append(line)
        normals.append(norm)

    HEMS.append([(p.x, p.z, -p.y) for p in (q + w * thick for q, w in zip(grid[-1], normals[-1]))])

    return ok.slab(name, grid, normals, thick, weight, 26, 0.006)


def mantle_layers(arm):
    for side, sx in SIDES:
        tree = ok.tree_of(*[o for o in ok.PARTS if o.name in ("coatcap" + side, "body_low_arm" + side)])
        shelf("coatyoke" + side, tree, sx, ((0.126, -56, 76), (0.17, -80, 94), (0.232, -86, 98)), "body_gear", 0.004, 1.0, 0.018)
        under = ok.tree_of(ok.PARTS[-1])
        shelf("coattab" + side, under, sx, ((0.132, -30, 44), (0.178, -38, 52)), "body_gear", 0.002, 0.6, 0.012, 4)
        bone = f"rigid:DEF-forearm.{side}"
        forearm = ok.tree_of(arm[side])
        shelf("bracer" + side, forearm, sx, ((0.522, -108, 88), (0.576, -116, 96), (0.63, -96, 80)), bone, 0.004, 0.0, 0.018)
        guard = ok.tree_of(ok.PARTS[-1])
        og.ring_arm("bracestrap" + side, guard, sx, 0.592, 0.616, 8, bone, 0.001, 0.008)
        ok.box("bracebuckle" + side, (0.026, 0.016, 0.034), (sx * 0.547, -0.034, 1.462), bone, 0.004)


def chest_kit(tree):
    path = [(on(tree, a, 1.234 + 0.004 * abs(a) / 70, 0.036), 0.034) for a in (-70, -52, -34, -16, 2, 20, 38, 54, 70)]
    ok.flat("rig_cband", path, "trunk", 0.016, Z)
    ok.box("rig_cclasp", (0.052, 0.022, 0.046), on(tree, -5, 1.234, 0.05), "trunk", 0.007, yaw=math.radians(-5))

    for name, angle, z, size in (("rig_pouchA", 19, 1.176, (0.064, 0.044, 0.088)), ("rig_pouchB", 42, 1.182, (0.062, 0.042, 0.082)), ("rig_pouchC", -27, 1.162, (0.072, 0.046, 0.094))):
        ok.pouch(name, size, on(tree, angle, z, 0.044), math.radians(angle * 0.85), "trunk", True, True)

    ok.box("rig_radio", (0.044, 0.034, 0.074), on(tree, 43, 1.382, 0.052), "trunk", 0.008, yaw=math.radians(36))


def legs_gear(leg):
    g.knees(leg, 1.3, 0.522)
    g.thigh_straps(leg, ((0.648, 0.688, 0.01),))

    for side, sx in SIDES:
        tree = ok.tree_of(leg[side])
        out = ok.reach(tree, Vector((sx * 0.099, 0.0, 0.62)), X * sx) or 0.1
        ok.pouch("legpocket" + side, (0.1, 0.036, 0.12), (sx * (0.099 + out + 0.008), 0.004, 0.6), sx * math.radians(90), f"rigid:DEF-thigh.{side}", True, False)
        ok.band_ring("ankle" + side, tree, Vector((sx * 0.1, 0.03, 0)), 12, 0.284, 0.312, 0.003, 0.01, f"rigid:DEF-shin.{side}")


def hood_ring(y, w, h, bottom, forward, span, scale, recede=0.0, n=14):
    zc = 1.668
    ring = []

    for i in range(n + 1):
        a = math.radians(ok.lerp(-span, span, i / n))
        sn, cs = math.sin(a), math.cos(a)
        x = ok.spow(sn, 1.06) * w
        z = zc + (ok.spow(cs, 1.5) * h if cs >= 0 else -ok.spow(-cs, 0.8) * (zc - bottom))
        yy = y - forward * max(cs, 0.0) ** 5 + 0.022 * max(-cs, 0.0) + recede * abs(sn) ** 2.5
        c = Vector((0.0, yy, zc))
        p = c + (Vector((x, yy, z)) - c) * scale
        ring.append(p)

    return ring


def hood():
    slices = (
        (-0.134, 0.138, 0.188, 1.560, 0.058, 138, 0.064),
        (-0.098, 0.156, 0.200, 1.555, 0.032, 144, 0.036),
        (-0.034, 0.166, 0.204, 1.554, 0.004, 152, 0.004),
        (0.050, 0.160, 0.192, 1.554, 0.0, 160, 0.0),
        (0.112, 0.138, 0.152, 1.560, 0.0, 172, 0.0),
        (0.150, 0.098, 0.096, 1.574, 0.0, 178, 0.0),
        (0.190, 0.016, 0.014, 1.612, -0.012, 178, 0.0),
    )
    rings = [hood_ring(y, w, h, b, f, a, 0.9, r) for y, w, h, b, f, a, r in slices[3::-1]]
    rings.append(hood_ring(-0.129, 0.138, 0.188, 1.560, 0.058, 138, 0.9, 0.064))
    rings += [hood_ring(y, w, h, b, f, a, 1.0, r) for y, w, h, b, f, a, r in slices]
    ok.tube("hood", rings, [0] * len(rings), HEAD, True, True, False, 20)
    rim = hood_ring(-0.132, 0.138, 0.188, 1.560, 0.058, 138, 0.965, 0.064)
    ok.pipe("hoodrim", [(p, 0.01) for p in rim], HEAD, 5)


def head():
    skull = ((1.556, 0.042, 0.050, 0.054), (1.590, 0.074, 0.080, 0.086), (1.642, 0.098, 0.098, 0.102), (1.700, 0.102, 0.104, 0.108), (1.750, 0.090, 0.090, 0.100), (1.782, 0.052, 0.052, 0.062))
    mask = ((1.668, 0.104, 0.110, 0.0), (1.646, 0.108, 0.126, 0.016), (1.618, 0.102, 0.128, 0.022), (1.590, 0.088, 0.120, 0.016), (1.566, 0.064, 0.100, 0.008), (1.553, 0.036, 0.068, 0.0))
    ok.head(skull, mask, 9, 104)
    visor = ((1.650, 0.104, 0.116), (1.663, 0.117, 0.136), (1.694, 0.120, 0.143), (1.720, 0.114, 0.130), (1.734, 0.100, 0.108))
    s.arc("visor", visor, 8, 72, HEAD, sharp=50)

    for name, row in (("gog_low", visor[0]), ("gog_high", visor[-1])):
        z, rx, ry = row
        pts = [(Vector((math.sin(a) * (rx + 0.006), 0.006 - math.cos(a) * (ry + 0.008), z)), 0.0075) for a in (math.radians(ok.lerp(-78, 78, i / 10)) for i in range(11))]
        ok.pipe(name, pts, HEAD, 5)

    for side, sx in SIDES:
        axis = Vector((sx * 0.66, -0.74, -0.1)).normalized()
        origin = Vector((sx * 0.054, -0.114, 1.602))
        s.lathe("filter" + side, origin, axis, ((-0.004, 0.03), (0.016, 0.034), (0.019, 0.048), (0.054, 0.048), (0.062, 0.04), (0.055, 0.034)), 10, HEAD, False, False, sharp=30)
        s.lathe("grill" + side, origin + axis * 0.048, axis, ((0.0, 0.035), (0.008, 0.025), (0.01, 0.008)), 10, HEAD, False, True, sharp=30)
        ok.box("gog_side" + side, (0.018, 0.05, 0.046), (sx * 0.112, -0.052, 1.686), HEAD, 0.006, yaw=sx * math.radians(-26))

    ok.box("mask_snout", (0.052, 0.044, 0.056), (0.0, -0.134, 1.602), HEAD, 0.014, pitch=math.radians(10), taper=0.74)
    s.lathe("mask_valve", (0.0, -0.148, 1.58), (0.0, -0.9, -0.44), ((0.0, 0.026), (0.018, 0.025), (0.022, 0.017), (0.018, 0.008)), 8, HEAD, False, True, sharp=30)
    ok.box("mask_bridge", (0.024, 0.026, 0.044), (0.0, -0.14, 1.638), HEAD, 0.008, pitch=math.radians(-8), taper=0.6)
    hood()


TINY = ("bootlace", "boottongue", "thenar", "knuckle", "gtab", "gcuff", "lod2_mitt", "rig_loop", "rig_cord", "rig_bbar", "rig_keeper", "rig_chesttop", "mask_bridge", "lug", "grill", "gog_side", "rig_sidepouchL_tab", "rig_sidepouchR_tab", "rig_chest_tab")
FAR = TINY + ("finger", "thumb", "palm", "body_low_collar", "bootcollar", "bootheel", "toecap", "rig_hippouch", "rig_sidepouchL_flap", "rig_sidepouchR_flap", "rig_chest_flap", "rig_hippouchL_flap", "rig_hippouchR_flap", "rig_buckle", "rig_shpatch", "coattab", "bracestrap", "bracebuckle", "rig_cclasp", "rig_radio", "handpad", "handpatch", "rig_pouchA", "rig_pouchB", "kneesoft", "kneestrap", "legpocket", "ankle", "gog_low", "gog_high", "mask_valve", "armband", "rig_patch", "coat_placket")


def main():
    work, out = ok.paths("shade")
    arm_ob, bones = ok.start()
    leg, t, p, arm = body()
    tree = ok.tree_of(t, p)
    oversleeves(arm)
    coat(tree)
    rig(tree)
    chest_kit(tree)
    mantle_layers(arm)
    legs_gear(leg)
    g.boots(1.18, 1.1)
    head()
    ok.gloves(arm_ob, 1.18, (1.22, 1.3), 1.2, ((0.696, 0.064, 0.060), (0.716, 0.076, 0.072), (0.744, 0.074, 0.060), (0.756, 0.060, 0.042)))
    of.hand_gear(wrist=False)
    g.prune(("rig_loop", "mask_bridge", "lug", "legpocket", "rig_chesttop"))

    for o in ok.PARTS:
        if o.name.startswith(("rig_cstrap", "rig_cpatch")):
            g.skin(o, cloak_weights)

    g.seat_split(("cloak_back", "rig_cstrap", "rig_cpatch"), SEAT_HEIGHTS, SEAT_WEIGHTS)
    json.dump(HEMS, open(os.path.join(work, "hems.json"), "w"))
    ok.assemble(arm_ob, bones, "shade", work, out, (11000, 3000, 1000), TINY, FAR, keep_culled=("body_low_leg", "body_low_arm", "head"))


main()
