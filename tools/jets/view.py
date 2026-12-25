import json
import math
import sys

import bpy
from mathutils import Matrix, Vector

path, out, pose, wide, tall = sys.argv[sys.argv.index("--") + 1:][:5]
views = sys.argv[sys.argv.index("--") + 6:] or ["front", "rear", "cockpit"]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=path)
scene = bpy.context.scene

for a in [o for o in scene.objects if o.animation_data]:
    a.animation_data_clear()

if pose != "none":
    report = json.load(open(pose))
    lift = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    change = lift @ Matrix(report["pose"]) @ lift.inverted()

    for o in [o for o in scene.objects if o.parent is None]:
        o.matrix_world = change @ o.matrix_world

bpy.context.view_layer.update()
spots = [o.matrix_world @ Vector(c) for o in scene.objects if o.type == "MESH" for c in o.bound_box]
low = [min(p[k] for p in spots) for k in range(3)]
high = [max(p[k] for p in spots) for k in range(3)]

if pose != "none":
    size = report["size"]
    low, high = [-size[0] / 2, -size[2] / 2, 0], [size[0] / 2, size[2] / 2, size[1]]

reach = max(high[0] - low[0], high[1] - low[1])
mid = Vector((0, 0, (low[2] + high[2]) / 2))
world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.7, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.7
scene.world = world
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.2
sun.rotation_euler = (math.radians(38), math.radians(12), math.radians(35))
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens = 60
scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items else "BLENDER_EEVEE_NEXT"
scene.render.resolution_x, scene.render.resolution_y = int(wide), int(tall)
scene.view_settings.view_transform = "Standard"
places = {
    "front": ((0.95, -1.35, 0.55), 0, 1.25),
    "rear": ((-0.95, 1.35, 0.5), 0, 1.25),
    "top": ((0.01, -0.35, 1.7), 0, 1.25),
    "under": ((0.7, -1.0, -0.9), 0, 1.25),
    "side": ((1.7, 0.0, 0.1), 0, 1.25),
    "cockpit": ((0.55, -0.75, 0.6), -0.27, 0.5),
    "engine": ((-0.45, 0.9, 0.35), 0.4, 0.5),
}

for v in views:
    way, along, far = places[v]
    aim = mid + Vector((0, along * (high[1] - low[1]), 0))
    cam.location = aim + Vector(way).normalized() * reach * far * 1.55
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = f"{out}.{v}.png"
    bpy.ops.render.render(write_still=True)
