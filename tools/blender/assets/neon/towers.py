import math

import numpy as np

import skyline

from meshkit import LIGHTS, cutrect, inset, tone
from pieces import face, mats, piece
import fixtures

def row(colour):
    return (LIGHTS.index(colour) + 0.24) / 8


def glow(m, pts, colour, col=1.0):
    y = row(colour)
    k = len(pts)
    m.push(pts, [(0.3 + 0.01 * math.cos(6.283 * i / k), y + 0.006 * math.sin(6.283 * i / k)) for i in range(k)], 25, col)


def fill(m, ring, z0, z1, colour, col=1.0):
    glow(m, [(x, y, z1) for x, y in ring], colour, col)

    if m.q >= 3:
        for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
            glow(m, [(a, b, z0), (c, d, z0), (c, d, z1), (a, b, z1)], colour, tone(col, 0.72))


def rim(m, ring, t, z0, z1, colour):
    inner = inset(ring, t)
    r = LIGHTS.index(colour)

    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        a, b, c, d = ring[i], ring[j], inner[j], inner[i]
        run = math.dist(a, b)
        m.push([(*a, z1), (*b, z1), (*c, z1), (*d, z1)], [(0.03, (r + 0.94) / 8), (0.03 + run, (r + 0.94) / 8), (0.03 + run, (r + 0.06) / 8), (0.03, (r + 0.06) / 8)], 25, 1.0)

        if m.q >= 2:
            glow(m, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], colour, 0.8)
            glow(m, [(*c, z0), (*d, z0), (*d, z1), (*c, z1)], colour, 0.8)


def disc(cx, cy, r, n, a0=0.0, a1=360.0):
    full = a1 - a0 >= 360
    k = n if full else n + 1

    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(k)]


def cap(cx, cy, r, y0, y1, n):
    a, b = math.asin(max(-1, min(1, (y0 - cy) / r))), math.asin(max(-1, min(1, (y1 - cy) / r)))
    side = [a + (b - a) * i / n for i in range(n + 1)]
    out = [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in side] + [(cx - r * math.cos(t), cy + r * math.sin(t)) for t in side[::-1]]

    return [p for i, p in enumerate(out) if math.dist(p, out[i - 1]) > 0.01]


def sun(m, cx, cy, r, z, colours, low=-0.55):
    n = 3 if m.q >= 2 else 2
    k = len(colours)

    for i, c in enumerate(colours):
        y0 = cy + r * (1 - (1 - low) * (i + 1) / k)
        y1 = cy + r * (1 - (1 - low) * i / k) - r * (0.02 + 0.045 * i)
        fill(m, cap(cx, cy, r, y0, y1, n + (2 if i == 0 else 0)), z, z + 0.14, c, 0.92)


def ribbon(m, pts, t, z0, z1, colour):
    for (a, b), (c, d) in zip(pts, pts[1:]):
        fill(m, [(a, b - t / 2), (c, d - t / 2), (c, d + t / 2), (a, b + t / 2)], z0, z1, colour)


def waves(m, x0, x1, y, amp, count, t, z, colour, phase=0.0):
    n = count * (8 if m.q >= 3 else 4)
    ribbon(m, [(x0 + (x1 - x0) * i / n, y + amp * math.sin(2 * math.pi * count * i / n + phase)) for i in range(n + 1)], t, z, z + 0.14, colour)


def chevron(m, cx, cy, w, h, t, z, colour, down=True):
    s = -1 if down else 1
    a, b, c = (cx - w / 2, cy - s * h / 2), (cx, cy + s * h / 2), (cx + w / 2, cy - s * h / 2)
    ribbon(m, [a, b, c], t, z, z + 0.14, colour)


def lines(m, x, y, w, h, z, colours):
    n = len(colours)
    p = h / n

    for i, (c, k) in enumerate(colours):
        fill(m, [(x, y + p * i + p * 0.16), (x + w * k, y + p * i + p * 0.16), (x + w * k, y + p * i + p * 0.80), (x, y + p * i + p * 0.80)], z, z + 0.12, c, 0.95)


def panel(m, ring, z, edge):
    c = {"pink": (0.17, 0.05, 0.17), "yellow": (0.18, 0.06, 0.05), "red": (0.18, 0.05, 0.05), "teal": (0.05, 0.09, 0.20), "green": (0.04, 0.14, 0.11)}[edge]
    m.poly([(x, y, z) for x, y in ring], "paint", c)


def picture(m, name, x, y, w, z):
    face(m, name, x, y, w, z)


