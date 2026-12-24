import heapq
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import joints
from common import HEIGHT, REPORT, coords, decimate, islands, material, set_active, stage, tris, warn

STRETCH = {"shoulder", "upper_arm", "forearm", "thigh", "shin"}
NECK_GAP = float(os.environ.get("NECK_GAP", "0.012"))
PROXY = os.environ.get("PROXY", "")
BUMPED = 2


def orient(ob, S):
    band = S[(S[:, 2] > 0.2 * HEIGHT) & (S[:, 2] < 0.35 * HEIGHT)][:, :2]
    c = band - band.mean(0)
    w, v = np.linalg.eigh(c.T @ c)
    axis = v[:, w.argmax()]
    angle = round(-math.atan2(axis[1], axis[0]) / (math.pi / 2)) * (math.pi / 2)
    R = Matrix.Rotation(angle, 4, "Z")
    ob.data.transform(R)
    S = (np.array(R.to_3x3()) @ S.T).T
    foot = S[S[:, 2] < 0.05 * HEIGHT]
    shaft = S[(S[:, 2] > 0.1 * HEIGHT) & (S[:, 2] < 0.18 * HEIGHT)]
    cy = shaft[:, 1].mean()
    turned = foot[:, 1].max() - cy > cy - foot[:, 1].min()

    if turned:
        R2 = Matrix.Rotation(math.pi, 4, "Z")
        ob.data.transform(R2)
        S = (np.array(R2.to_3x3()) @ S.T).T

    band = S[(S[:, 2] > 0.2 * HEIGHT) & (S[:, 2] < 0.35 * HEIGHT)]
    left, right = band[band[:, 0] > 0], band[band[:, 0] <= 0]
    centre = (left.mean(0) + right.mean(0)) / 2 if len(left) and len(right) else band.mean(0)
    ob.data.transform(Matrix.Translation((-centre[0], -centre[1], 0)))
    S[:, :2] -= centre[:2]
    REPORT["orient"] = {"yaw_deg": math.degrees(angle) + (180 if turned else 0)}
    print("ORIENT yaw", round(math.degrees(angle), 1), "turned", turned, flush=True)

    return S


def prepare(S):
    J, neck, info, warns = joints.detect(S, HEIGHT)

    for w in warns:
        warn(w)

    REPORT["joints"] = {f"{n}.{'L' if side > 0 else 'R'}": [list(map(float, h)), list(map(float, t))] for side in J for n, (h, t) in J[side].items()}
    REPORT["detect"] = {a: b for a, b in info.items() if a != "regions"}

    for n, (h, t) in REPORT["joints"].items():
        print("JOINT", n, np.round(h, 3), np.round(t, 3), flush=True)

    stage("joints")

    return {"J": J, "neck": neck, "info": info, "S": S}


def before_unwrap(low, ctx):
    print("NECK gap faces", neck_gap(low, ctx["neck"]), flush=True)


