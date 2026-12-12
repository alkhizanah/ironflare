import json
import math
import os
import re
import sys
from collections import Counter

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

import detailspec as D
import look
import msimp

args = sys.argv[sys.argv.index("--") + 1 :]
name = args[0]
cfg = D.CARS[name]
out = args[1]
res = int(os.environ.get("RES", "2048"))
wheel_res = int(os.environ.get("WHEEL_RES", "1024"))
os.makedirs(out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.render.threads_mode = "FIXED"
scene.render.threads = int(os.environ.get("THREADS", "8"))

CATS = ["SRC", "PAINT", "BLACK", "WINDOW", "GLASS", "HEAD", "LENS", "TAIL", "CHROME", "WHEEL", "RUBBER", "PLATE", "INSIDE", "UNDER", "CARBON"]
AO_KEEP = {"PAINT": 0.45, "BLACK": 0.5, "WINDOW": 0.15, "GLASS": 0.1, "HEAD": 0.2, "LENS": 0.2, "TAIL": 0.2, "CHROME": 0.35, "WHEEL": 0.45, "RUBBER": 0.45, "PLATE": 0.25, "INSIDE": 0.6, "UNDER": 0.75, "CARBON": 0.45, "SRC": 0.55}
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def deselect():
    bpy.ops.object.select_all(action="DESELECT")


def activate(ob):
    deselect()
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def coords(ob):
    co = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", co)

    return co.reshape(-1, 3)


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def load_source():
    bpy.ops.import_scene.gltf(filepath=os.path.expanduser(cfg["src"]))
    meshes = [o for o in scene.objects if o.type == "MESH"]

    for o in meshes:
        o.data = o.data.copy()
        o.data.transform(o.matrix_world)

        if o.matrix_world.determinant() < 0:
            o.data.flip_normals()

    for o in meshes:
        o.parent = None
        o.matrix_world = Matrix.Identity(4)

    for o in [o for o in scene.objects if o.type != "MESH"]:
        bpy.data.objects.remove(o)

    kept = []

    for o in meshes:
        if cfg.get("drop") and re.search(cfg["drop"], o.name):
            bpy.data.objects.remove(o)
            continue

        kept.append(o)

    return kept


def drop_materials(ob, pattern):
    ids = {i for i, m in enumerate(ob.data.materials) if m and re.search(pattern, m.name)}

    if not ids:
        return

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in ids], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def largest_part(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.faces.ensure_lookup_table()
    seen = set()
    comps = []

    for f in bm.faces:
        if f in seen:
            continue

        stack, comp = [f], []
        seen.add(f)

        while stack:
            g = stack.pop()
            comp.append(g)

            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)

        comps.append(comp)

    best = max(comps, key=lambda c: sum(f.calc_area() for f in c))
    keep = set(best)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def category(obname, matname):
    for obj, mat, cat, weight in cfg["rules"]:
        if (not obj or re.search(obj, obname)) and (not mat or re.search(mat, matname)):
            return cat, weight

    return "SRC", 1.0


made = {}


def tag(ob):
    if not ob.data.materials:
        ob.data.materials.append(bpy.data.materials.new("empty"))

    for i, m in enumerate(ob.data.materials):
        if m is None:
            m = bpy.data.materials.new("empty")

        base = m.get("base", m.name)
        cat, weight = category(ob.name, base)
        key = (base, cat, weight)

        if key not in made:
            copy = m.copy()
            copy.name = f"{len(made):02d}_{cat}"
            copy["base"] = base
            copy["cat"] = cat
            copy["weight"] = float(weight)
            made[key] = copy

        ob.data.materials[i] = made[key]


def join(objects, label):
    deselect()

    for o in objects:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objects[0]

    if len(objects) > 1:
        bpy.ops.object.join()

    ob = bpy.context.view_layer.objects.active
    ob.name = label
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(ob.data)
    bm.free()
    slots = list(ob.data.materials)
    unique = []

    for m in slots:
        if m not in unique:
            unique.append(m)

    index = [unique.index(m) for m in slots]
    values = [index[p.material_index] for p in ob.data.polygons]
    ob.data.materials.clear()

    for m in unique:
        ob.data.materials.append(m)

    ob.data.polygons.foreach_set("material_index", values)

    return ob


