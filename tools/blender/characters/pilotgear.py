import math

from mathutils import Matrix, Vector

import crewmats as cm
import realgear as g
import realkit as rk
import swatgear as sg

SIDES = sg.SIDES
BODY_ROLE = "pilot_suit"
HC = Vector((0, 0.01, 1.705))
VEST_D = 0.016
HARN_D = 0.019

ROLES = {
    "pilot_suit": lambda: cm.cloth("pilot_suit", "#596d87", "#7487a0", "#5b5447", 0.3),
    "knit": lambda: cm.knit("knit", "#1c1d1f"),
    "pshell": lambda: cm.shell("pshell", "#d9d8d1", "#a6a59d", "#bebcb2"),
    "pvisor": lambda: cm.lens("pvisor", "#2a2110", "#8c7437", "#b39750", 1.63, 1.75),
    "mask": lambda: cm.plastic("mask", "#2c2f31", "#4b4f51"),
    "mpart": lambda: cm.plastic("mpart", "#3b3e40", "#5c6062"),
    "hose": lambda: cm.plastic("hose", "#2f3133", "#4d5052"),
    "nylon": lambda: cm.nylon("nylon", "#545a37", "#767c56", 0.15),
    "harness": lambda: cm.webbing("harness", "#1d1e1f", "#3b3c3e"),
    "gsuit": lambda: cm.cloth("gsuit", "#79785a", "#959474", "#5b5447", 0.35),
    "gzip": lambda: cm.webbing("gzip", "#3d3e31", "#57584a"),
    "gseam": lambda: cm.flat("gseam", "#5f5e45", 0.06, 0.1, 900.0),
    "board": lambda: cm.plastic("board", "#2a2b2b", "#4b4c4c"),
    "paper": lambda: cm.plastic("paper", "#c8c1a9", "#dcd5be"),
    "glove": lambda: cm.glove("glove", "#1d1e1f", "#3b3a37", "#46484a"),
    "metal": lambda: cm.metal("metal", "#5b5e61", "#9a9da0"),
}

TINY = ("pivot", "knob", "receiver", "mstrap", "koch", "cbuckle", "clip", "zip", "gzip", "thenar", "gtab", "lace", "bootcollar", "valve", "hoseend", "ghose", "penc", "kbstrap")
LOD2_DROP = ("vp", "legstrap", "legloop", "chest", "housing", "armpock", "harnb", "edgeroll")


def hidden(p):
    x, y, z = p
    ax = abs(x)

    if z < 0.235 or ax > 0.722:
        return True

    if 0.945 < z < 1.04 and ax < 0.2:
        return True

    if 1.085 < z < 1.235 and ax < 0.2:
        return True

    if 1.235 <= z < 1.385 and ax < 0.105:
        return True

    if 0.02 < ax < 0.2 and (0.63 < z < 0.8 or 0.29 < z < 0.45):
        return True

    return False


def shell_E():
    return g.Ellip(HC, 0.13, 0.15, 0.13, flare=0.35)


def shell_bottom(u):
    a = abs(u)

    if a <= 62:
        return 0.03

    if a <= 100:
        t = (a - 62) / 38

        return 0.03 - 0.12 * (0.5 - 0.5 * math.cos(math.pi * t))

    return -0.09 + 0.006 * (a - 100) / 80


def shell(hi):
    E = shell_E()
    n = 72 if hi else 26
    m = 22 if hi else 7
    verts, faces = [], []

    for j in range(m + 1):
        f = j / m

        for i in range(n):
            u = -180 + 360 * i / n
            tb = math.acos(max(-0.99, min(0.99, shell_bottom(u) / E.rz)))
            th = tb * (1 - f) + 0.16 * f
            verts.append(tuple(E.M(u, E.rz * math.cos(th), 0.0)))

    verts.append(tuple(HC + Vector((0, 0, E.rz + 0.0005))))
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
        nrm = p - HC
        nrm.z = 0
        nrm.normalize()
        rim.append((p - nrm * 0.01, p - nrm * 0.01 + (q - p).normalized() * 0.02))

    verts += [tuple(a) for a, b in rim] + [tuple(b) for a, b in rim]

    for i in range(n):
        i1 = (i + 1) % n
        faces.append((i1, i, base + i, base + i1))
        faces.append((base + i1, base + i, base + n + i, base + n + i1))

    ob = rk.obj("pshell" + ("_hi" if hi else ""), verts, faces)
    rk.fix_normals(ob)

    if hi:
        g.bevel(ob, 0.003, 2, 50)

    return g.role(ob, "pshell")


