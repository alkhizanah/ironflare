import importlib
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

CHAR = os.environ["CHAR"]
os.environ.setdefault("REALWORK", os.path.expanduser(f"~/.cache/df-patches/realchar/work_{CHAR}"))

import bmesh
import bpy

import realgear as g
import realkit as rk

M = importlib.import_module(f"{CHAR}gear")
STAGE = os.environ.get("STAGE", "gear")
REV = os.path.join(rk.WORK, "review")
os.makedirs(REV, exist_ok=True)
RES = int(os.environ.get("RES", "2048"))


def base_name(n):
    n = n.split(".")[0]

    return n[:-3] if n.endswith("_hi") else n


def bones(arm):
    return {b.name: (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local) for b in arm.data.bones}


def gear_stage():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "body.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    B = bones(arm)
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
    groups = M.build(B, tree)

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
    high["role"] = M.BODY_ROLE
    bpy.data.objects.remove(fit)

    for o in list(rk.coll("WIP").objects):
        bpy.data.objects.remove(o)

    lows = list(rk.coll("LOW").objects)

    for o in lows:
        w = o.get("weight", "")

        if w == "body":
            pass
        elif w.startswith("rigid:"):
            rk.rigid(o, w.split(":")[1])
        elif w == "transfer":
            rk.transfer_weights(o, low)
        elif w.startswith("glove:"):
            side = w.split(":")[1]
            names = [f"DEF-forearm.{side}", f"DEF-hand.{side}"] + [f"DEF-f_{f}.0{k}.{side}" for f in ("index", "middle", "ring", "pinky") for k in (1, 2, 3)] + [f"DEF-thumb.0{k}.{side}" for k in (1, 2, 3)]
            rk.weights_by_segments(o, B, names, 5.0, 4, {f"DEF-hand.{side}": 2.5})
        elif w.startswith("boot:"):
            side = w.split(":")[1]
            rk.weights_by_segments(o, B, [f"DEF-shin.{side}", f"DEF-foot.{side}", f"DEF-toe.{side}"], 4.0, 3)
        elif w.startswith("avg:"):
            avg_weights(o, low, [float(x) for x in w.split(":")[1].split(",")])
        elif w.startswith("seg:"):
            names = w.split(":")[1].split(",")
            rk.weights_by_segments(o, B, names, 4.0, 4)

        if o is not low:
            o.parent = arm
            md = o.modifiers.new("Armature", "ARMATURE")
            md.object = arm

    cull_body(low)
    total = sum(rk.tris(o) for o in lows)
    print("GEAR lows", len(lows), "tris", total, "highs", len(rk.coll("HIGH").objects))

    for o in sorted(lows, key=lambda o: -rk.tris(o))[:30]:
        print("  ", o.name, rk.tris(o))

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "gear.blend"))


def avg_weights(ob, src, box):
    x0, x1, y0, y1, z0, z1 = box
    acc = {}

    for v in src.data.vertices:
        p = src.matrix_world @ v.co

        if x0 < p.x < x1 and y0 < p.y < y1 and z0 < p.z < z1:
            for gr in v.groups:
                n = src.vertex_groups[gr.group].name

                if n.startswith(("DEF-spine", "DEF-hips")):
                    acc[n] = acc.get(n, 0.0) + gr.weight

    top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
    s = sum(w for _, w in top)

    for gr in list(ob.vertex_groups):
        ob.vertex_groups.remove(gr)

    idx = list(range(len(ob.data.vertices)))

    for n, w in top:
        ob.vertex_groups.new(name=n).add(idx, w / s, "REPLACE")

    print("AVG", ob.name, [(n, round(w / s, 3)) for n, w in top])


