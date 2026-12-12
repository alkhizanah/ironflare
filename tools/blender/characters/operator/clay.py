import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

argv = sys.argv[sys.argv.index("--") + 1 :]
GLB, OUT, SHOTS = argv[0], argv[1], json.loads(argv[2])
MODE = argv[3] if len(argv) > 3 else "clay"
sys.argv = [sys.argv[0], "--", GLB, OUT, os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate.json")]

import silhouette as sil


def main():
    os.makedirs(OUT, exist_ok=True)
    arm, meshes = sil.load()
    sil.pose(arm)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "TEXTURE" if MODE == "texture" else "SINGLE"
    sc.display.shading.single_color = (0.62, 0.62, 0.64)
    sc.display.shading.show_cavity = True
    sc.display.shading.cavity_type = "BOTH"
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    world.color = (0.12, 0.14, 0.2)
    sc.world = world
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"

    for name, (az, cz, span, w, h) in SHOTS.items():
        sc.render.resolution_x, sc.render.resolution_y = w, h
        cam.data.ortho_scale = span
        cam.data.sensor_fit = "VERTICAL" if h >= w else "HORIZONTAL"
        a = math.radians(az)
        cam.location = Vector((math.sin(a), -math.cos(a), 0)) * 10 + Vector((0, 0, cz))
        cam.rotation_euler = (math.radians(90), 0, a)
        sc.render.filepath = os.path.join(OUT, f"{name}.png")
        bpy.ops.render.render(write_still=True)


main()