def edge_roll(hi):
    E = shell_E()
    n = 64 if hi else 24
    pts = [E.M(-180 + 360 * i / n, shell_bottom(-180 + 360 * i / n) + 0.003, -0.001) for i in range(n + 1)]

    return g.role(g.strap("edgeroll" + ("_hi" if hi else ""), pts, 0.012, 0.009), "rubber")


def sheet(name, S, u0, u1, vb, vt, d0, d1, n, m):
    verts, faces = [], []

    def P(i, j, d):
        u = u0 + (u1 - u0) * i / n
        v = vb(u) + (vt(u) - vb(u)) * j / m

        return tuple(S.M(u, v, d))

    for d in (d0, d1):
        for j in range(m + 1):
            for i in range(n + 1):
                verts.append(P(i, j, d))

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

    ob = rk.obj(name, verts, faces)
    rk.fix_normals(ob)

    return ob


def visor(hi):
    E = shell_E()
    sfx = "_hi" if hi else ""
    ob = sheet("pvisor" + sfx, E, -80, 80, lambda u: -0.074 + 0.04 * (u / 80) ** 2, lambda u: 0.04, 0.007, 0.011, 40 if hi else 12, 14 if hi else 4)

    if hi:
        g.bevel(ob, 0.0015, 2, 50)

    out = [g.role(ob, "pvisor")]
    hs = g.panel("housing" + sfx, E, -84, 84, 0.026, 0.08, 40 if hi else 12, 4 if hi else 2, 0.012, gap=0.002, bulge=0.004)

    if hi:
        g.bevel(hs, 0.003, 2, 30)

    out.append(g.role(hs, "pshell"))
    kn = g.frame(E, 0, 0.05, 0.016)
    out.append(g.role(g.placed_box("knob" + sfx, kn, (0.03, 0.012, 0.016), (0, -0.004, 0), 0.004, 2 if hi else 1), "mpart"))

    for side, sx in SIDES:
        a = E.M(sx * 86, 0.012, 0.004)
        b = E.M(sx * 86, 0.012, 0.022)
        out.append(g.role(g.cyl("pivot" + side + sfx, a, b, 0.017, 14 if hi else 8, 0.014), "pshell"))
        out.append(g.role(g.cyl("pivotcap" + side + sfx, b, b + (b - a).normalized() * 0.004, 0.009, 12 if hi else 6), "metal"))

    return out


def mask(hi):
    sfx = "_hi" if hi else ""
    n = 24 if hi else 10
    prof = [(1.568, 0.024, 0.02, -0.102), (1.582, 0.046, 0.04, -0.097), (1.604, 0.062, 0.052, -0.093), (1.628, 0.058, 0.047, -0.089), (1.646, 0.04, 0.032, -0.091), (1.657, 0.018, 0.016, -0.097)]
    rings = [[(x, cy + y, z) for x, y in rk.superellipse(rx, ry, n, 2.3, math.pi / 2)] for z, rx, ry, cy in prof]
    ob = rk.loft("mask" + sfx, rings)

    if hi:
        g.subsurf(ob, 1)

    out = [g.role(ob, "mask")]
    v0 = Vector((0, -0.136, 1.592))
    v1 = Vector((0, -0.15, 1.574))
    out.append(g.role(g.cyl("valve" + sfx, v0, v1, 0.021, 14 if hi else 8, 0.018), "mpart"))
    E = shell_E()

    for side, sx in SIDES:
        rc = E.M(sx * 100, -0.055, 0.004)
        out.append(g.role(g.placed_box("receiver" + side + sfx, g.frame(E, sx * 100, -0.055, 0.004), (0.026, 0.01, 0.03), (0, -0.004, 0), 0.003, 2 if hi else 1), "metal"))
        pts = [Vector((sx * 0.056, -0.088, 1.612)), Vector((sx * 0.078, -0.07, 1.62)), rc + Vector((0, -0.006, -0.004))]
        out.append(g.role(g.strap("mstrap" + side + sfx, pts, 0.016, 0.004, up=(sx, 0, 0)), "harness"))

    return out


