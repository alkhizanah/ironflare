import math

from mathutils import Matrix, Vector
from mathutils.noise import noise as pnoise

import crewmats as cm
import realgear as g
import realkit as rk
import swatgear as sg

SIDES = sg.SIDES
BODY_ROLE = "ranger_uniform"
HAT_C = Vector((0, 0.008, 0))

ROLES = {
    "ranger_uniform": lambda: cm.split_cloth("ranger_uniform", "#4a5a33", "#66744c", "#54412d", "#6e5940", 0.968, "#6a5a45", 0.45),
    "knit": lambda: cm.knit("knit", "#34442b"),
    "scarf": lambda: cm.cloth("scarf", "#7a7150", "#958c68", "#6a5a45", 0.0),
    "hat": lambda: cm.cloth("hat", "#7f7b50", "#9a9668", "#6a5a45", 0.0),
    "hatband": lambda: cm.webbing("hatband", "#5b5a3a", "#77765a"),
    "nylon": lambda: cm.nylon("nylon", "#3f4529", "#666b4a"),
    "webbing": lambda: cm.webbing("webbing", "#363a24", "#5a5e44"),
    "ruck": lambda: cm.nylon("ruck", "#4d4530", "#6f664c", 0.25),
    "bedroll": lambda: cm.cloth("bedroll", "#6d6c48", "#8a8962", "#6a5a45", 0.0),
    "canteen": lambda: cm.plastic("canteen", "#3d4230", "#5f6450", "#4d5240"),
    "sheath": lambda: cm.leather("sheath", "#3a2c20", "#5a4634"),
    "handle": lambda: cm.plastic("handle", "#1d1d1c", "#3d3c3a", "#2e2d2b"),
    "leather": lambda: cm.leather("leather", "#3c2b1f", "#5d4633"),
    "glove": lambda: cm.glove("glove", "#2f3128", "#4b4637", "#555848"),
    "metal": lambda: cm.metal("metal", "#4e5048", "#8b8d84"),
}

TINY = ("bandloop", "buckle", "eyelet", "cap", "thenar", "knuckle", "gtab", "lace", "bootcollar", "bedstrap", "cstrap", "knot", "keeper", "rstrapside")
LOD2_DROP = ("rpouch", "bpouch", "lid", "spock", "fpock", "hstrap", "mhandle", "band", "canteen")


def hidden(p):
    x, y, z = p
    ax = abs(x)

    if z < 0.235 or ax > 0.722:
        return True

    if 0.957 < z < 0.985 and ax < 0.25:
        return True

    return False


def head_ring(z, rx, ry, cy, n, slant=True, p=2.0):
    ring = []

    for x, y in rk.superellipse(rx, ry, n, p, math.pi / 2):
        yy = cy + y
        zz = z + (0.33 * max(0.0, yy + 0.02) if slant else 0.0)
        ring.append((x, yy, zz))

    return ring


def wobble(ob, amp, scale):
    for v in ob.data.vertices:
        v.co += v.normal * amp * pnoise(v.co * scale)

    return ob


def scarf(hi):
    n = 28 if hi else 14
    prof = [(1.561, 0.056, 0.064, -0.03), (1.578, 0.07, 0.086, -0.016), (1.6, 0.079, 0.099, -0.006), (1.622, 0.083, 0.105, -0.001), (1.642, 0.083, 0.106, 0.002)]
    rings = [head_ring(z, rx, ry, cy, n, k < 3) for k, (z, rx, ry, cy) in enumerate(prof)]
    ob = rk.loft("scarf" + ("_hi" if hi else ""), rings, True, True)

    if hi:
        g.subsurf(ob, 2)
        wobble(ob, 0.004, 40.0)

    out = [g.role(ob, "scarf")]
    knot = rk.ellipsoid("knot" + ("_hi" if hi else ""), (0.0, 0.112, 1.625), 0.03, 0.02, 0.024, 14 if hi else 8, 8 if hi else 5)
    out.append(g.role(knot, "scarf"))

    return out


