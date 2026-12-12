import math
import os
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index("--") + 1 :]
out = args[0]

bpy.ops.wm.read_factory_settings(use_empty=True)

import vparts as V

V.set_paint((0.24, 0.26, 0.17))
M = V.M
track = V.mat("Track", (0.09, 0.085, 0.08))
road = V.mat("RoadWheel", (0.33, 0.34, 0.26))

HL = 6.4
HW = 1.72
TW = 0.70
GROUND = 0.42


def hull_sections():
    rows = [
        (-HL / 2, 1.30, 0.62, 0.95),
        (-HL / 2 + 0.55, 1.62, 0.52, 1.28),
        (-HL / 2 + 1.4, 1.65, 0.50, 1.42),
        (HL / 2 - 0.4, 1.65, 0.50, 1.42),
        (HL / 2, 1.55, 0.58, 1.38),
    ]
    out = []

    for y, w, zb, zt in rows:
        pts = [(0.0, zb), (w - 0.05, zb), (w, zb + 0.05), (w, zt - 0.06), (w - 0.06, zt), (0.0, zt)]
        out.append((y, pts))

    return out


V.loft("hull", hull_sections(), M["paint"])

for sx in (1, -1):
    V.rbox(f"skirt{sx}", (sx * 1.74, 0.1, 1.0), (0.08, HL - 0.4, 0.74), M["paint"], 0.02)

    for k in range(22):
        V.cyl(f"bolt{sx}{k}", (sx * 1.785, -2.9 + k * 0.28, 1.31), 0.022, 0.02, "x", M["steel"], 6)

    for k in range(6):
        V.rbox(f"skirt_seam{sx}{k}", (sx * 1.745, -2.6 + k * 1.0, 1.05), (0.006, 0.01, 0.6), M["trim"], 0)

    for k in range(7):
        y = -2.55 + k * 0.82
        V.cyl(f"road{sx}{k}", (sx * 1.35, y, GROUND), 0.36, 0.24, "x", road, 18, 0.02)
        V.cyl(f"road_rub{sx}{k}", (sx * 1.35, y, GROUND), 0.40, 0.18, "x", M["tyre"], 18)
        V.cyl(f"road_hub{sx}{k}", (sx * 1.47, y, GROUND), 0.12, 0.04, "x", M["steel"], 10)

    V.cyl(f"sprocket{sx}", (sx * 1.35, 3.0, 0.62), 0.38, 0.24, "x", M["steel"], 14, 0.02)
    V.cyl(f"idler{sx}", (sx * 1.35, -3.05, 0.62), 0.34, 0.22, "x", road, 16, 0.02)

    for k in range(84):
        t = k / 84
        L = 6.1

        if t < 0.42:
            y = -L / 2 + t / 0.42 * L
            z = 0.04
            rot = 0.0
        elif t < 0.5:
            a = (t - 0.42) / 0.08 * math.pi
            y = L / 2 + math.sin(a) * 0.45
            z = 0.5 - math.cos(a) * 0.46
            rot = a
        elif t < 0.92:
            y = L / 2 - (t - 0.5) / 0.42 * L
            z = 0.98
            rot = math.pi
        else:
            a = (t - 0.92) / 0.08 * math.pi
            y = -L / 2 - math.sin(a) * 0.45
            z = 0.5 + math.cos(a) * 0.46
            rot = a

        link = V.rbox(f"link{sx}{k}", (0, 0, 0), (TW, 0.30, 0.07), track, 0)
        link.data.transform(Matrix.Translation((sx * 1.35, y, z)) @ Matrix.Rotation(rot, 4, "X"))
        grouser = V.rbox(f"grouser{sx}{k}", (0, 0, -0.045), (TW * 0.9, 0.06, 0.03), M["steel"], 0)
        grouser.data.transform(Matrix.Translation((sx * 1.35, y, z)) @ Matrix.Rotation(rot, 4, "X"))
        pad = V.rbox(f"pad{sx}{k}", (0, 0, -0.04), (TW * 0.35, 0.2, 0.025), M["tyre"], 0)
        pad.data.transform(Matrix.Translation((sx * 1.35, y, z)) @ Matrix.Rotation(rot, 4, "X"))
        horn = V.rbox(f"horn{sx}{k}", (0, 0, 0.07), (0.05, 0.12, 0.08), M["steel"], 0)
        horn.data.transform(Matrix.Translation((sx * 1.35, y, z)) @ Matrix.Rotation(rot, 4, "X"))