def build(low, ctx, targets, name, out):
    rig, proxy = load_proxy()
    inherit = {b.name: b.inherit_scale for b in rig.data.bones}
    fit = make_fit(rig, ctx["J"])
    fit_bones = {b.name: (tuple(b.head_local), tuple(b.tail_local)) for b in fit.data.bones}
    drive(rig, fit)
    posed = bake_copy(proxy, "ProxyPosed")
    clear(rig, inherit)
    weights(low, posed, fit, fit_bones, ctx["neck"], ctx["S"], ctx["info"]["regions"])
    bpy.data.objects.remove(posed)
    mod = low.modifiers.new("fit", "ARMATURE")
    mod.object = fit
    drive(fit, rig)
    dump_fit(low, fit, fit_bones)
    rest = bake_copy(low, "Rest")
    bad, E = stretch(low, rest)
    rounds = 0

    while os.environ.get("READY", "0") == "1" and bad.any() and rounds < int(os.environ.get("BRIDGE_ROUNDS", "30")):
        moved = follow_limb(low, E[bad])

        if moved == 0:
            break

        bpy.data.objects.remove(rest)
        bpy.context.view_layer.update()
        rest = bake_copy(low, "Rest")
        bad, E = stretch(low, rest)
        rounds += 1
        print("BRIDGE round", rounds, "moved", moved, "still", int(bad.sum()), flush=True)

    REPORT["bridge_rounds"] = rounds
    clear(fit)
    REPORT["dropped_faces"] = drop_stretched(rest, bad, E) if os.environ.get("READY", "0") != "1" else 0
    bpy.data.objects.remove(fit)
    bpy.data.objects.remove(proxy)
    stage("rig")
    rest.modifiers.clear()
    mat = material()
    lods = []

    for k, target in enumerate(targets):
        src = rest if k == 0 else lods[-1]
        ob = src.copy()
        ob.data = src.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        ob.modifiers.clear()
        decimate(ob, target)
        finish(ob, mat, rig)
        ob.name = "Body" if k == 0 else f"Body.lod{k}"
        lods.append(ob)
        print("LOD", k, tris(ob), "verts", len(ob.data.vertices), flush=True)

    bpy.data.objects.remove(rest)
    rig.data.pose_position = "REST"

    for k, ob in enumerate(lods):
        for o in lods:
            o.hide_set(o is not ob)

        export(ob, rig, os.path.join(out, name + ("" if k == 0 else f".lod{k}") + ".glb"), k < BUMPED)

    return lods


def dump_fit(low, fit, fit_bones):
    names = [g.name for g in low.vertex_groups]
    W = np.zeros((len(low.data.vertices), len(names)), np.float32)

    for v in low.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight

    bpy.context.view_layer.update()
    pose = fit.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones
    kept = [n for n in names if n in fit.data.bones]
    move = np.array([np.array(pose[n].matrix @ fit.data.bones[n].matrix_local.inverted()) for n in kept])
    low.data.calc_loop_triangles()
    tri = np.array([t.vertices[:] for t in low.data.loop_triangles])
    ends = np.array([fit_bones[n] for n in kept])
    np.savez(os.path.join(os.environ.get("WORK", "."), "fit.npz"), P=coords(low), W=W, names=names, tri=tri, bones=kept, ends=ends, move=move)


def load_proxy():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=PROXY)
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    body = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))

    for o in new:
        if o not in (rig, body):
            bpy.data.objects.remove(o)

    return rig, body


def make_fit(rig, J):
    fit = rig.copy()
    fit.data = rig.data.copy()
    fit.name = "Fit"
    bpy.context.scene.collection.objects.link(fit)
    set_active([fit], fit)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = fit.data.edit_bones

    for b in eb:
        b.use_connect = False

    for side in (1, -1):
        for name, (h, t) in J[side].items():
            sh = Vector((h[0] * side, h[1], h[2]))
            st = Vector((t[0] * side, t[1], t[2]))
            b = eb["DEF-" + name + (".L" if side > 0 else ".R")]
            old_h, old_t = b.head.copy(), b.tail.copy()
            b.head = sh

            if name in ("hand", "foot", "toe"):
                b.tail = sh + (st - sh).normalized() * (old_t - old_h).length
            else:
                b.tail = st

            if name == "hand":
                rot = (old_t - old_h).rotation_difference(b.tail - b.head).to_matrix().to_4x4()
                xf = Matrix.Translation(b.head) @ rot @ Matrix.Translation(-old_h)

                for c in b.children_recursive:
                    c.head = xf @ c.head
                    c.tail = xf @ c.tail

    bpy.ops.object.mode_set(mode="OBJECT")

    return fit


