import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

out = os.path.expanduser("~/.cache/df-patches/race/near/render")
kind = sys.argv[sys.argv.index("--") + 1]
os.makedirs(out, exist_ok=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.transparent_max_bounces = 64
scene.render.film_transparent = True
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
background.inputs["Color"].default_value = (0.75, 0.82, 0.95, 1)
background.inputs["Strength"].default_value = 1.15

for o in list(bpy.data.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o)

sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 2.6
sun.color = (1.0, 0.94, 0.82)
sun_obj = bpy.data.objects.new("sun", sun)
scene.collection.objects.link(sun_obj)
cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam_obj = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

targets = []

if kind == "spruce":
    tree = bpy.data.objects["fir_sapling_medium_a_LOD0"]

    for k, (turn, height) in enumerate(((0.0, 1.0), (1.3, 0.93), (2.5, 0.85), (3.9, 0.97), (5.1, 0.74))):
        copy = tree.copy()
        copy.location = (0, k * 0.05, 0)
        copy.rotation_euler = (0, 0, turn)
        copy.scale = (1.0, 1.0, height)
        scene.collection.objects.link(copy)
        targets.append(copy)
elif kind == "broad":
    tree = bpy.data.objects["tree_small_02_LOD0"]

    for k, (turn, height) in enumerate(((0.0, 1.0), (2.1, 0.9), (4.2, 0.95))):
        copy = tree.copy()
        copy.location = (0, k * 0.05, 0)
        copy.rotation_euler = (0, 0, turn)
        copy.scale = (1.0, 1.0, height)
        scene.collection.objects.link(copy)
        targets.append(copy)
elif kind == "branch":
    twig = bpy.data.objects["fir_sapling_medium_twigs_a_LOD0"].copy()
    twig.location = (0, 0, 0)
    scene.collection.objects.link(twig)
    targets = [twig]
else:
    names = ["shrub_01_a_LOD0", "shrub_01_b_LOD0", "shrub_01_c_LOD0", "shrub_01_d_LOD0"]
    base = [bpy.data.objects[n] for n in names if n in bpy.data.objects]

    for k in range(14):
        source = base[k % len(base)]
        copy = source.copy()
        scene.collection.objects.link(copy)
        copy.location = ((k % 5 - 2) * 0.09 + 0.02 * (k % 3), (k % 3 - 1) * 0.07, -0.015 * (k % 4))
        copy.rotation_euler = (0, 0, k * 1.7)
        s = 1.0 - 0.28 * abs(k % 5 - 2) / 2
        copy.scale = (s, s, s)
        targets.append(copy)

for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = o not in targets

for o in targets:
    if o.name not in scene.collection.objects and not o.users_collection:
        scene.collection.objects.link(o)

    o.hide_render = False

    for c in o.users_collection:
        c.hide_render = False

bpy.context.view_layer.update()
points = [o.matrix_world @ Vector(c) for o in targets for c in o.bound_box]
lo = Vector([min(p[i] for p in points) for i in range(3)])
hi = Vector([max(p[i] for p in points) for i in range(3)])
mid = (lo + hi) / 2
size = hi - lo

if kind == "branch":
    cam.ortho_scale = max(size.x, size.y) * 1.02
    cam_obj.location = (mid.x, mid.y, hi.z + 10)
    cam_obj.rotation_euler = (0, 0, 0)
    sun_obj.rotation_euler = (math.radians(35), math.radians(-25), 0)
else:
    cam.ortho_scale = max(size.x, size.z) * 1.02
    cam_obj.location = (mid.x, lo.y - 20, mid.z)
    cam_obj.rotation_euler = (math.radians(90), 0, 0)
    sun_obj.rotation_euler = (math.radians(48), math.radians(-32), 0)

scene.render.filepath = os.path.join(out, f"{kind}_raw.png")
bpy.ops.render.render(write_still=True)
image = bpy.data.images.load(scene.render.filepath)
import numpy as np

w, h = image.size
px = np.array(image.pixels[:], np.float32).reshape(h, w, 4)
ys, xs = np.nonzero(px[..., 3] > 0.1)
crop = px[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
result = bpy.data.images.new("crop", crop.shape[1], crop.shape[0], alpha=True)
result.pixels = crop.reshape(-1).tolist()
result.filepath_raw = os.path.join(out, f"{kind}.png")
result.file_format = "PNG"
result.save()
print("RENDERED", kind, crop.shape[1], crop.shape[0], size[:])
