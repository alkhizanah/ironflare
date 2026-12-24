import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "kit"))

import dfkit as k
from mathutils import Matrix, Vector

OUT = os.environ.get("OUT", "/tmp/dfkit")
S = 10.0

shell = k.c("carbon")
plate = k.c("car_grey_dark")
edge = k.c("rim_dark")
bright = k.c("rim")
accent = k.c("ny_orange")
dark = k.c("tyre")
glass = k.c("ny_glass_light")

k.reset()
parts = []


def box(name, size, at, color, bevel=0.0, taper=(1.0, 1.0)):
    b = k.box(name, size, at, color, taper)

    if bevel:
        k.chamfer(b, bevel, segments=2)

    parts.append(b)

    return b


box("shell", (0.92, 1.25, 0.36), (0, 0, 0), shell, 0.09, (0.8, 0.9))
box("spine", (0.34, 1.02, 0.1), (0, -0.04, 0.35), plate, 0.03, (0.8, 0.94))
box("collar", (1.0, 0.16, 0.26), (0, -0.36, 0.03), edge, 0.03)
box("brow", (0.7, 0.13, 0.1), (0, 0.55, 0.31), plate, 0.03, (0.9, 0.7))

for i in range(4):
    box(f"fin{i}", (0.28, 0.045, 0.07), (0, -0.4 + i * 0.13, 0.44), dark, 0.008)

for side in (-1, 1):
    box(f"cheek{side}", (0.13, 0.62, 0.2), (side * 0.47, 0.12, 0.07), plate, 0.035, (0.8, 0.86))
    box(f"stripe{side}", (0.05, 0.44, 0.022), (side * 0.29, 0.1, 0.355), accent, 0.006)

    for j in range(2):
        parts.append(k._bar(f"screw{side}{j}", Vector((side * 0.27, -0.3 + j * 0.76, 0.34)), Vector((side * 0.27, -0.3 + j * 0.76, 0.385)), 0.035, bright, sides=8))

    root = Vector((side * 0.36, -0.42, 0.28))
    knee = root + Vector((side * 0.05, 0.05, 0.16))
    tip = knee + Vector((side * 0.2, 0.2, 0.42))
    parts.append(k._bar(f"boot{side}", root, knee, 0.055, dark, sides=8))
    parts.append(k._bar(f"whisker{side}", knee, tip, 0.022, edge, sides=6))
    parts.append(k._bar(f"bead{side}", tip, tip + Vector((side * 0.02, 0.02, 0.05)), 0.045, accent, sides=8))
    parts.append(k._bar(f"hose{side}", Vector((side * 0.18, -0.6, 0.2)), Vector((side * 0.26, -0.98, 0.08)), 0.045, dark, sides=8))

parts.append(k._bar("eye_ring", Vector((0, 0.58, 0.17)), Vector((0, 0.7, 0.17)), 0.17, edge, sides=16))
parts.append(k._bar("eye", Vector((0, 0.69, 0.17)), Vector((0, 0.715, 0.17)), 0.125, glass, sides=16))

ob = k.finish("df_drone_pod", parts, budget=2600, ground=False, center=False)
k.bake_ao(ob, strength=0.75, samples=48, distance=0.6)
print("STATS", k.stats(ob))
print("SHEET", k.preview([ob], os.path.join(OUT, "df_drone_pod_sheet.png")))
ob.data.transform(Matrix.Scale(1 / S, 4))
k.export(ob, os.path.join(OUT, "df_drone_pod.glb"))
