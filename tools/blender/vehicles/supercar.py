import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import vkit as v

k = v.k
lpm = v.lpm
c = v.c
OUT = os.environ.get("OUT", "/tmp/supercar")
PAINT = os.environ.get("PAINT", "car_orange")
ACCENT = os.environ.get("ACCENT", "car_yellow")

R = 0.34
TYRE_W = 0.29
FRONT_Y = -1.36
REAR_Y = 1.30
HALF = 1.03
TRACK = HALF - TYRE_W / 2 - 0.035

BODY = [
    (-2.36, 0.80, 0.17, 0.30, 0.42, 0.02),
    (-2.22, 0.93, 0.13, 0.37, 0.55, 0.05),
    (-1.90, 0.99, 0.12, 0.47, 0.70, 0.10),
    (-1.36, 1.02, 0.12, 0.58, 0.80, 0.12),
    (-0.95, 1.00, 0.12, 0.57, 0.77, 0.07),
    (-0.40, 0.96, 0.12, 0.52, 0.75, 0.03),
    (0.25, 0.99, 0.12, 0.57, 0.79, 0.03),
    (0.80, 1.03, 0.12, 0.65, 0.87, 0.03),
    (1.30, HALF, 0.13, 0.70, 0.91, 0.04),
    (1.90, 1.01, 0.16, 0.68, 0.88, 0.03),
    (2.34, 0.95, 0.24, 0.64, 0.84, 0.02),
]

CANOPY = [
    (-1.02, 0.80, 0.72, 0.69, 0.71),
    (-0.30, 0.79, 0.57, 0.70, 1.10),
    (0.35, 0.81, 0.57, 0.74, 1.12),
    (1.05, 0.74, 0.47, 0.79, 0.92),
    (1.72, 0.60, 0.40, 0.82, 0.86),
]


def body():
    stations = [(y, v.body_section(w, zb, zs, zt, dip)) for y, w, zb, zs, zt, dip in BODY]
    ob = v.loft("body", stations, c(PAINT))
    k.paint(ob, c("carbon"), lambda cc, n, i: cc.z < 0.24)
    v.arches(ob, [(FRONT_Y, R), (REAR_Y, R)], R * 1.12, HALF + 0.02, depth=0.55)

    return ob


def canopy():
    stations = [(y, v.canopy_section(wb, wt, zb, zt)) for y, wb, wt, zb, zt in CANOPY]
    ob = v.loft("canopy", stations, c(PAINT))
    k.paint(ob, c("glass"), lambda cc, n, i: cc.y < 0.62 and (n.z < 0.8 or cc.y < -0.28))
    k.paint(ob, c("carbon"), lambda cc, n, i: -0.28 <= cc.y < 0.62 and n.z >= 0.8)
    k.paint(ob, c("carbon"), lambda cc, n, i: cc.y > 0.95 and n.z > 0.5)

    return ob


def mirror(parts, name, size, at, color, rot=None):
    for sx in (-1, 1):
        ob = k.beveled_box(name, size, (sx * at[0], at[1], at[2]), c(color), bevel=min(size) * 0.25)

        if rot:
            for deg, axis in rot:
                lpm.rotate(ob, deg * (sx if axis in ("Y", "Z") else 1), axis, about=(sx * at[0], at[1], at[2]))

        parts.append(ob)


