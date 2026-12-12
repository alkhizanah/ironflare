import importlib
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bmesh
import bpy
from mathutils import Vector

import realbody
import realgear as g
import realkit as rk

OUT = importlib.import_module(os.environ.get("OUTFIT", "swatgear"))
STAGE = os.environ.get("STAGE", "body")
RES = int(os.environ.get("RES", "2048"))
REV = os.path.join(rk.WORK, "review")
os.makedirs(REV, exist_ok=True)
LATE = ("lod2_",)
FINGERS = ("index", "middle", "ring", "pinky")


def body_stage():
    arm, B = rk.load_rig()
    high = realbody.build(B, OUT.BODY)
    low = realbody.retopo(high, int(os.environ.get("FACES", str(getattr(OUT, "FACES", 2300)))))
    print("BODY high", len(high.data.polygons), "low tris", rk.tris(low))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "body.blend"))


def weights_stage():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "body.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    low = bpy.data.objects["body_low"]
    keep = {}

    for b in arm.data.bones:
        keep[b.name] = b.use_deform

        if b.name == "root" or b.name.startswith("DEF-f_") or b.name.startswith("DEF-thumb") or b.name.startswith("DEF-toe") or b.name == "DEF-head":
            b.use_deform = False

    rk.select([low, arm], arm)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    for name, v in keep.items():
        arm.data.bones[name].use_deform = v

    rk.limit_weights(low)
    empty = sum(1 for v in low.data.vertices if not v.groups)
    print("WEIGHTS unweighted", empty)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "body.blend"))


def base_name(n):
    n = n.split(".")[0]

    return n[:-3] if n.endswith("_hi") else n


def segment_weights(o, B, names, pts, bias, power=5.0, maxinf=4):
    groups = {n: (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)) for n in names}

    for i, p in enumerate(pts):
        ws = []

        for n in names:
            d, _ = rk.seg_dist(p, B[n][0], B[n][1])
            ws.append((bias.get(n, 1.0) / max(d, 0.004) ** power, n))

        ws = sorted(ws, reverse=True)[:maxinf]
        total = sum(w for w, _ in ws)

        for w, n in ws:
            if w / total > 0.01:
                groups[n].add([i], w / total, "REPLACE")


def relaxed(o, B, side, curl=(0.62, 0.5, 0.42), thumb=(0.8, 0.65, 0.5)):
    hand = f"DEF-hand.{side}"
    chains = [[f"DEF-f_{f}.0{k}.{side}" for k in (1, 2, 3)] for f in FINGERS]
    tchain = [f"DEF-thumb.0{k}.{side}" for k in (1, 2, 3)]
    names = [f"DEF-forearm.{side}", hand] + [n for c in chains for n in c] + tchain
    rest = o.data.attributes.get("rest_co")

    if rest is None:
        rk.weights_by_segments(o, B, names, 5.0, 4, {hand: 2.5})
    else:
        segment_weights(o, B, names, [Vector(x.vector) for x in rest.data], {hand: 2.5})

    gi = {vg.name: vg.index for vg in o.vertex_groups}
    byi = {vg.index: vg.name for vg in o.vertex_groups}

    for v in o.data.vertices:
        w = {byi[x.group]: x.weight for x in v.groups}

        for chain, ks in [(c, curl) for c in chains] + [(tchain, thumb)]:
            parents = [hand] + chain

            for k in (2, 1, 0):
                n = chain[k]

                if w.get(n, 0.0) <= 0:
                    continue

                move = w[n] * (1 - ks[k])
                w[n] -= move
                w[parents[k]] = w.get(parents[k], 0.0) + move

        for n, x in w.items():
            if x > 0:
                o.vertex_groups[gi[n]].add([v.index], x, "REPLACE")

    rk.limit_weights(o)


