import math

from mathutils import Matrix, Vector
from mathutils.noise import noise as pnoise

import crewmats as cm
import realgear as g
import realkit as rk
import swatgear as sg
from realmats import NB, col, dust_low, edge_wear, shade

SIDES = sg.SIDES
BODY_ROLE = "coverall"
ORANGE = "#c4571f"
ORANGE_WEAR = "#d9783e"
HAT_C = Vector((0, 0.006, 1.703))

TORSO_BANDS = ((1.165, 1.2), (1.235, 1.27))
ARM_BANDS = ((0.335, 0.37), (0.585, 0.62))
LEG_BANDS = ((0.3, 0.335), (0.37, 0.405))


def window(nb, f, a, b, e=0.0025):
    up = nb.ramp(f, 0.0, 1.0, a - e, a)
    down = nb.ramp(f, 1.0, 0.0, b, b + e)

    return nb.math("MULTIPLY", up, down)


def gate(nb, f, a, b, e=0.01):
    return window(nb, f, a, b, e)


def coverall():
    nb = NB("coverall")
    c = cm.cloth_layers(nb, ORANGE, ORANGE_WEAR, 0.1)
    x, y, z = nb.sep()
    ax = nb.math("ABSOLUTE", x)
    torso = gate(nb, ax, -1.0, 0.26)
    arms = gate(nb, z, 1.3, 2.0)
    legs = gate(nb, z, -1.0, 0.62)
    mask = None

    for a, b in TORSO_BANDS:
        m = nb.math("MULTIPLY", window(nb, z, a, b), torso)
        mask = m if mask is None else nb.math("MAXIMUM", mask, m)

    for a, b in ARM_BANDS:
        mask = nb.math("MAXIMUM", mask, nb.math("MULTIPLY", window(nb, ax, a, b), arms))

    for a, b in LEG_BANDS:
        mask = nb.math("MAXIMUM", mask, nb.math("MULTIPLY", window(nb, z, a, b), legs))

    band = shade(nb, col("#aeb1b0"), 0.07, 0.12, 1400.0, 6.0)
    grime = nb.ramp(nb.noise(9.0, 5.0, 0.65), 0.0, 0.45, 0.55, 0.8)
    band = nb.mix(grime, band, col("#8c8a83"))
    c = nb.mix(mask, c, band)
    c = dust_low(nb, c, col("#6a5a45"), 0.06, 0.55, 0.5)

    return nb.out(c)


def hat_mat():
    nb = NB("hat")
    c = shade(nb, col("#d6a417"), 0.07, 0.04, 800.0)
    top = nb.ramp(nb.sep()[2], 0.92, 1.06, 1.72, 1.81)
    c = nb.mul(c, top)
    grime = nb.ramp(nb.noise(5.0, 5.0, 0.6), 0.0, 0.35, 0.5, 0.78)
    c = nb.mix(grime, c, col("#8b6a1a"))
    scr = nb.ramp(nb.noise(10.0, 2.0, 0.5, nb.scale_vec(1.0, 30.0, 1.0)), 0.0, 0.5, 0.7, 0.75)
    c = nb.mix(scr, c, col("#ecd27a"))
    c = edge_wear(nb, c, col("#efd58a"), 0.6, 0.5, 0.56)

    return nb.out(c)