def boonie(hi):
    n = 40 if hi else 18
    crown = [(1.692, 0.093, 0.113), (1.732, 0.092, 0.111), (1.768, 0.088, 0.106), (1.79, 0.079, 0.095), (1.799, 0.056, 0.068)]
    rings = [[(x, HAT_C.y + y, z) for x, y in rk.superellipse(rx, ry, n, 2.2, math.pi / 2)] for z, rx, ry in crown]
    cr = rk.loft("hatcrown" + ("_hi" if hi else ""), rings, False, True)

    if hi:
        g.subsurf(cr, 1)

    out = [g.role(cr, "hat")]

    def brim_ring(s, dz):
        ring = []

        for i, (x, y) in enumerate(rk.superellipse(1.0, 1.0, n, 2.1, math.pi / 2)):
            a = 2 * math.pi * i / n
            rx = 0.093 + s * 0.082
            ry = 0.113 + s * 0.08
            droop = 0.036 * s ** 1.3 + 0.01 * s * (0.5 + 0.5 * math.cos(a + math.pi / 2)) + 0.007 * s * math.sin(3 * a + 0.7)
            ring.append((x * rx, HAT_C.y + y * ry, 1.701 - droop + dz))

        return ring

    steps = (0.0, 0.35, 0.7, 1.0) if hi else (0.0, 0.5, 1.0)
    top = [brim_ring(s, 0.0) for s in steps]
    bot = [brim_ring(s, -0.006) for s in reversed(steps)]
    br = rk.loft("hatbrim" + ("_hi" if hi else ""), top + bot, False, False)
    out.append(g.role(br, "hat"))
    band = rk.loft("band" + ("_hi" if hi else ""), [[(x, HAT_C.y + y, z) for x, y in rk.superellipse(0.0965, 0.1165, n, 2.2, math.pi / 2)] for z in (1.699, 1.724)], False, False)
    out.append(g.role(band, "hatband"))

    if hi:
        for k in range(8):
            a = 2 * math.pi * (k + 0.5) / 8
            p = Vector((0.098 * math.sin(a), HAT_C.y - 0.118 * math.cos(a), 1.712))
            R = Matrix.Rotation(-a, 4, "Z")
            out.append(g.role(g.placed_box(f"bandloop{k}", Matrix.Translation(p) @ R, (0.018, 0.006, 0.03), (0, 0, 0), 0.002, 1), "hatband"))

        for side, sx in SIDES:
            for k, z in enumerate((1.755, 1.775)):
                c = Vector((sx * 0.092, HAT_C.y + 0.02 * (k * 2 - 1), z))
                out.append(g.role(g.cyl(f"eyelet{side}{k}", c - Vector((sx * 0.004, 0, 0)), c + Vector((sx * 0.003, 0, 0)), 0.006, 10), "metal"))

        for k in range(5):
            s = 0.12 + 0.2 * k
            rr = [[(x * (0.093 + s * 0.082), HAT_C.y + y * (0.113 + s * 0.08), 1.7015 - 0.036 * s ** 1.3 - 0.004 * s) for x, y in rk.superellipse(1.0, 1.0, n, 2.1, math.pi / 2)]]
            ring = g.strap(f"brimst{k}", [Vector(p) for p in rr[0]] + [Vector(rr[0][0])], 0.0015, 0.001)
            out.append(g.role(ring, "thread"))

    return out


def rig(hi, fit):
    F, Bk = sg.plate_surfaces(fit)
    out = []
    pan = g.panel("rigpanel", F, -0.155, 0.155, 0.055, 0.215, 12 if hi else 5, 4 if hi else 2, 0.012, bulge=0.004)
    g.bevel(pan, 0.004, 2 if hi else 1, 30)
    out.append(g.role(pan, "nylon"))

    for i, u in enumerate((-0.111, -0.037, 0.037, 0.111)):
        out += sg.pouch(hi, f"rpouch{i}", F, u, 0.128, 0.014, 0.068, 0.118, 0.046, flap=True)

    for side, sx in SIDES:
        fr = g.panel("hstrapf" + side, F, sx * 0.1 - 0.019, sx * 0.1 + 0.019, 0.2, 0.335, 1, 3 if hi else 2, 0.006, gap=0.002)
        out.append(g.role(fr, "webbing"))
        S = g.Wrap(fit, (sx * 0.1, 0.014, 1.30), (1, 0, 0), (0, -1, 0), (0, 0, 1))
        arc = g.panel("hstrap" + side, S, 22, 160, -0.019, 0.019, 12 if hi else 5, 1, 0.006, gap=0.003)
        out.append(g.role(arc, "webbing"))

    if hi:
        out.append(g.role(g.molle_rows("molle_rig", F, -0.15, 0.15, 0.06, 0.1, 0.026, 1, 0.038, 0.034), "webbing"))

    return out


