import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.noise import noise as pnoise

import realkit as rk

SIDES = (("L", 1), ("R", -1))

DEFAULT = {"arm": 1.0, "leg": 1.0, "torso": (1.0, 1.0), "cargo": True, "folds": 1.0, "quilt": 0.0, "quilt_pitch": 0.065, "quilt_zone": (0.78, 1.47)}


def config(cfg=None):
    c = dict(DEFAULT)
    c.update(cfg or {})

    return c

TORSO = [
    (0.80, 0.135, 0.100, 0.025),
    (0.86, 0.168, 0.118, 0.022),
    (0.93, 0.172, 0.118, 0.016),
    (1.00, 0.163, 0.112, 0.010),
    (1.07, 0.157, 0.110, 0.008),
    (1.15, 0.164, 0.115, 0.006),
    (1.23, 0.174, 0.121, 0.004),
    (1.31, 0.178, 0.125, 0.004),
    (1.38, 0.176, 0.120, 0.008),
    (1.43, 0.163, 0.102, 0.016),
    (1.46, 0.128, 0.082, 0.022),
    (1.487, 0.072, 0.060, 0.024),
]


def torso(n=32, cfg=None):
    sx, sy = config(cfg)["torso"]
    rings = []

    for z, rx, ry, cy in TORSO:
        rings.append([(x, cy + y, z) for x, y in rk.superellipse(rx * sx, ry * sy, n, 2.45, math.pi / 2)])

    ob = rk.loft("torso", rings)
    m = ob.modifiers.new("ss", "SUBSURF")
    m.levels = 2
    rk.apply_mods(ob)

    return ob


def collar():
    rings = []
    n = 28

    for z, r in ((1.462, 0.088), (1.49, 0.085), (1.511, 0.081), (1.521, 0.075), (1.519, 0.068), (1.502, 0.065), (1.47, 0.067)):
        rings.append([(x, 0.022 + y, z) for x, y in rk.superellipse(r, r * 0.9, n, 2.0, math.pi / 2)])

    return rk.loft("collar", rings, False, False)


def parts(B, cfg=None):
    c = config(cfg)
    a = c["arm"]
    lg = c["leg"]
    out = [torso(cfg=c), collar()]

    for side, sx in SIDES:
        out.append(rk.ellipsoid("delt" + side, (sx * 0.19, 0.045, 1.43), 0.07, 0.068, 0.078))
        out.append(rk.capsule("trap" + side, (sx * 0.045, 0.03, 1.472), (sx * 0.165, 0.045, 1.443), 0.04, 0.046))
        sh, el = B[f"DEF-upper_arm.{side}"]
        wr = B[f"DEF-forearm.{side}"][1]
        out.append(rk.capsule("uarm" + side, (sx * 0.15, 0.055, 1.44), el, 0.066 * a, 0.053 * a))
        out.append(rk.ellipsoid("bicep" + side, (sx * 0.31, 0.062, 1.437), 0.12, 0.064 * a, 0.065 * a))
        out.append(rk.capsule("farm" + side, el, wr + Vector((sx * -0.012, 0, 0)), 0.054 * a, 0.042 * (1 + (a - 1) * 0.5)))
        out.append(rk.ellipsoid("fmus" + side, (sx * 0.545, 0.066, 1.442), 0.095, 0.056 * a, 0.054 * a))
        out.append(rk.capsule("cuff" + side, wr + Vector((sx * -0.05, 0, 0)), wr + Vector((sx * -0.012, 0, 0)), 0.047, 0.046))
        hip, knee = B[f"DEF-thigh.{side}"]
        ank = B[f"DEF-shin.{side}"][1]
        out.append(rk.capsule("thigh" + side, hip + Vector((sx * 0.004, 0, 0.0)), knee, 0.099 * lg, 0.066 * lg))
        out.append(rk.ellipsoid("quad" + side, (sx * 0.094, -0.012, 0.74), 0.088 * lg, 0.086 * lg, 0.16))
        out.append(rk.ellipsoid("knee" + side, knee + Vector((0, -0.006, 0)), 0.064 * lg, 0.064 * lg, 0.07))
        out.append(rk.capsule("shin" + side, knee, ank + Vector((0, 0, 0.06)), 0.061 * lg, 0.05 * lg))
        out.append(rk.ellipsoid("calf" + side, (sx * 0.089, 0.028, 0.405), 0.06 * lg, 0.066 * lg, 0.12))
        out.append(rk.ellipsoid("glute" + side, (sx * 0.078, 0.068, 0.872), 0.094 * lg, 0.076 * lg, 0.105))

        if not c["cargo"]:
            continue

        out.append(rk.rbox("cargo" + side, (0.03, 0.13, 0.16), (sx * 0.166, 0.004, 0.675), 0.013, 3))
        out.append(rk.rbox("cflap" + side, (0.036, 0.138, 0.045), (sx * 0.17, 0.004, 0.752), 0.01, 3))

    return out