for sx in (1, -1):
    V.rbox(f"light{sx}", (sx * 1.25, -HL / 2 + 0.25, 1.15), (0.18, 0.08, 0.1), M["lamp"], 0.015)
    V.rbox(f"tail{sx}", (sx * 1.3, HL / 2, 1.2), (0.16, 0.05, 0.08), M["rear"], 0.01)
    V.rbox(f"exhaust{sx}", (sx * 0.9, HL / 2 + 0.02, 1.05), (0.5, 0.06, 0.2), M["trim"], 0.01)

for sx in (1, -1):
    V.rbox(f"weld_side{sx}", (sx * 1.655, 0, 1.4), (0.012, HL - 1.0, 0.012), M["trim"], 0)

for y in (-1.6, 0.0, 1.8):
    V.rbox(f"weld_deck{y}", (0, y, 1.425), (3.2, 0.012, 0.01), M["trim"], 0)

V.rbox("weld_turret", (0, -0.3, 2.11), (2.0, 0.012, 0.01), M["trim"], 0)

for k in range(5):
    V.rbox(f"deck_grille{k}", (0, 2.2 + k * 0.17, 1.43), (2.2, 0.06, 0.02), M["trim"], 0)

V.rbox("box_l", (1.25, 1.6, 1.55), (0.5, 1.1, 0.26), M["paint"], 0.03)
V.rbox("box_r", (-1.25, 1.6, 1.55), (0.5, 1.1, 0.26), M["paint"], 0.03)
V.rbox("tow", (0, -HL / 2 - 0.05, 0.75), (0.5, 0.1, 0.1), M["hook"], 0.02)

turret = [
    (-1.7, [(0.0, 1.45), (0.55, 1.45), (0.62, 1.72), (0.45, 1.98), (0.0, 1.98)]),
    (-1.1, [(0.0, 1.45), (1.15, 1.45), (1.25, 1.72), (1.05, 2.08), (0.0, 2.10)]),
    (0.4, [(0.0, 1.45), (1.30, 1.45), (1.36, 1.72), (1.22, 2.10), (0.0, 2.12)]),
    (1.5, [(0.0, 1.45), (1.20, 1.45), (1.24, 1.72), (1.12, 2.06), (0.0, 2.08)]),
]
V.loft("turret", turret, M["paint"])

for sx in (1, -1):
    for k in range(4):
        V.cyl(f"smoke{sx}{k}", (sx * (1.05 + k * 0.05), -0.9 + k * 0.12, 1.95), 0.05, 0.22, "y", M["trim"], 8)

    V.rbox(f"bustle{sx}", (sx * 0.6, 1.75, 1.82), (0.5, 0.35, 0.4), M["paint"], 0.03)

V.rbox("mantlet", (0, -1.85, 1.78), (0.8, 0.3, 0.46), M["paint"], 0.04)
V.cyl("barrel", (0, -3.75, 1.80), 0.085, 3.6, "y", M["paint"], 16)
V.cyl("sleeve_a", (0, -2.6, 1.80), 0.12, 0.7, "y", M["paint"], 16, 0.01)
V.cyl("sleeve_b", (0, -3.9, 1.80), 0.11, 0.6, "y", M["paint"], 16, 0.01)
V.cyl("evacuator", (0, -3.2, 1.80), 0.13, 0.4, "y", M["paint"], 16, 0.01)
V.cyl("muzzle", (0, -5.5, 1.80), 0.1, 0.12, "y", M["trim"], 16)
V.cyl("hatch_c", (0.55, 0.3, 2.16), 0.33, 0.08, "z", M["paint"], 20, 0.015)
V.cyl("hatch_l", (-0.55, 0.2, 2.15), 0.28, 0.06, "z", M["paint"], 18, 0.015)
V.rbox("sight", (0.55, -0.35, 2.25), (0.3, 0.35, 0.25), M["paint"], 0.03)
V.rbox("sight_glass", (0.55, -0.53, 2.25), (0.22, 0.01, 0.12), M["glass"], 0)
V.rbox("periscope", (-0.55, -0.45, 2.20), (0.25, 0.2, 0.12), M["trim"], 0.02)
V.rbox("mg_mount", (-0.55, 0.35, 2.28), (0.12, 0.25, 0.14), M["trim"], 0.02)
V.cyl("mg", (-0.55, -0.2, 2.33), 0.025, 0.8, "y", M["trim"], 8)
V.rbox("antenna_base", (-0.9, 1.4, 2.12), (0.08, 0.08, 0.08), M["trim"], 0)
V.cyl("antenna", (-0.9, 1.4, 2.9), 0.008, 1.5, "z", M["trim"], 6)
V.rbox("driver_hatch", (0.6, -2.4, 1.45), (0.45, 0.5, 0.05), M["paint"], 0.02)

V.finish(out)
