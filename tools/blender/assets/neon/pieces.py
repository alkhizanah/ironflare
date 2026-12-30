import math

import numpy as np

import signs
from meshkit import METRES, cutrect, inset, octagon, prism, tone, unit, wall

MATS = {"": ("concrete", "ink"), "_plum": ("plaster", "deep"), "_brown": ("plates", "ox"), "_green": ("plaster", "bottle")}
PIECES = {}


def piece(key, /, far=False, group="small", note="", **kw):
    def wrap(f):
        PIECES[key] = dict(make=lambda m: f(m, **kw), far=far, group=group, note=note)

        return f

    return wrap


def mats(key, /, **opts):
    def wrap(f):
        for s, mat in MATS.items():
            piece(key + s, mat=mat, **({"far": True} | opts))(f)

        return f

    return wrap


W, H, D = 4.0, 3.2, 0.2
GLOW = {"ink": "teal", "deep": "pink", "ox": "warm", "bottle": "green"}
F = D + 0.05


def shell(m, mat, holes=(), inner=True, band=True, plinth=True, solids=None):
    name, col = mat

    if m.q == 0:
        holes = [h for h in holes if h[1] == 0 and h[2] > 1.2 and h[2] < 3.0]
        inner, plinth = not holes, False

    us = (-1.0, 0.0, 1.0) if m.q >= 3 else ()
    vs = (0.32, 0.75, 2.2, 2.92) if m.q >= 3 else (0.7,) if m.q == 2 and not holes else ()
    wall(m, -2, 0, W, H, name, col, holes, z=D, us=us, vs=vs)

    if inner:
        wall(m, -2, 0, W, H, "plaster", "grey", holes if m.q >= 3 else [h for h in holes if h[1] == 0 and 1.2 < h[2] < 3.0], z=-D, us=us, vs=(0.4, 2.8) if m.q >= 3 else (), back=True)

    if band:
        m.box(-2, 2.92, D, 2, H, D + 0.10, name, col, 0.02, "blrt" if m.q < 3 else "blr", edge=1.35)

        if m.q >= 3:
            m.bolts([(x, 3.06, D + 0.10) for x in (-1.75, -0.25, 0.25, 1.75)], col=col)

    if plinth:
        w = sorted(holes)
        spans, x = [], -2.0

        for a, b, c, d in w:
            if b < 0.3:
                spans.append((x, a))
                x = a + c

        spans.append((x, 2.0))

        for a, b in spans:
            if b - a > 0.05:
                m.box(a, 0, D, b, 0.32, D + 0.07, "concrete", "dark", 0.018, "bd" + ("l" if a <= -2 else "") + ("r" if b >= 2 else ""), edge=1.5)

    for s in solids or [(-2, 0, -D, 2, H, D)]:
        m.solid(*s)


def windowhole(m, x, y, w, h, pics, col="dark", depth=0.26, sill=True, cut=0.0, hood=False):
    if m.q == 0:
        n = len(pics)

        for i, p in enumerate(pics):
            m.pic([(x + w * i / n, y, F), (x + w * (i + 1) / n, y, F), (x + w * (i + 1) / n, y + h, F), (x + w * i / n, y + h, F)], p)

        return

    back = D - depth
    n = len(pics)

    for i, p in enumerate(pics):
        a, b = x + w * i / n, x + w * (i + 1) / n
        m.pic([(a, y, back), (b, y, back), (b, y + h, back), (a, y + h, back)], p)

        if i and m.q >= 2:
            m.box(a - 0.035, y, back, a + 0.035, y + h, back + 0.09, "paint", col, 0.012, "btd")

    m.frame(x, y, w, h, 0.09, D, D + 0.10, back, cut, "paint", col)

    if m.q >= 3:
        r = cutrect(x + 0.02, y + 0.02, w - 0.04, h - 0.04, cut)
        m.box(x, y + h * 0.36, back, x + w, y + h * 0.36 + 0.045, back + 0.05, "paint", col, 0, "blr")
        m.bolts([(x - 0.065, y + 0.12, D + 0.11), (x - 0.065, y + h - 0.32, D + 0.11), (x + w + 0.065, y + 0.32, D + 0.11), (x + w + 0.065, y + h - 0.12, D + 0.11)], 0.018)

    if sill:
        m.box(x - 0.16, y - 0.22, D, x + w + 0.16, y - 0.09, D + 0.22, "concrete", "steel", 0.018, "b", edge=1.3)

    if hood:
        m.poly([(x - 0.13, y + h + 0.13, D + 0.36), (x + w + 0.2, y + h + 0.13, D + 0.36), (x + w + 0.2, y + h + 0.30, D), (x - 0.13, y + h + 0.30, D)], "plates", col)
        m.poly([(x - 0.13, y + h + 0.12, D), (x + w + 0.2, y + h + 0.12, D), (x + w + 0.2, y + h + 0.12, D + 0.36), (x - 0.13, y + h + 0.12, D + 0.36)], "paint", "dark")
        m.poly([(x + w + 0.2, y + h + 0.12, D), (x + w + 0.2, y + h + 0.30, D), (x + w + 0.2, y + h + 0.13, D + 0.36)], "paint", col)
        m.poly([(x - 0.13, y + h + 0.12, D), (x - 0.13, y + h + 0.13, D + 0.36), (x - 0.13, y + h + 0.30, D)], "paint", col)


def backglass(m, x, y, w, h, pics):
    if m.q < 3:
        return

    n = len(pics)

    for i, p in enumerate(pics):
        a, b = x + w * i / n, x + w * (i + 1) / n
        m.pic([(b, y, -0.07), (a, y, -0.07), (a, y + h, -0.07), (b, y + h, -0.07)], p, 0.8)

    ring = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]

    for p, q in zip(ring, ring[1:] + ring[:1]):
        m.poly([(*p, -D), (*p, -0.07), (*q, -0.07), (*q, -D)], "paint", "dark")


@mats("wall_4x3", group="wall", note="plain wall with panel field")
def plain(m, mat):
    shell(m, mat)
    name, col = mat

    if m.q >= 2:
        cut = 0.26

        for x, w in ((-1.84, 1.76), (0.08, 1.76)):
            ring = cutrect(x, 0.50, w, 2.22, cut)
            m.slab(ring, D, D + 0.055, name, col, b=0.018)

    if m.q >= 3:
        m.bolts([(x, y, D + 0.055) for x in (-1.70, -0.22, 0.22, 1.70) for y in (0.86, 2.36)], col=col)


@mats("wall_pipes_4x3", group="wall", note="wall with vertical pipes, vent and a junction box")
def piped(m, mat):
    shell(m, mat)
    name, col = mat

    if m.q == 0:
        m.poly([(-1.66, 0, D + 0.18), (-1.18, 0, D + 0.18), (-1.18, H, D + 0.18), (-1.66, H, D + 0.18)], "pipe", "rust")
        m.poly([(1.02, 1.15, D + 0.12), (1.56, 1.15, D + 0.12), (1.56, 1.95, D + 0.12), (1.02, 1.95, D + 0.12)], "paint", "ochre")
        m.poly([(-0.42, 1.43, F), (0.42, 1.43, F), (0.42, 2.27, F), (-0.42, 2.27, F)], "vents", "steel")

        return

    n = 10 if m.q >= 3 else 6

    for x, r, c in ((-1.55, 0.095, "rust"), (-1.27, 0.07, "grey")):
        m.tube([(x, 0.0, D + 0.17), (x, H, D + 0.17)], r, n, "pipe", c)

    for y in (0.62, 1.7, 2.62):
        m.box(-1.76, y, D, -1.08, y + 0.10, D + 0.20, "paint", "dark", 0.012, "b")

    m.slab(cutrect(-0.55, 1.30, 1.10, 1.10, 0.18), D, D + 0.07, "paint", "steel", b=0.015)
    m.poly([(-0.42, 1.43, D + 0.075), (0.42, 1.43, D + 0.075), (0.42, 2.27, D + 0.075), (-0.42, 2.27, D + 0.075)], "vents", "grey", off=(-0.08, -0.93 + 0.5))
    m.box(1.02, 1.15, D, 1.56, 1.95, D + 0.20, "paint", "ochre", 0.02, "b")
    m.tube([(1.29, 1.95, D + 0.10), (1.29, 2.92, D + 0.10)], 0.035, 6, "pipe", "dark")

    if m.q >= 3:
        m.box(1.08, 1.22, D + 0.20, 1.50, 1.88, D + 0.22, "paint", "ochre", 0.01, "b")
        m.box(1.44, 1.48, D + 0.22, 1.475, 1.64, D + 0.25, "paint", "dark")


WINDOWS = {
    "wall_window_4x3": ((-1.55, 1.05, 0.80, 1.20, ("win4",)), (-0.50, 1.05, 0.80, 1.20, ("win1",)), (1.05, 1.70, 0.55, 0.55, ("win5",))),
    "wall_window2_4x3": ((-1.50, 0.85, 0.55, 1.65, ("win13",)), (0.30, 1.00, 0.75, 1.20, ("win5",)), (1.12, 1.00, 0.55, 1.20, ("win0",))),
    "wall_window3_4x3": ((-1.10, 1.45, 2.40, 0.70, ("win7", "win1", "win6")),),
    "wall_window4_4x3": ((-1.62, 0.95, 0.60, 1.50, ("win9",)), (0.62, 1.40, 0.95, 0.80, ("win12",))),
}


def beacon(m, x, y, colour, z=D):
    if m.q >= 2:
        m.box(x - 0.13, y - 0.15, z, x + 0.13, y + 0.21, z + 0.10, "paint", "dark", 0.015, "b")

    if m.q:
        m.strip((x - 0.08, y + 0.05, z + 0.105), (x + 0.08, y + 0.05, z + 0.105), 0.18, colour)


def panels(m, mat, holes):
    if m.q < 2:
        return

    busy = sorted((x - 0.22, x + w + 0.22) for x, _, w, _, *_ in holes)
    x = -1.88

    for a, b in busy + [(1.88, 1.88)]:
        if a - x > 0.34:
            m.slab(cutrect(x, 0.46, a - x, 2.30, min(0.2, (a - x) * 0.3)), D, D + 0.05, mat[0], tone(mat[1], 1.12), b=0.016)

        x = max(x, b)


def windowed(m, mat, sets):
    holes = [(x, y, w, h) for x, y, w, h, _ in sets]
    shell(m, mat, holes)

    for x, y, w, h, p in sets:
        windowhole(m, x, y, w, h, p)
        backglass(m, x, y, w, h, p)

    panels(m, mat, holes)
    beacon(m, 1.70, 0.95, "red" if mat[1] in ("ink", "bottle") else "teal")


for base, sets in WINDOWS.items():
    mats(base, group="wall", note="small deep windows in a dark wall: " + ", ".join(s[4][0] for s in sets), sets=sets)(windowed)


@mats("wall_band_4x3", group="wall", note="one long low window strip under a hood")
def banded(m, mat):
    hole = [(-1.70, 1.35, 3.10, 0.78)]
    shell(m, mat, hole)
    windowhole(m, *hole[0], ("win5", "win0", "win4", "win3"), hood=True, cut=0.0)
    backglass(m, *hole[0], ("win5", "win0", "win4", "win3"))

    if m.q >= 2:
        m.slab(cutrect(-1.84, 0.46, 3.68, 0.44, 0.12), D, D + 0.05, mat[0], tone(mat[1], 1.12), b=0.014)

    beacon(m, 1.74, 1.55, "teal")


@mats("wall_teal_4x3", group="wall", note="narrow tall windows, one cyan")
def tealed(m, mat):
    sets = ((-1.60, 0.72, 0.46, 1.90, "win4"), (-0.80, 0.72, 0.46, 1.90, "win9"), (0.95, 0.72, 0.46, 1.90, "win1"))
    shell(m, mat, [s[:4] for s in sets])

    for x, y, w, h, p in sets:
        windowhole(m, x, y, w, h, (p,), sill=False)
        backglass(m, x, y, w, h, (p,))

    panels(m, mat, sets)


@mats("wall_door_4x3", group="wall", note="opening 1.6 x 2.5 centred, walk through", a=0.8, top=2.5)
@mats("wall_gate_4x3", group="wall", note="opening 2.6 x 2.6 centred, walk through", a=1.3, top=2.6)
def doorway(m, mat, a, top):
    shell(m, mat, [(-a, 0, 2 * a, top)], solids=[(-2, 0, -D, -a, H, D), (a, 0, -D, 2, H, D), (-a, top, -D, a, H, D)])
    t = 0.22 if a < 1 else 0.26

    if m.q == 0:
        m.strip((-a, top + 0.12, F), (a, top + 0.12, F), 0.16, GLOW[mat[1]])

        return

    for z0, z1, s in ((D, D + 0.14, 1), (-D - 0.05, -D, -1)):
        if s < 0 and m.q < 2:
            continue

        m.box(-a - t, 0, z0, -a, top + 0.22, z1, "paint", "steel", 0.025, "d")
        m.box(a, 0, z0, a + t, top + 0.22, z1, "paint", "steel", 0.025, "d")
        m.box(-a, top, z0, a, top + 0.22, z1, "paint", "steel", 0.025, "lr")

    m.box(-a, 0, -D, a, 0.03, D, "deck", "grey", skip="lrd")

    for x, n in ((-a, 1), (a, -1)):
        m.poly([(x, 0, D * n), (x, 0, -D * n), (x, top, -D * n), (x, top, D * n)], "paint", "dark")

    m.poly([(-a, top, -D), (a, top, -D), (a, top, D), (-a, top, D)], "paint", "dark")
    e = a * 0.78
    m.box(-e, top + 0.02, D + 0.14, e, top + 0.20, D + 0.19, "paint", "dark", 0.0, "b")
    m.strip((-e + 0.04, top + 0.11, D + 0.19), (e - 0.04, top + 0.11, D + 0.19), 0.13, GLOW[mat[1]], lift=0.004)

    for s in (-1, 1):
        x = s * (a + t / 2)
        m.strip((x, 0.62, D + 0.14), (x, top - 0.05, D + 0.14), 0.09, GLOW[mat[1]], lift=0.006)

    m.light((0, top, 0.35), GLOW[mat[1]], 2 * e, 0.1)

    if a > 1 and m.q >= 2:
        for x in (-a - t - 0.02, a - 0.02):
            m.box(x, 0, D + 0.14, x + t + 0.04, 0.55, D + 0.19, "hazard", 1.0, 0.012, "bd", size=1.6)

    if a < 1 and m.q >= 2:
        m.box(1.20, 1.15, D, 1.42, 1.45, D + 0.07, "paint", "dark", 0.012, "b")
        m.strip((1.24, 1.37, D + 0.07), (1.38, 1.37, D + 0.07), 0.05, "teal", lift=0.003)

    if m.q >= 3:
        m.bolts([(x, y, D + 0.14) for x in (-a - t / 2, a + t / 2) for y in (0.9, 1.7, 2.45)])