def ruck(hi, fit):
    F, Bk = sg.plate_surfaces(fit)
    yb = Bk.ys
    yc = yb + 0.1
    segs = 3 if hi else 1
    out = []
    main = rk.rbox("ruck", (0.34, 0.2, 0.4), (0, yc, 1.245), 0.05 if hi else 0.045, segs)

    if hi:
        g.subsurf(main, 1)
        wobble(main, 0.005, 9.0)

    out.append(g.role(main, "ruck"))
    out.append(g.role(rk.rbox("lid", (0.33, 0.19, 0.075), (0, yc + 0.006, 1.452), 0.032, segs), "ruck"))
    out.append(g.role(rk.rbox("fpock", (0.24, 0.07, 0.21), (0, yc + 0.125, 1.2), 0.028, segs), "ruck"))

    for side, sx in SIDES:
        out.append(g.role(rk.rbox("spock" + side, (0.065, 0.13, 0.22), (sx * 0.193, yc + 0.012, 1.17), 0.025, segs), "ruck"))

        for k, z in enumerate((1.12, 1.24)):
            out.append(g.role(rk.rbox(f"cstrap{side}{k}", (0.072, 0.142, 0.022), (sx * 0.194, yc + 0.012, z), 0.004, 1), "webbing"))

        pts = [Vector((sx * 0.08, yc - 0.02, 1.493)), Vector((sx * 0.08, yc + 0.075, 1.493)), Vector((sx * 0.08, yc + 0.104, 1.47)), Vector((sx * 0.08, yc + 0.104, 1.318)), Vector((sx * 0.08, yc + 0.163, 1.3)), Vector((sx * 0.08, yc + 0.163, 1.12))]
        out.append(g.role(g.strap("lidstrap" + side, pts, 0.026, 0.005), "webbing"))

    roll_z = 1.535
    roll = g.cyl("bedroll", (-0.225, yc + 0.004, roll_z), (0.225, yc + 0.004, roll_z), 0.064, 20 if hi else 10)

    if hi:
        g.bevel(roll, 0.012, 3, 30)

    out.append(g.role(roll, "bedroll"))

    for k, x in enumerate((-0.13, 0.13)):
        out.append(g.role(g.cyl(f"bedstrap{k}", (x - 0.013, yc + 0.004, roll_z), (x + 0.013, yc + 0.004, roll_z), 0.068, 20 if hi else 10), "webbing"))

    if hi:
        for sx in (-1, 1):
            for k in range(4):
                r = 0.06 - 0.014 * k
                c = Vector((sx * 0.2255, yc + 0.004, roll_z))
                ring = [c + Vector((0, r * math.cos(2 * math.pi * i / 24), r * math.sin(2 * math.pi * i / 24))) for i in range(25)]
                out.append(g.role(g.strap(f"rollend{sx}{k}", ring, 0.002, 0.002, up=(1, 0, 0)), "thread"))

    return out


