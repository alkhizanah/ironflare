import math

import numpy as np

from meshkit import cutrect, octagon, prism
from pieces import D, MATS, blade, mast, piece, windowhole


def block(m, w, d, y0, y1, cut, mat, windows=(), x=0, z=0, band=True, top="felt", bottom=True):
    name, col = mat

    with m.at(x, 0, z):
        ring = octagon(w, d, cut)
        prism(m, ring, y0, y1, name, col, True, False, top, "grey", vs=(0.5, y1 - y0 - 0.5) if m.q >= 2 else ())

        if bottom:
            m.poly([(px, y0 - 0.001, pz) for px, pz in ring[::-1]], "plates", "steel")

            if m.q >= 1 and w > 7:
                for i in range(-2, 3):
                    bx = i * (w - 1.2) / 4
                    reach = d - (2 * cut if abs(bx) > w / 2 - cut else 0.5)
                    m.box(bx - 0.15, y0 - 0.26, -reach / 2, bx + 0.15, y0, reach / 2, "concrete", "slate", 0.03, "t")

                for bz in (-d / 2 + 0.75, d / 2 - 0.75):
                    for i in (-1.5, -0.5, 0.5, 1.5):
                        bx = i * (w - 1.2) / 4

                        if abs(i) < 1 or m.q >= 3:
                            m.box(bx - 0.42, y0 - 0.07, bz - 0.13, bx + 0.42, y0, bz + 0.13, "paint", "dark", 0.0, "t")

                        if abs(i) < 1:
                            m.strip((bx - 0.36, y0 - 0.07, bz), (bx + 0.36, y0 - 0.07, bz), 0.15, "warm", (0, -1, 0), lift=0.004)

                for bz in (-d / 2 + 0.75, d / 2 - 0.75):
                    m.light((0, y0 - 0.15, bz), "warm", w / 3, 0.2, 0.8)

        if band and m.q >= 1:
            for a, b in ((y0, y0 + 0.34), (y1 - 0.34, y1 + 0.12)):
                band_ring(m, ring, octagon(w + 0.22, d + 0.22, cut + 0.04), a, b, b > y1)

            if m.q >= 3:
                for y in (y0 + 0.34, y1 - 0.38):
                    prism(m, octagon(w + 0.14, d + 0.14, cut + 0.02), y, y + 0.05, "paint", "steel", True, True)

        for k, half, items in windows:
            with m.at(yaw=90 * k):
                with m.at(0, y0, half - D):
                    for wx, wy, ww, wh, pics in items:
                        glass(m, wx, wy, ww, wh, pics)

                    if m.q >= 2:
                        span = (w if k % 2 == 0 else d) / 2 - cut - 0.12
                        fields(m, span, y1 - y0, items, name, col)
                        n = int(span / 0.9)

                        for i in range(-n, n + 1):
                            m.box(i * 0.9 - 0.11, 0.34, D, i * 0.9 + 0.11, 0.62, D + 0.17, "concrete", "dark", 0.02, "b")


def band_ring(m, inner, outer, y0, y1, roof):
    prism(m, outer, y0, y1, "concrete", "dark", False)

    for i in range(8):
        j = (i + 1) % 8
        a, b, c, d = outer[i], outer[j], inner[j], inner[i]
        m.poly([(a[0], y0, a[1]), (d[0], y0, d[1]), (c[0], y0, c[1]), (b[0], y0, b[1])], "concrete", "dark")

        if not roof:
            m.poly([(a[0], y1, a[1]), (b[0], y1, b[1]), (c[0], y1, c[1]), (d[0], y1, d[1])], "concrete", "dark")

    if roof:
        m.poly([(x, y1, z) for x, z in outer], "felt", "grey")


def glass(m, x, y, w, h, pics):
    n = len(pics)
    z = D + 0.02 if m.q else D + 0.01

    for i, p in enumerate(pics):
        a, b = x + w * i / n, x + w * (i + 1) / n
        m.pic([(a, y, z), (b, y, z), (b, y + h, z), (a, y + h, z)], p)

        if i and m.q >= 2:
            m.box(a - 0.05, y, z, a + 0.05, y + h, z + 0.09, "paint", "steel", 0.012, "btd")

    if m.q >= 1:
        m.frame(x, y, w, h, 0.17, D, D + 0.26, z, 0.26, "paint", "steel")

    if m.q >= 2:
        m.box(x - 0.26, y - 0.32, D, x + w + 0.05, y - 0.17, D + 0.42, "concrete", "dark", 0.02, "b")

    if m.q >= 3:
        m.bolts([(x - 0.085, y + 0.2, D + 0.26), (x - 0.085, y + h - 0.4, D + 0.26), (x + w + 0.085, y + 0.4, D + 0.26), (x + w + 0.085, y + h - 0.2, D + 0.26)], 0.026, 0.018)