@mats("wall_shop_4x3", group="wall", note="glass shop front, goods and warm light inside", kind="shop")
def shopfront(m, mat, kind):
    hole = [(-1.75, 0.55, 3.5, 2.0)]
    shell(m, mat, hole, inner=True)
    x, y, w, h = hole[0]
    back = -0.12 if m.q else F
    m.pic([(x, y, back), (x + w, y, back), (x + w, y + h, back), (x, y + h, back)], kind)
    m.light((0, 1.6, 0.4), "warm", 3.4, 1.9, 1.0)

    if m.q == 0:
        return

    m.frame(x, y, w, h, 0.14, D, D + 0.12, back, 0.26, "paint", "steel")
    m.poly([(x + w, y, -D - 0.002), (x, y, -D - 0.002), (x, y + h, -D - 0.002), (x + w, y + h, -D - 0.002)], "wood", "grey")
    m.box(-1.95, 0.26, D, 1.95, 0.42, D + 0.30, "wood", "rust", 0.02, "b", spin=True, edge=1.2)

    for k in (-0.58, 0.58):
        m.box(k - 0.03, y, D - 0.10, k + 0.03, y + h, D + 0.05, "paint", "steel", 0.012, "btd")

    m.box(-1.95, 2.70, D, 1.95, 2.92, D + 0.42, "paint", "night", 0.03, "b")
    m.box(-1.95, 2.86, D + 0.40, 1.95, 2.94, D + 0.45, "paint", "steel", 0.01, "b")

    if m.q >= 2:
        for k in (-1.2, 1.2):
            m.box(k - 0.42, 2.655, D + 0.20, k + 0.42, 2.70, D + 0.32, "plates", "steel", 0.008, "t")
            m.strip((k - 0.38, 2.655, D + 0.26), (k + 0.38, 2.655, D + 0.26), 0.05, "warm", (0, -1, 0), lift=0.004)

    if m.q >= 3:
        for k in (-1.6, 0, 1.6):
            m.bar((k, 2.72, D + 0.36), (k, 2.45, D + 0.02), 0.03, 0.03, "paint", "dark")


mats("wall_diner_4x3", group="wall", note="glass front with a warm room behind", kind="parlour")(shopfront)


@mats("wall_shutter_4x3", group="wall", note="closed roller shutter 3.2 wide")
def shuttered(m, mat):
    hole = [(-1.6, 0, 3.2, 2.45)]
    shell(m, mat, hole, solids=[(-2, 0, -D, 2, H, D)])
    z = D - 0.17 if m.q else F
    m.grid((-1.6, 0, z), (1, 0, 0), (0, 1, 0), 3.2, 2.45, "shutter", "teal", vs=(0.25, 1.2) if m.q >= 2 else ())
    m.poly([(1.6, 0, -D - 0.002), (-1.6, 0, -D - 0.002), (-1.6, 2.45, -D - 0.002), (1.6, 2.45, -D - 0.002)], "shutter", "grey")

    if m.q == 0:
        return

    for x, n in ((-1.6, 1), (1.6, -1)):
        m.poly([(x, 0, D if n > 0 else z), (x, 0, z if n > 0 else D), (x, 2.45, z if n > 0 else D), (x, 2.45, D if n > 0 else z)], "paint", "dark")

    m.box(-1.80, 0, D, -1.6, 2.50, D + 0.10, "paint", "steel", 0.022, "bd")
    m.box(1.6, 0, D, 1.80, 2.50, D + 0.10, "paint", "steel", 0.022, "bd")
    m.box(-1.80, 2.38, D, 1.80, 2.80, D + 0.34, "paint", "steel", 0.04, "b")
    m.box(-1.6, 0.0, z, 1.6, 0.14, z + 0.07, "hazard", 1.0, 0.012, "bd", size=1.6)

    if m.q >= 2:
        m.box(-0.18, 0.42, z, 0.18, 0.50, z + 0.06, "paint", "dark", 0.01, "b")
        m.box(1.86, 1.10, D, 1.98, 1.40, D + 0.09, "paint", "red", 0.012, "b")

    if m.q >= 3:
        m.bolts([(x, 2.59, D + 0.34) for x in (-1.6, -0.8, 0, 0.8, 1.6)])


@mats("wall_vent_4x3", group="wall", note="blank wall with two big grilles")
def vented(m, mat):
    shell(m, mat)

    if m.q == 0:
        for x in (-1.75, 0.15):
            m.poly([(x, 0.8, F), (x + 1.6, 0.8, F), (x + 1.6, 2.4, F), (x, 2.4, F)], "vents", "steel", size=2.8)

        return

    for x in (-1.75, 0.15):
        m.poly([(x + 0.1, 0.9, D + 0.02), (x + 1.5, 0.9, D + 0.02), (x + 1.5, 2.3, D + 0.02), (x + 0.1, 2.3, D + 0.02)], "vents", "steel", size=2.8, off=(-(x + 0.1), -0.9))
        m.frame(x + 0.1, 0.9, 1.4, 1.4, 0.12, D, D + 0.12, D + 0.02, 0.18, "paint", "steel")


@mats("balcony_4x3", group="wall", note="window wall with a walkable balcony 1.2 deep, floor at the bottom")
def balcony(m, mat):
    holes = [(-1.55, 0.0, 1.1, 2.35), (0.1, 0.85, 1.5, 1.45)]
    shell(m, mat, holes, plinth=False)
    windowhole(m, 0.1, 0.85, 1.5, 1.45, ("win6",))
    m.pic([(-1.55, 0, 0.0 if m.q else F), (-0.45, 0, 0.0 if m.q else F), (-0.45, 2.35, 0.0 if m.q else F), (-1.55, 2.35, 0.0 if m.q else F)], "door1")

    if m.q:
        m.frame(-1.55, 0, 1.1, 2.35, 0.12, D, D + 0.09, 0.0, 0.0, "paint", "steel")

    e = D + 1.2
    m.box(-2, -0.22, D, 2, 0.0, e, mat[0], mat[1], 0.03, "b", faces={"t": "deck"})
    m.box(-2, 0.0, e - 0.10, 2, 0.78, e, "plates", mat[1], 0.02, "d")
    m.solid(-2, -0.22, D, 2, 0, e)
    m.solid(-2, 0, e - 0.1, 2, 1.05, e)

    if m.q:
        for x in (-2, 1.92):
            m.box(x, 0, D, x + 0.08, 0.78, e - 0.1, "plates", "steel", 0.015, "dfb")
            m.box(x, 0.98, D, x + 0.08, 1.06, e, "paint", "dark", 0.015, "b")

        m.box(-2, 0.98, e - 0.10, 2, 1.06, e, "paint", "dark", 0.015, "lr")

        for x in (-1.95, -0.65, 0.65, 1.87):
            m.box(x, 0.78, e - 0.08, x + 0.07, 0.98, e - 0.02, "paint", "dark", 0, "td")

        m.box(-1.6, -0.42, D, -1.35, -0.22, e - 0.25, mat[0], mat[1], 0.02, "bt")
        m.box(1.35, -0.42, D, 1.6, -0.22, e - 0.25, mat[0], mat[1], 0.02, "bt")

    m.solid(-2, 0, D, -1.92, 1.05, e)
    m.solid(1.92, 0, D, 2, 1.05, e)


def post(m, lit=None):
    c = 0.13
    ring = octagon(0.6, 0.6, c)
    prism(m, ring, 0, H, "concrete", "dark", False, vs=(0.4, 2.9) if m.q >= 3 else ())
    m.solid(-0.3, 0, -0.3, 0.3, H, 0.3)

    if lit:
        for k in range(4):
            t = math.radians(45 + 90 * k)

            with m.at((0.3 - c / 2) * math.sqrt(2) * math.sin(t), 0, (0.3 - c / 2) * math.sqrt(2) * math.cos(t), yaw=45 + 90 * k):
                m.strip((0, 0.42, 0.012), (0, 2.84, 0.012), 0.12, lit)

        m.light((0, 1.6, 0), lit, 0.6, 2.2, 0.5)

    if m.q == 0:
        return

    prism(m, octagon(0.70, 0.70, 0.15), 0, 0.34, "paint", "steel", True)
    prism(m, octagon(0.70, 0.70, 0.15), 2.92, H, "paint", "steel", False, True)

    if m.q >= 3:
        for y in (0.34, 2.90):
            prism(m, octagon(0.66, 0.66, 0.14), y, y + 0.03, "paint", "grey", True, True)

    if m.q >= 2:
        for k in range(4):
            with m.at(yaw=90 * k):
                m.slab(cutrect(-0.13, 0.55, 0.26, 2.15, 0.08), 0.30, 0.335, "paint", "steel", b=0.012)


piece("corner_post_3", far=True, group="wall", note="cut corners")(post)
piece("corner_post_lit_3", far=True, group="wall", note="with a teal light seam on every cut corner", lit="teal")(post)


@mats("roof_edge_4", group="wall", note="parapet with coping, 1.1 high")
def parapet(m, mat):
    name, col = mat
    m.box(-2, 0, -0.11, 2, 0.94, 0.11, name, col, 0, "lrdt", cuts=(0.2, 0.7) if m.q >= 3 else ())
    m.box(-2, 0.94, -0.15, 2, 1.1, 0.15, "concrete", "steel", 0.028, "lr")
    m.solid(-2, 0, -0.15, 2, 1.1, 0.15)
    m.strip((-2, 1.02, 0.15), (2, 1.02, 0.15), 0.11, GLOW[mat[1]], lift=0.006)

    if m.q == 0:
        return

    m.box(-2, 0, 0.11, 2, 0.16, 0.15, "concrete", "dark", 0.012, "blrd")

    for x in (-1.5, -0.5, 0.5, 1.5):
        if m.q >= 2:
            m.slab(cutrect(x - 0.42, 0.26, 0.84, 0.58, 0.14), 0.11, 0.15, name, col, b=0.012)

    if m.q >= 3:
        m.box(-2, 0, -0.15, 2, 0.12, -0.11, "felt", 1.0, 0, "flrd")


piece("quay_4", far=True, group="canal", note="canal wall, water side +Z, light strip 1.62 high, top is walkable")(lambda m: quay(m, 4.0))
piece("quay_2", group="canal", note="half length")(lambda m: quay(m, 2.0))


def quay(m, w):
    a = w / 2
    m.grid((-a, 0, 0.2), (1, 0, 0), (0, 1, 0), w, 1.42, "quay", "slate", vs=(0.35, 0.8, 1.2) if m.q >= 3 else (0.6,) if m.q else (), us=[1, 2, 3] if m.q >= 3 else ())
    m.grid((a, 0, -0.2), (-1, 0, 0), (0, 1, 0), w, 1.78, "quay", "dark")
    m.box(-a, 1.42, 0.10, a, 1.56, 0.2, "paint", "dark", 0, "lrbt")
    m.solid(-a, 0, -0.2, a, 2.0, 0.2)
    m.box(-a, 1.78, -0.2, a, 2.0, 0.28, "concrete", "grey", 0.035, "lr", faces={"t": "concrete"})
    m.poly([(-a, 1.56, 0.2), (a, 1.56, 0.2), (a, 1.56, 0.13), (-a, 1.56, 0.13)], "paint", "dark")
    m.poly([(-a, 1.56, 0.13), (a, 1.56, 0.13), (a, 1.78, 0.13), (-a, 1.78, 0.13)], "paint", "dark")
    m.strip((-a, 1.67, 0.132), (a, 1.67, 0.132), 0.15, "teal", lift=0.006)
    m.light((0, 1.67, 0.3), "teal", w, 0.15, 1.0)

    if m.q == 0:
        return

    for x in [-a + 0.5 + k for k in range(int(w))]:
        if m.q >= 2:
            m.box(x - 0.05, 1.56, 0.12, x + 0.05, 1.78, 0.23, "paint", "steel", 0.012, "btd")

    if w > 3:
        m.box(-a + 0.02, 0.0, 0.2, -a + 0.34, 1.42, 0.36, "concrete", "dark", 0.03, "bd")

        if m.q >= 2:
            pipe(m, 0.9, 0.85)


def pipe(m, x, y):
    n = 12 if m.q >= 3 else 7

    with m.at(x, y, 0.2, basis=np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float).T @ np.eye(3)):
        m.lathe([(0.0, 0.03), (0.13, 0.03)], n, "paint", 0.14)
        m.lathe([(0.13, 0.03), (0.13, 0.12), (0.18, 0.12), (0.18, 0.0)], n, "pipe", "rust")


@piece("quay_corner_out", group="canal", note="0.4 x 0.4 end cap for a corner that sticks into the water")
def quaycorner(m):
    m.box(-0.2, 0, -0.2, 0.2, 1.78, 0.2, "quay", "slate", 0, "td")
    m.box(-0.26, 0, -0.26, 0.26, 1.5, 0.26, "concrete", "dark", 0.03, "d")
    m.box(-0.28, 1.78, -0.28, 0.28, 2.0, 0.28, "concrete", "grey", 0.035, "d")
    m.solid(-0.28, 0, -0.28, 0.28, 2.0, 0.28)

    for k in range(4):
        with m.at(yaw=90 * k):
            m.strip((-0.17, 1.64, 0.2), (0.17, 1.64, 0.2), 0.14, "teal", lift=0.006)


