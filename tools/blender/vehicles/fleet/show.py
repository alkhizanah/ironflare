import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1 :]
folder, info_path, out = args[0], args[1], args[2]
views = args[3].split(",") if len(args) > 3 else ["q", "r"]
res = int(os.environ.get("SHOW_RES", "720"))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
info = json.load(open(info_path)) if os.path.exists(info_path) else {"hero": {}}
hero = info.get("hero") or {}


def load(path):
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in scene.objects if o not in before]

    root = [o for o in new if o.parent is None]
    holder = bpy.data.objects.new(os.path.basename(path), None)
    scene.collection.objects.link(holder)

    for o in root:
        o.parent = holder

    return holder, [o for o in new if o.type == "MESH"]


if os.path.isdir(folder):
    body, _ = load(os.path.join(folder, "body.glb"))

    for label, key in (("wheel", "front"), ("wheelR", "rear")):
        path = os.path.join(folder, f"{label}.glb")

        if not os.path.exists(path):
            path = os.path.join(folder, "wheel.glb")

        if not os.path.exists(path) or key not in hero:
            continue

        x, y, z = hero[key]

        for side in (1, -1):
            w, _ = load(path)
            w.matrix_world = Matrix.Translation((x * side, -z, y)) @ (Matrix.Rotation(math.pi, 4, "Z") if side < 0 else Matrix.Identity(4))

    gear = os.path.join(folder, "gear.glb")

    if os.path.exists(gear):
        load(gear)
else:
    load(folder)

meshes = [o for o in scene.objects if o.type == "MESH"]
lo = Vector((1e9,) * 3)
hi = -lo

for o in meshes:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        lo = Vector(map(min, lo, w))
        hi = Vector(map(max, hi, w))

ctr = (lo + hi) / 2
size = hi - lo

for o in meshes:
    for m in o.data.materials:
        if m and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    n.inputs["Roughness"].default_value = 1.0
                    n.inputs["Metallic"].default_value = 0.0

                    if "Specular IOR Level" in n.inputs:
                        n.inputs["Specular IOR Level"].default_value = 0.0

ground = bpy.data.meshes.new("g")
ground.from_pydata([(-500, -500, 0), (500, -500, 0), (500, 500, 0), (-500, 500, 0)], [], [(0, 1, 2, 3)])
g = bpy.data.objects.new("g", ground)
scene.collection.objects.link(g)
gm = bpy.data.materials.new("gm")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.32, 0.29, 0.25, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
ground.materials.append(gm)

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.2
sun.data.color = (1.0, 0.93, 0.82)
sun.data.angle = math.radians(3)
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)
world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.5, 0.66, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
scene.world = world
scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.cycles.use_denoising = True

try:
    import importlib.util

    sp = importlib.util.spec_from_file_location("dfgpu", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "gpu.py"))
    gm_ = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(gm_)
    gm_.enable(scene)
except Exception as e:
    print("GPUFAIL", e)

scene.view_settings.view_transform = "Standard"
scene.render.resolution_x = res
scene.render.resolution_y = int(res * 0.62)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens = 50
span = max(size.x, size.y, size.z)
dirs = {
    "q": Vector((-1.0, -1.25, 0.55)),
    "r": Vector((1.0, 1.3, 0.6)),
    "s": Vector((-1, 0, 0.12)),
    "w": Vector((-1, -0.35, 0.08)),
    "t": Vector((-0.3, -0.5, 1.4)),
    "f": Vector((0.0, -1.0, 0.18)),
    "b": Vector((0.0, 1.0, 0.25)),
}

for v in views:
    d = dirs[v].normalized()
    dist = span * {"w": 0.55, "f": 0.75, "b": 0.75}.get(v, 1.55)
    target = ctr.copy()

    if v == "w" and "front" in hero:
        x, y, z = hero["front"]
        target = Vector((x, -z, y))
        dist = hero.get("wheel", 0.35) * 5.5

    cam.location = target + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = dist * 20
    scene.render.filepath = f"{out}_{v}.png"
    bpy.ops.render.render(write_still=True)
