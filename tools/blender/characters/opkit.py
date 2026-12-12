import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import realkit as rk

BASE = os.path.expanduser(os.environ.get("BASE", "~/.cache/df-patches/realchar/work_swat2"))
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
PARTS = []


def lerp(a, b, t):
    return a + (b - a) * t


def table(rows, t):
    if t <= rows[0][0]:
        return rows[0][1:]

    for a, b in zip(rows, rows[1:]):
        if t <= b[0]:
            k = (t - a[0]) / (b[0] - a[0])

            return [lerp(p, q, k) for p, q in zip(a[1:], b[1:])]

    return rows[-1][1:]


def noise(i, j, seed):
    v = math.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453

    return (v - math.floor(v)) * 2 - 1


def add(name, verts, faces, weight, uvs=None, sharp=48):
    ob = rk.obj(name, verts, faces, "LOW")

    if uvs:
        layer = ob.data.uv_layers.new(name="UVMap")
        k = 0

        for poly, face_uv in zip(ob.data.polygons, uvs):
            for li, uv in zip(poly.loop_indices, face_uv):
                layer.data[li].uv = uv

    ob["weight"] = weight
    ob["sharp"] = sharp
    ob["unwrapped"] = bool(uvs)
    PARTS.append(ob)

    return ob


def adopt(ob, weight, sharp=40):
    rk.coll("LOW").objects.link(ob)

    for c in list(ob.users_collection):
        if c.name != "LOW":
            c.objects.unlink(ob)

    ob["weight"] = weight
    ob["sharp"] = sharp
    ob["unwrapped"] = False
    PARTS.append(ob)

    return ob


def outward(ob, centre):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    score = sum(f.normal.dot(f.calc_center_median() - centre(f.calc_center_median())) * f.calc_area() for f in bm.faces)

    if score < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    bm.to_mesh(ob.data)
    bm.free()


def tube(name, rings, offsets, weight, cap0=False, cap1=False, closed=True, sharp=46):
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces, uvs = [], []
    circ = sum(sum((r[(i + 1) % n] - r[i]).length for i in range(n if closed else n - 1)) for r in rings) / len(rings)
    wrap = n if closed else n - 1
    steps = wrap
    run = [0.0]

    for a, b in zip(rings, rings[1:]):
        run.append(run[-1] + sum((q - p).length for p, q in zip(a, b)) / n)

    def uv(j, i):
        return ((i + offsets[j]) / steps * circ, run[j])

    for j in range(len(rings) - 1):
        for i in range(wrap):
            a, b = j * n + i, j * n + (i + 1) % n
            c, d = a + n, b + n
            ua, ub, uc, ud = uv(j, i), uv(j, i + 1), uv(j + 1, i), uv(j + 1, i + 1)

            if offsets[j + 1] > offsets[j]:
                faces += [(a, b, c), (c, b, d)]
                uvs += [(ua, ub, uc), (uc, ub, ud)]
            elif offsets[j + 1] < offsets[j]:
                faces += [(a, b, d), (a, d, c)]
                uvs += [(ua, ub, ud), (ua, ud, uc)]
            else:
                faces.append((a, b, d, c))
                uvs.append((ua, ub, ud, uc))

    for cap, j in ((cap0, 0), (cap1, len(rings) - 1)):
        if not cap:
            continue

        centre = sum(rings[j], Vector()) / n
        verts.append(centre)
        pole = len(verts) - 1
        base = (circ * (1.3 if j else 1.6), run[j])
        span = [((rings[j][i] - centre).x, (rings[j][i] - centre).y, (rings[j][i] - centre).z) for i in range(n)]
        axis = min(range(3), key=lambda k: max(abs(s[k]) for s in span))
        keep = [k for k in range(3) if k != axis]

        for i in range(wrap):
            a, b = j * n + i, j * n + (i + 1) % n
            pa, pb = span[i], span[(i + 1) % n]
            faces.append((a, b, pole))
            uvs.append(((base[0] + pa[keep[0]], base[1] + pa[keep[1]]), (base[0] + pb[keep[0]], base[1] + pb[keep[1]]), base))

    ob = add(name, verts, faces, weight, uvs, sharp)
    paths = [sum(r, Vector()) / n for r in rings]

    def centre(p):
        return min(paths, key=lambda q: (q - p).length_squared)

    outward(ob, centre)

    return ob


def spow(v, p):
    return math.copysign(abs(v) ** p, v)


def limb_ring(centre, across, front, rf, rb, ro, ri, n, off, power, tilt=0.0, tilt_dir=0.0, along=None, jitter=0.0, bumps=(), seed=0, j=0):
    out = []

    for i in range(n):
        th = math.tau * (i + off) / n
        s, c = math.sin(th), math.cos(th)
        ra = ro if s > 0 else ri
        rc = rf if c > 0 else rb
        k = 1 + jitter * noise(i, j, seed)

        for at, amp, width in bumps:
            d = math.atan2(math.sin(th - at), math.cos(th - at))
            k += amp * math.exp(-(d / width) ** 2)

        p = centre + across * (spow(s, 2 / power) * ra * k) + front * (spow(c, 2 / power) * rc * k)

        if along is not None:
            p += along * (tilt * math.cos(th - tilt_dir))

        out.append(p)

    return out