@piece("quay_steps_4", group="canal", note="steps out of the water: 4 wide, 2 high, 3.2 deep, top edge at -Z, water at +Z")
def quaysteps(m):
    n = 10

    for i in range(n):
        y, z = 2.0 - i * 0.2, -1.6 + i * 0.32
        m.box(-1.8, y - 0.2, z, 1.8, y, z + 0.34, "concrete", "grey", 0.018, "bdlr", edge=1.4)
        m.solid(-1.8, 0, z, 1.8, y, z + 0.32)

        if m.q >= 2 and i % 3 == 0:
            m.strip((-1.6, y - 0.055, z + 0.34), (1.6, y - 0.055, z + 0.34), 0.035, "teal", lift=0.004)

    for x in (-2, 1.8):
        ring = [(1.6, 0), (1.6, 0.35), (-1.1, 2.12), (-1.6, 2.12), (-1.6, 0)]

        with m.at(x, 0, 0, basis=np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float)):
            m.slab([(-a, b) for a, b in ring][::-1], 0, 0.2, "quay", "slate", True, True, b=0.02)

        m.solid(x, 0, -1.6, x + 0.2, 2.12, 0)


@piece("quay_ramp_4", group="canal", note="ramp out of the water: 4 wide, 2 high, 6 long, top at -Z")
def quayramp(m):
    d = unit([0, 2.0, -6.0])

    for k in range(3 if m.q >= 2 else 1):
        n = 3 if m.q >= 2 else 1
        a, b = np.array([0, 2.0 * k / n, 3 - 6 * k / n]), np.array([0, 2.0 * (k + 1) / n, 3 - 6 * (k + 1) / n])
        m.grid(a + [-1.8, 0, 0], (1, 0, 0), (b - a) / np.linalg.norm(b - a), 3.6, np.linalg.norm(b - a), "deck", "grey")

    for x in (-2, 1.8):
        with m.at(x, 0, 0, basis=np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float)):
            m.slab([(-3, 0), (3, 0), (3, 2.16), (-3, 0.18)], 0, 0.2, "quay", "slate", True, True, b=0.02)

    m.solid(-1.8, 0, -3, 1.8, 2, 3, "ramp")


@piece("rail_4", far=True, group="canal", note="railing 1.05 high with a thin light under the top rail")
def railing(m):
    rail(m, 4.0)


def rail(m, w, lit="teal"):
    a = w / 2
    m.box(-a, 0.95, -0.055, a, 1.05, 0.055, "paint", "steel", 0.022, "lr")
    m.solid(-a, 0, -0.06, a, 1.05, 0.06)

    if m.q == 0:
        m.box(-a, 0.0, -0.01, a, 0.9, 0.01, "vents", "dark", 0, "lrtd")

        return

    m.box(-a, 0.10, -0.03, a, 0.16, 0.03, "paint", "dark", 0.0, "lr")
    m.strip((-a + 0.12, 0.915, 0.034), (a - 0.12, 0.915, 0.034), 0.04, lit)
    m.box(-a, 0.89, -0.03, a, 0.95, 0.03, "paint", "dark", 0, "lrt")

    for x in [-a + 0.06 + k * (w - 0.12) / max(1, round(w / 2)) for k in range(round(w / 2) + 1)]:
        m.box(x - 0.06, 0, -0.06, x + 0.06, 0.95, 0.06, "paint", "steel", 0.018, "dt")
        m.box(x - 0.10, 0, -0.10, x + 0.10, 0.05, 0.10, "paint", "dark", 0.01, "d")

    step = 0.20 if m.q >= 3 else 0.33
    n = int((w - 0.2) / step)

    for k in range(1, n + 1):
        x = -a + 0.1 + k * (w - 0.2) / (n + 1)
        m.box(x - 0.014, 0.16, -0.014, x + 0.014, 0.89, 0.014, "paint", "dark", 0, "td" if m.q >= 3 else "tdlr")


piece("rail_2", group="canal", note="half length railing")(lambda m: rail(m, 2.0))


@piece("stairs_3", far=True, group="route", note="3 wide, rises 3.2 over 6.4: bottom step at +Z, top at -Z, 16 steps of 0.2 x 0.4")
def stairs(m):
    n = 16

    if m.q == 0:
        m.poly([(-1.5, 0, 3.2), (1.5, 0, 3.2), (1.5, 3.2, -3.2), (-1.5, 3.2, -3.2)], "concrete", "slate")

        for s in (1, -1):
            m.strip((1.5 * s, 0.27, 2.75), (1.5 * s, 2.99, -2.95), 0.14, "teal", (s, 0, 0), lift=0.009)
    else:
        for i in range(n):
            y, z = (i + 1) * 0.2, 3.2 - i * 0.4
            m.box(-1.32, y - 0.2, z - 0.4, 1.32, y, z, "concrete", "grey", 0, "bdlr")

            if m.q >= 3:
                m.box(-1.32, y - 0.035, z - 0.03, 1.32, y + 0.004, z + (0.025 if i else 0.0), "paint", "ochre" if i in (0, n - 1) else "dark", 0, "blr" if i else "blrf")

    for x in (-1.5, 1.32):
        with m.at(x, 0, 0, basis=np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float)):
            ring = [(-3.2, 0), (-2.4, 0), (3.2, 2.72), (3.2, 3.42), (2.9, 3.42), (-3.2, 0.38)]
            m.slab(ring, 0, 0.18, "concrete", "slate", True, True, b=0.02)

    if m.q:
        for s in (1, -1):
            x = 1.5 * s
            m.strip((x, 0.27, 2.75), (x, 2.99, -2.95), 0.10, "teal", (s, 0, 0), lift=0.01)

            if m.q >= 3:
                for u in (-1.2, 0.35, 1.9):
                    low, high = 0.4857 * (u + 2.4) + 0.05, 0.38 + 0.498 * (u + 3.2) - 0.05
                    m.box(min(x, x + 0.008 * s), low, -u - 0.02, max(x, x + 0.008 * s), high, -u + 0.02, "paint", "dark", 0)

    if m.q >= 1:
        for x in (-1.41, 1.41):
            m.tube([(x, 0.3, 3.05), (x, 1.15, 3.05), (x, 4.15, -2.95), (x, 4.15, -3.15)], 0.035, 8 if m.q >= 3 else 5, "pipe", "grey")

            for k in (1, 2, 3):
                z = 3.05 - 6.0 * k / 3
                m.box(x - 0.025, 0.3 + 3.0 * k / 3 - 0.05, z - 0.025, x + 0.025, 1.15 + 3.0 * k / 3, z + 0.025, "paint", "dark", 0, "td")

        for s, x in ((1, -1.318), (-1, 1.318)):
            for i in range(0, n, 4 if m.q >= 3 else 8):
                y, z = (i + 1) * 0.2 + 0.10, 3.2 - i * 0.4 - 0.2
                m.strip((x, y, z + 0.12 * s), (x, y, z - 0.12 * s), 0.05, "warm", (s, 0, 0), lift=0.006)

    m.solid(-1.5, 0, -3.2, 1.5, 3.2, 3.2, "ramp")


@piece("landing_3", group="route", note="stair landing 3 x 3, top at 0.3")
def landing(m):
    m.box(-1.5, 0, -1.5, 1.5, 0.3, 1.5, "plates", "slate", 0.03, faces={"t": "deck"})
    m.solid(-1.5, 0, -1.5, 1.5, 0.3, 1.5)


@piece("bridge_deck_4", far=True, group="route", note="4 long on X, 5 wide on Z, 0.4 thick, glow lines on both edges")
def bridge(m):
    m.grid((-2, 0.4, 2.2), (1, 0, 0), (0, 0, -1), 4, 4.4, "deck", "grey", us=(2,), vs=(0.4, 2.2, 4.0) if m.q >= 2 else ())
    m.grid((-2, 0, -2.4), (1, 0, 0), (0, 0, 1), 4, 4.8, "plates", "dark")
    m.solid(-2, 0, -2.5, 2, 0.4, 2.5)

    for s in (1, -1):
        with m.at(yaw=0 if s > 0 else 180):
            m.box(-2, 0.0, 2.2, 2, 0.52, 2.5, "concrete", "slate", 0.03, "lrd")
            m.strip((-2, 0.24, 2.5), (2, 0.24, 2.5), 0.10, "teal", lift=0.004)

            if m.q >= 2:
                m.box(-2, 0.36, 2.5, 2, 0.44, 2.53, "paint", "dark", 0.0, "lrb")

    if m.q >= 1:
        for x in (-1.0, 1.0):
            m.box(x - 0.14, -0.22, -2.1, x + 0.14, 0, 2.1, "plates", "steel", 0.02, "t")

    m.light((0, 0.24, 2.6), "teal", 4, 0.1, 0.6)
    m.light((0, 0.24, -2.6), "teal", 4, 0.1, 0.6)


@piece("bridge_cover_4", far=True, group="route", note="roof and side ribs for a covered bridge: 4 long, 5 wide, 3.1 high, stands on the deck, sides open above 1.0")
def cover(m):
    prof = [(2.5, 0), (2.5, 2.35), (1.75, 3.1), (-1.75, 3.1), (-2.5, 2.35), (-2.5, 0)]
    b = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float).T

    for x in ((-2.0, 1.72) if m.q >= 1 else ()):
        inner = [(2.2, 0), (2.2, 2.22), (1.62, 2.80), (-1.62, 2.80), (-2.2, 2.22), (-2.2, 0)]

        for i in range(5):
            (z0, y0), (z1, y1) = prof[i], prof[i + 1]
            (a0, c0), (a1, c1) = inner[i], inner[i + 1]
            m.poly([(x + 0.28, y0, z0), (x + 0.28, y1, z1), (x + 0.28, c1, a1), (x + 0.28, c0, a0)][::-1], "plates", "wine")
            m.poly([(x, y0, z0), (x, y1, z1), (x, c1, a1), (x, c0, a0)], "plates", "wine")
            m.poly([(x, c0, a0), (x + 0.28, c0, a0), (x + 0.28, c1, a1), (x, c1, a1)][::-1], "plates", "wine")
            m.poly([(x, y0, z0), (x + 0.28, y0, z0), (x + 0.28, y1, z1), (x, y1, z1)], "plates", "wine")

    for i in range(1, 4):
        (z0, y0), (z1, y1) = prof[i], prof[i + 1]
        o = np.array([0, 0.05, 0])
        m.poly([np.array((-2, y0, z0)) + o, np.array((2, y0, z0)) + o, np.array((2, y1, z1)) + o, np.array((-2, y1, z1)) + o], "shutter", "slate", spin=True)
        m.poly([(-2, y1 - 0.06, z1), (2, y1 - 0.06, z1), (2, y0 - 0.06, z0), (-2, y0 - 0.06, z0)], "plates", "dark")

    for s in (1, -1):
        with m.at(yaw=0 if s > 0 else 180):
            m.box(-2, 2.25, 2.44, 2, 2.48, 2.62, "paint", "steel", 0.02, "lr")
            m.box(-2, 0, 2.30, 2, 1.0, 2.46, "plates", "wine", 0.02, "lrd")

            if m.q >= 1:
                m.strip((-1.7, 2.23, 2.5), (1.7, 2.23, 2.5), 0.10, "warm", (0, -1, 0), lift=0.022)

    if m.q == 0:
        for x in (-2.0, 1.72):
            for z in (-2.5, 2.2):
                m.box(x, 1.0, z, x + 0.28, 2.4, z + 0.3, "plates", "wine", 0, "td")

    m.solid(-2, 0, 2.3, 2, 1.0, 2.5)
    m.solid(-2, 0, -2.5, 2, 1.0, -2.3)
    m.solid(-2, 3.0, -2.5, 2, 3.15, 2.5)
    m.light((0, 2.2, 2.4), "warm", 3.4, 0.1, 0.7)
    m.light((0, 2.2, -2.4), "warm", 3.4, 0.1, 0.7)


@piece("pillar_5", far=True, group="route", note="1.2 x 1.2 x 4.8 with a wider head")
def pillar(m):
    prism(m, octagon(1.0, 1.0, 0.22), 0, 4.2, "concrete", "slate", False, vs=(0.5, 1.2, 3.6) if m.q >= 3 else ())
    prism(m, octagon(1.2, 1.2, 0.26), 4.4, 4.8, "concrete", "slate", True, True)
    m.solid(-0.6, 0, -0.6, 0.6, 4.8, 0.6)

    if m.q == 0:
        return

    a, b = octagon(1.0, 1.0, 0.22), octagon(1.2, 1.2, 0.26)

    for i in range(8):
        j = (i + 1) % 8
        m.poly([(a[i][0], 4.2, a[i][1]), (a[j][0], 4.2, a[j][1]), (b[j][0], 4.4, b[j][1]), (b[i][0], 4.4, b[i][1])], "concrete", "slate")

    prism(m, octagon(1.2, 1.2, 0.26), 0, 0.42, "concrete", "dark", True)
    prism(m, octagon(1.05, 1.05, 0.23), 1.30, 1.62, "hazard", 1.0, True, True, "paint", "dark")

    if m.q >= 2:
        for k in range(4):
            with m.at(yaw=90 * k):
                m.slab(cutrect(-0.22, 1.9, 0.44, 2.0, 0.12), 0.5, 0.54, "concrete", "slate", b=0.014)


