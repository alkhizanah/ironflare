import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

import realbody
import realgear as g
import realkit as rk
import swatgear as sg

STAGE = os.environ.get("STAGE", "body")
os.makedirs(rk.WORK, exist_ok=True)
REV = os.path.join(rk.WORK, "review")
os.makedirs(REV, exist_ok=True)


def body_stage():
    arm, B = rk.load_rig()
    high = realbody.build(B)
    low = realbody.retopo(high, int(os.environ.get("FACES", "2300")))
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
    print("WEIGHTS unweighted", empty, "groups", [g.name for g in low.vertex_groups])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "body.blend"))


def base_name(n):
    n = n.split(".")[0]

    return n[:-3] if n.endswith("_hi") else n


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
    groups = []
    groups.append(("rigid:DEF-head", [sg.head(False, B)], [sg.head(True, B)]))
    groups.append(("rigid:DEF-head", [sg.helmet_shell(False), *sg.visor(False), *sg.helmet_bits(False)], [sg.helmet_shell(True), *sg.visor(True), *sg.helmet_bits(True)]))
    groups.append(("transfer", sg.carrier(False, tree), sg.carrier(True, tree)))
    groups.append(("transfer", sg.belt(False, tree), sg.belt(True, tree)))

    for side, sx in sg.SIDES:
        lo, hi = sg.thigh_rig(False, tree, B, side, sx), sg.thigh_rig(True, tree, B, side, sx)
        groups.append((f"rigid:DEF-thigh.{side}", [o for o in lo if not o.name.startswith("hanger")], [o for o in hi if not o.name.startswith("hanger")]))
        groups.append(("transfer", [o for o in lo if o.name.startswith("hanger")], [o for o in hi if o.name.startswith("hanger")]))
        groups.append((f"glove:{side}", sg.glove(False, B, side, sx), sg.glove(True, B, side, sx)))
        groups.append((f"boot:{side}", sg.boot(False, B, side, sx), sg.boot(True, B, side, sx)))

    lp, hp = sg.pads(False, B), sg.pads(True, B)

    for (lo, bone), (hi, _) in zip(lp, hp):
        groups.append((bone if bone == "transfer" else f"rigid:{bone}", [lo], [hi]))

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
    high["role"] = "uniform"
    bpy.data.objects.remove(fit)

    for o in list(rk.coll("WIP").objects):
        bpy.data.objects.remove(o)

    lows = [o for o in rk.coll("LOW").objects]
    total = 0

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

        if o is not low:
            o.parent = arm
            md = o.modifiers.new("Armature", "ARMATURE")
            md.object = arm

        total += rk.tris(o)

    cull_body(low)
    total = sum(rk.tris(o) for o in lows)
    print("GEAR lows", len(lows), "tris", total, "highs", len(rk.coll("HIGH").objects))

    for o in sorted(lows, key=lambda o: -rk.tris(o))[:25]:
        print("  ", o.name, rk.tris(o))

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "gear.blend"))


def hidden(p):
    x, y, z = p
    ax = abs(x)

    if z < 0.235:
        return True

    if ax > 0.722:
        return True

    if 0.957 < z < 0.99 and ax < 0.25:
        return True

    if 1.085 < z < 1.235 and ax < 0.2:
        return True

    if 1.235 <= z < 1.385 and ax < 0.105:
        return True

    return False


def cull_body(low):
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(low.data)
    dead = [f for f in bm.faces if all(hidden(v.co) for v in f.verts)]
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
        rk.clay(os.path.join(REV, f"{tag}_{nm}.png"), az, 0, (0, 0, 0.92), 2.0, (600, 1000))

    rk.clay(os.path.join(REV, f"{tag}_head.png"), -30, 5, (0, 0, 1.45), 0.75, (800, 800))
    rk.pose(arm, "Crouch_Fwd_Loop", 0.3)
    rk.clay(os.path.join(REV, f"{tag}_crouch.png"), -40, 10, (0, 0, 0.6), 1.8, (800, 800))
    rk.pose(arm, "Jog_Fwd_Loop", 0.25)
    rk.clay(os.path.join(REV, f"{tag}_jog.png"), 70, 5, (0, 0, 0.95), 2.1, (700, 1000))
    rk.rest(arm)

    for o in rk.coll("LOW").objects:
        o.hide_render = True

    for o in rk.coll("HIGH").objects:
        o.hide_render = False

    rk.clay(os.path.join(REV, f"{tag}_high_q.png"), -35, 0, (0, 0, 0.92), 2.0, (600, 1000))
    rk.clay(os.path.join(REV, f"{tag}_high_torso.png"), -25, 5, (0, 0, 1.3), 0.9, (800, 800))


RES = int(os.environ.get("RES", "2048"))
TINY = ("antenna", "knob", "hubcap", "chin", "bungee", "tab", "buckle_bar", "slide_end", "gtab", "drag", "shroud", "cupring", "visor_gasket", "rail", "hanger", "legstrap", "kneestrap", "thenar", "knuckle", "bootcollar", "light", "radio_body")
LOD2_DROP = TINY + ("mag", "flap", "admin", "radio", "side", "pmag", "dump", "ifak", "legpouch", "holster_hood", "elbow", "kneesoft", "shoulderpad", "cup", "hub", "grip", "platform", "collar", "strap")


