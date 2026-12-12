import json
import math
import os
import re
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

import detailspec as D
import look
import msimp

args = sys.argv[sys.argv.index("--") + 1 :]
work = args[0]
res = int(os.environ.get("RES", "2048"))
wheel_res = int(os.environ.get("WHEEL_RES", "1024"))
total_budget = int(os.environ.get("BUDGET", "29992"))
os.makedirs(work, exist_ok=True)

cfg = dict(D.CARS["arrow"])
cfg["rules"] = [
    ("", "^Material.1028$", "PLATE", 1.2),
    ("", "^Material.631$", "HEAD", 3.0),
    ("headlights", "", "BLACK", 1.6),
    ("", "^Material.1015$", "TAIL", 3.0),
    ("Diffuser", "^Material.(937|1016|1028)$", "TAIL", 2.0),
    ("", "Carpaint", "PAINT", 1.7),
    ("", "Glass.Smoked", "WINDOW", 1.3),
    ("", "Glass.Mirror", "CHROME", 1.0),
    ("^tire", "", "RUBBER", 1.0),
    ("^brake_disc", "^Material.1208$", "DISC", 1.0),
    ("^(rim|brake_disc)", "", "WHEEL", 1.0),
    ("interior|seats|Steering", "", "INSIDE", 0.35),
    ("underside", "", "UNDER", 0.2),
    ("^brake_", "", "CALIPER", 0.9),
    ("", "^Material.1207$", "CALIPER", 0.9),
    ("", "^silver$", "CHROME", 0.7),
    ("^w1_top", "Acrylic", "CARBON", 1.2),
    ("^wing", "Acrylic", "CARBON", 1.1),
    ("", "Acrylic|^black", "BLACK", 0.8),
    ("", "^Material.1244$|^Material.770$", "CHROME", 0.9),
]
HIDDEN = r"^(interior|seats|Steering)"
CATS = ["SRC", "PAINT", "BLACK", "WINDOW", "GLASS", "HEAD", "LENS", "TAIL", "CHROME", "WHEEL", "RUBBER", "PLATE", "INSIDE", "UNDER", "CARBON", "DISC", "CALIPER"]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.render.threads_mode = "FIXED"
scene.render.threads = int(os.environ.get("THREADS", "8"))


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


def extent(objects):
    lo = np.min([coords(o).min(0) for o in objects], 0)
    hi = np.max([coords(o).max(0) for o in objects], 0)

    return lo, hi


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


def copy_object(ob, label):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = label
    scene.collection.objects.link(c)

    return c


def high_copy(ob, label, crease_deg):
    h = copy_object(ob, label)
    me = h.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bm.to_mesh(me)
    bm.free()
    crease = me.attributes.get("crease_edge") or me.attributes.new("crease_edge", "FLOAT", "EDGE")
    vals = np.zeros(len(me.edges), np.float32)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()

    for e in bm.edges:
        if len(e.link_faces) != 2:
            vals[e.index] = 1.0
            continue

        a, b = e.link_faces

        if a.material_index != b.material_index or a.normal.angle(b.normal, 0) > math.radians(crease_deg):
            vals[e.index] = 1.0

    bm.free()
    crease.data.foreach_set("value", vals)

    for p in me.polygons:
        p.use_smooth = True

    activate(h)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.tris_convert_to_quads(face_threshold=math.radians(40), shape_threshold=math.radians(40), seam=False, sharp=True, materials=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    mod = h.modifiers.new("sub", "SUBSURF")
    mod.levels = 2
    mod.render_levels = 2
    mod.boundary_smooth = "PRESERVE_CORNERS"
    mod.use_creases = True
    mod.uv_smooth = "NONE"
    activate(h)
    bpy.ops.object.modifier_apply(modifier="sub")
    print("HIGH", label, len(h.data.polygons), flush=True)

    return h


def gap_points(ob):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    paint = {i for i, m in enumerate(me.materials) if m["cat"] == "PAINT"}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in paint], context="FACES")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    pts, dirs = [], []

    for e in bm.edges:
        if not e.is_boundary:
            continue

        a, b = e.verts[0].co, e.verts[1].co
        f = e.link_faces[0]
        inward = (f.calc_center_median() - (a + b) / 2)
        n = max(1, int((a - b).length / 0.002))

        for k in range(n + 1):
            pts.append(tuple(a + (b - a) * (k / n)))
            dirs.append(tuple(f.normal))

    bm.free()
    print("GAPS", len(pts), flush=True)

    return np.array(pts, np.float32), np.array(dirs, np.float32)


