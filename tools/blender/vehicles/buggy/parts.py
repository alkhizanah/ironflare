import math

from mathutils import Vector

import kit


def tyre(name, r, w, rim, style, rimmat="rim", ring="rim2", spokes=8, segs=40, dish=0.35):
    k = kit.Kit(name)
    h = w / 2
    deep = {"rib": 0.012, "paddle": 0.05, "knob": 0.042, "block": 0.026}[style]
    c = r - deep
    side = c - rim
    prof = [(-h * 0.80, rim), (-h * 0.94, rim + side * 0.22), (-h, rim + side * 0.52), (-h * 0.95, rim + side * 0.8), (-h * 0.78, c * 0.985), (-h * 0.38, c), (h * 0.38, c), (h * 0.78, c * 0.985), (h * 0.95, rim + side * 0.8), (h, rim + side * 0.52), (h * 0.94, rim + side * 0.22), (h * 0.80, rim)]
    k.lathe(prof, (0, 0, 0), (1, 0, 0), "tyre", segs, caps=False)

    def surf(x):
        for (x0, r0), (x1, r1) in zip(prof[4:], prof[5:8]):
            if x0 - 1e-6 <= x <= x1 + 1e-6:
                return r0 + (r1 - r0) * (x - x0) / (x1 - x0)

        return prof[4][1]

    def lug(a, x0, x1, half, skew=0.0, tall=deep, inset=0.16, wrap=0.0):
        import bmesh

        bm = bmesh.new()
        rows = []

        for lift, shrink in ((-0.006, 0.0), (tall, inset)):
            row = []
            xs = (x0 + (x1 - x0) * shrink * 0.5, x1 - (x1 - x0) * shrink * 0.5)

            for x, sg in ((xs[0], -1), (xs[1], -1), (xs[1], 1), (xs[0], 1)):
                t = a + sg * half * (1 - shrink) + skew * (x / h)
                out = wrap and abs(x) > h * 0.8
                rr = (surf(max(-h * 0.78, min(h * 0.78, x))) if not out else c * 0.955) + lift * (0.72 if out else 1)
                row.append(bm.verts.new(kit.G((x * (1.0 if not out else 1.0), rr * math.cos(t), rr * math.sin(t)))))

            rows.append(row)

        lo, hi = rows
        bm.faces.new(hi)

        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        if bm.faces[0].normal.dot(kit.G((0, math.cos(a), math.sin(a)))) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)

        k._object(bm, "tyre", True)

    if style == "rib":
        for x in (-0.46, 0.0, 0.46):
            wide = h * 0.13
            p = [(x * h - wide, surf(x * h) - 0.004), (x * h - wide * 0.7, surf(x * h) + deep), (x * h + wide * 0.7, surf(x * h) + deep), (x * h + wide, surf(x * h) - 0.004)]
            k.lathe(p, (0, 0, 0), (1, 0, 0), "tyre", segs, caps=False)

        for i in range(26):
            for sg in (-1, 1):
                lug(math.tau * (i + (0.5 if sg > 0 else 0)) / 26, sg * h * 0.70 if sg < 0 else h * 0.70, sg * h * 0.93, 0.05, tall=0.013, wrap=1) if sg > 0 else lug(math.tau * i / 26, -h * 0.93, -h * 0.70, 0.05, tall=0.013, wrap=1)
    elif style == "paddle":
        for i in range(20):
            a = math.tau * i / 20

            for x0, x1, off in ((-0.93, -0.5, 0.05), (-0.5, 0.0, 0.0), (0.0, 0.5, 0.0), (0.5, 0.93, 0.05)):
                lug(a + off, x0 * h, x1 * h, 0.036, tall=deep if off == 0 else deep * 0.86, inset=0.1, wrap=1)
    elif style == "knob":
        n = 18

        for i in range(n):
            a = math.tau * i / n
            half = math.pi / n

            for sg in (-1, 1):
                x0, x1 = sorted((sg * h * 0.06, sg * h * 0.46))
                lug(a + (half if sg > 0 else 0), x0, x1, half * 0.62, skew=sg * 0.12)
                x0, x1 = sorted((sg * h * 0.56, sg * h * 0.99))
                lug(a + (0 if sg > 0 else half), x0, x1, half * (0.66 if i % 2 else 0.5), skew=0, wrap=1)
    else:
        n = 26

        for i in range(n):
            a = math.tau * i / n
            half = math.pi / n
            lug(a, -h * 0.2, h * 0.2, half * 0.72, skew=0.5 * half)

            for sg in (-1, 1):
                x0, x1 = sorted((sg * h * 0.28, sg * h * 0.62))
                lug(a + half * (0.6 if sg > 0 else -0.6), x0, x1, half * 0.7, skew=sg * half)
                x0, x1 = sorted((sg * h * 0.70, sg * h * 0.97))
                lug(a + half * 0.9 * sg, x0, x1, half * 0.6, wrap=1)

    lip = rim * 1.035
    k.lathe([(-h * 0.84, lip), (-h * 0.86, rim * 0.93), (-h * 0.5, rim * 0.90), (h * 0.55, rim * 0.90), (h * 0.8, rim * 0.94)], (0, 0, 0), (1, 0, 0), rimmat, 28, caps=False)
    k.lathe([(h * 0.76, rim * 0.90), (h * 0.9, rim * 0.92), (h * 0.92, lip * 1.02), (h * 0.80, lip * 1.05)], (0, 0, 0), (1, 0, 0), ring, 28, caps=False)

    for i in range(14):
        a = math.tau * i / 14
        k.bolt((h * 0.91, math.cos(a) * rim * 0.985, math.sin(a) * rim * 0.985), (1, 0, 0), rim * 0.034, 0.008, "bolt")

    face = h * (1 - dish)
    hub = rim * 0.34
    k.lathe([(face - 0.05, hub * 1.05), (face + 0.004, hub), (face + 0.012, hub * 0.86), (face + 0.012, hub * 0.5), (face + 0.05, hub * 0.46), (face + 0.056, hub * 0.38), (face + 0.056, 0)], (0, 0, 0), (1, 0, 0), rimmat, 18, caps=False)
    k.lathe([(-h * 0.7, rim * 0.62), (-h * 0.62, rim * 0.62), (-h * 0.62, 0)], (0, 0, 0), (1, 0, 0), "bolt", 22, caps=False)

    for i in range(5):
        a = math.tau * i / 5
        k.bolt((face + 0.012, math.cos(a) * hub * 0.7, math.sin(a) * hub * 0.7), (1, 0, 0), hub * 0.12, 0.012, "bolt")

    import bmesh

    for i in range(spokes):
        a = math.tau * i / spokes
        half0, half1 = 0.62 * math.pi / spokes, 0.42 * math.pi / spokes
        bm = bmesh.new()
        top, low = [], []

        for rr, half, x in ((hub * 0.92, half0, face), (rim * 0.62, half1, face + h * 0.02), (rim * 0.925, half1 * 1.12, h * 0.72)):
            for depth, row in ((0, top), (0.022, low)):
                for sg in (-1, 1):
                    t = a + sg * half * (hub / rr if rr > hub * 1.2 and spokes < 7 else 1)
                    row.append(bm.verts.new(kit.G((x - depth, math.cos(t) * rr, math.sin(t) * rr))))

        for j in (0, 2):
            bm.faces.new((top[j], top[j + 1], top[j + 3], top[j + 2]))
            bm.faces.new((top[j], top[j + 2], low[j + 2], low[j]))
            bm.faces.new((top[j + 1], low[j + 1], low[j + 3], top[j + 3]))

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        if bm.faces[0].normal.dot(kit.G((1, 0, 0))) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)

        k._object(bm, rimmat, True)

    return k.finish()


