import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1 :]
BLEND, OUT = argv[:2]
TARGETS = (12000, 4800, 1450)
DEPTH = float(os.environ.get("CULL_DEPTH", "0.02"))
os.makedirs(OUT, exist_ok=True)


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def set_active(obs, active):
    bpy.ops.object.select_all(action="DESELECT")

    for o in obs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = active


def cull(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    tree = BVHTree.FromBMesh(bm)
    gold = math.pi * (3 - math.sqrt(5))
    dirs = []

    for i in range(96):
        y = 1 - 2 * (i + 0.5) / 96
        r = math.sqrt(1 - y * y)
        dirs.append(Vector((math.cos(gold * i) * r, math.sin(gold * i) * r, y)))

    dead = []

    for f in bm.faces:
        a, b, c = [v.co for v in f.verts]
        pts = [(a + b + c) / 3, a * 0.6 + b * 0.2 + c * 0.2, a * 0.2 + b * 0.6 + c * 0.2, a * 0.2 + b * 0.2 + c * 0.6]
        n = f.normal
        seen = False

        for p in pts:
            for s in (1, -1):
                for d in dirs:
                    if d.dot(n) * s <= 0.05:
                        continue

                    if tree.ray_cast(p + n * s * 0.0008, d, 3.0)[0] is None:
                        seen = True
                        break

                if seen:
                    break

            if seen:
                break

        if not seen:
            hit = tree.ray_cast(f.calc_center_median() + n * 0.0008, n, 1.0)

            if hit[0] is None or hit[3] > DEPTH:
                dead.append(f)

    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()

    return len(dead)


def decimate(ob, target):
    count = tris(ob)

    if count > target:
        set_active([ob], ob)
        m = ob.modifiers.new("dec", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = (target - 4) / count
        m.use_collapse_triangulate = True
        bpy.ops.object.modifier_move_to_index(modifier="dec", index=0)
        bpy.ops.object.modifier_apply(modifier="dec")

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def limit(ob):
    set_active([ob], ob)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)


def material():
    mat = bpy.data.materials.new("operator")
    mat.use_nodes = True
    mat.use_backface_culling = False
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.85
    img = bpy.data.images.new("operator", 8, 8)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    return mat


def finish(ob, mat, rig):
    ob.data.materials.clear()
    ob.data.materials.append(mat)

    for p in ob.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    ob.data.set_sharp_from_angle(angle=math.radians(30))

    for c in list(ob.data.color_attributes):
        ob.data.color_attributes.remove(c)

    ca = ob.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color", [1.0] * (4 * len(ob.data.loops)))
    ob.data.color_attributes.active_color = ca
    ob.modifiers.clear()
    ob.parent = rig
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = rig


def export(ob, rig, path):
    set_active([rig, ob], rig)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="JPEG", export_jpeg_quality=80, export_yup=True, export_apply=False, export_skins=True, export_animations=False, export_vertex_color="ACTIVE")


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.name != "Round15" and len(o.data.vertices) > 1000)

    for o in list(bpy.data.objects):
        if o not in (rig, body):
            bpy.data.objects.remove(o)

    print("TRIS source", tris(body))
    dead = cull(body)
    print("TRIS culled", dead, "left", tris(body))
    mat = material()
    lods = []

    for k, target in enumerate(TARGETS):
        src = body if k == 0 else lods[-1]
        ob = src.copy()
        ob.data = src.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        ob.modifiers.clear()
        decimate(ob, target)
        limit(ob)
        finish(ob, mat, rig)
        ob.name = "Body" if k == 0 else f"Body.lod{k}"
        lods.append(ob)
        print("LOD", k, tris(ob), "verts", len(ob.data.vertices))

    bpy.data.objects.remove(body)

    for k, ob in enumerate(lods):
        for o in lods:
            o.hide_set(o is not ob)

        export(ob, rig, os.path.join(OUT, "swat" + ("" if k == 0 else f".lod{k}") + ".glb"))

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "lods.blend"))


main()