def ruck_straps(hi, fit):
    F, Bk = sg.plate_surfaces(fit)
    torso = g.Wrap(fit, (0, 0.012, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    out = []

    for side, sx in SIDES:
        S = g.Wrap(fit, (sx * 0.135, 0.014, 1.30), (1, 0, 0), (0, -1, 0), (0, 0, 1))
        arc = g.panel("rstrap" + side, S, 14, 170, -0.03, 0.03, 14 if hi else 6, 2 if hi else 1, 0.016, gap=0.011)
        g.bevel(arc, 0.004, 2 if hi else 1, 30)
        out.append(g.role(arc, "ruck"))
        fr = g.panel("rstrapf" + side, F, sx * 0.135 - 0.029, sx * 0.135 + 0.029, 0.225, 0.345, 1, 3 if hi else 2, 0.014, gap=0.012)
        g.bevel(fr, 0.004, 2 if hi else 1, 30)
        out.append(g.role(fr, "ruck"))
        pts = [torso.M(sx * u, z, 0.022) for u, z in ((40, 1.258), (66, 1.215), (98, 1.17), (128, 1.13))]
        out.append(g.role(g.strap("rstrapside" + side, pts, 0.026, 0.005), "webbing"))

    return out


def belt(hi, fit):
    W = g.Wrap(fit, (0, 0.015, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    segs = 2 if hi else 1
    out = []
    b = g.panel("belt", W, -180, 180, 0.95, 0.99, 48 if hi else 20, 2 if hi else 1, 0.012, closed=True, gap=0.003)
    g.bevel(b, 0.004, segs, 30)
    out.append(g.role(b, "webbing"))
    bm = g.frame(W, 0, 0.97, 0.016)
    out.append(g.role(g.placed_box("buckle", bm, (0.06, 0.01, 0.04), (0, -0.005, 0), 0.004, segs), "metal"))
    out += sg.pouch(hi, "bpouch", W, 44, 0.925, 0.016, 0.082, 0.1, 0.04, flap=True)
    cm_ = g.frame(W, -132, 0.9, 0.016)
    out.append(g.role(g.placed_box("canteen", cm_, (0.13, 0.072, 0.155), (0, -0.036, 0), 0.03 if hi else 0.028, 3 if hi else 1), "canteen"))
    out.append(g.role(g.placed_box("canteen_flap", cm_, (0.134, 0.076, 0.04), (0, -0.036, 0.07), 0.012, segs), "nylon"))
    top = cm_ @ Vector((0.03, -0.036, 0.09))
    out.append(g.role(g.cyl("cap", top, top + Vector((0, 0, 0.018)), 0.016, 12 if hi else 8), "handle"))
    M = g.frame(W, 104, 0.965, 0.016) @ Matrix.Rotation(math.radians(-24), 4, "Y")
    sh = g.placed_box("sheath", M, (0.058, 0.022, 0.4), (0, -0.016, -0.2), 0.008 if hi else 0.007, segs)
    tip = g.placed_box("sheath_tip", M, (0.042, 0.02, 0.07), (0.004, -0.016, -0.42), 0.012 if hi else 0.009, segs)
    out.append(g.role(sh, "sheath"))
    out.append(g.role(tip, "sheath"))
    h0 = M @ Vector((0, -0.016, 0.0))
    h1 = M @ Vector((0, -0.016, 0.13))
    out.append(g.role(rk.capsule("mhandle", h0, h1, 0.016, 0.017, n=12 if hi else 6, cap_rings=2, mid=3), "handle"))
    out.append(g.role(g.placed_box("keeper", M, (0.064, 0.03, 0.026), (0, -0.016, -0.03), 0.004, segs), "webbing"))

    if hi:
        st = g.stitches("sheath_st", M @ Matrix.Translation((0, 0, -0.2)), 0.058, 0.4, -0.0275, 0.006)

        if st:
            out.append(g.role(st, "thread"))

    return out


def build(B, tree):
    groups = []
    groups.append(("rigid:DEF-head", [sg.head(False, B)], [sg.head(True, B)]))
    groups.append(("rigid:DEF-head", [*scarf(False), *boonie(False)], [*scarf(True), *boonie(True)]))
    groups.append(("transfer", rig(False, tree), rig(True, tree)))
    groups.append(("transfer", ruck_straps(False, tree), ruck_straps(True, tree)))
    groups.append(("avg:-0.15,0.15,0.04,0.3,1.12,1.42", ruck(False, tree), ruck(True, tree)))
    lo, hi = belt(False, tree), belt(True, tree)
    hang = ("canteen", "cap", "sheath", "mhandle", "keeper")
    groups.append(("transfer", [o for o in lo if not o.name.startswith(hang)], [o for o in hi if not o.name.startswith(hang)]))
    groups.append(("rigid:DEF-hips", [o for o in lo if o.name.startswith(hang)], [o for o in hi if o.name.startswith(hang)]))

    for side, sx in SIDES:
        gl, gh = sg.glove(False, B, side, sx), sg.glove(True, B, side, sx)
        groups.append((f"glove:{side}", [o for o in gl if not o.name.startswith("knuckle")], [o for o in gh if not o.name.startswith("knuckle")]))
        groups.append((f"boot:{side}", sg.boot(False, B, side, sx), sg.boot(True, B, side, sx)))

    return groups
