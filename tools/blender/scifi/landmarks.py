import math

import sf
from sf import add, bar, bx, cyl, flat, glow, group, hazard, hcyl, lathe, shift, sweep, turn

k = sf.k

SEG = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
}


def digits(text, h, at, color, depth=0.03, plane="front"):
    x0, y0, z0 = at
    w = h * 0.55
    t = h * 0.14
    gap = w * 0.45
    total = len(text) * w + (len(text) - 1) * gap
    out = []

    for i, ch in enumerate(text):
        ox = -total / 2 + i * (w + gap)
        rects = {
            "a": (ox, h - t, w, t), "g": (ox, h / 2 - t / 2, w, t), "d": (ox, 0, w, t),
            "f": (ox, h / 2, t, h / 2), "b": (ox + w - t, h / 2, t, h / 2),
            "e": (ox, 0, t, h / 2), "c": (ox + w - t, 0, t, h / 2),
        }

        for s in SEG[ch]:
            u, v, sw, sh = rects[s]

            if plane == "front":
                out.append(k.box("dg", (sw, depth, sh), (x0 + u + sw / 2, y0, z0 + v), sf.c(color)))
            else:
                out.append(k.box("dg", (sw, sh, depth), (x0 + u + sw / 2, y0 + v + sh / 2 - h / 2, z0), sf.c(color)))

    return add(out)


def octagon(r_flat, h, at, color, top=None):
    r = r_flat / math.cos(math.pi / 8)

    return cyl(r, h, at, color, 8, top=top, rot=22.5)


def pad():
    sf.setup(11)
    R = 11.0
    H = 0.45
    octagon(R, H - 0.1, (0, 0, 0), "sf_conc_dark")
    octagon(R - 0.25, 0.1, (0, 0, H - 0.1), "sf_conc")
    rr = R / math.cos(math.pi / 8)

    for i in range(8):
        a = math.radians(22.5 + 45 * i + 22.5)
        side = 2 * R * math.tan(math.pi / 8)
        ob = group(lambda: hazard(side * 0.9, 0.18, (0, 0, 0.08), 0.03, 0.35))
        turn(ob, math.degrees(a) + 90)
        shift(ob, math.cos(a) * (R + 0.01), math.sin(a) * (R + 0.01), 0)
        ca = math.radians(45 * i + 22.5)
        cx, cy = math.cos(ca) * (rr - 0.5), math.sin(ca) * (rr - 0.5)
        cyl(0.18, 0.1, (cx, cy, H), "sf_graphite", 8)
        cyl(0.12, 0.06, (cx, cy, H + 0.1), "sf_glow_c", 8)

    ring_r = 7.4

    for i in range(16):
        a0 = 2 * math.pi * i / 16
        a1 = 2 * math.pi * (i + 1) / 16
        pts = [(math.cos(a0) * ring_r, math.sin(a0) * ring_r), (math.cos(a1) * ring_r, math.sin(a1) * ring_r), (math.cos(a1) * (ring_r + 0.4), math.sin(a1) * (ring_r + 0.4)), (math.cos(a0) * (ring_r + 0.4), math.sin(a0) * (ring_r + 0.4))]
        sweep(pts, 0.015, (0, 0, H), "sf_glow_c" if i % 2 == 0 else "sf_yellow", axis="z")

    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        ob = group(lambda: flat((0.4, 2.2, 0.015), (0, -(ring_r - 2.6), H), "sf_white"))
        turn(ob, math.degrees(a))

    digits("01", 2.6, (0, -3.6, H), "sf_white", 0.015, plane="top")

    for sx in (-1, 1):
        flat((3.2, 0.5, 0.015), (sx * 3.2, 0, H), "sf_white")

    for i in range(4):
        a = i * math.pi / 2 + math.pi / 8
        gx, gy = math.cos(a) * (R - 1.4), math.sin(a) * (R - 1.4)
        ob = group(lambda: (flat((1.2, 0.6, 0.02), (0, 0, H), "sf_vent_dark"), flat((1.3, 0.7, 0.012), (0, 0, H - 0.002), "sf_graphite")))
        turn(ob, math.degrees(a) + 90)
        shift(ob, gx, gy, 0)

    for sy in (-1, 1):
        ramp = sweep([(0, 0), (1.6, 0), (0, H)], 3.2, (0, 0, 0), "sf_conc_dark", axis="y")
        k.rotate(ramp, 90 if sy > 0 else -90)
        k.move(ramp, 0, sy * (R - 0.02), 0)

    return sf.finish("pad", 4000, building=True, ao_dist=2.0, ao_strength=0.4, cull=False)


