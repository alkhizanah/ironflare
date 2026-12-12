import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

argv = sys.argv[sys.argv.index("--") + 1 :]
GLB, OUT = argv[0], argv[1]
MODE = argv[2] if len(argv) > 2 else "flat"
sys.argv = [sys.argv[0], "--", GLB, OUT, os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate.json")]

import silhouette as sil


def main():
    os.makedirs(OUT, exist_ok=True)
    arm, meshes = sil.load()
    sil.pose(arm)
    lo, hi = sil.bounds(meshes)
    cam, mpp = sil.scene(hi.z)
    sc = bpy.context.scene
    sc.display.shading.color_type = "TEXTURE"
    sc.display.shading.light = "FLAT" if MODE == "flat" else "STUDIO"
    sc.world.color = (0.0103, 0.0168, 0.0331)
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.color_mode = "RGB"
    gate = json.load(open(os.path.join(os.path.dirname(GLB), "..", "gate", "gate.json")))

    for name, az in sil.VIEWS.items():
        sil.place(cam, az, mpp)
        shift = gate[name]["shift_px"] * mpp
        import math
        a = math.radians(az)
        from mathutils import Vector
        cam.location -= Vector((math.cos(a), math.sin(a), 0)) * shift
        sc.render.filepath = os.path.join(OUT, f"{MODE}_{name}.png")
        bpy.ops.render.render(write_still=True)

    print("FLAT done")


main()