def softened(rows, j, columns):
    a, b, c = rows[max(j - 1, 0)], rows[j], rows[min(j + 1, len(rows) - 1)]

    return [b[k] * 0.4 + (a[k] + c[k]) * 0.3 for k in columns]


def uneven(full, soft, phase, strength):
    n = len(full)

    return [s.lerp(f, strength * min(max(0.5 + 0.7 * math.cos(math.tau * i / n - phase), 0.0), 1.15)) for i, (f, s) in enumerate(zip(full, soft))]


def legs(rows, n=16, bumps_at=None, power=2.25, seeds=(11, 29), strength=1.42):
    out = {}
    bumps_at = bumps_at or {}

    for side, sx in (("L", 1.0), ("R", -1.0)):
        rings, offs = [], []

        for j, (z, rf, rb, ro, ri, cx, cy, off, tilt, jit) in enumerate(rows):
            bumps = [bumps_at[j]] if j in bumps_at else []

            centre = Vector((sx * cx, cy, z))
            sf, sb, so, si = softened(rows, j, (1, 2, 3, 4))
            full = limb_ring(centre, X * sx, -Y, rf, rb, ro, ri, n, off, power, tilt, 0.6 + 1.9 * j, Z, jit, bumps, seeds[0] if sx > 0 else seeds[1], j)

            if 1 < j < len(rows) - 2:
                soft = limb_ring(centre, X * sx, -Y, sf, sb, so, si, n, off, power, tilt * 0.4, 0.6 + 1.9 * j, Z)
                full = uneven(full, soft, 2.4 * j + (0.0 if sx > 0 else 1.3), strength)

            rings.append(full)
            offs.append(off)

        out[side] = tube("body_low_leg" + side, rings, offs, "body")

    return out


def torso(rows, n=16, power=2.4, hem=3):
    rings = []

    for j, (z, rx, rf, rb, off) in enumerate(rows):
        rings.append(limb_ring(Vector((0, 0.012, z)), X, -Y, rf, rb, rx, rx, n, off, power, 0.008 if j < hem else 0.0, 0.7 + j, Z, 0.04 if j < hem else 0.0, (), 3, j))

    return tube("body_low_torso", rings, [r[4] for r in rows], "body", False, True)


def pelvis(rows, n=16):
    rings = [limb_ring(Vector((0, 0.012, z)), X, -Y, rf, rb, rx, rx, n, 0, 2.4) for z, rx, rf, rb in rows]

    return tube("body_low_pelvis", rings, [0] * len(rows), "body", False, True)


def collar(rows, n=15, gap=14):
    rings = []

    for z, rx, rf, rb, dip in rows:
        ring = []

        for i in range(n):
            th = math.radians(gap + (360 - 2 * gap) * i / (n - 1))
            s, c = math.sin(th), math.cos(th)
            ry = rf if c > 0 else rb
            ring.append(Vector((s * rx, 0.014 - c * ry, z - dip * max(c, 0) ** 2)))

        rings.append(ring)

    return tube("body_low_collar", rings, [0] * len(rows), "body", False, False, False, 55)


def arms(rows, n=14, seeds=(41, 53), strength=1.12, y=0.064, z=1.441):
    out = {}

    for side, sx in (("L", 1.0), ("R", -1.0)):
        rings = []

        for j, (x, rf, rb, rt, ru, off, tilt, jit) in enumerate(rows):
            centre = Vector((sx * x, y, z - (0.004 if x > 0.25 else 0.0)))
            full = limb_ring(centre, Z, -Y, rf, rb, rt, ru, n, off, 2.2, tilt, 2.3 * j + 0.4, X * sx, jit, (), seeds[0] if sx > 0 else seeds[1], j)

            if 1 < j < len(rows) - 5:
                sf, sb, st, su = softened(rows, j, (1, 2, 3, 4))
                soft = limb_ring(centre, Z, -Y, sf, sb, st, su, n, off, 2.2, tilt * 0.3, 2.3 * j + 0.4, X * sx)
                full = uneven(full, soft, 2.4 * j + (0.5 if sx > 0 else 2.0), strength)

            rings.append(full)

        out[side] = tube("body_low_arm" + side, rings, [r[5] for r in rows], "body", False, False)

    return out


def tree_of(*obs):
    verts, faces = [], []

    for ob in obs:
        base = len(verts)
        verts += [v.co.copy() for v in ob.data.vertices]
        faces += [[base + i for i in p.vertices] for p in ob.data.polygons]

    return BVHTree.FromPolygons(verts, faces)


def reach(tree, origin, direction, far=0.45):
    start = origin + direction * far
    hit = tree.ray_cast(start, -direction, far)

    return far - hit[3] if hit[0] is not None else None