def cull_body(low):
    bm = bmesh.new()
    bm.from_mesh(low.data)
    dead = [f for f in bm.faces if all(M.hidden(v.co) for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(low.data)
    bm.free()


def gear_review():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "gear.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    tag = os.environ.get("TAG", "g")

    for o in rk.coll("HIGH").objects:
        o.hide_render = True

    for az, nm in ((0, "front"), (90, "side"), (180, "back"), (-35, "q")):
        rk.clay(os.path.join(REV, f"{tag}_{nm}.png"), az, 0, (0, 0, 0.95), 2.05, (600, 1000))

    rk.clay(os.path.join(REV, f"{tag}_head.png"), -30, 5, (0, 0, 1.55), 0.75, (800, 800))
    rk.pose(arm, "Crouch_Fwd_Loop", 0.3)
    rk.clay(os.path.join(REV, f"{tag}_crouch.png"), -40, 10, (0, 0, 0.65), 1.9, (800, 800))
    rk.pose(arm, "Sprint_Loop", 0.3)
    rk.clay(os.path.join(REV, f"{tag}_run.png"), 70, 5, (0, 0, 0.95), 2.1, (700, 1000))
    rk.rest(arm)

    for o in rk.coll("LOW").objects:
        o.hide_render = True

    for o in rk.coll("HIGH").objects:
        o.hide_render = False

    rk.clay(os.path.join(REV, f"{tag}_high_q.png"), -35, 0, (0, 0, 0.95), 2.05, (600, 1000))
    rk.clay(os.path.join(REV, f"{tag}_high_head.png"), -30, 5, (0, 0, 1.5), 0.85, (800, 800))


def bake_stage():
    import time

    import numpy as np

    import importlib.util

    import realmats

    spec = importlib.util.spec_from_file_location("dfgpu", os.path.join(os.path.dirname(HERE), "gpu.py"))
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
    rk.select(lows, low)
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = "Body"
    body.data.name = "Body"
    body["pids"] = ",".join(names)
    print("CULL hidden faces", rk.cull_hidden(body), "tris now", rk.tris(body))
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
    mats = realmats.materials()
    mats.update({k: f() for k, f in M.ROLES.items()})

    for o in rk.coll("HIGH").objects:
        o.data.materials.clear()
        o.data.materials.append(mats[o.get("role", "nylon")])

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    print("GPU", gpu.enable(sc) if os.environ.get("GPU", "1") == "1" else False)
    sc.render.threads_mode = "FIXED"
    sc.render.threads = int(os.environ.get("THREADS", "6"))
    w = bpy.data.worlds.new("w")
    sc.world = w
    bk = sc.render.bake
    bk.margin = 8
    bk.use_cage = False
    bk.cage_extrusion = float(os.environ.get("CAGE", "0.01"))
    bk.max_ray_distance = 0.03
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


def compose(base, ao, cav):
    import numpy as np

    shade = (0.4 + 0.6 * np.clip(ao, 0, 1) ** 1.15) * (0.64 + 0.36 * np.clip(cav, 0, 1))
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


def lod(body, arm, name, target, drop):
    ob = body.copy()
    ob.data = body.data.copy()
    rk.coll("LOW").objects.link(ob)
    ob.name = name
    drop_parts(ob, drop)
    t = rk.tris(ob)
    m = ob.modifiers.new("dec", "DECIMATE")
    m.decimate_type = "COLLAPSE"
    m.ratio = min(1.0, target / max(t, 1))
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
    out = np.ones((RES, RES, 4), dtype=np.float32)
    out[..., :3] = compose(base, ao, cav)
    img = bpy.data.images.new(f"{CHAR}_base", RES, RES)
    img.pixels.foreach_set(out.ravel())
    path = os.path.join(rk.OUTDIR, f"{CHAR}_base.jpg")
    img.filepath_raw = path
    img.file_format = "JPEG"
    bpy.context.scene.render.image_settings.quality = int(os.environ.get("JQ", "82"))
    img.save()
    img.source = "FILE"
    img.reload()
    m = bpy.data.materials.new(CHAR)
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
    rk.limit_weights(body)
    l1 = lod(body, arm, "Body_LOD1", int(os.environ.get("LOD1", "3000")), M.TINY)
    l2 = lod(body, arm, "Body_LOD2", int(os.environ.get("LOD2", "1000")), M.TINY + M.LOD2_DROP)
    print("LODS", rk.tris(body), rk.tris(l1), rk.tris(l2), "tex", os.path.getsize(path))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "final.blend"))
    obs = (body, l1, l2)

    for ob, fn in ((body, f"{CHAR}.glb"), (l1, f"{CHAR}_lod1.glb"), (l2, f"{CHAR}_lod2.glb")):
        keep = ob.name
        others = [o for o in obs if o is not ob]

        for o in others:
            o.name = o.name + "_x"

        ob.name = "Body"
        export(ob, arm, os.path.join(rk.OUTDIR, fn), fn == f"{CHAR}.glb")
        ob.name = keep

        for o in others:
            o.name = o.name[:-2]

        print("EXPORT", fn, os.path.getsize(os.path.join(rk.OUTDIR, fn)))


{"gear": gear_stage, "gear_review": gear_review, "bake": bake_stage, "texture": texture_stage}[STAGE]()
