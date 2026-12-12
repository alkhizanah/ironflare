import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
from mathutils import Matrix, Vector

import realkit as rk
import opkit as ok
from opkit import OCT, X, Y, Z, add, band_ring, box, lerp, noise, outward, pad, pouch, reach, slab, surface, table, tree_of, tube

LEG = (
    (0.958, 0.100, 0.102, 0.092, 0.078, 0.092, 0.006),
    (0.905, 0.110, 0.122, 0.112, 0.088, 0.100, 0.002),
    (0.842, 0.108, 0.114, 0.122, 0.090, 0.103, -0.002),
    (0.772, 0.102, 0.104, 0.116, 0.086, 0.104, -0.002),
    (0.700, 0.096, 0.098, 0.108, 0.082, 0.104, -0.004),
    (0.632, 0.090, 0.090, 0.100, 0.078, 0.104, -0.004),
    (0.566, 0.086, 0.082, 0.098, 0.078, 0.104, -0.002),
    (0.508, 0.094, 0.092, 0.104, 0.082, 0.104, 0.002),
    (0.452, 0.092, 0.104, 0.104, 0.082, 0.105, 0.010),
    (0.398, 0.098, 0.112, 0.110, 0.086, 0.106, 0.016),
    (0.350, 0.110, 0.122, 0.122, 0.092, 0.106, 0.020),
    (0.306, 0.122, 0.130, 0.130, 0.096, 0.106, 0.024),
    (0.272, 0.108, 0.114, 0.114, 0.090, 0.104, 0.028),
    (0.250, 0.076, 0.084, 0.078, 0.068, 0.102, 0.030),
    (0.222, 0.056, 0.064, 0.056, 0.052, 0.100, 0.032),
)

TORSO = (
    (0.975, 0.158, 0.118, 0.122),
    (1.030, 0.160, 0.124, 0.124),
    (1.095, 0.154, 0.118, 0.120),
    (1.170, 0.166, 0.128, 0.126),
    (1.245, 0.182, 0.136, 0.132),
    (1.320, 0.200, 0.140, 0.138),
    (1.390, 0.206, 0.130, 0.134),
    (1.445, 0.186, 0.106, 0.116),
    (1.480, 0.130, 0.086, 0.096),
    (1.499, 0.072, 0.066, 0.074),
)

PELVIS = ((1.010, 0.150, 0.112, 0.116), (0.968, 0.166, 0.116, 0.126), (0.920, 0.172, 0.106, 0.130), (0.872, 0.138, 0.090, 0.112), (0.834, 0.080, 0.064, 0.082), (0.808, 0.030, 0.034, 0.044))
COLLAR = ((1.452, 0.110, 0.100, 0.104, 0.0), (1.498, 0.092, 0.086, 0.096, 0.014), (1.532, 0.082, 0.078, 0.090, 0.022))

ARM = (
    (0.118, 0.062, 0.062, 0.062, 0.062),
    (0.164, 0.096, 0.098, 0.094, 0.090),
    (0.218, 0.108, 0.108, 0.100, 0.104),
    (0.276, 0.100, 0.100, 0.094, 0.108),
    (0.336, 0.090, 0.092, 0.086, 0.100),
    (0.396, 0.086, 0.092, 0.080, 0.104),
    (0.448, 0.092, 0.100, 0.086, 0.108),
    (0.500, 0.088, 0.090, 0.082, 0.100),
    (0.556, 0.078, 0.078, 0.072, 0.086),
    (0.608, 0.074, 0.072, 0.068, 0.080),
    (0.646, 0.078, 0.078, 0.072, 0.082),
    (0.664, 0.056, 0.056, 0.054, 0.058),
    (0.668, 0.060, 0.060, 0.058, 0.062),
    (0.718, 0.055, 0.055, 0.052, 0.054),
    (0.722, 0.038, 0.038, 0.034, 0.034),
)

CARRIER = (
    (1.060, 0.188, 0.152, 0.152),
    (1.150, 0.190, 0.158, 0.156),
    (1.240, 0.202, 0.166, 0.160),
    (1.330, 0.214, 0.168, 0.164),
    (1.415, 0.196, 0.142, 0.150),
    (1.468, 0.158, 0.114, 0.124),
)


