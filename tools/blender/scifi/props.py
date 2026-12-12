import math
import random

import bmesh
import sf
from mathutils import Vector
from sf import add, bar, bx, cyl, flat, glow, group, hazard, hcyl, lathe, shift, sweep, turn

k = sf.k


def crate():
    sf.setup(41)
    bx((1.2, 1.0, 0.95), (0, 0, 0.05), "sf_grey", 0.04)

    for sx in (-1, 1):
        for sy in (-1, 1):
            bx((0.2, 0.2, 1.05), (sx * 0.55, sy * 0.45, 0), "sf_orange", 0.03)

    for sy in (-1, 1):
        flat((0.7, 0.04, 0.5), (0, sy * 0.51, 0.3), "sf_grey_dark")
        flat((0.4, 0.05, 0.08), (0, sy * 0.52, 0.72), "sf_graphite")
        flat((0.3, 0.045, 0.2), (-0.15, sy * 0.53, 0.4), "sf_white")

    for sx in (-1, 1):
        flat((0.04, 0.5, 0.06), (sx * 0.61, 0, 0.6), "sf_graphite")

    flat((0.8, 0.6, 0.03), (0, 0, 1.0), "sf_grey_dark")
    flat((0.12, 0.045, 0.06), (0.35, -0.52, 0.74), "sf_glow_c")

    return sf.finish("crate", 700, ao_dist=0.8, ao_strength=0.35)


def cellrack():
    sf.setup(42)
    bx((2.2, 0.9, 0.18), (0, 0, 0), "sf_graphite", 0.02)

    for sx in (-1, 1):
        for sy in (-1, 1):
            bx((0.1, 0.1, 1.7), (sx * 1.05, sy * 0.4, 0.18), "sf_grey_dark", 0.0)

    bx((2.2, 0.9, 0.1), (0, 0, 1.85), "sf_grey_dark", 0.0)
    bx((2.1, 0.06, 0.08), (0, -0.4, 1.0), "sf_yellow", 0.0)

    for i in range(4):
        x = -0.75 + i * 0.5
        cyl(0.19, 1.15, (x, 0, 0.2), "sf_white", 10)
        cyl(0.2, 0.1, (x, 0, 0.75), "sf_glow_c" if i != 2 else "sf_glow_a", 10)
        cyl(0.12, 0.12, (x, 0, 1.35), "sf_graphite", 8)
        cyl(0.2, 0.08, (x, 0, 0.3), "sf_grey_dark", 10)

    flat((0.5, 0.04, 0.3), (0.6, -0.46, 1.4), "sf_graphite")
    glow((0.3, 0.02, 0.06), (0.6, -0.49, 1.55), "sf_glow_g")

    return sf.finish("cellrack", 1400, ao_dist=0.8, ao_strength=0.35)


def pallet():
    sf.setup(43)
    flat((1.3, 1.1, 0.14), (0, 0, 0), "sf_grey_dark")

    for x in (-0.55, 0, 0.55):
        flat((0.12, 1.1, 0.04), (x, 0, 0.14), "sf_graphite")

    bx((0.6, 0.5, 0.5), (-0.32, -0.27, 0.18), "sf_orange", 0.03)
    bx((0.6, 0.5, 0.5), (0.32, -0.27, 0.18), "sf_white_dark", 0.03)
    bx((0.6, 0.5, 0.5), (-0.32, 0.27, 0.18), "sf_white_dark", 0.03)
    bx((0.6, 0.5, 0.5), (0.32, 0.27, 0.18), "sf_teal", 0.03)
    bx((1.0, 0.8, 0.45), (0, 0, 0.68), "sf_tarp", 0.06)

    for x in (-0.35, 0.35):
        flat((0.06, 1.12, 0.03), (x, 0, 1.13), "sf_graphite")

        for sy in (-1, 1):
            flat((0.06, 0.02, 0.95), (x, sy * 0.56, 0.18), "sf_graphite")

    return sf.finish("pallet", 800, ao_dist=0.8, ao_strength=0.35)


