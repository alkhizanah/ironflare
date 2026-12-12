import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1 :]
SRC, SWAT, OUT = argv[:3]
SCALE = 1.9146
os.makedirs(OUT, exist_ok=True)
FIT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "joints.json")))
STRETCH = set(FIT["stretch"])
FIT_BONES = {}


def mirror(p):
    return [-p[0], p[1], p[2]]


def joints():
    out = {}

    for name, (h, t) in FIT["left"].items():
        out[name + ".L"] = (Vector(h), Vector(t))
        out[name + ".R"] = (Vector(mirror(h)), Vector(mirror(t)))

    return out


def set_active(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SWAT)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=SRC)
    meshy = max((o for o in bpy.data.objects if o.type == "MESH" and o not in before), key=lambda o: len(o.data.vertices))
    meshy.data.transform(meshy.matrix_world)
    meshy.matrix_world = Matrix.Identity(4)
    meshy.data.transform(Matrix.Scale(SCALE, 4))
    z = min(v.co.z for v in meshy.data.vertices)
    meshy.data.transform(Matrix.Translation((0, 0, -z)))
    meshy.name = "Meshy"

    for o in list(bpy.data.objects):
        if o not in (rig, body, meshy):
            bpy.data.objects.remove(o)

    return rig, body, meshy


def make_fit(rig):
    fit = rig.copy()
    fit.data = rig.data.copy()
    fit.name = "Fit"
    bpy.context.scene.collection.objects.link(fit)
    set_active(fit)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = fit.data.edit_bones
    J = joints()

    for b in eb:
        b.use_connect = False

    for name, (h, t) in J.items():
        b = eb["DEF-" + name]

        if t.length == 0:
            continue

        old_h, old_t = b.head.copy(), b.tail.copy()
        b.head = h

        if name.startswith(("hand", "foot", "toe")):
            b.tail = h + (t - h).normalized() * (old_t - old_h).length
        else:
            b.tail = t

        if name.startswith("hand"):
            rot = (old_t - old_h).rotation_difference(b.tail - b.head).to_matrix().to_4x4()
            xf = Matrix.Translation(b.head) @ rot @ Matrix.Translation(-old_h)

            for c in b.children_recursive:
                c.head = xf @ c.head
                c.tail = xf @ c.tail

    bpy.ops.object.mode_set(mode="OBJECT")

    return fit


def drive(src, dst, stretch):
    for b in src.data.bones:
        b.inherit_scale = "NONE"

    set_active(src)
    bpy.ops.object.mode_set(mode="POSE")

    for pb in src.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)

        if not pb.name.startswith("DEF-") and pb.name != "root":
            continue

        if pb.name == "root" or pb.name not in dst.data.bones:
            continue

        c = pb.constraints.new("COPY_LOCATION")
        c.target, c.subtarget = dst, pb.name
        short = pb.name[4:]

        if short in stretch or short[:-2] in stretch:
            s = pb.constraints.new("STRETCH_TO")
            s.target, s.subtarget = dst, pb.name
            s.head_tail = 1.0
            s.volume = "NO_VOLUME"
            s.rest_length = pb.bone.length
        else:
            s = pb.constraints.new("DAMPED_TRACK")
            s.target, s.subtarget = dst, pb.name
            s.head_tail = 1.0

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def clear(arm, inherit=None):
    if inherit:
        for b in arm.data.bones:
            b.inherit_scale = inherit[b.name]

    for pb in arm.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)

    bpy.context.view_layer.update()


def bake_copy(ob, name):
    cp = ob.copy()
    cp.data = ob.data.copy()
    cp.name = name
    bpy.context.scene.collection.objects.link(cp)
    set_active(cp)

    for m in list(cp.modifiers):
        if m.type == "ARMATURE":
            bpy.ops.object.modifier_apply(modifier=m.name)

    cp.parent = None

    return cp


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


