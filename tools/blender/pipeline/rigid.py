import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

from common import REPORT, coords, decimate, islands, material, set_active, tris

CLASS = os.environ.get("CLASS", "prop")
BUMPED = 2


def orient(ob, S):
    if CLASS in ("vehicle", "weapon"):
        ext = S.max(0) - S.min(0)

        if ext[0] > ext[1]:
            R = Matrix.Rotation(math.pi / 2, 4, "Z")
            ob.data.transform(R)
            S = (np.array(R.to_3x3()) @ S.T).T

    lo, hi = S.min(0), S.max(0)
    centre = (lo + hi) / 2
    ob.data.transform(Matrix.Translation((-centre[0], -centre[1], 0)))
    S[:, :2] -= centre[:2]

    return S


def prepare(S):
    return {}


def before_unwrap(low, ctx):
    if CLASS == "vehicle":
        vehicle_parts(low)


def vehicle_parts(low):
    lab = islands(low.data)
    P = coords(low)
    parts = []

    for k in np.unique(lab):
        q = P[lab == k]
        ext = q.max(0) - q.min(0)
        round_side = ext[0] < 0.6 * min(ext[1], ext[2]) and abs(ext[1] - ext[2]) < 0.25 * max(ext[1], ext[2])
        low_down = q[:, 2].min() < 0.05 * P[:, 2].max()

        if round_side and low_down and len(q) > 20:
            parts.append({"kind": "wheel", "centre": [float(x) for x in (q.max(0) + q.min(0)) / 2], "radius": float(ext[2] / 2), "verts": int(len(q))})

    REPORT["vehicle_parts"] = parts
    print("VEHICLE wheel candidates", len(parts), "(glass, lights and doors are not split yet)", flush=True)


def finish(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)

    for p in ob.data.polygons:
        p.material_index = 0
        p.use_smooth = True

    for c in list(ob.data.color_attributes):
        ob.data.color_attributes.remove(c)

    ca = ob.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color", [1.0] * (4 * len(ob.data.loops)))
    ob.data.color_attributes.active_color = ca
    ob.modifiers.clear()


def export(ob, path, bumped):
    set_active([ob], ob)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_tangents=bumped, export_materials="EXPORT", export_image_format="JPEG", export_jpeg_quality=80, export_yup=True, export_apply=False, export_skins=False, export_animations=False, export_vertex_color="ACTIVE")


def build(low, ctx, targets, name, out):
    mat = material()
    lods = []

    for k, target in enumerate(targets):
        src = low if k == 0 else lods[-1]
        ob = src.copy()
        ob.data = src.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        decimate(ob, target)
        finish(ob, mat)
        ob.name = "Body" if k == 0 else f"Body.lod{k}"
        lods.append(ob)
        print("LOD", k, tris(ob), "verts", len(ob.data.vertices), flush=True)

    for k, ob in enumerate(lods):
        export(ob, os.path.join(out, name + ("" if k == 0 else f".lod{k}") + ".glb"), k < BUMPED)

    return lods