def fold_field(p, B):
    total = 0.0
    best = 0.0

    for name, amp, lam, t0, t1, twist, dirv, k in FOLDS:
        a, b = B[name]
        d, t = rk.seg_dist(p, a, b)

        if d > 0.16 or t < t0 or t > t1:
            continue

        w = math.sin(math.pi * (t - t0) / (t1 - t0))
        ax = (b - a).normalized()
        foot = a + (b - a) * t
        r = p - foot
        r = (r - ax * r.dot(ax)).normalized()
        x, y, _ = rk.frame(ax)
        ang = math.atan2(r.dot(y), r.dot(x))

        if dirv is not None:
            m = max(0.0, r.dot(Vector(dirv).normalized()))
            w *= m ** k

        s = (b - a).length * t
        n = pnoise(p * 7.0)
        phase = 2 * math.pi * s / lam * (1 + 0.2 * pnoise(p * 3.0)) + twist * ang + n * 2.0
        ridge = max(0.0, math.sin(phase)) ** 2.5
        v = amp * w * ridge * max(0.0, 0.55 + 0.6 * pnoise(p * 5.0 + Vector((3, 1, 2))))
        best = max(best, v)

    total += best
    total += 0.0035 * pnoise(p * 5.5 + Vector((7, 2, 9)))

    return total


FOLDS = []


def set_folds():
    FOLDS.clear()

    for side, sx in SIDES:
        FOLDS.extend([
            (f"DEF-forearm.{side}", 0.0075, 0.032, 0.0, 0.3, 0.7, (0, -1, 0.2), 1.5),
            (f"DEF-upper_arm.{side}", 0.0065, 0.035, 0.72, 1.0, 0.7, (0, -1, 0.2), 1.5),
            (f"DEF-forearm.{side}", 0.0045, 0.026, 0.74, 1.0, 1.4, None, 0),
            (f"DEF-upper_arm.{side}", 0.005, 0.045, 0.0, 0.35, 2.2, (0, 0, -1), 1.0),
            (f"DEF-shin.{side}", 0.0075, 0.03, 0.0, 0.22, 0.6, (0, 1, 0), 1.5),
            (f"DEF-thigh.{side}", 0.0065, 0.032, 0.82, 1.0, 0.6, (0, 1, 0), 1.5),
            (f"DEF-thigh.{side}", 0.0045, 0.05, 0.62, 0.95, 2.4, (0, -1, 0), 1.0),
            (f"DEF-shin.{side}", 0.0065, 0.034, 0.52, 0.86, 1.3, None, 0),
            (f"DEF-thigh.{side}", 0.006, 0.05, 0.0, 0.32, 2.6, (-sx, -0.6, 0), 1.2),
        ])

    FOLDS.append(("DEF-spine.001", 0.002, 0.05, 0.2, 1.0, 2.5, None, 0))


def quilt_field(p, c):
    z0, z1 = c["quilt_zone"]
    arm = abs(p.x) > 0.21 and p.z > 1.3
    t = abs(p.x) if arm else p.z

    if c["quilt"] <= 0 or (not arm and (p.z < z0 or p.z > z1)) or (arm and abs(p.x) > 0.7):
        return 0.0

    ridge = abs(math.sin(math.pi * t / c["quilt_pitch"])) ** 0.6

    return c["quilt"] * (ridge - 0.5)


def displace(ob, B, cfg=None):
    c = config(cfg)
    set_folds()
    me = ob.data
    moves = [v.normal * (c["folds"] * fold_field(v.co.copy(), B) + quilt_field(v.co, c)) for v in me.vertices]

    for v, m in zip(me.vertices, moves):
        v.co += m


def build(B, cfg=None):
    high = rk.voxel_union("body_high", parts(B, cfg), 0.0045)
    rk.smooth(high, 0.6, 6)
    displace(high, B, cfg)
    rk.smooth(high, 0.3, 1)
    rk.coll("HIGH").objects.link(high)

    for c in list(high.users_collection):
        if c.name != "HIGH":
            c.objects.unlink(high)

    return high


def retopo(high, faces):
    lo = high.copy()
    lo.data = high.data.copy()
    lo.name = "body_low"
    rk.coll("LOW").objects.link(lo)

    for c in list(lo.users_collection):
        if c.name != "LOW":
            c.objects.unlink(lo)

    m = lo.modifiers.new("dec", "DECIMATE")
    m.ratio = min(1.0, 40000 / max(1, len(lo.data.polygons)))
    rk.apply_mods(lo)
    rk.select([lo])
    bpy.ops.object.quadriflow_remesh(use_mesh_symmetry=True, use_preserve_sharp=False, use_preserve_boundary=False, preserve_attributes=False, smooth_normals=False, mode="FACES", target_faces=faces, seed=3)
    rk.shrinkwrap(lo, high, 0.0)
    print("UNFOLD fixed", unfold(lo, high))

    for p in lo.data.polygons:
        p.use_smooth = True

    return lo


def folded(bm, tree):
    bad = []

    for f in bm.faces:
        hit = tree.find_nearest(f.calc_center_median())

        if hit[1] is not None and f.normal.dot(hit[1]) < 0.2:
            bad.append(f)

    return bad


def unfold(lo, high, rounds=12):
    tree = rk.bvh(high)
    bm = bmesh.new()
    bm.from_mesh(lo.data)
    first = None

    for _ in range(rounds):
        bm.normal_update()
        bad = folded(bm, tree)
        first = len(bad) if first is None else first

        if not bad:
            break

        verts = {v for f in bad for v in f.verts}
        verts |= {n for v in list(verts) for e in v.link_edges for n in e.verts}

        for _ in range(3):
            new = {v: sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges) for v in verts}

            for v, co in new.items():
                v.co = co

        for v in verts:
            hit = tree.find_nearest(v.co)

            if hit[0] is not None:
                v.co = v.co.lerp(hit[0], 0.5)

    bm.normal_update()
    left = len(folded(bm, tree))
    bm.to_mesh(lo.data)
    bm.free()

    return f"{first} -> {left}"