def weights(meshy, src, rig):
    for g in list(meshy.vertex_groups):
        meshy.vertex_groups.remove(g)

    for g in src.vertex_groups:
        meshy.vertex_groups.new(name=g.name)

    set_active(meshy)
    dt = meshy.modifiers.new("dt", "DATA_TRANSFER")
    dt.object = src
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.modifier_apply(modifier="dt")
    names = [g.name for g in meshy.vertex_groups]
    W = np.zeros((len(meshy.data.vertices), len(names)), np.float32)

    for v in meshy.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight

    P = np.array([v.co for v in meshy.data.vertices])
    lab = islands(meshy.data)
    col = {n: i for i, n in enumerate(names)}
    head = col["DEF-head"]

    for k in np.unique(lab):
        sel = lab == k
        q = P[sel]

        if q[:, 2].min() > FIT["head_cut"]:
            W[sel] = 0
            W[sel, head] = 1

    for side in ("L", "R"):
        hand = col["DEF-hand." + side]

        for n in names:
            if n.endswith("." + side) and ("f_" in n or "thumb" in n):
                W[:, hand] += W[:, col[n]]
                W[:, col[n]] = 0

    rules = FIT.get("rules", [])

    for r in rules:
        lo, hi = np.array(r["lo"]), np.array(r["hi"])
        sel = np.all((P >= lo) & (P <= hi), axis=1)

        for side, sgn in (("L", 1), ("R", -1)):
            if r.get("mirror", True) is False and side == "R":
                continue

            lo2, hi2 = lo.copy(), hi.copy()

            if side == "R":
                lo2[0], hi2[0] = -hi[0], -lo[0]

            s2 = np.all((P >= lo2) & (P <= hi2), axis=1)
            bone = r["bone"].replace("$", side)
            keep = [col[b.replace("$", side)] for b in r.get("keep", [])]
            m = W[s2].copy()
            total = m.sum(1)
            kept = m[:, keep].sum(1) if keep else np.zeros(len(m))
            m[:] = 0

            for kk in keep:
                m[:, kk] = W[s2][:, kk]

            m[:, col[bone]] += total - kept
            W[s2] = m

    segs = {}

    for b in FIT_BONES:
        if b not in col or "f_" in b or "thumb" in b:
            continue

        h, t = FIT_BONES[b]

        if b.startswith("DEF-hand"):
            t = h + (t - h).normalized() * FIT["fist"]

        segs[b] = (np.array(h), np.array(t))

    def dist(b):
        h, t = segs[b]
        d = t - h
        u = np.clip(((P - h) @ d) / max(d @ d, 1e-9), 0, 1)

        return np.linalg.norm(P - (h + u[:, None] * d), axis=1)

    D = {b: dist(b) for b in segs}

    for b, lim in FIT["limits"].items():
        for side in ("L", "R"):
            n = "DEF-" + b + "." + side
            far = D[n] > lim
            W[far, col[n]] = 0

    import heapq

    nbr = [[] for _ in range(len(P))]

    for e in meshy.data.edges:
        a, b = e.vertices
        w = float(np.linalg.norm(P[a] - P[b]))
        nbr[a].append((b, w))
        nbr[b].append((a, w))

    def geo(seed):
        dd = np.full(len(P), 9.0)
        hq = [(0.0, int(i)) for i in seed]

        for _, i in hq:
            dd[i] = 0

        heapq.heapify(hq)

        while hq:
            c, i = heapq.heappop(hq)

            if c > dd[i] or c > 1.0:
                continue

            for j, w in nbr[i]:
                if c + w < dd[j]:
                    dd[j] = c + w
                    heapq.heappush(hq, (c + w, j))

        return dd

    for r in FIT["geodesic"]:
        for side in ("L", "R"):
            n = "DEF-" + r["bone"] + "." + side
            seed = np.flatnonzero(D[n] < r["seed"])
            gd = geo(seed)
            W[gd > r["reach"], col[n]] = 0
            print("GEO", n, len(seed), int((gd <= r["reach"]).sum()))

    for r in FIT["planes"]:
        for side in ("L", "R"):
            n = "DEF-" + r["bone"] + "." + side
            sel = (np.abs(P[:, 0]) < r["xmin"]) & (P[:, 2] < r["zmax"])
            W[sel, col[n]] = 0

    print("STRIPPED empty", int((W.sum(1) < 1e-4).sum()))
    arm_cols = [col[n] for n in names if n[4:].startswith(("hand", "forearm", "upper_arm"))]
    sizes = np.bincount(lab)
    print("ISLANDS", len(sizes), "largest", sorted(sizes)[-8:])

    for k in np.unique(lab):
        sel = np.flatnonzero(lab == k)

        if len(sel) > 0.2 * len(P):
            continue

        tot = W[sel].sum()
        armw = W[sel][:, arm_cols].sum()

        if 0 < armw < 0.5 * tot:
            W[np.ix_(sel, arm_cols)] = 0
            print("ISLAND strip arm", len(sel), P[sel].mean(0).round(2), round(float(armw / tot), 2))

    empty = W.sum(1) < 1e-4
    todo = empty.copy()

    while todo.any():
        filled = 0

        for i in np.flatnonzero(todo):
            acc = sum((W[j] for j, _ in nbr[i] if not todo[j]), np.zeros(W.shape[1], np.float32))

            if acc.sum() > 0:
                W[i] = acc / acc.sum()
                todo[i] = False
                filled += 1

        if filled == 0:
            break

    print("FALLBACK", int(empty.sum()), "left", int(todo.sum()))
    rigid = W[:, head] > 0.999

    for _ in range(FIT["smooth"]):
        S = W.copy()

        for i in range(len(P)):
            if rigid[i] or not nbr[i]:
                continue

            S[i] = 0.5 * W[i] + 0.5 * np.mean([W[j] for j, _ in nbr[i]], axis=0)

        W = S
    lo, hi = FIT["ankle"]

    for side, sgn in (("L", 1), ("R", -1)):
        foot, shin, toe = col["DEF-foot." + side], col["DEF-shin." + side], col["DEF-toe." + side]
        leg = (P[:, 0] * sgn > 0.05) & (P[:, 2] < hi + 0.2)
        t = np.clip((P[:, 2] - lo) / (hi - lo), 0, 1)
        total = W[leg][:, [foot, shin, toe]].sum(1)
        low = leg & (P[:, 2] < hi)
        share = (1 - t[low])
        W[low, foot] = total[low[leg]] * share
        W[low, toe] = 0
        W[low, shin] = total[low[leg]] * (1 - share)

    for side in ("L", "R"):
        toe, foot = col["DEF-toe." + side], col["DEF-foot." + side]
        moved = W[:, toe] * (1 - FIT["toe_keep"])
        W[:, foot] += moved
        W[:, toe] -= moved

    order = np.argsort(-W, axis=1)[:, :4]
    top = np.take_along_axis(W, order, 1)
    top /= np.maximum(top.sum(1, keepdims=True), 1e-6)

    for g in list(meshy.vertex_groups):
        meshy.vertex_groups.remove(g)

    groups = [meshy.vertex_groups.new(name=n) for n in names]

    for i in range(len(P)):
        for j in range(4):
            if top[i, j] > 0.004:
                groups[order[i, j]].add([i], float(top[i, j]), "REPLACE")

    return names