def gen():
    sf.setup(44)
    bx((2.6, 1.3, 0.2), (0, 0, 0), "sf_graphite", 0.02)
    bx((2.4, 1.15, 1.35), (0, 0, 0.2), "sf_grey", 0.05)
    flat((2.42, 1.17, 0.06), (0, 0, 1.2), "sf_glow_c")
    bx((2.5, 1.25, 0.12), (0, 0, 1.55), "sf_graphite", 0.02)

    for sy in (-1, 1):
        sf.grille(0.9, 0.6, (-0.55, sy * 0.6, 0.55))
        flat((0.7, 0.05, 0.6), (0.6, sy * 0.59, 0.5), "sf_grey_dark")

        if sy < 0:
            flat((0.4, 0.03, 0.25), (0.6, -0.62, 0.75), "sf_graphite")
            glow((0.25, 0.02, 0.05), (0.6, -0.64, 0.95), "sf_glow_g")

    cyl(0.12, 0.7, (0.8, 0.2, 1.67), "sf_steel_dark", 8)
    cyl(0.15, 0.1, (0.8, 0.2, 2.3), "sf_graphite", 8)
    bx((0.5, 0.5, 0.25), (-0.6, 0.1, 1.67), "sf_grey", 0.02)
    hazard(2.3, 0.15, (0, -0.59, 0.25), 0.02, 0.25)
    bar((1.2, -0.4, 0.4), (1.7, -0.6, 0.05), 0.04, "sf_rubber", 4)
    bar((1.7, -0.6, 0.05), (2.6, -0.4, 0.05), 0.04, "sf_rubber", 4)

    return sf.finish("gen", 1400, ao_dist=1.0, ao_strength=0.35)


def drum():
    sf.setup(45)
    lathe([(0.0, 0.0), (0.26, 0.0), (0.3, 0.06), (0.3, 0.84), (0.26, 0.9), (0.12, 0.93), (0.0, 0.93)], (0, 0, 0), "sf_white", 12)
    cyl(0.305, 0.12, (0, 0, 0.18), "sf_graphite", 12)
    cyl(0.305, 0.05, (0, 0, 0.6), "sf_glow_c", 12)
    cyl(0.305, 0.12, (0, 0, 0.66), "sf_graphite", 12)
    cyl(0.07, 0.06, (0.1, 0.06, 0.92), "sf_orange", 6)
    flat((0.22, 0.04, 0.2), (0, -0.29, 0.32), "sf_orange")

    return sf.finish("drum", 600, ao_dist=0.6, ao_strength=0.3)


def lamp():
    sf.setup(46)
    cyl(0.55, 0.35, (0, 0, 0), "sf_graphite", 6)
    cyl(0.4, 0.2, (0, 0, 0.35), "sf_grey_dark", 6)
    cyl(0.22, 5.6, (0, 0, 0.55), "sf_white_dark", 6, top=0.14)

    for a in (0, 120, 240):
        g = k.box("ls", (0.05, 0.05, 4.6), (0, 0, 0), sf.c("sf_glow_c"))
        k.move(g, 0.19, 0, 0.9)
        k.taper(g, 0.7, 0.9, 5.5, "x")
        k.rotate(g, a)
        add(g)

    g = group(lambda: (bx((1.6, 0.5, 0.36), (0.6, 0, 0), "sf_grey_dark", 0.06), flat((1.2, 0.36, 0.04), (0.7, 0, -0.03), "sf_glow_a"), flat((0.06, 0.52, 0.06), (1.3, 0, 0.15), "sf_glow_c")))

    for p in g:
        k.rotate(p, -8, "Y")

    shift(g, -0.1, 0, 6.05)
    cyl(0.08, 0.6, (-0.05, 0, 6.3), "sf_steel_dark", 6)
    cyl(0.09, 0.1, (-0.05, 0, 6.9), "sf_glow_r", 6)

    return sf.finish("lamp", 1000, ao_dist=0.8, ao_strength=0.25, cull=False)