def dropship():
    sf.setup(12)
    side = [(-8.6, 3.0), (-7.3, 2.15), (-5.0, 1.75), (7.0, 1.75), (8.4, 2.2), (8.4, 4.7), (6.0, 5.15), (-3.2, 5.15), (-5.6, 4.45), (-8.1, 3.6)]
    hull = sweep(side, 4.2, (0, 0, 0), "sf_white", axis="y")
    k.rotate(hull, 90)
    k.chamfer(hull, 0.12)
    k.paint(hull, sf.c("sf_grey_dark"), lambda cc, n, i: n.z < -0.5)
    spine = sweep([(-3.0, 5.1), (6.2, 5.1), (5.6, 5.75), (-1.8, 5.75)], 1.8, (0, 0, 0), "sf_grey", axis="y")
    k.rotate(spine, 90)
    ang = math.degrees(math.atan2(0.85, 2.5))

    for sx, w in ((0, 3.0),):
        g = k.box("gl", (w, 2.5, 0.06), (0, 0, 0), sf.c("sf_glass"))
        k.rotate(g, ang, "X")
        k.move(g, sx, -6.85, 4.02)
        add(g)
        fr = k.box("glf", (0.12, 2.6, 0.1), (0, 0, 0), sf.c("sf_graphite"))
        k.rotate(fr, ang, "X")
        k.move(fr, 0, -6.85, 4.04)
        add(fr)

    for sx in (-1, 1):
        flat((0.05, 1.8, 0.7), (sx * 2.11, -6.9, 2.75), "sf_glass")
        flat((0.06, 13.0, 0.32), (sx * 2.12, 0.6, 3.05), "sf_orange")
        flat((0.06, 13.0, 0.08), (sx * 2.13, 0.6, 2.95), "sf_graphite")
        flat((0.05, 2.6, 1.9), (sx * 2.11, -1.6, 2.0), "sf_grey_dark")
        flat((0.05, 0.08, 1.9), (sx * 2.12, -1.6, 2.0), "sf_void")
        digits("07", 0.8, (sx * 2.14, 2.6, 3.55), "sf_graphite", 0.03)
        wing = sweep([(sx * x, y) for x, y in ((2.0, 0.4), (6.6, 4.2), (6.9, 6.0), (2.0, 6.2))], 0.32, (0, 0, 2.25), "sf_white", axis="z")

        k.paint(wing, sf.c("sf_grey_dark"), lambda cc, n, i: n.z < -0.5)
        flat((0.6, 1.4, 0.06), (sx * 6.5, 5.1, 2.57), "sf_orange")
        fin = sweep([(4.2, 0), (6.1, 0), (6.4, 1.2), (5.2, 1.2)], 0.18, (0, 0, 0), "sf_grey", axis="y")
        k.rotate(fin, 90)
        k.move(fin, sx * 6.75, 0, 2.55)
        cyl(0.1, 0.12, (sx * 6.75, 4.6, 3.75), "sf_glow_r" if sx < 0 else "sf_glow_g", 6)
        hcyl(1.0, 4.4, (sx * 3.0, 6.3, 3.3), "sf_grey", 12, axis="Y")
        hcyl(1.08, 0.5, (sx * 3.0, 4.4, 3.3), "sf_graphite", 12, axis="Y")
        hcyl(1.12, 0.35, (sx * 3.0, 8.45, 3.3), "sf_graphite", 12, axis="Y")
        hcyl(0.78, 0.06, (sx * 3.0, 8.65, 3.3), "sf_void", 12, axis="Y")
        hcyl(0.45, 0.05, (sx * 3.0, 8.68, 3.3), "sf_glow_a", 8, axis="Y")
        hcyl(0.7, 0.3, (sx * 3.0, 4.0, 3.3), "sf_void", 12, axis="Y")
        bar((sx * 2.0, 5.5, 3.3), (sx * 2.2, 5.5, 3.3), 0.4, "sf_graphite", 6)

        for fy, fx, top in ((-4.0, 1.6, 1.9), (5.0, 2.2, 1.9)):
            bar((sx * (fx - 0.3), fy, top), (sx * fx, fy, 0.18), 0.13, "sf_steel_dark", 6)
            bar((sx * (fx - 0.2), fy, 1.2), (sx * (fx - 0.05), fy, 0.6), 0.2, "sf_steel", 8)
            bar((sx * (fx - 0.6), fy - 0.6, top), (sx * fx, fy, 0.5), 0.07, "sf_steel_dark", 4)
            cyl(0.5, 0.16, (sx * fx, fy, 0), "sf_graphite", 10)
            flat((0.8, 0.3, 0.3), (sx * (fx - 0.3), fy, 1.65), "sf_yellow")

    tail = sweep([(4.2, 5.1), (8.1, 5.1), (8.6, 7.6), (7.3, 7.6)], 0.28, (0, 0, 0), "sf_white", axis="y")
    k.rotate(tail, 90)
    flat((0.3, 1.3, 0.35), (0, 7.9, 7.25), "sf_orange")
    cyl(0.08, 0.1, (0, 8.6, 7.6), "sf_glow_r", 6)
    flat((3.0, 0.08, 2.4), (0, 8.42, 2.05), "sf_void")
    ramp_len = 3.6
    drop = 2.15
    ang = math.degrees(math.atan2(drop, ramp_len))
    rp = k.box("ramp", (3.0, math.hypot(ramp_len, drop), 0.14), (0, 0, 0), sf.c("sf_grey_dark"))
    k.move(rp, 0, math.hypot(ramp_len, drop) / 2, -0.14)
    k.rotate(rp, -ang, "X")
    k.move(rp, 0, 8.4, drop)
    add(rp)

    for sx in (-1, 1):
        bar((sx * 1.45, 8.4, drop), (sx * 1.45, 8.4 + ramp_len, 0.05), 0.07, "sf_yellow", 4)

    for i in range(4):
        flat((2.6, 0.1, 0.04), (0, 9.0 + i * 0.75, drop - (i + 0.8) * 0.75 * drop / ramp_len + 0.02), "sf_graphite")

    bar((0.6, 1.0, 5.75), (0.6, 1.0, 6.9), 0.04, "sf_steel_dark", 4)
    bar((-0.5, 3.0, 5.75), (-0.5, 3.0, 6.4), 0.03, "sf_steel_dark", 4)
    bx((0.9, 1.2, 0.35), (0, -1.6, 5.75), "sf_grey_dark", 0.05)
    sf.grille(1.4, 0.5, (0, 5.2, 4.8))

    for sx in (-1, 1):
        sf.grille(0.9, 0.45, (sx * 2.12, 1.0, 4.1))

    for i in range(3):
        flat((0.06, 0.06, 0.06), (0, -2 + i * 2.5, 5.76), "sf_glow_a")

    for sx in (-1, 1):
        flat((0.05, 3.0, 0.9), (sx * 2.12, 3.6, 3.7), "sf_white_dark")
        flat((0.05, 1.4, 0.5), (sx * 2.12, -3.8, 3.9), "sf_white_dark")
        bx((0.35, 0.6, 0.35), (sx * 1.7, -7.2, 2.6), "sf_grey_dark", 0.03)
        flat((0.04, 0.3, 0.12), (sx * 1.89, -7.2, 2.7), "sf_void")
        flat((0.05, 0.6, 0.06), (sx * 2.13, -5.3, 4.2), "sf_glow_c")
        cyl(0.12, 0.06, (sx * 1.2, -5.5, 1.72), "sf_glow_a", 6)
        k.rotate(sf.parts[-1], 180, "X", (sx * 1.2, -5.5, 1.75))

    bx((1.6, 2.4, 0.4), (0, 2.5, 1.38), "sf_grey_dark", 0.05)
    cyl(0.35, 0.3, (0, -6.2, 1.62), "sf_graphite", 8)
    hazard(1.0, 0.25, (0, 8.37, 4.5), 0.02, 0.2)

    return sf.finish("dropship", 12000, building=True, ao_dist=2.5, ao_strength=0.45)


def arch(r0, r1, w_half, z0, n=10):
    outer = []
    inner = []

    for i in range(n + 1):
        t = i / n
        x = -w_half + 2 * w_half * t
        outer.append((x, z0 + r1 * math.sqrt(max(0.0, 1 - (x / w_half) ** 2))))

    pts = outer + [(w_half - 0.01, z0 - 0.3)] + [(-w_half + 0.01, z0 - 0.3)]
    pts = [(-w_half, z0 - 0.3)] + outer + [(w_half, z0 - 0.3)]

    return pts