def arm(name, length, spread, r=0.019, boxed=False, mount=None, material="frame", plate=True):
    k = kit.Kit(name)
    tip = (0, 0, length)
    k.tube([(-spread / 2, 0, 0.0), (-spread * 0.42, 0, length * 0.16), (-0.022, 0, length - 0.05)], r=r, material=material, bend=0.06)
    k.tube([(spread / 2, 0, 0.0), (spread * 0.42, 0, length * 0.16), (0.022, 0, length - 0.05)], r=r, material=material, bend=0.06)

    for sg in (-1, 1):
        k.cyl((sg * spread / 2 - 0.032, 0, 0), (sg * spread / 2 + 0.032, 0, 0), r * 1.55, "steel", sides=10, bevel=0.004)
        k.bolt((sg * spread / 2 + sg * 0.032, 0, 0), (sg, 0, 0), r * 0.8, 0.01)

    k.cyl((0, -0.03, length), (0, 0.03, length), r * 1.5, "steel", sides=12, bevel=0.006)
    k.cyl((0, 0, length - 0.07), (0, 0, length - 0.01), r * 0.95, "zinc", sides=8)

    if plate:
        w0, w1 = spread * 0.36, 0.05
        k.panel([(-w0, r * 0.55, length * 0.22), (w0, r * 0.55, length * 0.22), (w1, r * 0.55, length * 0.82), (-w1, r * 0.55, length * 0.82)], t=0.006, material=material, bevel=0.002)

    if mount:
        for sg in (-1, 1):
            k.box((0.008, 0.075, 0.07), (sg * 0.03, 0.036, mount), material, bevel=0.002)

        k.cyl((-0.045, 0.05, mount), (0.045, 0.05, mount), 0.009, "zinc", sides=6)

    return k.finish()