def smooth_path(pts, rounds=2):
    pts = [Vector(p) for p in pts]

    for _ in range(rounds):
        out = [pts[0]]

        for a, b in zip(pts, pts[1:]):
            out += [a.lerp(b, 0.25), a.lerp(b, 0.75)]

        out.append(pts[-1])
        pts = out

    return pts


def resample(pts, step):
    out = [pts[0]]
    acc = 0.0

    for a, b in zip(pts, pts[1:]):
        L = (b - a).length
        t = step - acc

        while t <= L:
            out.append(a.lerp(b, t / L))
            t += step

        acc = L - (t - step)

    if (out[-1] - pts[-1]).length > step * 0.3:
        out.append(pts[-1])

    return out


def tube(name, pts, r, sides, step, ridge=0.0):
    path = resample(smooth_path(pts), step)
    rings = []

    for i, p in enumerate(path):
        d = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        x, y, z = rk.frame(d, (0, -1, 0) if abs(d.normalized().y) < 0.9 else (1, 0, 0))
        rr = r * (1 - ridge * (i % 2))
        rings.append([tuple(p + x * math.cos(2 * math.pi * k / sides) * rr + y * math.sin(2 * math.pi * k / sides) * rr) for k in range(sides)])

    return rk.loft(name, rings)


def oxy_hose(hi):
    pts = [Vector((0, -0.15, 1.574)), Vector((0.02, -0.158, 1.552)), Vector((0.06, -0.156, 1.53)), Vector((0.095, -0.142, 1.508))]
    sfx = "_hi" if hi else ""
    out = [g.role(tube("hose" + sfx, pts, 0.014, 14 if hi else 6, 0.006 if hi else 0.03, 0.14 if hi else 0.0), "hose")]
    e = pts[-1]
    d = (pts[-1] - pts[-2]).normalized()
    out.append(g.role(g.cyl("hoseend" + sfx, e - d * 0.006, e + d * 0.03, 0.019, 12 if hi else 6, 0.016), "mpart"))

    return out


