import math

import bpy
from mathutils import Matrix, Vector

import realgear as g
import realkit as rk

SIDES = (("L", 1), ("R", -1))


def both(fn, *a, **kw):
    return fn(False, *a, **kw), fn(True, *a, **kw)


def lowify(ob, angle=40):
    return g.finish_low(ob, angle)


def head(hi, B):
    n = 28 if hi else 14
    prof = [
        (1.566, 0.032, 0.036, -0.045),
        (1.574, 0.050, 0.064, -0.022),
        (1.600, 0.066, 0.088, -0.004),
        (1.640, 0.074, 0.099, 0.004),
        (1.685, 0.078, 0.102, 0.008),
        (1.728, 0.077, 0.099, 0.010),
        (1.760, 0.068, 0.088, 0.012),
        (1.782, 0.048, 0.064, 0.012),
        (1.792, 0.020, 0.028, 0.012),
    ]

    if not hi:
        prof = [prof[i] for i in (0, 1, 2, 3, 4, 5, 6, 7, 8)]

    rings = []

    for k, (z, rx, ry, cy) in enumerate(prof):
        ring = []

        for x, y in rk.superellipse(rx, ry, n, 2.0, math.pi / 2):
            yy = cy + y
            zz = z + (0.33 * max(0.0, yy + 0.02) if k < 3 else 0.0)
            ring.append((x, yy, zz))

        rings.append(ring)

    ob = rk.loft("head" + ("_hi" if hi else ""), rings)

    if hi:
        g.subsurf(ob, 1)

    return g.role(ob, "knit")


HELMET_C = Vector((0, 0.008, 1.705))


def helmet_bottom(u):
    a = abs(u)

    if a <= 60:
        return 0.043 - (0.043 - 0.012) * (a / 60) ** 1.6

    if a <= 100:
        return 0.012 - 0.004 * (a - 60) / 40

    return 0.008 - 0.052 * ((a - 100) / 80) ** 1.2


def helmet_shell(hi):
    E = g.Ellip(HELMET_C, 0.124, 0.142, 0.12, flare=0.22)
    n = 72 if hi else 26
    m = 22 if hi else 7
    verts, faces = [], []

    for j in range(m + 1):
        f = j / m

        for i in range(n):
            u = -180 + 360 * i / n
            zb = helmet_bottom(u)
            tb = math.acos(max(-0.99, min(0.99, zb / E.rz)))
            th = tb * (1 - f) + 0.16 * f
            v = E.rz * math.cos(th)
            verts.append(tuple(E.M(u, v, 0.0)))

    verts.append(tuple(HELMET_C + Vector((0, 0, E.rz + 0.0005))))
    pole = len(verts) - 1

    for j in range(m):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))

    for i in range(n):
        faces.append((m * n + i, m * n + (i + 1) % n, pole))

    base = len(verts)
    rim = []

    for i in range(n):
        p = Vector(verts[i])
        q = Vector(verts[n + i])
        nrm = (p - HELMET_C)
        nrm.z = 0
        nrm.normalize()
        rim.append((p - nrm * 0.012, p - nrm * 0.012 + (q - p).normalized() * 0.02))

    for a, b in rim:
        verts.append(tuple(a))

    for a, b in rim:
        verts.append(tuple(b))

    for i in range(n):
        i1 = (i + 1) % n
        faces.append((i1, i, base + i, base + i1))
        faces.append((base + i1, base + i, base + n + i, base + n + i1))

    ob = rk.obj("helmet" + ("_hi" if hi else ""), verts, faces)
    rk.fix_normals(ob)

    if hi:
        g.bevel(ob, 0.003, 2, 50)

    return g.role(ob, "helmet")


