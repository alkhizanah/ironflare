import importlib.util
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

import gear
import look
import spec as S

args = sys.argv[sys.argv.index("--") + 1 :]
name = args[0]
cfg = S.VEHICLES[name]
kind = cfg["kind"]
air = kind == "jet" or cfg.get("air", False)
out = args[1] if len(args) > 1 else os.path.join(S.ASSETS, cfg.get("out", ("air/" if air else "cars/") + name))
res = int(os.environ.get("RES", "2048"))
wheel_res = int(os.environ.get("WHEEL_RES", "512"))
preview = os.environ.get("PREVIEW")
os.makedirs(out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"

gspec = importlib.util.spec_from_file_location("dfgpu", os.path.join(S.REPO, "tools/blender/gpu.py"))
dfgpu = importlib.util.module_from_spec(gspec)
gspec.loader.exec_module(dfgpu)
print("GPU", dfgpu.enable(scene) if os.environ.get("GPU", "1") != "0" else False)


def meshes():
    return [o for o in scene.objects if o.type == "MESH"]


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


def match(matname, keys):
    return any(k == matname or k in matname for k in keys)


def ensure_color_base(ob):
    if not ob.data.color_attributes:
        return

    attr = ob.data.color_attributes[0].name

    for m in ob.data.materials:
        if m is None or not m.use_nodes:
            continue

        bs = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]

        if not bs or bs[0].inputs["Base Color"].links:
            continue

        node = m.node_tree.nodes.new("ShaderNodeVertexColor")
        node.layer_name = attr
        mix = m.node_tree.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1
        mix.inputs["A"].default_value = bs[0].inputs["Base Color"].default_value
        m.node_tree.links.new(node.outputs["Color"], mix.inputs["B"])
        m.node_tree.links.new(mix.outputs["Result"], bs[0].inputs["Base Color"])


def rotate_z(ob, deg):
    ob.data.transform(Matrix.Rotation(math.radians(deg), 4, "Z"))


def bounds(ob):
    co = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)

    return co.min(0), co.max(0), co


def align_length(ob):
    _, _, co = bounds(ob)
    xy = co[:, :2] - co[:, :2].mean(0)
    best, best_a = 1e9, 0

    for a in np.radians(np.arange(-45, 45, 0.25)):
        c, s = math.cos(a), math.sin(a)
        x = xy[:, 0] * c - xy[:, 1] * s
        w = np.percentile(x, 99.5) - np.percentile(x, 0.5)

        if w < best:
            best, best_a = w, a

    rotate_z(ob, math.degrees(best_a))
    print("ALIGN", round(math.degrees(best_a), 2))


def ground_centre(ob):
    lo, hi, _ = bounds(ob)
    dy = 0 if cfg.get("keep_y") else -(lo[1] + hi[1]) / 2
    ob.data.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, dy, -lo[2])))


def drop_far(ob, keep_y):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    seen = set()
    drop = []

    for v in bm.verts:
        if v.index in seen:
            continue

        stack, comp = [v], []
        seen.add(v.index)

        while stack:
            u = stack.pop()
            comp.append(u)

            for e in u.link_edges:
                w = e.other_vert(u)

                if w.index not in seen:
                    seen.add(w.index)
                    stack.append(w)

        ys = [u.co.y for u in comp]

        if abs((max(ys) + min(ys)) / 2) > keep_y:
            drop.extend(comp)

    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    print("DROPFAR", len(drop))


def drop_strays(ob):
    comps = components(ob, list(range(len(ob.data.polygons))))
    boxes = [comp_box(ob, c) for c in comps]
    big = max(range(len(comps)), key=lambda i: float(np.prod(boxes[i][1] - boxes[i][0] + 1e-3)))
    blo, bhi = boxes[big]
    drop = set()

    for c, (lo, hi) in zip(comps, boxes):
        mid = (lo + hi) / 2

        if np.any(mid < blo - 0.3) or np.any(mid > bhi + 0.3):
            drop.update(c)

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in drop], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    print("STRAYS", len(drop))


