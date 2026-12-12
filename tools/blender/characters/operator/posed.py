import json
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

argv = sys.argv[sys.argv.index("--") + 1 :]
SRC, DST = argv[0], argv[1]
SCALE = float(argv[2]) if len(argv) > 2 else 0.95
sys.argv = [sys.argv[0], "--", SRC, "/tmp", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate.json")]

import silhouette as sil


def main():
    arm, meshes = sil.load()
    sil.pose(arm)
    dg = bpy.context.evaluated_depsgraph_get()

    for ob in meshes:
        ev = ob.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
        me.transform(ob.matrix_world)
        ob.modifiers.clear()
        ob.parent = None
        ob.matrix_world.identity()
        ob.data = me
        ob.vertex_groups.clear()
        me.transform(__import__("mathutils").Matrix.Scale(SCALE, 4))

    bpy.data.objects.remove(arm)
    bpy.ops.object.select_all(action="DESELECT")

    for ob in meshes:
        ob.select_set(True)

    bpy.ops.export_scene.gltf(filepath=DST, use_selection=True, export_format="GLB", export_materials="EXPORT", export_image_format="JPEG", export_jpeg_quality=92, export_vertex_color="ACTIVE", export_skins=False, export_animations=False, export_yup=True)
    print("POSED", DST)


main()