def face_out(ob):
    from collections import Counter
    from mathutils.bvhtree import BVHTree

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
    print("FACEOUT", ob.name, len(flip), flush=True)


def reduce_body(body, budget):
    have = tri_count(body)

    if have <= budget:
        print("NOREDUCE", have, budget)
        return

    mats = list(body.data.materials)
    soft = {i for i, m in enumerate(mats) if m["cat"] in ("INSIDE", "UNDER", "CALIPER")}
    keep = {i for i, m in enumerate(mats) if m["cat"] in ("HEAD", "TAIL", "LENS", "PAINT", "WINDOW")}
    sizes = [0, 0, 0]

    for p in body.data.polygons:
        k = 0 if p.material_index in soft else (2 if p.material_index in keep else 1)
        sizes[k] += 1

    over = have - budget
    cut_soft = min(int(sizes[0] * 0.45), over)
    cut_other = max(0, over - cut_soft)
    groups = [
        {"name": "soft", "mats": soft, "tris": sizes[0] - cut_soft, "error": 0.02, "options": msimp.PERMISSIVE, "protect": False},
        {"name": "other", "mats": set(range(len(mats))) - soft - keep, "tris": sizes[1] - cut_other, "error": 0.004, "options": msimp.PERMISSIVE, "protect": True},
        {"name": "keep", "mats": keep, "tris": sizes[2], "error": 0.001, "options": 0, "protect": True},
    ]

    for attempt in range(6):
        source = body.data.copy()
        msimp.reduce(body, groups)
        got = tri_count(body)
        print("REDUCED", have, "->", got, "budget", budget, flush=True)

        if got <= budget:
            bpy.data.meshes.remove(source)
            return

        old = body.data
        body.data = source
        bpy.data.meshes.remove(old)

        for g in groups[:2]:
            g["error"] *= 1.6

        groups[2]["tris"] = int(groups[2]["tris"] * 0.97)

    msimp.reduce(body, groups)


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


def atlas(ob, face_weight, margin):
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
    bpy.ops.uv.smart_project(angle_limit=math.radians(float(os.environ.get("ANGLE", "70"))), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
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
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=margin, shape_method=os.environ.get("PACK", "CONCAVE"))
    bpy.ops.object.mode_set(mode="OBJECT")
    me = ob.data
    me.attributes.remove(me.attributes["weight"])
    used = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers["Atlas"].data.foreach_get("uv", used)
    tri = used.reshape(-1, 3, 2)
    cover = np.abs((tri[:, 1, 0] - tri[:, 0, 0]) * (tri[:, 2, 1] - tri[:, 0, 1]) - (tri[:, 2, 0] - tri[:, 0, 0]) * (tri[:, 1, 1] - tri[:, 0, 1])).sum() / 2
    print("ATLAS", ob.name, "islands", len(groups), "cover", round(float(cover), 3), flush=True)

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


def bake(ob, size, kind, samples, selected=None, **kw):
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

    if selected:
        for s in selected:
            s.select_set(True)

        kw = dict(kw, use_selected_to_active=True)

    bpy.ops.object.bake(type=kind, margin=8, margin_type="EXTEND", use_clear=True, **kw)
    px = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)

    for m in ob.data.materials:
        node = m.node_tree.nodes.get("bake_target")

        if node:
            m.node_tree.nodes.remove(node)

    print("BAKED", ob.name, kind, size, flush=True)

    return px.reshape(size, size, 4)[..., :3]


def all_materials(objects):
    seen = []

    for o in objects:
        for m in o.data.materials:
            if m not in seen:
                seen.append(m)

    return seen


def emit_bake(ob, size, samples, build, selected=None, **kw):
    saved = {}
    mats = all_materials([ob] + list(selected or []))

    for i, m in enumerate(mats):
        nt = m.node_tree
        o = output_of(m)
        saved[m.name] = o.inputs["Surface"].links[0].from_socket if o.inputs["Surface"].links else None
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "bake_emit"
        build(m, nt, em, list(ob.data.materials).index(m) if m in list(ob.data.materials) else 250)
        nt.links.new(em.outputs[0], o.inputs["Surface"])

    result = bake(ob, size, "EMIT", samples, selected, **kw)

    for m in mats:
        nt = m.node_tree

        for n in list(nt.nodes):
            if n.name.startswith("bake_"):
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