ROLES = {
    "coverall": coverall,
    "pocket": lambda: cm.cloth("pocket", ORANGE, ORANGE_WEAR, "#6a5a45", 0.3),
    "zip": lambda: cm.webbing("zip", "#8a3a14", "#b0582a"),
    "knit": lambda: cm.knit("knit", "#2a2c2f"),
    "hat": hat_mat,
    "hatband": lambda: cm.plastic("hatband", "#3b3d3f", "#6d6f70"),
    "rubber": lambda: cm.plastic("rubber", "#45484c", "#6f7277"),
    "mask_frame": lambda: cm.plastic("mask_frame", "#232528", "#55585c"),
    "lens": lambda: cm.lens("lens", "#141a20", "#62707c", "#8a97a2", 1.625, 1.745),
    "filter": lambda: cm.plastic("filter", "#2b2c2e", "#5b5d60", "#3e4043"),
    "filtercap": lambda: cm.plastic("filtercap", "#8d8f8a", "#b3b5b0"),
    "strap": lambda: cm.webbing("strap", "#1f2022", "#45474a"),
    "leather": lambda: cm.leather("leather", "#5a3a22", "#80593a"),
    "pouch": lambda: cm.leather("pouch", "#6b4a2c", "#93704a"),
    "nylon": lambda: cm.nylon("nylon", "#1d1e20", "#45474a", 0.2),
    "webbing": lambda: cm.webbing("webbing", "#2a2b2d", "#505255"),
    "hardplastic": lambda: cm.plastic("hardplastic", "#26282b", "#5a5d61", "#3f4246"),
    "bag": lambda: cm.nylon("bag", "#7a6747", "#a08c66", 0.3),
    "bagbase": lambda: cm.plastic("bagbase", "#2a2a29", "#565552"),
    "cable": lambda: cm.plastic("cable", "#1c1d1f", "#47494d"),
    "plug": lambda: cm.plastic("plug", "#c9a223", "#e3c55e"),
    "grip_red": lambda: cm.plastic("grip_red", "#8e2f22", "#b65544"),
    "grip_yel": lambda: cm.plastic("grip_yel", "#c79a22", "#e2bf5a"),
    "wood": lambda: cm.leather("wood", "#8a6440", "#a98058"),
    "steel": lambda: cm.metal("steel", "#5a5d60", "#a3a6a8"),
    "metal": lambda: cm.metal("metal", "#6a6c6c", "#a5a7a6"),
    "tape": lambda: cm.plastic("tape", "#2e3033", "#5c5f62"),
    "glove": lambda: cm.glove("glove", "#a47c4b", "#c2a171", "#d3b98c"),
    "velcro": lambda: cm.leather("velcro", "#7b5a36", "#9a7750"),
    "leatherboot": lambda: cm.leather("leatherboot", "#4a3122", "#6e4e36", "#7e7f7c"),
    "toecap": lambda: cm.metal("toecap", "#6c6e6c", "#a9aba7"),
    "sole": lambda: cm.sole("sole", "#1e1d1c"),
    "lace": lambda: cm.flat("lace", "#3a2c20", 0.1, 0.1, 900.0),
    "thread": lambda: cm.flat("thread", "#3d342a", 0.06, 0.12, 900.0),
    "padsoft": lambda: cm.nylon("padsoft", "#222326", "#4a4c50", 0.3),
}

TINY = ("hatlug", "hatrib_s", "strap_", "filtercap", "filterport", "lensrim", "plug", "tip", "bandloop", "buckle", "lace", "gtab", "thenar", "bootcollar", "cstrap", "keeper", "rstrapside", "kneestrap", "tapeclip", "pliers", "screw", "zip", "flap")
LOD2_DROP = ("hatband", "hatrib", "pocket", "pouchf", "hammer", "tape", "cable", "bagpock", "baghandle", "filter", "chin", "kneesoft", "spock", "rstrapf")


def hidden(p):
    x, y, z = p
    ax = abs(x)

    if z < 0.235 or ax > 0.722:
        return True

    if 0.957 < z < 0.985 and ax < 0.25:
        return True

    return False


def wobble(ob, amp, scale):
    for v in ob.data.vertices:
        v.co += v.normal * amp * pnoise(v.co * scale)

    return ob


def orient(ob, centre):
    c = Vector(centre)
    score = sum(p.area * p.normal.dot(p.center - c) for p in ob.data.polygons)

    if score < 0:
        for p in ob.data.polygons:
            p.flip()

        ob.data.update()

    return ob


def sfx(hi):
    return "_hi" if hi else ""


def hat_bottom(u):
    a = abs(u)

    return 0.0 if a < 100 else -0.012 * (a - 100) / 80