def visor(hi):
    c = HELMET_C + Vector((0, 0.0, -0.005))
    n = 48 if hi else 12
    m = 20 if hi else 5
    span = 80
    verts, faces = [], []

    def P(u, f, d):
        a = math.radians(u)
        t = (u / span) ** 2
        zb = -0.138 + 0.07 * t
        zt = 0.046 - 0.02 * t
        z = zb + (zt - zb) * f
        ry = 0.144 + 0.01 * min(1.0, max(0.0, (0.04 - z) / 0.05)) + 0.05 * max(0.0, -0.03 - z) - 0.12 * max(0.0, -0.1 - z)
        rx = 0.143 + 0.015 * max(0.0, -0.02 - z) - 0.15 * max(0.0, -0.09 - z)
        base = Vector((rx * math.sin(a), -ry * math.cos(a), z))
        nrm = Vector((math.sin(a), -math.cos(a), 0.0))

        return c + base + nrm * d

    for layer, d in ((0, 0.0), (1, 0.005)):
        for j in range(m + 1):
            for i in range(n + 1):
                u = -span + 2 * span * i / n
                verts.append(tuple(P(u, j / m, d)))

    k = (m + 1) * (n + 1)

    def idx(i, j, layer):
        return layer * k + j * (n + 1) + i

    for j in range(m):
        for i in range(n):
            faces.append((idx(i, j, 1), idx(i + 1, j, 1), idx(i + 1, j + 1, 1), idx(i, j + 1, 1)))
            faces.append((idx(i, j + 1, 0), idx(i + 1, j + 1, 0), idx(i + 1, j, 0), idx(i, j, 0)))

    for i in range(n):
        faces.append((idx(i, 0, 0), idx(i + 1, 0, 0), idx(i + 1, 0, 1), idx(i, 0, 1)))
        faces.append((idx(i, m, 1), idx(i + 1, m, 1), idx(i + 1, m, 0), idx(i, m, 0)))

    for j in range(m):
        faces.append((idx(0, j + 1, 0), idx(0, j + 1, 1), idx(0, j, 1), idx(0, j, 0)))
        faces.append((idx(n, j, 0), idx(n, j, 1), idx(n, j + 1, 1), idx(n, j + 1, 0)))

    ob = rk.obj("visor" + ("_hi" if hi else ""), verts, faces)
    rk.fix_normals(ob)
    gasket = []

    for i in range(n + 1):
        u = -span + 2 * span * i / n
        gasket.append(P(u, 0.985, 0.0055))

    gk = g.strap("visor_gasket" + ("_hi" if hi else ""), gasket, 0.01, 0.005)

    return g.role(ob, "visor"), g.role(gk, "rubber")


def helmet_bits(hi):
    E = g.Ellip(HELMET_C, 0.124, 0.142, 0.12, flare=0.22)
    out = []
    sides = 16 if hi else 10

    for side, sx in SIDES:
        hub_in = E.M(sx * 88, 0.004, -0.004)
        hub_out = E.M(sx * 88, 0.004, 0.022)
        out.append(g.role(g.cyl("hub" + side, hub_in, hub_out, 0.022, sides, 0.019), "plastic"))
        out.append(g.role(g.cyl("hubcap" + side, hub_out, hub_out + (hub_out - hub_in).normalized() * 0.004, 0.012, sides), "metal"))
        u0, u1 = (44, 72) if sx > 0 else (-72, -44)
        rail = g.panel("rail" + side, E, u0, u1, 0.022, 0.038, 12 if hi else 4, 1, 0.007, gap=0.0)

        out.append(g.role(rail, "plastic"))
        cup_c = Vector((sx * 0.112, 0.014, 1.655))
        cup = rk.ellipsoid("cup" + side, cup_c, 0.03, 0.044, 0.05, 20 if hi else 10, 12 if hi else 6)
        out.append(g.role(cup, "plastic"))
        out.append(g.role(g.cyl("cupring" + side, cup_c + Vector((-sx * 0.022, 0, 0)), cup_c + Vector((-sx * 0.004, 0, 0)), 0.047, sides), "rubber"))

    shroud = g.placed_box("shroud", g.frame(E, 0, 0.083, 0.0), (0.05, 0.012, 0.036), (0, -0.006, 0), 0.004, 2 if hi else 1)
    out.append(g.role(shroud, "plastic"))

    for side, sx in SIDES:
        pts = [E.M(sx * 70, -0.028, 0.001) + Vector((0, 0, -0.002)), Vector((sx * 0.083, -0.055, 1.635)), Vector((sx * 0.066, -0.078, 1.598)), Vector((sx * 0.04, -0.088, 1.574))]
        out.append(g.role(g.strap("chin" + side, pts, 0.016, 0.004, up=(sx, 0, 0)), "webbing"))

    return out


def plate_surfaces(fit):
    zs = [1.06 + 0.04 * i for i in range(9)]
    yf = min(rk.surface_y(fit, x, z, -1) for x in (-0.1, 0.0, 0.1) for z in zs)
    yb = max(rk.surface_y(fit, x, z, 1) for x in (-0.1, 0.0, 0.1) for z in zs)
    front = g.Bent(yf - 0.006, 1.035, 0.32, -1, 0.02)
    back = g.Bent(yb + 0.006, 1.05, 0.34, 1, 0.0)

    return front, back


