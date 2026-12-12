import math

from mathutils import Matrix, Vector
from mathutils.noise import noise as pnoise

import crewmats as cm
import realmats as rm
import realgear as g
import realkit as rk
import swatgear as sg

SIDES = sg.SIDES

NAME = "scout"
BODY = {"arm": 1.1, "leg": 1.09, "torso": (1.06, 1.06), "cargo": False, "folds": 1.35}
FACES = 2200
ROLE = "scout_cloth"
TINY = ("tip", "buckle", "keeper", "thenar", "lace", "bootcollar", "rollend", "rollstrap", "gogframe", "pstrap")
LOD2_DROP = TINY + ("loop", "pouch", "band", "finger", "thumb", "satflap", "gogstrap", "veilfold")

HEAD = [
    (1.563, 0.034, 0.044, -0.02),
    (1.570, 0.056, 0.072, -0.014),
    (1.592, 0.071, 0.092, -0.006),
    (1.630, 0.079, 0.101, 0.002),
    (1.680, 0.083, 0.105, 0.007),
    (1.725, 0.082, 0.103, 0.009),
    (1.760, 0.076, 0.096, 0.011),
    (1.785, 0.063, 0.080, 0.012),
    (1.800, 0.043, 0.055, 0.012),
    (1.808, 0.016, 0.020, 0.012),
]


def sfx(hi):
    return "_hi" if hi else ""


def head_at(z):
    z = max(HEAD[0][0], min(HEAD[-1][0], z))

    for a, b in zip(HEAD, HEAD[1:]):
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])

            return tuple(a[k] + (b[k] - a[k]) * t for k in (1, 2, 3))

    return HEAD[-1][1:]


def wobble(ob, amp, scale, seed=0.0):
    for v in ob.data.vertices:
        v.co += v.normal * amp * pnoise(v.co * scale + Vector((seed, seed * 0.7, 0)))

    return ob


def head(hi):
    n = 28 if hi else 14
    rings = [[(x, cy + y, z) for x, y in rk.superellipse(rx, ry, n, 2.0, math.pi / 2)] for z, rx, ry, cy in HEAD]
    ob = rk.loft("head" + sfx(hi), rings)

    if hi:
        g.subsurf(ob, 1)
        wobble(ob, 0.002, 30.0)

    return g.role(ob, "wrap")


def shell(name, hi, z0, z1, off, t, tilt=0.0, n=None, rings=3, floor=None, sag=0.0, dip=0.0, cap=False):
    n = n or (32 if hi else 14)
    zs = [z0 + (z1 - z0) * k / (rings - 1) for k in range(rings)]
    out = []

    def ring(z, o, f):
        rx, ry, cy = head_at(max(z, floor) if floor else z)
        pts = []

        for x, y in rk.superellipse(rx, ry, n, 2.0, math.pi / 2):
            front = max(0.0, -y / ry)
            oo = o + sag * front * (1 - f)
            zz = z + tilt * (-y / ry) - dip * front ** 3 * (1 - f)
            pts.append((x * (rx + oo) / rx, cy + y * (ry + oo) / ry, zz))

        return pts

    out.append(ring(z0, off, 0.0))

    for k, z in enumerate(zs):
        f = k / (rings - 1)
        zz = z0 + (z1 - z0) * (0.12 + 0.76 * f)
        out.append(ring(zz, off + t * (0.75 + 0.25 * math.sin(math.pi * f)), f))

    out.append(ring(z1, off, 1.0))
    ob = rk.loft(name + sfx(hi), out, cap, False)

    return ob


