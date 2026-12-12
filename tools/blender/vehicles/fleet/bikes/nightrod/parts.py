import json
import os
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1 :]
folder, out = args[0], args[1]
info = json.load(open(os.path.join(folder, "split.json")))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
colours = {"body": (0.5, 0.5, 0.5), "wheelF": (1, 0.1, 0.1), "wheelR": (0.1, 0.3, 1), "fork": (0.1, 0.9, 0.2)}
offsets = {"body": (0, 0, 0), "wheelF": tuple(info["front"]), "wheelR": tuple(info["rear"]), "fork": tuple(info["head"] or (0, 0, 0))}
steer = float(os.environ.get("STEER", "0"))

for name, col in colours.items():
    path = os.path.join(folder, name + ".glb")

    if not os.path.exists(path):
        continue

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)

    for o in set(bpy.data.objects) - before:
        if o.type != "MESH":
            continue

        m = bpy.data.materials.new(name)
        m.diffuse_color = (*col, 1)
        o.data.materials.clear()
        o.data.materials.append(m)
        x, y, z = offsets[name]
        o.location = Vector((x, -z, y)) + o.location

cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
cam.ortho_scale = 2.7
c = bpy.data.objects.new("c", cam)
scene.collection.objects.link(c)
scene.camera = c
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.color_type = "MATERIAL"
scene.render.resolution_x = 1100
scene.render.resolution_y = 650

for name, eye in (("side", (5, 0, 0.6)), ("q", (3.5, -3.5, 2.0)), ("front", (0, -5, 1.0)), ("top", (0.01, 0, 5))):
    c.location = eye
    c.rotation_euler = (Vector((0, 0, 0.55)) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = f"{out}_{name}.png"
    bpy.ops.render.render(write_still=True)
