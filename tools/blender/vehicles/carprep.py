import json
import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))

import bpy
import mathutils

SRC = os.environ["SRC"]
OUT = os.environ["OUT"]
LENGTH = float(os.environ.get("LENGTH", "4.4"))
TRIS = int(os.environ.get("TRIS", "14000"))
WHEEL_TRIS = int(os.environ.get("WHEEL_TRIS", "1500"))
FLIP = os.environ.get("FLIP", "0") == "1"
DROP_KEYS = ("floor", "ground", "shadow", "smoke", "curtain", "ceiling", "plane", "backdrop", "studio")


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def bounds(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ mathutils.Vector(c) for o in objs for c in o.bound_box]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])

    return lo, hi


def label(o):
    return (" ".join(m.name.lower() for m in o.data.materials if m) + " " + o.name.lower()) if o.type == "MESH" else o.name.lower()


def flatten(objs):
    bpy.context.view_layer.update()

    for o in objs:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw

    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def join(objs):
    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]

    if len(objs) > 1:
        bpy.ops.object.join()

    return bpy.context.view_layer.objects.active


def decimate(ob, target):
    n = tris(ob)

    if n > target:
        bpy.context.view_layer.objects.active = ob
        m = ob.modifiers.new("dec", "DECIMATE")
        m.ratio = target / n
        bpy.ops.object.modifier_apply(modifier=m.name)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    flatten(meshes)

    for o in list(meshes):
        lo, hi = bounds([o])
        size = hi - lo
        if any(k in label(o) for k in DROP_KEYS) or (size.z < 0.002 * max(size.x, size.y, 1e-6)):
            bpy.data.objects.remove(o)
            meshes.remove(o)

    lo, hi = bounds(meshes)
    span = hi - lo
    axis_len = 1 if span.y >= span.x else 0

    if axis_len == 0:
        for o in meshes:
            o.data.transform(mathutils.Matrix.Rotation(math.radians(90), 4, "Z"))

    if FLIP:
        for o in meshes:
            o.data.transform(mathutils.Matrix.Rotation(math.radians(180), 4, "Z"))

    lo, hi = bounds(meshes)
    s = LENGTH / (hi.y - lo.y)
    shift = mathutils.Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))

    for o in meshes:
        o.data.transform(mathutils.Matrix.Scale(s, 4) @ mathutils.Matrix.Translation(shift))

    lo, hi = bounds(meshes)
    height = hi.z - lo.z
    half = hi.x
    join_all = join(meshes)
    bpy.context.view_layer.objects.active = join_all
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")
    parts = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    info = {}

    for p in parts:
        plo, phi = bounds([p])
        info[p.name] = (plo, phi, (plo + phi) / 2, phi - plo)

    round_parts = []

    for p in parts:
        plo, phi, c, sz = info[p.name]
        ratio = sz.y / max(sz.z, 1e-6)
        outer = phi.x > half * 0.8 if c.x > 0 else plo.x < -half * 0.8
        if 0.8 < ratio < 1.25 and sz.z > height * 0.3 and c.z < height * 0.45 and abs(c.x) > half * 0.5 and outer and sz.x < sz.z * 0.9:
            round_parts.append(p)

    quads = {}

    for p in round_parts:
        c = info[p.name][2]
        quads.setdefault((c.x < 0, c.y < 0), []).append(p)

    wheels = {}

    for q, ps in quads.items():
        anchor = max(ps, key=lambda p: info[p.name][3].z)
        ac, ar = info[anchor.name][2], info[anchor.name][3].z / 2
        near = [p for p in ps if math.hypot(info[p.name][2].y - ac.y, info[p.name][2].z - ac.z) < ar * 0.5]
        qlo, qhi = bounds(near)
        wheels[q] = ((qlo + qhi) / 2, (qhi.z - qlo.z) / 2, qlo.x, qhi.x)

    if len(wheels) < 4:
        print("WHEELS", len(wheels), "found; quads", list(wheels))

    members = {q: [] for q in wheels}

    for p in parts:
        plo, phi, c, sz = info[p.name]

        for q, (wc, r, x0, x1) in wheels.items():
            inside = math.hypot(c.y - wc.y, c.z - wc.z) + max(sz.y, sz.z) / 2 <= r * 1.06 and plo.x >= x0 - 0.02 and phi.x <= x1 + 0.02
            if inside:
                members[q].append(p)
                break

    fl = (True, True)
    taken = {p.name for ps in members.values() for p in ps}
    body_parts = [p for p in parts if p.name not in taken]

    for q, ps in members.items():
        if q != fl:
            for p in ps:
                bpy.data.objects.remove(p)

    wheel = join(members[fl])
    ctr = wheels[fl][0]
    wheel.data.transform(mathutils.Matrix.Translation(-ctr))
    decimate(wheel, WHEEL_TRIS)
    body = join(body_parts)
    decimate(body, TRIS)
    os.makedirs(OUT, exist_ok=True)

    for ob, name in ((body, "body"), (wheel, "wheel")):
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True, export_yup=True)

    rear = wheels.get((True, False), wheels[fl])
    out = {
        "front": [round(ctr.x, 3), round(ctr.z, 3), round(-ctr.y, 3)],
        "rear": [round(rear[0].x, 3), round(ctr.z, 3), round(-rear[0].y, 3)],
        "radius": [round(wheels[fl][1], 3), round(rear[1], 3)],
        "wheels_found": len(wheels),
        "body_tris": tris(body),
        "wheel_tris": tris(wheel),
        "body_verts": len(body.data.vertices),
        "dims": [round(v, 3) for v in (hi - lo)],
    }
    json.dump(out, open(os.path.join(OUT, "fleet.json"), "w"))
    print("PREP", json.dumps(out))


main()