def beacon():
    sf.setup(47)
    cyl(0.16, 0.9, (0, 0, 0), "sf_yellow", 8)

    for z in (0.2, 0.5):
        cyl(0.165, 0.12, (0, 0, z), "sf_black", 8)

    cyl(0.12, 0.16, (0, 0, 0.9), "sf_glow_a", 8)
    cyl(0.13, 0.03, (0, 0, 1.06), "sf_graphite", 8)
    cyl(0.26, 0.05, (0, 0, 0), "sf_graphite", 8)

    return sf.finish("beacon", 300, ao_dist=0.5, ao_strength=0.2, dirt=False)


def barrier():
    sf.setup(48)
    prof = [(-0.42, 0), (0.42, 0), (0.42, 0.2), (0.28, 0.55), (0.22, 0.95), (0.12, 1.08), (-0.12, 1.08), (-0.22, 0.95), (-0.28, 0.55), (-0.42, 0.2)]
    sweep(prof, 2.7, (0, 0, 0), "sf_grey_dark", axis="y")
    k.rotate(sf.parts[-1], 90)
    flat((2.72, 0.26, 0.05), (0, 0, 1.06), "sf_white_dark")

    for sy in (-1, 1):
        g = k.box("bg", (2.5, 0.04, 0.07), (0, 0, 0), sf.c("sf_glow_c"))
        k.move(g, 0, sy * 0.255, 0.74)
        add(g)
        flat((2.4, 0.03, 0.22), (0, sy * 0.36, 0.25), "sf_orange")

    for sx in (-1, 1):
        cyl(0.2, 1.3, (sx * 1.45, 0, 0), "sf_graphite", 6)
        cyl(0.13, 0.1, (sx * 1.45, 0, 1.3), "sf_glow_a", 6)

    return sf.finish("barrier", 800, ao_dist=1.0, ao_strength=0.35)


def fence():
    sf.setup(49)
    L = 4.0
    flat((L, 0.3, 0.18), (0, 0, 0), "sf_graphite")

    for x in (-L / 2 + 0.12, L / 2 - 0.12):
        cyl(0.13, 2.4, (x, 0, 0), "sf_grey_dark", 6)
        cyl(0.17, 0.25, (x, 0, 2.3), "sf_graphite", 6)
        cyl(0.1, 0.1, (x, 0, 2.55), "sf_glow_c", 6)

        for z in (0.55, 1.15, 1.75):
            cyl(0.15, 0.08, (x, 0, z), "sf_glow_c", 6)

    for z in (0.59, 1.19, 1.79):
        flat((L - 0.4, 0.025, 0.025), (0, 0, z), "sf_glow_c")

    flat((0.5, 0.04, 0.3), (0.9, -0.17, 0.0), "sf_yellow")

    return sf.finish("fence", 700, ao_dist=0.5, ao_strength=0.15, cull=False, dirt=False)


def sign():
    sf.setup(50)
    cyl(0.3, 0.2, (0, 0, 0), "sf_graphite", 6)
    bx((0.16, 0.16, 1.5), (0, 0.05, 0.2), "sf_grey_dark", 0.02)
    bx((2.5, 0.1, 1.3), (0, 0.08, 1.45), "sf_graphite", 0.03)
    flat((2.3, 0.02, 1.1), (0, 0.02, 1.55), "sf_glow_c")

    for i, (w, z) in enumerate(((1.4, 2.4), (0.9, 2.22), (1.6, 1.95), (1.1, 1.78), (0.7, 1.61))):
        flat((w, 0.02, 0.06), (-1.0 + w / 2, 0.0, z), "sf_holo_line")

    for i in range(3):
        x = 0.55 + i * 0.22
        sweep([(x, 1.75), (x + 0.15, 1.95), (x, 2.15), (x - 0.07, 2.15), (x + 0.08, 1.95), (x - 0.07, 1.75)], 0.02, (0, -0.005, 0), "sf_holo_line", axis="y")

    flat((2.5, 0.06, 0.05), (0, 0.06, 2.75), "sf_glow_m")

    return sf.finish("sign", 800, ao_dist=0.5, ao_strength=0.2, cull=False)


