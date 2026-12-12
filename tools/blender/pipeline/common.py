import os
import time

import bmesh
import bpy
import numpy as np

HEIGHT = float(os.environ.get("HEIGHT", "1.85"))
CLOCK = [time.time()]
REPORT = {"warnings": []}


def stage(name):
    now = time.time()
    print(f"STAGE {name} {now - CLOCK[0]:.1f}", flush=True)
    CLOCK[0] = now


def warn(text):
    REPORT["warnings"].append(text)
    print("WARN", text, flush=True)


def set_active(obs, active):
    bpy.ops.object.select_all(action="DESELECT")

    for o in obs:
        o.hide_set(False)
        o.select_set(True)

    bpy.context.view_layer.objects.active = active


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def coords(ob):
    a = np.zeros(len(ob.data.vertices) * 3, np.float64)
    ob.data.vertices.foreach_get("co", a)

    return a.reshape(-1, 3)


def tri_array(ob):
    me = ob.data
    me.calc_loop_triangles()
    t = np.zeros(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get("vertices", t)

    return t.reshape(-1, 3)


def surface_samples(P, T, count, seed=1):
    q = P[T]
    area = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) / 2
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(T), count, p=area / area.sum())
    u, v = rng.random(count), rng.random(count)
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]

    return q[pick, 0] + (q[pick, 1] - q[pick, 0]) * u[:, None] + (q[pick, 2] - q[pick, 0]) * v[:, None]


def decimate(ob, target, keep=None):
    count = tris(ob)

    if count > target:
        set_active([ob], ob)
        m = ob.modifiers.new("dec", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = (target - 4) / count
        m.use_collapse_triangulate = True

        if keep:
            m.vertex_group = keep
            m.invert_vertex_group = True
            m.vertex_group_factor = 1.0

        bpy.ops.object.modifier_move_to_index(modifier="dec", index=0)
        bpy.ops.object.modifier_apply(modifier="dec")

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def bake_image(name, res):
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"

    return img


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


def islands(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    lab = np.full(len(bm.verts), -1, np.int64)
    k = 0

    for v in bm.verts:
        if lab[v.index] >= 0:
            continue

        stack = [v]
        lab[v.index] = k

        while stack:
            a = stack.pop()

            for e in a.link_edges:
                b = e.other_vert(a)

                if lab[b.index] < 0:
                    lab[b.index] = k
                    stack.append(b)

        k += 1

    bm.free()

    return lab
