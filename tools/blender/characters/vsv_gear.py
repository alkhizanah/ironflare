import math

import bpy
from mathutils import Vector

import opkit as ok
import vsv_shapes as s
from vsv_shapes import SIDES, X, Y, Z

LEGS = (
    (0.962, 0.094, 0.096, 0.090, 0.076, 0.082, 0.004, 0.0, 0.0, 0.00),
    (0.905, 0.106, 0.116, 0.108, 0.086, 0.090, 0.000, 0.0, 0.0, 0.01),
    (0.850, 0.103, 0.108, 0.114, 0.086, 0.097, -0.002, 0.5, 0.012, 0.06),
    (0.795, 0.108, 0.104, 0.116, 0.084, 0.099, -0.002, 0.0, -0.014, 0.09),
    (0.738, 0.098, 0.096, 0.106, 0.080, 0.100, -0.003, 0.5, 0.018, 0.09),
    (0.682, 0.106, 0.096, 0.112, 0.083, 0.100, -0.003, 0.0, -0.012, 0.10),
    (0.628, 0.090, 0.086, 0.098, 0.076, 0.100, -0.001, 0.5, 0.016, 0.09),
    (0.575, 0.090, 0.082, 0.094, 0.074, 0.099, 0.000, 0.0, -0.010, 0.06),
    (0.532, 0.080, 0.074, 0.084, 0.070, 0.099, 0.002, 0.5, 0.000, 0.02),
    (0.490, 0.086, 0.092, 0.092, 0.074, 0.100, 0.005, 0.0, 0.012, 0.06),
    (0.446, 0.084, 0.098, 0.096, 0.076, 0.101, 0.008, 0.5, -0.020, 0.10),
    (0.404, 0.104, 0.114, 0.114, 0.088, 0.102, 0.012, 0.0, 0.026, 0.13),
    (0.366, 0.100, 0.112, 0.110, 0.084, 0.102, 0.017, 0.5, -0.030, 0.13),
    (0.330, 0.110, 0.118, 0.120, 0.092, 0.103, 0.020, 0.0, 0.024, 0.14),
    (0.298, 0.100, 0.108, 0.108, 0.084, 0.102, 0.024, 0.5, -0.018, 0.09),
    (0.278, 0.074, 0.084, 0.078, 0.066, 0.100, 0.028, 0.0, 0.004, 0.02),
    (0.258, 0.056, 0.064, 0.056, 0.052, 0.098, 0.030, 0.0, 0.000, 0.00),
)

ARMS = (
    (0.118, 0.060, 0.060, 0.060, 0.060, 0.0, 0.000, 0.00),
    (0.162, 0.088, 0.090, 0.088, 0.082, 0.0, 0.000, 0.00),
    (0.206, 0.098, 0.100, 0.098, 0.092, 0.0, 0.006, 0.03),
    (0.250, 0.090, 0.092, 0.090, 0.088, 0.5, -0.012, 0.08),
    (0.296, 0.096, 0.098, 0.092, 0.098, 0.0, 0.018, 0.09),
    (0.340, 0.082, 0.084, 0.080, 0.084, 0.5, -0.016, 0.09),
    (0.384, 0.090, 0.092, 0.084, 0.098, 0.0, 0.018, 0.10),
    (0.424, 0.072, 0.078, 0.072, 0.078, 0.5, -0.014, 0.08),
    (0.466, 0.088, 0.094, 0.082, 0.098, 0.0, 0.020, 0.10),
    (0.508, 0.076, 0.080, 0.074, 0.082, 0.5, -0.016, 0.09),
    (0.550, 0.088, 0.088, 0.084, 0.092, 0.0, 0.018, 0.10),
    (0.592, 0.072, 0.072, 0.070, 0.074, 0.5, -0.012, 0.08),
    (0.626, 0.080, 0.080, 0.076, 0.084, 0.0, 0.012, 0.07),
    (0.652, 0.060, 0.062, 0.058, 0.064, 0.5, -0.004, 0.03),
    (0.668, 0.068, 0.068, 0.065, 0.071, 0.0, 0.004, 0.03),
    (0.680, 0.054, 0.054, 0.052, 0.054, 0.0, 0.000, 0.00),
    (0.683, 0.064, 0.064, 0.061, 0.063, 0.0, 0.000, 0.00),
    (0.718, 0.060, 0.060, 0.057, 0.059, 0.0, 0.000, 0.00),
    (0.722, 0.040, 0.040, 0.036, 0.036, 0.0, 0.000, 0.00),
)