@piece("road_deck_8", far=True, group="route", note="elevated road, 8 long on X, 7 wide on Z, 0.8 thick, 0.35 kerb on top of that")
def road(m):
    m.grid((-4, 0.8, 3.1), (1, 0, 0), (0, 0, -1), 8, 6.2, "asphalt", 1.0, us=(2, 4, 6) if m.q >= 2 else (), vs=(0.5, 3.1, 5.7) if m.q >= 2 else (), size=2.5)
    m.solid(-4, 0, -3.5, 4, 0.8, 3.5)

    for s in (1, -1):
        with m.at(yaw=0 if s > 0 else 180):
            m.box(-4, 0.30, 3.1, 4, 1.15, 3.5, "concrete", "slate", 0.04, "lrd")
            m.poly([(-4, 0, 2.6), (4, 0, 2.6), (4, 0.30, 3.5), (-4, 0.30, 3.5)], "concrete", "slate")
            m.strip((-4, 1.02, 3.5), (4, 1.02, 3.5), 0.14, "warm", lift=0.004)
            m.solid(-4, 0.8, 3.1, 4, 1.15, 3.5)

            if m.q >= 1:
                m.box(-4, 0.80, 3.0, 4, 0.84, 3.1, "hazard", 1.0, 0, "lrdb", size=1.6)

            if m.q >= 2:
                for x in (-3, -1, 1, 3):
                    m.poly([(x - 0.02, 0.32, 3.4995), (x + 0.02, 0.32, 3.4995), (x + 0.02, 0.92, 3.4995), (x - 0.02, 0.92, 3.4995)], "paint", 0.12)

                m.tube([(-4, 0.085, 3.24), (4, 0.085, 3.24)], 0.07, 7 if m.q >= 3 else 4, "pipe", "rust")

    m.grid((-4, 0, -2.6), (1, 0, 0), (0, 0, 1), 8, 5.2, "plates", "dark")

    if m.q >= 1:
        for x in (-2.6, 0, 2.6):
            m.box(x - 0.2, -0.30, -2.5, x + 0.2, 0, 2.5, "plates", "steel", 0.03, "t")

        m.tube([(-4, -0.16, 1.5), (4, -0.16, 1.5)], 0.11, 8 if m.q >= 3 else 5, "pipe", "rust")
        m.tube([(-4, -0.14, 1.15), (4, -0.14, 1.15)], 0.07, 6, "pipe", "grey")

        for x in (-1.3, 1.3):
            m.box(x - 0.6, -0.08, -0.14, x + 0.6, 0, 0.14, "paint", "dark", 0.012, "t")
            m.strip((x - 0.5, -0.08, 0), (x + 0.5, -0.08, 0), 0.14, "white", (0, -1, 0), lift=0.004)

    m.light((0, -0.2, 0), "white", 3.4, 0.2, 0.7)


@piece("road_ramp_8", far=True, group="route", note="ramp for the road: 8 long on X, 7 wide, rises 2.8 towards +X, solid sides")
def ramp(m):
    rise, n = 2.8, 4 if m.q >= 2 else 1

    for k in range(n):
        a, b = np.array([-4 + 8 * k / n, rise * k / n, 3.1]), np.array([-4 + 8 * (k + 1) / n, rise * (k + 1) / n, 3.1])
        m.grid(a, (b - a) / np.linalg.norm(b - a), (0, 0, -1), np.linalg.norm(b - a), 6.2, "asphalt", 1.0, off=(8 * k / n, 0), size=2.5)

    for s in (1, -1):
        z0, z1 = (3.1, 3.5) if s > 0 else (-3.5, -3.1)
        ring = [(-4, 0), (4, 0), (4, rise + 0.35), (-4, 0.35)]
        m.slab(ring, z0, z1, "concrete", "slate", True, True, b=0.03)
        w = unit([8, rise, 0]) * 0.1

        with m.at(yaw=0 if s > 0 else 180):
            g = (1 if s > 0 else -1)
            a, b = np.array([-4 * 1.0, 0.18, 3.5]), np.array([4.0, rise + 0.18, 3.5])
            a, b = (a, b) if s > 0 else (np.array([-4.0, rise + 0.18, 3.5]), np.array([4.0, 0.18, 3.5]))
            m.strip(a, b, 0.08, "warm", lift=0.004)

    m.poly([(4, 0, 3.1), (4, 0, -3.1), (4, rise, -3.1), (4, rise, 3.1)], "concrete", "slate")
    m.solid(-4, 0, -3.5, 4, rise, 3.5, "ramp")


@piece("floor_4", group="wall", note="floor or roof slab 4 x 4, 0.2 thick, tiled top, panelled underside")
def floorslab(m):
    m.box(-2, 0, -2, 2, 0.2, 2, "concrete", "slate", 0, faces={"t": "felt", "d": "concrete"})
    m.solid(-2, 0, -2, 2, 0.2, 2)


@piece("floor_in_4", group="wall", note="same slab with a tiled inside floor")
def innerfloor(m):
    m.box(-2, 0, -2, 2, 0.2, 2, "concrete", "slate", 0, faces={"t": "tiles", "d": "plates"})
    m.solid(-2, 0, -2, 2, 0.2, 2)


@piece("crate_a", far=True, group="cover", note="1.2 cube, metal, cover")
def cratea(m):
    s = 0.6
    m.box(-s + 0.05, 0.05, -s + 0.05, s - 0.05, 1.15, s - 0.05, "plates", (0.40, 0.74, 0.76), 0, "", size=1.1)
    m.solid(-s, 0, -s, s, 1.2, s)

    for k in range(4):
        with m.at(yaw=90 * k):
            m.box(s - 0.16, 0, s - 0.16, s, 1.2, s, "paint", "steel", 0.025)

            if m.q >= 1:
                m.box(-s + 0.16, 0, s - 0.09, s - 0.16, 0.13, s, "paint", "steel", 0.02, "blr")
                m.box(-s + 0.16, 1.07, s - 0.09, s - 0.16, 1.2, s, "paint", "steel", 0.02, "blr")

            if m.q >= 2 and k in (0, 2):
                m.slab(cutrect(-0.24, 0.44, 0.48, 0.32, 0.07), s - 0.05, s - 0.015, "paint", "ochre", b=0.012)
                m.strip((-0.12, 0.60, s - 0.015), (0.12, 0.60, s - 0.015), 0.05, "teal", lift=0.003)

    if m.q >= 1:
        m.box(-s + 0.16, 1.07, -s + 0.16, s - 0.16, 1.17, s - 0.16, "deck", "grey", 0, "d")


@piece("crate_b", far=True, group="cover", note="1.6 x 1.0 x 1.0, wood with straps, cover")
def crateb(m):
    m.box(-0.79, 0.12, -0.46, 0.79, 0.98, 0.46, "wood", "white", 0.02, "", spin=True)
    m.solid(-0.8, 0, -0.5, 0.8, 1.0, 0.5)

    for x in (-0.5, 0.5):
        m.box(x - 0.07, 0.10, -0.5, x + 0.07, 1.0, 0.5, "paint", "dark", 0.015, "d")

    for x in (-0.68, 0, 0.68):
        m.box(x - 0.09, 0, -0.46, x + 0.09, 0.12, 0.46, "wood", "grey", 0.01, "t")

    if m.q >= 2:
        for z in (0.46, -0.46):
            for x in (-0.80, 0.70):
                m.box(x, 0.12, min(z, z * 1.05), x + 0.10, 0.98, max(z, z * 1.05), "wood", "grey", 0.01, "td")


@piece("container", far=True, group="cover", note="6 long, 2.5 wide, 2.6 high, doors on +X", skin=(0.92, 0.42, 0.26), rim="wine")
@piece("container_teal", far=True, group="cover", note="same size, teal", skin=(0.36, 0.68, 0.68), rim="steel")
@piece("container_slate", far=True, group="cover", note="same size, blue grey", skin=(0.50, 0.60, 0.82), rim="ochre")
def container(m, skin, rim):
    m.solid(-3, 0, -1.25, 3, 2.6, 1.25)
    m.poly([(-2.9, 2.54, 1.17), (2.9, 2.54, 1.17), (2.9, 2.54, -1.17), (-2.9, 2.54, -1.17)], "shutter", skin, size=1.5)
    m.poly([(-2.9, 0.12, -1.2), (2.9, 0.12, -1.2), (2.9, 0.12, 1.2), (-2.9, 0.12, 1.2)], "plates", "dark")
    dented = {1: 0.05, 6: 0.07, 7: 0.04, 11: 0.06}

    def ribs(half, seed):
        if m.q < 3:
            m.grid((-half, 0.16, 1.17 if half > 2 else 0.05), (1, 0, 0), (0, 1, 0), 2 * half, 2.30, "shutter", skin, size=1.5, spin=True, vs=(0.5,) if m.q else ())

            return

        n = round(half * 2 / 0.414)
        p, z = 2 * half / n, 1.20 if half > 2 else 0.08

        for i in range(n):
            x = -half + i * p
            back = z - 0.075
            dent = dented.get(i + seed, 0.0)
            mark = [(x, back), (x + p * 0.30, back), (x + p * 0.46, z - dent), (x + p * 0.84, z - dent * 0.6), (x + p, back)]

            for (a, u), (b, v) in zip(mark, mark[1:]):
                m.poly([(a, 0.16, u), (b, 0.16, v), (b, 2.46, v), (a, 2.46, u)], "plates", tone(skin, 1.0 if u > back or v > back else 0.78), size=2.2)

    for s, yaw in enumerate((0, 180)):
        with m.at(yaw=yaw):
            ribs(2.86, s * 5)

    with m.at(-2.92, 0, 0, yaw=-90):
        ribs(1.10, 3)

    for z in (-1.25, 1.09):
        m.box(-2.82, 0, z, 2.82, 0.18, z + 0.16, "paint", rim, 0.025, "dlr")
        m.box(-2.82, 2.42, z, 2.82, 2.58, z + 0.16, "paint", rim, 0.025, "lr")

        for x in ((-2.985, 2.805) if m.q >= 2 else (-3.0, 2.82)):
            m.box(x, 0.2 if m.q >= 2 else 0, z, x + 0.18, 2.4 if m.q >= 2 else 2.58, z + 0.16, "paint", rim, 0.03, "d")

    for x in (-2.985, 2.825):
        m.box(x, 0, -1.09, x + 0.16, 0.18, 1.09, "paint", rim, 0.02, "dfb")
        m.box(x, 2.42, -1.09, x + 0.16, 2.58, 1.09, "paint", rim, 0.02, "fb")

    if m.q >= 2:
        for x in (-3.0, 2.78):
            for y in (0.0, 2.38):
                for z in (-1.25, 1.03):
                    m.box(x, y, z, x + 0.22, y + 0.22, z + 0.22, "paint", "steel", 0.025, "d" if y == 0 else "")

                    if m.q >= 3:
                        s = 1 if z > 0 else -1

                        with m.at(x + 0.11, y + 0.11, z + (0.22 if s > 0 else 0), yaw=0 if s > 0 else 180):
                            m.poly([(-0.06, -0.035, 0.001), (0.06, -0.035, 0.001), (0.06, 0.035, 0.001), (-0.06, 0.035, 0.001)], "paint", 0.08)

    with m.at(2.84, 0, 0, yaw=90):
        m.poly([(-1.09, 0.18, 0), (1.09, 0.18, 0), (1.09, 2.42, 0), (-1.09, 2.42, 0)], "plates", skin, size=2.2)

        if m.q >= 1:
            m.box(-0.02, 0.18, 0, 0.02, 2.42, 0.03, "paint", "dark", 0, "btd")

            for x in (-0.78, -0.30, 0.30, 0.78):
                m.tube([(x, 0.10, 0.075), (x, 2.5, 0.075)], 0.026, 8 if m.q >= 3 else 4, "pipe", "grey")

                if m.q >= 2:
                    m.box(x - 0.03, 1.02, 0.06, x + 0.27, 1.08, 0.12, "paint", "ochre", 0.008, "b")

                if m.q >= 3:
                    for y in (0.28, 0.80, 1.80, 2.32):
                        m.box(x - 0.055, y - 0.035, 0, x + 0.055, y + 0.035, 0.115, "paint", "steel", 0.008, "b")

        if m.q >= 3:
            for x in (-1.0, 1.0):
                for y in (0.4, 1.0, 1.6, 2.2):
                    m.box(x - 0.06, y - 0.05, 0, x + 0.06, y + 0.05, 0.06, "paint", "dark", 0.008, "b")

            for x0, x1 in ((-1.05, -0.06), (0.06, 1.05)):
                for y in (0.62, 1.32, 1.98):
                    m.box(x0 + 0.08, y - 0.05, 0, x1 - 0.08, y + 0.05, 0.035, "plates", tone(skin, 1.15), 0.01, "b")

    if m.q >= 2:
        for s in (0, 180):
            with m.at(yaw=s):
                for x in (-0.95, 0.55):
                    m.poly([(x, 0.03, 1.252 - 0.002), (x + 0.4, 0.03, 1.25), (x + 0.4, 0.15, 1.25), (x, 0.15, 1.25)], "paint", 0.10)


@piece("pipe_run_4", group="small", note="three wall pipes 4 long on X, on brackets, back at z=0, 0.9 high")
def piperun(m):
    n = 10 if m.q >= 3 else 6

    for y, r, c in ((0.18, 0.13, "rust"), (0.50, 0.09, "teal"), (0.74, 0.06, "grey")):
        m.tube([(-2, y, 0.22), (2, y, 0.22)], r, n, "pipe", c)

        if m.q >= 2:
            for x in (-0.9, 1.1):
                m.tube([(x - 0.05, y, 0.22), (x + 0.05, y, 0.22)], r * 1.28, n, "paint", "dark", True)

    for x in (-1.4, 0.1, 1.5):
        m.box(x - 0.05, 0, 0, x + 0.05, 0.9, 0.09, "paint", "dark", 0.012, "b")
        m.box(x - 0.05, 0.0, 0.09, x + 0.05, 0.05, 0.38, "paint", "dark", 0.01, "b")


@piece("bench", far=True, group="small", note="1.8 x 0.6 x 0.45 seat, low cover")
def bench(m):
    for z in (-0.2, 0.0, 0.2):
        m.box(-0.9, 0.38, z - 0.085, 0.9, 0.45, z + 0.085, "wood", "cream", 0.014, spin=True, edge=1.15)

    for x in (-0.62, 0.62):
        m.box(x - 0.09, 0, -0.24, x + 0.09, 0.38, 0.24, "concrete", "slate", 0.03, "d")

    m.box(-0.53, 0.30, -0.05, 0.53, 0.38, 0.05, "paint", "dark", 0, "lrt")
    m.strip((-0.5, 0.30, 0), (0.5, 0.30, 0), 0.07, "warm", (0, -1, 0), lift=0.003)
    m.light((0, 0.28, 0), "warm", 1.0, 0.1, 0.4)
    m.solid(-0.9, 0, -0.3, 0.9, 0.45, 0.3)