def tall(m, h, edge, second, items, foot=0.7):
    w, t, gap = 2.6, 0.3, 0.4
    ring = cutrect(-w / 2, 0, w, h, foot, "bl br tl tr")

    for yaw in (90, -90):
        with m.at(0, 0, gap + w / 2, yaw=yaw):
            fixtures.blade(m, ring, edge)

    for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
        z = gap + w / 2
        m.poly([(-t + 0.06, b, z + a), (t - 0.06, b, z + a), (t - 0.06, d, z + c), (-t + 0.06, d, z + c)][::-1], "paint", "dark")

    for y in np.linspace(1.0, h - 1.3, 3 if h < 12 else 4):
        m.box(-0.12, y, 0, 0.12, y + 0.28, gap, "paint", "dark", 0.02, "bf")

        if m.q:
            m.box(-0.34, y - 0.2, 0, 0.34, y + 0.48, 0.10, "paint", "steel", 0.02, "b")

    if m.q >= 2:
        m.box(-0.22, h - 0.02, gap + 0.8, 0.22, h + 0.30, gap + w - 0.8, "paint", "dark", 0.03, "d")
        m.tube([(0.0, h * 0.5, gap), (0.05, h * 0.5 - 0.5, gap * 0.5), (0.05, h * 0.5 - 0.7, 0.06), (0.05, 0.2, 0.06)], 0.05, 5, "pipe", "dark")

    for x in (0.75, -0.75):
        m.light((x, h * 0.30, gap + w / 2), edge, 2.4, h * 0.5, 2.6)
        m.light((x, h * 0.75, gap + w / 2), second, 2.4, h * 0.4, 2.0)

    m.solid(-t, 0, gap, t, h, gap + w)


TALL = {
    "sign_tall_red": (8.0, "red", "yellow", [("lines", 1.5, [("yellow", 1.0), ("red", 0.7), ("yellow", 1.0)]), ("pic", 2.1, "coil"), ("disc", 2.1, ("yellow", "red"))]),
    "sign_tall_cyan": (10.0, "teal", "blue", [("chev", 2.2, ("teal", "blue", "teal")), ("pic", 2.1, "wave"), ("pic", 2.1, "cup"), ("lines", 1.4, [("teal", 1.0), ("pink", 0.6), ("teal", 0.85)])]),
    "sign_tall_pink": (12.0, "pink", "teal", [("lines", 1.6, [("pink", 0.8), ("teal", 1.0), ("pink", 1.0)]), ("pic", 2.1, "umbrella"), ("disc", 2.1, ("pink", "teal")), ("pic", 2.1, "diamond"), ("chev", 1.9, ("pink", "yellow"))]),
    "sign_tall_yellow": (14.0, "yellow", "red", [("chev", 2.6, ("yellow", "warm", "red")), ("pic", 2.1, "bowl"), ("pic", 2.1, "arrow"), ("lines", 1.7, [("yellow", 1.0), ("red", 1.0), ("yellow", 0.65)]), ("pic", 2.1, "gear"), ("disc", 1.35, ("red", "yellow"))]),
}

for name, (h, edge, second, items) in TALL.items():
    piece(name, far=True, group="bigsign", note=f"tall sign, {h:g} high, sticks out 3.0, 0.6 thick, seen from both sides, back at z=0. Replaces the blade_ signs", h=h, edge=edge, second=second, items=items)(tall)


@piece("sign_corner_pink", far=True, group="bigsign", note="wraps a building corner: corner of the building at x=0 z=0, wings 3.4 along -X (faces +Z) and 3.4 along -Z (faces +X), 8 high, 0.4 thick", edge="pink", names=("diamond", "ring"), bars="teal")
@piece("sign_corner_cyan", far=True, group="bigsign", note="same size", edge="teal", names=("leaf", "bars"), bars="yellow")
def corner(m, edge, names, bars):
    w, h, t = 3.8, 8.0, 0.4

    for k in (0, 1):
        with m.at(0 if k == 0 else t, 0, t if k == 0 else 0, yaw=90 * k):
            x0, x1 = (-3.4, t) if k == 0 else (-t, 3.4)
            fixtures.wrap(m, x0, x1, h, edge)

    for a, b, c, d in ((-3.4, 0, -3.4, t), (0, -3.4, t, -3.4)):
        m.poly([(a, 0, b), (c, 0, d), (c, h, d), (a, h, b)] if a < -1 else [(c, 0, d), (a, 0, b), (a, h, b), (c, h, d)], "paint", "dark")

    m.poly([(-3.4, h, t), (t, h, t), (t, h, 0), (-3.4, h, 0)], "paint", "dark")
    m.poly([(0, h, 0), (t, h, 0), (t, h, -3.4), (0, h, -3.4)], "paint", "dark")
    m.poly([(-3.4, 0, 0), (t, 0, 0), (t, 0, t), (-3.4, 0, t)], "paint", "dark")
    m.poly([(0, 0, -3.4), (t, 0, -3.4), (t, 0, 0), (0, 0, 0)], "paint", "dark")
    m.light((-1.6, h / 2, 1.0), edge, 3.2, 7.0, 2.2)
    m.light((1.0, h / 2, -1.6), edge, 3.2, 7.0, 2.2)
    m.solid(-3.4, 0, 0, t, h, t)
    m.solid(0, 0, -3.4, t, h, t)