def apart(rows, swell=1.0, margin=0.036):
    return tuple(row[:4] + (min(row[4], (row[5] - margin) / swell),) + row[5:] for row in rows)


def legs(points, n=14):
    width = s.curve(points)
    scale = lambda z, k: 1 + (width(z) - 1) * 0.3 if k == 4 else width(z)

    return ok.legs(apart(s.reshape(LEGS, scale, 0.0)), n, None, 2.25, (11, 29), 1.5)


def arms(points, n=12, top=0.4):
    thick = s.curve(points)
    scale = lambda x, k: 1 + (thick(x) - 1) * top if k == 3 else thick(x)

    return ok.arms(s.reshape(ARMS, scale, 0.0), n, (41, 53), 1.35)


def cloth_sheet(name, grid, thick, weight_of, sharp=34, centre=(0.0, 0.012)):
    nv, nu = len(grid), len(grid[0])
    verts, faces = [], []

    for layer in (0.5, -0.5):
        for row in grid:
            for p in row:
                out = Vector((p.x - centre[0], p.y - centre[1], 0)).normalized()
                verts.append(p + out * thick * layer)

    at = lambda k, j, i: k * nv * nu + j * nu + i

    for j in range(nv - 1):
        for i in range(nu - 1):
            faces.append((at(0, j, i), at(0, j + 1, i), at(0, j + 1, i + 1), at(0, j, i + 1)))
            faces.append((at(1, j, i), at(1, j, i + 1), at(1, j + 1, i + 1), at(1, j + 1, i)))

    edge = [(0, i) for i in range(nu)] + [(j, nu - 1) for j in range(1, nv)] + [(nv - 1, i) for i in range(nu - 2, -1, -1)] + [(j, 0) for j in range(nv - 2, 0, -1)]

    for a, b in zip(edge, edge[1:] + edge[:1]):
        faces.append((at(0, *a), at(0, *b), at(1, *b), at(1, *a)))

    ob = ok.add(name, verts, faces, "keep", None, sharp)
    probe = ob.data.polygons[0]
    out = Vector((probe.center.x - centre[0], probe.center.y - centre[1], 0))

    if probe.normal.dot(out) < 0:
        ob.data.flip_normals()

    skin(ob, weight_of)

    return ob


def skin(ob, weight_of):
    groups = {}

    for v in ob.data.vertices:
        for bone, w in weight_of(v.co).items():
            if w <= 0.001:
                continue

            if bone not in groups:
                groups[bone] = ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)

            groups[bone].add([v.index], w, "REPLACE")


def seat_split(prefixes, heights, table, top=1.34, inner=0.12, outer=0.22):
    for o in ok.PARTS:
        if not o.name.startswith(prefixes):
            continue

        names = {group.index: group.name for group in o.vertex_groups}

        for v in o.data.vertices:
            split = min(max((outer - abs(v.co.x)) / (outer - inner), 0.0), 1.0)

            if split <= 0:
                continue

            old = {names[e.group]: e.weight for e in v.groups if e.weight > 0}
            total = sum(old.values())

            if total <= 0:
                continue

            mix = {name: w / total * (1 - split) for name, w in old.items()}
            spine, chest, shin = (ok.table(tuple((z, row[k]) for z, row in zip(heights, table)) + ((top, 1.0 if k == 1 else 0.0),), v.co.z)[0] for k in range(3))
            left = min(max(0.5 + v.co.x / 0.16, 0.0), 1.0)

            for name, w in (("DEF-spine.001", spine), ("DEF-spine.003", chest), ("DEF-shin.L", shin * left), ("DEF-shin.R", shin * (1 - left))):
                mix[name] = mix.get(name, 0.0) + w * split

            for group in list(o.vertex_groups):
                group.remove([v.index])

            for name, w in sorted(mix.items(), key=lambda item: -item[1])[:4]:
                if w > 0.001:
                    (o.vertex_groups.get(name) or o.vertex_groups.new(name=name)).add([v.index], w, "REPLACE")

        o["weight"] = "keep"


def drape(thigh, high=1.0, low=0.62):
    def weights(co):
        t = min(max((high - co.z) / (high - low), 0.0), 1.0)
        share = thigh * t
        left = min(max(0.5 + co.x / 0.14, 0.0), 1.0)
        spine = min(max((co.z - 1.02) / 0.12, 0.0), 1.0)
        out = {"DEF-thigh.L": share * left, "DEF-thigh.R": share * (1 - left)}
        out["DEF-spine.001"] = (1 - share) * spine
        out["DEF-hips"] = (1 - share) * (1 - spine)

        return out

    return weights


