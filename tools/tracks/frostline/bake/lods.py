import bpy
import sys
from pathlib import Path

PACK = Path("/home/siduck/ssd/frostline/pack/props")
JOBS = {"rock_cliff": (320, 110), "rock_crag": (150, 50), "rock_slab": (160, 50), "rock_boulder": (110, 40), "rock_stone": (80, 30), "stump": (100, 36), "log": (90, 30), "snowbank": (60, 24), "chalet_big": (300, 120), "chalet_small": (130, 60)}
TOP = {"snowbank": 110}


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


for name, steps in JOBS.items():
    targets = ([("", TOP[name])] if name in TOP else []) + [(f".lod{i + 1}", t) for i, t in enumerate(steps)]

    for suffix, target in targets:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(PACK / f"{name}.glb"))
        o = next(x for x in bpy.data.objects if x.type == "MESH")
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        d = o.modifiers.new("d", "DECIMATE")
        d.ratio = min(1.0, target / max(1, tris(o)))
        bpy.ops.object.modifier_apply(modifier="d")
        bpy.ops.export_scene.gltf(filepath=str(PACK / f"{name}{suffix}.glb"), use_selection=True, export_format="GLB", export_image_format="JPEG")
        print("LOD", name, suffix, tris(o), flush=True)
