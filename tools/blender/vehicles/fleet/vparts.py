import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

scene = bpy.context.scene
materials = {}


def mat(name, rgb):
    if name in materials:
        return materials[name]

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb], 1)
    bs.inputs["Roughness"].default_value = 0.6
    materials[name] = m

    return m


M = {
    "paint": mat("Paint", (0.5, 0.5, 0.5)),
    "trim": mat("Trim", (0.05, 0.05, 0.055)),
    "chrome": mat("Chrome", (0.55, 0.56, 0.58)),
    "glass": mat("Glass", (0.05, 0.06, 0.07)),
    "lamp": mat("LampFront", (0.85, 0.86, 0.84)),
    "rear": mat("LampRear", (0.75, 0.06, 0.05)),
    "amber": mat("LampAmber", (0.95, 0.55, 0.08)),
    "inside": mat("Interior", (0.12, 0.12, 0.13)),
    "seat": mat("InteriorSeat", (0.2, 0.19, 0.18)),
    "tyre": mat("Tyre", (0.04, 0.04, 0.045)),
    "rim": mat("Rim", (0.38, 0.39, 0.41)),
    "disc": mat("Disc", (0.3, 0.29, 0.28)),
    "caliper": mat("Caliper", (0.6, 0.1, 0.08)),
    "steel": mat("Steel", (0.22, 0.22, 0.23)),
    "hook": mat("Hook", (0.7, 0.12, 0.08)),
    "plate": mat("Plate", (0.78, 0.77, 0.72)),
    "stripe": mat("Stripe", (0.85, 0.84, 0.8)),
}

objects = []


def set_paint(rgb):
    M["paint"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb], 1)


def new_obj(name, bm, material):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    me.materials.append(material)
    objects.append(ob)

    return ob


def arc(cx, cz, r, a0, a1, n):
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cz + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def profile(w, zb, zt, rb=0.1, rt=0.14, tumble=0.04, crown=0.02, n=3):
    wt = w - tumble
    pts = [(0.0, zb), (w - rb, zb)]
    pts += arc(w - rb, zb + rb, rb, -math.pi / 2, 0, n)[1:]
    pts += [(w, (zb + zt) * 0.5)]
    pts += arc(wt - rt, zt - rt, rt, 0, math.pi / 2, n)
    pts += [(wt * 0.5, zt + crown * 0.7), (0.0, zt + crown)]

    return pts


def loft(name, sections, material, cap=True):
    bm = bmesh.new()
    rings = []

    for y, pts in sections:
        half = [(x, z) for x, z in pts]
        full = half + [(-x, z) for x, z in reversed(half[1:-1])]
        rings.append([bm.verts.new((x, y, z)) for x, z in full])

    n = len(rings[0])

    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))

    if cap:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    return new_obj(name, bm, material)


def rbox(name, center, size, material, radius=0.03, segments=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])) + Vector(center)

    ob = new_obj(name, bm, material)

    if radius > 0:
        bev = ob.modifiers.new("b", "BEVEL")
        bev.width = min(radius, min(size) * 0.45)
        bev.segments = segments
        bev.limit_method = "ANGLE"
        apply(ob)

    return ob


def cyl(name, center, radius, depth, axis, material, segs=16, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=radius, radius2=radius, depth=depth)
    rot = {"x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(math.pi / 2, 4, "X"), "z": Matrix.Identity(4)}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts)
    ob = new_obj(name, bm, material)

    if bevel > 0:
        b = ob.modifiers.new("b", "BEVEL")
        b.width = bevel
        b.segments = 2
        b.limit_method = "ANGLE"
        apply(ob)

    return ob


def apply(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def cut(ob, cutter):
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.object = cutter
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    apply(ob)


def cutter_box(center, size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])) + Vector(center)

    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("cutter", me)
    scene.collection.objects.link(ob)

    return ob


def cutter_cyl(center, radius, depth):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=radius, radius2=radius, depth=depth)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ Matrix.Rotation(math.pi / 2, 4, "Y"), verts=bm.verts)
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("cutter", me)
    scene.collection.objects.link(ob)

    return ob


def drop(ob):
    bpy.data.objects.remove(ob)