def hangar():
    sf.setup(13)
    W, D, Hw, Rr = 24.0, 20.0, 8.0, 3.4
    flat((W + 0.6, D + 0.6, 0.2), (0, 0, 0), "sf_conc_dark")
    flat((W - 0.4, D - 0.4, 0.04), (0, 0, 0.2), "sf_conc")

    for sx in (-1, 1):
        flat((0.4, D, Hw), (sx * (W / 2 - 0.2), 0, 0.2), "sf_grey")
        flat((0.5, D + 0.1, 1.0), (sx * (W / 2 - 0.15), 0, 0.2), "sf_graphite")
        flat((0.06, D - 0.6, 0.07), (sx * (W / 2 + 0.03), 0, 1.3), "sf_glow_c")
        flat((0.44, D + 0.05, 0.9), (sx * (W / 2 - 0.18), 0, 3.9), "sf_white_dark")

        for i in range(6):
            y = -D / 2 + 0.25 + i * (D - 0.5) / 5
            bx((0.45, 0.45, Hw + 0.2), (sx * (W / 2 + 0.1), y, 0.2), "sf_graphite", 0.04)
            flat((0.05, 0.12, Hw - 2.0), (sx * (W / 2 + 0.34), y, 1.2), "sf_glow_c")

        for i in range(5):
            y = -D / 2 + 2.25 + i * 3.95
            win = group(lambda: sf.window(2.6, 0.9, (0, 0, 0)))
            turn(win, 90 * sx)
            shift(win, sx * (W / 2 + 0.1), y, 5.8)

        dr = group(lambda: sf.door(1.6, 2.4, (0, 0, 0.2)))
        turn(dr, 90 * sx)
        shift(dr, sx * (W / 2 + 0.1), 6.5 * sx, 0)
        flat((0.12, 3.0, 0.2), (sx * (W / 2 + 0.06), 0, 7.4), "sf_glow_c")

    flat((W - 0.8, 0.4, Hw), (0, D / 2 - 0.2, 0.2), "sf_grey")
    flat((W - 0.8, 0.5, 1.0), (0, D / 2 - 0.15, 0.2), "sf_graphite")
    flat((W - 1.6, 0.06, 0.07), (0, D / 2 + 0.03, 1.3), "sf_glow_c")
    sf.grille(3.0, 2.0, (-6, D / 2 + 0.02, 4.5))
    sf.grille(3.0, 2.0, (6, D / 2 + 0.02, 4.5))
    sf.ladder(Hw + 0.4, (8.6, D / 2 + 0.3, 0.2))
    dr = group(lambda: sf.door(1.6, 2.4, (0, 0, 0.2)))
    turn(dr, 180)
    shift(dr, 0, D / 2 + 0.1, 0)
    pts = arch(0, Rr, W / 2 + 0.5, Hw + 0.2)
    roof_out = sweep(pts, D + 0.8, (0, 0, 0), "sf_white_dark", axis="y")

    for i in range(7):
        y = -D / 2 + 0.2 + i * (D - 0.4) / 6
        sweep([(x, z + 0.05) for x, z in pts], 0.22, (0, y, 0.0), "sf_grey_dark", axis="y")

    sweep([(x * 0.99, z) for x, z in pts], 0.1, (0, -D / 2 - 0.45, 0), "sf_white", axis="y")

    door_w = 18.0
    pil = (W - door_w) / 2
    fy = -D / 2

    for sx in (-1, 1):
        px = sx * (door_w / 2 + pil / 2)
        bx((pil, 0.8, Hw), (px, fy + 0.2, 0.2), "sf_white", 0.05)
        bx((pil + 0.1, 0.9, 1.0), (px, fy + 0.2, 0.2), "sf_graphite", 0.04)
        flat((0.12, 0.06, Hw - 2.4), (px - sx * pil * 0.25, fy - 0.22, 1.4), "sf_glow_c")
        flat((pil * 0.6, 0.06, 0.6), (px + sx * 0.3, fy - 0.22, 3.0), "sf_graphite")
        flat((pil * 0.5, 0.07, 0.42), (px + sx * 0.3, fy - 0.24, 3.09), "sf_glow_m")
        hz = group(lambda: hazard(Hw - 1.4, 0.35, (0, 0, 0), 0.03, 0.4))

        for p in hz:
            k.rotate(p, 90, "Y")

        shift(hz, sx * (door_w / 2 + 0.02) + (0 if sx > 0 else -0.35), fy - 0.21, 1.3 + (Hw - 1.4) / 2)
        flat((0.6, 0.1, 0.6), (px, fy - 0.22, 5.4), "sf_graphite")
        glow((0.4, 0.04, 0.4), (px, fy - 0.28, 5.5), "sf_glow_a")

    bx((W + 0.2, 1.0, 1.2), (0, fy + 0.2, Hw - 0.4), "sf_grey_dark", 0.05)
    hazard(door_w - 0.2, 0.3, (0, fy - 0.32, Hw - 0.15), 0.03, 0.45)
    glow((door_w - 1, 0.06, 0.08), (0, fy - 0.33, Hw - 0.35), "sf_glow_c")
    digits("02", 2.2, (0, fy - 0.53, Hw + 0.9), "sf_graphite", 0.06)
    flat((door_w, 0.6, 0.1), (0, fy + 0.2, 0.2), "sf_graphite")

    for sx in (-1, 1):
        flat((0.3, 0.6, Hw - 1.0), (sx * (door_w / 2 - 0.4), fy + 0.6, 0.25), "sf_graphite")

    for i in range(3):
        y = -D / 2 + 5 + i * 5
        flat((W - 2, 0.15, 0.25), (0, y, Hw + 1.6), "sf_graphite")
        glow((W - 6, 0.12, 0.06), (0, y, Hw + 1.54), "sf_glow_a")

        for sx in (-1, 1):
            bar((sx * (W / 2 - 0.5), y, Hw - 0.5), (sx * (W / 2 - 4.5), y, Hw + 2.0), 0.1, "sf_steel_dark", 4)

    for i in range(4):
        y = -D / 2 + 3 + i * 4.6
        flat((W - 1.2, 0.12, 0.012), (0, y, 0.24), "sf_glow_c")

    for sx in (-1, 1):
        flat((0.18, D - 2, 0.012), (sx * 7.5, 0.5, 0.24), "sf_yellow")

    for x in (-6, 0, 6):
        bx((1.4, 1.2, 0.8), (x, D / 2 + 1.0, Hw + 0.2 + Rr * math.sqrt(max(0, 1 - (x / (W / 2 + 0.5)) ** 2)) - 0.3), "sf_grey", 0.05)

    bx((2.2, 1.4, 1.6), (W / 2 - 3, D / 2 - 1.2, 0.24), "sf_grey", 0.05)
    sf.grille(1.4, 0.8, (W / 2 - 3, D / 2 - 1.92, 0.6))
    bx((3.2, 1.0, 0.9), (-W / 2 + 3.5, D / 2 - 1.2, 0.24), "sf_orange", 0.04)
    bx((3.2, 1.0, 0.1), (-W / 2 + 3.5, D / 2 - 1.2, 1.14), "sf_graphite", 0.0)

    return sf.finish("hangar", 12000, building=True, ao_dist=3.0, ao_strength=0.45)