def solar():
    sf.setup(51)

    for x in (-2.4, 0, 2.4):
        cyl(0.06, 1.3, (x, 0.5, 0), "sf_grey_dark", 6)
        cyl(0.06, 0.7, (x, -0.5, 0), "sf_grey_dark", 6)
        bx((0.3, 0.3, 0.2), (x, 0.5, 0), "sf_conc_dark", 0.0)
        bx((0.3, 0.3, 0.2), (x, -0.5, 0), "sf_conc_dark", 0.0)

    g = group(lambda: (flat((6.0, 2.0, 0.06), (0, 0, 0), "sf_glass"), flat((6.1, 2.1, 0.04), (0, 0, -0.04), "sf_grey")))

    for i in range(1, 6):
        g.append(flat((0.03, 2.0, 0.012), (-3 + i, 0, 0.06), "sf_grey"))

    g.append(flat((6.0, 0.03, 0.012), (0, 0, 0.06), "sf_grey"))

    for p in g:
        k.rotate(p, 24, "X")

    shift(g, 0, 0, 1.05)

    return sf.finish("solar", 900, ao_dist=0.8, ao_strength=0.25, cull=False)


def hatch():
    sf.setup(52)
    bx((1.4, 1.4, 0.4), (0, 0, 0), "sf_conc_dark", 0.04)
    bx((1.1, 1.1, 0.15), (0, 0, 0.4), "sf_grey_dark", 0.02)
    sf.grille(0.9, 0.12, (0, -0.56, 0.42))
    flat((0.9, 0.9, 0.04), (0, 0, 0.55), "sf_vent_dark")
    flat((0.3, 0.08, 0.06), (0, 0.4, 0.58), "sf_yellow")

    return sf.finish("hatch", 400, ao_dist=0.6, ao_strength=0.3)


def console():
    sf.setup(53)
    bx((0.9, 0.6, 1.0), (0, 0, 0), "sf_grey", 0.03)
    k.taper(sf.parts[-1], 0.85, 0, 1.0, "y")
    g = group(lambda: (bx((0.95, 0.12, 0.65), (0, 0, 0), "sf_graphite", 0.02), flat((0.78, 0.02, 0.48), (0, -0.065, 0.08), "sf_glow_c")))

    for p in g:
        k.rotate(p, 20, "X")

    shift(g, 0, -0.05, 1.0)
    flat((0.7, 0.04, 0.2), (0, -0.3, 0.75), "sf_graphite")
    flat((0.6, 0.045, 0.04), (0, -0.31, 0.82), "sf_glow_c")
    hazard(0.88, 0.1, (0, -0.31, 0.05), 0.02, 0.15)

    return sf.finish("console", 600, ao_dist=0.6, ao_strength=0.3)