@piece("tower_head", far=True, group="landmark", note="upper body of the corner tower: footprint 12 x 12, 25.6 high, no way in; stands on a 12 x 12 ground floor and terrace built from wall pieces. Blocks shift and turn, overhang at most 1.6")
def head(m):
    slate, plum, brown = MATS[""], MATS["_plum"], MATS["_brown"]
    block(m, 8.0, 8.0, 0, 5.2, 1.3, slate, [
        (0, 4.0, [(-2.4, 1.3, 1.5, 2.6, ("win0",)), (-0.3, 1.3, 2.7, 2.6, ("win4", "win2"))]),
        (1, 4.0, [(-2.4, 1.5, 4.8, 1.3, ("win1", "win12", "win3"))]),
        (2, 4.0, [(-2.2, 1.3, 1.6, 2.6, ("win11",)), (0.6, 1.3, 1.6, 2.6, ("win8",))]),
        (3, 4.0, [(-2.2, 1.6, 4.4, 1.3, ("win10", "win7", "win1"))]),
    ], x=-0.6, z=-0.6)
    m.solid(-4.6, 0, -4.6, 3.4, 5.2, 3.4)

    block(m, 10.8, 9.4, 5.2, 10.4, 1.6, plum, [
        (0, 4.7, [(-3.6, 1.4, 4.6, 1.5, ("win5", "win2", "win12")), (1.9, 1.2, 1.7, 2.8, ("win10",))]),
        (1, 5.4, [(-2.9, 1.2, 1.7, 2.8, ("win9",)), (-0.4, 1.2, 1.7, 2.8, ("win1",))]),
        (2, 4.7, [(-3.4, 1.4, 6.6, 1.4, ("win0", "win6", "win3", "win11"))]),
        (3, 5.4, [(-2.6, 1.3, 2.4, 2.6, ("win2", "win7")), (0.9, 1.3, 1.7, 2.6, ("win3",))]),
    ], x=0.9, z=0.9)
    m.solid(-4.5, 5.2, -3.8, 6.3, 10.4, 5.6)

    block(m, 7.4, 7.4, 10.4, 17.6, 1.4, brown, [
        (0, 3.7, [(-1.9, 1.2, 1.5, 2.2, ("win1",)), (0.5, 1.2, 1.5, 2.2, ("win4",)), (-1.9, 4.2, 3.9, 1.5, ("win3", "win12"))]),
        (1, 3.7, [(-1.9, 1.2, 3.8, 1.5, ("win2", "win14")), (-1.7, 4.0, 1.5, 2.0, ("win10",)), (0.4, 4.0, 1.5, 2.0, ("win6",))]),
        (2, 3.7, [(-1.8, 2.0, 1.6, 3.4, ("win11",)), (0.4, 2.0, 1.6, 3.4, ("win0",))]),
        (3, 3.7, [(-1.9, 1.2, 3.8, 1.5, ("win8", "win1")), (-1.9, 4.2, 3.8, 1.5, ("win4", "win5"))]),
    ], x=-0.7, z=-0.5)
    m.solid(-4.4, 10.4, -4.2, 3.0, 17.6, 3.2)

    crown(m)
    m.solid(-4.5, 17.6, -3.3, 4.9, 21.6, 3.5)

    if m.q >= 1:
        for x, z, y0, y1, ang in ((-4.62, 2.6, 0.6, 10.2, -90), (3.0, -2.2, 10.8, 17.2, 90)):
            with m.at(x, 0, z, yaw=ang):
                for k, (dx, r, c) in enumerate(((-0.35, 0.14, "rust"), (0.0, 0.10, "grey"), (0.28, 0.08, "teal"))):
                    m.tube([(dx, y0, 0.24), (dx, y1, 0.24)], r, 8 if m.q >= 3 else 5, "pipe", c)

                for y in np.arange(y0 + 0.8, y1, 2.2):
                    m.box(-0.58, y, 0, 0.45, y + 0.16, 0.34, "paint", "dark", 0.015, "b")

        for x, y, z, ang in ((3.42, 2.2, 1.9, 90), (3.42, 3.3, 1.9, 90), (-4.42, 14.0, 1.6, -90), (4.55, 18.6, 0, 90)):
            with m.at(x, y, z, yaw=ang):
                m.box(-0.6, 0, 0.05, 0.6, 0.85, 0.5, "paint", "pale", 0.03)
                m.pic([(-0.55, 0.05, 0.505), (0.2, 0.05, 0.505), (0.2, 0.8, 0.505), (-0.55, 0.8, 0.505)], "fan")

        for a, b in (((-4.3, 10.4, 5.45), (5.6, 10.4, 5.45)),):
            rail = 1.0

            for x in np.linspace(-3.0, 4.8, 6):
                m.box(x - 0.04, 10.52, 5.3, x + 0.04, 11.5, 5.38, "paint", "dark", 0, "d")

            m.box(-3.0, 11.44, 5.29, 4.8, 11.52, 5.39, "paint", "steel", 0.015)
            m.box(-3.0, 10.98, 5.31, 4.8, 11.03, 5.37, "paint", "steel", 0)

    with m.at(-2.95, 4.9, 5.55):
        blade(m, ("ring", "wave", "dots"), "blue")

    with m.at(3.05, 11.1, 1.4, yaw=90):
        blade(m, ("arrow", "cup", "diamond"), "pink")

    seam(m)
    mast(m, -2.2, 24.1, 0.6, 3.6)
    mast(m, -0.5, 24.1, -0.8, 1.8)

    if m.q >= 1:
        m.box(1.6, 21.7, -1.6, 3.6, 23.0, 0.6, "vents", "steel", 0, "d", size=2.6)
        m.box(1.5, 23.0, -1.7, 3.7, 23.16, 0.7, "paint", "steel", 0.02)


    skyline_steel(m)