def colour_by_bone(ob, path):
    me = ob.data
    names = [g.name for g in ob.vertex_groups]
    rng = np.random.default_rng(3)
    pal = rng.uniform(0.15, 1.0, (len(names), 3))
    vc = np.zeros((len(me.vertices), 3))

    for v in me.vertices:
        if v.groups:
            g = max(v.groups, key=lambda g: g.weight)
            vc[v.index] = pal[g.group]

    for c in list(me.color_attributes):
        me.color_attributes.remove(c)

    ca = me.color_attributes.new("dbg", "FLOAT_COLOR", "POINT")

    for i, c in enumerate(vc):
        ca.data[i].color = (*c, 1)

    me.color_attributes.active_color = ca
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "VERTEX"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    cam = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))

    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)

    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.0
    sc.camera = cam
    hidden = [o for o in bpy.data.objects if o.type == "MESH" and o is not ob]

    for o in hidden:
        o.hide_render = True

    for nm, d in (("front", Vector((0, -1, 0))), ("side", Vector((1, 0, 0))), ("back", Vector((0, 1, 0)))):
        cam.location = Vector((0, 0, 0.95)) + d * 6
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = f"{path}_{nm}.png"
        bpy.ops.render.render(write_still=True)

    for o in hidden:
        o.hide_render = False

    me.color_attributes.remove(me.color_attributes["dbg"])


def main():
    rig, body, meshy = load()
    inherit = {b.name: b.inherit_scale for b in rig.data.bones}
    fit = make_fit(rig)
    FIT_BONES.update({b.name: (b.head_local.copy(), b.tail_local.copy()) for b in fit.data.bones})
    drive(rig, fit, STRETCH)
    src = bake_copy(body, "SwatPosed")
    clear(rig, inherit)
    names = weights(meshy, src, rig)
    colour_by_bone(meshy, os.path.join(OUT, "wA"))
    mod = meshy.modifiers.new("fit", "ARMATURE")
    mod.object = fit
    drive(fit, rig, STRETCH)
    tpose = bake_copy(meshy, "MeshyT")
    A = np.array([v.co for v in meshy.data.vertices])
    T = np.array([v.co for v in tpose.data.vertices])
    E = np.array([e.vertices[:] for e in meshy.data.edges])
    la = np.linalg.norm(A[E[:, 0]] - A[E[:, 1]], axis=1)
    lt = np.linalg.norm(T[E[:, 0]] - T[E[:, 1]], axis=1)
    bad = (lt > la * 3 + 0.03)
    print("STRETCHED edges", int(bad.sum()), "verts", np.unique(E[bad]).size)

    for e in E[bad][:12]:
        print("  BADEDGE", A[e[0]].round(3), A[e[1]].round(3))

        for i in e:
            gs = sorted(meshy.data.vertices[i].groups, key=lambda g: -g.weight)
            print("     ", i, [(meshy.vertex_groups[g.group].name, round(g.weight, 2)) for g in gs])
    clear(fit)
    bpy.data.objects.remove(meshy)
    bpy.data.objects.remove(src)
    bpy.data.objects.remove(fit)
    tpose.name = "Body"
    tpose.parent = rig
    md = tpose.modifiers.new("Armature", "ARMATURE")
    md.object = rig
    body.name = "Round15"
    colour_by_bone(tpose, os.path.join(OUT, "wT"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "rigged.blend"))
    print("RIGGED", len(tpose.data.vertices), sum(len(p.vertices) - 2 for p in tpose.data.polygons))


main()