def tankette():
    sf.setup(54)

    for x in (-1.2, 1.2):
        bx((0.4, 1.5, 0.6), (x, 0, 0), "sf_conc_dark", 0.03)

    hcyl(0.75, 3.6, (0, 0, 1.25), "sf_white_dark", 12, axis="X")

    for sx in (-1, 1):
        cap = lathe([(0.75, 0), (0.6, 0.3), (0, 0.42)], (0, 0, 0), "sf_white_dark", 12)
        k.rotate(cap, 90 * sx, "Y")
        k.move(cap, sx * 1.8, 0, 1.25)
        hcyl(0.77, 0.12, (sx * 1.2, 0, 1.25), "sf_grey_dark", 12, axis="X")

    flat((1.2, 0.05, 0.4), (0, -0.74, 1.1), "sf_red")
    flat((0.8, 0.055, 0.12), (0, -0.75, 1.24), "sf_white")
    cyl(0.12, 0.4, (0.6, 0, 1.95), "sf_steel_dark", 8)
    hcyl(0.18, 0.05, (0.6, 0, 2.38), "sf_yellow", 8, axis="Y")
    bar((-1.5, 0, 1.0), (-2.3, 0, 0.2), 0.08, "sf_pipe", 6)

    return sf.finish("tankette", 1200, ao_dist=1.0, ao_strength=0.35)


def spool():
    sf.setup(55)
    cyl(0.62, 0.22, (0, 0, 0), "sf_graphite", 8)
    lathe([(0.0, 0.0), (0.42, 0.0), (0.48, 0.15), (0.48, 1.35), (0.36, 1.6), (0.12, 1.68), (0.0, 1.68)], (0, 0, 0.22), "sf_white", 10)

    for z in (0.55, 1.05):
        cyl(0.49, 0.1, (0, 0, z), "sf_glow_c", 10)
        cyl(0.5, 0.08, (0, 0, z + 0.12), "sf_graphite", 10)

    for a in (0, 120, 240):
        g = k.box("sp", (0.1, 0.12, 1.3), (0, 0, 0), sf.c("sf_grey_dark"))
        k.move(g, 0.5, 0, 0.3)
        k.rotate(g, a)
        add(g)

    cyl(0.12, 0.12, (0, 0, 1.88), "sf_orange", 6)

    return sf.finish("spool", 900, ao_dist=0.6, ao_strength=0.3)


def antenna():
    sf.setup(56)

    for i in range(3):
        a = 2 * math.pi * i / 3
        bar((0, 0, 1.4), (math.cos(a) * 0.7, math.sin(a) * 0.7, 0), 0.03, "sf_grey_dark", 4)

    cyl(0.06, 3.2, (0, 0, 1.0), "sf_steel_dark", 6)
    bx((0.25, 0.25, 0.3), (0, 0, 1.2), "sf_graphite", 0.0)

    for z in (3.0, 3.6):
        bar((-0.5, 0, z), (0.5, 0, z), 0.015, "sf_steel_dark", 4)

    cyl(0.05, 0.08, (0, 0, 4.2), "sf_glow_r", 6)

    return sf.finish("antenna", 400, ao_dist=0.4, ao_strength=0.15, cull=False, dirt=False)


def rockmesh(seed, radius, squash, subdiv, color, bands, rough=0.22, n_band=1.2):
    r = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    off = [r.uniform(0, 100) for _ in range(6)]

    for v in bm.verts:
        p = v.co.copy()
        n = math.sin(p.x * 2.1 + off[0]) * math.cos(p.y * 1.7 + off[1]) + 0.5 * math.sin(p.z * 3.3 + off[2]) + 0.35 * math.sin((p.x + p.y) * 4.1 + off[3])
        k2 = 1 + n * rough
        v.co = Vector((p.x * radius[0] * k2, p.y * radius[1] * k2, max(p.z, -0.35) * radius[2] * k2 * squash))

    zs = [v.co.z for v in bm.verts]
    lo = min(zs)

    for v in bm.verts:
        v.co.z -= lo
        v.co.z = round(v.co.z / 0.18) * 0.18 * 0.25 + v.co.z * 0.75

    ob = k.lpm._object("rock", bm, sf.c(color))
    k.paint(ob, sf.c(bands[0]), lambda cc, nn, i: int(cc.z / n_band) % 3 == 1)
    k.paint(ob, sf.c(bands[1]), lambda cc, nn, i: int(cc.z / n_band) % 3 == 2 and nn.z < 0.6)
    k.paint(ob, sf.c("sf_rock_dark"), lambda cc, nn, i: nn.z < -0.3)

    return add(ob)