def beacon(m, a, b, h, col, normal=(0, 0, 1)):
    across = np.array(b) - a
    rise = np.cross(normal, across)
    rise *= h / (2 * np.linalg.norm(rise))
    m.push([a - rise, b - rise, b + rise, a + rise], [(-3, 0)] * 4, 21, col)


def skyline_steel(m):
    offset = 0
    for p, n, uv, col in zip(m.p, m.n, m.uv, m.c):
        start, offset = offset, offset + len(p)
        layer = m.layer[start]
        if layer >= 20:
            continue

        y = p[:, 1].mean()
        facing = n[0]
        if layer == 1:
            hue = (0.93, 0.47, 0.46)
        elif layer == 2:
            hue = (0.78, 0.45, 0.44) if facing[1] > -0.45 else (0.91, 0.50, 0.30)
        elif layer == 14:
            hue = (0.59, 0.76, 0.83)
        elif layer == 5:
            hue = (0.14, 0.23, 0.36)
        else:
            hue = (0.65, 0.70, 0.84)

        strength = np.clip(0.16 + col[0].mean() * 1.14, 0.23, 1.0)
        if layer in (1, 2):
            strength = 0.90
        if layer == 0 and col[0, 2] > 0.5:
            strength = 0.83
        col[:] = np.array(hue) * strength
        if abs(facing[1]) < 0.36:
            span = np.ptp(p[:, 1])
            if span > 0.55:
                v = (p[:, 1] - y) / span
                col *= (0.81 - v * 0.44)[:, None]
            if facing[0] < -0.35 and 6.45 < y < 10.4:
                col[:] = np.minimum(1, col * (1.35, 0.82, 0.91))
        if layer == 14 and facing[0] < -0.5:
            col[:] *= (1.26, 1.12, 0.81)
        uv[:] = (-1, 0)
        if layer == 15 and abs(y - 10.045) < 0.003 and abs(facing[1]) < 0.1 and facing[0] < -0.6:
            uv[:] = (-3, 0)
            col[:] = (0.21, 0.79, 0.80)
        m.layer[start:offset] = [21] * len(p)