def band_ring(name, tree, centre, n, z0, z1, gap, thick, weight, tilt=0.0, arc=(0, 360), floor=0.02):
    rows = [[], [], [], []]
    full = arc[1] - arc[0] >= 360
    count = n if full else n + 1

    for i in range(count):
        th = math.radians(arc[0] + (arc[1] - arc[0]) * i / n)
        d = Vector((math.sin(th), -math.cos(th), 0))
        lift = tilt * math.sin(th)
        samples = []

        for k in range(5):
            z = lerp(z0, z1, k / 4) + lift

            for da in (-0.5, 0.0, 0.5):
                a = th + math.radians((arc[1] - arc[0]) / n * da)
                r = reach(tree, Vector((centre.x, centre.y, z)), Vector((math.sin(a), -math.cos(a), 0)))

                if r is not None:
                    samples.append(r * math.cos(a - th))

        r = max(samples, default=floor) + gap

        for row, (z, rr) in enumerate(((z0, r - 0.008), (z0 + 0.004, r + thick), (z1 - 0.004, r + thick), (z1, r - 0.008))):
            rows[row].append(Vector((centre.x, centre.y, z + lift)) + d * rr)

    return tube(name, rows, [0] * 4, weight, False, False, full, 40)


def slab(name, grid, normals, thick, weight, sharp=40, inset=0.006, back=False):
    nv, nu = len(grid), len(grid[0])
    mid = sum((sum(r, Vector()) for r in grid), Vector()) / (nu * nv)
    verts, faces = [], []

    def layer(k, push, shrink):
        for j in range(nv):
            for i in range(nu):
                p = grid[j][i]
                q = p + normals[j][i] * push

                if shrink and (i in (0, nu - 1) or j in (0, nv - 1)):
                    near = grid[min(max(j, 1), nv - 2)][min(max(i, 1), nu - 2)]
                    pull = near - p

                    if pull.length > 1e-5:
                        q += pull.normalized() * min(inset, pull.length * 0.4)

                verts.append(q)

    layer(0, 0.0, False)
    layer(1, thick, True)
    idx = lambda k, j, i: k * nv * nu + j * nu + i

    for j in range(nv - 1):
        for i in range(nu - 1):
            faces.append((idx(1, j, i), idx(1, j, i + 1), idx(1, j + 1, i + 1), idx(1, j + 1, i)))

    edge = [(0, i) for i in range(nu)] + [(j, nu - 1) for j in range(1, nv)] + [(nv - 1, i) for i in range(nu - 2, -1, -1)] + [(j, 0) for j in range(nv - 2, 0, -1)]

    for k, (a, b) in enumerate(zip(edge, edge[1:] + edge[:1])):
        faces.append((idx(0, *a), idx(0, *b), idx(1, *b), idx(1, *a)))

    if back:
        for j in range(nv - 1):
            for i in range(nu - 1):
                faces.append((idx(0, j, i), idx(0, j + 1, i), idx(0, j + 1, i + 1), idx(0, j, i + 1)))

    ob = add(name, verts, faces, weight, None, sharp)
    normal = sum((sum(r, Vector()) for r in normals), Vector()).normalized()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.faces.ensure_lookup_table()
    front = bm.faces[((nv - 1) // 2) * (nu - 1) + (nu - 1) // 2]

    if front.normal.dot(normals[(nv - 1) // 2][(nu - 1) // 2]) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    bm.to_mesh(ob.data)
    bm.free()

    return ob


def vest_point(rows, th, z, extra=0.0):
    rx, rf, rb = table(rows, z)
    s, c = math.sin(th), math.cos(th)
    ry = rf if c > 0 else rb
    p = Vector((spow(s, 0.8) * (rx + extra), 0.012 - spow(c, 0.8) * (ry + extra), z))
    n = Vector((s / max(rx, 0.01), -c / max(ry, 0.01), 0)).normalized()

    return p, n


def vest_panel(rows, name, zs, spans, nu, thick, extra=0.0, centre=0.0, weight="body_gear"):
    grid, normals = [], []

    for z, span in zip(zs, spans):
        pts = [vest_point(rows, math.radians(centre + lerp(-span, span, i / nu)), z, extra) for i in range(nu + 1)]
        grid.append([p for p, _ in pts])
        normals.append([n for _, n in pts])

    return slab(name, grid, normals, thick, weight, 38, 0.009)


def box(name, size, at, weight, bevel=0.008, yaw=0.0, pitch=0.0, roll=0.0, taper=1.0, segs=1):
    ob = rk.rbox(name, size, (0, 0, 0), bevel, segs, "LOW")

    if taper != 1.0:
        for v in ob.data.vertices:
            k = lerp(taper, 1.0, min(max(v.co.z / size[2] + 0.5, 0), 1))
            v.co.x *= k

    m = Matrix.Translation(Vector(at)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y")
    ob.data.transform(m)
    ob["weight"] = weight
    ob["sharp"] = 40
    ob["unwrapped"] = False
    PARTS.append(ob)

    return ob


def pouch(name, size, at, yaw, weight, flap=True, buckle=True, lite=False):
    w, d, h = size
    rot = Matrix.Rotation(yaw, 3, "Z")
    at = Vector(at)
    box(name, size, at, weight, min(w, d) * 0.2, yaw, taper=0.94)

    if flap:
        top = at + Vector((0, 0, h * 0.34)) + rot @ Vector((0, -0.004, 0))
        box(name + "_flap", (w + 0.006, d + 0.008, h * 0.36), top, weight, 0.007, yaw)

    if buckle:
        face = at + rot @ Vector((0, -d / 2 - 0.009, h * 0.17))
        box(name + "_tab", (w * 0.26, 0.008, h * 0.17), face, weight, 0.0028, yaw)


def hanger(name, pts, width, thick, weight):
    rings = []

    for p, side in pts:
        p, s = Vector(p), Vector(side).normalized()
        rings.append([p - Y * width / 2 - s * thick / 2, p - Y * width / 2 + s * thick / 2, p + Y * width / 2 + s * thick / 2, p + Y * width / 2 - s * thick / 2])

    return tube(name, rings, [0] * len(rings), weight, True, True, True, 40)


def pad(name, tree, centre, facing, up, outline, layers, weight, curve=0.6):
    side = up.cross(facing).normalized()
    base = max(v for v in (reach(tree, centre + up * w, facing, 0.3) for w in (-0.04, 0.0, 0.04)) if v is not None)
    rings = []

    for k, (push, su, sw) in enumerate(layers):
        ring = []

        for u, w in outline:
            depth = base + push - curve * (u * su) ** 2 / 0.08

            if k == 0:
                under = reach(tree, centre + up * (w * sw) + side * (u * su * 0.9), facing, 0.3)
                depth = min(depth, (under if under is not None else base * 0.6) - 0.006)

            ring.append(centre + side * (u * su) + up * (w * sw) + facing * depth)

        rings.append(ring)

    return tube(name, rings, [0] * len(rings), weight, True, True, True, 22)


OCT = ((-0.036, -0.082), (0.036, -0.082), (0.066, -0.046), (0.07, 0.036), (0.04, 0.076), (-0.04, 0.076), (-0.07, 0.036), (-0.066, -0.046))


BOOT = (
    (0.122, 0.034, 0.128),
    (0.108, 0.056, 0.160),
    (0.070, 0.066, 0.180),
    (0.022, 0.065, 0.162),
    (-0.028, 0.064, 0.130),
    (-0.078, 0.068, 0.108),
    (-0.126, 0.067, 0.100),
    (-0.166, 0.058, 0.090),
    (-0.188, 0.036, 0.070),
)


def boots(rows=None, sole_rows=None, shaft=None, cuff=None, spine=None, tread=0.007, width=1.0, x=0.1):
    rows = rows or BOOT
    for side, sx in (("L", 1.0), ("R", -1.0)):
        x0 = sx * x
        w = f"boot:{side}"
        rings = []

        for y, hw, top in rows:
            zc, rz = (top + 0.034) / 2, (top - 0.034) / 2
            rings.append([Vector((x0 + a, y, zc + b)) for a, b in rk.superellipse(hw * width, rz, 12, 2.7, math.pi / 2)])

        tube("boot" + side, rings, [0] * len(rings), w, True, True, True, 40)
        outline = [(x0 + hw * width + tread, y + (-0.008 if y < -0.17 else 0.006 if y > 0.1 else 0.0)) for y, hw, _ in rows] + [(x0 - hw * width - tread, y + (-0.008 if y < -0.17 else 0.006 if y > 0.1 else 0.0)) for y, hw, _ in rows[::-1]]
        soles = sole_rows or ((0.0, 0.93), (0.013, 1.02), (0.027, 1.02), (0.031, 0.95), (0.044, 0.98))
        rings = []

        for z, k in soles:
            rings.append([Vector((x0 + (x - x0) * k, y * (0.99 + 0.01 * k), z + (0.006 if z > 0 and y < -0.13 else 0.0) + (0.011 if z == 0 and -0.07 < y < 0.0 else 0.0))) for x, y in outline])

        tube("sole" + side, rings, [0] * len(soles), w, True, True, True, 35)
        leg_rows = shaft or ((0.125, 0.060, 0.076, 0.036), (0.185, 0.060, 0.066, 0.034), (0.235, 0.066, 0.072, 0.032), (0.288, 0.070, 0.078, 0.030))
        rings = [[Vector((x0 + a, cy + b, z)) for a, b in rk.superellipse(rx, ry, 12, 2.3, math.pi / 2)] for z, rx, ry, cy in leg_rows]
        tube("shaft" + side, rings, [0] * len(rings), w, False, False, True, 40)
        cuff_rows = cuff or ((0.268, 0.073, 0.081), (0.276, 0.08, 0.088), (0.298, 0.079, 0.087), (0.304, 0.068, 0.076))
        rings = [[Vector((x0 + a, 0.03 + b, z)) for a, b in rk.superellipse(rx, ry, 12, 2.3, math.pi / 2)] for z, rx, ry in cuff_rows]
        tube("bootcollar" + side, rings, [0] * len(rings), w, False, False, True, 40)
        lace_rows = spine or ((-0.112, 0.103), (-0.078, 0.112), (-0.045, 0.126), (-0.020, 0.148), (-0.026, 0.178), (-0.032, 0.212), (-0.040, 0.246), (-0.046, 0.272))
        rings = [[Vector((x0 + dx, y - lift, z + lift * 0.9)) for dx, lift in ((-0.03, -0.006), (-0.018, 0.006), (0.018, 0.006), (0.03, -0.006))] for y, z in lace_rows]
        tube("boottongue" + side, rings, [0] * len(rings), w, False, False, False, 50)

        for k in range(len(lace_rows) - 1):
            (y0, z0), (y1, z1) = lace_rows[k], lace_rows[k + 1]
            for flip in (-1, 1):
                a = Vector((x0 - 0.026 * flip, y0 - 0.011, z0 + 0.008))
                b = Vector((x0 + 0.026 * flip, y1 - 0.011, z1 + 0.008))
                across = (b - a).cross(Vector((0, -1, 0.6))).normalized() * 0.0035
                lift = Vector((0, -0.002, 0.0014)) * (1 if flip > 0 else 0)
                add(f"bootlace{side}{k}{flip + 1}", [a - across + lift, a + across + lift, b + across + lift, b - across + lift], [(0, 1, 2, 3)], w)


def head(skull=None, mask=None, n=9, spread=108):
    rows = skull or ((1.548, 0.046, 0.052, 0.060), (1.585, 0.076, 0.084, 0.088), (1.640, 0.096, 0.102, 0.102), (1.700, 0.100, 0.106, 0.108), (1.745, 0.088, 0.092, 0.098), (1.772, 0.052, 0.055, 0.060))
    rings = [limb_ring(Vector((0, 0.010, z)), X, -Y, rf, rb, rx, rx, 12, 0, 2.2) for z, rx, rf, rb in rows]
    tube("head", rings, [0] * len(rows), "rigid:DEF-head", True, True, True, 40)
    rows = mask or ((1.662, 0.110, 0.126, 0.0), (1.628, 0.108, 0.138, 0.012), (1.590, 0.096, 0.124, 0.006), (1.558, 0.076, 0.100, 0.0), (1.540, 0.050, 0.064, 0.0))
    rings = []

    for z, rx, ry, nose in rows:
        ring = []

        for i in range(n):
            a = math.radians(lerp(-spread, spread, i / (n - 1)))
            k = max(0.0, 1 - abs(a) / 0.55)
            ring.append(Vector((math.sin(a) * rx, 0.006 - math.cos(a) * ry - nose * k, z)))

        rings.append(ring)

    tube("headmask", rings, [0] * len(rows), "rigid:DEF-head", False, False, False, 28)


def gloves(arm_ob, wide=1.1, tall=(1.14, 1.2), fat=1.12, cuff=None):
    with bpy.data.libraries.load(os.path.join(BASE, "gear.blend")) as (src, dst):
        dst.collections = ["LOW"]

    wanted = ("palm", "finger", "thumb", "thenar", "knuckle", "gtab", "lod2_mitt")

    B = {b.name: (arm_ob.matrix_world @ b.head_local, arm_ob.matrix_world @ b.tail_local) for b in arm_ob.data.bones}
    taken = []

    for ob in list(dst.collections[0].objects):
        if ob.type != "MESH" or not ob.get("part", ob.name).startswith(wanted):
            continue

        name = ob.get("part", ob.name.split(".")[0])
        side = name[-1]
        sx = 1.0 if side == "L" else -1.0
        ob.modifiers.clear()
        ob.parent = None
        axis_y, axis_z = 0.067, 1.441

        for v in ob.data.vertices:
            k = min(max((abs(v.co.x) - 0.70) / 0.05, 0), 1)

            if name.startswith(("palm", "thenar", "knuckle", "gtab")):
                v.co.y = axis_y + (v.co.y - axis_y) * wide
                v.co.z = axis_z + (v.co.z - axis_z) * lerp(tall[0], tall[1], k)
            elif name.startswith(("finger", "thumb")):
                bones = [n for n in B if n.startswith(f"DEF-{'thumb' if name.startswith('thumb') else 'f_' + name[6:-1]}") and n.endswith("." + side)]
                best = min((rk.seg_dist(v.co, B[n][0], B[n][1]) + (n,) for n in bones), key=lambda t: t[0])
                a, b = B[best[2]]
                q = a + (b - a) * best[1]
                v.co = q + (v.co - q) * fat

        ob.name = name
        ob.data.materials.clear()

        for u in list(ob.data.uv_layers):
            ob.data.uv_layers.remove(u)

        adopt(ob, "keep", 48)
        taken.append(name)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        rows = cuff or ((0.700, 0.052, 0.048), (0.716, 0.060, 0.056), (0.742, 0.058, 0.046), (0.752, 0.048, 0.032))
        rings = [[Vector((sx * x, 0.067 + a, 1.439 + b)) for a, b in rk.superellipse(ry, rz, 10, 2.5)] for x, ry, rz in rows]
        tube("gcuff" + side, rings, [0] * len(rows), f"glove:{side}", False, False, True, 40)

    print("GLOVES", sorted(taken))


def weigh(arm_ob, rig_bones):
    with bpy.data.libraries.load(os.path.join(BASE, "body.blend")) as (src, dst):
        dst.objects = ["body_low"]

    old = dst.objects[0]
    rk.coll("WIP").objects.link(old)
    old.modifiers.clear()
    old.parent = None
    body = [o for o in PARTS if o["weight"] == "body"]

    for o in body:
        rk.transfer_weights(o, old)
        sides(o)

        if o.get("bend"):
            bend_arm(o)

    bpy.data.objects.remove(old)
    joined = []

    for o in body:
        c = o.copy()
        c.data = o.data.copy()
        rk.coll("WIP").objects.link(c)
        joined.append(c)

    source = rk.join("weights_src", joined)
    legs_src = [o for o in body if o.name.startswith(("body_low_leg", "body_low_pelvis"))]
    joined = []

    for o in legs_src:
        c = o.copy()
        c.data = o.data.copy()
        rk.coll("WIP").objects.link(c)
        joined.append(c)

    lower = rk.join("weights_legs", joined)

    trunk_src = []

    for o in [o for o in body if o.name.startswith(("body_low_torso", "body_low_pelvis"))]:
        c = o.copy()
        c.data = o.data.copy()
        rk.coll("WIP").objects.link(c)
        trunk_src.append(c)

    trunk = rk.join("weights_trunk", trunk_src)

    for o in PARTS:
        w = o["weight"]

        if w == "trunk":
            rk.transfer_weights(o, trunk)
            sides(o)
        elif w == "body_gear":
            rk.transfer_weights(o, source)
            sides(o)
        elif w == "legs":
            rk.transfer_weights(o, lower)
            sides(o)
        elif w.startswith("rigid:"):
            rk.rigid(o, w.split(":")[1])
        elif w.startswith("mix:"):
            for g in list(o.vertex_groups):
                o.vertex_groups.remove(g)

            for item in w[4:].split(","):
                bone, share = item.split("=")
                o.vertex_groups.new(name=bone).add(list(range(len(o.data.vertices))), float(share), "REPLACE")
        elif w.startswith("boot:"):
            side = w.split(":")[1]
            rk.weights_by_segments(o, rig_bones, [f"DEF-shin.{side}", f"DEF-foot.{side}", f"DEF-toe.{side}"], 4.0, 3)
        elif w.startswith("glove:"):
            side = w.split(":")[1]
            rk.weights_by_segments(o, rig_bones, [f"DEF-forearm.{side}", f"DEF-hand.{side}"], 5.0, 2, {f"DEF-hand.{side}": 2.5})

    bpy.data.objects.remove(source)
    bpy.data.objects.remove(lower)
    bpy.data.objects.remove(trunk)


def ease(a, b, v):
    t = min(max((v - a) / (b - a), 0.0), 1.0)

    return t * t * (3 - 2 * t)


def bend_arm(ob, shoulder=(0.205, 0.285), elbow=(0.428, 0.508), wrist=(0.706, 0.762)):
    groups = {}

    for v in ob.data.vertices:
        x = abs(v.co.x)
        take = ease(shoulder[0], shoulder[1], x)

        if take <= 0.0:
            continue

        side = "L" if v.co.x > 0 else "R"
        fore = ease(elbow[0], elbow[1], x)
        hand = ease(wrist[0], wrist[1], x)
        want = {f"DEF-upper_arm.{side}": 1 - fore, f"DEF-forearm.{side}": fore * (1 - hand), f"DEF-hand.{side}": fore * hand}
        have = {ob.vertex_groups[g.group].name: g.weight for g in v.groups}
        mixed = {n: have.get(n, 0.0) * (1 - take) + want.get(n, 0.0) * take for n in set(have) | set(want)}

        for g in list(v.groups):
            ob.vertex_groups[g.group].remove([v.index])

        for name, weight in mixed.items():
            if weight < 0.002:
                continue

            if name not in groups:
                groups[name] = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)

            groups[name].add([v.index], weight, "REPLACE")

    rk.limit_weights(ob)


def sides(ob):
    names = {g.index: g.name for g in ob.vertex_groups}

    for v in ob.data.vertices:
        if abs(v.co.x) < 0.025:
            continue

        wrong = ".R" if v.co.x > 0 else ".L"
        drop = [g.group for g in v.groups if names[g.group].endswith(wrong)]

        if drop and len(drop) < len(v.groups):
            for gi in drop:
                ob.vertex_groups[gi].remove([v.index])

    rk.limit_weights(ob)


def unwrap(ob):
    if ob["unwrapped"]:
        return

    while ob.data.uv_layers:
        ob.data.uv_layers.remove(ob.data.uv_layers[0])

    ob.data.uv_layers.new(name="UVMap")
    rk.select([ob])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def drop_parts(ob, words, keep=()):
    names = ob["pids"].split(",")
    kill = {i for i, n in enumerate(names) if n.startswith(words) and not n.startswith(keep)}
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    layer = bm.faces.layers.int.get("pid")
    dead = [f for f in bm.faces if f[layer] in kill]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def reduce(body, name, target, words, keep=()):
    ob = body.copy()
    ob.data = body.data.copy()
    rk.coll("LOW").objects.link(ob)
    ob.name = name
    ob.modifiers.clear()
    drop_parts(ob, words, keep)
    count = rk.tris(ob)

    if count > target:
        m = ob.modifiers.new("dec", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = (target - 2) / count
        m.use_symmetry = False
        m.use_collapse_triangulate = True
        rk.apply_mods(ob)

    rk.limit_weights(ob)

    return ob


def raise_head(ob, parts, lift):
    names = ob["pids"].split(",")
    ids = ob.data.attributes["pid"].data
    moved = {v for p in ob.data.polygons if names[ids[p.index].value].startswith(parts) for v in p.vertices}

    for i in moved:
        ob.data.vertices[i].co.z += lift


def cull(ob, far=0.6, keep=()):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    names = ob["pids"].split(",") if keep else []
    layer = bm.faces.layers.int.get("pid")
    tree = BVHTree.FromBMesh(bm)
    gold = math.pi * (3 - math.sqrt(5))
    dirs = []

    for i in range(64):
        y = 1 - 2 * (i + 0.5) / 64
        r = math.sqrt(1 - y * y)
        dirs.append(Vector((math.cos(gold * i) * r, y, math.sin(gold * i) * r)))

    dead = []

    for f in bm.faces:
        if abs(f.calc_center_median().x) > 0.7 or (keep and names[f[layer]].startswith(keep)):
            continue

        a, b, c = [v.co for v in f.verts]
        steps = max(3, min(14, int(max((b - a).length, (c - a).length, (c - b).length) / 0.012) + 2))
        points = [a + (b - a) * ((i + 0.3) / (steps + 0.9)) + (c - a) * ((j + 0.3) / (steps + 0.9)) for i in range(steps) for j in range(steps - i)]
        n = f.normal
        seen = any(tree.ray_cast(p + n * 0.0015, d, far)[0] is None for p in points for d in dirs if d.dot(n) > 0.08)

        if seen:
            continue

        hit = tree.ray_cast(f.calc_center_median() + n * 0.0015, n, far)

        if hit[0] is not None and (hit[1].dot(n) > 0 or hit[3] > 0.025):
            dead.append(f)

    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()

    return len(dead)


def finish_mesh(ob, arm_ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(bpy.data.materials[mat])

    for c in list(ob.data.color_attributes):
        ob.data.color_attributes.remove(c)

    ca = ob.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color", [1.0] * (4 * len(ob.data.loops)))
    ob.data.color_attributes.active_color = ca
    ob.modifiers.clear()
    ob.parent = arm_ob
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = arm_ob


def export(ob, arm_ob, path):
    rk.select([arm_ob, ob], arm_ob)
    kw = dict(filepath=path, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="JPEG", export_jpeg_quality=80, export_yup=True, export_apply=False, export_skins=True, export_animations=False, export_vertex_color="ACTIVE")
    bpy.ops.export_scene.gltf(**kw)


def review(arm_ob, tag, work):
    rev = os.path.join(work, "review")
    os.makedirs(rev, exist_ok=True)

    for az, el, nm in ((0, 0, "front"), (90, 0, "side"), (180, 0, "back"), (-36, -4, "ref"), (40, 8, "q")):
        rk.clay(os.path.join(rev, f"{tag}_{nm}.png"), az, el, (0, 0, 0.92), 2.0, (560, 1000), "RANDOM")


def boost_uvs(body, boost):
    names = body["pids"].split(",")
    ids = body.data.attributes["pid"].data
    uv = body.data.uv_layers[0].data

    for prefix, k in boost:
        loops = [li for p in body.data.polygons if names[ids[p.index].value].startswith(prefix) for li in p.loop_indices]

        for li in loops:
            uv[li].uv = uv[li].uv * k


def assemble(arm_ob, rig_bones, name, work, out, lods, tiny, far, keep1=("gcuff",), keep2=("lod2_mitt",), drop0=("lod2_mitt",), lift_parts=(), lift=0.0, keep_culled=(), uv_boost=(), margin=0.004):
    weigh(arm_ob, rig_bones)

    for o in PARTS:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.to_mesh(o.data)
        bm.free()

        for poly in o.data.polygons:
            poly.use_smooth = True

        o.data.set_sharp_from_angle(angle=math.radians(o["sharp"]))
        unwrap(o)

    names = sorted(o.name for o in PARTS)
    pid = {n: i for i, n in enumerate(names)}

    for o in PARTS:
        a = o.data.attributes.new("pid", "INT", "FACE")
        a.data.foreach_set("value", [pid[o.name]] * len(o.data.polygons))
        o.data.uv_layers[0].name = "UVMap"

    body = rk.join("Body", list(PARTS))
    body["pids"] = ",".join(names)
    total = rk.tris(body)
    culled = cull(body, keep=keep_culled)
    print("TRIS built", total, "culled", culled, "left", rk.tris(body))
    rk.select([body])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()

    if uv_boost:
        bpy.ops.object.mode_set(mode="OBJECT")
        boost_uvs(body, uv_boost)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")

    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=margin, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.85
    img = bpy.data.images.new(name + "_base", 64, 64)
    img.pack()
    tn = m.node_tree.nodes.new("ShaderNodeTexImage")
    tn.image = img
    m.node_tree.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    m.use_backface_culling = False
    l0 = reduce(body, "Body_LOD0", lods[0], drop0)
    l1 = reduce(body, "Body_LOD1", lods[1], tiny, keep1)
    l2 = reduce(body, "Body_LOD2", lods[2], far, keep2)
    bpy.data.objects.remove(body)
    arm_ob.data.pose_position = "POSE"

    for ob in (l0, l1, l2):
        if lift_parts:
            raise_head(ob, lift_parts, lift)

        finish_mesh(ob, arm_ob, name)
        print("LOD", ob.name, rk.tris(ob))

    me = l0.data
    uv = me.uv_layers[0].data
    ids = me.attributes["pid"].data
    faces = [[names[ids[p.index].value], [[uv[i].uv.x, uv[i].uv.y] for i in p.loop_indices]] for p in me.polygons]
    json.dump(faces, open(os.path.join(out, "parts.json"), "w"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "final.blend"))

    for ob, fn in ((l0, name + ".glb"), (l1, name + ".lod1.glb"), (l2, name + ".lod2.glb")):
        for o in (l0, l1, l2):
            o.name = "x" + o.name if o is not ob else o.name

        keep = ob.name
        ob.name = "Body"
        export(ob, arm_ob, os.path.join(out, fn))
        ob.name = keep

        for o in (l0, l1, l2):
            o.name = o.name.lstrip("x")

    l1.hide_render = True
    l2.hide_render = True
    arm_ob.data.pose_position = "REST"
    review(arm_ob, os.environ.get("TAG", "a"), work)


def start():
    arm_ob, rig_bones = rk.load_rig()
    rk.rest(arm_ob)
    arm_ob.data.pose_position = "REST"

    return arm_ob, rig_bones


def paths(name):
    root = os.path.expanduser(os.environ.get("CHARROOT", "/home/siduck/ssd/battle/chars/build"))
    work = os.path.join(root, name, "work")
    out = os.path.join(root, name, "model")
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)

    return work, out


def oval(cx, cy, z, rx, rf, rb=None, n=12, power=2.2, off=0.0):
    return limb_ring(Vector((cx, cy, z)), X, -Y, rf, rf if rb is None else rb, rx, rx, n, off, power)


def shell(name, rows, weight, n=14, cy=0.012, power=2.2, cap0=False, cap1=True, sharp=42, arc=None):
    rings = []

    for z, rx, rf, rb in rows:
        if arc is None:
            rings.append(oval(0.0, cy, z, rx, rf, rb, n, power))
            continue

        ring = []

        for i in range(n + 1):
            th = math.radians(lerp(arc[0], arc[1], i / n))
            s, c = math.sin(th), math.cos(th)
            ring.append(Vector((spow(s, 2 / power) * rx, cy - spow(c, 2 / power) * (rf if c > 0 else rb), z)))

        rings.append(ring)

    return tube(name, rings, [0] * len(rings), weight, cap0 and arc is None, cap1 and arc is None, arc is None, sharp)


def pipe(name, points, weight, n=6, cap0=True, cap1=True, sharp=50):
    rings = []
    last = None

    for k, (p, r) in enumerate(points):
        p = Vector(p)
        a = Vector(points[max(k - 1, 0)][0])
        b = Vector(points[min(k + 1, len(points) - 1)][0])
        t = (b - a).normalized()
        ref = last if last is not None else (Z if abs(t.z) < 0.9 else X)
        u = t.cross(ref).normalized()
        v = u.cross(t).normalized()
        last = v
        rx, ry = r if isinstance(r, tuple) else (r, r)
        rings.append([p + u * (math.cos(math.tau * i / n) * rx) + v * (math.sin(math.tau * i / n) * ry) for i in range(n)])

    return tube(name, rings, [0] * len(rings), weight, cap0, cap1, True, sharp)


def flat(name, path, weight, thick=0.012, width_axis=X, sharp=40):
    rings = []

    for k, (p, w) in enumerate(path):
        p = Vector(p)
        a = Vector(path[max(k - 1, 0)][0])
        b = Vector(path[min(k + 1, len(path) - 1)][0])
        t = (b - a).normalized()
        side = Vector(width_axis) - t * t.dot(Vector(width_axis))
        side.normalize()
        up = t.cross(side).normalized()

        if up.dot(p - Vector((0, 0.012, p.z if abs(p.z - 1.3) > 0.2 else 1.3))) < 0:
            up = -up

        rings.append([p - side * (w / 2) - up * (thick / 2), p - side * (w / 2 - thick / 2) + up * (thick / 2), p + side * (w / 2 - thick / 2) + up * (thick / 2), p + side * (w / 2) - up * (thick / 2)])

    return tube(name, rings, [0] * len(rings), weight, True, True, True, sharp)


def surface(tree, centre, angle, z, extra=0.0, fallback=0.1):
    d = Vector((math.sin(angle), -math.cos(angle), 0))
    r = reach(tree, Vector((centre[0], centre[1], z)), d)

    return Vector((centre[0], centre[1], z)) + d * ((fallback if r is None else r) + extra), d