def loft(name, rings, weight, cap0=False, cap1=False, sharp=34, seed=0, regular=False):
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces, uvs = [], []
    circ = sum(sum((r[(i + 1) % n] - r[i]).length for i in range(n)) for r in rings) / len(rings)
    run = [0.0]

    for a, b in zip(rings, rings[1:]):
        run.append(run[-1] + sum((q - p).length for p, q in zip(a, b)) / n)

    def uv(j, i):
        return ((i + 0.5 * (j % 2)) / n * circ, run[j])

    for j in range(len(rings) - 1):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            c, d = a + n, b + n
            ua, ub, uc, ud = uv(j, i), uv(j, i + 1), uv(j + 1, i), uv(j + 1, i + 1)

            if not regular and noise(i, j, seed + 5) > 0.35:
                faces += [(a, b, c), (c, b, d)] if j % 2 else [(a, b, d), (a, d, c)]
                uvs += [(ua, ub, uc), (uc, ub, ud)] if j % 2 else [(ua, ub, ud), (ua, ud, uc)]
            else:
                faces += [(a, b, d), (a, d, c)] if j % 2 else [(a, b, c), (c, b, d)]
                uvs += [(ua, ub, ud), (ua, ud, uc)] if j % 2 else [(ua, ub, uc), (uc, ub, ud)]

    for cap, j in ((cap0, 0), (cap1, len(rings) - 1)):
        if not cap:
            continue

        centre = sum(rings[j], Vector()) / n
        verts.append(centre)
        pole = len(verts) - 1
        base = (circ * (1.3 if j else 1.6), run[j])
        span = [rings[j][i] - centre for i in range(n)]
        axis = min(range(3), key=lambda k: max(abs(s[k]) for s in span))
        keep = [k for k in range(3) if k != axis]

        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            faces.append((a, b, pole))
            uvs.append(((base[0] + span[i][keep[0]], base[1] + span[i][keep[1]]), (base[0] + span[(i + 1) % n][keep[0]], base[1] + span[(i + 1) % n][keep[1]]), base))

    ob = add(name, verts, faces, weight, uvs, sharp)
    paths = [sum(r, Vector()) / n for r in rings]
    outward(ob, lambda p: min(paths, key=lambda q: (q - p).length_squared))

    return ob


def facet(ring, centre, axis, j, rows, radial, axial, seed):
    out = []

    for i, p in enumerate(ring):
        d = p - centre
        d -= axis * d.dot(axis)
        d.normalize()
        ends = 0.0 if j in (0, rows - 1) else 1.0
        out.append(p + d * (radial * noise(i, j, seed) * (0.4 + 0.6 * ends)) + axis * (axial * noise(j, i, seed + 17) * ends))

    return out


def limbs(rows, n, axis, at, across, front, radial, axial, seed, name, weight="body", swell=1.0, folds=()):
    rings = []

    for j, row in enumerate(rows):
        t, rf, rb, ro, ri = row[:5]
        centre = at(row)
        off = 0.5 * (j % 2)
        ring = ok.limb_ring(centre, across, front, rf * swell, rb * swell, ro * swell, ri * swell, n, off, 2.25)

        for ft, angle, amp, wide in folds:
            if abs(t - ft) > 0.001:
                continue

            for i in range(n):
                th = math.tau * (i + off) / n
                k = math.exp(-(math.atan2(math.sin(th - angle), math.cos(th - angle)) / wide) ** 2)
                d = (ring[i] - centre).normalized()
                ring[i] += d * (amp * k)

        small = 0.0 if j >= len(rows) - 2 else 1.0
        rings.append(facet(ring, centre, axis, j, len(rows), radial * small, axial * small, seed))

    return loft(name, rings, weight, False, False, 34, seed)


def legs(rows=LEG, n=11, radial=0.0085, axial=0.017, swell=1.0, seed=3):
    folds = ((0.306, 0.3, 0.016, 0.7), (0.350, -2.4, 0.014, 0.8), (0.508, 3.14, 0.014, 0.8), (0.772, 1.4, 0.012, 0.7), (0.842, -0.7, 0.010, 0.7), (0.398, 1.9, 0.010, 0.6))
    out = {}

    for side, sx in (("L", 1.0), ("R", -1.0)):
        out[side] = limbs(rows, n, Z, lambda r, sx=sx: Vector((sx * r[5], r[6], r[0])), X * sx, -Y, radial, axial, seed + (0 if sx > 0 else 40), "body_low_leg" + side, "body", swell, folds)

    return out


