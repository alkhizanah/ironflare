import json
import os
import struct
import sys

sys.path.insert(0, os.environ.get("BPYLIB", os.path.expanduser("~/.cache/battle/bpylib")))

import bpy

files = sys.argv[sys.argv.index("--") + 1:]


def glb_tris(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    j = json.loads(b[20:20 + n])

    return sum(j["accessors"][p["indices"]]["count"] // 3 for m in j["meshes"] for p in m["primitives"])


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]

    for o in bpy.context.scene.objects:
        o.select_set(o in obs)

    bpy.context.view_layer.objects.active = obs[0]

    if len(obs) > 1:
        bpy.ops.object.join()

    return bpy.context.view_layer.objects.active


def export(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    ob.data.color_attributes.active_color = ob.data.color_attributes[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_texcoords=True, export_normals=True, export_materials="EXPORT", export_yup=True, export_apply=True, export_vertex_color="ACTIVE")


for path in files:
    for suffix in (".lod1", ".lod2"):
        out = path[:-4] + suffix + ".glb"

        if not os.path.exists(out):
            continue

        target = glb_tris(out)
        ob = load(path)
        full = tris(ob)
        mod = ob.modifiers.new("lod", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = min(1.0, target / max(full, 1))
        bpy.ops.object.modifier_apply(modifier=mod.name)
        export(ob, out)
        print("UVLOD", os.path.basename(out), target, tris(ob))