def hard_hat(hi):
    E = g.Ellip(HAT_C, 0.112, 0.136, 0.112)
    n = 48 if hi else 20
    m = 12 if hi else 5
    rings = []

    for k in (0, 1):
        ring = []

        for i in range(n):
            u = -180 + 360 * i / n
            p = E.M(u, hat_bottom(u), 0.0)
            c = Vector((HAT_C.x, HAT_C.y, p.z))
            ring.append(tuple(c + (p - c) * 0.9 + Vector((0, 0, 0.014 * (1 - k)))))

        rings.append(ring)

    rings.reverse()

    for j in range(m + 1):
        f = j / m
        ring = []

        for i in range(n):
            u = -180 + 360 * i / n
            vb = hat_bottom(u)
            th = math.acos(max(-0.99, min(0.99, vb / E.rz)))
            t = th * (1 - f) + 0.12 * f
            ring.append(tuple(E.M(u, E.rz * math.cos(t), 0.0)))

        rings.append(ring)

    shell = orient(rk.loft("hatshell" + sfx(hi), rings, False, True), HAT_C)

    if hi:
        g.bevel(shell, 0.002, 2, 50)

    out = [g.role(shell, "hat")]

    def brim_pt(u, s, dz):
        p = E.M(u, hat_bottom(u), 0.0)
        r = Vector((p.x - HAT_C.x, p.y - HAT_C.y, 0)).normalized()
        a = math.radians(u)
        ext = 0.01 + 0.055 * max(0.0, math.cos(a)) ** 2 + 0.014 * max(0.0, -math.cos(a)) ** 2
        drop = 0.016 * (ext / 0.065) * s + 0.004 * s

        return p + r * (ext * s - 0.004) + Vector((0, 0, -drop + dz))

    steps = (0.0, 0.4, 0.75, 1.0) if hi else (0.0, 0.6, 1.0)
    top = [[tuple(brim_pt(-180 + 360 * i / n, s, 0.0)) for i in range(n)] for s in steps]
    bot = [[tuple(brim_pt(-180 + 360 * i / n, s, -0.007)) for i in range(n)] for s in reversed(steps)]
    brim = rk.loft("hatbrim" + sfx(hi), top + bot, False, False)

    if hi:
        g.bevel(brim, 0.0015, 1, 40)

    out.append(g.role(brim, "hat"))

    def rib(name, x0, w, h, t0, t1):
        k = 16 if hi else 7
        s = math.sqrt(max(1 - (x0 / E.rx) ** 2, 0.05))
        verts, faces = [], []

        for i in range(k + 1):
            t = math.radians(t0 + (t1 - t0) * i / k)
            p = HAT_C + Vector((x0, -E.ry * s * math.cos(t), E.rz * s * math.sin(t)))
            nrm = Vector((p.x / E.rx ** 2, (p.y - HAT_C.y) / E.ry ** 2, (p.z - HAT_C.z) / E.rz ** 2)).normalized()
            side = Vector((1, 0, 0))
            side = (side - nrm * side.dot(nrm)).normalized()
            taper = min(1.0, 4 * min(i, k - i) / k + 0.35)

            for a, b in ((-1, -0.004), (1, -0.004), (0.6, h * taper), (-0.6, h * taper)):
                verts.append(tuple(p + side * a * w / 2 + nrm * b))

        for i in range(k):
            for q in range(4):
                a, b = i * 4 + q, i * 4 + (q + 1) % 4
                faces.append((a, b, b + 4, a + 4))

        faces.append((3, 2, 1, 0))
        faces.append((k * 4, k * 4 + 1, k * 4 + 2, k * 4 + 3))
        ob = rk.obj(name + sfx(hi), verts, faces)
        rk.fix_normals(ob)

        if hi:
            g.bevel(ob, 0.002, 2, 30)

        return g.role(ob, "hat")

    out.append(rib("hatrib_c", 0.0, 0.026, 0.012, 14, 166))

    for side, sx in SIDES:
        out.append(rib("hatrib_s" + side, sx * 0.046, 0.014, 0.008, 22, 150))

    for side, sx in SIDES:
        for k, u in enumerate((62, 118)):
            M = g.frame(E, sx * u, 0.012, 0.0)
            out.append(g.role(g.placed_box(f"hatlug{side}{k}", M, (0.022, 0.012, 0.026), (0, -0.004, 0), 0.003, 2 if hi else 1), "hat"))

    band = rk.loft("hatband" + sfx(hi), [[(x, HAT_C.y + y, z) for x, y in rk.superellipse(0.083, 0.106, n, 2.0, math.pi / 2)] for z in (1.69, 1.716)], False, False)
    orient(band, (0, HAT_C.y, 1.703))
    out.append(g.role(band, "hatband"))
    nape = g.placed_box("hatband_nape" + sfx(hi), Matrix.Translation((0, HAT_C.y + 0.1, 1.676)), (0.07, 0.012, 0.026), (0, 0, 0), 0.004, 2 if hi else 1)
    out.append(g.role(nape, "hatband"))

    return out