def arms(rows=ARM, n=11, radial=0.007, axial=0.014, swell=1.0, seed=9):
    folds = ((0.448, 3.14, 0.014, 0.9), (0.276, -1.2, 0.010, 0.7), (0.646, 1.6, 0.010, 0.8), (0.396, 0.6, -0.008, 0.6))
    out = {}

    for side, sx in (("L", 1.0), ("R", -1.0)):
        out[side] = limbs(rows, n, X * sx, lambda r, sx=sx: Vector((sx * r[0], 0.064, 1.441 - (0.004 if r[0] > 0.25 else 0.0))), Z, -Y, radial, axial, seed + (0 if sx > 0 else 40), "body_low_arm" + side, "body", swell, folds)

    return out


SLEEVE = (
    (0.118, 0.062, 0.062, 0.062, 0.062),
    (0.166, 0.092, 0.092, 0.092, 0.088),
    (0.218, 0.096, 0.096, 0.094, 0.094),
    (0.282, 0.084, 0.086, 0.082, 0.088),
    (0.346, 0.074, 0.078, 0.072, 0.082),
    (0.402, 0.070, 0.076, 0.068, 0.080),
    (0.430, 0.064, 0.082, 0.070, 0.078),
    (0.449, 0.050, 0.072, 0.058, 0.062),
    (0.468, 0.056, 0.088, 0.070, 0.076),
    (0.488, 0.050, 0.074, 0.060, 0.064),
    (0.512, 0.068, 0.080, 0.074, 0.080),
    (0.566, 0.070, 0.070, 0.068, 0.076),
    (0.618, 0.058, 0.058, 0.056, 0.062),
    (0.648, 0.050, 0.050, 0.049, 0.052),
    (0.656, 0.058, 0.058, 0.056, 0.060),
    (0.704, 0.054, 0.054, 0.051, 0.053),
    (0.722, 0.040, 0.040, 0.036, 0.036),
)


def sleeves(rows=SLEEVE, n=11, radial=0.0022, axial=0.004, seed=9, swell=1.0):
    out = {}

    for side, sx in (("L", 1.0), ("R", -1.0)):
        rings = []

        for j, row in enumerate(rows):
            x, rf, rb, rt, ru = row[:5]
            centre = Vector((sx * x, 0.064, 1.441 - (0.004 if x > 0.25 else 0.0)))
            ring = ok.limb_ring(centre, Z, -Y, rf * swell, rb * swell, rt * swell, ru * swell, n, 0.5 * (j % 2), 2.15)
            calm = 0.0 if j in (0, 6, 7, 8, 9, 10) or j >= len(rows) - 4 else 1.0
            rings.append(facet(ring, centre, X * sx, j, len(rows), radial * calm, axial * calm, seed + (0 if sx > 0 else 40)))

        ob = loft("body_low_arm" + side, rings, "body", False, False, 36, seed, True)
        ob["bend"] = True
        out[side] = ob

    return out


def torso(rows=TORSO, n=15, radial=0.006, axial=0.012, seed=21):
    rings = []

    for j, (z, rx, rf, rb) in enumerate(rows):
        centre = Vector((0, 0.012, z))
        ring = ok.limb_ring(centre, X, -Y, rf, rb, rx, rx, n, 0.5 * (j % 2), 2.4)
        small = 1.0 if j < len(rows) - 3 else 0.0
        rings.append(facet(ring, centre, Z, j, len(rows), radial * small, axial * small, seed))

    return loft("body_low_torso", rings, "body", False, True, 34, seed)


def pelvis(rows=PELVIS, n=14):
    rings = [ok.limb_ring(Vector((0, 0.012, z)), X, -Y, rf, rb, rx, rx, n, 0.5 * (j % 2), 2.4) for j, (z, rx, rf, rb) in enumerate(rows)]

    return loft("body_low_pelvis", rings, "body", False, True, 40, 31)


def block(name, size, at, weight, yaw=0.0, pitch=0.0):
    rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pitch, 3, "X")
    at = Vector(at)
    w, d, h = size[0] / 2, size[1] / 2, size[2] / 2
    verts = [at + rot @ Vector((x, y, z)) for x in (-w, w) for y in (-d, d) for z in (-h, h)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)]
    ob = add(name, verts, faces, weight, None, 30)
    outward(ob, lambda p: at)

    return ob


