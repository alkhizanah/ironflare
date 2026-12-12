import importlib.util
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

import spec as S

args = sys.argv[sys.argv.index("--") + 1 :]
name = args[0]
cfg = S.VEHICLES[name]
car = args[1] if len(args) > 1 else os.path.join(S.ASSETS, cfg["out"])
dest = args[2] if len(args) > 2 else car
body_res = int(os.environ.get("PBR_RES", "1024"))
wheel_res = int(os.environ.get("PBR_WHEEL_RES", "512"))
os.makedirs(dest, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"

gspec = importlib.util.spec_from_file_location("dfgpu", os.path.join(S.REPO, "tools/blender/gpu.py"))
dfgpu = importlib.util.module_from_spec(gspec)
gspec.loader.exec_module(dfgpu)
print("GPU", dfgpu.enable(scene) if os.environ.get("GPU", "1") != "0" else False)


def match(matname, keys):
    return any(k == matname or k in matname for k in keys)


def import_glb(path, label):
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in scene.objects if o not in before and o.type == "MESH"]

    for o in [o for o in scene.objects if o not in before and o.type != "MESH"]:
        bpy.data.objects.remove(o)

    bpy.ops.object.select_all(action="DESELECT")

    for o in new:
        o.select_set(True)
        bpy.context.view_layer.objects.active = o

    if len(new) > 1:
        bpy.ops.object.join()

    ob = bpy.context.view_layer.objects.active
    ob.parent = None
    ob.data.transform(ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)
    ob.name = label

    return ob


def coords(ob):
    co = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", co)

    return co.reshape(-1, 3)


def fit(high, low):
    hi = coords(high).astype(np.float64)
    lo = coords(low).astype(np.float64)
    pick = lo[np.random.default_rng(1).permutation(len(lo))[:6000]]
    t = np.zeros(3)
    ky = 1.0

    for _ in range(12):
        moved = hi.copy()
        moved[:, 1] *= ky
        moved += t
        tree = kdtree.KDTree(len(moved))

        for i, p in enumerate(moved):
            tree.insert(p, i)

        tree.balance()
        idx = np.array([tree.find(p)[1] for p in pick])
        src = hi[idx]
        t[0] = np.mean(pick[:, 0] - src[:, 0])
        t[2] = np.mean(pick[:, 2] - src[:, 2])
        a = np.vstack([src[:, 1], np.ones(len(src))]).T
        ky, t[1] = np.linalg.lstsq(a, pick[:, 1], rcond=None)[0]

    moved = hi.copy()
    moved[:, 1] *= ky
    moved += t
    tree = kdtree.KDTree(len(moved))

    for i, p in enumerate(moved):
        tree.insert(p, i)

    tree.balance()
    err = np.array([tree.find(p)[2] for p in pick])
    print("FIT", np.round(t, 4), round(float(ky), 5), "median", float(np.median(err)), "p95", float(np.percentile(err, 95)))
    high.data.transform(Matrix.Translation(Vector(t)) @ Matrix.Diagonal((1, ky, 1, 1)))

    return float(np.median(err))


def principled(m):
    if m is None or not m.use_nodes:
        return None

    b = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]

    return b[0] if b else None


def output_of(m):
    outs = [n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"]

    for n in outs:
        if n.is_active_output:
            return n

    return outs[0]


def lum(c):
    return 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def rule(m):
    n = m.name

    if match(n, cfg.get("glass", [])):
        return ("const", 0.0, 0.0)

    if match(n, cfg.get("lights", [])):
        return ("const", 0.07, 0.0)

    if match(n, [k for k in cfg.get("wheel_mats", []) if "tyre" in k.lower() or "tire" in k.lower()] + cfg.get("rubber", [])):
        return ("const", 0.82, 0.0)

    for key, rough, metal in cfg.get("pbr", []):
        if match(n, [key]):
            return ("const", rough, metal)

    return ("source",)


def mask_emission(m):
    nt = m.node_tree
    out = output_of(m)
    keep = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
    em = nt.nodes.new("ShaderNodeEmission")
    em.name = "pbr_emit"
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    comb.name = "pbr_comb"
    r = rule(m)
    b = principled(m)

    if r[0] == "const" or b is None:
        rough, metal = (r[1], r[2]) if r[0] == "const" else (0.6, 0.0)
        comb.inputs[0].default_value = rough
        comb.inputs[1].default_value = metal
    else:
        coat = b.inputs["Coat Weight"].default_value if "Coat Weight" in b.inputs and not b.inputs["Coat Weight"].links else 0.0
        bc = b.inputs["Base Color"]
        dark = not bc.links and lum(bc.default_value) < 0.1
        rs = b.inputs["Roughness"]
        ms = b.inputs["Metallic"]
        mix = nt.nodes.new("ShaderNodeMath")
        mix.name = "pbr_rough"
        mix.operation = "MULTIPLY_ADD"
        mix.inputs[1].default_value = 1 - coat
        mix.inputs[2].default_value = 0.14 * coat

        if rs.links:
            nt.links.new(rs.links[0].from_socket, mix.inputs[0])
        else:
            mix.inputs[0].default_value = rs.default_value

        clamp = nt.nodes.new("ShaderNodeClamp")
        clamp.name = "pbr_clamp"
        clamp.inputs["Min"].default_value = 0.06
        clamp.inputs["Max"].default_value = 1.0
        nt.links.new(mix.outputs[0], clamp.inputs["Value"])
        nt.links.new(clamp.outputs[0], comb.inputs[0])

        if dark:
            comb.inputs[1].default_value = 0.0
        elif ms.links:
            nt.links.new(ms.links[0].from_socket, comb.inputs[1])
        else:
            comb.inputs[1].default_value = ms.default_value

    nt.links.new(comb.outputs[0], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])

    return keep