def gear_stage():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "body.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    B = {b.name: (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local) for b in arm.data.bones}
    high = bpy.data.objects["body_high"]
    low = bpy.data.objects["body_low"]
    fit = high.copy()
    fit.data = high.data.copy()
    rk.coll("WIP").objects.link(fit)
    m = fit.modifiers.new("dec", "DECIMATE")
    m.ratio = 0.15
    rk.apply_mods(fit)
    rk.smooth(fit, 1.0, 25)
    tree = rk.bvh(fit)
    groups = OUT.groups(B, tree)

    for weight, los, his in groups:
        for o in los:
            g.finish_low(o)
            g.to(o, "LOW")
            o["weight"] = weight
            o["part"] = base_name(o.name)

        for o in his:
            g.to(o, "HIGH")
            o["part"] = base_name(o.name)
            o["weight"] = weight

            for p in o.data.polygons:
                p.use_smooth = True

    low["weight"] = "body"
    low["part"] = "body"
    high["part"] = "body"
    high["role"] = getattr(OUT, "ROLE", "uniform")
    bpy.data.objects.remove(fit)

    for o in list(rk.coll("WIP").objects):
        bpy.data.objects.remove(o)

    lows = list(rk.coll("LOW").objects)

    for o in lows:
        w = o.get("weight", "")

        if w.startswith("rigid:"):
            rk.rigid(o, w.split(":")[1])
        elif w == "transfer":
            rk.transfer_weights(o, low)
        elif w.startswith("glove:"):
            relaxed(o, B, w.split(":")[1])
        elif w.startswith("boot:"):
            side = w.split(":")[1]
            rk.weights_by_segments(o, B, [f"DEF-shin.{side}", f"DEF-foot.{side}", f"DEF-toe.{side}"], 4.0, 3)

        if o is not low:
            o.parent = arm
            md = o.modifiers.new("Armature", "ARMATURE")
            md.object = arm

    cull_body(low)
    total = sum(rk.tris(o) for o in lows if not o.name.startswith(LATE))
    print("GEAR lows", len(lows), "tris", total, "highs", len(rk.coll("HIGH").objects))

    for o in sorted(lows, key=lambda o: -rk.tris(o))[:20]:
        print("  ", o.name, rk.tris(o))

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "gear.blend"))


def cull_body(low):
    bm = bmesh.new()
    bm.from_mesh(low.data)
    dead = [f for f in bm.faces if all(OUT.hidden(v.co) for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(low.data)
    bm.free()


def gear_review():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "gear.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    tag = os.environ.get("TAG", "g")

    for o in rk.coll("HIGH").objects:
        o.hide_render = True

    for o in rk.coll("LOW").objects:
        o.hide_render = o.name.startswith(LATE)

    for az, nm in ((0, "front"), (90, "side"), (180, "back"), (-35, "q")):
        rk.clay(os.path.join(REV, f"{tag}_{nm}.png"), az, 0, (0, 0, 0.92), 2.0, (600, 1000))

    rk.clay(os.path.join(REV, f"{tag}_head.png"), -30, 5, (0, 0, 1.6), 0.55, (800, 800))
    shown = {o: o.hide_render for o in rk.coll("LOW").objects}

    for o in shown:
        o.hide_render = o.get("weight") != "glove:L" or o.name.startswith(LATE)

    for act, nm in (("Idle_Loop", "hand"), ("Crouch_Idle_Loop", "hand_crouch"), ("Sprint_Loop", "hand_run"), ("Pistol_Idle_Loop", "hand_pistol")):
        rk.pose(arm, act, 0.2)
        hp = arm.matrix_world @ arm.pose.bones["DEF-hand.L"].tail

        for az in (0, 90):
            rk.clay(os.path.join(REV, f"{tag}_{nm}_{az}.png"), az, 10, tuple(hp), 0.26, (500, 500))

    for o, h in shown.items():
        o.hide_render = h

    rk.pose(arm, "Crouch_Fwd_Loop", 0.3)
    rk.clay(os.path.join(REV, f"{tag}_crouch.png"), -40, 10, (0, 0, 0.6), 1.8, (800, 800))
    rk.pose(arm, "Sprint_Loop", 0.3)
    rk.clay(os.path.join(REV, f"{tag}_run.png"), 70, 5, (0, 0, 0.95), 2.1, (700, 1000))
    rk.rest(arm)

    for o in rk.coll("LOW").objects:
        o.hide_render = True

    for o in rk.coll("HIGH").objects:
        o.hide_render = False

    rk.clay(os.path.join(REV, f"{tag}_high_q.png"), -35, 0, (0, 0, 0.92), 2.0, (600, 1000))
    rk.clay(os.path.join(REV, f"{tag}_high_head.png"), -30, 5, (0, 0, 1.6), 0.55, (800, 800))


def bake_stage():
    import numpy as np

    import importlib.util

    import realmats

    spec = importlib.util.spec_from_file_location("dfgpu", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gpu.py"))
    gpu = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gpu)

    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "gear.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    arm.data.pose_position = "REST"
    lows = list(rk.coll("LOW").objects)
    names = sorted(o.name for o in lows)
    pid = {n: i for i, n in enumerate(names)}

    for o in lows:
        a = o.data.attributes.new("pid", "INT", "FACE")
        a.data.foreach_set("value", [pid[o.name]] * len(o.data.polygons))

        for u in list(o.data.uv_layers):
            o.data.uv_layers.remove(u)

        o.data.materials.clear()

    low = bpy.data.objects["body_low"]
    late = [o for o in lows if o.name.startswith(LATE)]
    rk.select([o for o in lows if o not in late], low)
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = "Body"
    body.data.name = "Body"
    body["pids"] = ",".join(names)
    print("CULL hidden faces", rk.cull_hidden(body, keep=getattr(OUT, "keep", None)), "tris now", rk.tris(body))

    if late:
        rk.select([body] + late, body)
        bpy.ops.object.join()
        body = bpy.context.view_layer.objects.active

    body.data.uv_layers.new(name="UVMap")
    rk.select([body])
    body_id = pid["body_low"]
    layer = body.data.attributes["pid"]
    vals = [0] * len(body.data.polygons)
    layer.data.foreach_get("value", vals)

    for want, angle in ((True, 78), (False, 60)):
        for p, v in zip(body.data.polygons, vals):
            p.select = (v == body_id) == want

        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()

    try:
        bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.004, shape_method="CONCAVE")
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, margin=0.004)

    bpy.ops.object.mode_set(mode="OBJECT")
    mats = realmats.materials(OUT.roles())

    for o in rk.coll("HIGH").objects:
        o.data.materials.clear()
        o.data.materials.append(mats[o.get("role", "nylon")])

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    print("GPU", gpu.enable(sc) if os.environ.get("GPU", "1") == "1" else False)
    w = bpy.data.worlds.new("w")
    sc.world = w
    bk = sc.render.bake
    bk.margin = 8
    bk.use_cage = False
    bk.cage_extrusion = float(os.environ.get("CAGE", "0.006"))
    bk.max_ray_distance = float(os.environ.get("MAXRAY", "0.022"))
    m = bpy.data.materials.new("bake")
    m.use_nodes = True
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    m.node_tree.nodes.active = tex
    body.data.materials.append(m)

    for flag in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter", "visible_shadow"):
        setattr(body, flag, False)

    highs = list(rk.coll("HIGH").objects)

    def run(kind, samples, distance=None, **kw):
        img = bpy.data.images.new(kind + str(distance), RES, RES, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        img.generated_color = (1.0, 0.0, 1.0, 1.0) if kind == "DIFFUSE" else (1, 1, 1, 1)
        tex.image = img
        sc.cycles.samples = samples

        if distance is not None:
            w.light_settings.distance = distance

        rk.select(highs + [body], body)

        try:
            bpy.ops.object.bake(type=kind, use_selected_to_active=True, **kw)
        except RuntimeError as e:
            print("GPU bake failed, CPU fallback", str(e)[:80])
            sc.cycles.device = "CPU"
            bpy.ops.object.bake(type=kind, use_selected_to_active=True, **kw)

        a = np.empty(RES * RES * 4, dtype=np.float32)
        img.pixels.foreach_get(a)

        return a.reshape(RES, RES, 4)

    t0 = time.time()
    base = run("DIFFUSE", 8, pass_filter={"COLOR"})
    print("BAKE color", round(time.time() - t0))
    ao = run("AO", 64, 0.3)[..., 0]
    print("BAKE ao", round(time.time() - t0))
    cav = run("AO", 32, 0.025)[..., 0]
    print("BAKE cav", round(time.time() - t0))
    np.save(os.path.join(rk.WORK, "base.npy"), base[..., :3].astype(np.float16))
    np.save(os.path.join(rk.WORK, "ao.npy"), ao.astype(np.float16))
    np.save(os.path.join(rk.WORK, "cav.npy"), cav.astype(np.float16))
    body.data.materials.clear()

    for o in highs:
        bpy.data.objects.remove(o)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "baked.blend"))