def chunk_pouch(name, size, at, yaw, weight, flap=True, strap=True, pitch=0.0):
    w, d, h = size
    rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pitch, 3, "X")
    at = Vector(at)
    box(name, size, at, weight, min(w, d) * 0.22, yaw, pitch, taper=0.95)

    if flap:
        top = at + rot @ Vector((0, -0.004, h * 0.34))
        box(name + "_flap", (w + 0.008, d + 0.012, h * 0.34), top, weight, 0.008, yaw, pitch)

    if strap:
        face = at + rot @ Vector((0, -d / 2 - 0.0085, h * 0.12))
        box(name + "_tab", (w * 0.2, 0.010, h * 0.34), face, weight, 0.003, yaw, pitch)
        snap = at + rot @ Vector((0, -d / 2 - 0.016, h * 0.02))
        box(name + "_snap", (w * 0.26, 0.008, h * 0.09), snap, weight, 0.0026, yaw, pitch)


def carrier(rows=CARRIER, weight="trunk", strap_x=0.108, width=0.072):
    ok.vest_panel(rows, "plate_front", (1.064, 1.15, 1.245, 1.33, 1.385, 1.428), (50, 54, 55, 49, 37, 30), 6, 0.030, 0.0, 0, weight)
    ok.vest_panel(rows, "plate_back", (1.064, 1.17, 1.28, 1.36, 1.42, 1.452), (52, 56, 58, 51, 42, 30), 6, 0.030, 0.0, 180, weight)

    for side, c in (("L", 83), ("R", -83)):
        ok.vest_panel(rows, "cummer" + side, (1.070, 1.150, 1.240), (37, 39, 35), 3, 0.020, -0.006, c, weight)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        path = ((strap_x - 0.008, -0.158, 1.392, width - 0.008), (strap_x + 0.006, -0.130, 1.468, width), (strap_x + 0.018, -0.058, 1.536, width + 0.004), (strap_x + 0.020, 0.032, 1.546, width + 0.006), (strap_x + 0.010, 0.114, 1.514, width), (strap_x - 0.006, 0.170, 1.420, width - 0.010))
        rings = []

        for k, (x, y, z, w) in enumerate(path):
            a = Vector(path[max(k - 1, 0)][:3])
            b = Vector(path[min(k + 1, len(path) - 1)][:3])
            t = (b - a).normalized()
            up = Vector((0, t.z, -t.y)).normalized()

            if up.dot(Vector((0, y - 0.012, z - 1.36))) < 0:
                up = -up

            c = Vector((sx * x, y, z))
            rings.append([c + X * (-w / 2) - up * 0.012, c + X * (-w / 2 + 0.012) + up * 0.022, c + X * (w / 2 - 0.012) + up * 0.022, c + X * (w / 2) - up * 0.012])

        tube("strap" + side, rings, [0] * len(rings), weight, True, True, True, 36)
        box("strappad" + side, (width * 0.72, 0.030, 0.072), (sx * (strap_x + 0.004), -0.150, 1.452), weight, 0.010, pitch=math.radians(-34))
        box("strapbuckle" + side, (width * 0.62, 0.022, 0.030), (sx * (strap_x - 0.004), -0.184, 1.402), weight, 0.006, pitch=math.radians(-22))


def belt(tree, weight="body_gear", z=0.962, depth=0.020):
    band_ring("belt", tree, Vector((0, 0.012, 0)), 24, z - 0.032, z + 0.030, 0.004, depth, weight)
    front, d = surface(tree, (0.0, 0.012), 0.0, z, depth + 0.008)
    box("buckle", (0.092, 0.022, 0.058), front, weight, 0.008)

    for sx in (-1, 1):
        block(f"buckle_bar{sx + 1}", (0.018, 0.016, 0.036), front + d * 0.011 + X * (sx * 0.022), weight)

    for k, angle in enumerate((26, -26, 112, -112, 168, -168)):
        a = math.radians(angle)
        p, n = surface(tree, (0.0, 0.012), a, z, depth + 0.003)
        block(f"beltloop{k}", (0.022, 0.014, 0.072), p, weight, a)