def boxy(table, th, z, extra=0.0, power=0.82):
    rx, rf, rb = ok.table(table, z)
    sn, cs = math.sin(th), math.cos(th)
    ry = rf if cs > 0 else rb

    return Vector((ok.spow(sn, power) * (rx + extra), 0.012 - ok.spow(cs, power) * (ry + extra), z))


def knees(leg, scale=1.2, zc=0.522):
    for side, sx in SIDES:
        tree = ok.tree_of(leg[side])
        centre = Vector((sx * 0.099, 0.0, zc))
        bone = f"rigid:DEF-shin.{side}"
        soft = [(u * scale * 1.16, w * scale * 1.12) for u, w in ok.OCT]
        cap = [(u * scale, w * scale) for u, w in ok.OCT]
        ok.pad("kneesoft" + side, tree, centre, -Y, Z, soft, ((-0.018, 1.0, 1.0), (0.012, 1.0, 1.0), (0.022, 0.88, 0.9)), bone, 0.9)
        ok.pad("kneecap" + side, tree, centre + Z * 0.002, -Y, Z, cap, ((0.016, 0.98, 0.98), (0.042, 0.94, 0.95), (0.062, 0.62, 0.68)), bone, 0.75)

        for k, (z0, z1) in enumerate(((zc + 0.058, zc + 0.09), (zc - 0.082, zc - 0.052))):
            ok.band_ring(f"kneestrap{side}{k}", tree, Vector((sx * 0.098, 0.004, 0)), 14, z0, z1, 0.004, 0.01, f"rigid:DEF-shin.{side}" if k else f"rigid:DEF-thigh.{side}")


def thigh_straps(leg, rows=((0.79, 0.832, 0.012), (0.69, 0.728, 0.008))):
    for side, sx in SIDES:
        tree = ok.tree_of(leg[side])
        centre = Vector((sx * 0.099, -0.002, 0))

        for k, (z0, z1, tilt) in enumerate(rows):
            ok.band_ring(f"legstrap{side}{k}", tree, centre, 14, z0, z1, 0.004, 0.012, f"rigid:DEF-thigh.{side}", tilt * sx)
            a = math.radians(sx * 22)
            d = Vector((math.sin(a), -math.cos(a), 0))
            zc = (z0 + z1) / 2 + tilt * sx * math.sin(a)
            r = ok.reach(tree, Vector((centre.x, centre.y, zc)), d) + 0.022
            ok.box(f"legbuckle{side}{k}", (0.064, 0.02, 0.05), Vector((centre.x, centre.y, zc)) + d * r, f"rigid:DEF-thigh.{side}", 0.007, a)


def boots(width=1.16, tall=1.05):
    rows = tuple((y * (1.05 if y < 0 else 1.0), hw * width, top * tall) for y, hw, top in ok.BOOT)
    ok.boots(
        rows,
        sole_rows=((0.0, 0.97), (0.018, 1.05), (0.036, 1.05), (0.041, 0.96), (0.055, 0.99)),
        shaft=((0.13, 0.071, 0.088, 0.036), (0.19, 0.072, 0.080, 0.034), (0.24, 0.080, 0.088, 0.032), (0.292, 0.084, 0.094, 0.030)),
        cuff=((0.272, 0.088, 0.098), (0.280, 0.094, 0.104), (0.298, 0.093, 0.103), (0.305, 0.080, 0.090)),
        tread=0.009,
    )

    for side, sx in SIDES:
        x = sx * 0.1
        w = f"boot:{side}"
        s.arc("toecap" + side, ((0.052, 0.078, 0.094, -0.12), (0.072, 0.078, 0.095, -0.12), (0.094, 0.062, 0.074, -0.12), (0.104, 0.03, 0.04, -0.118)), 6, 100, w, sharp=30)
        ok.PARTS[-1].data.transform(__import__("mathutils").Matrix.Translation(Vector((x, 0, 0))))
        ok.box("bootheel" + side, (0.106, 0.034, 0.082), (x, 0.126, 0.098), w, 0.013)

        for k, (y, z) in enumerate(((-0.17, 0.028), (-0.1, 0.028), (0.07, 0.03), (0.122, 0.028))):
            ok.box(f"lug{side}{k}", (2 * (0.078 if abs(y) < 0.16 else 0.06) * width / 1.16 + 0.006, 0.026, 0.03), (x, y, z - 0.012), w, 0.005)


