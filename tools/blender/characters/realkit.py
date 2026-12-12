import math
import os
import random
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
RIG = os.path.join(ROOT, "src/client/assets/characters/soldier.glb")
WORK = os.environ.get("REALWORK", os.path.expanduser("~/.cache/df-patches/realchar/work"))
OUTDIR = os.path.expanduser("~/.cache/df-patches/realchar")


def rgb(hexs):
    h = hexs.lstrip("#")
    s = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]

    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in s)


def load_rig():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=RIG)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]

    for o in [o for o in bpy.data.objects if o.type != "ARMATURE"]:
        bpy.data.objects.remove(o)

    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)

    bones = {b.name: (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local) for b in arm.data.bones}

    return arm, bones


def coll(name):
    c = bpy.data.collections.get(name)

    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)

    return c


def obj(name, verts, faces, collection="WIP"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll(collection).objects.link(ob)

    return ob


def from_bm(name, bm, collection="WIP"):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll(collection).objects.link(ob)

    return ob


def superellipse(rx, ry, n, p=2.0, a0=0.0):
    pts = []

    for i in range(n):
        a = a0 + 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** (2 / p), c) * rx
        y = math.copysign(abs(s) ** (2 / p), s) * ry
        pts.append((x, y))

    return pts


def loft(name, rings, cap0=True, cap1=True, closed=True, collection="WIP"):
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces = []
    wrap = n if closed else n - 1

    for j in range(len(rings) - 1):
        for i in range(wrap):
            a, b = j * n + i, j * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))

    for cap, j, flip in ((cap0, 0, True), (cap1, len(rings) - 1, False)):
        if not cap:
            continue

        c = Vector((0, 0, 0))

        for v in rings[j]:
            c += Vector(v)

        verts.append(tuple(c / n))
        pole = len(verts) - 1

        for i in range(wrap):
            a, b = j * n + i, j * n + (i + 1) % n
            faces.append((b, a, pole) if flip else (a, b, pole))

    ob = obj(name, verts, faces, collection)
    fix_normals(ob)

    return ob


def fix_normals(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def frame(d, up=None):
    d = Vector(d).normalized()
    up = Vector(up) if up is not None else (Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0)))
    x = up.cross(d).normalized()
    y = d.cross(x).normalized()

    return x, y, d


def capsule(name, p0, p1, r0, r1, n=20, cap_rings=5, mid=4, sx=1.0, sy=1.0, up=None, collection="WIP"):
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    ax, ay, az = frame(p1 - p0, up)
    prof = []

    for k in range(cap_rings, 0, -1):
        t = math.pi / 2 * k / (cap_rings + 0.0)
        prof.append((-r0 * math.sin(t), r0 * math.cos(t)))

    for k in range(mid + 1):
        f = k / mid
        prof.append((L * f, r0 + (r1 - r0) * f))

    for k in range(1, cap_rings + 1):
        t = math.pi / 2 * k / (cap_rings + 0.0)
        prof.append((L + r1 * math.sin(t), r1 * math.cos(t)))

    rings = []

    for z, r in prof:
        r = max(r, 1e-4)
        ring = []

        for x, y in superellipse(r * sx, r * sy, n):
            ring.append(tuple(p0 + ax * x + ay * y + az * z))

        rings.append(ring)

    return loft(name, rings, True, True, True, collection)


def ellipsoid(name, c, rx, ry, rz, seg=24, rings=14, collection="WIP", rot=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    m = Matrix.Diagonal((rx, ry, rz, 1.0))

    if rot is not None:
        m = rot.to_4x4() @ m

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(c)) @ m, verts=bm.verts)

    return from_bm(name, bm, collection)


def rbox(name, size, at, bevel=0.01, segs=2, collection="WIP", rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)

    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.45), segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)

    m = Matrix.Translation(Vector(at))

    if rot is not None:
        m = m @ rot.to_4x4()

    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)

    return from_bm(name, bm, collection)


def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)

    return ob


def select(objs, active=None):
    bpy.context.view_layer.update()

    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = active or objs[0]


def join(name, objs):
    objs = [o for o in objs if o is not None]
    select(objs)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name

    return ob


def voxel_union(name, objs, voxel):
    ob = join(name, objs)
    m = ob.modifiers.new("vox", "REMESH")
    m.mode = "VOXEL"
    m.voxel_size = voxel
    m.adaptivity = 0.0
    m.use_smooth_shade = True
    apply_mods(ob)

    return ob


def smooth(ob, factor=0.5, iterations=5):
    m = ob.modifiers.new("sm", "SMOOTH")
    m.factor = factor
    m.iterations = iterations
    apply_mods(ob)

    return ob


def shrinkwrap(ob, target, offset=0.0, mode="NEAREST_SURFACEPOINT", wrap_mode="ON_SURFACE", group=None):
    m = ob.modifiers.new("sw", "SHRINKWRAP")
    m.target = target
    m.wrap_method = mode
    m.wrap_mode = wrap_mode
    m.offset = offset

    if group:
        m.vertex_group = group

    apply_mods(ob)

    return ob