def split_faces(ob, pick, label):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    sel = [f for f in bm.faces if pick(f)]
    other = bmesh.new()
    other.from_mesh(ob.data)
    other.faces.ensure_lookup_table()
    keep = set(f.index for f in sel)
    bmesh.ops.delete(other, geom=[f for f in other.faces if f.index not in keep], context="FACES")
    bmesh.ops.delete(bm, geom=sel, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.delete(other, geom=[v for v in other.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    me = ob.data.copy()
    other.to_mesh(me)
    other.free()
    part = bpy.data.objects.new(label, me)
    scene.collection.objects.link(part)

    return part


def wheel_split(ob):
    keys = cfg.get("wheel_mats", [])
    mats = [i for i, m in enumerate(ob.data.materials) if m and match(m.name, keys)]
    me = ob.data
    pts = {}

    for p in me.polygons:
        if p.material_index not in mats:
            continue

        c = p.center
        q = (c.x > 0, c.y > 0)
        pts.setdefault(q, []).extend(me.vertices[v].co.copy() for v in p.vertices)

    wheels = {}

    for q, vs in pts.items():
        a = np.array([tuple(v) for v in vs])
        lo, hi = a.min(0), a.max(0)
        c = (lo + hi) / 2
        r = max(max(hi[2] - lo[2], hi[1] - lo[1]) / 2, c[2])
        xl, xh = np.percentile(a[:, 0], 3), np.percentile(a[:, 0], 97)
        c[0] = (xl + xh) / 2
        wheels[q] = [c, r, max((xh - xl) / 2, r * 0.3)]

    if len(wheels) != 4:
        raise SystemExit(f"expected 4 wheels, got {len(wheels)}")

    shift = float(np.mean([w[0][0] for w in wheels.values()]))
    ob.data.transform(Matrix.Translation((-shift, 0, 0)))

    for q, w in wheels.items():
        w[0] = w[0].copy()
        w[0][0] -= shift

    for axle in (False, True):
        l, rgt = wheels[(False, axle)], wheels[(True, axle)]
        x = (abs(l[0][0]) + abs(rgt[0][0])) / 2
        l[0][0], rgt[0][0] = -x, x

    for q, w in wheels.items():
        print("WHEEL", q, np.round(w[0], 3), round(w[1], 3), round(w[2], 3))

    def inside(f, w):
        c, r, hw = w

        for v in f.verts:
            if (v.co.y - c[1]) ** 2 + (v.co.z - c[2]) ** 2 > (r * 1.05) ** 2:
                return False

            if abs(v.co.x - c[0]) > hw * 1.35:
                return False

        return True

    front_left = wheels[(False, False)]
    rear_left = wheels[(False, True)]
    parts = {}

    for q, w in wheels.items():
        part = split_faces(ob, lambda f, w=w: inside(f, w), f"w{int(q[0])}{int(q[1])}")
        parts[q] = part

    wheel = parts[(False, False)]
    wheel.data.transform(Matrix.Translation(-Vector(front_left[0])))
    wheel.name = "wheel"
    result = {"wheel": wheel}
    differs = abs(rear_left[1] - front_left[1]) / front_left[1] > 0.03 or abs(rear_left[2] - front_left[2]) / front_left[2] > 0.1

    if differs:
        rear = parts[(False, True)]
        rear.data.transform(Matrix.Translation(-Vector(rear_left[0])))
        rear.name = "wheelR"
        result["wheelR"] = rear

    for q, p in parts.items():
        if p not in result.values():
            bpy.data.objects.remove(p)

    hero = {
        "front": [float(front_left[0][0]), float(front_left[0][2]), float(-front_left[0][1])],
        "rear": [float(rear_left[0][0]), float(rear_left[0][2]), float(-rear_left[0][1])],
        "wheel": float(front_left[1]),
        "rear_wheel": float(rear_left[1]),
    }

    return result, hero


def gear_split(ob, rule):
    low, top, extent = rule
    picked = set()

    for comp in components(ob, list(range(len(ob.data.polygons)))):
        lo, hi = comp_box(ob, comp)
        size = hi - lo

        if lo[2] < low and hi[2] < top and max(size[0], size[1]) < extent:
            picked.update(comp)
            print("GEAR", len(comp), np.round(lo, 2), np.round(hi, 2))

    if not picked:
        return None

    return split_faces(ob, lambda f: f.index in picked, "gear")


def lower_gear(ob, y_lo, y_hi, drop, rigid):
    picked = [v for v in ob.data.vertices if y_lo <= v.co.y <= y_hi]

    if not picked:
        raise SystemExit("gear_drop picked nothing")

    low = min(v.co.z for v in picked)
    top = max(v.co.z for v in picked)

    for v in picked:
        w = min(max((top - v.co.z) / max(top - low - rigid, 0.05), 0.0), 1.0)
        v.co.z = max(v.co.z - drop * w, 0.0)

    ob.data.update()
    print("GEARDROP", len(picked), round(low, 3), "->", round(min(v.co.z for v in picked), 3))


def components(ob, faces):
    me = ob.data
    vf = {}

    for f in faces:
        for v in me.polygons[f].vertices:
            vf.setdefault(v, []).append(f)

    seen = set()
    out = []

    for f in faces:
        if f in seen:
            continue

        stack, comp = [f], []
        seen.add(f)

        while stack:
            g = stack.pop()
            comp.append(g)

            for v in me.polygons[g].vertices:
                for h in vf[v]:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)

        out.append(comp)

    return out


def mat_faces(ob, key):
    ids = [i for i, m in enumerate(ob.data.materials) if m and (m.name == key or key in m.name)]

    return [p.index for p in ob.data.polygons if p.material_index in ids]


def comp_box(ob, comp):
    me = ob.data
    a = np.array([tuple(me.vertices[v].co) for f in comp for v in me.polygons[f].vertices])

    return a.min(0), a.max(0)


def probe_low(ob, top):
    allf = list(range(len(ob.data.polygons)))

    for comp in components(ob, allf):
        lo, hi = comp_box(ob, comp)

        if hi[2] < top:
            print("LOW", len(comp), np.round(lo, 2), np.round(hi, 2))


def probe(ob, key):
    if key.startswith("LOW:"):
        probe_low(ob, float(key[4:]))

        return

    for comp in components(ob, mat_faces(ob, key)):
        lo, hi = comp_box(ob, comp)
        mats = sorted(set(ob.data.materials[ob.data.polygons[f].material_index].name for f in comp))
        print("PROBE", key, len(comp), np.round(lo, 3), np.round(hi, 3), mats)


def strip(ob, rules):
    drop = set()

    for key, lo_box, hi_box in rules:
        for comp in components(ob, mat_faces(ob, key)):
            lo, hi = comp_box(ob, comp)

            if all(lo[k] >= lo_box[k] and hi[k] <= hi_box[k] for k in range(3)):
                drop.update(comp)

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in drop], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    print("STRIP", len(drop))


def far_wheels(low, hero, segs):
    bm = bmesh.new()
    bm.from_mesh(low.data)
    uv = bm.loops.layers.uv.active
    col = bm.loops.layers.color.get("Col")
    made = []

    for key, rkey in (("front", "wheel"), ("rear", "rear_wheel")):
        x, y, z = hero[key]
        r = hero.get(rkey) or hero["wheel"]

        for side in (1, -1):
            cx, cy, cz = x * side, -z, y
            hw = r * 0.42
            rings = []

            for dx in (-hw, hw):
                ring = []

                for k in range(segs):
                    a = 2 * math.pi * k / segs
                    ring.append(bm.verts.new((cx + dx, cy + math.cos(a) * r, cz + math.sin(a) * r)))

                rings.append(ring)

            faces = [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[1])]

            for k in range(segs):
                a, b = rings[0][k], rings[0][(k + 1) % segs]
                c, d = rings[1][(k + 1) % segs], rings[1][k]
                faces.append(bm.faces.new((a, b, c, d)))

            for f in faces:
                for loop in f.loops:
                    loop[uv].uv = look.dark_uv

                    if col is not None:
                        loop[col] = (1, 1, 1, 1)

            made.extend(faces)

    bmesh.ops.recalc_face_normals(bm, faces=made)
    bmesh.ops.triangulate(bm, faces=[f for f in made if len(f.verts) > 3])
    bm.to_mesh(low.data)
    bm.free()