def wheel(name, at, rear=False, tyre_r=0.39, tyre_w=0.265, rim_r=0.225, spokes=6, lugs=0):
    TYRE_R, TYRE_W, RIM_R = tyre_r, tyre_w, rim_r
    bm = bmesh.new()
    segs = 32
    hw = TYRE_W / 2
    prof = [(-hw * 0.9, RIM_R + 0.01), (-hw, RIM_R + 0.05), (-hw, TYRE_R - 0.06), (-hw * 0.85, TYRE_R - 0.012), (-hw * 0.55, TYRE_R), (hw * 0.55, TYRE_R), (hw * 0.85, TYRE_R - 0.012), (hw, TYRE_R - 0.06), (hw, RIM_R + 0.05), (hw * 0.9, RIM_R + 0.01)]
    rings = []

    for k in range(segs):
        a = 2 * math.pi * k / segs
        rings.append([bm.verts.new((x, math.cos(a) * r, math.sin(a) * r)) for x, r in prof])

    for k in range(segs):
        a, b = rings[k], rings[(k + 1) % segs]

        for j in range(len(prof) - 1):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    tyre = new_obj(name + "_tyre", bm, M["tyre"])

    bm = bmesh.new()
    rprof = [(-hw * 0.95, RIM_R + 0.012), (-hw * 0.95, RIM_R), (-hw * 0.6, RIM_R - 0.012), (hw * 0.7, RIM_R - 0.012), (hw * 0.95, RIM_R), (hw * 0.95, RIM_R + 0.012)]
    rings = []

    for k in range(segs):
        a = 2 * math.pi * k / segs
        rings.append([bm.verts.new((x, math.cos(a) * r, math.sin(a) * r)) for x, r in rprof])

    for k in range(segs):
        a, b = rings[k], rings[(k + 1) % segs]

        for j in range(len(rprof) - 1):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    rim = new_obj(name + "_rim", bm, M["rim"])
    parts = [tyre, rim]
    face = -hw * 0.55
    parts.append(cyl(name + "_hub", (face, 0, 0), 0.07, 0.05, "x", M["rim"], 16, 0.01))
    parts.append(cyl(name + "_cap", (face - 0.03, 0, 0), 0.035, 0.02, "x", M["chrome"], 12))

    for k in range(spokes):
        a = 2 * math.pi * k / spokes
        sp = rbox(name + f"_spoke{k}", (face + 0.005, 0, (0.07 + RIM_R) / 2), (0.035, max(0.05, RIM_R * 0.32), RIM_R - 0.07), M["rim"], 0.01)
        sp.data.transform(Matrix.Rotation(a, 4, "X"))

    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        cyl(name + f"_nut{k}", (face - 0.02, math.cos(a) * 0.045, math.sin(a) * 0.045), 0.009, 0.015, "x", M["chrome"], 6)

    parts.append(cyl(name + "_disc", (hw * 0.15, 0, 0), RIM_R * 0.8, 0.025, "x", M["disc"], 24))
    cal = rbox(name + "_caliper", (hw * 0.1, 0, RIM_R * 0.62), (0.06, 0.12, 0.08), M["caliper"], 0.015)
    cal.data.transform(Matrix.Rotation(math.radians(35 if not rear else 145), 4, "X"))

    for k in range(lugs):
        a = 2 * math.pi * k / lugs
        for sgn in (1, -1):
            lug = rbox(name + f"_lug{k}{sgn}", (sgn * hw * 0.45, 0, TYRE_R + 0.025), (hw * 0.85, 0.07, 0.05), M["tyre"], 0)
            lug.data.transform(Matrix.Rotation(a + (sgn * 0.12), 4, "X") @ Matrix.Rotation(sgn * 0.5, 4, "Z"))

    group = [o for o in objects if o.name.startswith(name)]

    for o in group:
        o.data.transform(Matrix.Translation(at))

    return group




def finish(out):
    for o in objects:
        if o.type != "MESH":
            continue

        for p in o.data.polygons:
            p.use_smooth = True

    bpy.ops.object.select_all(action="DESELECT")

    for o in objects:
        if o.name in bpy.data.objects:
            o.select_set(True)

    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = "vehicle"

    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38))
    except (AttributeError, RuntimeError):
        pass

    bm = bmesh.new()
    bm.from_mesh(joined.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(joined.data)
    bm.free()
    print("VEHICLE tris", len(joined.data.polygons), [round(v, 3) for v in joined.dimensions])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=out, use_selection=True, export_format="GLB", export_yup=True, export_apply=True)
    print("DONE", out)