def details():
    p = []
    p.append(k.beveled_box("splitter", (1.78, 0.36, 0.04), (0, -2.22, 0.09), c("carbon"), bevel=0.012))
    p.append(k.beveled_box("intake_c", (0.66, 0.05, 0.12), (0, -2.365, 0.19), c("void"), bevel=0.01))
    mirror(p, "intake", (0.34, 0.05, 0.16), (0.58, -2.335, 0.18), "void", [(-14, "Z")])
    mirror(p, "intake_fin", (0.02, 0.06, 0.15), (0.58, -2.35, 0.18), "carbon", [(-14, "Z")])
    mirror(p, "lamp_bed", (0.40, 0.14, 0.09), (0.60, -2.27, 0.40), "carbon", [(-38, "X"), (-12, "Z")])
    mirror(p, "lamp", (0.32, 0.05, 0.05), (0.60, -2.315, 0.425), "headlight", [(-38, "X"), (-12, "Z")])
    mirror(p, "drl", (0.34, 0.04, 0.02), (0.60, -2.30, 0.395), "headlight", [(-38, "X"), (-12, "Z")])
    mirror(p, "skirt", (0.07, 1.62, 0.10), (HALF - 0.02, -0.06, 0.12), "carbon")
    mirror(p, "side_intake", (0.10, 0.62, 0.24), (0.98, 0.52, 0.32), "void", [(4, "Z")])
    mirror(p, "intake_blade", (0.05, 0.70, 0.05), (1.02, 0.50, 0.50), PAINT, [(4, "Z")])
    mirror(p, "mirror_stalk", (0.16, 0.05, 0.04), (0.88, -0.78, 0.76), "carbon")
    mirror(p, "mirror", (0.15, 0.10, 0.09), (0.98, -0.80, 0.78), PAINT)
    p.append(k.beveled_box("tail_panel", (1.82, 0.06, 0.26), (0, 2.34, 0.31), c("carbon"), bevel=0.01))
    mirror(p, "tail", (0.62, 0.05, 0.05), (0.52, 2.35, 0.64), "taillight")
    p.append(k.beveled_box("tail_bar", (0.36, 0.05, 0.035), (0, 2.355, 0.645), c("taillight"), bevel=0.008))

    for i in range(5):
        x = (i - 2) * 0.22
        p.append(k.box("fin", (0.03, 0.20, 0.10), (x, 2.31, 0.25), c("carbon")))

    for sx in (-1, 1):
        pipe = lpm.prism("pipe", 12 if v.MID else 8, 0.055, 0.12, (0, 0, 0), c("steel_dark"))
        lpm.rotate(pipe, -90, "X")
        lpm.move(pipe, sx * 0.13, 2.30, 0.43)
        p.append(pipe)
        hole = lpm.prism("pipe_in", 12 if v.MID else 8, 0.038, 0.02, (0, 0, 0), c("void"))
        lpm.rotate(hole, -90, "X")
        lpm.move(hole, sx * 0.13, 2.41, 0.43)
        p.append(hole)

    for sx in (-1, 1):
        strut = k.beveled_box("strut", (0.05, 0.10, 0.24), (sx * 0.55, 1.98, 0.84), c("carbon"), bevel=0.01)
        p.append(strut)
        plate = k.beveled_box("endplate", (0.03, 0.40, 0.16), (sx * 0.84, 2.04, 1.01), c(PAINT), bevel=0.01)
        p.append(plate)

    wing = k.beveled_box("wing", (1.70, 0.36, 0.045), (0, 2.04, 1.06), c("carbon"), bevel=0.012)
    lpm.rotate(wing, -7, "X", about=(0, 2.04, 1.08))
    p.append(wing)

    for i in range(4):
        y = 1.18 + i * 0.12
        louv = k.box("louvre", (0.70, 0.05, 0.02), (0, y, 0.0), c("carbon"))
        top = 0.92 - (y - 1.05) * (0.92 - 0.86) / (1.72 - 1.05) + 0.004
        lpm.move(louv, 0, 0, top)
        p.append(louv)

    return p


def main():
    bpy = v.bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    k.harmonize("#c9c2b4", amount=0.08, accents=(PAINT, ACCENT, "taillight", "headlight"), accent_amount=0.0)
    parts = [body(), canopy()] + details()

    for p in parts[2:]:
        if p.name.startswith(("splitter", "wing", "endplate", "mirror", "tail_panel")):
            k.chamfer(p, 0.01, 30, 1)

    car = k.finish("body", parts, ground=False, center=False)
    k.bake_ao(car, strength=0.45, samples=16, distance=0.8)
    os.makedirs(OUT, exist_ok=True)
    k.export(car, os.path.join(OUT, "body.glb"))
    wheel = v.wheel("wheel", R, TYRE_W)
    k.export(wheel, os.path.join(OUT, "wheel.glb"))
    cal = v.caliper("caliper", R, TYRE_W, ACCENT)
    k.export(cal, os.path.join(OUT, "caliper.glb"))
    show = []

    for y in (FRONT_Y, REAR_Y):
        for sx in (-1, 1):
            w = wheel.copy()
            w.data = wheel.data.copy()
            bpy.context.collection.objects.link(w)
            w.location = (sx * TRACK, y, R)

            if sx > 0:
                w.rotation_euler = (0, 0, math.pi)

            show.append(w)

    k.preview([car] + show, os.path.join(OUT, "sheet.png"), res=720)
    stats = {p: k.stats(o)["tris"] for p, o in (("body", car), ("wheel", wheel), ("caliper", cal))}
    d = k.stats(car)["dims_m"]
    print("STATS", json.dumps({"tris": stats, "total": stats["body"] + 4 * (stats["wheel"] + stats["caliper"]), "dims": d}))
    print("FLEET", f".front = vec({-TRACK:.3f}, {R:.3f}, {-FRONT_Y:.3f}), .rear = vec({-TRACK:.3f}, {R:.3f}, {-REAR_Y:.3f})")


main()