def bvh(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()

    return t


def surface_y(tree, x, z, side=-1, y0=0.6):
    hit = tree.ray_cast(Vector((x, side * y0, z)), Vector((0, -side, 0)))

    return hit[0].y if hit[0] is not None else None


def surface_x(tree, y, z, side=1, x0=0.6):
    hit = tree.ray_cast(Vector((side * x0, y, z)), Vector((-side, 0, 0)))

    return hit[0].x if hit[0] is not None else None


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))

    return (p - (a + ab * t)).length, t


def weights_by_segments(ob, bones, names, power=6.0, maxinf=4, bias=None):
    me = ob.data
    groups = {n: (ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)) for n in names}

    for v in me.vertices:
        p = ob.matrix_world @ v.co
        ws = []

        for n in names:
            d, _ = seg_dist(p, bones[n][0], bones[n][1])
            d = max(d, 0.004)
            w = 1.0 / d ** power

            if bias:
                w *= bias.get(n, 1.0)

            ws.append((w, n))

        ws.sort(reverse=True)
        ws = ws[:maxinf]
        s = sum(w for w, _ in ws)

        for w, n in ws:
            if w / s > 0.01:
                groups[n].add([v.index], w / s, "REPLACE")


def rigid(ob, bone):
    for g in list(ob.vertex_groups):
        ob.vertex_groups.remove(g)

    g = ob.vertex_groups.new(name=bone)
    g.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")


def transfer_weights(dst, src, smooth_iter=0):
    for g in list(dst.vertex_groups):
        dst.vertex_groups.remove(g)

    for g in src.vertex_groups:
        dst.vertex_groups.new(name=g.name)

    m = dst.modifiers.new("dt", "DATA_TRANSFER")
    m.object = src
    m.use_vert_data = True
    m.data_types_verts = {"VGROUP_WEIGHTS"}
    m.vert_mapping = "POLYINTERP_NEAREST"
    m.layers_vgroup_select_src = "ALL"
    m.layers_vgroup_select_dst = "NAME"
    apply_mods(dst)
    limit_weights(dst)


def limit_weights(ob, maxinf=4):
    me = ob.data

    for v in me.vertices:
        gs = sorted(((g.weight, g.group) for g in v.groups), reverse=True)
        keep = [(w, gi) for w, gi in gs[:maxinf] if w > 0.01]
        s = sum(w for w, _ in keep) or 1.0
        drop = [gi for _, gi in gs if gi not in [k for _, k in keep]]

        for gi in drop:
            ob.vertex_groups[gi].remove([v.index])

        for w, gi in keep:
            ob.vertex_groups[gi].add([v.index], w / s, "REPLACE")


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def mat(name, color):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb(color), 1)
    b.inputs["Roughness"].default_value = 0.8

    return m


def set_role(ob, role):
    ob["role"] = role

    return ob


def pose(arm, action, frac):
    act = bpy.data.actions[action]
    ad = arm.animation_data_create()
    ad.action = act

    if hasattr(ad, "action_slot") and len(getattr(act, "slots", [])):
        ad.action_slot = act.slots[0]

    lo, hi = act.frame_range
    f = lo + (hi - lo) * frac
    bpy.context.scene.frame_set(int(round(f)))


def rest(arm):
    if arm.animation_data:
        arm.animation_data.action = None

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)

    bpy.context.view_layer.update()


def camera(az, el=0.0, target=(0, 0, 0.9), scale=2.1, dist=8.0, lens=None):
    sc = bpy.context.scene
    cam = sc.camera

    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam

    t = Vector(target)
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = t + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()

    if lens:
        cam.data.type = "PERSP"
        cam.data.lens = lens
    else:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = scale

    return cam


def clay(path, az, el=0.0, target=(0, 0, 0.9), scale=2.1, res=(600, 900), color="SINGLE", wire=False):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = color
    sh.single_color = (0.55, 0.55, 0.55)
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_object_outline = False
    sc.display.render_aa = "8"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    camera(az, el, target, scale)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def cull_hidden(ob, dist=0.6, n_dirs=64, keep=None):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    dirs = []
    g = math.pi * (3 - math.sqrt(5))

    for i in range(n_dirs):
        y = 1 - 2 * (i + 0.5) / n_dirs
        r = math.sqrt(1 - y * y)
        dirs.append(Vector((math.cos(g * i) * r, y, math.sin(g * i) * r)))

    dead = []

    for f in bm.faces:
        n = f.normal
        c = f.calc_center_median()

        if keep and keep(c):
            continue

        pts = [c] + [c.lerp(v.co, 0.8) for v in f.verts]
        seen = False

        for p in pts:
            o = p + n * 0.0015

            for d in dirs:
                if d.dot(n) < 0.08:
                    continue

                if tree.ray_cast(o, d, dist)[0] is None:
                    seen = True
                    break

            if seen:
                break

        if not seen:
            h = tree.ray_cast(c + n * 0.0015, n, dist)

            if h[0] is not None and (h[1].dot(n) > 0 or h[3] > 0.025):
                dead.append(f)

    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()

    return len(dead)