def boulder():
    sf.setup(61)
    rockmesh(5, (1.6, 1.2, 1.0), 1.0, 3, "sf_rock", ("sf_rock_light", "sf_rock_dark"), 0.25, 0.5)

    return sf.finish("boulder", 800, ao_dist=1.5, ao_strength=0.35, dirt=False, cull=False)


def pebbles():
    sf.setup(63)
    r = random.Random(4)

    for i in range(6):
        rockmesh(20 + i, (r.uniform(0.25, 0.5), r.uniform(0.2, 0.4), r.uniform(0.15, 0.3)), 1.0, 2, "sf_rock" if i % 2 else "sf_basalt", ("sf_rock_light", "sf_rock_dark"), 0.25, 0.2)
        shift(sf.parts[-1], r.uniform(-1.2, 1.2), r.uniform(-1.0, 1.0), 0)

    return sf.finish("pebbles", 600, ao_dist=0.5, ao_strength=0.3, dirt=False, cull=False)


def spire():
    sf.setup(64)
    r = random.Random(7)
    z = 0.0
    rad = 2.6
    tiers = [(1.8, "sf_rock"), (0.6, "sf_rock_pale"), (2.2, "sf_rock_dark"), (0.5, "sf_rock_light"), (1.9, "sf_rock"), (0.5, "sf_rock_pale"), (1.6, "sf_rock_light"), (0.4, "sf_rock")]

    for h, col in tiers:
        top = rad * r.uniform(0.82, 0.95)
        ob = cyl(rad, h, (r.uniform(-0.12, 0.12), r.uniform(-0.12, 0.12), z), col, 9, top=top, rot=r.uniform(0, 40))

        for v in ob.data.vertices:
            v.co.x += r.uniform(-0.18, 0.18)
            v.co.y += r.uniform(-0.18, 0.18)

        if h < 0.7:
            k.scale(ob, 1.07, 1.07, 1.0, (0, 0, z))

        z += h
        rad = top

    lathe([(rad, 0), (rad * 0.8, 0.5), (0.3, 0.8), (0, 0.85)], (0, 0, z), "sf_rock_dark", 9)
    rockmesh(31, (1.3, 1.0, 0.8), 1.0, 2, "sf_rock", ("sf_rock_light", "sf_rock_dark"), 0.25, 0.4)
    shift(sf.parts[-1], 2.4, -0.6, 0)

    return sf.finish("spire", 1500, building=False, ao_dist=2.0, ao_strength=0.35, dirt=False, cull=False)


def mesa():
    sf.setup(65)
    r = random.Random(11)
    n = 14
    base = [(math.cos(2 * math.pi * i / n) * 14 * r.uniform(0.85, 1.1), math.sin(2 * math.pi * i / n) * 9 * r.uniform(0.85, 1.1)) for i in range(n)]
    z = 0.0
    tiers = [(3.0, "sf_rock_dark"), (0.8, "sf_rock_pale"), (3.4, "sf_rock"), (0.7, "sf_rock_light"), (3.2, "sf_rock"), (0.9, "sf_rock_pale"), (2.6, "sf_rock_light")]
    sc = 1.0

    for h, col in tiers:
        nxt = sc * r.uniform(0.9, 0.97)
        pts = [(x * sc + r.uniform(-0.3, 0.3), y * sc + r.uniform(-0.3, 0.3)) for x, y in base]
        ob = sweep(pts, h, (0, 0, z), col, axis="z")

        for v in ob.data.vertices:
            if v.co.z > z + h * 0.5:
                v.co.x *= nxt / sc
                v.co.y *= nxt / sc

        z += h
        sc = nxt

    for i in range(3):
        rockmesh(40 + i, (2.5, 2.0, 1.6), 1.0, 2, "sf_rock", ("sf_rock_light", "sf_rock_dark"), 0.25, 0.6)
        a = r.uniform(0, 6.28)
        shift(sf.parts[-1], math.cos(a) * 13, math.sin(a) * 8.5, 0)

    return sf.finish("mesa", 3000, building=False, ao_dist=3.0, ao_strength=0.3, dirt=False, cull=False)