def infill(base, iters=48):
    import numpy as np

    bad = (base[..., 0] > 0.95) & (base[..., 1] < 0.05) & (base[..., 2] > 0.95)
    print("INFILL misses", int(bad.sum()))
    good = ~bad
    col = np.where(good[..., None], base, 0.0)

    for _ in range(iters):
        if good.all():
            break

        acc = np.zeros_like(col)
        cnt = np.zeros(good.shape, dtype=np.float32)

        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(col * good[..., None], dy, 0), dx, 1)
            cnt += np.roll(np.roll(good.astype(np.float32), dy, 0), dx, 1)

        new = (~good) & (cnt > 0)
        col[new] = acc[new] / cnt[new][..., None]
        good = good | new

    col[~good] = 0.2

    return col


def heal(a, bad, iters=64):
    import numpy as np

    good = ~bad
    a = np.where(good, a, 0.0)

    for _ in range(iters):
        if good.all():
            break

        acc = np.zeros_like(a)
        cnt = np.zeros(a.shape, dtype=np.float32)

        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(a * good, dy, 0), dx, 1)
            cnt += np.roll(np.roll(good.astype(np.float32), dy, 0), dx, 1)

        new = (~good) & (cnt > 0)
        a[new] = acc[new] / cnt[new]
        good = good | new

    a[~good] = 0.6

    return a


def compose(base, ao, cav):
    import numpy as np

    shade = (0.38 + 0.62 * np.clip(ao, 0, 1) ** 1.15) * (0.62 + 0.38 * np.clip(cav, 0, 1))
    lin = np.clip(base * shade[..., None], 0, 1)

    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