def mask(hi, head_lo):
    tree = rk.bvh(head_lo)
    W = g.Wrap(tree, (0, 0.0, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    out = []

    def taper(v):
        return 0.66 + 0.34 * min(1.0, max(0.0, (v - 1.58) / 0.13))

    seal = g.panel("maskseal" + sfx(hi), W, -88, 88, 1.585, 1.75, 22 if hi else 9, 12 if hi else 5, 0.014, gap=0.002, taper=taper, bulge=0.004)
    g.bevel(seal, 0.005, 2 if hi else 1, 30)
    out.append(g.role(seal, "rubber"))

    def ltaper(v):
        return 0.7 + 0.3 * min(1.0, max(0.0, (v - 1.6) / 0.09))

    lens = g.panel("lens" + sfx(hi), W, -66, 66, 1.62, 1.735, 18 if hi else 8, 10 if hi else 4, 0.004, gap=0.017, taper=ltaper, bulge=0.006)

    if hi:
        g.bevel(lens, 0.002, 2, 40)

    out.append(g.role(lens, "lens"))
    rim = []
    k = 40 if hi else 16

    for i in range(k + 1):
        t = 2 * math.pi * i / k
        cu, cv = 0.0, 1.6775
        hu, hv = 66, 0.0575
        u = hu * math.copysign(abs(math.sin(t)) ** 0.5, math.sin(t))
        v = cv + hv * math.copysign(abs(math.cos(t)) ** 0.6, math.cos(t))
        u *= ltaper(v)
        rim.append(W.M(u, v, 0.019))

    out.append(g.role(g.strap("lensrim" + sfx(hi), rim, 0.01, 0.006, up=(0, -1, 0)), "mask_frame"))
    chin = g.panel("chincup" + sfx(hi), W, -34, 34, 1.585, 1.615, 10 if hi else 4, 3 if hi else 1, 0.008, gap=0.015, bulge=0.004)
    g.bevel(chin, 0.003, 2 if hi else 1, 30)
    out.append(g.role(chin, "rubber"))
    sx = -1
    base = W.M(sx * 44, 1.603, 0.018)
    outward = (W.M(sx * 44, 1.603, 0.06) - base).normalized()
    d = (outward + Vector((sx * 0.25, -0.1, -0.3))).normalized()
    out.append(g.role(g.cyl("filterport" + sfx(hi), base - d * 0.004, base + d * 0.016, 0.022, 16 if hi else 8), "mask_frame"))
    f0 = base + d * 0.014
    f1 = f0 + d * 0.042
    can = g.cyl("filter" + sfx(hi), f0, f1, 0.038, 24 if hi else 12)
    g.bevel(can, 0.005 if hi else 0.004, 2 if hi else 1, 30)
    out.append(g.role(can, "filter"))
    out.append(g.role(g.cyl("filtercap" + sfx(hi), f1 - d * 0.004, f1 + d * 0.005, 0.034, 24 if hi else 12, 0.031), "filtercap"))

    if hi:
        for r in (0.012, 0.022, 0.031):
            ring = []
            x, y, z = rk.frame(d)

            for i in range(25):
                a = 2 * math.pi * i / 24
                ring.append(f1 + d * 0.0055 + x * math.cos(a) * r + y * math.sin(a) * r)

            out.append(g.role(g.strap(f"filtergroove{int(r * 1000)}", ring, 0.003, 0.0015, up=tuple(d)), "filter"))

    for side, s in SIDES:
        for k, (u, v) in enumerate(((84, 1.715), (84, 1.605))):
            a = W.M(s * u, v, 0.008)
            b = W.M(s * 120, v + (0.02 if k == 0 else 0.035), 0.004)
            c = W.M(s * 160, v + (0.035 if k == 0 else 0.055), 0.004)
            pts = [a, b, c]
            out.append(g.role(g.strap(f"strap_{side}{k}" + sfx(hi), pts, 0.016, 0.003, up=(s, 0, 0)), "strap"))

    pad = g.panel("strap_pad" + sfx(hi), W, 150, 210, 1.635, 1.695, 8 if hi else 3, 2 if hi else 1, 0.004, gap=0.003)
    out.append(g.role(pad, "strap"))

    return out


def coverall_bits(hi, fit):
    F, Bk = sg.plate_surfaces(fit)
    out = []
    zp = g.panel("zip" + sfx(hi), F, -0.012, 0.012, -0.08, 0.44, 1, 16 if hi else 6, 0.005, gap=0.0)
    out.append(g.role(zp, "zip"))

    torso = g.Wrap(fit, (0, 0.012, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))

    for side, sx in SIDES:
        u0, u1 = sorted((sx * 12, sx * 38))
        pk = g.panel("pocket" + side + sfx(hi), torso, u0, u1, 1.285, 1.37, 6 if hi else 2, 4 if hi else 1, 0.006, gap=0.001)
        g.bevel(pk, 0.002, 2 if hi else 1, 30)
        out.append(g.role(pk, "pocket"))
        u0, u1 = sorted((sx * 11, sx * 39))
        fl = g.panel("pocketflap" + side + sfx(hi), torso, u0, u1, 1.345, 1.383, 6 if hi else 2, 2 if hi else 1, 0.006, gap=0.006)
        g.bevel(fl, 0.002, 2 if hi else 1, 30)
        out.append(g.role(fl, "pocket"))

    rings = []

    for z, rx, ry, dy in ((1.5, 0.074, 0.066, 0.0), (1.53, 0.083, 0.075, 0.0), (1.522, 0.096, 0.087, 0.004), (1.495, 0.112, 0.1, 0.008), (1.47, 0.122, 0.106, 0.01)):
        rings.append([(x, 0.022 + dy + y, z + 0.012 * max(0.0, -y / ry) ** 2 * (z < 1.51)) for x, y in rk.superellipse(rx, ry, 28 if hi else 14, 2.2, math.pi / 2)])

    collar = orient(rk.loft("collar" + sfx(hi), rings, True, False), (0, 0.022, 1.49))

    if hi:
        g.subsurf(collar, 1)

    out.append(g.role(collar, "pocket"))

    return out


def knee_pads(hi, B):
    out = []

    for side, sx in SIDES:
        knee = B[f"DEF-thigh.{side}"][1]
        E = g.Ellip(knee + Vector((0, -0.004, -0.004)), 0.068, 0.072, 0.1)
        soft = g.panel("kneesoft" + side + sfx(hi), E, -70, 70, -0.07, 0.072, 12 if hi else 4, 8 if hi else 3, 0.012, gap=0.004)
        g.bevel(soft, 0.004, 2 if hi else 1, 30)
        out.append((g.role(soft, "padsoft"), f"DEF-shin.{side}"))
        cap = g.panel("kneecap" + side + sfx(hi), E, -50, 50, -0.058, 0.06, 12 if hi else 4, 10 if hi else 3, 0.009, gap=0.017, bulge=0.007)
        g.bevel(cap, 0.004, 2 if hi else 1, 30)
        out.append((g.role(cap, "hardplastic"), f"DEF-shin.{side}"))
        strap = g.panel("kneestrap" + side + sfx(hi), E, -180, 180, -0.064, -0.042, 20 if hi else 10, 1, 0.004, closed=True, gap=0.0)
        out.append((g.role(strap, "webbing"), f"DEF-shin.{side}"))

    return out


def torus(name, c, R, r, nmaj, nmin, normal):
    c = Vector(c)
    ax, ay, az = rk.frame(Vector(normal))
    verts, faces = [], []

    for i in range(nmaj):
        a = 2 * math.pi * i / nmaj
        d = ax * math.cos(a) + ay * math.sin(a)

        for j in range(nmin):
            b = 2 * math.pi * j / nmin
            verts.append(tuple(c + d * (R + r * math.cos(b)) + az * r * math.sin(b)))

    for i in range(nmaj):
        for j in range(nmin):
            i1, j1 = (i + 1) % nmaj, (j + 1) % nmin
            faces.append((i * nmin + j, i1 * nmin + j, i1 * nmin + j1, i * nmin + j1))

    ob = rk.obj(name, verts, faces)
    rk.fix_normals(ob)

    return ob


def tool_bag(hi, fit):
    F, Bk = sg.plate_surfaces(fit)
    yb = Bk.ys
    dep = 0.17
    yc = yb + 0.012 + dep / 2
    segs = 3 if hi else 1
    out = []
    main = rk.rbox("bag" + sfx(hi), (0.34, dep, 0.34), (0, yc, 1.255), 0.045 if hi else 0.04, segs)

    if hi:
        g.subsurf(main, 1)
        wobble(main, 0.004, 9.0)

    out.append(g.role(main, "bag"))
    out.append(g.role(rk.rbox("bagbase" + sfx(hi), (0.35, dep + 0.012, 0.05), (0, yc, 1.098), 0.014, segs), "bagbase"))
    out.append(g.role(rk.rbox("bagtop" + sfx(hi), (0.33, dep - 0.012, 0.03), (0, yc, 1.43), 0.014, segs), "bagbase"))
    out.append(g.role(rk.rbox("bagpock" + sfx(hi), (0.28, 0.05, 0.16), (0, yc + dep / 2 + 0.018, 1.2), 0.02, segs), "bag"))

    for side, sx in SIDES:
        out.append(g.role(rk.rbox("spock" + side + sfx(hi), (0.045, 0.12, 0.18), (sx * 0.183, yc + 0.006, 1.19), 0.016, segs), "bag"))

    h0 = Vector((-0.06, yc, 1.445))
    h1 = Vector((0.06, yc, 1.445))
    out.append(g.role(g.strap("baghandle" + sfx(hi), [h0, h0 + Vector((0.015, 0, 0.04)), h1 + Vector((-0.015, 0, 0.04)), h1], 0.03, 0.008, up=(0, 0, 1)), "leather"))
    cc = Vector((0, yc + dep / 2 + 0.06, 1.25))
    nmaj = 28 if hi else 16
    nmin = 8 if hi else 4

    for k in range(3 if hi else 2):
        jit = Vector(((k - 1) * 0.006, 0.012 * k - 0.004, (k - 1) * 0.007))
        tor = torus(f"cable{k}" + sfx(hi), cc + jit, 0.112 - 0.004 * k, 0.0105, nmaj, nmin, (0, 1, 0.12 * (k - 1)))
        out.append(g.role(tor, "cable"))

    pl = cc + Vector((0.08, 0.01, -0.105))
    out.append(g.role(rk.rbox("plug" + sfx(hi), (0.04, 0.032, 0.05), pl, 0.008, 2 if hi else 1), "plug"))
    tail = [cc + Vector((0.106, 0.0, -0.03)), cc + Vector((0.1, 0.008, -0.07)), pl + Vector((0, 0, 0.022))]
    out.append(g.role(g.strap("plugtail" + sfx(hi), tail, 0.02, 0.02, up=(0, 1, 0)), "cable"))

    for k, x in enumerate((-0.075, 0.075)):
        y0 = yc + dep / 2
        pts = [Vector((x, y0 + 0.002, 1.41)), Vector((x, cc.y + 0.024, 1.37)), Vector((x, cc.y + 0.026, 1.25)), Vector((x, cc.y + 0.024, 1.13)), Vector((x, y0 + 0.002, 1.1))]
        out.append(g.role(g.strap(f"cstrap{k}" + sfx(hi), pts, 0.026, 0.005, up=(1, 0, 0)), "webbing"))

    return out


def tool_belt(hi, fit):
    W = g.Wrap(fit, (0, 0.015, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    segs = 2 if hi else 1
    belt_parts, hang = [], []
    b = g.panel("belt" + sfx(hi), W, -180, 180, 0.948, 0.992, 48 if hi else 20, 2 if hi else 1, 0.011, closed=True, gap=0.003)
    g.bevel(b, 0.003, segs, 30)
    belt_parts.append(g.role(b, "leather"))
    bm = g.frame(W, 0, 0.97, 0.014)
    belt_parts.append(g.role(g.placed_box("buckle" + sfx(hi), bm, (0.064, 0.01, 0.054), (0, -0.005, 0), 0.006, segs), "metal"))

    def pouch(name, u, w, h, dep, mat):
        M = g.frame(W, u, 0.968, 0.014)
        back = g.placed_box(name + sfx(hi), M, (w, 0.012, h), (0, -0.006, -h / 2 + 0.03), 0.005, segs)
        hang.append(g.role(back, mat))
        f1 = g.placed_box(name + "f1" + sfx(hi), M, (w * 0.96, dep, h * 0.62), (0, -0.012 - dep / 2, -h + h * 0.31 + 0.03), 0.012 if hi else 0.01, 3 if hi else 1)
        hang.append(g.role(f1, mat))
        f2 = g.placed_box(name + "f2" + sfx(hi), M, (w * 0.5, dep * 0.55, h * 0.5), (-w * 0.2, -0.012 - dep - dep * 0.25, -h + h * 0.25 + 0.03), 0.01 if hi else 0.008, 3 if hi else 1)
        hang.append(g.role(f2, mat))

        if hi:
            st = g.stitches(name + "_st", M @ Matrix.Translation((0, 0, -h + h * 0.31 + 0.03)), w * 0.96, h * 0.62, -0.012 - dep - 0.0012, 0.006, edges="lrb")

            if st:
                hang.append(g.role(st, "thread"))

        return M, dep

    M, dep = pouch("pouchR", -72, 0.15, 0.17, 0.05, "pouch")
    tools = ((-0.05, "grip_red", 0.0105), (-0.022, "grip_yel", 0.0095), (0.012, "grip_red", 0.009))

    for k, (x, mat, r) in enumerate(tools):
        p0 = M @ Vector((x, -0.03, -0.03))
        p1 = M @ Vector((x + 0.004, -0.034, 0.06))
        hang.append(g.role(rk.capsule(f"screw{k}" + sfx(hi), p0, p1, r, r * 0.9, n=10 if hi else 6, cap_rings=2, mid=2), mat))

    for k, dx in enumerate((-0.008, 0.008)):
        p0 = M @ Vector((0.045, -0.03, -0.04))
        p1 = M @ Vector((0.045 + dx * 2.2, -0.032, 0.05))
        hang.append(g.role(rk.capsule(f"pliers{k}" + sfx(hi), p0, p1, 0.0075, 0.0065, n=8 if hi else 5, cap_rings=2, mid=2), "grip_red"))

    pj = M @ Vector((0.045, -0.032, 0.062))
    hang.append(g.role(rk.rbox("pliers_jaw" + sfx(hi), (0.018, 0.012, 0.035), pj + Vector((0, 0, 0.012)), 0.004, segs), "steel"))
    M2, dep2 = pouch("pouchL", 74, 0.12, 0.15, 0.045, "nylon")

    for k, x in enumerate((-0.025, 0.02)):
        p0 = M2 @ Vector((x, -0.03, -0.02))
        p1 = M2 @ Vector((x, -0.032, 0.05))
        hang.append(g.role(rk.capsule(f"screwL{k}" + sfx(hi), p0, p1, 0.009, 0.008, n=10 if hi else 6, cap_rings=2, mid=2), "grip_yel" if k else "grip_red"))

    Mh = g.frame(W, 112, 0.94, 0.014)
    hang.append(g.role(g.placed_box("hammerloop" + sfx(hi), Mh, (0.05, 0.03, 0.03), (0, -0.016, 0), 0.006, segs), "leather"))
    hp0 = Mh @ Vector((0, -0.022, -0.2))
    hp1 = Mh @ Vector((0, -0.022, 0.06))
    hang.append(g.role(rk.capsule("hammer_h" + sfx(hi), hp0, hp1, 0.012, 0.011, n=10 if hi else 6, cap_rings=2, mid=3), "wood"))
    hh = Mh @ Vector((0, -0.022, 0.075))
    head_dir = (Mh.to_3x3() @ Vector((0, -1, 0))).normalized()
    hang.append(g.role(g.cyl("hammer_head" + sfx(hi), hh - head_dir * 0.04, hh + head_dir * 0.06, 0.014, 10 if hi else 6, 0.011), "steel"))
    Mt = g.frame(W, 36, 0.93, 0.014)
    hang.append(g.role(g.placed_box("tape" + sfx(hi), Mt, (0.068, 0.038, 0.068), (0, -0.022, -0.01), 0.014 if hi else 0.012, 3 if hi else 1), "tape"))
    hang.append(g.role(g.placed_box("tapeclip" + sfx(hi), Mt, (0.022, 0.006, 0.06), (0, -0.002, 0.0), 0.002, 1), "steel"))
    hang.append(g.role(g.placed_box("tapetip" + sfx(hi), Mt, (0.03, 0.01, 0.012), (0, -0.045, -0.04), 0.002, 1), "plug"))

    return belt_parts, hang


def toe_cap(hi, side, sx):
    x0 = sx * 0.089
    n = 20 if hi else 10
    secs = [(-0.118, 0.049, 0.088), (-0.14, 0.047, 0.08), (-0.162, 0.043, 0.074), (-0.18, 0.035, 0.068), (-0.193, 0.022, 0.062)]
    rings = []

    for y, hw, top in secs:
        bot = 0.03 + max(0.0, -0.12 - y) * 0.12
        zc = (top + bot) / 2
        rz = (top - bot) / 2
        rings.append([(x0 + a + sx * 0.004 * (y < -0.1), y - 0.004, zc + b) for a, b in rk.superellipse(hw + 0.004, rz + 0.004, n, 2.3, math.pi / 2)])

    ob = orient(rk.loft("toecap" + side + sfx(hi), rings, False, True), (x0, -0.12, 0.05))

    if hi:
        g.subsurf(ob, 1)

    return g.role(ob, "toecap")


def boot(hi, B, side, sx):
    out = []

    for o in sg.boot(hi, B, side, sx):
        if o.get("role") == "leather":
            o["role"] = "leatherboot"

        out.append(o)

    out.append(toe_cap(hi, side, sx))

    return out


def build(B, tree):
    import rangergear as rg

    groups = []
    head_lo = sg.head(False, B)
    groups.append(("rigid:DEF-head", [head_lo], [sg.head(True, B)]))
    groups.append(("rigid:DEF-head", [*hard_hat(False), *mask(False, head_lo)], [*hard_hat(True), *mask(True, head_lo)]))
    groups.append(("transfer", coverall_bits(False, tree), coverall_bits(True, tree)))

    lo_s, hi_s = rg.ruck_straps(False, tree), rg.ruck_straps(True, tree)

    for o in lo_s + hi_s:
        if o.get("role") == "ruck":
            o["role"] = "bag"

    groups.append(("transfer", lo_s, hi_s))
    groups.append(("rigid:DEF-spine.003", tool_bag(False, tree), tool_bag(True, tree)))
    bl, hl = tool_belt(False, tree)
    bh, hh = tool_belt(True, tree)
    groups.append(("transfer", bl, bh))
    groups.append(("rigid:DEF-hips", hl, hh))

    for side, sx in SIDES:
        gl, gh = sg.glove(False, B, side, sx), sg.glove(True, B, side, sx)
        groups.append((f"glove:{side}", [o for o in gl if not o.name.startswith("knuckle")], [o for o in gh if not o.name.startswith("knuckle")]))
        groups.append((f"boot:{side}", boot(False, B, side, sx), boot(True, B, side, sx)))

    lo_k, hi_k = knee_pads(False, B), knee_pads(True, B)

    for (lo, bone), (hi, _) in zip(lo_k, hi_k):
        groups.append((f"rigid:{bone}", [lo], [hi]))

    return groups