def vest(hi, fit):
    F, Bk = sg.plate_surfaces(fit)
    torso = g.Wrap(fit, (0, 0.012, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    nu, nv = (12, 16) if hi else (4, 6)
    segs = 2 if hi else 1
    out = []

    for side, sx in SIDES:
        u0, u1 = (0.008, 0.16) if sx > 0 else (-0.16, -0.008)
        p = g.panel("vestf" + side, F, u0, u1, 0.0, 0.35, nu, nv, 0.012, cut=0.07, gap=0.004, bulge=0.003)
        g.bevel(p, 0.004, segs, 30)
        out.append(g.role(p, "nylon"))
        a0, a1 = (40, 140) if sx > 0 else (-140, -40)
        sp = g.panel("vests" + side, torso, a0, a1, 1.07, 1.26, 10 if hi else 5, 3 if hi else 1, 0.012, gap=0.004)
        g.bevel(sp, 0.004, segs, 30)
        out.append(g.role(sp, "nylon"))
        S = g.Wrap(fit, (sx * 0.12, 0.014, 1.30), (1, 0, 0), (0, -1, 0), (0, 0, 1))
        sh = g.panel("vestsh" + side, S, 22, 156, -0.036, 0.036, 16 if hi else 6, 2 if hi else 1, 0.01, gap=0.004)
        g.bevel(sh, 0.003, segs, 30)
        out.append(g.role(sh, "nylon"))

    bp = g.panel("vestb", Bk, -0.165, 0.165, 0.0, 0.36, 2 * nu, nv, 0.012, cut=0.05, gap=0.004, bulge=0.003)
    g.bevel(bp, 0.004, segs, 30)
    out.append(g.role(bp, "nylon"))
    out.append(g.role(g.panel("zip", F, -0.006, 0.006, 0.0, 0.33, 1, 4 if hi else 1, 0.003, gap=0.004), "harness"))

    for side, sx in SIDES:
        out += sg.pouch(hi, "vpu" + side, F, sx * 0.05, 0.258, VEST_D, 0.064, 0.085, 0.022, flap=True)
        out += sg.pouch(hi, "vpl" + side, F, sx * 0.05, 0.09, VEST_D, 0.07, 0.11, 0.036, flap=True)
        out += sg.pouch(hi, "vps" + side, torso, sx * 70, 1.15, VEST_D, 0.072, 0.13, 0.04, flap=True)

    out += sg.pouch(hi, "vpk", torso, 112, 1.14, VEST_D, 0.05, 0.15, 0.03, flap=True)

    if hi:
        for nm, S_, u0, u1, v in (("vst_hem", F, -0.155, 0.155, 0.006), ("vst_bhem", Bk, -0.16, 0.16, 0.006)):
            out.append(g.role(g.panel(nm, S_, u0, u1, v, v + 0.003, 30, 1, 0.0015, gap=VEST_D), "thread"))

    return out


def harness(hi, fit, B):
    F, Bk = sg.plate_surfaces(fit)
    sfx = "_hi" if hi else ""
    segs = 2 if hi else 1
    out = []

    for side, sx in SIDES:
        S = g.Wrap(fit, (sx * 0.115, 0.014, 1.30), (1, 0, 0), (0, -1, 0), (0, 0, 1))
        out.append(g.role(g.panel("harnarc" + side, S, 20, 160, -0.022, 0.022, 16 if hi else 6, 1, 0.005, gap=0.018), "harness"))
        out.append(g.role(g.panel("harnf" + side, F, sx * 0.115 - 0.022, sx * 0.115 + 0.022, 0.0, 0.352, 1, 6 if hi else 2, 0.005, gap=HARN_D), "harness"))
        out.append(g.role(g.panel("harnb" + side, Bk, sx * 0.11 - 0.022, sx * 0.11 + 0.022, 0.02, 0.365, 1, 6 if hi else 2, 0.005, gap=HARN_D), "harness"))
        K = g.frame(F, sx * 0.115, 0.17, HARN_D + 0.005)
        out.append(g.role(g.placed_box("koch" + side + sfx, K, (0.048, 0.012, 0.042), (0, -0.006, 0), 0.005, segs), "metal"))
        out.append(g.role(g.placed_box("kochb" + side + sfx, K, (0.036, 0.008, 0.016), (0, -0.014, -0.004), 0.003, segs), "harness"))
        hip = B[f"DEF-thigh.{side}"][0]
        W = g.Wrap(fit, (hip.x, 0.0, 0), (0, 0, 1), (0, -1, 0), (sx, 0, 0))
        out.append(g.role(g.panel("legloop" + side, W, -180, 180, 0.8, 0.832, 24 if hi else 10, 1, 0.006, closed=True, gap=0.024), "harness"))
        p0 = F.M(sx * 0.115, 0.004, HARN_D + 0.002)
        pts = [p0]

        for x, z in ((0.108, 0.98), (0.09, 0.92)):
            y = rk.surface_y(fit, sx * x, z, -1)
            pts.append(Vector((sx * x, (y if y is not None else -0.1) - 0.03, z)))

        pts.append(W.M(-28, 0.832, 0.027))
        out.append(g.role(g.strap("legstrap" + side + sfx, smooth_path(pts, 1), 0.04, 0.005, up=(0, -1, 0)), "harness"))

    out.append(g.role(g.panel("chest" + sfx, F, -0.115, 0.115, 0.3, 0.33, 8 if hi else 3, 1, 0.005, gap=HARN_D + 0.002), "harness"))
    out.append(g.role(g.placed_box("cbuckle" + sfx, g.frame(F, 0.0, 0.315, HARN_D + 0.007), (0.044, 0.01, 0.036), (0, -0.004, 0), 0.004, segs), "metal"))
    out.append(g.role(g.panel("harnback" + sfx, Bk, -0.165, 0.165, 0.07, 0.1, 10 if hi else 4, 1, 0.005, gap=HARN_D), "harness"))

    return out


def gsuit(hi, fit, B):
    torso = g.Wrap(fit, (0, 0.012, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    sfx = "_hi" if hi else ""
    segs = 2 if hi else 1
    out = []
    band = g.panel("gband", torso, -180, 180, 0.885, 1.058, 48 if hi else 18, 4 if hi else 2, 0.016, closed=True, gap=0.004, bulge=0.01)
    g.bevel(band, 0.004, segs, 30)
    out.append(g.role(band, "gsuit"))

    for side, sx in SIDES:
        hip = B[f"DEF-thigh.{side}"][0]
        W = g.Wrap(fit, (hip.x, 0.0, 0), (0, 0, 1), (0, -1, 0), (sx, 0, 0))
        th = g.panel("gthigh" + side, W, -180, 180, 0.6, 0.815, 28 if hi else 12, 8 if hi else 3, 0.016, closed=True, gap=0.004, bulge=0.006)
        g.bevel(th, 0.004, segs, 30)
        out.append(g.role(th, "gsuit"))
        cf = g.panel("gcalf" + side, W, -180, 180, 0.272, 0.465, 24 if hi else 10, 6 if hi else 2, 0.014, closed=True, gap=0.004, bulge=0.005)
        g.bevel(cf, 0.004, segs, 30)
        out.append(g.role(cf, "gsuit"))

        for nm, v0, v1 in (("gzipt", 0.6, 0.815), ("gzipc", 0.272, 0.465)):
            out.append(g.role(g.panel(nm + side, W, 82, 98, v0 + 0.004, v1 - 0.004, 2, 3 if hi else 1, 0.004, gap=0.02), "gzip"))

        if hi:
            for k, v in enumerate((0.66, 0.74, 0.34, 0.41)):
                out.append(g.role(g.panel(f"gseam{'t' if v > 0.5 else 'c'}{side}{k}", W, -180, 180, v, v + 0.004, 28, 1, 0.002, closed=True, gap=0.0195), "gseam"))

    if hi:
        for k, v in enumerate((0.96, 1.0)):
            out.append(g.role(g.panel(f"gseamb{k}", torso, -180, 180, v, v + 0.004, 48, 1, 0.002, closed=True, gap=0.0195), "gseam"))

    return out


def gsuit_hose(hi, fit):
    torso = g.Wrap(fit, (0, 0.012, 0), (0, 0, 1), (0, -1, 0), (1, 0, 0))
    sfx = "_hi" if hi else ""
    a = torso.M(62, 0.955, 0.02)
    out = [g.role(g.placed_box("ghosefit" + sfx, g.frame(torso, 62, 0.955, 0.02), (0.04, 0.02, 0.04), (0, -0.008, 0), 0.006, 2 if hi else 1), "gzip")]
    pts = [a + Vector((0, -0.012, -0.01)), a + Vector((0.025, -0.022, -0.06)), a + Vector((0.04, -0.02, -0.12))]
    out.append(g.role(tube("ghose" + sfx, pts, 0.012, 12 if hi else 6, 0.006 if hi else 0.04, 0.12 if hi else 0.0), "hose"))
    e = pts[-1]
    out.append(g.role(g.cyl("ghoseend" + sfx, e + Vector((0, 0, 0.005)), e + Vector((0, 0, -0.03)), 0.017, 12 if hi else 6), "metal"))

    return out


def kneeboard(hi, fit, B):
    side, sx = "R", -1
    hip = B[f"DEF-thigh.{side}"][0]
    W = g.Wrap(fit, (hip.x, 0.0, 0), (0, 0, 1), (0, -1, 0), (sx, 0, 0))
    sfx = "_hi" if hi else ""
    segs = 2 if hi else 1
    M = g.frame(W, 28, 0.705, 0.024)
    out = [g.role(g.placed_box("kneeboard" + sfx, M, (0.13, 0.014, 0.2), (0, -0.007, 0), 0.006, segs), "board")]
    out.append(g.role(g.placed_box("kbpaper" + sfx, M, (0.112, 0.003, 0.162), (0, -0.0152, -0.012), 0.0012, 1), "paper"))
    out.append(g.role(g.placed_box("clip" + sfx, M, (0.07, 0.012, 0.024), (0, -0.017, 0.084), 0.004, segs), "metal"))
    out.append(g.role(g.panel("kbstrap" + side, W, -180, 180, 0.73, 0.756, 24 if hi else 10, 1, 0.004, closed=True, gap=0.021), "harness"))

    return out


def arm_pocket(hi, fit):
    S = g.Wrap(fit, (0, 0.067, 1.441), (1, 0, 0), (0, -1, 0), (0, 0, 1))
    sfx = "_hi" if hi else ""
    p = g.panel("armpock" + sfx, S, 15, 75, 0.27, 0.365, 6 if hi else 3, 4 if hi else 1, 0.008, gap=0.002)
    g.bevel(p, 0.003, 2 if hi else 1, 30)
    out = [g.role(p, BODY_ROLE)]

    for k, u in enumerate((30, 45)):
        a = S.M(u, 0.355, 0.006)
        out.append(g.role(g.cyl(f"penc{k}" + sfx, a, a + Vector((0.025, 0, 0)), 0.005, 8 if hi else 5), "metal"))

    return out


def g_name(o):
    return o.name.split(".")[0]


def build(B, tree):
    groups = []
    groups.append(("rigid:DEF-head", [sg.head(False, B)], [sg.head(True, B)]))
    groups.append(("rigid:DEF-head", [shell(False), edge_roll(False), *visor(False), *mask(False)], [shell(True), edge_roll(True), *visor(True), *mask(True)]))
    groups.append(("rigid:DEF-head", oxy_hose(False), oxy_hose(True)))
    groups.append(("transfer", vest(False, tree), vest(True, tree)))
    legs = {f"{w}{side}": f"seg:DEF-hips,DEF-thigh.{side}" for side, sx in SIDES for w in ("legloop", "gthigh", "gzipt", "gseamt")}
    legs.update({f"{w}{side}": f"seg:DEF-thigh.{side},DEF-shin.{side}" for side, sx in SIDES for w in ("gcalf", "gzipc", "gseamc")})

    def split(lo, hi):
        keys = {}

        for o in lo + hi:
            k = next((v for p, v in legs.items() if g_name(o).startswith(p)), "transfer")
            keys.setdefault(k, ([], []))[o in hi].append(o)

        return [(k, a, b) for k, (a, b) in keys.items()]

    groups += split(harness(False, tree, B), harness(True, tree, B))
    groups += split(gsuit(False, tree, B), gsuit(True, tree, B))
    groups.append(("rigid:DEF-hips", gsuit_hose(False, tree), gsuit_hose(True, tree)))
    groups.append(("rigid:DEF-thigh.R", kneeboard(False, tree, B), kneeboard(True, tree, B)))
    groups.append(("transfer", arm_pocket(False, tree), arm_pocket(True, tree)))

    for side, sx in SIDES:
        gl, gh = sg.glove(False, B, side, sx), sg.glove(True, B, side, sx)
        groups.append((f"glove:{side}", [o for o in gl if not o.name.startswith("knuckle")], [o for o in gh if not o.name.startswith("knuckle")]))
        bl, bh = sg.boot(False, B, side, sx), sg.boot(True, B, side, sx)

        for o in bl + bh:
            if o.name.startswith("bootcollar"):
                g.role(o, "harness")

        groups.append((f"boot:{side}", bl, bh))

    return groups
