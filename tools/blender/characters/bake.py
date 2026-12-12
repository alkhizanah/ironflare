import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np

import charkit as ck
import roster
from paint import painted

NAME = os.environ.get("CHAR", "thobe")
DIR = os.environ.get("DIR", os.path.expanduser("~/.cache/df-patches/characters"))
RES = int(os.environ.get("RES", "1024"))
SAMPLES = int(os.environ.get("SAMPLES", "16"))
seed = list(roster.CHARS).index(NAME) + 3
low = ck.Char(NAME, seed)
roster.CHARS[NAME](low)
low.finish(None)
lo = low.body
high = ck.Char(NAME + "_high", seed, base=low, high=True)
roster.CHARS[NAME](high)
high.finish(None, skin=False, drop=low.drop)
hi = high.body
hi.data.materials.clear()
hi.data.materials.append(painted("Col"))
low.arm.data.pose_position = "REST"
me = lo.data

for uv in list(me.uv_layers):
    me.uv_layers.remove(uv)

me.uv_layers.new(name="Bake")

for o in bpy.context.scene.objects:
    o.select_set(o is lo)

bpy.context.view_layer.objects.active = lo
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.render.threads_mode = "FIXED"
sc.render.threads = 2
w = bpy.data.worlds.new("w")
sc.world = w
bake = sc.render.bake
bake.margin = 6
bake.cage_extrusion = 0.035
bake.max_ray_distance = 0.09
mat = bpy.data.materials.new("baked")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 1.0
tex = nt.nodes.new("ShaderNodeTexImage")
uvn = nt.nodes.new("ShaderNodeUVMap")
uvn.uv_map = "Bake"
nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
nt.nodes.active = tex
me.materials.clear()
me.materials.append(mat)


def run(kind, selected=True, distance=None, **kw):
    img = bpy.data.images.new(kind + str(distance), RES, RES, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    tex.image = img

    if distance is not None:
        w.light_settings.distance = distance

    for o in sc.objects:
        o.select_set(o is lo or (selected and o is hi))

    bpy.context.view_layer.objects.active = lo
    bpy.ops.object.bake(type=kind, use_selected_to_active=selected, **kw)
    a = np.empty(RES * RES * 4, dtype=np.float32)
    img.pixels.foreach_get(a)

    return a.reshape(RES, RES, 4)


base = run("DIFFUSE", pass_filter={"COLOR"})
ao = run("AO", distance=0.5)[..., 0]
cav = run("AO", distance=0.035)[..., 0]
nrm = run("NORMAL", normal_space="OBJECT")
nz = nrm[..., 2] * 2 - 1
sky = 0.84 + 0.16 * (nz * 0.5 + 0.5)
shade = (0.4 + 0.6 * ao) * (0.6 + 0.4 * cav) * sky
lin = np.clip(base[..., :3] * shade[..., None], 0, 1)
srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
out = np.ones((RES, RES, 4), dtype=np.float32)
out[..., :3] = srgb
final = bpy.data.images.new(NAME + "_tex", RES, RES)
final.pixels.foreach_set(out.ravel())
path = os.path.join(DIR, NAME + "_tex.jpg")
final.filepath_raw = path
final.file_format = "JPEG"
sc.render.image_settings.quality = 90
final.save()
final.source = "FILE"
final.reload()
tex.image = final
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
col = me.color_attributes["Col"]

for d in col.data:
    d.color = (1.0, 1.0, 1.0, 1.0)

bpy.data.objects.remove(hi)
low.arm.data.pose_position = "POSE"

for o in sc.objects:
    o.select_set(o in (low.arm, lo))

bpy.context.view_layer.objects.active = low.arm
glb = os.path.join(DIR, NAME + "_baked.glb")
kw = dict(filepath=glb, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="AUTO", export_yup=True, export_apply=False, export_skins=True, export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True)

try:
    bpy.ops.export_scene.gltf(export_vertex_color="ACTIVE", **kw)
except TypeError:
    bpy.ops.export_scene.gltf(export_colors=True, **kw)

print("BAKED", NAME, "tris", sum(len(p.vertices) - 2 for p in me.polygons), path, os.path.getsize(path), glb)