def belt_pouches(tree, spec, weight="body_gear"):
    for name, angle, size, z in spec:
        a = math.radians(angle)
        p, d = surface(tree, (0.0, 0.012), a, z, 0.018 + size[1] * 0.42)
        chunk_pouch(name, size, p, a, weight)


def leg_straps(tree, side, sx, rows, weight="legs"):
    centre = Vector((sx * 0.103, 0.0, 0))

    for k, (z0, z1, tilt) in enumerate(rows):
        band_ring(f"legstrap{side}{k}", tree, centre, 12, z0, z1, 0.004, 0.016, weight, tilt * sx)
        for m, angle in enumerate((sx * 18,)):
            a = math.radians(angle)
            zc = (z0 + z1) / 2 + tilt * sx * math.sin(a)
            p, d = surface(tree, (centre.x, centre.y), a, zc, 0.026)
            box(f"legbuckle{side}{k}", (0.056, 0.022, (z1 - z0) + 0.012), p, weight, 0.007, a)
            block(f"legbar{side}{k}", (0.016, 0.012, (z1 - z0) + 0.002), p + d * 0.012, weight, a)


def holster(leg, side="R", sx=-1.0, z=0.752):
    tree = tree_of(leg[side])
    centre = Vector((sx * 0.103, 0.0, 0))
    out = lambda h: centre.x + sx * (reach(tree, Vector((centre.x, centre.y, h)), X * sx) or 0.11)
    leg_straps(tree, side, sx, ((z + 0.040, z + 0.078, 0.010), (z - 0.074, z - 0.036, 0.006)))
    bone = f"rigid:DEF-thigh.{side}"
    x = out(z)
    box("platform", (0.030, 0.132, 0.196), (x + sx * 0.008, -0.006, z + 0.012), bone, 0.012)
    box("holster", (0.064, 0.086, 0.170), (x + sx * 0.048, -0.020, z - 0.004), bone, 0.022, pitch=math.radians(-6), taper=0.76)
    box("holster_hood", (0.072, 0.096, 0.040), (x + sx * 0.048, -0.028, z + 0.090), bone, 0.012, pitch=math.radians(-6))
    box("holster_clip", (0.024, 0.050, 0.060), (x + sx * 0.084, -0.020, z + 0.030), bone, 0.008)
    box("grip", (0.036, 0.048, 0.098), (x + sx * 0.048, 0.004, z + 0.146), bone, 0.013, pitch=math.radians(-28))
    box("slide_end", (0.034, 0.070, 0.036), (x + sx * 0.048, -0.040, z + 0.120), bone, 0.008, pitch=math.radians(-8))
    top = out(z + 0.1)
    ok.hanger("hanger" + side, [((sx * 0.176, 0.0, 0.962), (1, 0, 0)), ((top + sx * 0.022, 0.0, z + 0.148), (1, 0, 0)), ((top + sx * 0.018, 0.0, z + 0.094), (1, 0, 0))], 0.052, 0.018, "legs")


def leg_rig(leg, side="L", sx=1.0, z=0.750, pouches=1):
    tree = tree_of(leg[side])
    centre = Vector((sx * 0.103, 0.0, 0))
    out = lambda h: centre.x + sx * (reach(tree, Vector((centre.x, centre.y, h)), X * sx) or 0.11)
    leg_straps(tree, side, sx, ((z + 0.036, z + 0.074, 0.008), (z - 0.078, z - 0.040, 0.006)))
    bone = f"rigid:DEF-thigh.{side}"
    x = out(z)
    box("platformL", (0.026, 0.124, 0.170), (x + sx * 0.006, -0.004, z + 0.006), bone, 0.010)

    for k in range(pouches):
        y = -0.004 + (k - (pouches - 1) / 2) * 0.060
        chunk_pouch(f"legpouch{k}", (0.106 / pouches + 0.010, 0.058, 0.138), (x + sx * 0.044, y, z - 0.004), sx * math.radians(90), bone)

    top = out(z + 0.1)
    ok.hanger("hanger" + side, [((sx * 0.176, 0.0, 0.962), (1, 0, 0)), ((top + sx * 0.022, 0.0, z + 0.128), (1, 0, 0)), ((top + sx * 0.018, 0.0, z + 0.078), (1, 0, 0))], 0.052, 0.018, "legs")


HEX = ((-0.040, -0.086), (0.040, -0.086), (0.074, -0.040), (0.074, 0.040), (0.042, 0.080), (-0.042, 0.080), (-0.074, 0.040), (-0.074, -0.040))