def lookout(m, width, y, depth, lamps):
    half = width / 2
    if m.q:
        m.box(-half, y, -0.04, half, y + 0.16, depth, "paint", "slate", 0.022, "b")
        m.box(-half, y + 0.86, depth - 0.08, half, y + 0.95, depth, "paint", "pale", 0)
        m.box(-half, y + 0.43, depth - 0.06, half, y + 0.48, depth, "paint", "steel", 0)
        for u in np.linspace(-half + 0.045, half - 0.045, 5 if m.q >= 3 else 4):
            m.box(u - 0.038, y + 0.16, depth - 0.09, u + 0.038, y + 0.86, depth, "paint", "grey", 0, "td")
        if m.q >= 3:
            for u in (-half + 0.05, half - 0.05):
                m.box(u - 0.045, y + 0.86, 0, u + 0.045, y + 0.95, depth - 0.08, "paint", "grey", 0, "bf")
                if y > 15:
                    m.bar((u, y - 0.42, 0), (u, y, depth - 0.15), 0.13, 0.13, "paint", "steel", 0.01, "td")
        beacon(m, (-half + 0.28, y + 0.078, depth + 0.012), (half - 0.28, y + 0.078, depth + 0.012), 0.072, lamps)


def crown(m):
    ice, amber = (0.13, 0.75, 1.0), (1.0, 0.63, 0.29)
    with m.at(-4.4, 0, -0.5, yaw=-90):
        lookout(m, 4.42, 14.67, 0.61, ice)
        if m.q:
            m.box(-2.23, 16.40, 0, 2.23, 16.57, 0.58, "paint", "grey", 0.02, "b")
            beacon(m, (-1.91, 16.39, 0.49), (0.85, 16.39, 0.49), 0.12, amber, (0, -1, 0))

    with m.at(0.2, 0, 0.1):
        if not m.q:
            prism(m, octagon(9.4, 6.8, 1.05), 17.6, 21.6, "concrete", "slate", False, True)
        else:
            prism(m, octagon(9.75, 7.12, 1.04), 17.6, 18.09, "plates", "slate", True, True)
            prism(m, octagon(8.72, 6.12, 0.77), 18.09, 21.02, "plaster", "plum", False, False)
            prism(m, octagon(9.67, 7.08, 1.01), 21.02, 21.6, "concrete", "grey", True, True)
            if m.q >= 3:
                prism(m, octagon(9.55, 6.99, 1.03), 17.48, 17.6, "paint", "steel", False, True)
                prism(m, octagon(9.78, 7.19, 1.05), 21.26, 21.42, "paint", "plum", False, True)
            for z in (-2.65, 2.65):
                m.light((0, 17.45, z), "warm", 9.4 / 3, 0.2, 0.8)

        for k in range(4):
            half, reach = ((3.4, 3.4) if k % 2 == 0 else (2.08, 4.7))
            face = reach - 0.34 if m.q else reach
            top = 20.61
            light = amber if k in (0, 3) else ice
            with m.at(yaw=90 * k):
                with m.at(0, 0, face):
                    names = (("win1", "win12", "win4", "win6", "win0", "win14"), ("win10", "win8", "win0"), ("win14", "win3", "win1", "win4", "win5", "win0"), ("win12", "win4", "win5", "win11"))[k]
                    step = (2 * half - 0.44) / len(names)
                    for i, name in enumerate(names):
                        u = -half + 0.22 + i * step
                        m.pic([(u, 18.81, 0.013), (u + step, 18.81, 0.013), (u + step, top, 0.013), (u, top, 0.013)], name)
                        if i and m.q:
                            m.box(u - 0.045, 18.77, 0.012, u + 0.045, top + 0.06, 0.14, "paint", "pale", 0.01 if k in (0, 3) else 0, "btd")
                    if not m.q:
                        continue
                    m.box(-half, 18.56, 0, half, 18.81, 0.30, "paint", "slate", 0.018, "b")
                    m.box(-half, top, 0, half, 21.02, 0.31, "paint", "steel", 0, "bt")
                    for u in (-half + 0.1, half - 0.1):
                        m.box(u - 0.12, 18.09, 0, u + 0.12, 21.02, 0.35, "paint", "grey", 0.02, "btd")
                    if k in (0, 3):
                        lookout(m, 2 * half + 0.17, 18.09, 0.83, ice if k == 0 else amber)
                    if m.q >= 3:
                        m.box(-half, 20.68, 0.31, half, 20.89, 0.62, "paint", "grey", 0.014, "b")
                        beacon(m, (-half + 0.32, 20.674, 0.54), (half - 0.32, 20.674, 0.54), 0.12, light, (0, -1, 0))
                    for i in (-1, 1):
                        u = half * i * 0.52
                        y = 17.47 if m.q >= 3 else 17.59
                        m.box(u - 0.77, y - 0.13, 0.02, u + 0.77, y + 0.04, 0.42, "paint", "steel", 0.02, "t")
                        beacon(m, (u - 0.61, y - 0.14, 0.22), (u + 0.61, y - 0.14, 0.22), 0.20, light, (0, -1, 0))
                    beacon(m, (-half, 21.52, 0.49), (half, 21.52, 0.49), 0.086, ice)
        with m.at(-1.4, 0, 0):
            prism(m, octagon(4.6, 4.2, 0.9), 21.6, 24.0, "plaster", "plum", m.q > 0, False)
            if m.q:
                prism(m, octagon(4.87, 4.48, 0.89), 23.87, 24.10, "paint", "grey", True, True)
                with m.at(yaw=-90):
                    m.box(-1.12, 22.15, 2.30, 1.12, 23.52, 2.56, "vents", "steel", 0.03, "b")
                    for i in range(5 if m.q >= 3 else 3):
                        v = 22.30 + i * (0.24 if m.q >= 3 else 0.44)
                        m.box(-1.07, v, 2.55, 1.07, v + 0.096, 2.73, "paint", "grey", 0, "b")
                    beacon(m, (-0.94, 23.68, 2.32), (-0.15, 23.68, 2.32), 0.094, amber)


