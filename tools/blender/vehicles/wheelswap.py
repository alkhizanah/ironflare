import json
import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))

import bmesh
import bpy
import mathutils
import numpy as np

SRC = os.environ["SRC"]
WHEEL = os.environ["WHEEL"]
OUT = os.environ["OUT"]
LENGTH = float(os.environ.get("LENGTH", "4.29"))
WIDTH = float(os.environ.get("WIDTH", "1.86"))
RADIUS = float(os.environ.get("RADIUS", "0.34"))
WHEEL_SCALE = float(os.environ.get("WHEEL_SCALE", "100"))


def imp(path):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)

    return [o for o in bpy.context.scene.objects if o not in before]


def body():
    obs = [o for o in imp(SRC) if o.type == "MESH"]
    ob = obs[0]
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    co = np.array([v.co[:] for v in ob.data.vertices])
    span = co.max(0) - co.min(0)

    if span[0] > span[1]:
        for v in ob.data.vertices:
            v.co = mathutils.Vector((v.co.y, -v.co.x, v.co.z))

    co = np.array([v.co[:] for v in ob.data.vertices])
    lo, hi = co.min(0), co.max(0)
    s = LENGTH / (hi[1] - lo[1])
    sx = WIDTH / ((hi[0] - lo[0]) * s)

    for v in ob.data.vertices:
        c = (v.co - mathutils.Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))) * s
        v.co = mathutils.Vector((c.x * sx, c.y, c.z))

    ob.data.update()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    return ob


def axles(ob):
    co = np.array([v.co[:] for v in ob.data.vertices])
    half = np.abs(co[:, 0]).max()
    low = co[(co[:, 2] < 0.06) & (np.abs(co[:, 0]) > half * 0.55)]
    ys = np.sort(low[:, 1])
    gap = np.argmax(np.diff(ys))
    front = float(np.median(ys[:gap + 1]))
    rear = float(np.median(ys[gap + 1:]))

    return front, rear, float(half)


def cut(ob, ys, half):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    kill = []

    for f in bm.faces:
        c = f.calc_center_median()

        for ay in ys:
            if math.hypot(c.y - ay, c.z - RADIUS) < RADIUS * 1.04 and abs(c.x) > half - 0.34:
                kill.append(f)
                break

    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()

    return len(kill)


def wheels(ys, half):
    src = imp(WHEEL)
    roots = [o for o in src if o.parent is None]
    track = half - 0.14
    placed = []

    for ay in ys:
        for side in (1, -1):
            for r in roots:
                copy = r.copy()

                if r.data:
                    copy.data = r.data.copy()

                bpy.context.scene.collection.objects.link(copy)
                copy.scale = (WHEEL_SCALE, WHEEL_SCALE, WHEEL_SCALE)
                copy.location = (-track * side, ay, RADIUS)
                if side < 0:
                    copy.rotation_euler.z += math.pi
                placed.append(copy)

    for o in src:
        bpy.data.objects.remove(o)

    return placed, track


def render(obs, out):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "TEXTURE"
    sc.render.resolution_x, sc.render.resolution_y = 960, 600
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0.03, 0.03, 0.035)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ mathutils.Vector(c) for o in obs if o.type == "MESH" for c in o.bound_box]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    ctr = (lo + hi) / 2
    size = (hi - lo).length
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam

    for name, d in {"hero": (-0.75, -1.0, 0.4), "side": (-1, 0, 0.08), "rear": (0.8, 1, 0.4), "low": (-0.9, -0.6, 0.12)}.items():
        v = mathutils.Vector(d).normalized()
        cam.location = ctr + v * size * 1.2
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, f"w_{name}.png")
        bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = body()
    front, rear, half = axles(ob)
    removed = cut(ob, (front, rear), half)
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new("dec", "DECIMATE")
    m.ratio = min(1.0, int(os.environ.get("TRIS", "12000")) / tris)
    bpy.ops.object.modifier_apply(modifier=m.name)

    for p in ob.data.polygons:
        p.use_smooth = True
    os.makedirs(OUT, exist_ok=True)

    for o in bpy.context.scene.objects:
        o.select_set(o == ob)

    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "body.glb"), export_format="GLB", use_selection=True, export_yup=True)
    placed, track = wheels((front, rear), half)
    render([ob] + placed, OUT)
    print("SWAP", json.dumps({"front": round(front, 3), "rear": round(rear, 3), "half": round(half, 3), "track": round(track, 3), "removed": removed}))


main()