def wrap_head(hi):
    out = [head(hi)]
    veil = shell("veil", hi, 1.566, 1.676, 0.003, 0.008, -0.006, rings=5 if hi else 3, floor=1.585, sag=0.01, dip=0.01, cap=True)
    layers = [
        ("band_a", 1.668, 1.712, 0.002, 0.008, 0.016, "wrap"),
        ("band_b", 1.70, 1.748, 0.007, 0.008, -0.014, "wrap"),
        ("band_c", 1.712, 1.738, 0.013, 0.007, 0.006, "wrapband"),
        ("band_d", 1.735, 1.782, 0.006, 0.008, 0.02, "wrap"),
    ]

    if hi:
        g.subsurf(veil, 1)
        wobble(veil, 0.0025, 26.0, 1.0)

    out.append(g.role(veil, "wrap"))

    for k, (nm, z0, z1, off, t, tilt, role) in enumerate(layers):
        ob = shell(nm, hi, z0, z1, off, t, tilt, rings=4 if hi else 2)

        if hi:
            g.subsurf(ob, 1)
            wobble(ob, 0.002, 30.0, 3.0 + k)

        out.append(g.role(ob, role))

    for k, (z, tl) in enumerate(((1.598, -0.022), (1.634, 0.018))):
        f = shell(f"veilfold{k}", hi, z - 0.009, z + 0.009, 0.008 + 0.01 * (1.66 - z) / 0.1, 0.005, tl, rings=3 if hi else 2, floor=1.585, sag=0.01)

        if hi:
            g.subsurf(f, 1)
            wobble(f, 0.0015, 30.0, 7.0 + k)

        out.append(g.role(f, "wrap"))

    E = g.Ellip(Vector((0, 0.006, 1.688)), 0.083, 0.105, 0.2)
    lens = g.panel("goggle" + sfx(hi), E, -66, 66, -0.0135, 0.0135, 20 if hi else 8, 3 if hi else 1, 0.005, gap=0.017, bulge=0.002)

    if hi:
        g.bevel(lens, 0.002, 2, 40)

    out.append(g.role(lens, "lens"))
    fr = g.panel("gogframe" + sfx(hi), E, -71, 71, -0.018, 0.018, 20 if hi else 8, 2 if hi else 1, 0.008, gap=0.011)

    if hi:
        g.bevel(fr, 0.003, 2, 40)

    out.append(g.role(fr, "rubber"))
    st = g.panel("gogstrap" + sfx(hi), E, 70, 290, -0.011, 0.011, 24 if hi else 10, 1, 0.004, gap=0.011)
    out.append(g.role(st, "webbing"))
    return out


def sash(hi, tree, name, sign, gap, role, w=0.022):
    up = Vector((sign * 0.3, 0.02, 0.54)).normalized()
    e1 = Vector((0, -1, 0))
    e2 = (up - e1 * up.dot(e1)).normalized()
    W = g.Wrap(tree, (sign * -0.02, 0.012, 1.23), e1.cross(e2), e1, e2)
    ob = g.panel(name + sfx(hi), W, -180, 180, -w, w, 64 if hi else 26, 1, 0.007, closed=True, gap=gap)

    if hi:
        g.bevel(ob, 0.002, 1, 30)

    return W, g.role(ob, role)


def bandolier(hi, tree):
    S, strap = sash(hi, tree, "bandolier", 1, 0.006, "strap", 0.024)
    out = [strap]
    loops = []

    for k in range(9):
        u = -46 + k * 9.0
        M = g.frame(S, u, 0.0, 0.013)
        loops.append(g.placed_box(f"loop{k}", M, (0.016, 0.012, 0.04), (0, -0.006, 0), 0.003, 2 if hi else 1))

        out.append(g.role(g.placed_box(f"tip{k}" + sfx(hi), M, (0.009, 0.008, 0.014), (0, -0.006, 0.026), 0.003, 2 if hi else 1), "brass"))

    lp = rk.join("loop" + sfx(hi), loops)
    out.append(g.role(lp, "strap"))

    return out


def satchel_strap(hi, tree):
    S, strap = sash(hi, tree, "satstrap", -1, 0.016, "satchel", 0.019)

    return [strap]