def flap_pouch(name, size, at, yaw, weight):
    ok.pouch(name, size, at, yaw, weight, True, True)


def holster(leg, side="R", drop=0.0):
    sx = 1.0 if side == "L" else -1.0
    tree = ok.tree_of(leg[side])
    centre = Vector((sx * 0.099, -0.002, 0))
    out = lambda z: centre.x + sx * (ok.reach(tree, Vector((centre.x, centre.y, z)), X * sx) or 0.1)
    bone = f"rigid:DEF-thigh.{side}"
    x = out(0.76 - drop)
    ok.box("platform", (0.028, 0.124, 0.19), (x + sx * 0.012, -0.002, 0.765 - drop), bone, 0.01)
    ok.box("holster", (0.062, 0.086, 0.168), (x + sx * 0.04, -0.012, 0.748 - drop), bone, 0.019, pitch=math.radians(-5), taper=0.82)
    ok.box("holsterhood", (0.07, 0.092, 0.038), (x + sx * 0.04, -0.019, 0.838 - drop), bone, 0.011, pitch=math.radians(-5))
    ok.box("pistolgrip", (0.036, 0.048, 0.1), (x + sx * 0.04, 0.012, 0.892 - drop), bone, 0.011, pitch=math.radians(-26))
    ok.box("pistolslide", (0.034, 0.052, 0.032), (x + sx * 0.04, -0.034, 0.87 - drop), bone, 0.006, pitch=math.radians(-12))
    ok.hanger("hanger" + side, [((sx * 0.178, 0.0, 0.955), (1, 0, 0)), ((x + sx * 0.026, 0.0, 0.9 - drop), (1, 0, 0)), ((x + sx * 0.018, 0.0, 0.84 - drop), (1, 0, 0))], 0.052, 0.015, "legs")


def helmet(prefix, widths, rim, n=14, bone="rigid:DEF-head"):
    rows = ((0.000, 1.0, 1.0, 1.0), (0.009, 0.972, 0.968, 0.972), (0.040, 0.944, 0.935, 0.944), (0.072, 0.828, 0.82, 0.848), (0.098, 0.596, 0.598, 0.626), (0.112, 0.29, 0.3, 0.32))
    rx0, rf0, rb0 = widths
    rings = []

    for k, (h, kx, kf, kb) in enumerate(rows):
        ring = []

        for i in range(n):
            th = math.tau * i / n
            sn, cs = math.sin(th), math.cos(th)
            ry = rf0 * kf if cs > 0 else rb0 * kb
            base = rim(th)
            z = ok.lerp(base, 1.708, min(h / 0.076, 1.0)) + h
            lip = 0.012 * max(cs, 0) ** 4 if k == 0 else 0.0
            ring.append(Vector((ok.spow(sn, 0.88) * rx0 * kx, 0.008 - ok.spow(cs, 0.88) * (ry + lip), z)))

        rings.append(ring)

    under = [Vector((v.x * 0.86, 0.008 + (v.y - 0.008) * 0.86, v.z + 0.012)) for v in rings[0]]
    ok.tube(prefix, [under] + rings, [0] * (len(rows) + 1), bone, False, True, True, 28)
    lip = [Vector((v.x * 1.025, 0.008 + (v.y - 0.008) * 1.025, v.z - 0.002)) for v in rings[0]]
    top = [Vector((v.x * 1.02, 0.008 + (v.y - 0.008) * 1.02, v.z + 0.012)) for v in rings[0]]
    ok.tube(prefix + "rim", [rings[0], lip, top, rings[1]], [0] * 4, bone, False, False, True, 28)


def pin_straps():
    for o in ok.PARTS:
        for prefix in ("legstrap", "legbuckle", "legbar", "kneestrap"):
            if not o.name.startswith(prefix):
                continue

            side, k = o.name[len(prefix)], o.name[len(prefix) + 1 : len(prefix) + 2]
            bone = "shin" if prefix == "kneestrap" and k == "1" else "thigh"
            o["weight"] = f"rigid:DEF-{bone}.{side}"


def prune(prefixes=(), suffixes=()):
    for o in list(ok.PARTS):
        if (prefixes and o.name.startswith(prefixes)) or (suffixes and o.name.endswith(suffixes)):
            ok.PARTS.remove(o)
            bpy.data.objects.remove(o)