def pouch(hi, name, S, u, v, d, w, h, dep, flap=True, mags=False, rot=0.0):
    M = g.frame(S, u, v, d) @ Matrix.Rotation(math.radians(rot), 4, "Y")
    segs = 3 if hi else 1
    out = []
    body = g.placed_box(name, M, (w, dep, h), (0, -dep / 2, 0), 0.01 if hi else 0.009, segs)
    out.append(g.role(body, "nylon"))

    if flap:
        fl = g.placed_box(name + "_flap", M, (w + 0.005, dep + 0.006, 0.04), (0, -(dep + 0.006) / 2 + 0.0005, h / 2 - 0.015), 0.006, segs)
        out.append(g.role(fl, "nylon"))

    if mags:
        mg = g.placed_box(name + "_mag", M, (w * 0.66, dep * 0.55, 0.06), (0, -dep * 0.5, h / 2), 0.004, segs)
        out.append(g.role(mg, "polymer"))
        bung = g.placed_box(name + "_bungee", M, (w * 0.8, 0.01, 0.008), (0, -dep - 0.002, h / 2 - 0.006), 0.003, segs)
        out.append(g.role(bung, "webbing"))
        tab = g.placed_box(name + "_tab", M, (0.018, 0.006, 0.03), (0, -dep * 0.5, h / 2 + 0.035), 0.002, segs)
        out.append(g.role(tab, "webbing"))

    if hi:
        st = g.stitches(name + "_st", M, w, h, -dep - 0.0012, 0.006)

        if st:
            out.append(g.role(st, "thread"))

        if flap:
            st2 = g.stitches(name + "_fst", M @ Matrix.Translation((0, -0.004, h / 2 - 0.015)), w, 0.04, -dep - 0.0012, 0.005, edges="lrb")

            if st2:
                out.append(g.role(st2, "thread"))

    return out


def carrier(hi, fit):
    F, Bk = plate_surfaces(fit)
    nu, nv = (16, 18) if hi else (6, 7)
    out = []
    fp = g.panel("plate_front", F, -0.148, 0.148, 0.0, 0.37, nu, nv, 0.028, cut=0.065, bulge=0.006)
    bp = g.panel("plate_back", Bk, -0.155, 0.155, 0.0, 0.38, nu, nv, 0.028, cut=0.05, bulge=0.005)

    for p in (fp, bp):
        g.bevel(p, 0.009 if hi else 0.008, 3 if hi else 1, 30)
        out.append(g.role(p, "nylon"))

    torso = g.Wrap(fit, (0, 0.012, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))

    for side, sx in SIDES:
        u0, u1 = (46, 134) if sx > 0 else (-134, -46)
        cb = g.panel("cummer" + side, torso, u0, u1, 1.06, 1.255, 12 if hi else 6, 3 if hi else 2, 0.012, gap=0.004)
        g.bevel(cb, 0.004, 2 if hi else 1, 30)
        out.append(g.role(cb, "nylon"))

    for side, sx in SIDES:
        S = g.Wrap(fit, (sx * 0.112, 0.014, 1.30), (1, 0, 0), (0, -1, 0), (0, 0, 1))
        st = g.panel("strap" + side, S, 24, 152, -0.026, 0.026, 18 if hi else 7, 2 if hi else 1, 0.014, gap=0.004)
        g.bevel(st, 0.004, 2 if hi else 1, 30)
        out.append(g.role(st, "nylon"))

    t = 0.028 + 0.004

    for i, u in enumerate((-0.083, 0.0, 0.083)):
        out += pouch(hi, f"magp{i}", F, u, 0.085, t, 0.078, 0.125, 0.05, flap=False, mags=True)

    out += pouch(hi, "admin", F, 0.0, 0.212, t, 0.225, 0.085, 0.03, flap=True)
    out += pouch(hi, "radio", F, 0.1, 0.305, t, 0.062, 0.1, 0.044, flap=False)
    out += pouch(hi, "light", F, -0.095, 0.3, t, 0.05, 0.075, 0.036, flap=True)
    radio_top = g.frame(F, 0.1, 0.305, t)
    out.append(g.role(g.placed_box("radio_body", radio_top, (0.05, 0.034, 0.05), (0, -0.022, 0.06), 0.006, 2 if hi else 1), "polymer"))
    a0 = radio_top @ Vector((0.012, -0.024, 0.085))
    out.append(g.role(g.cyl("antenna", a0, a0 + Vector((0.006, 0.022, 0.1)), 0.0055, 8 if hi else 5, 0.003), "rubber"))
    knob = radio_top @ Vector((-0.012, -0.024, 0.085))
    out.append(g.role(g.cyl("knob", knob, knob + Vector((0, 0, 0.012)), 0.007, 8 if hi else 6), "metal"))
    out += pouch(hi, "hydro", Bk, 0.0, 0.17, t, 0.22, 0.27, 0.04, flap=False)
    hm = g.frame(Bk, 0.0, 0.372, 0.034)
    out.append(g.role(g.strap("drag", [hm @ Vector((-0.05, 0, 0)), hm @ Vector((-0.04, -0.02, 0.03)), hm @ Vector((0.04, -0.02, 0.03)), hm @ Vector((0.05, 0, 0))], 0.03, 0.006, up=tuple(hm.col[1][:3])), "webbing"))

    for side, sx in SIDES:
        out += pouch(hi, "side" + side, torso, sx * 92, 1.155, 0.016, 0.075, 0.11, 0.042, flap=True)

    collar = []

    if hi:
        out.append(g.role(g.molle_rows("molle_back_l", Bk, -0.15, -0.115, 0.03, 0.36, t, 9, 0.038, 0.034), "webbing"))
        out.append(g.role(g.molle_rows("molle_back_r", Bk, 0.115, 0.15, 0.03, 0.36, t, 9, 0.038, 0.034), "webbing"))
        out.append(g.role(g.molle_rows("molle_hydro", Bk, -0.095, 0.095, 0.06, 0.28, t + 0.04, 5, 0.038, 0.034), "webbing"))

        for side, sx in SIDES:
            u0, u1 = (52, 128) if sx > 0 else (-128, -52)
            out.append(g.role(g.molle_rows("molle_cb" + side, torso, u0, u1, 1.075, 1.25, 0.016, 4, 9.0, 0.034), "webbing"))

        out.append(g.role(g.molle_rows("molle_front", F, -0.145, 0.145, 0.015, 0.16, t, 4, 0.038, 0.034), "webbing"))
        vm = g.frame(F, 0.0, 0.212, t + 0.031)
        out.append(g.role(g.placed_box("velcro_admin", vm, (0.1, 0.002, 0.05), (0, -0.001, 0.0), 0.001, 1), "velcro"))
        pm = g.frame(F, 0.0, 0.212, t + 0.0335)
        out.append(g.role(g.placed_box("patch_admin", pm, (0.085, 0.002, 0.04), (0, -0.001, 0.0), 0.004, 2), "patch"))
        bm = g.frame(Bk, 0.0, 0.33, t + 0.04)
        out.append(g.role(g.placed_box("velcro_back", bm, (0.16, 0.002, 0.06), (0, -0.001, 0.0), 0.001, 1), "velcro"))

    return out + collar