def ops():
    sf.setup(14)
    W, D = 10.0, 8.0
    flat((W + 0.8, D + 0.8, 0.3), (0, 0, 0), "sf_conc_dark")
    bx((W, D, 3.2), (0, 0, 0.3), "sf_grey", 0.04)
    bx((W + 0.2, D + 0.2, 0.25), (0, 0, 3.5), "sf_graphite", 0.03)

    for sy in (-1, 1):
        flat((W + 0.1, 0.05, 0.06), (0, sy * (D / 2 + 0.11), 3.59), "sf_glow_c")

    for sx in (-1, 1):
        flat((0.05, D + 0.1, 0.06), (sx * (W / 2 + 0.11), 0, 3.59), "sf_glow_c")
    bx((W, D, 3.0), (0, 0, 3.75), "sf_white", 0.04)
    bx((W + 0.3, D + 0.3, 0.3), (0, 0, 6.75), "sf_grey_dark", 0.04)

    for face, ln in ((0, W), (90, D), (180, W), (270, D)):
        g = []
        start = len(sf.parts)
        n = int(ln / 3.2)

        for i in range(n):
            x = -ln / 2 + ln * (i + 0.5) / n
            sf.window(1.8, 1.1, (x, 0, 4.7))

            if face != 0 or i not in (n // 2,):
                sf.window(1.2, 0.8, (x, 0, 1.8))

        if face == 0:
            sf.door(1.4, 2.3, (0, 0, 0.3))
            bx((2.6, 1.3, 0.2), (0, -0.6, 2.8), "sf_grey_dark", 0.03)
            glow((1.6, 0.05, 0.05), (0, -1.26, 2.82), "sf_glow_a")
            flat((1.6, 0.1, 1.0), (2.6, -0.05, 1.2), "sf_graphite")
            flat((1.4, 0.04, 0.8), (2.6, -0.11, 1.3), "sf_glow_c")

            for j, (lw, lz) in enumerate(((1.0, 1.95), (0.7, 1.8), (1.1, 1.62), (0.5, 1.48))):
                flat((lw, 0.03, 0.05), (2.0 + lw / 2, -0.135, lz), "sf_holo_line")

        if face == 180:
            sf.grille(2.0, 1.2, (-2.5, 0, 0.9))
            sf.ladder(6.9, (3.6, -0.3, 0.3))

        for sx in (-1, 1):
            bx((0.3, 0.3, 6.6), (sx * (ln / 2 - 0.05), -0.12, 0.3), "sf_grey_dark", 0.03)

        g = sf.parts[start:]
        shift(g, 0, -(D if face in (0, 180) else W) / 2 - 0.1, 0)
        turn(g, face)

    bx((7.0, 6.0, 0.3), (0, 0, 7.05), "sf_grey_dark", 0.04)
    cw, cd, ch = 6.4, 5.4, 2.6
    z0 = 7.35
    flat((cw, cd, 0.7), (0, 0, z0), "sf_white")

    for face, ln, half in ((0, cw, cd / 2), (90, cd, cw / 2), (180, cw, cd / 2), (270, cd, cw / 2)):
        start = len(sf.parts)
        tilt = 14
        g = k.box("cg", (ln - 0.3, 0.06, ch - 0.7), (0, 0, 0), sf.c("sf_glass"))
        k.rotate(g, tilt, "X")
        k.move(g, 0, -half + 0.05, z0 + 0.7)
        add(g)
        n = int(ln / 1.5)

        for i in range(n + 1):
            x = -ln / 2 + 0.15 + (ln - 0.3) * i / n
            m = k.box("cm", (0.1, 0.12, ch - 0.6), (0, 0, 0), sf.c("sf_graphite"))
            k.rotate(m, tilt, "X")
            k.move(m, x, -half + 0.02, z0 + 0.68)
            add(m)

        turn(sf.parts[start:], face)

    flat((cw + 1.2, cd + 1.2, 0.3), (0, 0, z0 + ch), "sf_grey_dark")
    flat((cw + 1.3, cd + 1.3, 0.08), (0, 0, z0 + ch + 0.3), "sf_graphite")
    glow((cw + 1.0, 0.05, 0.05), (0, -(cd + 1.2) / 2 - 0.01, z0 + ch + 0.05), "sf_glow_c")
    bx((1.6, 1.2, 0.8), (1.6, 1.2, z0 + ch + 0.3), "sf_grey", 0.04)
    sf.grille(1.0, 0.4, (1.6, 0.58, z0 + ch + 0.45))
    bar((-1.8, -1.0, z0 + ch + 0.3), (-1.8, -1.0, z0 + ch + 4.0), 0.06, "sf_steel_dark", 4)
    bar((-1.8, -1.0, z0 + ch + 2.5), (-0.8, -1.0, z0 + ch + 2.5), 0.03, "sf_steel_dark", 4)
    cyl(0.1, 0.15, (-1.8, -1.0, z0 + ch + 4.0), "sf_glow_r", 6)

    for sx in (-1, 1):
        bx((0.9, 0.5, 0.6), (sx * 3.0, -D / 2 - 0.25, 3.9), "sf_white_dark", 0.03)
        sf.grille(0.6, 0.35, (sx * 3.0, -D / 2 - 0.52, 4.0), "sf_vent_dark")

    bar((W / 2 + 0.15, 1.5, 0.3), (W / 2 + 0.15, 1.5, 6.9), 0.08, "sf_steel_dark", 6)
    bar((W / 2 + 0.15, -1.0, 0.3), (W / 2 + 0.15, -1.0, 6.9), 0.05, "sf_yellow", 6)
    bx((1.0, 0.25, 0.25), (W / 2 + 0.15, 0, 6.3), "sf_graphite", 0.0)
    digits("03", 1.1, (-2.8, -D / 2 - 0.02, 5.75 - 0.05 + 0.0), "sf_orange", 0.03)

    return sf.finish("ops", 9000, building=True, ao_dist=2.5, ao_strength=0.45)


def reactor():
    sf.setup(15)
    octagon(5.6, 1.1, (0, 0, 0), "sf_conc_dark")
    octagon(5.7, 0.12, (0, 0, 1.1), "sf_conc")
    R = 4.2
    H = 10.0
    n = 16
    cyl(R, H, (0, 0, 1.2), "sf_white", n)

    for z in (1.2, 4.6, 8.0):
        cyl(R + 0.12, 0.45, (0, 0, z), "sf_grey_dark", n)

    rf = R * math.cos(math.pi / n)

    for i in range(n):
        a = 2 * math.pi * i / n

        if i % 2 == 0:
            g = k.beveled_box("rb", (0.35, 0.25, H), (0, 0, 0), sf.c("sf_grey"), 0.03)
            k.rotate(g, math.degrees(a) + 90)
            k.move(g, math.cos(a) * (rf + 0.1), math.sin(a) * (rf + 0.1), 1.2)
        else:
            g = k.box("sl", (0.32, 0.08, 1.6), (0, 0, 0), sf.c("sf_glow_c"))
            k.rotate(g, math.degrees(a) + 90)
            k.move(g, math.cos(a) * (rf + 0.02), math.sin(a) * (rf + 0.02), 5.6)

        add(g)

    for i in range(n):
        mid = 2 * math.pi * i / n
        side = 2 * (R + 0.02) * math.sin(math.pi / n)
        ob = group(lambda: hazard(side, 0.5, (0, 0, 0), 0.02, 0.3))
        turn(ob, math.degrees(mid) + 90)
        shift(ob, math.cos(mid) * (R + 0.02) * math.cos(math.pi / n), math.sin(mid) * (R + 0.02) * math.cos(math.pi / n), 2.0)

    lathe([(R + 0.1, 0), (R + 0.1, 0.4), (R * 0.75, 1.6), (1.6, 2.2), (0, 2.2)], (0, 0, H + 1.2), "sf_grey_dark", n)
    cyl(1.3, 2.4, (0, 0, H + 3.2), "sf_steel", 12)
    cyl(1.45, 0.3, (0, 0, H + 5.4), "sf_graphite", 12)
    cyl(1.0, 0.1, (0, 0, H + 5.7), "sf_void", 12)
    for i in range(12):
        a0 = 2 * math.pi * i / 12
        a1 = 2 * math.pi * (i + 1) / 12
        rr = R * 0.97
        bar((math.cos(a0) * rr, math.sin(a0) * rr, H + 2.4), (math.cos(a1) * rr, math.sin(a1) * rr, H + 2.4), 0.04, "sf_yellow", 4)
        bar((math.cos(a0) * rr, math.sin(a0) * rr, H + 1.5), (math.cos(a0) * rr, math.sin(a0) * rr, H + 2.4), 0.04, "sf_yellow", 4)

    for ang in (0, 180):
        start = len(sf.parts)
        bx((2.4, 1.8, 3.2), (0, -R - 0.6, 1.2), "sf_grey", 0.04)
        sf.door(1.3, 2.3, (0, -R - 1.58, 1.2))
        glow((1.0, 0.05, 0.05), (0, -R - 1.55, 3.8), "sf_glow_c")
        turn(sf.parts[start:], ang)

    for ang in (90, 270):
        start = len(sf.parts)
        hcyl(0.45, 3.4, (0, -R - 1.7, 3.2), "sf_pipe", 10, axis="Y")
        hcyl(0.62, 0.35, (0, -R - 0.3, 3.2), "sf_graphite", 10, axis="Y")
        hcyl(0.45, 3.4, (0, -R - 3.4, 1.65), "sf_pipe", 10, axis="X")
        bar((0, -R - 3.4, 3.2), (0, -R - 3.4, 1.65), 0.45, "sf_pipe", 10)
        cyl(0.6, 0.5, (0, -R - 3.4, 2.6), "sf_red", 10)
        bar((0, -R - 3.4, 3.1), (0, -R - 3.4, 3.8), 0.06, "sf_steel_dark", 4)
        hcyl(0.35, 0.08, (0, -R - 3.4, 3.85), "sf_yellow", 10, axis="X")
        bx((0.8, 0.8, 1.2), (1.4, -R - 3.4, 0), "sf_conc_dark", 0.03)
        bx((0.8, 0.8, 1.2), (-1.4, -R - 3.4, 0), "sf_conc_dark", 0.03)
        turn(sf.parts[start:], ang)

    sf.ladder(H + 1.2, (0, 0, 1.2), 0)
    lad = sf.parts[-(2 + int((H + 1.2) / 0.3)):]
    turn(lad, 45)
    shift(lad, math.cos(math.radians(-45)) * (R + 0.35), math.sin(math.radians(-45)) * (R + 0.35), 0)

    return sf.finish("reactor", 10000, building=True, ao_dist=2.5, ao_strength=0.45)


def tanks():
    sf.setup(16)
    flat((14.0, 6.0, 0.35), (0, 0, 0), "sf_conc_dark")
    flat((13.6, 5.6, 0.06), (0, 0, 0.35), "sf_conc")
    xs = (-4.4, 0, 4.4)

    for i, x in enumerate(xs):
        col = "sf_white" if i != 1 else "sf_teal"
        cyl(2.0, 6.0, (x, 0, 0.41), col, 14)
        lathe([(2.0, 0), (1.7, 0.6), (0.9, 1.0), (0, 1.1)], (x, 0, 6.41), col, 14)
        cyl(2.06, 0.25, (x, 0, 1.2), "sf_grey_dark", 14)
        cyl(2.06, 0.25, (x, 0, 4.8), "sf_grey_dark", 14)
        cyl(0.4, 0.3, (x, 0, 7.45), "sf_graphite", 8)
        flat((1.6, 0.05, 0.9), (x, -2.02, 2.6), "sf_graphite")
        flat((0.14, 0.05, 2.6), (x + 1.0, -1.75, 1.6), "sf_graphite")
        flat((0.08, 0.06, 1.6 + i * 0.4), (x + 1.0, -1.79, 1.7), "sf_glow_c" if i != 1 else "sf_glow_m")
        digits(str(i + 4), 0.55, (x, -2.06, 2.78), "sf_white", 0.02)
        hazard(1.6, 0.2, (x, -2.04, 0.5), 0.02, 0.25)
        bar((x + 1.4, -1.4, 0.4), (x + 1.4, -1.4, 6.6), 0.03, "sf_steel_dark", 4)
        sf.ladder(6.3, (x - 1.42, -1.42, 0.4), -45)
        bar((x, -2.0, 1.0), (x, -2.9, 1.0), 0.22, "sf_pipe", 8)

    bar((-6.0, -2.9, 1.0), (6.0, -2.9, 1.0), 0.28, "sf_pipe", 8)

    for x in (-5.5, -1.5, 2.2, 5.5):
        bx((0.5, 0.6, 0.85), (x, -2.9, 0.0), "sf_conc_dark", 0.03)

    cyl(0.4, 0.6, (-1.5, -2.9, 1.3), "sf_red", 8)
    bar((-1.5, -2.9, 1.9), (-1.5, -2.9, 2.3), 0.05, "sf_steel_dark", 4)
    hcyl(0.3, 0.06, (-1.5, -2.9, 2.35), "sf_yellow", 8, axis="Y")

    for a, b in ((-4.4, 0), (0, 4.4)):
        flat((abs(b - a) - 3.0, 0.9, 0.08), ((a + b) / 2, 0, 7.4), "sf_vent_dark")

        for sy in (-1, 1):
            bar((a + 1.5, sy * 0.45, 8.4), (b - 1.5, sy * 0.45, 8.4), 0.03, "sf_yellow", 4)

            for px in (a + 1.5, (a + b) / 2, b - 1.5):
                bar((px, sy * 0.45, 7.45), (px, sy * 0.45, 8.4), 0.03, "sf_yellow", 4)

    return sf.finish("tanks", 8000, building=True, ao_dist=2.5, ao_strength=0.45)


def piperack():
    sf.setup(17)
    L = 14.0

    for i in range(4):
        x = -L / 2 + 0.3 + i * (L - 0.6) / 3

        for sy in (-1, 1):
            bx((0.3, 0.3, 5.0), (x, sy * 1.2, 0), "sf_grey_dark", 0.03)
            bx((0.6, 0.6, 0.3), (x, sy * 1.2, 0), "sf_conc_dark", 0.03)

        bx((0.3, 2.7, 0.3), (x, 0, 3.8), "sf_grey_dark", 0.03)
        bx((0.3, 2.7, 0.3), (x, 0, 4.7), "sf_grey_dark", 0.03)
        sy = 1 if i % 2 else -1
        bar((x, -1.2 * sy, 3.8), (x, 1.2 * sy, 0.8), 0.05, "sf_steel_dark", 4)

    for y, r, col, z in ((-0.85, 0.28, "sf_pipe", 4.38), (-0.2, 0.22, "sf_green", 4.32), (0.4, 0.3, "sf_white_dark", 4.4), (0.95, 0.16, "sf_red", 4.26), (-0.6, 0.2, "sf_copper", 5.2), (0.5, 0.24, "sf_pipe", 5.24)):
        hcyl(r, L + 0.6, (0, y, z), col, 8, axis="X")

        for i in range(3):
            hcyl(r * 1.3, 0.1, (-L / 2 + 2.5 + i * 4.5, y, z), "sf_steel_dark", 8, axis="X")

    flat((L, 0.6, 0.08), (0, 0, 3.6), "sf_steel_dark")

    for sy in (-0.3, 0.3):
        flat((L, 0.05, 0.12), (0, sy, 3.68), "sf_steel_dark")

    return sf.finish("piperack", 4000, building=True, ao_dist=1.5, ao_strength=0.35)


def habmod():
    sf.setup(18)
    L, R, zc = 10.0, 2.2, 2.85
    hcyl(R, L, (0, 0, zc), "sf_white", 14, axis="X")

    for x in (-L / 2 + 0.2, L / 2 - 0.2):
        hcyl(R + 0.12, 0.4, (x, 0, zc), "sf_grey_dark", 14, axis="X")

    for x in (-1.7, 1.7):
        hcyl(R + 0.06, 0.6, (x, 0, zc), "sf_teal", 14, axis="X")

    for x in (-3.0, 3.0):
        bx((0.7, 3.6, 0.9), (x, 0, 0), "sf_conc_dark", 0.04)
        bx((0.4, 3.2, 0.7), (x, 0, 0.9), "sf_grey_dark", 0.03)

    for sy in (-1, 1):
        for x in (-4.0, -2.4, 2.4, 4.0):
            w = 1.0
            g = k.box("hw", (w, 0.06, 0.75), (0, 0, 0), sf.c("sf_glass"))
            k.move(g, x, sy * (R + 0.01), zc + 0.3)
            add(g)
            fr = k.box("hwf", (w + 0.18, 0.1, 0.95), (0, 0, 0), sf.c("sf_graphite"))
            k.move(fr, x, sy * (R - 0.02), zc + 0.2)
            add(fr)

        glow((L - 1.0, 0.05, 0.06), (0, sy * (R * 0.72), zc - R * 0.69 - 0.05), "sf_glow_c")
        flat((L - 1.2, 0.1, 0.12), (0, sy * 1.35, zc + R * 0.79), "sf_graphite")
        bx((0.7, 0.35, 0.5), (0, sy * (R - 0.05), zc + 0.0), "sf_grey_dark", 0.03)
        flat((0.4, 0.04, 0.25), (0, sy * (R + 0.13), zc + 0.12), "sf_glow_g")

    for sx in (-1, 1):
        cap = lathe([(R, 0), (R * 0.9, 0.35), (R * 0.55, 0.6), (0, 0.66)], (0, 0, 0), "sf_white_dark", 14)
        k.rotate(cap, 90 * sx, "Y")
        k.move(cap, sx * L / 2, 0, zc)
        bx((1.6, 2.2, 3.4), (sx * (L / 2 + 0.6), 0, 0.3), "sf_grey", 0.04)
        bx((1.8, 2.4, 0.3), (sx * (L / 2 + 0.6), 0, 0), "sf_conc_dark", 0.03)
        bx((1.7, 2.3, 0.2), (sx * (L / 2 + 0.6), 0, 3.7), "sf_grey_dark", 0.03)
        start = len(sf.parts)
        sf.door(1.2, 2.2, (0, 0, 0.3))
        turn(sf.parts[start:], 90 * sx)
        shift(sf.parts[start:], sx * (L / 2 + 1.48), 0, 0)

    bx((2.0, 1.4, 0.8), (-1.6, 0, zc + R - 0.15), "sf_grey", 0.04)
    sf.grille(1.4, 0.4, (-1.6, -0.72, zc + R + 0.05))
    bx((1.0, 1.0, 0.5), (2.4, 0.4, zc + R - 0.2), "sf_white_dark", 0.03)
    bar((3.4, -0.5, zc + R - 0.2), (3.4, -0.5, zc + R + 1.8), 0.035, "sf_steel_dark", 4)
    cyl(0.07, 0.1, (3.4, -0.5, zc + R + 1.8), "sf_glow_r", 6)
    digits("4", 0.7, (0.2, -R - 0.02, zc - 1.0), "sf_graphite", 0.02)

    return sf.finish("habmod", 6000, building=True, ao_dist=2.0, ao_strength=0.4)


def habhub():
    sf.setup(19)
    Rf = 5.0
    octagon(Rf + 0.6, 0.35, (0, 0, 0), "sf_conc_dark")
    octagon(Rf, 3.3, (0, 0, 0.35), "sf_grey")
    octagon(Rf + 0.15, 0.25, (0, 0, 3.65), "sf_graphite")
    octagon(Rf, 2.6, (0, 0, 3.9), "sf_white")
    octagon(Rf + 0.3, 0.35, (0, 0, 6.5), "sf_grey_dark")
    octagon(Rf - 0.5, 0.06, (0, 0, 6.85), "sf_steel_dark")
    side = 2 * Rf * math.tan(math.pi / 8)

    for i in range(8):
        a = math.pi / 2 * 0 + 2 * math.pi * i / 8
        start = len(sf.parts)

        if i % 2 == 0:
            sf.door(1.6, 2.4, (0, 0, 0.35))
            bx((3.0, 0.8, 0.25), (0, -0.4, 3.0), "sf_grey_dark", 0.03)
        else:
            sf.window(2.2, 0.8, (0, 0, 1.6))

        sf.window(2.6, 1.0, (0, 0, 4.7))
        flat((side - 0.4, 0.05, 0.06), (0, -0.04, 3.55), "sf_glow_c")
        g = sf.parts[start:]
        shift(g, 0, -Rf * math.cos(0) - 0.1, 0)
        turn(g, math.degrees(a))

    for i in range(8):
        a = 2 * math.pi * (i + 0.5) / 8
        r = Rf / math.cos(math.pi / 8)
        bx((0.4, 0.4, 6.5), (math.cos(a) * r, math.sin(a) * r, 0.35), "sf_grey_dark", 0.03)

    for i in range(8):
        a = 2 * math.pi * i / 8
        rr = Rf * 0.95
        a1 = 2 * math.pi * (i + 1) / 8
        p0 = (math.cos(a + math.pi / 8) * rr / math.cos(math.pi / 8), math.sin(a + math.pi / 8) * rr / math.cos(math.pi / 8))
        p1 = (math.cos(a1 + math.pi / 8) * rr / math.cos(math.pi / 8), math.sin(a1 + math.pi / 8) * rr / math.cos(math.pi / 8))
        bar((p0[0], p0[1], 7.8), (p1[0], p1[1], 7.8), 0.035, "sf_yellow", 4)
        bar((p0[0], p0[1], 6.85), (p0[0], p0[1], 7.8), 0.035, "sf_yellow", 4)

    bx((2.6, 2.0, 1.3), (-1.4, 0.8, 6.85), "sf_grey", 0.04)
    sf.grille(1.8, 0.6, (-1.4, -0.22, 7.1))
    cyl(0.9, 0.9, (2.0, -1.0, 6.85), "sf_white_dark", 10)
    cyl(0.95, 0.12, (2.0, -1.0, 7.75), "sf_graphite", 10)
    bar((1.0, 2.6, 6.85), (1.0, 2.6, 10.5), 0.07, "sf_steel_dark", 4)
    bar((1.0, 2.6, 9.6), (2.2, 2.6, 9.6), 0.03, "sf_steel_dark", 4)
    cyl(0.1, 0.14, (1.0, 2.6, 10.5), "sf_glow_r", 6)
    digits("05", 0.9, (0, -Rf - 0.06, 5.75 + 0.15), "sf_teal", 0.03)

    return sf.finish("habhub", 9000, building=True, ao_dist=2.5, ao_strength=0.45)


def walkway():
    sf.setup(20)
    L, W = 6.0, 3.0
    flat((L, W, 0.3), (0, 0, 0), "sf_grey_dark")
    flat((L - 0.1, W - 0.6, 0.02), (0, 0, 0.3), "sf_vent_dark")

    for sy in (-1, 1):
        flat((L, 0.25, 0.04), (0, sy * (W / 2 - 0.15), 0.3), "sf_yellow")

        for x in (-L / 2 + 0.15, 0, L / 2 - 0.15):
            bx((0.18, 0.18, 2.8), (x, sy * (W / 2 - 0.1), 0.3), "sf_grey", 0.02)

    roof = sweep([(-W / 2 - 0.3, 0), (W / 2 + 0.3, 0), (W / 2 + 0.3, 0.12), (0, 0.4), (-W / 2 - 0.3, 0.12)], L + 0.1, (0, 0, 0), "sf_white", axis="y")
    k.rotate(roof, 90)
    k.move(roof, 0, 0, 3.1)
    flat((L, 0.3, 0.06), (0, 0, 3.04), "sf_glow_c")

    return sf.finish("walkway", 2000, building=True, ao_dist=1.5, ao_strength=0.35)


def mast():
    sf.setup(21)
    H = 24.0
    legs = []

    for i in range(3):
        a = 2 * math.pi * i / 3 + math.pi / 2
        legs.append(a)
        bx((1.2, 1.2, 0.6), (math.cos(a) * 1.9, math.sin(a) * 1.9, 0), "sf_conc_dark", 0.04)

    def pt(i, z):
        r = 1.9 - 1.2 * (z / H)

        return (math.cos(legs[i]) * r, math.sin(legs[i]) * r, z)

    for i in range(3):
        bar(pt(i, 0.5), pt(i, H), 0.09, "sf_white_dark", 4)

    step = 2.4
    z = 0.6

    while z + step <= H - 0.5:
        for i in range(3):
            j = (i + 1) % 3
            bar(pt(i, z), pt(j, z + step), 0.035, "sf_steel", 4)
            bar(pt(j, z), pt(i, z + step), 0.035, "sf_steel", 4)
            bar(pt(i, z + step), pt(j, z + step), 0.035, "sf_steel", 4)

        z += step

    for zz, col in ((7.8, "sf_orange"), (15.0, "sf_white_dark"), (21.0, "sf_orange")):
        for i in range(3):
            bar(pt(i, zz - 0.4), pt(i, zz + 1.2), 0.11, col, 4)

    cyl(1.5, 0.12, (0, 0, 18.0), "sf_vent_dark", 8)

    for i in range(8):
        a0 = 2 * math.pi * i / 8
        a1 = 2 * math.pi * (i + 1) / 8
        bar((math.cos(a0) * 1.45, math.sin(a0) * 1.45, 19.0), (math.cos(a1) * 1.45, math.sin(a1) * 1.45, 19.0), 0.025, "sf_yellow", 4)
        bar((math.cos(a0) * 1.45, math.sin(a0) * 1.45, 18.1), (math.cos(a0) * 1.45, math.sin(a0) * 1.45, 19.0), 0.025, "sf_yellow", 4)

    for i in range(3):
        a = legs[i] + math.pi / 3
        r = 0.95
        ob = k.box("ant", (0.5, 0.18, 1.6), (0, 0, 0), sf.c("sf_white"))
        k.rotate(ob, math.degrees(a) + 90)
        k.move(ob, math.cos(a) * r, math.sin(a) * r, 20.0)
        add(ob)
        ob = k.box("antb", (0.12, 0.3, 0.12), (0, 0, 0), sf.c("sf_steel_dark"))
        k.rotate(ob, math.degrees(a) + 90)
        k.move(ob, math.cos(a) * (r - 0.2), math.sin(a) * (r - 0.2), 20.7)
        add(ob)

    bar((0, 0, H - 0.2), (0, 0, H + 3.0), 0.05, "sf_steel_dark", 4)
    cyl(0.16, 0.25, (0, 0, H + 3.0), "sf_glow_r", 6)
    cyl(0.14, 0.2, (0, 0, 12.0), "sf_glow_r", 6)
    sf.ladder(H - 1, (0, 0, 0.6), 0, w=0.4)
    bar((0.3, -0.2, 0.6), (0.3, -0.2, 17.0), 0.06, "sf_graphite", 4)

    return sf.finish("mast", 4000, building=True, ao_dist=1.0, ao_strength=0.2, cull=False)


def commshut():
    sf.setup(22)
    bx((4.6, 3.6, 0.3), (0, 0, 0), "sf_conc_dark", 0.04)
    bx((4.0, 3.0, 2.7), (0, 0, 0.3), "sf_white_dark", 0.04)
    bx((4.3, 3.3, 0.2), (0, 0, 3.0), "sf_grey_dark", 0.03)
    sf.door(1.1, 2.1, (-0.9, -1.52, 0.3))
    sf.grille(0.9, 0.6, (1.0, -1.52, 1.6))
    bx((0.9, 0.5, 0.7), (1.0, -1.75, 0.3), "sf_grey", 0.03)
    sf.grille(0.6, 0.3, (1.0, -2.02, 0.5), "sf_vent_dark")
    flat((0.5, 0.06, 0.5), (1.4, 1.53, 1.6), "sf_graphite")
    bar((1.4, 1.6, 2.2), (1.4, 1.6, 3.6), 0.05, "sf_graphite", 4)
    flat((0.4, 1.2, 0.12), (1.4, 2.2, 3.5), "sf_steel_dark")

    for x, h in ((-1.2, 1.4), (-0.6, 0.9)):
        bar((x, 0.6, 3.2), (x, 0.6, 3.2 + h), 0.03, "sf_steel_dark", 4)

    glow((0.7, 0.05, 0.05), (-0.9, -1.6, 2.5), "sf_glow_g")
    hazard(4.0, 0.15, (0, -1.52, 0.32), 0.02, 0.3)

    return sf.finish("commshut", 2500, building=True, ao_dist=1.5, ao_strength=0.4)


def crane():
    sf.setup(23)
    S, Dp, H = 16.0, 6.0, 11.0

    for sx in (-1, 1):
        for sy in (-1, 1):
            bx((0.7, 0.7, H), (sx * S / 2, sy * Dp / 2, 0.6), "sf_white_dark", 0.04)
            hcyl(0.32, 0.5, (sx * S / 2, sy * (Dp / 2 + 0.35), 0.32), "sf_graphite", 10, axis="X")

        bx((1.2, Dp + 1.6, 0.6), (sx * S / 2, 0, 0.3), "sf_white_dark", 0.04)

        for sy in (-1, 1):
            hz = group(lambda: hazard(1.1, 0.5, (0, 0, 0), 0.02, 0.25))
            turn(hz, 0 if sy < 0 else 180)
            shift(hz, sx * S / 2, sy * (Dp / 2 + 0.81), 0.35)

        bx((0.6, Dp, 0.6), (sx * S / 2, 0, 5.0), "sf_white_dark", 0.04)
        bar((sx * S / 2, -Dp / 2, 1.0), (sx * S / 2, Dp / 2, 5.0), 0.12, "sf_white_dark", 4)
        bar((sx * S / 2, Dp / 2, 5.6), (sx * S / 2, -Dp / 2, H - 0.3), 0.12, "sf_white_dark", 4)

    for sy in (-1, 1):
        bx((S + 2.4, 0.9, 1.2), (0, sy * Dp / 2, H + 0.6), "sf_white_dark", 0.05)
        hz = group(lambda: hazard(S + 2.2, 0.25, (0, 0, 0), 0.02, 0.45))
        turn(hz, 0 if sy < 0 else 180)
        shift(hz, 0, sy * (Dp / 2 + 0.46), H + 1.15)

    for sx in (-1, 1):
        bx((0.9, Dp + 0.9, 1.2), (sx * (S / 2 + 0.75), 0, H + 0.6), "sf_white_dark", 0.05)

    tx = -2.5
    bx((2.6, Dp - 0.6, 1.2), (tx, 0, H + 1.8), "sf_grey", 0.05)
    bx((1.6, 1.6, 1.8), (tx + 0.4, -Dp / 2 + 0.3, H - 1.2), "sf_white", 0.04)
    flat((1.4, 0.05, 0.9), (tx + 0.4, -Dp / 2 - 0.51, H - 0.5), "sf_glass")
    sf.grille(1.6, 0.5, (tx, -Dp / 2 + 0.28, H + 2.15))

    for dx in (-0.8, 0.8):
        for dy in (-1.0, 1.0):
            bar((tx + dx, dy, H + 0.4), (tx + dx * 1.2, dy * 1.2, 6.6), 0.025, "sf_graphite", 4)

    bx((2.8, 3.0, 0.4), (tx, 0, 6.2), "sf_orange", 0.03)
    bx((0.5, 3.4, 0.25), (tx, 0, 5.95), "sf_graphite", 0.0)

    for sx in (-1, 1):
        bx((0.25, 0.25, 0.5), (tx + sx * 1.3, 0, 5.7), "sf_graphite", 0.0)

    for sy in (-1, 1):
        flat((S + 0.5, 0.25, 0.06), (0, sy * (Dp / 2), H + 1.2), "sf_steel_dark")

    for sy in (-1, 1):
        flat((S + 1.8, 0.06, 0.08), (0, sy * (Dp / 2 + 0.47), H + 0.75), "sf_glow_c")

    for sx in (-1, 1):
        for sy in (-1, 1):
            flat((0.08, 0.06, H - 2), (sx * S / 2, sy * Dp / 2 - sy * 0.37, 1.6), "sf_glow_c")

    cyl(0.12, 0.15, (S / 2 + 0.75, 0, H + 1.2), "sf_glow_a", 6)
    cyl(0.12, 0.15, (-S / 2 - 0.75, 0, H + 1.2), "sf_glow_a", 6)

    return sf.finish("crane", 7000, building=True, ao_dist=1.5, ao_strength=0.3, cull=False)


def container(name, color, door, seed):
    sf.setup(seed)
    L, W, H = 6.0, 2.44, 2.5

    for sy in (-1, 1):
        flat((L - 0.6, 0.3, 0.22), (0, sy * 0.8, 0), "sf_graphite")

    bx((L - 0.5, W, H - 0.24), (0, 0, 0.22), color, 0.32)

    for sx in (-1, 1):
        bx((0.36, W + 0.1, H - 0.02), (sx * (L / 2 - 0.2), 0, 0.2), door, 0.14)
        flat((0.05, 0.5, 1.1), (sx * (L / 2 - 0.0), 0, 0.85), "sf_graphite")
        flat((0.06, 0.12, 0.9), (sx * (L / 2 + 0.01), 0.12, 0.95), "sf_glow_c")

    for sy in (-1, 1):
        for i in range(1, 4):
            flat((0.07, 0.03, H - 0.75), (-L / 2 + 0.25 + i * (L - 0.5) / 4, sy * (W / 2 + 0.005), 0.5), "sf_graphite")

        flat((L - 0.9, 0.035, 0.07), (0, sy * (W / 2 + 0.01), H * 0.62), "sf_glow_c")
        flat((1.1, 0.035, 0.4), (-1.6, sy * (W / 2 + 0.01), 0.75), "sf_white" if color != "sf_white" else "sf_orange")
        flat((0.6, 0.04, 0.08), (-1.6, sy * (W / 2 + 0.02), 0.82), "sf_graphite")

    flat((L - 1.4, W * 0.5, 0.06), (0, 0, H - 0.04), "sf_grey_dark")

    return sf.finish(name, 1400, building=False, ao_dist=1.0, ao_strength=0.3, sky=0.08)


def container_r():
    return container("container_r", "sf_orange", "sf_graphite", 31)


def container_b():
    return container("container_b", "sf_teal", "sf_graphite", 32)


def container_w():
    return container("container_w", "sf_white", "sf_grey_dark", 33)


def tether():
    sf.setup(70)
    octagon(9.0, 1.2, (0, 0, 0), "sf_graphite")
    octagon(7.5, 1.0, (0, 0, 1.2), "sf_grey_dark")

    for i in range(8):
        a = 2 * math.pi * i / 8 + math.pi / 8
        flat((0.3, 0.3, 0.06), (math.cos(a) * 8.4, math.sin(a) * 8.4, 1.2), "sf_glow_c")

    for i in range(4):
        a = 2 * math.pi * i / 4 + math.pi / 4
        bar((math.cos(a) * 6.5, math.sin(a) * 6.5, 2.0), (math.cos(a) * 1.6, math.sin(a) * 1.6, 26.0), 0.55, "sf_white_dark", 6)
        bar((math.cos(a) * 6.5, math.sin(a) * 6.5, 2.0), (math.cos(a) * 1.6, math.sin(a) * 1.6, 26.0), 0.18, "sf_glow_c", 4)
        k.move(sf.parts[-1], math.cos(a) * 0.45, math.sin(a) * 0.45, 0.1)
        bx((2.0, 2.0, 2.2), (math.cos(a) * 6.5, math.sin(a) * 6.5, 1.0), "sf_grey", 0.1)

    cyl(2.4, 6.0, (0, 0, 2.2), "sf_white", 8)
    cyl(2.5, 0.3, (0, 0, 4.6), "sf_glow_c", 8)
    cyl(1.6, 22.0, (0, 0, 8.2), "sf_grey_dark", 8, top=1.0)
    cyl(0.7, 290.0, (0, 0, 30.0), "sf_steel", 6, top=0.5)

    for i in range(13):
        z = 34.0 + i * 21.0
        cyl(1.3 - i * 0.05, 0.35, (0, 0, z), "sf_glow_c" if i % 3 else "sf_glow_m", 6)

    lathe([(0.0, 0.0), (2.8, 0.4), (3.2, 2.0), (2.8, 4.2), (1.2, 5.0), (0.0, 5.0)], (0, 0, 120.0), "sf_white", 8)
    cyl(3.25, 0.4, (0, 0, 121.8), "sf_glow_a", 8)
    cyl(0.3, 0.5, (0, 0, 320.0), "sf_glow_r", 6)

    return sf.finish("tether", 4000, building=False, ao_dist=2.0, ao_strength=0.3, cull=False)


def rockarch():
    sf.setup(71)
    import random as _r
    r = _r.Random(3)
    outer = []
    inner = []
    n = 12

    for i in range(n + 1):
        a = math.pi * i / n
        outer.append((-math.cos(a) * 10.5, math.sin(a) * 11.0))
        inner.append((-math.cos(a) * 6.2, math.sin(a) * 7.6))

    pts = [(x + r.uniform(-0.4, 0.4), max(0.0, z + r.uniform(-0.3, 0.3))) for x, z in outer] + [(x + r.uniform(-0.3, 0.3), max(0.0, z + r.uniform(-0.3, 0.3))) for x, z in reversed(inner)]
    pts[0] = (pts[0][0], 0.0)
    pts[n] = (pts[n][0], 0.0)
    pts[n + 1] = (pts[n + 1][0], 0.0)
    pts[-1] = (pts[-1][0], 0.0)
    ob = sweep(pts, 3.6, (0, 0, 0), "sf_rock", axis="y")

    for v in ob.data.vertices:
        v.co.y *= 1 + 0.25 * math.sin(v.co.x * 0.7 + v.co.z * 0.5)

    tones = ["sf_rock_dark", "sf_rock", "sf_rock_pale", "sf_rock_light", "sf_rock", "sf_rock_pale", "sf_rock_light"]
    k.paint(ob, sf.c("sf_rock_dark"), lambda cc, nn, i: True)

    for j, t in enumerate(tones):
        k.paint(ob, sf.c(t), lambda cc, nn, i, j=j: cc.z >= j * 1.6)

    for sx in (-1, 1):
        rockmesh = __import__("props").rockmesh
        rockmesh(80 + sx, (2.4, 2.6, 1.6), 1.0, 2, "sf_rock_dark", ("sf_rock", "sf_rock_light"), 0.25, 0.5)
        shift(sf.parts[-1], sx * 8.4, 0.3, -0.3)

    return sf.finish("arch", 2500, building=True, ao_dist=3.0, ao_strength=0.35, dirt=False, cull=False)


ALL = {
    "pad": pad,
    "dropship": dropship,
    "hangar": hangar,
    "ops": ops,
    "reactor": reactor,
    "tanks": tanks,
    "piperack": piperack,
    "habmod": habmod,
    "habhub": habhub,
    "walkway": walkway,
    "mast": mast,
    "commshut": commshut,
    "crane": crane,
    "container_r": container_r,
    "container_b": container_b,
    "container_w": container_w,
    "tether": tether,
    "arch": rockarch,
}
