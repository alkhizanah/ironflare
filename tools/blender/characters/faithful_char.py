import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))

import common
import humanoid
from common import REPORT, coords, set_active, surface_samples, tri_array, tris

HEAT = humanoid.weights

argv = sys.argv[sys.argv.index("--") + 1 :]
NAME, SRC, OUT = argv[:3]
BUDGET = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline", "classes.json")))["character"]
SIZE = float(BUDGET["size"])
TOTAL = int(BUDGET["tris"])
MAP = {"Pelvis": "DEF-hips", "Hips": "DEF-hips", "Spine": "DEF-spine.002", "Chest": "DEF-spine.003", "Neck": "DEF-neck", "Head": "DEF-head", "UpperArm": "DEF-upper_arm", "Forearm": "DEF-forearm", "Hand": "DEF-hand", "Thigh": "DEF-thigh", "Calf": "DEF-shin", "Shin": "DEF-shin", "Foot": "DEF-foot"}
TARGETS = (TOTAL, int(TOTAL * BUDGET["lod1"]), int(TOTAL * BUDGET["lod2"]), int(TOTAL * BUDGET["lod2"] * 0.5))


def import_source():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC)
    for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]:
        bpy.data.objects.remove(o)

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]

    for o in meshes:
        o.modifiers.clear()

    for o in list(bpy.data.objects):
        if o.type != "MESH":
            for c in o.children:
                mw = c.matrix_world.copy()
                c.parent = None
                c.matrix_world = mw

    for o in meshes:
        o.data = o.data.copy()
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
        rename(o)

    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o)

    set_active(meshes, meshes[0])

    if len(meshes) > 1:
        bpy.ops.object.join()

    ob = bpy.context.view_layer.objects.active
    ob.name = "Faithful"

    return ob


def rename(o):
    for g in list(o.vertex_groups):
        stem, _, side = g.name.partition(".")
        new = MAP.get(stem)

        if new is None:
            o.vertex_groups.remove(g)
            continue

        target = new + ("." + side if side else "")

        if target in o.vertex_groups:
            keep = o.vertex_groups[target]

            for v in o.data.vertices:
                for e in v.groups:
                    if e.group == g.index:
                        keep.add([v.index], e.weight, "ADD")

            o.vertex_groups.remove(g)
        else:
            g.name = target


def source_weights(low, src, fit, fit_bones, neck, S, regions):
    painted = sum(1 for v in low.data.vertices if v.groups)
    print("WEIGHTS source", len(low.vertex_groups), "groups", painted, "of", len(low.data.vertices), "painted", flush=True)

    if painted < 0.95 * len(low.data.vertices):
        for g in list(low.vertex_groups):
            low.vertex_groups.remove(g)

        HEAT(low, src, fit, fit_bones, neck, S, regions)
        skirt(low, fit_bones)


def segment_distance(P, a, b):
    a = np.array(a)
    d = np.array(b) - a
    t = np.clip(((P - a) @ d) / max(d @ d, 1e-9), 0, 1)

    return np.linalg.norm(P - (a + t[:, None] * d), axis=1)


def skirt(low, bones):
    k = SIZE / 1.85
    P = coords(low)
    hip = bones["DEF-thigh.L"][0][2]
    knee = bones["DEF-thigh.L"][1][2]
    near = np.minimum.reduce([segment_distance(P, *bones[f"DEF-{part}.{side}"]) for part in ("thigh", "shin", "foot", "toe") for side in "LR"])
    reach = np.clip((near - float(os.environ.get("SKIRT_R", "0.125")) * k) / (0.04 * k), 0, 1)
    below = np.clip((hip + 0.04 * k - P[:, 2]) / (0.08 * k), 0, 1)
    arm = np.minimum.reduce([segment_distance(P, *bones[f"DEF-{part}.{side}"]) for part in ("forearm", "hand") for side in "LR"])
    mix = reach * below * np.clip((arm - 0.1 * k) / (0.05 * k), 0, 1)
    picked = np.nonzero(mix > 0)[0]
    print("SKIRT verts", len(picked), flush=True)

    if not len(picked):
        return

    side = np.clip(P[:, 0] / (0.16 * k) * 0.5 + 0.5, 0, 1)
    side = side * side * (3 - 2 * side)
    leg = np.clip((hip - P[:, 2]) / max(hip - knee, 1e-3), 0, 1) * 0.85
    field = {"DEF-hips": 1 - leg, "DEF-thigh.L": leg * side, "DEF-thigh.R": leg * (1 - side)}
    names = [g.name for g in low.vertex_groups]
    W = np.zeros((len(P), len(names)), np.float32)

    for v in low.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight

    W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
    F = np.zeros_like(W)

    for name, w in field.items():
        if name not in low.vertex_groups:
            low.vertex_groups.new(name=name)
            names.append(name)
            W = np.hstack([W, np.zeros((len(P), 1), np.float32)])
            F = np.hstack([F, np.zeros((len(P), 1), np.float32)])

        F[:, names.index(name)] = w

    W = W * (1 - mix[:, None]) + F * mix[:, None]
    groups = [low.vertex_groups[n] for n in names]

    for i in picked:
        for j, g in enumerate(groups):
            if W[i, j] > 1e-4:
                g.add([int(i)], float(W[i, j]), "REPLACE")
            else:
                g.remove([int(i)])


def normalise(ob):
    P = coords(ob)
    ext = P.max(0) - P.min(0)

    if ext.argmax() != 2:
        ob.data.transform(Matrix.Rotation(math.pi / 2, 4, "X") if ext.argmax() == 1 else Matrix.Rotation(-math.pi / 2, 4, "Y"))

    P = coords(ob)
    ext = P.max(0) - P.min(0)
    s = SIZE / ext[2]
    ob.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation((0, 0, -P[:, 2].min())))
    common.HEIGHT = SIZE
    S = surface_samples(coords(ob), tri_array(ob), 300000)
    S = humanoid.orient(ob, S)
    print("NORMALISE scale", round(s, 4), flush=True)

    return S


def keep_materials():
    return None


def finish(ob, mat, rig):
    set_active([ob], ob)
    bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.004)
    humanoid.fill_weights(ob)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)

    for g in list(ob.vertex_groups):
        if g.name not in rig.data.bones:
            ob.vertex_groups.remove(g)

    for c in list(ob.data.color_attributes):
        ob.data.color_attributes.remove(c)

    ob.modifiers.clear()
    ob.parent = rig
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = rig


def export(ob, rig, path, bumped):
    set_active([rig, ob], rig)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_tangents=False, export_materials="EXPORT", export_image_format="AUTO", export_yup=True, export_apply=False, export_skins=True, export_animations=False, export_vertex_color="NONE")


def main():
    os.makedirs(OUT, exist_ok=True)
    ob = import_source()
    count = tris(ob)
    print("SOURCE tris", count, "materials", len(ob.data.materials), flush=True)

    if count > TOTAL:
        raise SystemExit("over budget, needs a meshoptimizer trim first")

    S = normalise(ob)
    ctx = humanoid.prepare(S)
    humanoid.weights = source_weights
    humanoid.material = keep_materials
    humanoid.finish = finish
    humanoid.export = export
    lods = humanoid.build(ob, ctx, TARGETS, NAME, OUT)
    print("LODS", NAME, [tris(o) for o in lods], flush=True)
    json.dump(REPORT, open(os.path.join(OUT, NAME + ".faithful.json"), "w"), indent=1)


main()