def geo_pass(output, scale, offset):
    def build(m, nt, em, i):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        g.name = "bake_geo"
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.name = "bake_vm"
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value = scale
        vm.inputs[2].default_value = offset
        nt.links.new(g.outputs[output], vm.inputs[0])
        nt.links.new(vm.outputs[0], em.inputs["Color"])

    return build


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


def maps(ob, size, label, ao_reach, high, cabin):
    world = bpy.data.worlds.get("bakeworld") or bpy.data.worlds.new("bakeworld")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    world.light_settings.distance = ao_reach
    co = coords(ob)
    lo, hi = co.min(0), co.max(0)
    span = float((hi - lo).max()) * 1.02
    nmap = dict(normal_space="OBJECT", normal_r="POS_X", normal_g="POS_Z", normal_b="NEG_Y")
    out = {}
    out["nrm"] = bake(ob, size, "NORMAL", 4, **nmap)
    high.hide_render = False
    out["nrm_high"] = bake(ob, size, "NORMAL", 4, selected=[high], cage_extrusion=0.006, max_ray_distance=0.03, **nmap)
    high.hide_render = True
    out["ao"] = bake(ob, size, "AO", int(os.environ.get("AO_SAMPLES", "48")))[..., 0]
    out["base"] = emit_bake(ob, size, 8, base_pass)
    out["glow"] = emit_bake(ob, size, 4, glow_pass)
    out["gloss"] = emit_bake(ob, size, 4, gloss_pass)
    out["ids"] = emit_bake(ob, size, 1, id_pass)[..., 0]
    out["pos"] = emit_bake(ob, size, 1, geo_pass("Position", (1 / span,) * 3, tuple(float(-lo[k] / span) for k in range(3)))) * span + lo
    out["face"] = emit_bake(ob, size, 1, geo_pass("Normal", (0.5,) * 3, (0.5,) * 3)) * 2 - 1
    out["edge"] = emit_bake(ob, size, 12, edge_pass)[..., 0]

    if cabin:
        for c in cabin:
            c.hide_render = False

        out["inside"] = bake(ob, size, "DIFFUSE", 4, selected=cabin, pass_filter={"COLOR"}, cage_extrusion=0.03, max_ray_distance=1.7)
        out["inside_pos"] = emit_bake(ob, size, 1, geo_pass("Position", (1 / span,) * 3, tuple(float(-lo[k] / span) for k in range(3))), selected=cabin, cage_extrusion=0.03, max_ray_distance=1.7) * span + lo
        out["inside_ao"] = bake(ob, size, "AO", 16, selected=cabin, cage_extrusion=0.03, max_ray_distance=1.7)[..., 0]

        for c in cabin:
            c.hide_render = True

    mats = list(ob.data.materials)
    meta = {"cats": [m["cat"] for m in mats], "bases": [m["base"] for m in mats], "lo": [float(v) for v in lo], "hi": [float(v) for v in hi]}
    np.savez_compressed(os.path.join(work, f"{label}.npz"), **{k: v.astype(np.float16) if k not in ("pos", "inside_pos") else v.astype(np.float32) for k, v in out.items()})
    json.dump(meta, open(os.path.join(work, f"{label}.json"), "w"))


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
        if re.search(cfg["drop"], o.name):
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
                r = np.sqrt((xx / w - cx) ** 2 + (yy / h - cy) ** 2)
                sel = (r >= r0) & (r <= r1)
                a[sel, :3] = np.median(a[sel, :3], 0)
            else:
                x0, y0, x1, y1 = params
                px0, py0, px1, py1 = int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)
                ring = np.concatenate([a[max(py0 - 3, 0) : py0, px0:px1].reshape(-1, 4), a[py1 : py1 + 3, px0:px1].reshape(-1, 4)])
                a[py0:py1, px0:px1, :3] = np.median(ring[:, :3], 0)

            img.pixels.foreach_set(a[::-1].ravel())
            img.update()
            img.pack()
            print("TEXFIX", img.name, kind)


parts = load_source()

for o in parts:
    drop_materials(o, cfg["drop_mats"])

parts = [o for o in parts if len(o.data.polygons)]