parts = {}
hero = dict(cfg.get("hero", {}))

if kind == "existing":
    for label, path in cfg["parts"].items():
        parts[label] = import_glb(path, label)
else:
    body = import_glb(cfg["src"], "body")
    look.weld(body)

    if cfg.get("align"):
        align_length(body)

    if cfg.get("front", -1) == 1:
        rotate_z(body, 180)

    if cfg.get("strays"):
        drop_strays(body)

    if cfg.get("length"):
        lo, hi, _ = bounds(body)
        k = cfg["length"] / float(hi[1] - lo[1])
        body.data.transform(Matrix.Diagonal((1, k, 1, 1)))

    ground_centre(body)
    parts["body"] = body

    if os.environ.get("PROBE"):
        probe(body, os.environ["PROBE"])
        raise SystemExit(0)

    if cfg.get("strip"):
        strip(body, cfg["strip"])

    if cfg.get("wheel_mats"):
        wheels, hero = wheel_split(body)
        parts.update(wheels)

    if cfg.get("make_gear"):
        parts["gear"] = gear.build(scene, body, cfg["make_gear"])
    elif kind == "jet" and cfg.get("gear"):
        legs = gear_split(body, cfg["gear"])

        if legs:
            parts["gear"] = legs

    if cfg.get("new_gear"):
        bpy.data.objects.remove(parts["gear"])
        parts["gear"] = gear.build(scene, body, cfg["new_gear"])

    for y_lo, y_hi, drop, rigid in cfg.get("gear_drop", []):
        lower_gear(parts["gear"], y_lo, y_hi, drop, rigid)