def knees(leg, z=0.505, grow=1.06, bone_prefix="DEF-shin"):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        tree = tree_of(leg[side])
        facing = Vector((math.sin(math.radians(sx * 8)), -math.cos(math.radians(sx * 8)), 0))
        centre = Vector((sx * 0.103, 0.0, z))
        bone = f"rigid:{bone_prefix}.{side}"
        soft = [(u * 1.04 * grow, w * 1.14 * grow) for u, w in HEX]
        pad("kneesoft" + side, tree, centre, facing, Z, soft, ((-0.020, 1.0, 1.0), (0.014, 1.0, 1.0), (0.026, 0.88, 0.90)), bone, 0.9)
        cap = [(u * 0.95 * grow, w * grow) for u, w in HEX]
        pad("kneecap" + side, tree, centre + Z * 0.002, facing, Z, cap, ((0.016, 1.0, 1.0), (0.046, 0.97, 0.97), (0.064, 0.70, 0.74), (0.070, 0.60, 0.64)), bone, 0.7)
        plate = [(u * 0.50 * grow, w * 0.52 * grow) for u, w in HEX]
        pad("kneeplate" + side, tree, centre + Z * 0.002, facing, Z, plate, ((0.060, 1.0, 1.0), (0.082, 0.92, 0.92), (0.086, 0.66, 0.66)), bone, 0.55)

        for k, (z0, z1) in enumerate(((z + 0.050, z + 0.078), (z - 0.080, z - 0.052))):
            band_ring(f"kneestrap{side}{k}", tree, Vector((sx * 0.103, 0.004, 0)), 10, z0, z1, 0.003, 0.012, "legs")


SHOE = (
    (0.132, 0.040, 0.138),
    (0.116, 0.064, 0.174),
    (0.076, 0.076, 0.196),
    (0.024, 0.075, 0.178),
    (-0.028, 0.073, 0.148),
    (-0.082, 0.079, 0.128),
    (-0.134, 0.080, 0.120),
    (-0.180, 0.070, 0.108),
    (-0.206, 0.044, 0.084),
)