def stand(m, w, h, foot):
    for x in np.linspace(-w / 2 + 0.9, w / 2 - 0.9, 3 if w < 11 else 4):
        m.box(x - 0.13, 0, 0.1, x + 0.13, foot + 0.1, 0.36, "paint", "dark", 0.02, "t")

        if m.q:
            m.bar((x, 0.05, -0.85), (x, h * 0.72, 0.0), 0.16, 0.16, "paint", "dark")
            m.box(x - 0.24, 0, -1.0, x + 0.24, 0.16, 0.4, "concrete", "dark", 0.02, "d")

    if m.q:
        m.box(-w / 2 + 0.5, foot - 0.28, 0.05, w / 2 - 0.5, foot - 0.08, 0.2, "paint", "dark", 0.02)


def board(m, ring, edge, t=0.30):
    m.slab(ring, 0.0, 0.26, "paint", "night", False, True, edge="dark")
    panel(m, ring, 0.26, edge)
    rim(m, inset(ring, 0.02), t, 0.26, 0.40, edge)


@piece("sign_roof_yellow", far=True, group="bigsign", note="roof sign on legs, faces +Z, 8 x 5, sun over waves. Replaces billboard_warm")
def roofyellow(m):
    stand(m, 8, 5, 0.9)
    fixtures.roof(m, cutrect(-4, 0.9, 8, 4.1, 0.8, "bl br tl tr"), "yellow")
    m.light((0, 2.9, 1.2), "yellow", 7, 3.4, 3.0)


@piece("sign_roof_pink", far=True, group="bigsign", note="roof sign on legs, faces +Z, 10 x 5.6, diamond and light bars. Replaces billboard_pink")
def roofpink(m):
    stand(m, 10, 5.6, 1.0)
    fixtures.roof(m, cutrect(-5, 1.0, 10, 4.6, 0.9), "pink")
    m.light((-2.5, 3.2, 1.2), "pink", 4, 3.8, 2.8)
    m.light((2.2, 3.2, 1.2), "teal", 4, 3.4, 1.8)


@piece("sign_roof_cyan", far=True, group="bigsign", note="roof sign on legs, faces +Z, 12 x 6.4, moon and waves. Replaces billboard")
def roofcyan(m):
    stand(m, 12, 6.4, 1.0)
    fixtures.roof(m, cutrect(-6, 1.0, 12, 5.4, 1.1, "bl tr"), "teal")
    m.light((-3, 3.6, 1.2), "pink", 4, 4, 2.4)
    m.light((2.4, 3.2, 1.2), "teal", 6, 4, 3.0)


def backing(m, w, h, edge, t=0.32):
    ring = cutrect(-w / 2, 0, w, h, 0.0)
    m.slab(ring, 0.0, 0.16, "paint", "night", False, False, edge="dark")
    panel(m, ring, 0.16, edge)
    rim(m, inset(ring, 0.02), t, 0.16, 0.35, edge)
    m.light((0, h * 0.3, 1.0), edge, w * 0.85, h * 0.45, 3.0)
    m.solid(-w / 2, 0, 0, w / 2, h, 0.35)


@piece("wall_pic_sun", far=True, group="bigsign", note="whole wall picture, 8 x 9.6, 0.35 deep, flat on a wall: big sun behind hills")
def picsun(m):
    fixtures.mural(m, 8, 9.6, "pink")


@piece("wall_pic_wave", far=True, group="bigsign", note="whole wall picture, 8 x 9.6, 0.35 deep: rolling waves under a moon")
def picwave(m):
    fixtures.mural(m, 8, 9.6, "teal")


