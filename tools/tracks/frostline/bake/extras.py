import bpy
import bmesh
import math
import sys
from pathlib import Path

sys.path.insert(0, "/home/siduck/ssd/frostline/scripts")
ROOT = Path("/home/siduck/ssd/frostline")
OUT = ROOT / "pack/props"
exec(open(ROOT / "scripts/village.py").read().split("def chalet(")[0])
exec("def route" + open(ROOT / "scripts/village.py").read().split("def route")[1].split("JOBS = ")[0])


def snowbank():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=40, y_subdivisions=12, size=1)
    ob = bpy.context.object
    ob.scale = (5.0, 1.8, 1)
    bpy.ops.object.transform_apply(scale=True)
    tex = bpy.data.textures.new("n", "CLOUDS")
    tex.noise_scale = 0.6
    import random

    random.seed(3)

    for v in ob.data.vertices:
        x, y = v.co.x, v.co.y
        prof = max(0.0, 1 - (abs(y) / 0.9) ** 2)
        end = min(1.0, (2.5 - abs(x)) / 0.8)
        h = 0.75 * prof * max(0.0, end) * (0.8 + 0.35 * math.sin(x * 2.1 + 1.3) * math.sin(x * 0.7))
        v.co.z = h + random.uniform(-0.015, 0.015) * prof

    ob.data.materials.append(tex_mat("snowm", "snow", 2.0))
    bpy.ops.object.shade_smooth()
    dec = ob.modifiers.new("d", "DECIMATE")
    dec.ratio = 0.35
    bpy.ops.object.modifier_apply(modifier="d")
    bake(ob, "snowbank")


def snowfence():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    L = 4.0

    for x in (-L / 2 + 0.1, L / 2 - 0.1):
        box(bm, x - 0.07, -0.07, -0.3, x + 0.07, 0.07, 2.4, 0)
        box(bm, x - 0.04, 0.07, 0.0, x + 0.04, 0.9, 0.08, 0)

    for k in range(6):
        z = 0.35 + k * 0.33
        box(bm, -L / 2, 0.07, z, L / 2, 0.11, z + 0.17, 1)

    box(bm, -L / 2, 0.0, 2.36, L / 2, 0.13, 2.44, 2)
    box(bm, -L / 2 - 0.1, -0.3, -0.3, L / 2 + 0.1, 0.6, 0.25, 2)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("snowfence")
    bm.to_mesh(me)
    ob = bpy.data.objects.new("snowfence", me)
    bpy.context.collection.objects.link(ob)

    for m in (tex_mat("post", "bark", 0.6), tex_mat("slat", "planks", 1.2, (0.9, 0.85, 0.8)), tex_mat("snowm", "snow", 2.0)):
        me.materials.append(m)

    bake(ob, "snowfence")


def avalanche():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    L = 6.0

    for x in (-L / 2 + 0.2, 0, L / 2 - 0.2):
        box(bm, x - 0.09, -0.09, -0.3, x + 0.09, 0.09, 3.2, 0)
        box(bm, x - 0.06, 0.09, 0.0, x + 0.06, 2.0, 0.12, 0)

    for k in range(9):
        z = 0.3 + k * 0.32
        box(bm, -L / 2, -0.16, z, L / 2, -0.09, z + 0.12, 1)

    box(bm, -L / 2, -0.2, 3.1, L / 2, 0.1, 3.3, 2)
    box(bm, -L / 2 - 0.2, -0.6, -0.3, L / 2 + 0.2, 0.7, 0.35, 2)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("avalanche")
    bm.to_mesh(me)
    ob = bpy.data.objects.new("avalanche", me)
    bpy.context.collection.objects.link(ob)

    for m in (tex_mat("steel", "gravel", 0.5, (0.55, 0.5, 0.45)), tex_mat("rail", "planks_dark", 1.0, (1.2, 1.1, 1.0)), tex_mat("snowm", "snow", 2.0)):
        me.materials.append(m)

    bake(ob, "avalanche")


for f in (snowbank, snowfence, avalanche):
    f()