def boots(top=0.272, x=0.103, lace=True):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        x0 = sx * x
        w = f"boot:{side}"
        rings = []

        for y, hw, t in SHOE:
            zc, rz = (t + 0.044) / 2, (t - 0.044) / 2
            rings.append([Vector((x0 + a, y, zc + b)) for a, b in rk.superellipse(hw, rz, 10, 2.8, math.pi / 2)])

        tube("boot" + side, rings, [0] * len(rings), w, True, True, True, 36)
        outline = [(x0 + hw + 0.011, y + (-0.010 if y < -0.17 else 0.008 if y > 0.1 else 0.0)) for y, hw, _ in SHOE] + [(x0 - hw - 0.011, y + (-0.010 if y < -0.17 else 0.008 if y > 0.1 else 0.0)) for y, hw, _ in SHOE[::-1]]
        soles = ((0.0, 0.93), (0.012, 1.03), (0.034, 1.03), (0.040, 0.955), (0.054, 0.99), (0.060, 0.94))
        rings = [[Vector((x0 + (px - x0) * k, y * (0.99 + 0.01 * k), z + (0.008 if z > 0 and y < -0.14 else 0.0) + (0.014 if z == 0 and -0.07 < y < 0.0 else 0.0))) for px, y in outline] for z, k in soles]
        tube("sole" + side, rings, [0] * len(soles), w, True, True, True, 30)

        for k, (y, hw) in enumerate(((-0.160, 0.080), (-0.104, 0.089), (0.056, 0.083), (0.108, 0.068))):
            for m, edge in enumerate((-1, 1)):
                block(f"tread{side}{k}{m}", (0.022, 0.030, 0.026), (x0 + edge * (hw + 0.004), y, 0.015), w)

        shaft = ((0.130, 0.064, 0.082, 0.036), (0.190, 0.066, 0.074, 0.032), (0.236, 0.072, 0.080, 0.030), (top, 0.076, 0.086, 0.028))
        rings = [[Vector((x0 + a, cy + b, z)) for a, b in rk.superellipse(rx, ry, 11, 2.4, math.pi / 2)] for z, rx, ry, cy in shaft]
        tube("shaft" + side, rings, [0] * len(rings), w, False, False, True, 36)
        cuff = ((top - 0.020, 0.078, 0.088), (top - 0.012, 0.088, 0.100), (top + 0.010, 0.086, 0.098), (top + 0.016, 0.070, 0.080))
        rings = [[Vector((x0 + a, 0.028 + b, z)) for a, b in rk.superellipse(rx, ry, 11, 2.4, math.pi / 2)] for z, rx, ry in cuff]
        tube("bootcollar" + side, rings, [0] * len(rings), w, False, False, True, 36)
        toe = [[Vector((x0 + a, y, 0.076 + b)) for a, b in rk.superellipse(hw, hh, 10, 2.6, math.pi / 2)] for y, hw, hh in ((-0.142, 0.086, 0.052), (-0.188, 0.078, 0.042), (-0.216, 0.052, 0.024))]
        tube("toecap" + side, toe, [0] * 3, w, False, True, True, 32)
        heel = [[Vector((x0 + a, y, 0.096 + b)) for a, b in rk.superellipse(hw, hh, 10, 2.6, math.pi / 2)] for y, hw, hh in ((0.080, 0.084, 0.056), (0.122, 0.076, 0.054), (0.146, 0.048, 0.040))]
        tube("heelcup" + side, heel, [0] * 3, w, False, True, True, 32)
        spine = ((-0.124, 0.124), (-0.090, 0.134), (-0.056, 0.148), (-0.036, 0.172), (-0.040, 0.204), (-0.050, 0.236), (-0.058, top - 0.008))
        rings = [[Vector((x0 + dx, y - lift, z + lift * 0.9)) for dx, lift in ((-0.034, -0.008), (-0.020, 0.007), (0.020, 0.007), (0.034, -0.008))] for y, z in spine]
        tube("boottongue" + side, rings, [0] * len(rings), w, False, False, False, 45)

        if lace:
            for k in range(len(spine) - 1):
                (y0, z0), (y1, z1) = spine[k], spine[k + 1]

                for flip in (-1, 1):
                    a = Vector((x0 - 0.028 * flip, y0 - 0.015, z0 + 0.010))
                    b = Vector((x0 + 0.028 * flip, y1 - 0.015, z1 + 0.010))
                    across = (b - a).cross(Vector((0, -1, 0.6))).normalized() * 0.0045
                    up = Vector((0, -0.003, 0.002)) * (1 if flip > 0 else 0)
                    add(f"bootlace{side}{k}{flip + 1}", [a - across + up, a + across + up, b + across + up, b - across + up], [(0, 1, 2, 3)], w)


def hand_gear(patch_side="L", wrist=True):
    for side, sx in (("L", 1.0), ("R", -1.0)):
        w = f"rigid:DEF-hand.{side}"
        box("handpad" + side, (0.052, 0.066, 0.016), (sx * 0.772, 0.067, 1.478), w, 0.007, taper=0.92)

        if wrist:
            rows = ((0.676, 0.060, 0.058), (0.680, 0.068, 0.066), (0.700, 0.067, 0.065), (0.704, 0.058, 0.055))
            rings = [[Vector((sx * x, 0.066 + a, 1.439 + b)) for a, b in rk.superellipse(ry, rz, 8, 2.5)] for x, ry, rz in rows]
            tube("wriststrap" + side, rings, [0] * len(rows), f"glove:{side}", False, False, True, 36)
            block("wristtab" + side, (0.028, 0.040, 0.014), (sx * 0.690, 0.066, 1.510), f"glove:{side}")

    box("handpatch" + patch_side, (0.030, 0.036, 0.008), ((1.0 if patch_side == "L" else -1.0) * 0.766, 0.062, 1.489), f"rigid:DEF-hand.{patch_side}", 0.003)