def crystal():
    sf.setup(66)
    r = random.Random(12)
    cyl(1.0, 0.25, (0, 0, -0.05), "sf_rock_dark", 7)

    for i in range(7):
        h = r.uniform(0.8, 2.6) * (1.4 if i == 0 else 1.0)
        rad = r.uniform(0.14, 0.3) * (1.4 if i == 0 else 1.0)
        col = "sf_crystal_v" if i % 3 else "sf_crystal_t"
        a = r.uniform(0, 6.28)
        d = 0 if i == 0 else r.uniform(0.25, 0.75)
        body = cyl(rad, h * 0.8, (0, 0, 0), col, 6, top=rad * 0.85)
        tip = cyl(rad * 0.85, h * 0.25, (0, 0, h * 0.8), "sf_glow_m" if col == "sf_crystal_v" else "sf_glow_c", 6, top=0.01)

        for p in (body, tip):
            k.rotate(p, r.uniform(8, 32) * (0 if i == 0 else 1), "Y")
            k.rotate(p, math.degrees(a))
            k.move(p, math.cos(a) * d, math.sin(a) * d, -0.05)

    return sf.finish("crystal", 600, building=False, ao_dist=0.8, ao_strength=0.3, dirt=False, cull=False)


def fungus():
    sf.setup(67)
    r = random.Random(14)

    for i in range(5):
        h = r.uniform(0.9, 2.6) * (1.3 if i == 0 else 1.0)
        cr = h * r.uniform(0.32, 0.45)
        a = r.uniform(0, 6.28)
        d = 0 if i == 0 else r.uniform(0.6, 1.3)
        x, y = math.cos(a) * d, math.sin(a) * d
        lean = r.uniform(-0.25, 0.25)
        lathe([(0.0, 0.0), (h * 0.09, 0.0), (h * 0.06, h * 0.4), (h * 0.07, h * 0.85), (0.0, h * 0.86)], (x, y, 0), "sf_flora", 7)
        lathe([(0.0, h * 0.84), (cr, h * 0.86), (cr * 0.95, h * 0.95), (cr * 0.6, h * 1.08), (0.0, h * 1.12)], (x, y, 0), "sf_cap", 9)
        lathe([(cr * 0.9, h * 0.855), (cr * 0.25, h * 0.83), (0.0, h * 0.83)], (x, y, 0), "sf_glow_c" if i % 2 else "sf_glow_m", 9)

        for p in sf.parts[-3:]:
            k.rotate(p, math.degrees(lean), "X", (x, y, 0))

        for j in range(3):
            b = r.uniform(0, 6.28)
            flat((0.06, 0.06, 0.06), (x + math.cos(b) * cr * 0.5, y + math.sin(b) * cr * 0.5, h * 1.0), "sf_glow_g")

    return sf.finish("fungus", 1200, building=False, ao_dist=0.8, ao_strength=0.3, dirt=False, cull=False)


ALL = {
    "crate": crate,
    "cellrack": cellrack,
    "pallet": pallet,
    "gen": gen,
    "drum": drum,
    "lamp": lamp,
    "beacon": beacon,
    "barrier": barrier,
    "fence": fence,
    "sign": sign,
    "solar": solar,
    "hatch": hatch,
    "console": console,
    "tankette": tankette,
    "spool": spool,
    "antenna": antenna,
    "boulder": boulder,
    "pebbles": pebbles,
    "spire": spire,
    "mesa": mesa,
    "crystal": crystal,
    "fungus": fungus,
}