for ob in parts.values():
    ensure_color_base(ob)

info = {"name": name, "hero": hero}
lo, hi, _ = bounds(parts["body"])
info["box"] = {"min": [float(v) for v in lo], "max": [float(v) for v in hi]}
print("BOX", np.round(lo, 3), np.round(hi, 3))

for label, ob in parts.items():
    size = res if label == "body" else (wheel_res if label.startswith("wheel") else max(256, res // 2))
    img = look.bake_and_paint(scene, ob, cfg, label, size, air, hero)
    look.finish(ob, img, label)

    for lod, ratio in (("lod1", 0.35), ("lod2", 0.12)) if label == "body" else ():
        low = look.decimate_copy(ob, ratio, f"{label}.{lod}")

        if hero and "wheel" in parts:
            far_wheels(low, hero, 14 if lod == "lod1" else 10)
        look.export(low, os.path.join(out, f"{label}.{lod}.glb"), images=False)
        info[f"{label}_{lod}_tris"] = len(low.data.polygons)

    glass_path = os.path.join(out, "glass.glb")

    if label == "body" and os.path.exists(glass_path):
        os.remove(glass_path)

    if label == "body" and kind == "car" and cfg.get("see_through") and "glassy" in ob.data.attributes:
        flags = [0] * len(ob.data.polygons)
        ob.data.attributes["glassy"].data.foreach_get("value", flags)
        glassy = {i for i, v in enumerate(flags) if v}

        if glassy:
            pane = split_faces(ob, lambda f: f.index in glassy, "glass")
            look.export(pane, glass_path, images=False)
            info["glass_tris"] = len(pane.data.polygons)

    look.export(ob, os.path.join(out, f"{label}.glb"), images=True)
    info[f"{label}_tris"] = len(ob.data.polygons)
    print("STATS", name, label, len(ob.data.polygons), [round(v, 3) for v in ob.dimensions])

os.makedirs(os.path.join(here, "out"), exist_ok=True)

with open(os.path.join(here, "out", f"{name}.json"), "w") as f:
    json.dump(info, f)

if preview:
    bpy.ops.wm.save_as_mainfile(filepath=preview)

print("DONE", name)