def face_out(ob):
    me = ob.data
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])
    golden = math.pi * (3 - 5**0.5)
    rays = []

    for k in range(48):
        z = 1 - 2 * (k + 0.5) / 48
        r = (1 - z * z) ** 0.5
        rays.append(Vector((math.cos(golden * k) * r, math.sin(golden * k) * r, z)))

    flip = []
    keys = [tuple(sorted(tuple(round(c, 4) for c in me.vertices[v].co) for v in p.vertices)) for p in me.polygons]
    paired = {k for k, n in Counter(keys).items() if n > 1}

    for p in me.polygons:
        if keys[p.index] in paired:
            continue

        n = p.normal.copy()
        c = p.center.copy()
        scores = []

        for side in (n, -n):
            seen = tried = 0

            for d in rays:
                if d.dot(side) < 0.25 or d.z < -0.2:
                    continue

                tried += 1
                seen += tree.ray_cast(c + side * 0.003, d)[0] is None

            scores.append(seen / tried if tried else 0.0)

        if scores[1] > scores[0] + 0.25 and scores[0] < 0.05:
            flip.append(p.index)

    if not flip:
        print("FACEOUT", ob.name, 0)

        return

    normals = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", normals)
    normals = normals.reshape(-1, 3).copy()
    keep = {}

    for p in me.polygons:
        for li in p.loop_indices:
            keep[(p.index, me.loops[li].vertex_index)] = normals[li]

    flipped = set(flip)

    for i in flip:
        me.polygons[i].flip()

    me.update()
    result = []

    for p in me.polygons:
        for li in p.loop_indices:
            n = keep[(p.index, me.loops[li].vertex_index)]
            result.append(tuple(-n if p.index in flipped else n))

    me.normals_split_custom_set(result)
    print("FACEOUT", ob.name, len(flip), "of", len(me.polygons))


def reduce_body(body, budget):
    have = tri_count(body)

    if have <= budget:
        return

    mats = list(body.data.materials)
    soft = {i for i, m in enumerate(mats) if m["cat"] in ("INSIDE", "UNDER")}
    keep = {i for i, m in enumerate(mats) if m["cat"] in ("HEAD", "TAIL", "LENS", "PAINT", "WINDOW")}
    sizes = [0, 0, 0]

    for p in body.data.polygons:
        k = 0 if p.material_index in soft else (2 if p.material_index in keep else 1)
        sizes[k] += 1

    paint = sizes[2]
    rest = budget - paint
    factor = rest / max(1, sizes[0] * 0.6 + sizes[1])
    targets = [int(sizes[0] * 0.6 * factor), int(sizes[1] * factor), paint]
    groups = [
        {"name": "soft", "mats": soft, "tris": targets[0], "error": 0.02, "options": msimp.PERMISSIVE, "protect": False},
        {"name": "other", "mats": set(range(len(mats))) - soft - keep, "tris": targets[1], "error": 0.006, "options": msimp.PERMISSIVE, "protect": True},
        {"name": "keep", "mats": keep, "tris": targets[2], "error": 0.0015, "options": 0, "protect": True},
    ]

    for attempt in range(6):
        source = body.data.copy()
        msimp.reduce(body, groups)
        got = tri_count(body)
        print("REDUCED", have, "->", got, "budget", budget)

        if got <= budget * 1.01:
            bpy.data.meshes.remove(source)

            return

        old = body.data
        body.data = source
        bpy.data.meshes.remove(old)

        for g in groups[:2]:
            g["error"] *= 1.6

        groups[1]["protect"] = attempt < 2

    msimp.reduce(body, groups)


def setup_materials(ob):
    for m in ob.data.materials:
        m.use_nodes = True
        nt = m.node_tree

        for n in list(nt.nodes):
            if n.type == "BSDF_PRINCIPLED":
                for key, value in (("Alpha", 1.0), ("Transmission Weight", 0.0)):
                    for link in list(n.inputs[key].links):
                        nt.links.remove(link)

                    n.inputs[key].default_value = value

            if n.type == "TEX_IMAGE" and not n.inputs["Vector"].links:
                uvn = nt.nodes.new("ShaderNodeUVMap")
                uvn.uv_map = "UVMap"
                nt.links.new(uvn.outputs["UV"], n.inputs["Vector"])


def fix_textures():
    for key, kind, params in cfg.get("texfix", []):
        for img in bpy.data.images:
            if key not in img.name:
                continue

            w, h = img.size
            a = np.empty(w * h * 4, np.float32)
            img.pixels.foreach_get(a)
            a = a.reshape(h, w, 4)[::-1].copy()

            if kind == "ring":
                cx, cy, r0, r1 = params
                yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
                dx = xx / w - cx
                dy = yy / h - cy
                r = np.sqrt(dx * dx + dy * dy)
                sel = (r >= r0) & (r <= r1)
                bins = np.clip(((r[sel] - r0) * w).astype(np.int64), 0, None)
                values = a[sel][:, :3]
                order = np.argsort(bins, kind="stable")
                filled = values.copy()
                edges = np.searchsorted(bins[order], np.arange(bins.max() + 2))

                for b in range(bins.max() + 1):
                    ids = order[edges[b] : edges[b + 1]]

                    if len(ids):
                        filled[ids] = np.percentile(values[ids], 35, axis=0)

                rgb = a[..., :3]
                rgb[sel] = filled
            else:
                x0, y0, x1, y1 = params
                px0, py0, px1, py1 = int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)
                ring = np.concatenate([a[max(py0 - 3, 0) : py0, px0:px1].reshape(-1, 4), a[py1 : py1 + 3, px0:px1].reshape(-1, 4), a[py0:py1, max(px0 - 3, 0) : px0].reshape(-1, 4), a[py0:py1, px1 : px1 + 3].reshape(-1, 4)])
                tone = np.median(ring[:, :3], 0)
                grain = np.random.default_rng(5).normal(0, 0.004, (py1 - py0, px1 - px0, 1)).astype(np.float32)
                a[py0:py1, px0:px1, :3] = np.clip(tone + grain, 0, 1)

            img.pixels.foreach_set(a[::-1].ravel())
            img.update()
            img.pack()
            print("TEXFIX", img.name, kind)