def seam(m):
    parts = ((0.9, 0.9, 10.8, 9.4, 1.6, 5.7, 9.9, "teal"), (-0.7, -0.5, 7.4, 7.4, 1.4, 10.9, 17.1, "teal"), (0.2, 0.1, 9.4, 6.8, 1.5, 18.1, 21.1, "teal"), (-0.6, -0.6, 8.0, 8.0, 1.3, 0.5, 4.7, "teal"))

    for x, z, w, d, c, y0, y1, col in parts:
        cx, cz = x + w / 2 - c / 2, z + d / 2 - c / 2

        with m.at(cx, 0, cz, yaw=45):
            if m.q >= 1:
                m.box(-0.30, y0, 0, 0.30, y1, 0.12, "paint", "dark", 0.03, "b")

            m.strip((0, y0 + 0.2, 0.12 if m.q else 0.02), (0, y1 - 0.2, 0.12 if m.q else 0.02), 0.24, col, lift=0.01)

        m.light((cx + 0.3, (y0 + y1) / 2, cz + 0.3), col, 0.3, y1 - y0, 0.7)


@piece("block_out_8", far=True, group="landmark", note="overhanging block 8 x 8 x 3.6 for the upper storeys, sealed, lights underneath")
def overhang(m):
    block(m, 8, 8, 0, 3.6, 1.2, MATS["_plum"], [
        (0, 4.0, [(-2.6, 1.0, 5.2, 1.4, ("win5", "win2", "win3"))]),
        (1, 4.0, [(-2.4, 0.95, 1.6, 1.6, ("win1",)), (0.8, 0.95, 1.6, 1.6, ("win4",))]),
        (2, 4.0, [(-2.4, 0.95, 1.6, 1.6, ("win10",)), (0.8, 0.95, 1.6, 1.6, ("win11",))]),
        (3, 4.0, [(-2.6, 1.0, 5.2, 1.4, ("win0", "win9", "win1"))]),
    ])
    m.solid(-4, 0, -4, 4, 3.6, 4)


def fields(m, span, h, items, name, col):
    rows = sorted({(wy, wh) for _, wy, _, wh, _ in items})
    y0, y1 = 0.78, h - 0.52
    busy = sorted((wx - 0.42, wx + ww + 0.36) for wx, _, ww, _, _ in items)
    x = -span

    for a, b in busy + [(span, span)]:
        if a - x > 0.42:
            m.slab(cutrect(x, y0, a - x, y1 - y0, min(0.28, (a - x) * 0.3)), D, D + 0.07, name, col, b=0.02)

            if m.q >= 3 and a - x > 0.8:
                m.bolts([(u, v, D + 0.07) for u in (x + 0.12, a - 0.12) for v in (y0 + 0.40, y1 - 0.40)], 0.03, 0.018, col=col)

        x = max(x, b)

    for wx, wy, ww, wh, _ in items:
        for v0, v1 in ((y0, wy - 0.46), (wy + wh + 0.30, y1)):
            clear = all((o[0], o[1]) == (wx, wy) or o[0] + o[2] < wx - 0.2 or o[0] > wx + ww + 0.2 or o[1] + o[3] < v0 - 0.2 or o[1] > v1 + 0.2 for o in items)

            if v1 - v0 > 0.34 and clear:
                m.slab(cutrect(wx - 0.17, v0, ww + 0.34, v1 - v0, 0.14), D, D + 0.06, name, col, b=0.018)
