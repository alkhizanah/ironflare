import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1 :]
SOLDIER, GLB, RELIEF, OUT = argv[:4]
SHOTS = argv[4:]
SPREAD = tuple(float(x) for x in os.environ.get("SPREAD", "0,0").split(","))
RES = int(os.environ.get("RES", "900"))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SOLDIER)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

bpy.ops.import_scene.gltf(filepath=GLB)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
body = next(o for o in bpy.data.objects if o.type == "MESH" and len(o.data.vertices) > 200)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.view_settings.view_transform = "AgX"
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sky = sc.world.node_tree.nodes["Background"]
sky.inputs[0].default_value = (0.32, 0.38, 0.46, 1)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.6
sun.data.color = (1, 0.93, 0.82)
sun.rotation_euler = (math.radians(48), math.radians(8), math.radians(-35))
sc.collection.objects.link(sun)
floor = bpy.data.meshes.new("floor")
floor.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
ground = bpy.data.materials.new("g")
ground.use_nodes = True
ground.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.19, 0.17, 1)
floor.materials.append(ground)
sc.collection.objects.link(bpy.data.objects.new("floor", floor))
if os.environ.get("CUTOUT"):
    sc.render.film_transparent = True
    bpy.data.objects["floor"].hide_render = True

nt = body.data.materials[0].node_tree
bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
img = bpy.data.images.load(RELIEF)
img.colorspace_settings.name = "Non-Color"
tex, sep, join, flip, nm = (nt.nodes.new("ShaderNode" + n) for n in ("TexImage", "SeparateColor", "CombineColor", "Math", "NormalMap"))
tex.image = img
flip.operation = "SUBTRACT"
flip.inputs[0].default_value = 1
join.inputs[2].default_value = 0.93

for a, b in ((tex.outputs[0], sep.inputs[0]), (sep.outputs[1], flip.inputs[1]), (sep.outputs[0], join.inputs[0]), (flip.outputs[0], join.inputs[1]), (join.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"]), (sep.outputs[2], bs.inputs["Roughness"])):
    nt.links.new(a, b)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 70
ad = rig.animation_data_create()

for i, shot in enumerate(SHOTS):
    clip, frac, az, y, dist, w, h = shot.split(",")
    act = bpy.data.actions[clip]
    ad.action = act
    ad.action_slot = act.slots[0]
    lo, hi = act.frame_range
    sc.frame_set(int(lo + (hi - lo) * float(frac)))

    if SPREAD != (0, 0):
        held = {pb: pb.matrix.copy() for pb in rig.pose.bones}
        ad.action = None

        for pb, m in held.items():
            pb.matrix = m
            bpy.context.view_layer.update()

        for part, by in (("upper_arm", SPREAD[0]), ("thigh", SPREAD[1])):
            for side, sign in (("L", 1), ("R", -1)):
                pb = rig.pose.bones[f"DEF-{part}.{side}"]
                pb.matrix = Matrix.Translation((sign * by, 0, 0)) @ pb.matrix
                bpy.context.view_layer.update()

    a = math.radians(float(az))
    d = Vector((math.sin(a), -math.cos(a), 0.06))
    cam.location = Vector((0, 0, float(y))) + d * float(dist)
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = int(float(w) * RES), int(float(h) * RES)
    cam.data.sensor_fit = "VERTICAL"
    sc.render.filepath = os.path.join(OUT, f"{i}.png")
    bpy.ops.render.render(write_still=True)