@piece("wall_pic_city", far=True, group="bigsign", note="whole wall picture, 4 x 12.8, 0.35 deep: stack of glowing blocks")
def piccity(m):
    fixtures.mural(m, 4, 12.8, "green")


def panes(m, x, y, n, w, h, r, i, z=0.04):
    a, b, c, d = i / 4 + 0.006, (i + n) / 4 - 0.006, r / 4 + 0.006, (r + 1) / 4 - 0.006
    m.push([(x, y, z), (x + w, y, z), (x + w, y + h, z), (x, y + h, z)], [(a, d), (b, d), (b, c), (a, c)], 20, 1.0)

    if m.q >= 3 and not getattr(m, "plain", False):

        for a, b, c, d in ((x - 0.1, y + h, x + w + 0.1, y + h + 0.12), (x - 0.1, y - 0.12, x + w + 0.1, y)):
            m.box(a, b, 0, c, d, 0.24, "paint", "dark", 0, "b")

        for a in (x - 0.1, x + w):
            m.box(a, y, 0, a + 0.1, y + h, 0.18, "paint", "dark", 0, "btd")


@piece("skybridge_12", far=True, group="tower", note="closed bridge between towers: 12 on X, 3 wide, 3.4 high, underside at y=0, lit below, may be scaled 0.7 to 1.3 on X")
def skybridge(m):
    for k in (0, 2):
        with m.at(yaw=90 * k):
            m.grid((-6, 0, 1.5), (1, 0, 0), (0, 1, 0), 12, 3.4, "plates", "ink", size=4)

            with m.at(0, 0, 1.5):
                for i in range(4):
                    panes(m, -5.4 + 2.9 * i, 1.35, 2, 2.1, 1.1, (1, 1, 2, 1)[(i + k) % 4], (0, 2, 0, 1)[(i + k) % 4])

                if m.q:
                    for y, out in ((3.05, 0.25), (0.0, 0.18)):
                        m.box(-6, y, 0, 6, y + 0.2, out, "paint", "dark", 0.03, "blr")

                    for x in (-3.0, 0.0, 3.0):
                        m.box(x - 0.14, 0, 0, x + 0.14, 3.4, 0.22, "paint", "dark", 0.02, "btd")

    m.poly([(-6, 3.4, 1.5), (6, 3.4, 1.5), (6, 3.4, -1.5), (-6, 3.4, -1.5)], "felt", "grey")
    m.poly([(-6, 0, -1.5), (6, 0, -1.5), (6, 0, 1.5), (-6, 0, 1.5)], "plates", "steel")

    for z in (-0.9, 0.9):
        for x in (-4, 0, 4):
            m.strip((x - 0.6, 0, z), (x + 0.6, 0, z), 0.16, "teal", (0, -1, 0), lift=0.04)

    m.light((0, -0.3, 0), "teal", 8, 1.8, 1.2)
    m.solid(-6, 0, -1.5, 6, 3.4, 1.5)