def rod(name, length, r=0.013, material="alu"):
    k = kit.Kit(name)
    k.cyl((0, 0, 0.05), (0, 0, length - 0.05), r, material, sides=10)

    for z, s in ((0, 1), (length, -1)):
        k.lathe([(-0.013, r * 0.8), (-0.007, r * 1.75), (0.007, r * 1.75), (0.013, r * 0.8)], (0, 0, z), (0, 1, 0), "zinc", 10)
        k.cyl((0, 0, z + s * r), (0, 0, z + s * 0.055), r * 0.75, "zinc", sides=8)
        k.cyl((0, 0, z + s * 0.045), (0, 0, z + s * 0.062), r * 1.35, "zinc", sides=6)

    return k.finish()


def shaft(name, length, r=0.019, boot=0.05):
    k = kit.Kit(name)
    k.cyl((0, 0, boot * 1.6), (0, 0, length - boot * 1.6), r, "steel", sides=10)

    for z, s in ((0, 1), (length, -1)):
        prof = [(0, boot * 0.9), (0.02, boot)]

        for i in range(4):
            t = i / 4
            rr = boot * (1 - t * 0.55)
            prof += [(0.024 + t * boot * 1.7, rr), (0.024 + t * boot * 1.7 + boot * 0.2, rr * 0.8)]

        k.lathe([(0, 0)] + prof + [(boot * 2.1, r * 1.1)], (0, 0, z), (0, 0, s), "rubber", 14, caps=False)

    return k.finish()


def shock_body(name, length, r, res=True):
    k = kit.Kit(name)
    k.lathe([(-0.016, r * 0.35), (-0.012, r * 0.62), (0.012, r * 0.62), (0.016, r * 0.35)], (0, 0, 0), (1, 0, 0), "zinc", 10)
    k.lathe([(0.018, r * 0.42), (0.03, r * 1.02), (0.058, r * 1.02), (0.062, r * 0.74), (length * 0.2, r * 0.74), (length * 0.21, r * 0.84), (length * 0.24, r * 0.84), (length * 0.25, r * 0.74), (length - 0.02, r * 0.74), (length, r * 0.5), (length, r * 0.2)], (0, 0, 0), (0, 0, 1), "alu", 16, caps=False)
    k.lathe([(0.062, r * 0.76), (0.062, r * 1.42), (0.074, r * 1.42), (0.084, r * 1.2), (0.084, r * 0.76)], (0, 0, 0), (0, 0, 1), "anod", 16, caps=False)

    if res:
        a = r * 2.35
        k.lathe([(0.05, r * 0.4), (0.055, r * 0.66), (0.2, r * 0.66), (0.205, r * 0.7), (0.23, r * 0.7), (0.235, r * 0.4)], (0, a, 0), (0, 0, 1), "alu", 12)
        k.tube([(0, r * 0.7, 0.045), (0, a * 0.6, 0.02), (0, a, 0.052)], r=0.008, material="dark", bend=0.02, sides=6)
        k.box((0.012, a - r * 0.4, 0.016), (0, a / 2 + r * 0.2, 0.15), "alu", bevel=0.002)

    return k.finish()