def export(body, arm, path, anims=True):
    rk.select([arm, body], arm)
    kw = dict(filepath=path, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="JPEG", export_jpeg_quality=int(os.environ.get("JQ", "82")), export_yup=True, export_apply=False, export_skins=True, export_animations=anims, export_animation_mode="ACTIONS", export_force_sampling=True, export_vertex_color="ACTIVE")

    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError:
        kw.pop("export_vertex_color")
        kw.pop("export_jpeg_quality")
        bpy.ops.export_scene.gltf(**kw)


def drop_parts(ob, words):
    names = ob["pids"].split(",")
    kill = {i for i, n in enumerate(names) if any(n.startswith(w) for w in words)}
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    layer = bm.faces.layers.int.get("pid")
    dead = [f for f in bm.faces if f[layer] in kill]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def lod(body, arm, name, ratio_tris, drop):
    ob = body.copy()
    ob.data = body.data.copy()
    rk.coll("LOW").objects.link(ob)
    ob.name = name
    drop_parts(ob, drop)
    t = rk.tris(ob)
    m = ob.modifiers.new("dec", "DECIMATE")
    m.decimate_type = "COLLAPSE"
    m.ratio = min(1.0, ratio_tris / max(t, 1))
    m.use_symmetry = True
    m.symmetry_axis = "X"
    m.use_collapse_triangulate = True

    for x in [x for x in ob.modifiers if x.type == "ARMATURE"]:
        ob.modifiers.remove(x)

    rk.apply_mods(ob)
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = arm
    rk.limit_weights(ob)

    return ob


def texture_stage():
    import numpy as np

    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "baked.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    arm.data.pose_position = "POSE"
    body = bpy.data.objects["Body"]
    base = infill(np.load(os.path.join(rk.WORK, "base.npy")).astype(np.float32))
    ao = np.load(os.path.join(rk.WORK, "ao.npy")).astype(np.float32)
    cav = np.load(os.path.join(rk.WORK, "cav.npy")).astype(np.float32)
    dead = (ao < 0.03) & (base.max(-1) > 0.02)
    print("AO dead texels", int(dead.sum()))
    ao = heal(ao, dead)
    cav = heal(cav, dead)
    out = np.ones((RES, RES, 4), dtype=np.float32)
    out[..., :3] = compose(base, ao, cav)
    img = bpy.data.images.new(OUT.NAME + "_base", RES, RES)
    img.pixels.foreach_set(out.ravel())
    path = os.path.join(rk.OUTDIR, OUT.NAME + "_base.jpg")
    img.filepath_raw = path
    img.file_format = "JPEG"
    bpy.context.scene.render.image_settings.quality = int(os.environ.get("JQ", "82"))
    img.save(quality=int(os.environ.get("JQ", "82")))
    img.source = "FILE"
    img.reload()
    m = bpy.data.materials.new(OUT.NAME)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.85
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = img
    m.node_tree.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    body.data.materials.clear()
    body.data.materials.append(m)

    for p in body.data.polygons:
        p.use_smooth = True

    for c in list(body.data.color_attributes):
        body.data.color_attributes.remove(c)

    ca = body.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color", [1.0] * (4 * len(body.data.loops)))
    body.data.color_attributes.active_color = ca
    l1 = lod(body, arm, "Body_LOD1", int(os.environ.get("LOD1", "3000")), OUT.TINY + LATE)
    l2 = lod(body, arm, "Body_LOD2", int(os.environ.get("LOD2", "1000")), OUT.LOD2_DROP)
    drop_parts(body, LATE)
    cap = int(os.environ.get("LOD0", "12000"))

    if rk.tris(body) > cap:
        capped = lod(body, arm, "Body_LOD0", cap - 40, ())
        bpy.data.objects.remove(body)
        body = capped
        body.name = "Body"

    print("LODS", rk.tris(body), rk.tris(l1), rk.tris(l2), "tex", os.path.getsize(path))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "final.blend"))

    for ob, fn in ((body, OUT.NAME + ".glb"), (l1, OUT.NAME + "_lod1.glb"), (l2, OUT.NAME + "_lod2.glb")):
        keep = ob.name
        others = [o for o in (body, l1, l2) if o is not ob]

        for o in others:
            o.name = o.name + "_x"

        ob.name = "Body"
        export(ob, arm, os.path.join(rk.OUTDIR, fn), fn == OUT.NAME + ".glb")
        ob.name = keep

        for o in others:
            o.name = o.name[:-2]

        print("EXPORT", fn, os.path.getsize(os.path.join(rk.OUTDIR, fn)))


{"body": body_stage, "weights": weights_stage, "gear": gear_stage, "gear_review": gear_review, "bake": bake_stage, "texture": texture_stage}[STAGE]()