def drive(src, dst):
    for b in src.data.bones:
        b.inherit_scale = "NONE"

    set_active([src], src)
    bpy.ops.object.mode_set(mode="POSE")

    for pb in src.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)

        if not pb.name.startswith("DEF-") or pb.name not in dst.data.bones:
            continue

        c = pb.constraints.new("COPY_LOCATION")
        c.target, c.subtarget = dst, pb.name
        short = pb.name[4:]

        if short[:-2] in STRETCH:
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
    set_active([cp], cp)

    for m in list(cp.modifiers):
        if m.type == "ARMATURE":
            bpy.ops.object.modifier_apply(modifier=m.name)

    cp.parent = None

    return cp


def transfer(low, src):
    for g in src.vertex_groups:
        if g.name not in low.vertex_groups:
            low.vertex_groups.new(name=g.name)

    set_active([low], low)
    dt = low.modifiers.new("dt", "DATA_TRANSFER")
    dt.object = src
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.modifier_apply(modifier="dt")


def heat(low, fit):
    for voxel in (0.012, 0.02, 0.03):
        proxy = low.copy()
        proxy.data = low.data.copy()
        proxy.name = "HeatProxy"
        bpy.context.scene.collection.objects.link(proxy)
        m = proxy.modifiers.new("vox", "REMESH")
        m.mode = "VOXEL"
        m.voxel_size = voxel * HEIGHT / 1.85
        set_active([proxy], proxy)
        bpy.ops.object.modifier_apply(modifier="vox")
        decimate(proxy, 16000)
        set_active([proxy, fit], fit)
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        proxy.parent = None
        proxy.modifiers.clear()
        ok = sum(1 for v in proxy.data.vertices if v.groups) > 0.98 * len(proxy.data.vertices)

        if ok:
            transfer(low, proxy)

        bpy.data.objects.remove(proxy)

        if ok:
            REPORT["heat_voxel"] = voxel

            return

        warn(f"bone heat failed at voxel {voxel}")


def nearest_label(P, sets):
    label = np.full(len(P), -1)
    pts = np.concatenate([q for q, _ in sets])
    ids = np.concatenate([np.full(len(q), i) for i, (q, _) in enumerate(sets)])

    for a in range(0, len(P), 512):
        d = ((P[a : a + 512, None, :] - pts[None, :, :]) ** 2).sum(-1)
        j = d.argmin(1)
        ok = d[np.arange(len(j)), j] < 0.02**2
        label[a : a + 512][ok] = ids[j[ok]]

    return label


def arm_masks(P, S, regions):
    out = {}

    for side, (path, held, pit, bottom) in regions.items():
        arm = np.zeros(len(P), bool)
        hold = np.zeros(len(P), bool)
        band = np.zeros(len(P), bool)

        for entries, flag in ((path, arm), (held, hold)):
            for z, Q in entries:
                sel = np.flatnonzero(np.abs(P[:, 2] - z) < 0.0051)

                if not len(sel):
                    continue

                band[sel] = True
                other = S[(np.abs(S[:, 2] - z) < 0.006)]
                lab = nearest_label(P[sel], [(Q, 0), (other, 1)])
                mine = lab == 0
                near = np.linalg.norm(P[sel][:, None, :2] - Q[None, ::4, :2], axis=2).min(1) < 0.012
                flag[sel[mine & near]] = True

        out[side] = (arm, hold, band & ~arm & ~hold)
        print("MASK side", side, "arm", int(arm.sum()), "held", int(hold.sum()), "body", int(out[side][2].sum()), flush=True)

    return out