def leafy(m, cx, cz, y, n, size, seed, col=1.0):
    rng = np.random.default_rng(seed)
    seg = 3 if m.q >= 3 else 2

    for k in range(n):
        a = k * 2.399 + rng.uniform(-0.3, 0.3)
        lean = rng.uniform(0.35, 1.05)
        ln, w = size * rng.uniform(0.75, 1.15), size * rng.uniform(0.13, 0.19)
        d = np.array([math.cos(a), 0, math.sin(a)])
        s = np.array([-d[2], 0, d[0]])
        base = np.array([cx, y, cz]) + d * rng.uniform(0, 0.06)
        pts = []

        for i in range(seg + 1):
            t = i / seg
            ang = lean * t * 1.5
            pts.append(base + d * ln * t * math.sin(0.25 + ang * 0.7) + np.array([0, 1, 0]) * ln * t * math.cos(ang * 0.75))

        wide = [w * (math.sin(math.pi * min(0.94, 0.10 + 0.84 * i / seg)) ** 0.8) for i in range(seg + 1)]
        tone = rng.uniform(0.75, 1.0)
        c = tuple(min(1.0, k * tone * col) for k in (1.5, 1.6, 1.3))

        for i in range(seg):
            p, q, u, v = pts[i], pts[i + 1], wide[i], wide[i + 1]
            quad = [p - s * u, p + s * u, q + s * v, q - s * v]
            uv = [(0.3 + (k % 5) * 0.11 + e, 0.2 + (k % 7) * 0.1 + t * 0.12) for e, t in ((-0.03, i), (0.03, i), (0.03, i + 1), (-0.03, i + 1))]
            up = np.array([0, 1.0, 0]) + d * 0.3
            m.push(quad, uv, 17, c, [up] * 4)
            m.push(quad[::-1], uv[::-1], 17, tuple(k * 0.72 for k in c), [up] * 4)


@piece("planter", far=True, group="cover", note="2.0 x 0.8 x 0.7 box, plants to 1.4")
def planter(m):
    m.box(-1, 0, -0.4, 1, 0.70, 0.4, "concrete", "slate", 0.035, "td")
    m.box(-0.9, 0.55, -0.3, 0.9, 0.62, 0.3, "gravel", 1.0, 0, "dfblr")
    m.solid(-1, 0, -0.4, 1, 0.7, 0.4)

    for a, b, c, d in ((-1, -0.4, 1, -0.3), (-1, 0.3, 1, 0.4), (-1, -0.3, -0.9, 0.3), (0.9, -0.3, 1, 0.3)):
        m.box(a, 0.55, b, c, 0.701, d, "concrete", "slate", 0, "d")

    if m.q == 0:
        m.box(-0.95, 0.6, -0.34, 0.95, 1.15, 0.34, "leaves", 0.7, 0, "d")
        m.strip((-0.94, 0.10, 0.4), (0.94, 0.10, 0.4), 0.08, "teal", lift=0.01)

    if m.q >= 1:
        for s in (0, 180):
            with m.at(yaw=s):
                m.strip((-0.94, 0.10, 0.4), (0.94, 0.10, 0.4), 0.06, "teal", lift=0.004)

        for k, (x, z) in enumerate(((-0.65, 0.05), (-0.15, -0.08), (0.38, 0.08), (0.72, -0.05))):
            leafy(m, x, z, 0.6, 13 if m.q >= 3 else 7, 0.78 + 0.14 * (k % 2), 5 + k)

    m.light((0, 0.1, 0), "teal", 2.0, 0.1, 0.3)


@piece("kiosk", far=True, group="cover", note="3 x 2.4 x 2.8, counter opening on +Z, door on the back")
def kiosk(m):
    ring = octagon(3.0, 2.0, 0.3)
    m.solid(-1.5, 0, -1.2, 1.5, 2.8, 1.0)

    with m.at(0, 0, -0.2):
        prism(m, ring, 0, 1.0, "plates", "teal", False)
        prism(m, ring, 2.2, 2.55, "plates", "teal", False)
        prism(m, octagon(3.0, 2.0, 0.3), 2.55, 2.6, "paint", "dark", True, True)

        for k in range(1, 8):
            if k == 0:
                continue

            a, b = ring[k], ring[(k + 1) % 8]

            if k in (1, 2, 3, 4, 5, 6, 7):
                m.poly([(a[0], 1.0, a[1]), (b[0], 1.0, b[1]), (b[0], 2.2, b[1]), (a[0], 2.2, a[1])], "plates", "teal")

        z = 0.45 if m.q else 1.0
        m.pic([(-1.2, 1.0, z), (1.2, 1.0, z), (1.2, 2.2, z), (-1.2, 2.2, z)], "goods")

        if m.q:
            m.poly([(-1.2, 1.0, 1.0), (-1.2, 1.0, 0.45), (-1.2, 2.2, 0.45), (-1.2, 2.2, 1.0)], "paint", "dark")
            m.poly([(1.2, 1.0, 0.45), (1.2, 1.0, 1.0), (1.2, 2.2, 1.0), (1.2, 2.2, 0.45)], "paint", "dark")
            m.poly([(-1.2, 2.2, 0.45), (1.2, 2.2, 0.45), (1.2, 2.2, 1.0), (-1.2, 2.2, 1.0)], "paint", "dark")
            m.box(-1.32, 0.94, 0.45, 1.32, 1.04, 1.28, "wood", "cream", 0.02, "b", spin=True)
            m.box(-1.5, 2.42, 1.0, 1.5, 2.50, 1.40, "paint", "wine", 0.02, "b")
            m.strip((-1.1, 2.18, 0.96), (1.1, 2.18, 0.96), 0.08, "warm", (0, -1, 0), lift=0.004)
            m.box(-1.2, 0.18, 1.0, 1.2, 0.80, 1.05, "wood", "grey", 0.012, "b", spin=True)

            with m.at(0, 0, -1.0, yaw=180):
                m.pic([(-0.5, 0.05, 0.02), (0.5, 0.05, 0.02), (0.5, 2.15, 0.02), (-0.5, 2.15, 0.02)], "door0")
                m.frame(-0.5, 0.05, 1.0, 2.10, 0.09, 0, 0.07, 0.02, 0.0, "paint", "steel")

        m.box(-1.35, 2.6, -0.8, 1.35, 2.72, 0.8, "felt", "grey", 0.02, "d")

        if m.q >= 2:
            m.box(-0.9, 2.72, -0.5, -0.1, 3.0, 0.2, "paint", "grey", 0.03, "d")
            m.pic([(-0.85, 2.74, 0.205), (-0.45, 2.74, 0.205), (-0.45, 2.98, 0.205), (-0.85, 2.98, 0.205)], "fan")

    m.light((0, 1.6, 0.95), "warm", 2.4, 1.2, 0.9)