@mats("pod_4", group="pod", note="closed block that sticks out of a facade over one bay: 4 x 3.2 x 1.6, back at z=0, light under it", w=4.0, h=3.2, out=1.6)
@mats("pod_8", group="pod", note="same over two bays and two floors: 8 x 6.4 x 2.2", w=8.0, h=6.4, out=2.2)
def pod(m, mat, w, h, out):
    name, col = mat
    c = {"ink": "teal", "deep": "pink", "ox": "red", "bottle": "green"}[col]
    s = w / 2 - 0.12
    vs = (0.6, h - 0.6) if m.q >= 3 else ()
    m.grid((-s, 0, out), (1, 0, 0), (0, 1, 0), 2 * s, h, name, tone(col, 1.15), vs=vs, size=4)
    m.grid((s, 0, out), (0, 0, -1), (0, 1, 0), out, h, name, tone(col, 1.0), vs=vs, size=4)
    m.grid((-s, 0, 0), (0, 0, 1), (0, 1, 0), out, h, name, tone(col, 1.0), vs=vs, size=4)
    m.poly([(-s, h, out), (s, h, out), (s, h, 0), (-s, h, 0)], "felt", "grey")
    m.poly([(-s, 0, 0), (s, 0, 0), (s, 0, out), (-s, 0, out)], "plates", "steel")
    m.solid(-s, 0, 0, s, h, out)

    if m.q >= 3:
        for k in range(int(w / 0.9)):
            x = -s + 0.35 + k * (2 * s - 0.7) / (int(w / 0.9) - 1)
            m.box(x - 0.05, -0.16, 0.02, x + 0.05, 0, out - 0.05, "paint", "dark", 0.01, "t")

        m.box(-s, -0.22, out - 0.16, s, 0.0, out + 0.02, "plates", "steel", 0.02, "t")
        m.tube([(-s, -0.26, out * 0.45), (s, -0.26, out * 0.45)], 0.055, 8, "pipe", (0.36, 0.28, 0.24))
        m.tube([(-s, -0.22, out * 0.62), (s * 0.3, -0.22, out * 0.62), (s * 0.36, -0.22, out * 0.55), (s * 0.36, -0.22, 0.05)], 0.03, 6, "pipe", "grey")
        m.box(-0.35 - s * 0.4, -0.34, out * 0.25, 0.35 - s * 0.4, -0.02, out * 0.75, "plates", (0.32, 0.33, 0.34), 0.015, "t")

    with m.at(0, 0, out):
        if w < 5:
            panes(m, -1.35, 1.35, 3, 2.1, 0.85, 1, 0)
        else:
            panes(m, -3.2, 4.1, 4, 4.0, 0.95, 1, 0)
            panes(m, -2.9, 1.3, 1, 0.95, 1.3, 1, 1)
            panes(m, 1.2, 1.3, 2, 2.0, 1.3, 2, 0)

        if m.q >= 2:
            m.box(-s - 0.1, h - 0.34, 0, s + 0.1, h + 0.08, 0.14, "paint", "dark", 0.02, "b")
            m.box(-s, 0, 0, s, 0.28, 0.12, "paint", "dark", 0.02, "b")
            m.slab(cutrect(s - 0.95, h * 0.30, 0.65, h * 0.42, 0.12), 0, 0.10, "paint", "dark", b=0.02)

        if m.q >= 3:
            m.bolts([(x, y, 0.0) for x in (-s + 0.18, s - 0.18) for y in np.arange(0.6, h - 0.4, 0.8)], 0.035, 0.03, "dark")

        m.strip((s - 0.75, h * 0.62, 0.105), (s - 0.5, h * 0.62, 0.105), 0.2, "red", lift=0.01)

    with m.at(s, 0, out / 2, yaw=90):
        panes(m, -0.45, h - 1.75, 1, 0.9, 1.0, 1, 2)

    with m.at(-s, 0, out / 2, yaw=-90):
        if m.q:
            m.tube([(0, 0, 0.16), (0, h, 0.16)], 0.12, 6 if m.q >= 3 else 4, "pipe", "rust")


@piece("cluster_3", far=True, group="pod", note="pipes and AC units in a bunch, 3 x 3.2 x 0.8, back at z=0, goes over a plain bay")
def cluster(m):
    if not m.q:
        m.box(-1.4, 0.7, 0, 0.6, 2.7, 0.62, "paint", "grey", 0, "b")
        m.box(0.8, 0, 0, 1.4, 3.2, 0.4, "pipe", "rust", 0, "btd")

        return

    for x, y, c in ((-1.45, 0.7, "pale"), (-0.35, 0.7, "grey"), (-1.45, 1.75, "grey"), (-0.35, 1.75, "ochre")):
        m.box(x, y, 0.08, x + 0.98, y + 0.86, 0.66, "paint", c, 0.03, "b")
        m.pic([(x + 0.06, y + 0.07, 0.665), (x + 0.72, y + 0.07, 0.665), (x + 0.72, y + 0.79, 0.665), (x + 0.06, y + 0.79, 0.665)], "fan")

    for i, (r, c) in enumerate(((0.13, "rust"), (0.10, "grey"), (0.08, "teal"))):
        x = 0.86 + i * 0.27
        m.tube([(x, 0, 0.22), (x, 3.2, 0.22)], r, 8 if m.q >= 3 else 4, "pipe", c)

    if m.q >= 2:
        for y in (0.5, 1.6, 2.72):
            m.box(-1.5, y, 0, 1.5, y + 0.12, 0.34, "paint", "dark", 0.02, "b")

    m.tube([(-0.9, 2.61, 0.3), (-0.9, 2.95, 0.3), (0.86, 2.95, 0.3)], 0.06, 6 if m.q >= 3 else 4, "pipe", "dark")
    m.strip((-1.35, 1.63, 0.67), (0.55, 1.63, 0.67), 0.06, "teal")
    m.solid(-1.5, 0.5, 0, 1.45, 3.2, 0.7)