def weights(low, src, fit, fit_bones, neck, S, regions):
    k = HEIGHT / 1.85
    limits = {"hand": 0.085, "forearm": 0.12, "upper_arm": 0.15, "shoulder": 0.22, "thigh": 0.17, "shin": 0.15, "foot": 0.16, "toe": 0.16}
    geodesic = (("hand", 0.03, 0.12), ("forearm", 0.04, 0.16))

    for g in list(low.vertex_groups):
        low.vertex_groups.remove(g)

    if os.environ.get("WEIGHTS", "heat") == "heat":
        heat(low, fit)

    filled = any(v.groups for v in low.data.vertices)

    if not filled:
        warn("heat weights failed, proxy transfer used")
        transfer(low, src)

    names = [g.name for g in low.vertex_groups]
    W = np.zeros((len(low.data.vertices), len(names)), np.float32)

    for v in low.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight

    P = coords(low)
    print("WEIGHTS heat empty", int((W.sum(1) < 1e-4).sum()), "of", len(P), flush=True)
    _, wid = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    wid = wid.ravel()
    lab = welded_islands(low.data, wid)
    col = {n: i for i, n in enumerate(names)}
    head = col["DEF-head"]

    for side in ("L", "R"):
        hand = col["DEF-hand." + side]

        for n in names:
            if n.endswith("." + side) and ("f_" in n or "thumb" in n):
                W[:, hand] += W[:, col[n]]
                W[:, col[n]] = 0

    segs = {}

    for b, (h, t) in fit_bones.items():
        if b not in col or "f_" in b or "thumb" in b:
            continue

        h, t = np.array(h), np.array(t)

        if b.startswith("DEF-hand"):
            t = h + (t - h) / max(np.linalg.norm(t - h), 1e-6) * 0.14 * k

        segs[b] = (h, t)

    def dist(b):
        h, t = segs[b]
        d = t - h
        u = np.clip(((P - h) @ d) / max(d @ d, 1e-9), 0, 1)

        return np.linalg.norm(P - (h + u[:, None] * d), axis=1)

    D = {b: dist(b) for b in segs}

    for b, lim in limits.items():
        for side in ("L", "R"):
            n = "DEF-" + b + "." + side
            W[D[n] > lim * k, col[n]] = 0

    nbr = [[] for _ in range(len(P))]

    for e in low.data.edges:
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

    for bone, seed_r, reach in geodesic:
        for side in ("L", "R"):
            n = "DEF-" + bone + "." + side
            gd = geo(np.flatnonzero(D[n] < seed_r * k))
            W[gd > reach * k, col[n]] = 0

    waist = geo(np.flatnonzero((np.abs(P[:, 2] - 0.56 * HEIGHT) < 0.03 * k) & (np.abs(P[:, 0]) < 0.12 * k)))

    for side, sgn in (("L", 1), ("R", -1)):
        if side not in {"L" if s > 0 else "R" for s in regions}:
            continue

        pit = regions[sgn][2]
        wrist = geo(np.flatnonzero(D["DEF-hand." + side] < 0.03 * k))
        trunk = (P[:, 0] * sgn > 0) & (P[:, 2] < pit) & (waist < wrist)
        mine = [col["DEF-" + b + "." + side] for b in ("upper_arm", "forearm", "hand", "shoulder")]
        print("WEIGHTS trunk", side, "pit", round(float(pit), 3), "verts", int(trunk.sum()), "had arm", int((W[trunk][:, mine].sum(1) > 0.05).sum()), flush=True)
        W[np.ix_(np.flatnonzero(trunk), mine)] = 0

    arm_cols = [col[n] for n in names if n[4:].startswith(("hand", "forearm", "upper_arm"))]

    for kk in np.unique(lab):
        sel = np.flatnonzero(lab == kk)

        if len(sel) > 0.2 * len(P):
            continue

        tot = W[sel].sum()
        armw = W[sel][:, arm_cols].sum()

        if 0 < armw < 0.5 * tot:
            W[np.ix_(sel, arm_cols)] = 0

    masks = arm_masks(P, S, regions)

    for side, (arm, hold, body) in masks.items():
        tag = ".L" if side > 0 else ".R"
        mine = [col["DEF-" + b + tag] for b in ("upper_arm", "forearm", "hand")]
        others = [i for i in range(len(names)) if i not in mine]
        A = W[arm].copy()
        A[:, others] = 0
        lost = A.sum(1) < 1e-3

        if lost.any():
            d = np.stack([D["DEF-" + b + tag][arm][lost] for b in ("upper_arm", "forearm", "hand")], 1)
            A[np.ix_(np.flatnonzero(lost), mine)] = 1 / np.maximum(d, 0.01) ** 4

        W[arm] = A
        W[hold] = 0
        W[hold, col["DEF-hand" + tag]] = 1
        W[np.ix_(np.flatnonzero(body), mine)] = 0

    if os.environ.get("CAPE", "0") == "1":
        top = col["DEF-spine.003"]
        dominant = W.argmax(1)
        total = 0

        for side, tag in ((1, ".L"), (-1, ".R")):
            arm = col["DEF-upper_arm" + tag]
            d = D["DEF-upper_arm" + tag]
            sel = (dominant == arm) & (P[:, 2] > 0.6 * HEIGHT)

            if sel.sum() < 20:
                continue

            r = np.percentile(d[sel], 50)
            cape = sel & (d > 1.3 * r)
            W[cape] = 0
            W[cape, top] = 0.6
            W[cape, col["DEF-shoulder" + tag]] = 0.4
            total += int(cape.sum())

        REPORT["cape_verts"] = total
        print("CAPE loose verts", total, flush=True)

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

    print("WEIGHTS fallback", int(empty.sum()), "left", int(todo.sum()), flush=True)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
    blend = np.clip((P[:, 2] - (neck - 0.015)) / 0.03, 0, 1)
    near = np.abs(P[:, 0]) < 0.2 * k
    blend *= near

    for kk in np.unique(lab):
        sel = lab == kk

        if P[sel, 2].min() > neck - 0.01:
            blend[sel] = 1

    W *= (1 - blend)[:, None]
    W[:, head] += blend
    rigid = W[:, head] > 0.999

    for _ in range(2):
        Sm = W.copy()

        for i in range(len(P)):
            if rigid[i] or not nbr[i]:
                continue

            Sm[i] = 0.5 * W[i] + 0.5 * np.mean([W[j] for j, _ in nbr[i]], axis=0)

        W = Sm

    lo, hi = 0.07 * k, 0.15 * k

    for side, sgn in (("L", 1), ("R", -1)):
        foot, shin, toe = col["DEF-foot." + side], col["DEF-shin." + side], col["DEF-toe." + side]
        leg = (P[:, 0] * sgn > 0.05 * k) & (P[:, 2] < hi + 0.2 * k)
        t = np.clip((P[:, 2] - lo) / (hi - lo), 0, 1)
        total = W[leg][:, [foot, shin, toe]].sum(1)
        low_m = leg & (P[:, 2] < hi)
        share = 1 - t[low_m]
        W[low_m, foot] = total[low_m[leg]] * share
        W[low_m, toe] = 0
        W[low_m, shin] = total[low_m[leg]] * (1 - share)
        W[:, foot] += W[:, toe]
        W[:, toe] = 0

    G = np.zeros((wid.max() + 1, W.shape[1]), np.float32)
    np.add.at(G, wid, W)
    W = G[wid] / np.maximum(G[wid].sum(1, keepdims=True), 1e-6)
    order = np.argsort(-W, axis=1)[:, :4]
    top = np.take_along_axis(W, order, 1)
    top /= np.maximum(top.sum(1, keepdims=True), 1e-6)

    for g in list(low.vertex_groups):
        low.vertex_groups.remove(g)

    groups = [low.vertex_groups.new(name=n) for n in names]

    for i in range(len(P)):
        for j in range(4):
            if top[i, j] > 0.004:
                groups[order[i, j]].add([i], float(top[i, j]), "REPLACE")