def islands(bm, uv):
    parent = list(range(len(bm.faces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    for e in bm.edges:
        loops = list(e.link_loops)

        for i in range(1, len(loops)):
            a, b = loops[0], loops[i]
            ua = {a.vert.index: a[uv].uv, a.link_loop_next.vert.index: a.link_loop_next[uv].uv}
            ub = {b.vert.index: b[uv].uv, b.link_loop_next.vert.index: b.link_loop_next[uv].uv}

            if all((ua[k] - ub[k]).length < 1e-5 for k in ua if k in ub):
                parent[find(a.face.index)] = find(b.face.index)

    groups = {}

    for f in bm.faces:
        groups.setdefault(find(f.index), []).append(f)

    return list(groups.values())


def atlas(ob, face_weight):
    me = ob.data
    look.weld(ob)
    me = ob.data
    uv = me.uv_layers.new(name="Atlas", do_init=False)
    me.uv_layers.active = uv
    weights = [face_weight(me, p) for p in me.polygons]
    keyed = me.attributes.new("weight", "FLOAT", "FACE")
    keyed.data.foreach_set("value", weights)
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.verts.index_update()
    bm.faces.index_update()
    layer = bm.loops.layers.uv["Atlas"]
    weight = bm.faces.layers.float["weight"]
    groups = islands(bm, layer)

    for group in groups:
        area = sum(f.calc_area() for f in group)
        k = sum(f[weight] * f.calc_area() for f in group) / max(area, 1e-9)
        loops = [l for f in group for l in f.loops]
        centre = sum((l[layer].uv for l in loops), Vector((0, 0))) / len(loops)

        for l in loops:
            l[layer].uv = centre + (l[layer].uv - centre) * k

    bm.to_mesh(me)
    bm.free()
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.0028, shape_method=os.environ.get("PACK", "CONCAVE"))
    bpy.ops.object.mode_set(mode="OBJECT")
    me = ob.data
    me.attributes.remove(me.attributes["weight"])
    used = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers["Atlas"].data.foreach_get("uv", used)
    tri = used.reshape(-1, 3, 2)
    cover = np.abs((tri[:, 1, 0] - tri[:, 0, 0]) * (tri[:, 2, 1] - tri[:, 0, 1]) - (tri[:, 2, 0] - tri[:, 0, 0]) * (tri[:, 1, 1] - tri[:, 0, 1])).sum() / 2
    print("ATLAS", ob.name, "islands", len(groups), "cover", round(float(cover), 3))

    for layer_ in me.uv_layers:
        layer_.active_render = layer_.name == "UVMap"


def output_of(m):
    outs = [n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"]

    for n in outs:
        if n.is_active_output:
            return n

    return outs[0]


def principled(m):
    found = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]

    return found[0] if found else None


def bake(ob, size, kind, samples, **kw):
    img = bpy.data.images.new(f"{ob.name}_bake", size, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"

    for m in ob.data.materials:
        nt = m.node_tree
        node = nt.nodes.get("bake_target") or nt.nodes.new("ShaderNodeTexImage")
        node.name = "bake_target"
        node.image = img
        node.interpolation = "Closest"
        nt.nodes.active = node

    scene.cycles.samples = samples
    activate(ob)
    bpy.ops.object.bake(type=kind, margin=8, margin_type="EXTEND", use_clear=True, **kw)
    px = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    print("BAKED", ob.name, kind, size, flush=True)

    return px.reshape(size, size, 4)[..., :3]


def emit_bake(ob, size, samples, build):
    saved = {}

    for i, m in enumerate(ob.data.materials):
        nt = m.node_tree
        o = output_of(m)
        saved[m.name] = o.inputs["Surface"].links[0].from_socket if o.inputs["Surface"].links else None
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "bake_emit"
        build(m, nt, em, i)
        nt.links.new(em.outputs[0], o.inputs["Surface"])

    result = bake(ob, size, "EMIT", samples)

    for m in ob.data.materials:
        nt = m.node_tree

        for n in list(nt.nodes):
            if n.name.startswith("bake_") and n.name != "bake_target":
                nt.nodes.remove(n)

        if saved[m.name] is not None:
            nt.links.new(saved[m.name], output_of(m).inputs["Surface"])

    return result


def link_input(nt, source, target):
    if source.links:
        nt.links.new(source.links[0].from_socket, target)
    else:
        v = source.default_value
        target.default_value = tuple(v) if hasattr(v, "__len__") else v


def base_pass(m, nt, em, i):
    b = principled(m)

    if b is None:
        em.inputs["Color"].default_value = (0.2, 0.2, 0.2, 1)
        return

    link_input(nt, b.inputs["Base Color"], em.inputs["Color"])


def glow_pass(m, nt, em, i):
    b = principled(m)

    if b is None:
        em.inputs["Color"].default_value = (0, 0, 0, 1)
        return

    link_input(nt, b.inputs["Emission Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = min(1.0, b.inputs["Emission Strength"].default_value)


def gloss_pass(m, nt, em, i):
    b = principled(m)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    comb.name = "bake_comb"

    if b is None:
        comb.inputs[0].default_value = 0.6
    else:
        link_input(nt, b.inputs["Roughness"], comb.inputs[0])
        link_input(nt, b.inputs["Metallic"], comb.inputs[1])

    nt.links.new(comb.outputs[0], em.inputs["Color"])


def id_pass(m, nt, em, i):
    em.inputs["Color"].default_value = ((i + 1) / 255.0, 0, 0, 1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def calm(a):
    around = np.stack([np.roll(a, (dy, dx), (0, 1)) for dy in (-2, -1, 0, 1, 2) for dx in (-2, -1, 0, 1, 2)])
    middle = np.median(around, 0).astype(np.float32)

    return 0.2 + 0.8 * np.maximum(a, middle) ** 0.9


def maps(ob, size, map_size, label, ao_reach):
    world = bpy.data.worlds.get("bakeworld") or bpy.data.worlds.new("bakeworld")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    world.light_settings.distance = ao_reach
    co = coords(ob)
    lo, hi = co.min(0), co.max(0)
    span = float((hi - lo).max()) * 1.02
    nrm = bake(ob, size, "NORMAL", 8, normal_space="OBJECT", normal_r="POS_X", normal_g="POS_Z", normal_b="NEG_Y")
    ao = calm(bake(ob, size, "AO", int(os.environ.get("AO_SAMPLES", "32")))[..., 0])
    base = emit_bake(ob, size, 8, base_pass)
    glow = emit_bake(ob, size, 4, glow_pass)
    gloss = emit_bake(ob, size, 4, gloss_pass)
    ids = emit_bake(ob, size, 1, id_pass)

    def pos_pass(m, nt, em, i):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        g.name = "bake_geo"
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.name = "bake_vm"
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value = (1 / span,) * 3
        vm.inputs[2].default_value = tuple(float(-lo[k] / span) for k in range(3))
        nt.links.new(g.outputs["Position"], vm.inputs[0])
        nt.links.new(vm.outputs[0], em.inputs["Color"])

    pos = emit_bake(ob, size, 1, pos_pass) * span + lo

    def face_pass(m, nt, em, i):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        g.name = "bake_geo"
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.name = "bake_vm"
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value = (0.5,) * 3
        vm.inputs[2].default_value = (0.5,) * 3
        nt.links.new(g.outputs["Normal"], vm.inputs[0])
        nt.links.new(vm.outputs[0], em.inputs["Color"])

    face = emit_bake(ob, size, 1, face_pass) * 2 - 1

    def edge_pass(m, nt, em, i):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        g.name = "bake_geo"
        bv = nt.nodes.new("ShaderNodeBevel")
        bv.name = "bake_bevel"
        bv.samples = 8
        bv.inputs["Radius"].default_value = 0.012
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.name = "bake_dot"
        dot.operation = "DOT_PRODUCT"
        nt.links.new(bv.outputs["Normal"], dot.inputs[0])
        nt.links.new(g.outputs["Normal"], dot.inputs[1])
        nt.links.new(dot.outputs["Value"], em.inputs["Color"])

    edge = emit_bake(ob, size, 12, edge_pass)[..., 0]

    for m in ob.data.materials:
        node = m.node_tree.nodes.get("bake_target")

        if node:
            m.node_tree.nodes.remove(node)

    mats = list(ob.data.materials)
    index = np.rint(ids[..., 0] * 255).astype(np.int32) - 1
    mask = index >= 0
    index = np.clip(index, 0, len(mats) - 1)
    cat = np.array([CATS.index(m["cat"]) for m in mats], np.int32)[index]
    color, rough, metal = paint(label, mats, index, cat, mask, base, glow, gloss, ao, edge, pos, face, lo, hi)
    k = size // map_size
    nrm = nrm.reshape(map_size, k, map_size, k, 3).mean((1, 3)) * 2 - 1
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-4) * 0.5 + 0.5
    rough = rough.reshape(map_size, k, map_size, k).mean((1, 3))
    metal = metal.reshape(map_size, k, map_size, k).mean((1, 3))
    occ = np.clip(ao.reshape(map_size, k, map_size, k).mean((1, 3)), 0, 1)
    save_png(nrm, os.path.join(out, f"{label}.nrm.png"))
    save_png(np.stack([rough, metal, occ], -1), os.path.join(out, f"{label}.mat.png"))
    img = bpy.data.images.new(f"{name}_{label}_tex", size, size, alpha=False)
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = look.srgb(color)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "JPEG"
    img.pack()

    if label == "body":
        lum = np.where(mask, color @ LUMA, 9)
        y, x = divmod(int(np.argmin(lum)), size)
        look.dark_uv[:] = [(x + 0.5) / size, (y + 0.5) / size]

    return img


def save_png(px, path):
    size = px.shape[0]
    img = bpy.data.images.new(os.path.basename(path), size, size, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    full = np.ones((size, size, 4), np.float32)
    full[..., :3] = np.clip(px[..., :3], 0, 1)
    img.pixels.foreach_set(full.ravel())
    img.update()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def paint(label, mats, index, cat, mask, base, glow, gloss, ao, edge, pos, face, lo, hi):
    col = base.astype(np.float32).copy()
    p = pos.astype(np.float32)
    occ = np.clip(ao, 0, 1)
    rough = np.clip(gloss[..., 0], 0, 1)
    metal = np.clip(gloss[..., 1], 0, 1)

    def of(*keys):
        return np.isin(cat, [CATS.index(k) for k in keys]) & mask

    for pattern, value in cfg.get("colors", []):
        ids = [i for i, m in enumerate(mats) if re.search(pattern, m["base"])]
        sel = np.isin(index, ids) & mask

        if not sel.any():
            continue

        lum = col[sel] @ LUMA
        ref = max(float(np.median(lum)), 1e-4)
        want = look.lin(value)
        col[sel] = want * np.clip(lum / ref, 0.45, 1.8)[:, None]

    fine = look.fbm(p, 26.0, 2, 23) - 0.5
    mid = look.fbm(p, 5.0, 3, 41) - 0.5
    broad = look.fbm(p, 1.1, 3, 11) - 0.5
    emitted = np.clip(glow, 0, 1)
    col = np.where(of("WHEEL", "SRC", "INSIDE", "UNDER")[..., None], np.maximum(col, emitted * 0.9), col)

    sel = of("PAINT")
    col = np.where(sel[..., None], col * (1 + 0.07 * broad + 0.025 * fine)[..., None], col)
    e = smooth(0.997, 0.955, edge) * smooth(0.55, 0.85, occ)
    col = np.where(sel[..., None], col * (1 + 0.22 * e)[..., None] + (0.012 * e)[..., None], col)
    height = float(hi[2] - lo[2])
    low = smooth(height * 0.3, height * 0.08, p[..., 2]) * np.clip(0.55 + 1.2 * mid, 0, 1)
    dust = look.lin((0.43, 0.39, 0.33))

    if label == "body":
        grime = (low * 0.22)[..., None]
        col = np.where(of("PAINT", "BLACK", "UNDER")[..., None], col + (dust - col) * grime, col)

    sel = of("BLACK")
    col = np.where(sel[..., None], np.maximum(col, 0.012) * (1 + 0.16 * mid + 0.1 * fine)[..., None], col)
    sel = of("CARBON")
    cell = np.floor(p[..., 0] / 0.016) + np.floor((p[..., 1] + p[..., 2]) / 0.016)
    twill = np.mod(cell, 2) - 0.5
    col = np.where(sel[..., None], look.lin((0.085, 0.087, 0.095))[None, None, :] * (1 + 0.3 * twill + 0.1 * broad)[..., None], col)
    sel = of("UNDER")
    col = np.where(sel[..., None], np.maximum(col, 0.008) * (1 + 0.2 * mid)[..., None] * 0.9, col)
    sel = of("INSIDE")
    col = np.where(sel[..., None], np.maximum(col, 0.008) * (1 + 0.1 * mid)[..., None], col)
    sel = of("CHROME")
    col = np.where(sel[..., None], np.clip(col * 1.15 + 0.12, 0, 0.82) * (1 + 0.08 * mid)[..., None], col)
    sel = of("HEAD")
    clear = col + ((col @ LUMA)[..., None] - col) * np.where(col @ LUMA < 0.06, 0.85, 0.15)[..., None]
    col = np.where(sel[..., None], np.maximum(np.clip(clear * 2.2 + 0.05, 0, 0.9), emitted * 0.92), col)
    sel = of("LENS")
    col = np.where(sel[..., None], np.maximum(np.clip(col * 1.5 + 0.008, 0, 0.9), emitted * 0.8), col)
    sel = of("TAIL")
    lamp = np.maximum(np.clip(col * 1.8, 0, 0.8), emitted * 0.85)
    red = (lamp[..., 0] > lamp[..., 2] * 1.4) & (lamp[..., 0] > 0.03)
    lamp[..., 0] = np.where(red, np.clip(lamp[..., 0] * 1.35 + 0.03, 0, 0.85), lamp[..., 0])
    col = np.where(sel[..., None], lamp, col)
    sel = of("WINDOW", "GLASS")
    up = smooth(-0.2, 0.9, face[..., 2])
    glass = look.lin((0.2, 0.25, 0.31))[None, None, :] * (0.65 + 0.7 * up)[..., None]
    col = np.where(sel[..., None], glass * (0.75 + 0.25 * occ)[..., None], col)

    sel = of("WHEEL")
    lum = col @ LUMA
    outer = np.sqrt(p[..., 1] ** 2 + p[..., 2] ** 2) > float(hi[2] - lo[2]) / 2 * cfg.get("tyre_radius", 0.7)
    tyre = sel & outer & (lum < 0.09)

    tcol = np.clip(col * 0.9 + 0.012, 0.011, 0.06) * (1 + 0.22 * mid + 0.12 * fine)[..., None]
    tcol = tcol + (dust * 0.35 - tcol) * (smooth(0.0, 0.4, mid) * 0.16)[..., None]
    col = np.where(tyre[..., None], tcol, col)
    rim = sel & ~tyre
    col = np.where(rim[..., None], col * (1 + 0.07 * mid)[..., None] + 0.004, col)

    sel = of("RUBBER")

    if sel.any():
        rr = float(hi[2] - lo[2]) / 2
        r = np.sqrt(p[..., 1] ** 2 + p[..., 2] ** 2) / max(rr, 1e-3)
        ang = np.arctan2(p[..., 2], p[..., 1])
        side = np.abs(face[..., 0]) > 0.55
        ring = (np.abs(r - 0.74) < 0.01) | (np.abs(r - 0.93) < 0.008)
        block = (r > 0.8) & (r < 0.87) & ((ang * 40 / (2 * np.pi)) % 1 < 0.5)
        wall = 0.016 + ring * 0.014 + block * 0.007
        zig = ((ang * rr + np.abs(p[..., 0]) * 0.7) / 0.055) % 1
        groove = (zig < 0.22) | (np.abs(np.abs(p[..., 0]) - float(hi[0] - lo[0]) * 0.2) < 0.008)
        tread = np.where(groove, 0.008, 0.026)
        t = np.where(side, wall, tread) * (1 + 0.2 * mid + 0.1 * fine)
        col = np.where(sel[..., None], np.stack([t, t, t * 1.05], -1), col)

    sel = of("PLATE")

    for front in (True, False):
        part = sel & ((p[..., 1] < 0) == front)

        if not part.any():
            continue

        x, z = p[..., 0][part], p[..., 2][part]
        x0, x1, z0, z1 = np.percentile(x, 0.3), np.percentile(x, 99.7), np.percentile(z, 0.3), np.percentile(z, 99.7)
        inset = np.minimum(np.minimum(p[..., 0] - x0, x1 - p[..., 0]), np.minimum(p[..., 2] - z0, z1 - p[..., 2]))
        plate = look.lin((0.80, 0.80, 0.76))[None, None, :] * (1 + 0.05 * mid + 0.03 * fine)[..., None]
        frame = look.lin((0.13, 0.13, 0.14))
        plate = np.where((inset < 0.014)[..., None], frame, plate)
        u = (p[..., 0] - x0) / max(x1 - x0, 1e-3)
        w = (p[..., 2] - z0) / max(z1 - z0, 1e-3)
        band = (u < 0.14) & (inset >= 0.014)
        plate = np.where(band[..., None], look.lin((0.12, 0.22, 0.45)), plate)
        dots = (np.abs(w - 0.82) < 0.05) & ((np.abs(u - 0.28) < 0.014) | (np.abs(u - 0.86) < 0.014))
        plate = np.where(dots[..., None], frame * 1.6, plate)
        col = np.where(part[..., None], plate, col)

    keep = np.array([AO_KEEP[c] for c in CATS], np.float32)[cat]
    shade = smooth(0.0, 0.85, occ)
    col = col * (1 - keep + keep * shade)[..., None]

    if label.startswith("wheel"):
        inner = smooth(-0.02, float(hi[0] - lo[0]) * 0.35, p[..., 0])
        col = col * (1 - 0.35 * inner * (cat != CATS.index("RUBBER")))[..., None]

    fixed = {
        "PAINT": (cfg.get("paint_rough", 0.1), cfg.get("paint_metal", 0.12)),
        "WINDOW": (0.012, 0.0),
        "GLASS": (0.012, 0.0),
        "HEAD": (0.07, 0.2),
        "LENS": (0.08, 0.12),
        "TAIL": (0.08, 0.1),
        "CHROME": (0.12, 0.95),
        "CARBON": (0.26, 0.08),
        "PLATE": (0.35, 0.0),
        "RUBBER": (0.85, 0.0),
    }

    for key, (r_value, m_value) in fixed.items():
        sel = of(key)
        rough = np.where(sel, r_value, rough)
        metal = np.where(sel, m_value, metal)

    rough = np.where(of("PAINT"), np.clip(rough + low * 0.25, 0.06, 1), rough)
    rough = np.where(of("BLACK"), np.clip(rough, 0.3, 1), rough)
    metal = np.where(of("BLACK"), np.minimum(metal, 0.25), metal)
    rough = np.where(of("INSIDE"), np.clip(rough, 0.55, 1), rough)
    metal = np.where(of("INSIDE"), np.minimum(metal, 0.1), metal)
    rough = np.where(of("UNDER"), np.clip(rough, 0.6, 1), rough)
    metal = np.where(of("UNDER"), np.minimum(metal, 0.25), metal)
    rough = np.where(of("SRC"), np.clip(rough, 0.18, 1), rough)
    rim = of("WHEEL") & ~tyre
    rough = np.where(rim, np.clip(rough, 0.14, 0.55), rough)
    metal = np.where(rim, np.clip(np.maximum(metal, cfg.get("rim_metal", 0.0)), 0, 0.9), metal)
    rough = np.where(tyre, 0.84, rough)
    metal = np.where(tyre, 0.0, metal)

    return np.clip(col, 0, 1), np.clip(rough, 0, 1), np.clip(metal, 0, 1)


def split_faces(ob, pick, label):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    chosen = {f.index for f in bm.faces if pick(f.index)}
    other = bm.copy()
    other.faces.ensure_lookup_table()
    bmesh.ops.delete(other, geom=[f for f in other.faces if f.index not in chosen], context="FACES")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in chosen], context="FACES")
    me = ob.data.copy()
    other.to_mesh(me)
    other.free()
    bm.to_mesh(ob.data)
    bm.free()
    part = bpy.data.objects.new(label, me)
    scene.collection.objects.link(part)

    return part


parts = load_source()

for o in parts:
    if cfg.get("drop_mats"):
        drop_materials(o, cfg["drop_mats"])

    if re.search(cfg.get("plates", "Numberplate|NP_"), o.name):
        largest_part(o)

parts = [o for o in parts if len(o.data.polygons)]

for o in parts:
    if not o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")

    o.data.uv_layers[0].name = "UVMap"

    while len(o.data.uv_layers) > 1:
        o.data.uv_layers.remove(o.data.uv_layers[1])

    tag(o)
    turn = Matrix.Rotation(math.radians(cfg.get("yaw", 0)), 4, "Z")
    o.data.transform(turn)


def extent(objects):
    lo = np.min([coords(o).min(0) for o in objects], 0)
    hi = np.max([coords(o).max(0) for o in objects], 0)

    return lo, hi


lo, hi = extent(parts)
k = cfg["length"] / float(hi[1] - lo[1])

for o in parts:
    o.data.transform(Matrix.Diagonal((k, k, k, 1)))

wheel_objects = [o for o in parts if re.search(cfg["wheels"], o.name)]
body_objects = [o for o in parts if o not in wheel_objects]
corners = {}

for o in wheel_objects:
    olo, ohi = extent([o])
    c = (olo + ohi) / 2
    corners.setdefault((bool(c[0] > 0), bool(c[1] > 0)), []).append(o)

wlo, whi = extent(wheel_objects)
blo, bhi = extent(parts)
hubs = {}

for q, objs in corners.items():
    olo, ohi = extent(objs)
    hubs[q] = ((olo + ohi) / 2, float(max(ohi[2] - olo[2], ohi[1] - olo[1]) / 2), float(ohi[0] - olo[0]))

if len(hubs) != 4:
    raise SystemExit(f"expected 4 wheels, got {sorted(hubs)}")

shift = Vector((-float(sum(h[0][0] for h in hubs.values()) / 4), -float((blo[1] + bhi[1]) / 2), -float(wlo[2])))

for o in parts:
    o.data.transform(Matrix.Translation(shift))

hubs = {q: (h[0] + np.array(shift, np.float32), h[1], h[2]) for q, h in hubs.items()}

for axle in (False, True):
    left, right = hubs[(False, axle)], hubs[(True, axle)]
    x = (abs(float(left[0][0])) + abs(float(right[0][0]))) / 2
    z = (float(left[0][2]) + float(right[0][2])) / 2
    left[0][0], right[0][0] = -x, x
    left[0][2] = right[0][2] = z

for q, h in hubs.items():
    print("HUB", q, np.round(h[0], 3), round(h[1], 3), round(h[2], 3))

front, rear = hubs[(False, False)], hubs[(False, True)]
differs = abs(rear[1] - front[1]) / front[1] > 0.03 or abs(rear[2] - front[2]) / front[2] > 0.1
wheel_parts = {"wheel": (False, False)}

if differs:
    wheel_parts["wheelR"] = (False, True)

wheels = {}

for label, q in wheel_parts.items():
    ob = join(corners[q], label)
    ob.data.transform(Matrix.Translation(-Vector([float(v) for v in hubs[q][0]])))
    wheels[label] = ob

for q, objs in corners.items():
    if q not in wheel_parts.values():
        for o in objs:
            bpy.data.objects.remove(o)

body = join(body_objects, "body")
fix_textures()
face_out(body)

if cfg.get("budget"):
    reduce_body(body, cfg["budget"] - 2 * sum(tri_count(w) for w in wheels.values()) * (2 if len(wheels) == 1 else 1))

for ob in [body, *wheels.values()]:
    setup_materials(ob)


def body_weight(me, p):
    m = me.materials[p.material_index]
    w = m["weight"]

    if p.normal.z < -0.7 and p.center.z < 0.65 and m["cat"] in ("PAINT", "BLACK", "UNDER", "SRC", "INSIDE"):
        w = min(w, 0.3)

    return w


def wheel_weight(me, p):
    if p.normal.x > 0.5 and p.center.x > 0.0:
        return 0.35

    if abs(p.normal.x) < 0.45 and math.hypot(p.center.y, p.center.z) > front[1] * 0.86:
        return 0.6

    if p.normal.x < -0.4:
        return 1.5

    return 0.9


atlas(body, body_weight)

for ob in wheels.values():
    atlas(ob, wheel_weight)

spots = []

for q, h in hubs.items():
    label = "wheelR" if q[1] and "wheelR" in wheels else "wheel"
    c = bpy.data.objects.new(f"occ_{int(q[0])}{int(q[1])}", wheels[label].data)
    scene.collection.objects.link(c)
    flip = Matrix.Rotation(math.pi, 4, "Z") if q[0] else Matrix.Identity(4)
    c.matrix_world = Matrix.Translation(Vector([float(v) for v in h[0]])) @ flip
    spots.append(c)

for ob in wheels.values():
    ob.hide_render = True

images = {"body": maps(body, res, res // 2, "body", 0.55)}

for c in spots:
    bpy.data.objects.remove(c)

body.hide_render = True

for label, ob in wheels.items():
    for other in wheels.values():
        other.hide_render = other is not ob

    images[label] = maps(ob, wheel_res, wheel_res // 2, label, 0.2)

hero = {
    "front": [float(front[0][0]), float(front[0][2]), float(-front[0][1])],
    "rear": [float(rear[0][0]), float(rear[0][2]), float(-rear[0][1])],
    "wheel": front[1],
    "rear_wheel": rear[1],
}
lo, hi = extent([body])
info = {"name": name, "hero": hero, "box": {"min": [float(v) for v in lo], "max": [float(v) for v in hi]}}
total = tri_count(body) + sum(tri_count(wheels["wheelR" if q[1] and "wheelR" in wheels else "wheel"]) for q in hubs)
info["tris"] = total
glassy = [bool(body.data.materials[p.material_index]["cat"] == "GLASS") for p in body.data.polygons]

for label, ob in [("body", body), *wheels.items()]:
    look.finish(ob, images[label], label)

for stale in ("glass.glb", "wheelR.glb", "wheelR.nrm.png", "wheelR.mat.png"):
    if (stale == "glass.glb" or "wheelR" not in wheels) and os.path.exists(os.path.join(out, stale)):
        os.remove(os.path.join(out, stale))

if any(glassy):
    pane = split_faces(body, lambda i: glassy[i], "glass")
    look.export(pane, os.path.join(out, "glass.glb"), images=False)
    info["glass_tris"] = tri_count(pane)
    pane.hide_render = True

for lod, ratio in (("lod1", 0.35), ("lod2", 0.12)):
    low = look.decimate_copy(body, ratio, f"body.{lod}")
    look.export(low, os.path.join(out, f"body.{lod}.glb"), images=False)
    info[f"{lod}_tris"] = tri_count(low)

for label, ob in [("body", body), *wheels.items()]:
    look.export(ob, os.path.join(out, f"{label}.glb"), images=True)
    info[f"{label}_tris"] = tri_count(ob)

with open(os.path.join(out, "info.json"), "w") as f:
    json.dump(info, f, indent=1)

if os.environ.get("BLEND"):
    bpy.ops.wm.save_as_mainfile(filepath=os.environ["BLEND"])

print("STATS", name, json.dumps(info))