def restore(m, keep):
    nt = m.node_tree

    for n in list(nt.nodes):
        if n.name.startswith("pbr_"):
            nt.nodes.remove(n)

    if keep is not None:
        nt.links.new(keep, output_of(m).inputs["Surface"])


def target(ob, key, size):
    img = bpy.data.images.new(f"{ob.name}_{key}", size, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"

    for m in ob.data.materials:
        nt = m.node_tree
        node = nt.nodes.get("pbr_target") or nt.nodes.new("ShaderNodeTexImage")
        node.name = "pbr_target"
        node.image = img
        nt.nodes.active = node

    return img


def own_material(ob):
    m = bpy.data.materials.new(f"{ob.name}_bake")
    m.use_nodes = True
    ob.data.materials.clear()
    ob.data.materials.append(m)

    for p in ob.data.polygons:
        p.material_index = 0

    uv = ob.data.uv_layers[0]
    ob.data.uv_layers.active = uv
    uv.active_render = True


def bake(low, high, key, btype, size, samples, **kw):
    img = target(low, key, size)
    scene.cycles.samples = samples
    bpy.ops.object.select_all(action="DESELECT")

    if high is not None:
        high.select_set(True)

    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bk = scene.render.bake
    bk.use_selected_to_active = high is not None
    bk.cage_extrusion = float(os.environ.get("PBR_CAGE", "0.012"))
    bk.max_ray_distance = float(os.environ.get("PBR_RAY", "0.03"))
    bpy.ops.object.bake(type=btype, margin=8, margin_type="EXTEND", use_clear=True, **kw)
    px = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(px)
    print("BAKED", low.name, key, px.reshape(-1, 4).mean(0).round(3), flush=True)
    bpy.data.images.remove(img)

    return px.reshape(size, size, 4)


def save(px, path):
    size = px.shape[0]
    img = bpy.data.images.new(os.path.basename(path), size, size, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    out = np.ones((size, size, 4), np.float32)
    out[..., :3] = np.clip(px[..., :3], 0, 1)
    img.pixels.foreach_set(out.ravel())
    img.update()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print("WROTE", path)


def flatten(high):
    for m in high.data.materials:
        b = principled(m)

        if b is not None and match(m.name, cfg.get("flat_normals", [])):
            for l in list(b.inputs["Normal"].links):
                m.node_tree.links.remove(l)


def maps(low, high, size, label, occluders):
    own = bake(low, None, "own", "NORMAL", size, 1, normal_space="OBJECT", normal_r="POS_X", normal_g="POS_Z", normal_b="NEG_Y")[..., :3]
    nrm = bake(low, high, "nrm", "NORMAL", size, int(os.environ.get("PBR_NRM_SAMPLES", "64")), normal_space="OBJECT", normal_r="POS_X", normal_g="POS_Z", normal_b="NEG_Y")[..., :3]
    keep = {m.name: mask_emission(m) for m in high.data.materials if m is not None}
    gloss = bake(low, high, "gloss", "EMIT", size, 1)[..., :3]
    a = nrm * 2 - 1
    b = own * 2 - 1
    agree = (a * b).sum(-1)
    bad = agree < float(os.environ.get("PBR_AGREE", "0.35"))
    nrm = np.where(bad[..., None], own, nrm)
    print("FLIPPED", label, round(float(bad.mean()), 4))

    for m in high.data.materials:
        if m is not None:
            restore(m, keep[m.name])

    high.hide_render = True

    for o in occluders:
        o.hide_render = False

    world = bpy.data.worlds.get("pbrworld") or bpy.data.worlds.new("pbrworld")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    world.light_settings.distance = 0.25 if label.startswith("wheel") else 0.6
    ao = bake(low, None, "ao", "AO", size, int(os.environ.get("PBR_AO_SAMPLES", "96")))[..., 0]
    high.hide_render = False

    for o in occluders:
        o.hide_render = True

    mask = np.stack([gloss[..., 0], gloss[..., 1], np.clip(ao, 0, 1)], -1)
    save(nrm, os.path.join(dest, f"{label}.nrm.png"))
    save(mask, os.path.join(dest, f"{label}.mat.png"))


high = import_glb(cfg["src"], "high")
flatten(high)

if cfg.get("front", -1) == 1:
    high.data.transform(Matrix.Rotation(math.radians(180), 4, "Z"))

low = import_glb(os.path.join(car, "body.glb"), "low")
own_material(low)
err = fit(high, low)

if err > 0.002:
    raise SystemExit(f"high and low do not line up (median {err:.4f} m)")

info = json.load(open(os.path.join(here, "out", f"{name}.json")))
hero = info["hero"]
spots = []

for key in ("front", "rear"):
    x, y, z = hero[key]

    for side in (1, -1):
        spots.append(Vector((x * side, -z, y)))

wheel_low = None
copies = []

if os.path.exists(os.path.join(car, "wheel.glb")):
    wheel_low = import_glb(os.path.join(car, "wheel.glb"), "wheel_low")
    own_material(wheel_low)

    for k, at in enumerate(spots):
        c = bpy.data.objects.new(f"occ{k}", wheel_low.data)
        scene.collection.objects.link(c)
        flip = Matrix.Rotation(math.pi, 4, "Z") if at.x > 0 else Matrix.Identity(4)
        c.matrix_world = Matrix.Translation(at) @ flip
        c.hide_render = True
        copies.append(c)

maps(low, high, body_res, "body", copies)

if wheel_low is not None:
    for c in copies:
        c.hide_render = True

    low.hide_render = True
    wheel_low.matrix_world = Matrix.Translation(spots[0])
    maps(wheel_low, high, wheel_res, "wheel", [])

print("DONE", name)