def welded_islands(me, wid):
    parent = np.arange(wid.max() + 1)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]

        return x

    for e in me.edges:
        a, b = find(wid[e.vertices[0]]), find(wid[e.vertices[1]])

        if a != b:
            parent[a] = b

    roots = np.array([find(x) for x in range(len(parent))])
    _, lab = np.unique(roots[wid], return_inverse=True)

    return lab.ravel()


def follow_limb(ob, edges):
    names = [g.name for g in ob.vertex_groups]
    limb = ("DEF-hand", "DEF-forearm", "DEF-upper_arm", "DEF-f_", "DEF-thumb")

    def share(i):
        return sum(g.weight for g in ob.data.vertices[i].groups if names[g.group].startswith(limb))

    moved = 0

    for a, b in edges:
        src, dst = (a, b) if share(a) >= share(b) else (b, a)

        if share(src) < 0.5:
            continue

        for g in list(ob.data.vertices[dst].groups):
            ob.vertex_groups[g.group].remove([int(dst)])

        for g in ob.data.vertices[src].groups:
            ob.vertex_groups[g.group].add([int(dst)], g.weight, "REPLACE")

        moved += 1

    return moved


def neck_gap(ob, neck):
    if NECK_GAP <= 0:
        return 0

    P = coords(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    k = HEIGHT / 1.85
    dead = []

    for f in bm.faces:
        zs = [v.co.z for v in f.verts]
        c = f.calc_center_median()

        if abs(c.z - neck) < NECK_GAP and abs(c.x) < 0.11 * k and -0.13 * k < c.y < 0.1 * k:
            dead.append(f)

    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()

    return len(dead)


def unweighted(ob):
    return [v.index for v in ob.data.vertices if not any(g.weight > 1e-4 for g in v.groups)]


def fill_weights(ob):
    from mathutils.kdtree import KDTree

    empty = set(unweighted(ob))

    if not empty:
        return 0

    tree = KDTree(len(ob.data.vertices) - len(empty))

    for v in ob.data.vertices:
        if v.index not in empty:
            tree.insert(v.co, v.index)

    tree.balance()

    for i in empty:
        _, j, _ = tree.find(ob.data.vertices[i].co)

        for g in ob.data.vertices[j].groups:
            ob.vertex_groups[g.group].add([i], g.weight, "REPLACE")

    return len(empty)


def finish(ob, mat, rig):
    set_active([ob], ob)
    if "root" in ob.vertex_groups:
        ob.vertex_groups.remove(ob.vertex_groups["root"])

    bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.004)
    fixed = fill_weights(ob)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    print("FINISH filled weights", fixed, "still empty", len(unweighted(ob)), flush=True)

    for g in list(ob.vertex_groups):
        if g.name not in rig.data.bones:
            ob.vertex_groups.remove(g)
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
    ob.parent = rig
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = rig


