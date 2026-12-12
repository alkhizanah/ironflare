import os

import bpy
import numpy as np

SRC = os.path.expanduser(os.environ.get("SRC", "~/projects/ironflare/src/client/assets/characters/swat.glb"))
WORK = os.path.expanduser(os.environ.get("WORK", "~/.cache/df-patches/char/swat/work"))
RES = int(os.environ.get("RES", "2048"))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
arm.data.pose_position = "REST"
body = [o for o in bpy.data.objects if o.type == "MESH" and len(o.data.polygons) > 5000][0]

for o in list(bpy.data.objects):
    if o.type == "MESH" and o is not body:
        bpy.data.objects.remove(o)

sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.render.threads_mode = "FIXED"
sc.render.threads = 4
sc.world = bpy.data.worlds.new("w")
mat = bpy.data.materials.new("bake")
mat.use_nodes = True
tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
mat.node_tree.nodes.active = tex
body.data.materials.clear()
body.data.materials.append(mat)
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.context.view_layer.objects.active = body

for name, distance, samples in (("ao", 0.22, 96), ("contact", 0.03, 64)):
    img = bpy.data.images.new(name, RES, RES, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.generated_color = (1, 1, 1, 1)
    tex.image = img
    sc.cycles.samples = samples
    sc.world.light_settings.distance = distance
    bpy.ops.object.bake(type="AO", margin=8)
    a = np.empty(RES * RES * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    np.save(os.path.join(WORK, name + ".npy"), a.reshape(RES, RES, 4)[::-1, :, 0].astype(np.float16))
    print("BAKED", name)