def bake_stage():
    import numpy as np

    import realmats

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

    for o in rk.coll("HIGH").objects:
        o.data.materials.clear()
        o.data.materials.append(mats[o.get("role", "nylon")])

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 2
    w = bpy.data.worlds.new("w")
    sc.world = w
    bk = sc.render.bake
    bk.margin = 8
    bk.use_cage = False
    bk.cage_extrusion = 0.006
    bk.max_ray_distance = 0.022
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
        img.generated_color = (0.02, 0.02, 0.022, 1.0) if kind == "DIFFUSE" else (1, 1, 1, 1)
        tex.image = img
        sc.cycles.samples = samples

        if distance is not None:
            w.light_settings.distance = distance

        rk.select(highs + [body], body)
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, **kw)
        a = np.empty(RES * RES * 4, dtype=np.float32)
        img.pixels.foreach_get(a)

        return a.reshape(RES, RES, 4)

    import time

    t0 = time.time()
    base = run("DIFFUSE", 8, pass_filter={"COLOR"})
    print("BAKE color", round(time.time() - t0))
    ao = run("AO", 40, 0.3)[..., 0]
    print("BAKE ao", round(time.time() - t0))
    cav = run("AO", 24, 0.025)[..., 0]
    print("BAKE cav", round(time.time() - t0))
    np.save(os.path.join(rk.WORK, "base.npy"), base[..., :3].astype(np.float16))
    np.save(os.path.join(rk.WORK, "ao.npy"), ao.astype(np.float16))
    np.save(os.path.join(rk.WORK, "cav.npy"), cav.astype(np.float16))
    body.data.materials.clear()

    for o in highs:
        bpy.data.objects.remove(o)

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "baked.blend"))


def compose(base, ao, cav):
    import numpy as np

    shade = (0.38 + 0.62 * np.clip(ao, 0, 1) ** 1.15) * (0.62 + 0.38 * np.clip(cav, 0, 1))
    lin = np.clip(base * shade[..., None], 0, 1)

    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


def export(body, arm, path, anims=True):
    rk.select([arm, body], arm)
    kw = dict(filepath=path, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="JPEG", export_jpeg_quality=int(os.environ.get("JQ", "82")), export_yup=True, export_apply=False, export_skins=True, export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True, export_vertex_color="ACTIVE")

    kw["export_animations"] = anims

    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError:
        kw.pop("export_vertex_color")
        kw.pop("export_jpeg_quality")
        bpy.ops.export_scene.gltf(**kw)


def drop_parts(ob, words):
    import bmesh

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


def lod(body, name, ratio_tris, drop):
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
    arm_mod = [x for x in ob.modifiers if x.type == "ARMATURE"]

    for x in arm_mod:
        ob.modifiers.remove(x)

    rk.apply_mods(ob)
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = body.modifiers["Armature"].object if "Armature" in body.modifiers else [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    rk.limit_weights(ob)

    return ob


def texture_stage():
    import numpy as np

    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "baked.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    arm.data.pose_position = "POSE"
    body = bpy.data.objects["Body"]
    base = np.load(os.path.join(rk.WORK, "base.npy")).astype(np.float32)
    ao = np.load(os.path.join(rk.WORK, "ao.npy")).astype(np.float32)
    cav = np.load(os.path.join(rk.WORK, "cav.npy")).astype(np.float32)
    out = np.ones((RES, RES, 4), dtype=np.float32)
    out[..., :3] = compose(base, ao, cav)
    tres = int(os.environ.get("TRES", str(RES)))
    img = bpy.data.images.new("swat_base", RES, RES)
    img.pixels.foreach_set(out.ravel())

    if tres != RES:
        img.scale(tres, tres)

    path = os.path.join(rk.OUTDIR, "swat_base.jpg")
    img.filepath_raw = path
    img.file_format = "JPEG"
    bpy.context.scene.render.image_settings.quality = int(os.environ.get("JQ", "82"))
    img.save()
    img.source = "FILE"
    img.reload()
    m = bpy.data.materials.new("swat")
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
    l1 = lod(body, "Body_LOD1", int(os.environ.get("LOD1", "3000")), TINY)
    l2 = lod(body, "Body_LOD2", int(os.environ.get("LOD2", "1000")), LOD2_DROP)
    print("LODS", rk.tris(body), rk.tris(l1), rk.tris(l2), "tex", os.path.getsize(path))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(rk.WORK, "final.blend"))

    for ob, fn in ((body, "swat.glb"), (l1, "swat_lod1.glb"), (l2, "swat_lod2.glb")):
        keep = ob.name
        others = [o for o in (body, l1, l2) if o is not ob]

        for o in others:
            o.name = o.name + "_x"

        ob.name = "Body"
        export(ob, arm, os.path.join(rk.OUTDIR, fn), fn == "swat.glb")
        ob.name = keep

        for o in others:
            o.name = o.name[:-2]

        print("EXPORT", fn, os.path.getsize(os.path.join(rk.OUTDIR, fn)))


def review_stage():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(rk.WORK, "body.blend"))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    high = bpy.data.objects["body_high"]
    low = bpy.data.objects["body_low"]
    tag = os.environ.get("TAG", "a")
    high.hide_render = True
    rk.clay(os.path.join(REV, f"{tag}_low_front.png"), 0)
    rk.clay(os.path.join(REV, f"{tag}_low_side.png"), 90)
    high.hide_render = False
    low.hide_render = True
    rk.clay(os.path.join(REV, f"{tag}_high_q.png"), -35)
    high.hide_render = True
    low.hide_render = False
    rk.pose(arm, os.environ.get("ACT", "Crouch_Fwd_Loop"), 0.3)
    rk.clay(os.path.join(REV, f"{tag}_pose_q.png"), -35)
    rk.clay(os.path.join(REV, f"{tag}_wire_q.png"), -35)


{"body": body_stage, "weights": weights_stage, "review": review_stage, "gear": gear_stage, "gear_review": gear_review, "bake": bake_stage, "texture": texture_stage}[STAGE]()