def export(ob, rig, path, bumped):
    set_active([rig, ob], rig)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_tangents=bumped, export_materials="EXPORT", export_image_format="JPEG", export_jpeg_quality=80, export_yup=True, export_apply=False, export_skins=True, export_animations=False, export_vertex_color="ACTIVE")


def stretch(src_low, rest):
    A = coords(src_low)
    T = coords(rest)
    E = np.array([e.vertices[:] for e in rest.data.edges])
    la = np.linalg.norm(A[E[:, 0]] - A[E[:, 1]], axis=1)
    lt = np.linalg.norm(T[E[:, 0]] - T[E[:, 1]], axis=1)
    bad = lt > la * float(os.environ.get("STRETCH_MAX", "2")) + 0.02
    REPORT["stretched_edges"] = int(bad.sum())
    REPORT["stretched_verts"] = int(np.unique(E[bad]).size)
    REPORT["max_stretch"] = float((lt / np.maximum(la, 1e-5)).max())
    print("STRETCHED edges", int(bad.sum()), "verts", np.unique(E[bad]).size, flush=True)

    return bad, E


def drop_stretched(ob, bad, E):
    if not bad.any():
        return 0

    verts = set(np.unique(E[bad]).tolist())
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    pairs = {tuple(sorted(e)) for e in E[bad].tolist()}
    dead = {f for e in bm.edges if tuple(sorted((e.verts[0].index, e.verts[1].index))) in pairs for f in e.link_faces}
    bmesh.ops.delete(bm, geom=list(dead), context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()

    return len(dead)