def belt(hi, fit):
    W = g.Wrap(fit, (0, 0.015, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    out = []
    b = g.panel("belt", W, -180, 180, 0.945, 0.998, 48 if hi else 20, 2 if hi else 1, 0.02, closed=True, gap=0.003)
    g.bevel(b, 0.005, 2 if hi else 1, 30)
    out.append(g.role(b, "nylon"))
    bm = g.frame(W, 0, 0.971, 0.024)
    out.append(g.role(g.placed_box("buckle", bm, (0.07, 0.012, 0.042), (0, -0.006, 0), 0.004, 2 if hi else 1), "metal"))
    out.append(g.role(g.placed_box("buckle_bar", bm, (0.03, 0.016, 0.046), (0, -0.008, 0), 0.003, 2 if hi else 1), "metal"))
    out += pouch(hi, "pmag", W, 30, 0.93, 0.024, 0.075, 0.1, 0.034, flap=False, mags=True)
    out += pouch(hi, "dump", W, 122, 0.92, 0.024, 0.11, 0.14, 0.045, flap=True)
    out += pouch(hi, "ifak", W, 180, 0.935, 0.024, 0.14, 0.1, 0.05, flap=True)

    if hi:
        out.append(g.role(g.molle_rows("molle_belt", W, -170, 170, 0.958, 0.99, 0.023, 1, 6.0, 0.034), "webbing"))

    return out


def thigh_rig(hi, fit, B, side, sx):
    hip, knee = B[f"DEF-thigh.{side}"]
    W = g.Wrap(fit, (hip.x, 0.0, 0), (0, 0, 1), (0, -1, 0), (sx, 0, 0))
    out = []
    top = 0.875 if sx < 0 else 0.84
    pl = g.panel("platform" + side, W, 70, 110, 0.69, top, 6 if hi else 3, 8 if hi else 3, 0.01, gap=0.005)
    g.bevel(pl, 0.003, 2 if hi else 1, 30)
    out.append(g.role(pl, "nylon"))

    for k, z in enumerate((0.715, 0.8)):
        lg = g.panel(f"legstrap{side}{k}", W, -180, 180, z, z + 0.028, 24 if hi else 12, 1, 0.005, closed=True, gap=0.003)
        out.append(g.role(lg, "webbing"))

    m0 = g.frame(W, 90, top - 0.005, 0.016)
    belt_pt = Vector((sx * 0.178, 0.0, 0.95))
    out.append(g.role(g.strap("hanger" + side, [belt_pt, belt_pt.lerp(m0.translation, 0.5) + Vector((sx * 0.012, 0, 0)), m0.translation], 0.035, 0.005, up=(0, 1, 0)), "webbing"))

    if sx < 0:
        M = g.frame(W, 90, 0.785, 0.016) @ Matrix.Rotation(math.radians(-8), 4, "Y")
        out.append(g.role(g.placed_box("holster", M, (0.06, 0.05, 0.175), (0, -0.025, 0), 0.012 if hi else 0.01, 3 if hi else 1), "polymer"))
        out.append(g.role(g.placed_box("holster_hood", M, (0.064, 0.056, 0.03), (0, -0.026, 0.083), 0.006, 2 if hi else 1), "polymer"))
        G = M @ Matrix.Translation((0.0, -0.026, 0.1)) @ Matrix.Rotation(math.radians(-22), 4, "Y")
        out.append(g.role(g.placed_box("grip", G, (0.033, 0.03, 0.1), (0.012, 0, 0.03), 0.008 if hi else 0.006, 3 if hi else 1), "polymer"))
        out.append(g.role(g.placed_box("slide_end", M, (0.04, 0.034, 0.03), (-0.012, -0.026, 0.107), 0.004, 2 if hi else 1), "metal"))
    else:
        out += pouch(hi, "legpouch", W, 90, 0.76, 0.016, 0.075, 0.12, 0.045, flap=True)

    return out


def pads(hi, B, grow=0.0):
    out = []

    for side, sx in SIDES:
        knee = B[f"DEF-thigh.{side}"][1]
        E = g.Ellip(knee + Vector((0, -0.006, 0)), 0.07, 0.076, 0.1)
        soft = g.panel("kneesoft" + side, E, -72, 72, -0.072, 0.075, 12 if hi else 4, 8 if hi else 3, 0.014, gap=0.004)
        g.bevel(soft, 0.004, 2 if hi else 1, 30)
        out.append((g.role(soft, "nylon"), f"DEF-shin.{side}"))
        cap = g.panel("kneecap" + side, E, -52, 52, -0.06, 0.062, 12 if hi else 4, 10 if hi else 3, 0.01, gap=0.019, bulge=0.008)
        g.bevel(cap, 0.004, 2 if hi else 1, 30)
        out.append((g.role(cap, "hardplastic"), f"DEF-shin.{side}"))
        strap = g.panel("kneestrap" + side, E, -180, 180, -0.068, -0.044, 20 if hi else 10, 1, 0.005, closed=True, gap=0.0)
        out.append((g.role(strap, "webbing"), f"DEF-shin.{side}"))

        el = B[f"DEF-forearm.{side}"][0]
        R = Matrix((Vector((0, 0, sx)), Vector((0, -1, 0)), Vector((sx, 0, 0)))).transposed()
        Ee = g.Ellip(el, 0.052 + grow, 0.056 + grow, 0.09, R)
        ep = g.panel("elbow" + side, Ee, -62, 62, -0.025, 0.07, 10 if hi else 4, 8 if hi else 3, 0.011, gap=0.004, bulge=0.005)
        g.bevel(ep, 0.003, 2 if hi else 1, 30)
        out.append((g.role(ep, "hardplastic"), f"DEF-forearm.{side}"))

        Rs = Matrix((Vector((0, -sx, 0)), Vector((0, 0, -1)), Vector((sx, 0, 0)))).transposed()
        Es = g.Ellip(Vector((sx * 0.2, 0.052, 1.43)), 0.07 + grow, 0.068 + grow, 0.12, Rs)
        sp = g.panel("shoulderpad" + side, Es, -62, 62, -0.01, 0.095, 12 if hi else 4, 8 if hi else 3, 0.011, gap=0.009, bulge=0.004)
        g.bevel(sp, 0.004, 2 if hi else 1, 30)
        out.append((g.role(sp, "nylon"), "transfer"))

    return out


def glove(hi, B, side, sx):
    out = []
    n = 16 if hi else 8
    rings = []

    for x, ry, rz, cy, cz in ((0.70, 0.046, 0.044, 0.067, 1.441), (0.74, 0.047, 0.03, 0.068, 1.441), (0.77, 0.05, 0.024, 0.07, 1.442), (0.81, 0.052, 0.021, 0.07, 1.443), (0.848, 0.05, 0.017, 0.07, 1.443), (0.868, 0.046, 0.013, 0.07, 1.443)):
        ring = [(sx * x, cy + a, cz + b) for a, b in rk.superellipse(ry, rz, n, 2.3)]
        rings.append(ring)

    palm = rk.loft("palm" + side, rings)

    if hi:
        g.subsurf(palm, 1)

    out.append(g.role(palm, "glove"))

    for f in ("index", "middle", "ring", "pinky"):
        a = B[f"DEF-f_{f}.01.{side}"][0]
        b = B[f"DEF-f_{f}.03.{side}"][1]
        d = (b - a).normalized()
        r0 = {"index": 0.0108, "middle": 0.0112, "ring": 0.0106, "pinky": 0.0095}[f]
        fo = rk.capsule("finger" + f + side, a - d * 0.012, b - d * 0.004, r0, r0 * 0.86, n=12 if hi else 6, cap_rings=4 if hi else 2, mid=6 if hi else 3, sy=0.88)
        out.append(g.role(fo, "glove"))

    a = B[f"DEF-thumb.01.{side}"][0]
    b = B[f"DEF-thumb.03.{side}"][1]
    d = (b - a).normalized()
    out.append(g.role(rk.capsule("thumb" + side, a, b - d * 0.004, 0.0135, 0.0108, n=12 if hi else 6, cap_rings=4 if hi else 2, mid=5 if hi else 3), "glove"))
    out.append(g.role(rk.ellipsoid("thenar" + side, (sx * 0.775, 0.04, 1.43), 0.03, 0.02, 0.016, 14 if hi else 8, 8 if hi else 5), "glove"))
    kn = rk.rbox("knuckle" + side, (0.028, 0.086, 0.012), (sx * 0.85, 0.07, 1.458), 0.005, 2 if hi else 1)
    out.append(g.role(kn, "hardplastic"))
    tab = rk.rbox("gtab" + side, (0.03, 0.04, 0.006), (sx * 0.712, 0.07, 1.486), 0.002, 2 if hi else 1)
    out.append(g.role(tab, "velcro"))

    return out


def boot(hi, B, side, sx):
    out = []
    x0 = sx * 0.089
    n = 20 if hi else 10
    secs = [(0.092, 0.034, 0.13), (0.072, 0.04, 0.17), (0.035, 0.043, 0.2), (-0.005, 0.045, 0.165), (-0.05, 0.047, 0.118), (-0.095, 0.048, 0.092), (-0.135, 0.045, 0.078), (-0.168, 0.039, 0.07), (-0.19, 0.027, 0.062)]
    rings = []

    for y, hw, top in secs:
        bot = 0.026 + max(0.0, -0.12 - y) * 0.12
        zc = (top + bot) / 2
        rz = (top - bot) / 2
        rings.append([(x0 + a + sx * 0.004 * (y < -0.1), y, zc + b) for a, b in rk.superellipse(hw, rz, n, 2.25, math.pi / 2)])

    foot = rk.loft("boot" + side, rings)

    if hi:
        g.subsurf(foot, 1)

    out.append(g.role(foot, "leather"))
    shaft = []

    for z, rx, ry, cy in ((0.1, 0.047, 0.06, 0.03), (0.15, 0.046, 0.054, 0.03), (0.2, 0.049, 0.055, 0.028), (0.255, 0.054, 0.058, 0.028)):
        shaft.append([(x0 + a, cy + b, z) for a, b in rk.superellipse(rx, ry, n, 2.0, math.pi / 2)])

    sh = rk.loft("shaft" + side, shaft, True, False)

    if hi:
        g.subsurf(sh, 1)

    out.append(g.role(sh, "leather"))
    collar = g.cyl("bootcollar" + side, (x0, 0.028, 0.243), (x0, 0.028, 0.266), 0.059, n, 0.057)
    out.append(g.role(collar, "nylon"))
    sole_rings = []

    for z in (0.0, 0.034):
        ring = []

        for y, hw, top in secs[::-1]:
            ring.append((x0 + hw + 0.005, y + (-0.004 if y < -0.18 else 0.0), z * 0.82 + max(0.0, -0.12 - y) * 0.12))

        for y, hw, top in secs:
            ring.append((x0 - hw - 0.005, y, z * 0.82 + max(0.0, -0.12 - y) * 0.12))

        sole_rings.append(ring)

    so = rk.loft("sole" + side, sole_rings)
    g.bevel(so, 0.004, 2 if hi else 1, 30)
    out.append(g.role(so, "sole"))

    if hi:
        for k in range(6):
            z = 0.235 - k * 0.02
            out.append(g.role(g.placed_box(f"lace{side}{k}", Matrix.Translation((x0, -0.03 - 0.0015 * k, z)) @ Matrix.Rotation(math.radians(18 * (1 if k % 2 else -1)), 4, "Y"), (0.04, 0.006, 0.005), (0, 0, 0), 0.002, 1), "lace"))

    return out


NAME = "swat_v2"
BODY = {"arm": 1.13}
FACES = 2250
ROLE = "uniform"
TINY = ("antenna", "knob", "hubcap", "chin", "bungee", "tab", "buckle_bar", "slide_end", "gtab", "drag", "shroud", "cupring", "visor_gasket", "visor_arm", "rail", "hanger", "legstrap", "kneestrap", "thenar", "knuckle", "bootcollar", "light", "radio_body")
LOD2_DROP = TINY + ("mag", "flap", "admin", "radio", "side", "pmag", "dump", "ifak", "legpouch", "holster_hood", "elbow", "kneesoft", "shoulderpad", "cup", "hub", "grip", "platform", "collar", "strap", "finger", "thumb")


def visor_flat(hi):
    c = HELMET_C
    n = 28 if hi else 10
    m = 10 if hi else 3
    verts, faces = [], []

    def P(u, f, d):
        zb = -0.084 + 0.05 * abs(u) ** 2.5
        zt = 0.036 - 0.006 * u * u
        z = zb + (zt - zb) * f
        y = -0.146 + 0.066 * u ** 2 - 0.012 * (1 - f)
        nrm = Vector((0.13 * u, -1.0, 0.0)).normalized()

        return c + Vector((0.13 * u, y, z)) + nrm * d

    for layer, d in ((0, 0.0), (1, 0.005)):
        for j in range(m + 1):
            for i in range(n + 1):
                verts.append(tuple(P(-1 + 2 * i / n, j / m, d)))

    k = (m + 1) * (n + 1)

    def idx(i, j, layer):
        return layer * k + j * (n + 1) + i

    for j in range(m):
        for i in range(n):
            faces.append((idx(i, j, 1), idx(i + 1, j, 1), idx(i + 1, j + 1, 1), idx(i, j + 1, 1)))
            faces.append((idx(i, j + 1, 0), idx(i + 1, j + 1, 0), idx(i + 1, j, 0), idx(i, j, 0)))

    for i in range(n):
        faces.append((idx(i, 0, 0), idx(i + 1, 0, 0), idx(i + 1, 0, 1), idx(i, 0, 1)))
        faces.append((idx(i, m, 1), idx(i + 1, m, 1), idx(i + 1, m, 0), idx(i, m, 0)))

    for j in range(m):
        faces.append((idx(0, j + 1, 0), idx(0, j + 1, 1), idx(0, j, 1), idx(0, j, 0)))
        faces.append((idx(n, j, 0), idx(n, j, 1), idx(n, j + 1, 1), idx(n, j + 1, 0)))

    sfx = "_hi" if hi else ""
    ob = rk.obj("visor" + sfx, verts, faces)
    rk.fix_normals(ob)

    if hi:
        g.bevel(ob, 0.0018, 2, 50)

    out = [g.role(ob, "visor")]
    top = [P(-1 + 2 * i / n, 1.0, 0.0025) + Vector((0, 0, -0.004)) for i in range(n + 1)]
    out.append(g.role(g.strap("visor_gasket" + sfx, top, 0.012, 0.007), "rubber"))

    for side, sx in SIDES:
        a = P(sx * 1.0, 0.7, 0.003)
        b = c + Vector((sx * 0.142, 0.004, 0.004))
        out.append(g.role(g.strap("visor_arm" + side + sfx, [a, a.lerp(b, 0.5) + Vector((sx * 0.006, 0, 0)), b], 0.016, 0.005, up=(sx, 0, 0)), "polymer"))

    return out


def chin_strap(hi):
    E = g.Ellip(HELMET_C, 0.124, 0.142, 0.12, flare=0.22)
    pts = []

    for sx in (1, -1):
        side = [E.M(sx * 70, -0.028, 0.001) + Vector((0, 0, -0.002)), Vector((sx * 0.08, -0.04, 1.63)), Vector((sx * 0.07, -0.058, 1.598)), Vector((sx * 0.046, -0.07, 1.58))]
        pts += side if sx > 0 else side[::-1]

    pts = pts[:4] + [Vector((0, -0.082, 1.572))] + pts[4:]

    return g.role(g.strap("chin" + ("_hi" if hi else ""), pts, 0.016, 0.004, up=(0, -1, 0.3)), "nylon")


REST_CURL = (0.2, 0.36, 0.28)


def keep_rest(ob):
    a = ob.data.attributes.new("rest_co", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", [c for v in ob.data.vertices for c in v.co])


def bend(ob, joints, d, angles):
    d = Vector(d).normalized()
    axis = Vector((0, 0, 1)).cross(d).normalized()
    s0 = [(Vector(j) - Vector(joints[0])).dot(d) for j in joints]

    for v in ob.data.vertices:
        s = (v.co - Vector(joints[0])).dot(d)
        p = v.co.copy()

        for k in (2, 1, 0):
            f = max(0.0, min(1.0, (s - s0[k] + 0.004) / 0.008))

            if f > 0:
                p = Vector(joints[k]) + Matrix.Rotation(angles[k] * f, 3, axis) @ (p - Vector(joints[k]))

        v.co = p


def finger_chain(B, f, side):
    return [B[f"DEF-f_{f}.0{k}.{side}"][0] for k in (1, 2, 3)]


def glove_relaxed(hi, B, side, sx):
    out = []

    for o in glove(hi, B, side, sx):
        if o.name.startswith(("finger", "thumb", "thenar")):
            bpy.data.objects.remove(o)
        else:
            out.append(o)

    ang = [math.radians(x * 100) for x in REST_CURL]
    sfx = "_hi" if hi else ""

    for f in ("index", "middle", "ring", "pinky"):
        a = B[f"DEF-f_{f}.01.{side}"][0]
        b = B[f"DEF-f_{f}.03.{side}"][1]
        d = (b - a).normalized()
        r0 = {"index": 0.0124, "middle": 0.0128, "ring": 0.0122, "pinky": 0.011}[f]
        fo = rk.capsule("finger" + f + side + sfx, a - d * 0.014, b - d * 0.008, r0, r0 * 0.88, n=12 if hi else 8, cap_rings=4 if hi else 2, mid=9 if hi else 4, sy=0.92)
        keep_rest(fo)
        bend(fo, finger_chain(B, f, side), d, ang)
        out.append(g.role(fo, "glove"))

    a = B[f"DEF-thumb.01.{side}"][0]
    b = B[f"DEF-thumb.03.{side}"][1]
    d = (b - a).normalized()
    t0 = a + d * 0.012
    th = rk.capsule("thumb" + side + sfx, t0, t0 + d * 0.072, 0.0155, 0.0128, n=12 if hi else 8, cap_rings=4 if hi else 2, mid=5 if hi else 3)
    keep_rest(th)
    out.append(g.role(th, "glove"))
    out.append(g.role(rk.ellipsoid("thenar" + side + sfx, (sx * 0.78, 0.042, 1.428), 0.034, 0.024, 0.018, 14 if hi else 8, 8 if hi else 5), "glove"))

    return out


def open_inner(ob, reach=0.055):
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    dead = [f for f in bm.faces if abs(f.calc_center_median().x) < reach]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def mitt_lod2(B, side, sx):
    a = B[f"DEF-f_index.01.{side}"][0]
    b = B[f"DEF-f_pinky.01.{side}"][0]
    m = B[f"DEF-f_middle.03.{side}"][1]
    d = Vector((sx, 0, 0))
    rings = []

    for k in range(7):
        x = sx * (0.835 + (abs(m.x) - 0.835 - 0.006) * k / 6)
        rings.append([(x, (a.y + b.y) / 2 + u, 1.44 + w) for u, w in rk.superellipse(abs(b.y - a.y) / 2 + 0.013, 0.0135, 8, 3.0)])

    ob = rk.loft("lod2_mitt" + side, rings)
    keep_rest(ob)
    bend(ob, finger_chain(B, "middle", side), d, [math.radians(x * 100) for x in REST_CURL])

    return g.role(ob, "glove")


def hidden(p):
    x, y, z = p
    ax = abs(x)

    if z < 0.235 or ax > 0.722:
        return True

    if 0.957 < z < 0.99 and ax < 0.25:
        return True

    if 1.085 < z < 1.235 and ax < 0.2:
        return True

    return 1.235 <= z < 1.385 and ax < 0.105


def roles():
    import realmats as rm

    return {
        "uniform": lambda: rm.uniform("uniform", "#3a465c", "#58647a", "#6a6355"),
        "nylon": lambda: rm.nylon("nylon", "#1e2024", "#3b3e43"),
        "webbing": lambda: rm.webbing("webbing", "#45484d", "#5f6267"),
        "patch": lambda: rm.patch("patch", "#7b7f85"),
        "polymer": lambda: rm.polymer("polymer", "#26282c"),
        "hardplastic": lambda: rm.hardplastic("hardplastic", "#4b4f56"),
        "helmet": lambda: rm.helmet("helmet", "#1c1e22"),
        "knit": lambda: rm.knit("knit", "#1b1c1f"),
        "plastic": lambda: rm.nylon("plastic", "#45484e", "#676a70"),
        "glove": lambda: rm.glove("glove", "#1c1d20", "#4d4b48"),
    }


def groups(B, tree):
    out = []
    out.append(("rigid:DEF-head", [head(False, B)], [head(True, B)]))
    bits = [[o for o in helmet_bits(hi) if not o.name.startswith("chin")] + [chin_strap(hi)] for hi in (False, True)]
    out.append(("rigid:DEF-head", [helmet_shell(False), *visor_flat(False), *bits[0]], [helmet_shell(True), *visor_flat(True), *bits[1]]))
    out.append(("transfer", carrier(False, tree), carrier(True, tree)))
    out.append(("transfer", belt(False, tree), belt(True, tree)))

    for side, sx in SIDES:
        lo, hi = thigh_rig(False, tree, B, side, sx), thigh_rig(True, tree, B, side, sx)

        for o in lo + hi:
            if o.name.startswith("legstrap"):
                open_inner(o)

        out.append((f"rigid:DEF-thigh.{side}", [o for o in lo if not o.name.startswith("hanger")], [o for o in hi if not o.name.startswith("hanger")]))
        out.append(("transfer", [o for o in lo if o.name.startswith("hanger")], [o for o in hi if o.name.startswith("hanger")]))
        out.append((f"glove:{side}", glove_relaxed(False, B, side, sx) + [mitt_lod2(B, side, sx)], glove_relaxed(True, B, side, sx)))
        out.append((f"boot:{side}", boot(False, B, side, sx), boot(True, B, side, sx)))

    grow = (BODY["arm"] - 1) * 0.06

    for (lo, bone), (hi, _) in zip(pads(False, B, grow), pads(True, B, grow)):
        out.append((bone if bone == "transfer" else f"rigid:{bone}", [lo], [hi]))

    return out