def shock_rod(name, length, r):
    k = kit.Kit(name)
    k.cyl((0, 0, 0.02), (0, 0, length), r * 0.34, "chrome", sides=10)
    k.lathe([(-0.016, r * 0.35), (-0.012, r * 0.62), (0.012, r * 0.62), (0.016, r * 0.35)], (0, 0, 0), (1, 0, 0), "zinc", 10)
    k.lathe([(0.018, r * 0.42), (0.028, r * 1.38), (0.042, r * 1.38), (0.05, r * 0.8), (0.075, r * 0.6), (0.085, r * 0.36)], (0, 0, 0), (0, 0, 1), "anod", 16, caps=False)
    k.lathe([(0.085, r * 0.36), (0.09, r * 0.62), (0.115, r * 0.62), (0.125, r * 0.4)], (0, 0, 0), (0, 0, 1), "rubber", 12, caps=False)

    return k.finish()


def spring(name, length, r, wire, turns):
    k = kit.Kit(name)
    k.coil((0, 0, 0), (0, 0, length), r, wire, turns, per=10, sides=6)

    return k.finish()


def upright(name, tall, r=0.05, steer=0.12, disc=0.13):
    k = kit.Kit(name)
    k.cyl((-0.05, 0, 0), (0.035, 0, 0), r, "cast", sides=14, bevel=0.008)
    k.box((0.034, tall, 0.06), (-0.03, 0, 0), "cast", bevel=0.01, taper=(0.8, 0.7))
    k.box((0.026, 0.03, steer), (-0.036, 0, -steer / 2), "cast", bevel=0.006)
    k.lathe([(0.0, disc * 0.4), (0.0, disc), (0.012, disc), (0.012, disc * 0.4)], (0.012, 0, 0), (1, 0, 0), "steel", 24, caps=False)
    k.box((0.055, 0.07, 0.10), (0.018, disc * 0.62, 0.045), "anod", bevel=0.008, rot=(0.6, 0, 0))
    k.tube([(-0.0, disc * 0.7, 0.04), (-0.09, disc * 0.95, 0.02), (-0.16, disc * 0.5, 0.0)], r=0.006, material="rubber", bend=0.04, sides=5)

    return k.finish()


def wheel_hand(name, r=0.155):
    k = kit.Kit(name)
    k.tube([(math.cos(a) * r, math.sin(a) * r * (0.93 if math.sin(a) < 0 else 1), 0) for a in [math.tau * i / 24 for i in range(24)]], r=0.0145, material="grip", bend=0, sides=7, closed=True)

    for a in (0.15, math.pi - 0.15, -math.pi / 2):
        c, s = math.cos(a), math.sin(a)
        n = (-s * 0.013, c * 0.013)
        k.panel([(c * 0.03 + n[0], s * 0.03 + n[1], -0.018), (c * 0.03 - n[0], s * 0.03 - n[1], -0.018), (c * (r - 0.008) - n[0], s * (r - 0.008) * 0.96 - n[1], 0.004), (c * (r - 0.008) + n[0], s * (r - 0.008) * 0.96 + n[1], 0.004)], t=0.006, material="alu", bevel=0.001)

    k.lathe([(-0.03, 0.02), (-0.03, 0.045), (-0.012, 0.045), (-0.006, 0.03), (0.004, 0.028), (0.004, 0)], (0, 0, 0), (0, 0, -1), "anod", 16)
    k.box((0.03, 0.02, 0.012), (0, r * 0.98, -0.004), "belt", bevel=0.004)

    return k.finish()