for o in parts:
    if not o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")

    o.data.uv_layers[0].name = "UVMap"

    while len(o.data.uv_layers) > 1:
        o.data.uv_layers.remove(o.data.uv_layers[1])

    tag(o)
    o.data.transform(Matrix.Rotation(math.radians(cfg.get("yaw", 0)), 4, "Z"))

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

front, rear = hubs[(False, False)], hubs[(False, True)]

for q, h in hubs.items():
    print("HUB", q, np.round(h[0], 3), round(h[1], 3), round(h[2], 3))

wheel = join(corners[(False, False)], "wheel")
wheel.data.transform(Matrix.Translation(-Vector([float(v) for v in front[0]])))

for q, objs in corners.items():
    if q != (False, False):
        for o in objs:
            bpy.data.objects.remove(o)

doors = {}

for o in body_objects:
    m = re.match(r"^(L|R)_Door_Carpaint", o.name)

    if m:
        dlo, dhi = extent([o])
        doors[m.group(1)] = [[float(v) for v in dlo], [float(v) for v in dhi]]

hidden = [o for o in body_objects if re.search(HIDDEN, o.name)]
body_objects = [o for o in body_objects if o not in hidden]
inside = join(hidden, "inside")
body = join(body_objects, "body")
fix_textures()
face_out(body)
gp, gd = gap_points(body)
np.savez_compressed(os.path.join(work, "gaps.npz"), pts=gp, dirs=gd)
wheel_tris = tri_count(wheel)
budget = total_budget - 4 * wheel_tris
print("BUDGET body", budget, "have", tri_count(body), "wheel", wheel_tris, flush=True)

for ob in [body, wheel, inside]:
    setup_materials(ob)

body_high = high_copy(body, "body_high", 38)
wheel_high = high_copy(wheel, "wheel_high", 38)
body_high.hide_render = True
wheel_high.hide_render = True
reduce_body(body, budget)


def body_weight(me, p):
    m = me.materials[p.material_index]
    w = m["weight"]

    if p.normal.z < -0.7 and p.center.z < 0.65 and m["cat"] in ("PAINT", "BLACK", "UNDER", "SRC", "CARBON"):
        w = min(w, 0.25)

    return w


def wheel_weight(me, p):
    m = me.materials[p.material_index]

    if p.normal.x > 0.5 and p.center.x > 0.0:
        return 0.3

    if m["cat"] == "RUBBER":
        return 0.7 if abs(p.normal.x) < 0.5 else 0.9

    if m["cat"] == "DISC":
        return 0.8

    if p.normal.x < -0.4:
        return 1.6

    return 0.9


atlas(body, body_weight, 0.0022)
atlas(wheel, wheel_weight, 0.003)

cabin_body = copy_object(body, "cabin_body")
bm = bmesh.new()
bm.from_mesh(cabin_body.data)
wins = {i for i, m in enumerate(cabin_body.data.materials) if m["cat"] in ("WINDOW", "GLASS")}
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in wins], context="FACES")
bm.to_mesh(cabin_body.data)
bm.free()
cabin_body.hide_render = True
inside.hide_render = True
spots = []

for q, h in hubs.items():
    c = bpy.data.objects.new(f"occ_{int(q[0])}{int(q[1])}", wheel.data)
    scene.collection.objects.link(c)
    flip = Matrix.Rotation(math.pi, 4, "Z") if q[0] else Matrix.Identity(4)
    c.matrix_world = Matrix.Translation(Vector([float(v) for v in h[0]])) @ flip
    spots.append(c)

wheel.hide_render = True
inside.hide_render = False
maps(body, res, "body", 0.55, body_high, [cabin_body, inside])
inside.hide_render = True

for c in spots:
    bpy.data.objects.remove(c)

body.hide_render = True
wheel.hide_render = False
maps(wheel, wheel_res, "wheel", 0.2, wheel_high, None)

for o in [body_high, wheel_high, cabin_body, inside]:
    bpy.data.objects.remove(o)

hero = {"front": [float(front[0][0]), float(front[0][2]), float(-front[0][1])], "rear": [float(rear[0][0]), float(rear[0][2]), float(-rear[0][1])], "wheel": front[1], "rear_wheel": rear[1]}
info = {"hero": hero, "doors": doors, "body_tris": tri_count(body), "wheel_tris": tri_count(wheel), "total": tri_count(body) + 4 * tri_count(wheel)}
json.dump(info, open(os.path.join(work, "info.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "bake.blend"))
print("STATS", json.dumps(info))