@piece("stall", far=True, group="cover", note="market stall 3 x 2 x 2.6, cloth roof, goods on the counter")
def stall(m):
    m.box(-1.4, 0, -0.3, 1.4, 0.86, 0.75, "wood", "rust", 0.02, "d", spin=False)
    m.box(-1.5, 0.86, -0.36, 1.5, 0.95, 0.85, "wood", "cream", 0.02, "", spin=True)
    m.solid(-1.4, 0, -0.35, 1.4, 0.95, 0.8)

    if m.q >= 1:
        for x in (-1.42, 1.42):
            for z, h in ((-0.92, 2.55), (0.92, 2.15)):
                m.box(x - 0.045, 0, z - 0.045, x + 0.045, h, z + 0.045, "wood", "grey", 0.012, "d")

        m.box(-1.42, 2.02, 0.88, 1.42, 2.10, 0.96, "wood", "grey", 0.01, "lr")

    n = 5 if m.q >= 3 else 3

    def roof(t):
        return 2.62 - 0.44 * t - 0.10 * math.sin(math.pi * t), -1.02 + 2.12 * t

    for k in range(n):
        (y0, z0), (y1, z1) = roof(k / n), roof((k + 1) / n)
        m.poly([(-1.52, y1, z1), (1.52, y1, z1), (1.52, y0, z0), (-1.52, y0, z0)], "fabric", "rust", off=(0, k * 0.4))
        m.poly([(-1.52, y0 - 0.02, z0), (1.52, y0 - 0.02, z0), (1.52, y1 - 0.02, z1), (-1.52, y1 - 0.02, z1)], "fabric", "wine")

    y, z = roof(1)
    k = 12 if m.q >= 3 else 6

    for i in range(k):
        a, b = -1.52 + 3.04 * i / k, -1.52 + 3.04 * (i + 1) / k
        m.poly([(a, y - 0.22, z + 0.02), ((a + b) / 2, y - 0.30, z + 0.02), (b, y - 0.22, z + 0.02), (b, y, z), (a, y, z)], "fabric", "ochre" if i % 2 else "rust")

    m.pic([(-1.36, 0.95, -0.28), (1.36, 0.95, -0.28), (1.36, 1.75, -0.28), (-1.36, 1.75, -0.28)], "goods")

    if m.q == 0:
        for s, x in ((1, 1.43), (-1, -1.43)):
            pts = [(x, 1.02, 0.86), (x, 1.02, -0.90), (x, 2.40, -0.90), (x, 2.10, 0.86)]
            m.poly(pts if s > 0 else pts[::-1], "fabric", "wine")

        m.poly([(1.4, 0.95, -0.98), (-1.4, 0.95, -0.98), (-1.4, 2.50, -0.96), (1.4, 2.50, -0.96)], "fabric", "wine")

    if m.q >= 1:
        m.box(-1.40, 0.95, -0.36, 1.40, 1.80, -0.29, "wood", "grey", 0.01, "df")
        m.strip((-1.4, 2.06, 0.965), (1.4, 2.06, 0.965), 0.07, "warm")

        for s, x in ((1, 1.43), (-1, -1.43)):
            pts = [(x, 1.02, 0.86), (x, 1.02, -0.90), (x, 2.40, -0.90), (x, 2.10, 0.86)]
            m.poly(pts if s > 0 else pts[::-1], "fabric", "wine")
            m.poly([(a - 0.02 * s, b, c) for a, b, c in (pts[::-1] if s > 0 else pts)], "fabric", "rust")

        k = 6 if m.q >= 3 else 3

        for i in range(k):
            a, b = -1.40 + 2.8 * i / k, -1.40 + 2.8 * (i + 1) / k
            z0, z1 = -0.98 + 0.05 * (i % 2), -0.98 + 0.05 * ((i + 1) % 2)
            m.poly([(b, 0.95, z1), (a, 0.95, z0), (a, 2.50, -0.96), (b, 2.50, -0.96)], "fabric", "rust" if i % 2 else "wine", size=1.4)
            m.poly([(a, 0.95, z0 + 0.02), (b, 0.95, z1 + 0.02), (b, 2.50, -0.94), (a, 2.50, -0.94)], "fabric", "wine")

        for x, y, z, w, h, c in ((-0.95, 0, -0.66, 0.70, 0.46, "white"), (-0.10, 0, -0.68, 0.62, 0.40, "rust"), (0.88, 0, -0.66, 0.74, 0.44, "grey"), (-0.80, 0.46, -0.66, 0.56, 0.36, "ochre")):
            m.box(x - w / 2, y, z - 0.24, x + w / 2, y + h, z + 0.24, "wood", c, 0.015, "d", spin=True)

            if m.q >= 3:
                for t in (0.12, h - 0.08):
                    m.box(x - w / 2 - 0.012, y + t - 0.03, z - 0.252, x + w / 2 + 0.012, y + t + 0.03, z + 0.252, "wood", "grey", 0, "td")

        for x, c in ((-0.85, "warm"), (0.0, "pink"), (0.85, "warm")):
            m.box(x - 0.008, 1.86, 0.955, x + 0.008, 2.05, 0.975, "paint", "dark", 0, "tdb")
            # Tinned shades and dark end caps conceal the wiring at both ends.
            if m.q >= 3:
                m.lathe([(0.0, 1.55), (0.084, 1.55), (0.092, 1.59)], 6, "paint", "dark", x, 0.965)
                m.lathe([(0.092, 1.59), (0.105, 1.72), (0.092, 1.81)], 6, "paint", 1.0, x, 0.965, light=c)
                m.lathe([(0.118, 1.81), (0.068, 1.86), (0.02, 1.86)], 6, "paint", "steel", x, 0.965)
            else:
                m.lathe([(0.085, 1.58), (0.097, 1.81)], 4, "paint", 1.0, x, 0.965, light=c)
                m.lathe([(0.11, 1.81), (0.02, 1.86)], 3, "paint", "steel", x, 0.965)

    if m.q >= 2:
        rng = np.random.default_rng(4)

        for i in range(4):
            x = -1.05 + 0.70 * i
            m.box(x - 0.28, 0.95, 0.05, x + 0.28, 1.10, 0.62, "wood", "white", 0.01, "d")
            c = ("red", "ochre", "olive", "rust")[i]

            for j in range(9) if m.q >= 3 else (0, 2, 4, 6, 8):
                px, pz = x + (-0.16 + 0.16 * (j % 3)) + rng.uniform(-0.02, 0.02), 0.33 + (-0.17 + 0.17 * (j // 3)) + rng.uniform(-0.02, 0.02)
                r = 0.075

                with m.at(px, 1.10, pz):
                    m.lathe(([(r * 0.62, -0.01), (r * 0.98, 0.035), (r * 0.96, 0.075), (r * 0.60, 0.115), (0.0, 0.128)] if m.q >= 3 else [(r * 0.8, 0.0), (r, 0.06), (0.0, 0.125)]), 8 if m.q >= 3 else 5, "paint", c)

    m.light((0, 1.9, 0.5), "warm", 2.6, 0.3, 0.8)


@piece("vending", far=True, group="cover", note="1 x 0.8 x 1.9, lit front, no writing")
def vending(m):
    m.box(-0.5, 0.08, -0.4, 0.5, 1.9, 0.34, "paint", "teal", 0.035, "d")
    m.box(-0.45, 0, -0.35, 0.45, 0.08, 0.30, "paint", "dark", 0, "td")
    m.pic([(-0.45, 0.13, 0.345), (0.45, 0.13, 0.345), (0.45, 1.85, 0.345), (-0.45, 1.85, 0.345)], "vend")
    m.solid(-0.5, 0, -0.4, 0.5, 1.9, 0.4)
    m.light((0, 1.2, 0.5), "teal", 0.8, 1.2, 0.7)

    if m.q >= 1:
        m.frame(-0.45, 0.13, 0.9, 1.72, 0.05, 0.34, 0.40, 0.345, 0.0, "paint", "teal")

    if m.q >= 3:
        m.box(-0.36, 0.24, 0.345, 0.12, 0.30, 0.41, "paint", "dark", 0.01, "b")


@piece("ac_unit", far=True, group="small", note="1.1 x 0.45 x 0.8 on brackets, back at z=0, bottom at 0.12")
def acunit(m):
    m.box(-0.55, 0.12, 0.05, 0.55, 0.92, 0.45, "paint", "pale", 0.03)
    m.pic([(-0.50, 0.17, 0.455), (0.22, 0.17, 0.455), (0.22, 0.87, 0.455), (-0.50, 0.87, 0.455)], "fan")

    if m.q >= 1:
        for x in (-0.42, 0.42):
            m.bar((x, 0.09, 0.0), (x, 0.09, 0.48), 0.05, 0.06, "paint", "dark")

        m.tube([(0.44, 0.35, 0.45), (0.44, 0.35, 0.53), (0.44, -0.25, 0.53), (0.44, -0.4, 0.05)], 0.028, 5, "pipe", "dark")

    if m.q >= 2:
        for i in range(5):
            m.box(0.27, 0.24 + i * 0.12, 0.45, 0.51, 0.28 + i * 0.12, 0.475, "paint", "grey", 0.005, "b")


@piece("vent_box", far=True, group="small", note="roof vent 1.4 x 1.4 x 1.1")
def ventbox(m):
    m.box(-0.7, 0, -0.7, 0.7, 0.95, 0.7, "plates", "steel", 0.03, "d", size=1.4)
    m.solid(-0.7, 0, -0.7, 0.7, 1.1, 0.7)
    m.box(-0.78, 0.95, -0.78, 0.78, 1.1, 0.78, "paint", "steel", 0.03)

    for k in range(4):
        with m.at(yaw=90 * k):
            m.poly([(-0.5, 0.2, 0.705), (0.5, 0.2, 0.705), (0.5, 0.8, 0.705), (-0.5, 0.8, 0.705)], "vents", "grey", size=1.6, off=(0.5, -0.2 + 0.0))

            if m.q >= 3:
                m.frame(-0.5, 0.2, 1.0, 0.6, 0.06, 0.7, 0.75, 0.705, 0.0, "paint", "dark")

    if m.q >= 1:
        m.lathe([(0.42, 1.1), (0.42, 1.24), (0.36, 1.24), (0.36, 1.12), (0, 1.12)], 16 if m.q >= 3 else 8, "paint", "dark", smooth=False)


@piece("awning_4", group="small", note="4 long cloth awning, 1.3 deep, back at z=0, wall edge at 0.75, front edge at 0.2")
def awning(m):
    n = 4 if m.q >= 3 else 2

    def at(t):
        return 0.75 - 0.42 * t - 0.07 * math.sin(math.pi * t), 1.3 * t

    for k in range(n):
        (y0, z0), (y1, z1) = at(k / n), at((k + 1) / n)
        m.poly([(-2, y1, z1), (2, y1, z1), (2, y0, z0), (-2, y0, z0)], "fabric", "teal", off=(0, k * 0.35))
        m.poly([(-2, y0 - 0.02, z0), (2, y0 - 0.02, z0), (2, y1 - 0.02, z1), (-2, y1 - 0.02, z1)], "fabric", "navy")

    y, z = at(1)
    k = 16 if m.q >= 3 else 8

    for i in range(k):
        a, b = -2 + 4 * i / k, -2 + 4 * (i + 1) / k
        m.poly([(a, y - 0.12, z), ((a + b) / 2, y - 0.19, z), (b, y - 0.12, z), (b, y, z), (a, y, z)], "fabric", "cream" if i % 2 else "teal")
        m.poly([(b, y - 0.12, z), ((a + b) / 2, y - 0.19, z), (a, y - 0.12, z), (a, y, z), (b, y, z)], "fabric", "navy")

    if m.q >= 1:
        m.box(-2, 0.72, 0, 2, 0.82, 0.10, "paint", "dark", 0.015, "b")

        for x in (-1.9, 0, 1.9):
            m.bar((x, 0.72, 0.05), (x, y - 0.03, z - 0.04), 0.035, 0.035, "paint", "dark")
            m.bar((x, 0.10, 0.02), (x, y - 0.04, z - 0.08), 0.03, 0.03, "paint", "dark")


@piece("street_lamp", far=True, group="small", note="4.6 high, head reaches 1.3 towards +Z")
def lamp(m):
    n = 12 if m.q >= 3 else 7
    prism(m, octagon(0.36, 0.36, 0.09), 0, 0.55, "concrete", "dark", True)
    m.box(-0.07, 0.5, -0.07, 0.07, 4.3, 0.07, "paint", "steel", 0.02, "d")
    m.solid(-0.18, 0, -0.18, 0.18, 4.4, 0.18)
    m.bar((0, 4.25, -0.10), (0, 4.42, 1.35), 0.14, 0.09, "paint", "steel", 0.02)
    m.bar((0, 3.6, 0.05), (0, 4.28, 0.62), 0.05, 0.06, "paint", "dark")

    with m.at(0, 4.23, 0.95):
        m.box(-0.17, 0, -0.42, 0.17, 0.14, 0.42, "paint", "dark", 0.03)
        # Twin diffusers terminate at the ballast. A narrow dark gap separates them.
        for x in ((-0.064, 0.064) if m.q else (0.0,)):
            m.strip((x, 0, 0.34), (x, 0, -0.30), 0.085 if m.q else 0.20, "white", (0, -1, 0), lift=0.006)
        if m.q >= 2:
            m.strip((-0.104, 0.068, 0.425), (0.104, 0.068, 0.425), 0.035, "teal")

    m.light((0, 4.3, 0.95), "white", 0.8, 0.3, 1.2)

    if m.q >= 2:
        m.box(-0.13, 1.05, 0.07, 0.13, 1.50, 0.20, "plates", "steel", 0.012, "b")
        m.box(-0.10, 1.09, 0.20, 0.10, 1.46, 0.212, "paint", "dark", 0.006, "b")
        m.box(0.05, 1.24, 0.212, 0.075, 1.32, 0.225, "paint", "grey", 0.004, "b")
        m.strip((-0.055, 1.41, 0.214), (-0.015, 1.41, 0.214), 0.028, "red", col=0.5)
        m.tube([(0, 1.05, 0.13), (0, 0.8, 0.13), (0, 0.6, 0.09)], 0.022, 6, "pipe", "dark")
        m.tube([(0, 1.50, 0.13), (0, 1.9, 0.10), (0, 2.6, 0.10)], 0.016, 6, "pipe", "dark")

        for y in (0.9, 2.95, 3.5):
            m.box(-0.085, y, -0.085, 0.085, y + 0.045, 0.085, "paint", "dark", 0.006)
        m.box(-0.10, 2.6, -0.10, 0.10, 2.66, 0.10, "paint", "dark", 0.01)


@piece("bollard", far=True, group="small", note="0.3 wide, 0.95 high, light ring")
def bollard(m):
    n = 14 if m.q >= 3 else 8
    m.lathe([(0.17, 0), (0.17, 0.10), (0.13, 0.12), (0.13, 0.70)], n, "paint", "steel")
    m.lathe([(0.115, 0.70), (0.115, 0.80)], n, light="teal")
    m.lathe([(0.13, 0.80), (0.13, 0.90), (0.09, 0.95), (0, 0.95)], n, "paint", "steel")
    m.lathe([(0.0, 0.70001), (0.13, 0.70)][::-1], n, "paint", "dark")
    m.solid(-0.16, 0, -0.16, 0.16, 0.95, 0.16)
    m.light((0, 0.75, 0), "teal", 0.25, 0.1, 0.3)


def sign(m, name, w=1.6, h=1.6, arm=0.35):
    z0, z1 = arm, arm + 0.16
    ring = cutrect(-w / 2, 0, w, h, 0.24)
    m.light((0, h / 2, z1 + 0.2), HUES[name], w * 0.8, h * 0.8, 0.8)

    if m.q == 0:
        m.sign([(-w / 2, 0, z1), (w / 2, 0, z1), (w / 2, h, z1), (-w / 2, h, z1)], name)

        return

    m.slab(ring, z0, z1, "paint", "dark", False, True)
    layer, cx, cy = signs.PLACE[name]
    inner = inset(ring, 0.07)
    s = lambda p: ((cx + 0.012 + 0.976 * (p[0] + w / 2) / w) / 2, (cy + 0.012 + 0.976 * (1 - p[1] / h)) / 2)
    m.push([(*p, z1 - 0.03) for p in inner], [s(p) for p in inner], layer, 1.0)

    for k in range(len(ring)):
        j = (k + 1) % len(ring)
        m.poly([(*ring[k], z1), (*ring[j], z1), (*inner[j], z1), (*inner[k], z1)], "paint", "dark")
        m.poly([(*inner[k], z1), (*inner[j], z1), (*inner[j], z1 - 0.03), (*inner[k], z1 - 0.03)], "paint", "dark")

    for y in (h * 0.24, h * 0.76):
        m.box(-0.07, y - 0.05, 0, 0.07, y + 0.05, z0, "paint", "steel", 0.015, "bf")
        m.box(-0.16, y - 0.12, 0, 0.16, y + 0.12, 0.04, "paint", "dark", 0.012, "b")

    m.tube([(0.3, h * 0.5, z0), (0.42, h * 0.5 - 0.02, z0 * 0.5), (0.5, h * 0.62, 0.03), (0.5, h + 0.3, 0.03)], 0.02, 5, "pipe", "dark")

    if m.q >= 3:
        tubes(m, name, w, h, z1 - 0.03)


HUES = {"wave": "teal", "bowl": "warm", "diamond": "pink", "arrow": "yellow", "dots": "blue", "gear": "warm", "cup": "teal", "umbrella": "pink", "bars": "green", "ring": "blue", "leaf": "green", "coil": "red"}


def tubes(m, name, w, h, base):
    for c, t, pts in signs.SIGNS[name]:
        r = t * w / 4 * 0.86
        q = [(x * w / 2 * 0.976, h / 2 + y * h / 2 * 0.976, base + r * 0.55) for x, y in pts]

        if len(q) == 1:
            with m.at(*q[0]):
                a = r * 1.05
                row = (list(signs.COLOURS).index(c) + 0.5) / 8

                for f, u, v, o in (((0, 0, 1), (1, 0, 0), (0, 1, 0), (0, 0, 0.025)), ((1, 0, 0), (0, 0, -1), (0, 1, 0), (a, 0, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0), (-a, 0, 0)), ((0, 1, 0), (1, 0, 0), (0, 0, -1), (0, a, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1), (0, -a, 0))):
                    u, v, o = np.array(u, float), np.array(v, float), np.array(o, float)
                    du = a if abs(u[2]) < 0.5 else 0.025
                    dv = a if abs(v[2]) < 0.5 else 0.025
                    m.push([o - u * du - v * dv, o + u * du - v * dv, o + u * du + v * dv, o - u * du + v * dv], [(0.3, row + 0.03), (0.36, row + 0.03), (0.36, row - 0.03), (0.3, row - 0.03)], 25, 1.0)

            continue

        closed = math.dist(pts[0], pts[-1]) < 1e-6
        q = q[:-1] if closed else q
        q = thin(q, 14 if len(q) > 16 else 99)
        q = q[:1] + [b for a, b in zip(q, q[1:]) if math.dist(a, b) > 0.004]
        r = min(r, 0.95 * min(math.dist(a, b) for a, b in zip(q, q[1:])))
        m.tube(q, r, 6, light=c, caps=not closed, closed=closed)


def thin(q, n):
    if len(q) <= n:
        return q

    idx = np.unique(np.linspace(0, len(q) - 1, max(n, len(q) // 2)).round().astype(int))

    return [q[i] for i in idx]


for name in signs.SIGNS:
    piece(f"sign_{name}", group="sign", note="1.6 x 1.6 wall sign, back at z=0, sticks out 0.55", name=name)(sign)


@piece("tram", far=True, group="sky", note="10 x 2.4 x 2.8, hangs under tram_rail_8: put its bottom 3.1 below the underside of the rail, travels along X")
def tram(m):
    L = 4.946
    prof = [(1.0, 0.0), (1.2, 0.45), (1.2, 1.9), (0.85, 2.5), (-0.85, 2.5), (-1.2, 1.9), (-1.2, 0.45), (-1.0, 0.0)]
    x0, x1 = -L + 0.9, L - 0.9
    cols = ["dark", "teal", "teal", "grey", "teal", "teal", "dark", "dark"]

    for i in range(8):
        (z0, y0), (z1, y1) = prof[i], prof[(i + 1) % 8]

        if i in (1, 5):
            continue

        m.poly([(x1, y0, z0), (x1, y1, z1), (x0, y1, z1), (x0, y0, z0)], "plates", cols[i])

    for s in (1, -1):
        with m.at(yaw=0 if s > 0 else 180):
            m.poly([(x0, 0.45, 1.2), (x1, 0.45, 1.2), (x1, 0.92, 1.2), (x0, 0.92, 1.2)], "plates", "teal")
            m.poly([(x0, 1.72, 1.2), (x1, 1.72, 1.2), (x1, 1.9, 1.2), (x0, 1.9, 1.2)], "plates", "teal")
            z = 1.10 if m.q else 1.2
            n = 4

            for k in range(n):
                a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
                m.pic([(a, 0.92, z), (b, 0.92, z), (b, 1.72, z), (a, 1.72, z)], "cabin", flip=k % 2 == 1)

                if m.q:
                    m.frame(a + 0.10, 0.98, b - a - 0.20, 0.68, 0.10, 1.2, 1.24, z, 0.16, "paint", "cream")

            m.strip((x0, 0.62, 1.2), (x1, 0.62, 1.2), 0.08, "blue", lift=0.006)
            nose(m, prof, x1, L, s)
            m.box(x0, 0.36, 1.10, x1, 0.50, 1.27, "paint", "dark", 0.025, "b")

    m.box(-3.2, 2.5, -0.55, 3.2, 2.66, 0.55, "paint", "dark", 0.03, "d")

    if m.q >= 1:
        for s in (1, -1):
            with m.at(yaw=0 if s > 0 else 180):
                for x in (-2.05, 0.0, 2.05):
                    m.box(x - 0.09, 0.45, 1.2, x + 0.09, 1.9, 1.27, "paint", "dark", 0.02, "b")

                m.box(x0, 1.86, 1.12, x1, 1.98, 1.26, "paint", "cream", 0.025, "b")

                if m.q >= 2:
                    for x in (-3.1, -1.03, 1.03, 3.1):
                        m.box(x - 0.55, 0.10, 1.02, x + 0.55, 0.30, 1.16, "vents", "dark", 0.015, "b", size=1.2)

        for x in (-1.2, 1.2):
            m.box(x - 0.55, 2.66, -0.42, x + 0.55, 2.86, 0.42, "vents", "steel", 0.03, "d", size=1.4)

        for x in (-2.8, 0.0, 2.8):
            m.box(x - 0.10, -0.06, -0.9, x + 0.10, 0.0, 0.9, "paint", "steel", 0.0, "t")

        m.strip((-3.6, -0.004, 0), (3.6, -0.004, 0), 0.16, "blue", (0, -1, 0), lift=0.004)

    for x in (-2.4, 2.4):
        m.box(x - 0.45, 2.66, -0.16, x + 0.45, 3.05, 0.16, "paint", "steel", 0.03, "d")

        for z in (-0.30, 0.18):
            m.box(x - 0.32, 2.86, z, x + 0.32, 3.2, z + 0.12, "paint", "dark", 0.02)

    m.light((0, 1.3, 1.3), "white", 8, 0.8, 0.5)
    m.light((0, 1.3, -1.3), "white", 8, 0.8, 0.5)


def nose(m, prof, x1, L, s):
    end = [(z * 0.72, 0.30 + y * 0.74) for z, y in prof]
    pts0 = [np.array([x1, y, z]) for z, y in prof]
    pts1 = [np.array([L, y, z]) for z, y in end]

    for i in range(8):
        j = (i + 1) % 8
        m.poly([pts1[i], pts1[j], pts0[j], pts0[i]], "plates", "dark" if i in (0, 6, 7) else "teal")

    m.poly(pts1[::-1], "glass", 1.0)

    with m.at(L, 0, 0, yaw=90):
        m.box(-0.62, 0.42, 0, 0.62, 0.60, 0.05, "paint", "dark", 0.012, "b")
        m.strip((-0.55, 0.51, 0.05), (0.55, 0.51, 0.05), 0.09, "white" if s > 0 else "red", lift=0.004)


@piece("tram_rail_8", far=True, group="sky", note="8 long rail beam on X, underside at y=0, light line on both sides, hangers on top")
def tramrail(m):
    m.box(-4, 0.0, -0.30, 4, 0.12, 0.30, "paint", "dark", 0.02, "lr")
    m.box(-4, 0.12, -0.09, 4, 0.5, 0.09, "plates", "steel", 0, "lrtd")
    m.box(-4, 0.5, -0.24, 4, 0.62, 0.24, "paint", "steel", 0.02, "lr")

    for s in (0, 180):
        with m.at(yaw=s):
            m.strip((-4, 0.30, 0.09), (4, 0.30, 0.09), 0.13, "blue", lift=0.006)

    if m.q >= 1:
        for x in (-3, -1, 1, 3):
            m.box(x - 0.06, 0.12, -0.22, x + 0.06, 0.5, 0.22, "paint", "dark", 0.012, "td")

    m.light((0, 0.3, 0), "blue", 8, 0.13, 0.4)


def outline(m, ring, z, t, colour):
    for a, b in zip(ring, ring[1:] + ring[:1]):
        m.strip((*a, z), (*b, z), t, colour)


def face(m, name, x, y, w, z):
    m.sign([(x, y, z), (x + w, y, z), (x + w, y + w, z), (x, y + w, z)], name)

    if m.q >= 3:
        with m.at(x + w / 2, y, 0):
            tubes(m, name, w, w, z)


@piece("blade_teal", far=True, group="sign", note="tall sign hanging out from a wall, seen from both sides: 6.3 high, sticks out 2.2, 0.3 thick, back at z=0, bottom at y=0", names=("diamond", "wave", "cup"), edge="teal")
@piece("blade_pink", far=True, group="sign", note="same size", names=("ring", "umbrella", "bars"), edge="pink")
@piece("blade_warm", far=True, group="sign", note="same size", names=("arrow", "bowl", "gear"), edge="warm")
@piece("blade_blue", far=True, group="sign", note="same size", names=("dots", "leaf", "coil"), edge="blue")
def blade(m, names, edge):
    h, z0, z1 = 6.3, 0.35, 2.2
    w = z1 - z0
    ring = cutrect(z0, 0, w, h, 0.42)

    for s in (1, -1):
        turned = np.array([[0, 0, s], [0, 1, 0], [-s, 0, 0]], float)
        flip = (lambda k: -k) if s > 0 else (lambda k: k)

        with m.at(basis=turned):
            shape = [(flip(a), b) for a, b in ring]
            shape = shape[::-1] if s > 0 else shape
            m.poly([(a, b, 0.12) for a, b in shape], "paint", "dark")
            mid = flip((z0 + z1) / 2)
            outline(m, inset(shape, 0.11), 0.128, 0.10, edge)

            for k, n in enumerate(names):
                face(m, n, mid - 0.78, 0.55 + 1.80 * k, 1.56, 0.126)

    for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
        m.poly([(0.12, b, a), (-0.12, b, a), (-0.12, d, c), (0.12, d, c)][::-1], "paint", "steel")

    if m.q:
        for y in (0.9, 3.1, 5.3):
            m.box(-0.07, y, 0, 0.07, y + 0.14, z0, "paint", "steel", 0.015, "bf")
            m.box(-0.20, y - 0.12, 0, 0.20, y + 0.26, 0.06, "paint", "dark", 0.012, "b")

    for x in (0.5, -0.5):
        m.light((x, h / 2, 1.3), edge, 1.6, 5.6, 1.6)

    m.solid(-0.14, 0, z0, 0.14, h, z1)


@piece("billboard", far=True, group="sign", note="roof sign on legs, faces +Z: 7 x 4.6 high, 0.8 deep", name="wave", edge="blue", rows=("teal", "blue", "white", "teal"))
@piece("billboard_pink", far=True, group="sign", note="same size", name="diamond", edge="pink", rows=("pink", "white", "yellow", "pink"))
@piece("billboard_warm", far=True, group="sign", note="same size", name="bowl", edge="yellow", rows=("warm", "red", "yellow", "warm"))
def billboard(m, name, edge, rows):
    ring = cutrect(-3.5, 1.2, 7.0, 3.4, 0.55)
    m.slab(ring, 0.0, 0.30, "paint", "dark", True, True, b=0.03)
    outline(m, inset(ring, 0.17), 0.310, 0.14, edge)
    face(m, name, -3.0, 1.55, 2.7, 0.306)

    for k, (c, w) in enumerate(zip(rows, (2.6, 1.7, 2.9, 1.2))):
        y = 3.98 - 0.70 * k
        m.strip((0.25, y, 0.306), (0.25 + w, y, 0.306), 0.26, c)

        if w < 2.4:
            m.strip((0.55 + w, y, 0.306), (min(3.1, 1.1 + w), y, 0.306), 0.26, rows[(k + 1) % 4])

    for x in (-2.6, 0, 2.6):
        m.box(x - 0.09, 0, 0.02, x + 0.09, 1.25, 0.20, "paint", "steel", 0.02, "t")

        if m.q:
            m.bar((x, 0.05, -0.75), (x, 3.2, -0.02), 0.10, 0.10, "paint", "steel")
            m.box(x - 0.15, 0, -0.85, x + 0.15, 0.12, 0.28, "concrete", "dark", 0.02, "d")

    m.light((-1.6, 2.9, 0.8), HUES[name], 2.6, 2.6, 1.6)
    m.light((1.6, 2.9, 0.8), rows[0], 2.8, 2.4, 1.2)


def mast(m, x, y, z, h):
    m.box(x - 0.12, y, z - 0.12, x + 0.12, y + h, z + 0.12, "paint", "dark", 0, "d")
    m.box(x - 0.2, y + h, z - 0.2, x + 0.2, y + h + 0.3, z + 0.2, "paint", "dark")
    m.strip((x - 0.2, y + h + 0.15, z + 0.2), (x + 0.2, y + h + 0.15, z + 0.2), 0.28, "red", lift=0.02)
    m.strip((x + 0.2, y + h + 0.15, z - 0.2), (x - 0.2, y + h + 0.15, z - 0.2), 0.28, "red", (0, 0, -1), lift=0.02)


@piece("cone", group="small", note="traffic cone 0.75 high")
def cone(m):
    n = 14 if m.q >= 3 else 7
    m.box(-0.21, 0, -0.21, 0.21, 0.05, 0.21, "paint", "dark", 0.012, "d")
    m.lathe([(0.155, 0.05), (0.115, 0.27)], n, "paint", "rust")
    m.lathe([(0.115, 0.27), (0.085, 0.43)], n, "paint", "white")
    m.lathe([(0.085, 0.43), (0.035, 0.72), (0.0, 0.74)], n, "paint", "rust")


@piece("bin", group="small", note="0.9 x 0.7 x 1.15 wheeled bin")
def binn(m):
    a, b = [(-0.36, 0.26), (0.36, 0.26), (0.36, -0.26), (-0.36, -0.26)], [(-0.44, 0.34), (0.44, 0.34), (0.44, -0.34), (-0.44, -0.34)]

    for i in range(4):
        j = (i + 1) % 4
        m.poly([(a[i][0], 0.10, a[i][1]), (a[j][0], 0.10, a[j][1]), (b[j][0], 0.98, b[j][1]), (b[i][0], 0.98, b[i][1])], "paint", "olive")

    m.box(-0.47, 0.98, -0.37, 0.47, 1.06, 0.38, "paint", "dark", 0.02)
    m.box(-0.45, 1.06, -0.30, 0.45, 1.13, 0.30, "paint", "olive", 0.03, "d")
    m.solid(-0.45, 0, -0.35, 0.45, 1.15, 0.35)

    if m.q >= 1:
        for x in (-0.36, 0.28):
            with m.at(x, 0.10, -0.26, basis=np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]], float).T):
                m.lathe([(0, 0), (0.10, 0), (0.10, 0.08), (0, 0.08)], 10 if m.q >= 3 else 6, "paint", "dark")

    if m.q >= 2:
        for x in (-0.22, 0.0, 0.22):
            m.poly([(x - 0.03, 0.20, 0.285), (x + 0.03, 0.20, 0.285), (x + 0.03, 0.88, 0.345), (x - 0.03, 0.88, 0.345)], "paint", "olive")


@piece("door_lamp", group="small", note="small lamp over a door, back at z=0")
def doorlamp(m):
    m.box(-0.09, 0, 0, 0.09, 0.16, 0.05, "paint", "dark", 0.012, "b")
    m.box(-0.26, 0.14, 0.02, 0.26, 0.22, 0.24, "paint", "steel", 0.015, "b")
    m.strip((-0.21, 0.14, 0.14), (0.21, 0.14, 0.14), 0.12, "warm", (0, -1, 0), lift=0.003)
    m.light((0, 0.1, 0.2), "warm", 0.4, 0.1, 0.5)


@piece("door", group="small", note="closed door 1.1 x 2.3 with frame, back at z=0")
def door(m):
    m.pic([(-0.55, 0, 0.03), (0.55, 0, 0.03), (0.55, 2.3, 0.03), (-0.55, 2.3, 0.03)], "door0", (0.52, 0.56, 0.74))
    m.solid(-0.7, 0, 0, 0.7, 2.45, 0.1)

    if m.q >= 1:
        m.box(-0.70, 0, 0, -0.55, 2.45, 0.12, "paint", "steel", 0.02, "bd")
        m.box(0.55, 0, 0, 0.70, 2.45, 0.12, "paint", "steel", 0.02, "bd")
        m.box(-0.55, 2.3, 0, 0.55, 2.45, 0.12, "paint", "steel", 0.02, "blr")


@piece("hatch", group="small", note="ground hatch 1.2 x 1.2 x 0.06")
def hatch(m):
    m.box(-0.6, 0, -0.6, 0.6, 0.05, 0.6, "paint", "dark", 0.012, "dt")
    m.pic([(-0.57, 0.052, 0.57), (0.57, 0.052, 0.57), (0.57, 0.052, -0.57), (-0.57, 0.052, -0.57)], "hatch")


@piece("cables_8", group="small", note="bundle of four sagging cables, 8 long on X, ends at y=0, sag 0.9")
def cables(m):
    k = 10 if m.q >= 3 else 5

    for z, s, r, c in ((-0.10, 0.90, 0.028, "dark"), (0.0, 0.72, 0.022, "dark"), (0.09, 0.82, 0.020, "wine"), (0.03, 0.60, 0.016, "dark")):
        m.tube([(-4 + 8 * i / k, -s * (1 - (2 * i / k - 1) ** 2), z) for i in range(k + 1)], r, 5 if m.q >= 3 else 3, "pipe", c)

    for x in (-4, 3.86):
        m.box(x, -0.10, -0.18, x + 0.14, 0.10, 0.18, "paint", "steel", 0.02)


@piece("roof_tank", far=True, group="small", note="water tank on legs, 1.8 wide, 2.7 high")
def tank(m):
    n = 16 if m.q >= 3 else 8 if m.q else 6
    m.lathe([(0.0, 0.8), (0.86, 0.8), (0.9, 0.86), (0.9, 2.3), (0.86, 2.36), (0.0, 2.66)] if m.q >= 3 else [(0.0, 0.8), (0.9, 0.82), (0.9, 2.34), (0.0, 2.66)], n, "plates", "brown")
    m.solid(-0.9, 0, -0.9, 0.9, 2.7, 0.9)

    for y in (1.15, 1.95) if m.q >= 3 else (1.95,) if m.q else ():
        m.lathe([(0.9, y), (0.94, y), (0.94, y + 0.10), (0.9, y + 0.10)], n, "paint", "dark")

    for k in range(4):
        with m.at(yaw=45 + 90 * k):
            m.box(-0.07, 0, 0.66, 0.07, 0.86, 0.80, "paint", "steel", 0.015, "d")

    if m.q >= 1:
        m.tube([(0, 0.8, 0), (0, 0.35, 0), (0.95, 0.35, 0), (0.95, 0.0, 0)], 0.06, 6, "pipe", "rust")


@piece("roof_antenna", far=True, group="small", note="antenna cluster 4.4 high with a red lamp")
def antenna(m):
    m.box(-0.4, 0, -0.4, 0.4, 0.22, 0.4, "concrete", "dark", 0.03, "d")
    m.box(-0.05, 0.22, -0.05, 0.05, 4.1, 0.05, "paint", "grey", 0.01, "d")
    m.box(-0.10, 4.1, -0.10, 0.10, 4.35, 0.10, "paint", "dark", 0.01)

    for k in range(4):
        with m.at(yaw=90 * k):
            m.strip((-0.09, 4.22, 0.10), (0.09, 4.22, 0.10), 0.16, "red", lift=0.004)

    if m.q >= 1:
        for y, w in ((3.3, 0.7), (2.8, 0.95)):
            m.box(-w, y, -0.025, w, y + 0.05, 0.025, "paint", "grey", 0)

            for x in np.linspace(-w, w, 5 if m.q >= 3 else 3):
                m.box(x - 0.02, y - 0.28, -0.02, x + 0.02, y + 0.32, 0.02, "paint", "grey")


    m.light((0, 4.2, 0), "red", 0.2, 0.2, 0.2)


@piece("puddle", group="small", note="flat wet patch 2.4 x 1.6, 0.01 high, layer 12 so the shader can reflect")
def puddle(m):
    rng = np.random.default_rng(3)
    n = 18 if m.q >= 3 else 10
    pts = [(1.2 * (0.78 + 0.22 * math.sin(3 * a + 1) * 0.8 + 0.08 * math.sin(5 * a)) * math.cos(a), 0.01, -0.8 * (0.8 + 0.2 * math.sin(2 * a + 2)) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    pts = [(0.0, 0.01, 0.0)] + pts + pts[:1]
    m.push(pts, [(0.5 + p[0] / 6, 0.7 + p[2] / 6) for p in pts], 12, 1.0)


@piece("kerb_4", group="route", note="kerb 4 long, 0.3 deep, 0.16 high with a worn yellow edge")
def kerb(m):
    m.box(-2, 0, -0.15, 2, 0.16, 0.15, "concrete", "grey", 0.03, "lrd")
    m.box(-2, 0.02, 0.15, 2, 0.14, 0.158, "hazard", 1.0, 0, "lrdb", size=1.6)


@piece("street_barrier", far=True, group="cover", note="low barrier 2.4 x 0.5 x 1.0, cover")
def barrier(m):
    low = [(-0.25, 0), (0.25, 0), (0.25, 0.22), (0.12, 0.5), (-0.12, 0.5), (-0.25, 0.22)]
    high = [(-0.12, 0.5), (0.12, 0.5), (0.12, 1.0), (-0.12, 1.0)]

    with m.at(-1.2, 0, 0, basis=np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float)):
        for ring in (low, high):
            m.slab([(-a, b) for a, b in ring][::-1], 0, 2.4, "concrete", "slate", True, True, b=0.025)

    for s in (0, 180):
        with m.at(yaw=s):
            m.box(-1.0, 0.66, 0.12, 1.0, 0.86, 0.135, "hazard", 1.0, 0, "b", size=1.6)

            if m.q >= 3:
                m.strip((-1.1, 0.95, 0.12), (1.1, 0.95, 0.12), 0.05, "warm", lift=0.005)

            if m.q >= 3:
                for x in (-0.4, 0.4):
                    m.box(x - 0.015, 0.52, 0.12, x + 0.015, 0.64, 0.128, "paint", "dark", 0, "b")
                    m.poly([(x - 0.13, 0.03, 0.252), (x + 0.13, 0.03, 0.252), (x + 0.13, 0.12, 0.252), (x - 0.13, 0.12, 0.252)], "paint", 0.12)

    m.solid(-1.2, 0, -0.25, 1.2, 1.0, 0.25)


@piece("tram_mast", far=True, group="sky", note="post 0.6 x 0.6, 10.2 high, arm 3.3 long towards +Z at the top (y 9.6 to 10.2); hang the rail under it")
def trammast(m):
    prism(m, octagon(0.6, 0.6, 0.13), 0.5 if m.q else 0, 9.6, "plates", "slate", False)
    m.solid(-0.45, 0, -0.45, 0.45, 9.6, 0.45)

    if m.q:
        prism(m, octagon(0.9, 0.9, 0.18), 0, 0.5, "concrete", "dark", True)
        prism(m, octagon(0.74, 0.74, 0.15), 1.1, 1.36, "hazard", 1.0, True, True, "paint", "dark", size=1.6)

        for y in (3.4, 6.4, 9.2):
            prism(m, octagon(0.72, 0.72, 0.15), y, y + 0.22, "paint", "steel", True, True)

    ring = [(-0.40, 9.6), (0.45, 9.6), (3.3, 9.86), (3.3, 10.2), (-0.40, 10.2)]

    with m.at(basis=np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float)):
        m.slab([(-a, b) for a, b in ring][::-1], -0.17, 0.17, "plates", "steel", True, True, b=0.025)

    if m.q:
        m.bar((0, 8.2, 0.25), (0, 9.72, 1.7), 0.14, 0.14, "paint", "dark", 0.02)

        for x in (0.32, -0.32):
            m.strip((x, 1.7, 0) if x < 0 else (x, 1.7, 0), (x, 3.2, 0), 0.09, "blue", (np.sign(x), 0, 0))

        m.box(-0.12, 9.70, 3.02, 0.12, 9.86, 3.26, "paint", "dark", 0.02, "t")
        m.strip((-0.09, 9.70, 3.14), (0.09, 9.70, 3.14), 0.18, "white", (0, -1, 0), lift=0.004)

    m.light((0, 9.6, 3.1), "white", 0.3, 0.2, 0.6)


@piece("grate_12x5", far=True, group="canal", note="tunnel mouth for the end of the canal, 12 wide, 5.6 high, 0.4 deep, dark behind bars, water side +Z, stand it 0.4 in front of the end wall")
def grate(m):
    a, h = 4.7, 4.3
    m.solid(-6, 0, -0.2, 6, 5.6, 0.2)
    m.poly([(-a, 0, -0.18), (a, 0, -0.18), (a, h, -0.18), (-a, h, -0.18)], "plates", 0.10)

    for s in (-1, 1):
        x0, x1 = sorted((s * a, s * 6))
        m.grid((x0, 0, 0.12), (1, 0, 0), (0, 1, 0), x1 - x0, 5.0, "quay", "slate", off=(x0 % 2, 0), vs=(0.6, 2.4) if m.q >= 2 else ())

    m.grid((-a, h, 0.12), (1, 0, 0), (0, 1, 0), 2 * a, 5.0 - h, "quay", "slate", off=(-a % 2, h))
    m.box(-6, 5.0, -0.2, 6, 5.6, 0.2, "concrete", "steel", 0.04, "b")
    c = 0.9
    arch = [(-a, 0), (-a, h - c), (-a + c, h), (a - c, h), (a, h - c), (a, 0)]
    outer = [(-a - 0.34, 0), (-a - 0.34, h - c + 0.14), (-a + c - 0.14, h + 0.34), (a - c + 0.14, h + 0.34), (a + 0.34, h - c + 0.14), (a + 0.34, 0)]

    for i in range(5):
        p, q, u, v = arch[i], arch[i + 1], outer[i], outer[i + 1]
        m.poly([(*u, 0.24), (*p, 0.24), (*q, 0.24), (*v, 0.24)], "concrete", "slate")
        m.poly([(*p, 0.24), (*p, -0.18), (*q, -0.18), (*q, 0.24)], "concrete", "dark")
        m.poly([(*u, 0.12), (*u, 0.24), (*v, 0.24), (*v, 0.12)], "concrete", "slate")

    for s in (-1, 1):
        ring = [(s * a, h - c), (s * a, h), (s * (a - c), h)]
        m.poly([(x, y, 0.121) for x, y in (ring if s < 0 else ring[::-1])][::-1], "quay", "slate")

    n = 13 if m.q else 7

    for k in range(1, n):
        x = -a + 2 * a * k / n
        top = h - max(0, abs(x) - (a - c))

        if m.q:
            m.tube([(x, 0, 0.02), (x, top, 0.02)], 0.055, 8 if m.q >= 3 else 5, "pipe", "brown")
        else:
            m.poly([(x - 0.06, 0, 0.02), (x + 0.06, 0, 0.02), (x + 0.06, top, 0.02), (x - 0.06, top, 0.02)], "pipe", "rust")

    for y in (1.0, 2.9):
        m.box(-a, y, -0.02, a, y + 0.14, 0.10, "paint", "steel", 0.02, "lrb")

    for x in (-2.6, 2.6):
        m.box(x - 0.55, h + 0.36, 0.12, x + 0.55, h + 0.60, 0.42, "paint", "dark", 0.03, "b")
        m.strip((x - 0.46, h + 0.36, 0.30), (x + 0.46, h + 0.36, 0.30), 0.18, "teal", (0, -1, 0), lift=0.004)
        m.strip((x - 0.46, h + 0.48, 0.42), (x + 0.46, h + 0.48, 0.42), 0.09, "teal", lift=0.004)
        m.light((x, h + 0.3, 0.45), "teal", 1.0, 0.2, 1.1)

    if m.q >= 2:
        for x in (-5.4, -3.6, -1.2, 1.2, 3.6, 5.4):
            m.slab(cutrect(x - 0.5, 5.10, 1.0, 0.40, 0.10), 0.2, 0.24, "concrete", "slate", b=0.012)


@piece("shelf_3", far=True, group="cover", note="indoor shop shelf, 3 x 0.7 x 2.1, goods on both sides, cover")
def shelf(m):
    m.box(-1.5, 0, -0.35, 1.5, 0.16, 0.35, "paint", "dark", 0.02, "d")
    m.box(-1.5, 2.0, -0.35, 1.5, 2.1, 0.35, "paint", "steel", 0.02)
    m.solid(-1.5, 0, -0.35, 1.5, 2.1, 0.35)

    for s in (0, 180):
        with m.at(yaw=s):
            m.pic([(-1.42, 0.16, 0.10), (1.42, 0.16, 0.10), (1.42, 2.0, 0.10), (-1.42, 2.0, 0.10)], "goods", 0.85, flip=s == 0)

            if m.q:
                m.strip((-1.4, 1.97, 0.28), (1.4, 1.97, 0.28), 0.06, "warm", (0, -1, 0))

            if m.q >= 2:
                for k in (1, 2, 3):
                    y = 0.16 + 1.84 * k / 4
                    m.box(-1.42, y - 0.03, 0.10, 1.42, y + 0.02, 0.33, "wood", "brown", 0.01, "blr", spin=True)

    for x in (-1.5, 1.42):
        m.box(x, 0.16, -0.35, x + 0.08, 2.0, 0.35, "wood", "brown", 0.015, "td")

    m.light((0, 1.3, 0.5), "warm", 2.6, 1.4, 0.6)
    m.light((0, 1.3, -0.5), "warm", 2.6, 1.4, 0.6)


@piece("counter_3", far=True, group="cover", note="indoor counter, 3 x 0.8 x 1.05, lit glass front on +Z, cover")
def counter(m):
    m.box(-1.45, 0.0, -0.36, 1.45, 0.98, 0.34, "wood", "rust", 0.0, "td")
    m.box(-1.5, 0.98, -0.42, 1.5, 1.06, 0.42, "wood", "cream", 0.02, "", spin=True)
    m.solid(-1.5, 0, -0.42, 1.5, 1.06, 0.42)
    m.pic([(-1.3, 0.24, 0.352), (1.3, 0.24, 0.352), (1.3, 0.88, 0.352), (-1.3, 0.88, 0.352)], "coolers")

    if m.q >= 2:
        m.frame(-1.3, 0.24, 2.6, 0.64, 0.07, 0.34, 0.41, 0.352, 0.10, "paint", "steel")
        m.box(-1.45, 0, 0.34, 1.45, 0.14, 0.38, "paint", "dark", 0.01, "bd")
        m.box(0.72, 1.06, -0.18, 1.12, 1.30, 0.12, "paint", "steel", 0.03, "d")
        m.strip((0.78, 1.20, 0.12), (1.06, 1.20, 0.12), 0.10, "teal", lift=0.004)

    m.light((0, 0.6, 0.5), "teal", 2.4, 0.6, 0.6)


@piece("ceiling_lamp", group="small", note="2.4 long tube lamp, top at y=0, hangs 0.35 down")
def ceilinglamp(m):
    m.box(-1.2, -0.35, -0.13, 1.2, -0.24, 0.13, "paint", "dark", 0.02)
    m.strip((-1.12, -0.35, 0), (1.12, -0.35, 0), 0.18, "warm", (0, -1, 0), lift=0.004)
    m.light((0, -0.45, 0), "warm", 2.2, 0.2, 1.2)

    for x in (-0.9, 0.9):
        m.box(x - 0.015, -0.24, -0.015, x + 0.015, 0, 0.015, "paint", "dark", 0, "td")


@piece("table_stools", group="cover", note="round table with three stools, 1.9 wide, 0.8 high")
def tables(m):
    n = 14 if m.q >= 3 else 8
    m.lathe([(0.55, 0.72), (0.58, 0.76), (0.55, 0.80), (0.0, 0.80)], n, "paint", "cream")
    m.lathe([(0.0, 0.72), (0.55, 0.72)], n, "paint", "dark")
    m.lathe([(0.32, 0.0), (0.30, 0.05), (0.06, 0.08), (0.06, 0.72)], n, "paint", "steel")
    m.solid(-0.58, 0, -0.58, 0.58, 0.8, 0.58)

    for k in range(3):
        a = 0.6 + k * 2.094
        x, z = 0.88 * math.sin(a), 0.88 * math.cos(a)
        k2 = 10 if m.q >= 3 else 6
        m.lathe([(0.20, 0.42), (0.21, 0.47), (0.18, 0.51), (0.0, 0.52)], k2, "paint", ("teal", "rust", "wine")[k], x, z)
        m.lathe([(0.0, 0.42), (0.20, 0.42)], k2, "paint", "dark", x, z)
        m.lathe([(0.17, 0.0), (0.15, 0.03), (0.035, 0.05), (0.035, 0.42)], k2, "paint", "steel", x, z)