def goggle(name_prefix, rows, spread=76, strap=True, frame_depth=1.05, weight="rigid:DEF-head"):
    n = 12
    out = []

    for j, (z, rx, ry) in enumerate(rows):
        ring = []

        for i in range(n + 1):
            a = math.radians(lerp(-spread, spread, i / n))
            lift = 0.016 * max(0.0, 1 - abs(a) / 0.40) if j == 0 else 0.0
            sag = -0.006 * (abs(a) / 1.35) ** 3 * (1 - j / (len(rows) - 1))
            ring.append(Vector((math.sin(a) * rx, 0.006 - math.cos(a) * ry, z + lift + sag)))

        out.append(ring)

    tube("visor", out, [0] * len(rows), weight, False, False, False, 60)

    for tag, base, dz, h in (("top", out[-1], -0.003, 0.013), ("low", out[0], -0.010, 0.012)):
        inner = [Vector((p.x * 0.99, 0.006 + (p.y - 0.006) * 0.99, p.z + dz)) for p in base]
        front = [Vector((p.x * frame_depth, 0.006 + (p.y - 0.006) * frame_depth, p.z + dz + h * 0.25)) for p in base]
        front2 = [Vector((p.x * frame_depth, 0.006 + (p.y - 0.006) * frame_depth, p.z + dz + h * 0.85)) for p in base]
        back = [Vector((p.x * 0.97, 0.006 + (p.y - 0.006) * 0.97, p.z + dz + h)) for p in base]
        tube(name_prefix + tag, [inner, front, front2, back], [0] * 4, weight, False, False, False, 40)

    zc = (rows[0][0] + rows[-1][0]) / 2

    for side, sx in (("L", 1.0), ("R", -1.0)):
        box(name_prefix + "arm" + side, (0.016, 0.060, 0.036), (sx * 0.118, -0.036, zc + 0.002), weight, 0.005, sx * math.radians(-16))

    if strap:
        rings = [[], [], [], []]

        for i in range(15):
            th = math.radians(lerp(70, 290, i / 14))

            for k, (z, m) in enumerate(((zc - 0.020, 0.95), (zc - 0.017, 1.0), (zc + 0.017, 1.0), (zc + 0.020, 0.95))):
                rings[k].append(Vector((math.sin(th) * 0.118 * m, 0.008 - math.cos(th) * 0.130 * m, z)))

        tube(name_prefix + "strap", rings, [0] * 4, weight, False, False, False, 40)


def cloth_patch(name, rows, weight, seed, jitter=0.006, thick=0.008, sharp=34, back=False):
    grid, normals = [], []

    for j, row in enumerate(rows):
        line, norm = [], []

        for i, (p, n) in enumerate(row):
            p, n = Vector(p), Vector(n).normalized()
            edge = 0.0 if j in (0, len(rows) - 1) or i in (0, len(row) - 1) else 1.0
            line.append(p + n * (jitter * noise(i, j, seed) * edge))
            norm.append(n)

        grid.append(line)
        normals.append(norm)

    return slab(name, grid, normals, thick, weight, sharp, 0.003, back)


def wrap_shell(name, rows, weight, n=16, seed=41, jitter=0.006, thick=0.016, cy=0.012, power=2.3, sharp=34, back=False):
    grid = []

    for j, (z, rx, rf, rb, gap) in enumerate(rows):
        line = []

        for i in range(n + 1):
            a = math.radians(lerp(gap, 360 - gap, i / n))
            s, c = math.sin(a), math.cos(a)
            ry = rf if c > 0 else rb
            p = Vector((ok.spow(s, 2 / power) * rx, cy - ok.spow(c, 2 / power) * ry, z))
            line.append((p, Vector((s / rx, -c / ry, 0.0)).normalized()))

        grid.append(line)

    return cloth_patch(name, grid, weight, seed, jitter, thick, sharp, back)


def backpack(weight="trunk", y=0.236, z=1.268, size=(0.270, 0.104, 0.318)):
    box("pack", size, (0.0, y, z), weight, 0.040, taper=0.90)
    box("pack_flap", (size[0] - 0.038, 0.052, 0.092), (0.0, y + 0.046, z + 0.110), weight, 0.022)
    box("pack_pocket", (size[0] - 0.074, 0.050, 0.150), (0.0, y + 0.056, z - 0.040), weight, 0.018)
    box("pack_pocketlid", (size[0] - 0.062, 0.062, 0.042), (0.0, y + 0.058, z + 0.032), weight, 0.012)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        box("pack_side" + side, (0.050, 0.070, 0.170), (sx * (size[0] / 2 + 0.015), y - 0.004, z - 0.042), weight, 0.016)
        block("pack_strap" + side, (0.028, 0.016, size[2] - 0.068), (sx * 0.064, y + 0.084, z), weight)
        block("pack_clip" + side, (0.044, 0.018, 0.030), (sx * 0.064, y + 0.094, z + 0.072), weight)