def satchel(hi, tree):
    W = g.Wrap(tree, (0, 0.014, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    M = g.frame(W, 104, 0.9, 0.052) @ Matrix.Rotation(math.radians(4), 4, "Y")
    segs = 3 if hi else 1
    out = []
    body = g.placed_box("satchel" + sfx(hi), M, (0.2, 0.075, 0.17), (0, -0.0375, 0), 0.022 if hi else 0.02, segs)

    if hi:
        wobble(body, 0.003, 14.0, 2.0)

    out.append(g.role(body, "satchel"))
    out.append(g.role(g.placed_box("satflap" + sfx(hi), M, (0.206, 0.083, 0.1), (0, -0.0385, 0.04), 0.012, segs), "satchel"))

    for k, x in enumerate((-0.05, 0.05)):
        out.append(g.role(g.placed_box(f"pstrap{k}" + sfx(hi), M, (0.018, 0.084, 0.07), (x, -0.039, 0.012), 0.003, 1), "strap"))
        out.append(g.role(g.placed_box(f"buckle_s{k}" + sfx(hi), M, (0.022, 0.086, 0.016), (x, -0.039, -0.018), 0.002, 1), "brass"))

    if hi:
        st = g.stitches("satchel_st", M, 0.2, 0.17, -0.0762, 0.008)

        if st:
            out.append(g.role(st, "thread"))

    return out


def belt(hi, tree):
    W = g.Wrap(tree, (0, 0.015, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    segs = 2 if hi else 1
    out = []
    b = g.panel("belt" + sfx(hi), W, -180, 180, 0.945, 0.99, 48 if hi else 20, 2 if hi else 1, 0.011, closed=True, gap=0.014)
    g.bevel(b, 0.003, segs, 30)
    out.append(g.role(b, "strap"))
    bm = g.frame(W, 0, 0.9675, 0.026)
    out.append(g.role(g.placed_box("buckle" + sfx(hi), bm, (0.056, 0.008, 0.05), (0, -0.004, 0), 0.004, segs), "brass"))
    out.append(g.role(g.placed_box("keeper" + sfx(hi), bm, (0.016, 0.012, 0.05), (0.04, -0.005, 0), 0.002, 1), "strap"))

    for k, u in enumerate((-34, 34)):
        out += [o for o in sg.pouch(hi, f"pouch{k}", W, u, 0.94, 0.026, 0.07, 0.085, 0.036, flap=True)]

    return out


def hem(hi, tree):
    W = g.Wrap(tree, (0, 0.03, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    z_top, z_bot = 0.975, (0.763 if hi else 0.775)
    nv = 8 if hi else 4
    zs = [z_top + (z_bot - z_top) * j / nv for j in range(nv + 1)]
    sub = [z_top + (z_bot - z_top) * k / 24 for k in range(25)]
    out = []

    def rmax(u, z):
        a = math.radians(u)
        r = 0.0

        for zz in sub:
            if zz < z - 1e-6:
                break

            r = max(r, W.radius(a, zz))

        return min(r, 0.26)

    grow = 3 if hi else 0

    for name, u0, u1 in (("hemf", -80 - grow, 80 + grow), ("hemb", 100 - grow, 260 + grow)):
        nu = 18 if hi else 8
        verts, faces = [], []

        for layer in (0, 1):
            for j, z in enumerate(zs):
                f = j / nv

                for i in range(nu + 1):
                    u = u0 + (u1 - u0) * i / nu
                    a = math.radians(u)
                    dirv = Vector((math.sin(a), -math.cos(a), 0))
                    fold = 0.0

                    if hi:
                        fold = 0.007 * f * math.sin(a * 9 + 1.3) + 0.003 * pnoise(Vector((u * 0.05, z * 8, 0)))

                    d = 0.005 + 0.02 * f ** 1.4 + fold + (0.006 if layer else 0.0) + (0.0015 if hi else 0.0)
                    edge = min(i, nu - i) / nu
                    lift = 0.05 * (1 - min(1.0, edge * 2.4)) ** 2 * f
                    p = Vector((0, 0.03, z + lift)) + dirv * (rmax(u, z) + d)
                    verts.append(tuple(p))

        cols = nu + 1
        k = cols * (nv + 1)

        def idx(i, j, layer):
            return layer * k + j * cols + i

        for j in range(nv):
            for i in range(nu):
                faces.append((idx(i, j, 1), idx(i + 1, j, 1), idx(i + 1, j + 1, 1), idx(i, j + 1, 1)))
                faces.append((idx(i, j + 1, 0), idx(i + 1, j + 1, 0), idx(i + 1, j, 0), idx(i, j, 0)))

        for i in range(nu):
            faces.append((idx(i, nv, 1), idx(i + 1, nv, 1), idx(i + 1, nv, 0), idx(i, nv, 0)))

        for j in range(nv):
            faces.append((idx(0, j + 1, 0), idx(0, j + 1, 1), idx(0, j, 1), idx(0, j, 0)))
            faces.append((idx(nu, j, 0), idx(nu, j, 1), idx(nu, j + 1, 1), idx(nu, j + 1, 0)))

        ob = rk.obj(name + sfx(hi), verts, faces)
        rk.fix_normals(ob)

        if hi:
            g.bevel(ob, 0.002, 1, 40)

        out.append(g.role(ob, "scout_cloth"))

    return out


def smooth01(x):
    x = max(0.0, min(1.0, x))

    return x * x * (3 - 2 * x)


def hem_weights(ob):
    for vg in list(ob.vertex_groups):
        ob.vertex_groups.remove(vg)

    hips = ob.vertex_groups.new(name="DEF-hips")
    L = ob.vertex_groups.new(name="DEF-thigh.L")
    R = ob.vertex_groups.new(name="DEF-thigh.R")

    for v in ob.data.vertices:
        t = smooth01((0.965 - v.co.z) / 0.16)
        s = smooth01((v.co.x / 0.11 + 1) / 2)
        wl = t * 0.9 * s
        wr = t * 0.9 * (1 - s)
        wh = 1 - wl - wr

        for gp, w in ((hips, wh), (L, wl), (R, wr)):
            if w > 0.01:
                gp.add([v.index], w, "REPLACE")

    rk.limit_weights(ob)


def bedroll(hi, tree):
    yb = rk.surface_y(tree, 0.0, 1.07, 1)
    yc = yb + 0.066
    z = 1.075
    sides = 20 if hi else 10
    roll = g.cyl("bedroll" + sfx(hi), (-0.2, yc, z), (0.2, yc, z), 0.062, sides)

    if hi:
        g.bevel(roll, 0.014, 3, 30)
        wobble(roll, 0.003, 12.0, 4.0)

    out = [g.role(roll, "bedroll")]

    for k, x in enumerate((-0.12, 0.12)):
        out.append(g.role(g.cyl(f"rollstrap{k}" + sfx(hi), (x - 0.012, yc, z), (x + 0.012, yc, z), 0.066, sides), "strap"))

    if hi:
        for sx in (-1, 1):
            for k in range(4):
                r = 0.058 - 0.013 * k
                c = Vector((sx * 0.2005, yc, z))
                ring = [c + Vector((0, r * math.cos(2 * math.pi * i / 24), r * math.sin(2 * math.pi * i / 24))) for i in range(25)]
                out.append(g.role(g.strap(f"rollend{sx}{k}", ring, 0.002, 0.002, up=(1, 0, 0)), "thread"))

    return out


class Tilt:
    du = 0.5

    def __init__(self, W, tilt):
        self.W = W
        self.tilt = tilt

    def M(self, u, v, d):
        return self.W.M(u, v + self.tilt * math.cos(math.radians(u)), d)


def puttees(hi, tree, B, side, sx):
    knee = B[f"DEF-thigh.{side}"][1]
    ank = B[f"DEF-shin.{side}"][1]
    ax = (ank - knee).normalized()
    e1 = Vector((0, -1, 0))
    e1 = (e1 - ax * e1.dot(ax)).normalized()
    e2 = ax.cross(e1).normalized()
    W = g.Wrap(tree, knee, ax, e1, e2)
    v_top = (knee.z - 0.445) / max(-ax.z, 0.5)
    v_bot = (knee.z - 0.25) / max(-ax.z, 0.5)
    out = []

    if hi:
        k = 0
        v = v_top

        while v < v_bot:
            S = Tilt(W, 0.008 * (1 if k % 2 else -1))
            b = g.panel(f"wrap{side}{k}_hi", S, -180, 180, v, v + 0.04, 28, 2, 0.005, closed=True, gap=0.004 + 0.001 * k)
            g.bevel(b, 0.0015, 1, 40)
            out.append(g.role(b, "puttee"))
            v += 0.024
            k += 1
    else:
        b = g.panel(f"wrap{side}", W, -180, 180, v_top + 0.004, v_bot + 0.02, 10, 4, 0.007, closed=True, gap=0.006)
        out.append(g.role(b, "puttee"))

    return out


def glove(hi, B, side, sx):
    return [o for o in sg.glove(hi, B, side, sx) if not o.name.startswith(("knuckle", "gtab"))]


def hidden(p):
    x, y, z = p
    ax = abs(x)

    if z < 0.235 or ax > 0.722:
        return True

    return 0.957 < z < 0.985 and ax < 0.22


def roles():
    return {
        "scout_cloth": lambda: cm.split_cloth("scout_cloth", "#c3a97f", "#d8c49d", "#8e7556", "#a68d6c", 0.968, "#a08a68", 0.35),
        "wrap": lambda: shemagh("wrap", "#cdb892", "#e0cfab", "#8f7a5c"),
        "wrapband": lambda: cm.cloth("wrapband", "#6c4d33", "#8a6a4c", "#5b4634", 0.0),
        "lens": lambda: cm.lens("lens", "#141618", "#4e5966", "#7b8794", 1.675, 1.705),
        "rubber": lambda: cm.flat("rubber", "#2a2420", 0.08, 0.06, 500.0),
        "webbing": lambda: cm.webbing("webbing", "#4b3a2a", "#6a5644"),
        "strap": lambda: cm.leather("strap", "#4c3322", "#6e4e36"),
        "satchel": lambda: cm.cloth("satchel", "#7b6446", "#957c5c", "#5b4634", 0.0),
        "bedroll": lambda: cm.cloth("bedroll", "#6e6a52", "#8a8668", "#5b4634", 0.0),
        "puttee": lambda: cm.cloth("puttee", "#b49d76", "#cbb690", "#8e7a5e", 0.25),
        "brass": lambda: cm.metal("brass", "#7d6a45", "#a8915e"),
        "nylon": lambda: cm.nylon("nylon", "#6d5239", "#8a6d52", 0.1),
        "thread": lambda: cm.flat("thread", "#a08a66", 0.06, 0.12, 900.0),
        "glove": lambda: cm.glove("glove", "#5a3e2a", "#6e5640", "#7a5d44"),
        "leather": lambda: cm.leather("leather", "#7a5f43", "#97795a", "#5e4733"),
        "sole": lambda: cm.sole("sole", "#2a2622"),
        "lace": lambda: cm.flat("lace", "#4a3a2b", 0.1, 0.1, 900.0),
        "metal": lambda: cm.metal("metal", "#5a5550", "#8b867e"),
    }


def shemagh(name, base_hex, wear_hex, line_hex):
    nb = rm.NB(name)
    c = cm.cloth_layers(nb, base_hex, wear_hex)
    lx = nb.ramp(nb.wave(26.0, "X", profile="SAW"), 0.0, 1.0, 0.86, 0.95)
    lz = nb.ramp(nb.wave(26.0, "Z", profile="SAW"), 0.0, 1.0, 0.86, 0.95)
    grid = nb.math("MAXIMUM", lx, lz)
    patchy = nb.ramp(nb.noise(5.0, 3.0), 0.35, 0.8, 0.3, 0.7)
    c = nb.mix(nb.math("MULTIPLY", grid, patchy), c, rm.col(line_hex))

    return nb.out(c)


def nearest_bone(B, p, names):
    return min(names, key=lambda n: rk.seg_dist(p, B[n][0], B[n][1])[0])


def groups(B, tree):
    out = []
    out.append(("rigid:DEF-head", wrap_head(False), wrap_head(True)))
    out.append(("transfer", bandolier(False, tree) + satchel_strap(False, tree), bandolier(True, tree) + satchel_strap(True, tree)))
    out.append(("transfer", belt(False, tree), belt(True, tree)))
    lo = hem(False, tree)

    for o in lo:
        hem_weights(o)

    out.append(("keep", lo, hem(True, tree)))
    out.append(("rigid:DEF-hips", satchel(False, tree), satchel(True, tree)))
    bone = nearest_bone(B, Vector((0, 0.1, 1.075)), ("DEF-hips", "DEF-spine.001", "DEF-spine.002"))
    print("SCOUT bedroll bone", bone)
    out.append((f"rigid:{bone}", bedroll(False, tree), bedroll(True, tree)))

    for side, sx in SIDES:
        out.append((f"glove:{side}", glove(False, B, side, sx) + [sg.mitt_lod2(B, side, sx)], glove(True, B, side, sx)))
        out.append((f"boot:{side}", sg.boot(False, B, side, sx), sg.boot(True, B, side, sx)))
        out.append((f"rigid:DEF-shin.{side}", puttees(False, tree, B, side, sx), puttees(True, tree, B, side, sx)))

    return out