def seat(k, x, y, z, lean=0.30, wide=0.40, trim="seat2", belts="belt"):
    c, s = math.cos(lean), math.sin(lean)

    def back(px, up, out):
        return (x + px, y + 0.06 + up * c + out * s, z - 0.23 - up * s + out * c)

    k.box((wide * 0.74, 0.09, 0.42), (x, y - 0.02, z - 0.02), "seat", bevel=0.03, seg=2, rot=(-0.12, 0, 0))

    for sg in (-1, 1):
        k.box((0.075, 0.13, 0.44), (x + sg * wide * 0.43, y + 0.015, z - 0.02), trim, bevel=0.03, seg=2, rot=(-0.12, 0, 0))
        k.panel([back(sg * wide * 0.36, 0.0, 0.10), back(sg * wide * 0.50, 0.0, 0.12), back(sg * wide * 0.56, 0.5, 0.13), back(sg * wide * 0.42, 0.52, 0.07)][::sg], t=0.06, material=trim, bevel=0.018, bulge=0.012, cuts=2)

    k.panel([back(-wide * 0.40, 0.0, 0.07), back(wide * 0.40, 0.0, 0.07), back(wide * 0.45, 0.56, 0.05), back(-wide * 0.45, 0.56, 0.05)], t=0.07, material="seat", bevel=0.02, bulge=0.015, cuts=3)
    k.panel([back(-wide * 0.30, 0.56, 0.05), back(wide * 0.30, 0.56, 0.05), back(wide * 0.26, 0.80, 0.07), back(-wide * 0.26, 0.80, 0.07)], t=0.07, material=trim, bevel=0.02, bulge=0.012, cuts=2)

    for sg in (-1, 1):
        k.panel([back(sg * 0.11 - 0.022, 0.60, 0.058), back(sg * 0.11 + 0.022, 0.60, 0.058), back(sg * 0.07 + 0.022, 0.12, 0.10), back(sg * 0.07 - 0.022, 0.12, 0.10)], t=0.004, material=belts, bevel=0)

    k.box((0.055, 0.05, 0.012), back(0, 0.10, 0.11), "zinc", bevel=0.004, rot=(-lean, 0, 0))


def lamp(k, at, r=0.075, aim=(0, 0, 1), lens="lens", body="dark", guard=False, depth=0.07):
    a = Vector(aim).normalized()
    p = Vector(at)
    k.lathe([(-depth, r * 0.35), (-depth * 0.8, r * 0.7), (-0.012, r), (0.012, r * 1.04), (0.012, r * 0.9)], p, a, body, 18, caps=False)
    k.lathe([(0.006, r * 0.92), (0.014, r * 0.5), (0.017, 0)], p, a, lens, 18, caps=False)
    k.lathe([(-depth, r * 0.35), (-depth, 0)], p, a, body, 18, caps=False)

    if guard:
        x = a.cross(Vector((0, 1, 0))).normalized()
        y = x.cross(a)

        for o in (-0.45, 0.0, 0.45):
            w = math.sqrt(1 - o * o) * r
            k.tube([p + y * o * r - x * w + a * 0.012, p + y * o * r + a * 0.032, p + y * o * r + x * w + a * 0.012], r=0.0035, material="zinc", bend=0.03, sides=4, steps=2, caps=False)


def barlamp(k, a, b, n, h=0.05, d=0.06, aim=(0, 0, 1), body="dark"):
    a, b = Vector(a), Vector(b)
    m = (a + b) / 2
    w = (b - a).length
    k.box((w, h, d), m, body, bevel=0.008)

    for i in range(n):
        t = (i + 0.5) / n
        p = a.lerp(b, t) + Vector((0, 0, d / 2))
        k.box((w / n * 0.8, h * 0.66, 0.006), p, "lens", bevel=0.002)

    for sg in (-1, 1):
        k.box((0.012, h + 0.03, 0.03), m + Vector((sg * (w / 2 + 0.008), -0.012, 0)), "steel", bevel=0.003)


def tail(k, at, size=(0.09, 0.04), aim=-1):
    k.box((size[0] + 0.02, size[1] + 0.02, 0.03), at, "dark", bevel=0.006)
    k.box((size[0], size[1], 0.012), (at[0], at[1], at[2] + aim * 0.016), "red", bevel=0.004)


def jerry(k, at, yaw=0.0, material="can"):
    c, s = math.cos(yaw), math.sin(yaw)

    def p(x, y, z):
        return (at[0] + x * c + z * s, at[1] + y, at[2] - x * s + z * c)

    k.box((0.33, 0.40, 0.15), p(0, 0.2, 0), material, bevel=0.03, seg=2, rot=(0, yaw, 0))

    for sg in (-1, 1):
        for tilt in (-1, 1):
            k.box((0.34, 0.035, 0.012), p(0, 0.2, sg * 0.076), material, bevel=0.005, rot=(0, yaw, tilt * 0.82))

    for z in (-0.045, 0, 0.045):
        k.tube([p(-0.11, 0.40, z), p(-0.09, 0.455, z), p(0.05, 0.455, z), p(0.07, 0.40, z)], r=0.009, material=material, bend=0.03, sides=6)

    k.cyl(p(0.12, 0.39, 0), p(0.14, 0.445, 0), 0.028, "steel", sides=10, bevel=0.005)
