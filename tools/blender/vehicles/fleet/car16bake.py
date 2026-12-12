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
total_budget = int(os.environ.get("BUDGET", "29990"))
os.makedirs(work, exist_ok=True)

cfg = dict(D.CARS["car16"])
HIDDEN = cfg["hidden"]
CATS = ["SRC", "PAINT", "ACCENT", "WCARBON", "BLACK", "GLOSSBLACK", "WINDOW", "GLASS", "LAMP", "MESH", "PIPE", "CHROME", "WHEEL", "NUT", "RUBBER", "INSIDE", "UNDER", "CARBON", "DISC", "CALIPER", "LENS"]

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


def prep_low(ob, sharp_deg=40):
    me = ob.data
    before = len(me.vertices)
    activate(ob)

    if me.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()

    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])

    for f in bm.faces:
        f.smooth = True

    limit = math.radians(sharp_deg)

    for e in bm.edges:
        faces = e.link_faces

        if len(faces) != 2:
            e.smooth = True
            continue

        a, b = faces
        e.smooth = not (a.material_index != b.material_index or a.normal.angle(b.normal, 0) > limit)

    bm.to_mesh(me)
    bm.free()
    me.update()
    print("PREP", ob.name, before, "->", len(me.vertices), "tris", tri_count(ob), flush=True)


def high_copy(ob, label, crease_deg, levels=2):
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
    mod.levels = levels
    mod.render_levels = levels
    mod.boundary_smooth = "PRESERVE_CORNERS"
    mod.use_creases = True
    mod.uv_smooth = "NONE"
    activate(h)
    bpy.ops.object.modifier_apply(modifier="sub")
    print("HIGH", label, len(h.data.polygons), flush=True)

    return h


def gap_points(ob):
    from mathutils.kdtree import KDTree

    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    paint = {i for i, m in enumerate(me.materials) if m["cat"] in ("PAINT", "ACCENT", "CARBON")}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in paint], context="FACES")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    bm.faces.ensure_lookup_table()
    island = {}

    for f in bm.faces:
        if f in island:
            continue

        island[f] = len(island)
        stack = [f]
        mark = island[f]

        while stack:
            g = stack.pop()

            for e in g.edges:
                for h in e.link_faces:
                    if h not in island:
                        island[h] = mark
                        stack.append(h)

    pts, dirs, owner = [], [], []

    for e in bm.edges:
        if not e.is_boundary:
            continue

        a, b = e.verts[0].co, e.verts[1].co
        f = e.link_faces[0]
        n = max(1, int((a - b).length / 0.002))

        for k in range(n + 1):
            pts.append(tuple(a + (b - a) * (k / n)))
            dirs.append(tuple(f.normal))
            owner.append(island[f])

    bm.free()
    tree = KDTree(len(pts))

    for i, q in enumerate(pts):
        tree.insert(q, i)

    tree.balance()
    reach = float(os.environ.get("GAP_REACH", "0.007"))
    keep = []

    for i, q in enumerate(pts):
        n = Vector(dirs[i])

        for co, j, dist in tree.find_range(q, reach):
            if owner[j] != owner[i] and n.dot(Vector(dirs[j])) > 0.4:
                keep.append(i)
                break

    print("GAPS", len(pts), "kept", len(keep), flush=True)
    pts = np.array(pts, np.float32)[keep] if keep else np.zeros((1, 3), np.float32) + 1e3
    dirs = np.array(dirs, np.float32)[keep] if keep else np.zeros((1, 3), np.float32)

    return pts, dirs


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
    soft = {i for i, m in enumerate(mats) if m["cat"] in ("INSIDE", "UNDER")}
    keep = {i for i, m in enumerate(mats) if m["cat"] in ("LAMP", "PAINT", "WINDOW")}
    other = set(range(len(mats))) - soft - keep
    sizes = {}

    for name, group in (("soft", soft), ("other", other), ("keep", keep)):
        sizes[name] = sum(1 for p in body.data.polygons if p.material_index in group)

    pull = {"soft": 0.35, "other": 1.0, "keep": float(os.environ.get("KEEP_PULL", "1.5"))}
    total = sum(sizes[k] * pull[k] for k in sizes)
    groups = []

    for name, group, error, options in (("soft", soft, 0.01, msimp.PERMISSIVE), ("other", other, 0.002, msimp.PERMISSIVE), ("keep", keep, 0.001, 0)):
        want = min(sizes[name], int(budget * sizes[name] * pull[name] / total))
        groups.append({"name": name, "mats": group, "tris": want, "error": error, "options": options, "protect": name != "soft"})

    for attempt in range(10):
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

        for g in groups:
            g["error"] *= 1.6

    msimp.reduce(body, groups)


GLTFPACK = os.path.expanduser(os.environ.get("GLTFPACK", "~/.cache/df-patches/tools/gltfpack/gltfpack"))


def pack_reduce(ob, budget, error, texcoords=True, permissive=False):
    import subprocess
    from mathutils.bvhtree import BVHTree

    have = tri_count(ob)

    if have <= budget:
        return

    src = os.path.join(work, f"{ob.name}_in.glb")
    dst = os.path.join(work, f"{ob.name}_out.glb")
    probe = copy_object(ob, f"{ob.name}_probe")
    probe.data.materials.clear()
    activate(probe)
    bpy.ops.export_scene.gltf(filepath=src, use_selection=True, export_format="GLB", export_yup=True, export_normals=True, export_texcoords=texcoords, export_materials="NONE")
    bpy.data.objects.remove(probe)
    ratio = budget / have
    got = None

    for attempt in range(8):
        log = subprocess.run([GLTFPACK, "-i", src, "-o", dst, "-noq", "-kv", "-si", f"{ratio:.5f}", "-se", str(error), "-v"] + (["-sp"] if permissive else []), capture_output=True, text=True).stdout
        line = [l for l in log.splitlines() if l.startswith("output:") and "triangles" in l][0]
        got = int(line.split("(")[1].split(" triangles")[0])
        print("GLTFPACK", ob.name, have, "->", got, "ratio", round(ratio, 4), "error", error, flush=True)

        if abs(got - budget) <= budget * 0.01:
            break

        if got > budget and got >= have * ratio * 1.05:
            error *= 1.5
        else:
            ratio *= budget / got

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=dst)
    low = [o for o in bpy.data.objects if o not in before and o.type == "MESH"][0]
    low.data.transform(low.matrix_world)
    me = ob.data
    verts = [v.co.copy() for v in me.vertices]
    tree = BVHTree.FromPolygons(verts, [list(p.vertices) for p in me.polygons])
    mats = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mats)
    pick = []

    for p in low.data.polygons:
        hit = tree.find_nearest(p.center)
        pick.append(int(mats[hit[2]]) if hit[2] is not None else 0)

    normals = np.empty(len(low.data.loops) * 3, np.float32)
    low.data.corner_normals.foreach_get("vector", normals)
    new = low.data.copy()
    new.materials.clear()

    for m in me.materials:
        new.materials.append(m)

    new.polygons.foreach_set("material_index", np.array(pick, np.int32))

    for p in new.polygons:
        p.use_smooth = True

    new.normals_split_custom_set(normals.reshape(-1, 3).tolist())

    if not new.uv_layers:
        new.uv_layers.new(name="UVMap")

    while len(new.uv_layers) > 1:
        new.uv_layers.remove(new.uv_layers[1])

    new.uv_layers[0].name = "UVMap"
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(low)
    print("PACKED", ob.name, have, "->", tri_count(ob), flush=True)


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


def maps(ob, size, label, ao_reach, high, cabin, lamp=None):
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
    high.hide_render = False
    reach = dict(cage_extrusion=0.006, max_ray_distance=0.03)
    out["ids_hi"] = emit_bake(ob, size, 1, id_pass, selected=[high], **reach)[..., 0]
    out["base_hi"] = emit_bake(ob, size, 8, base_pass, selected=[high], **reach)
    out["gloss_hi"] = emit_bake(ob, size, 4, gloss_pass, selected=[high], **reach)
    out["glow_hi"] = emit_bake(ob, size, 4, glow_pass, selected=[high], **reach)
    high.hide_render = True

    if lamp is not None:
        lamp.hide_render = False
        rays = ("visible_diffuse", "visible_glossy", "visible_shadow", "visible_transmission", "visible_volume_scatter")
        others = [o for o in scene.objects if o.type == "MESH" and o is not lamp and not o.hide_render]

        for o in others:
            for k in rays:
                setattr(o, k, False)
        out["lamp"] = bake(ob, size, "COMBINED", int(os.environ.get("LAMP_SAMPLES", "24")), selected=[lamp], cage_extrusion=0.01, max_ray_distance=0.35)
        out["lamp_pos"] = emit_bake(ob, size, 1, geo_pass("Position", (1 / span,) * 3, tuple(float(-lo[k] / span) for k in range(3))), selected=[lamp], cage_extrusion=0.01, max_ray_distance=0.35) * span + lo
        lamp.hide_render = True

        for o in others:
            for k in rays:
                setattr(o, k, True)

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
    np.savez_compressed(os.path.join(work, f"{label}.npz"), **{k: v.astype(np.float16) if k not in ("pos", "inside_pos", "lamp_pos") else v.astype(np.float32) for k, v in out.items()})
    json.dump(meta, open(os.path.join(work, f"{label}.json"), "w"))


def tint_paint():
    for name, mask_key, tint in cfg.get("tint", []):
        m = bpy.data.materials.get(name)
        b = principled(m) if m else None

        if b is None or not b.inputs["Base Color"].links:
            continue

        nt = m.node_tree
        mask = [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and mask_key in n.image.name][0]
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(mask.outputs["Color"], sep.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        nt.links.new(sep.outputs[0], mix.inputs[0])
        nt.links.new(b.inputs["Base Color"].links[0].from_socket, mix.inputs[6])
        mix.inputs[7].default_value = (*tint, 1)
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        print("TINT", name, mask.image.name, tint, flush=True)


def load_source():
    bpy.ops.import_scene.gltf(filepath=os.path.expanduser(cfg["src"]))
    tint_paint()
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

    cards = [o for o in kept if re.search(cfg.get("cards", "^$"), o.name)]

    for o in cards:
        kept.remove(o)
        kept.append(lamp_cards(o))

    return kept


def lamp_cards(ob):
    lo, hi = extent([ob])
    span = cfg.get("card_span", 0.0012)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen = set()
    gone = []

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

        co = np.array([tuple(v.co) for g in comp for v in g.verts])
        size = co.max(0) - co.min(0)

        if co[:, 1].mean() > 0 or size.max() > span:
            gone += comp

    before = len(bm.faces)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    ob.name = "lamp_internals"
    print("CARDS", before, "->", len(ob.data.polygons), flush=True)

    return ob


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

            if kind == "fill":
                x0, y0, x1, y1 = params[:4]
                a[int(y0 * h) : int(y1 * h), int(x0 * w) : int(x1 * w), :3] = params[4:]
            elif kind == "ring":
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


def recat(ob, test, src_cat, cat, weight):
    me = ob.data
    mats = list(me.materials)
    moved = {}
    count = 0

    for p in me.polygons:
        m = mats[p.material_index]

        if m["cat"] != src_cat or not test(p):
            continue

        if p.material_index not in moved:
            copy = m.copy()
            copy.name = f"{m.name}_{cat}"
            copy["cat"] = cat
            copy["weight"] = float(weight)
            me.materials.append(copy)
            moved[p.material_index] = len(me.materials) - 1

        p.material_index = moved[p.material_index]
        count += 1

    print("RECAT", ob.name, src_cat, "->", cat, count, flush=True)


def viewpoints(centre):
    out = []

    for elev, radius, steps in ((-35, 5.0, 12), (-3, 5.5, 36), (6, 6.0, 36), (18, 6.0, 30), (35, 6.5, 24), (60, 6.5, 12), (88, 7.0, 1), (2, 2.8, 24)):
        e = math.radians(elev)

        for k in range(steps):
            a = 2 * math.pi * k / steps
            out.append(Vector(centre) + Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * radius)

    return out


def cull_hidden(ob, centre):
    from mathutils.bvhtree import BVHTree

    me = ob.data
    verts = [v.co.copy() for v in me.vertices]
    tree = BVHTree.FromPolygons(verts, [list(p.vertices) for p in me.polygons], epsilon=0.0)
    eyes = viewpoints(centre)
    hidden = []

    for p in me.polygons:
        c = p.center.copy()
        n = p.normal.copy()
        pts = [c] + [c + (verts[v] - c) * 0.75 for v in p.vertices]
        seen = False

        for e in eyes:
            for q in pts:
                d = e - q
                dist = d.length
                d /= dist
                side = 1.0 if n.dot(d) >= 0 else -1.0

                if tree.ray_cast(q + n * side * 4e-4 + d * 2e-4, d, dist)[0] is None:
                    seen = True
                    break

            if seen:
                break

        if not seen:
            hidden.append(p.index)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    gone = [bm.faces[i] for i in hidden]
    before = len(bm.faces)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    print("CULL", ob.name, before, "->", len(me.polygons), flush=True)


def wheel_eyes():
    out = []

    for k in range(400):
        z = 1 - 2 * (k + 0.5) / 400
        r = (1 - z * z) ** 0.5
        a = math.pi * (3 - 5**0.5) * k
        d = Vector((r * math.cos(a), r * math.sin(a), z))

        if d.x <= 0.4:
            out.append(d * 2.5)

    return out


def cull_wheel(ob):
    from mathutils.bvhtree import BVHTree

    me = ob.data
    verts = [v.co.copy() for v in me.vertices]
    tree = BVHTree.FromPolygons(verts, [list(p.vertices) for p in me.polygons], epsilon=0.0)
    eyes = wheel_eyes()
    hidden = []

    for p in me.polygons:
        c = p.center.copy()
        n = p.normal.copy()
        pts = [c] + [c + (verts[v] - c) * 0.75 for v in p.vertices]
        seen = False

        for e in eyes:
            for q in pts:
                d = e - q
                dist = d.length
                d /= dist
                side = 1.0 if n.dot(d) >= 0 else -1.0

                if tree.ray_cast(q + n * side * 2e-4 + d * 1e-4, d, dist)[0] is None:
                    seen = True
                    break

            if seen:
                break

        if not seen:
            hidden.append(p.index)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    before = len(bm.faces)
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in hidden], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    print("CULL", ob.name, before, "->", len(me.polygons), flush=True)


def wheel_parts(objs, hub):
    stats = []

    for o in objs:
        co = coords(o) - hub
        r = np.sqrt(co[:, 1] ** 2 + co[:, 2] ** 2)
        stats.append((o, float(r.min()), float(r.max()), float(co[:, 0].min()), float(co[:, 0].max())))

    tyre_r = max(s[2] for s in stats)

    return stats, tyre_r


def wheel_cats(objs, hub, tyre_r):
    made = {}
    counts = {}
    kinds = {"Material.007": "RUBBER", "Material.002": "WHEEL"}

    for o in objs:
        base = o.data.materials[0]
        cat = kinds.get(base["base"], "SRC")
        counts[cat] = counts.get(cat, 0) + tri_count(o)

        if cat == "WHEEL":
            continue

        if (base.name, cat) not in made:
            copy = base.copy()
            copy.name = f"{base.name}_{cat}"
            copy["cat"] = cat
            made[(base.name, cat)] = copy

        o.data.materials[0] = made[(base.name, cat)]

    print("WHEELCATS", counts, "tyre", round(tyre_r, 3), flush=True)


def reduce_wheel(ob, budget):
    have = tri_count(ob)

    if have <= budget:
        return

    mats = list(ob.data.materials)
    tyre = {i for i, m in enumerate(mats) if m["cat"] == "RUBBER"}
    disc = {i for i, m in enumerate(mats) if m["cat"] == "DISC"}
    rim = set(range(len(mats))) - tyre - disc
    sizes = {k: sum(1 for p in ob.data.polygons if p.material_index in s) for k, s in (("tyre", tyre), ("disc", disc), ("rim", rim))}
    share = {"rim": 0.66, "tyre": 0.26, "disc": 0.08}
    groups = [
        {"name": k, "mats": s, "tris": min(sizes[k], int(budget * share[k])), "error": 0.004, "options": msimp.PERMISSIVE, "protect": True}
        for k, s in (("rim", rim), ("tyre", tyre), ("disc", disc))
    ]

    for attempt in range(8):
        source = ob.data.copy()
        msimp.reduce(ob, groups)
        got = tri_count(ob)
        print("WHEEL", ob.name, have, "->", got, "budget", budget, flush=True)

        if got <= budget:
            bpy.data.meshes.remove(source)
            return

        old = ob.data
        ob.data = source
        bpy.data.meshes.remove(old)

        for g in groups:
            g["error"] *= 1.7

    msimp.reduce(ob, groups)


def split_sides(ob):
    halves = []

    for label, keep in (("L", lambda x: x < 0), ("R", lambda x: x >= 0)):
        h = copy_object(ob, f"{ob.name}_{label}")
        bm = bmesh.new()
        bm.from_mesh(h.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median().x)], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(h.data)
        bm.free()

        if len(h.data.polygons):
            halves.append(h)
        else:
            bpy.data.objects.remove(h)

    bpy.data.objects.remove(ob)

    return halves


def unsteer(objs, q):
    ring = [o for o in objs if o.data.materials[0]["base"] == "Material.007"]

    if not ring:
        print("UNSTEER no ring", q, flush=True)
        return

    co = np.concatenate([coords(o) for o in ring])
    centre = co.mean(0)
    w, v = np.linalg.eigh((co - centre).T @ (co - centre))
    axis = Vector([float(c) for c in v[:, 0]])
    target = Vector((1.0 if axis.x > 0 else -1.0, 0.0, 0.0))
    turn = axis.rotation_difference(target).to_matrix().to_4x4()
    angle = math.degrees(axis.angle(target))
    print("UNSTEER", q, np.round(np.array(axis), 3), round(angle, 2), flush=True)

    if angle < 0.3:
        return

    c = Vector([float(x) for x in centre])
    m = Matrix.Translation(c) @ turn @ Matrix.Translation(-c)

    for o in objs:
        o.data.transform(m)


def probe(objs):
    lo, hi = extent(objs)
    print("BODY", np.round(lo, 3), np.round(hi, 3), flush=True)
    luz = np.concatenate([coords(o) for o in objs if "luz" in o.name])

    for o in objs:
        if "vidrios" not in o.name:
            continue

        bm = bmesh.new()
        bm.from_mesh(o.data)
        seen = set()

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

            co = np.array([tuple(v.co) for g in comp for v in g.verts])
            near = float(np.min(np.linalg.norm(luz[None, :, :] - co.mean(0)[None, None, :], axis=-1)))
            print("GLASS", len(comp), np.round(co.mean(0), 3), np.round(co.max(0) - co.min(0), 3), "luz", round(near, 3), flush=True)

        bm.free()


def dedupe(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen = set()
    gone = []

    for f in bm.faces:
        key = (tuple(sorted(tuple(round(c, 4) for c in v.co) for v in f.verts)), tuple(round(c, 1) for c in f.normal))

        if key in seen:
            gone.append(f)
        else:
            seen.add(key)

    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    print("DEDUPE", ob.name, len(gone), flush=True)


def drop_lamp_glass(ob, ref=None):
    from mathutils.kdtree import KDTree

    me = ob.data
    mats = list(me.materials)
    lens = {i for i, m in enumerate(mats) if m["cat"] == "LENS"}
    glass = {i for i, m in enumerate(mats) if m["cat"] == "WINDOW"}
    bm = bmesh.new()
    bm.from_mesh(me)
    pts = [v.co.copy() for f in bm.faces if f.material_index in lens for v in f.verts]

    if ref is not None and len(ref.data.vertices):
        pts = [v.co.copy() for v in ref.data.vertices]
    tree = KDTree(len(pts))

    for i, q in enumerate(pts):
        tree.insert(q, i)

    tree.balance()
    seen = set()
    gone = []

    for f in bm.faces:
        if f in seen or f.material_index not in glass:
            continue

        stack, comp = [f], []
        seen.add(f)

        while stack:
            g = stack.pop()
            comp.append(g)

            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen and h.material_index in glass:
                        seen.add(h)
                        stack.append(h)

        centre = sum((g.calc_center_median() for g in comp), Vector()) / len(comp)

        if tree.find(centre)[2] < float(os.environ.get("LAMP_GLASS", "0.15")):
            gone += comp

    if cfg.get("lamp_glass") == "keep":
        lamp = None

        for i, m in enumerate(mats):
            if m["cat"] == "WINDOW":
                lamp = m.copy()
                lamp.name = f"{m.name}_LAMP"
                lamp["cat"] = "LAMP"
                lamp["weight"] = 2.2
                me.materials.append(lamp)
                break

        for f in gone:
            f.material_index = len(me.materials) - 1

        gone = []

    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    print("LAMPGLASS", ob.name, len(gone), flush=True)


def build_stage():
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
    wheel_objects = [half for o in wheel_objects for half in split_sides(o)]
    parts = body_objects + wheel_objects
    corners = {}

    for o in wheel_objects:
        olo, ohi = extent([o])
        c = (olo + ohi) / 2
        corners.setdefault((bool(c[0] > 0), bool(c[1] > 0)), []).append(o)

    for q, objs in corners.items():
        unsteer(objs, q)

    for axle in (False, True):
        mids = {side: (extent(corners[(side, axle)])[0][1] + extent(corners[(side, axle)])[1][1]) / 2 for side in (False, True)}
        want = (mids[False] + mids[True]) / 2

        for side in (False, True):
            for o in corners[(side, axle)]:
                o.data.transform(Matrix.Translation((0, float(want - mids[side]), 0)))

    for q, objs in corners.items():
        olo, ohi = extent(objs)
        radius = float(max(ohi[2] - olo[2], ohi[1] - olo[1]) / 2)
        lift = float((olo[2] + ohi[2]) / 2) - radius - float(extent(wheel_objects)[0][2])
        print("SETTLE", q, round(lift, 4), flush=True)

        if lift > 0.002:
            for o in objs:
                o.data.transform(Matrix.Translation((0, 0, -lift)))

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

    for q in ((False, False), (False, True)):
        stats, tyre_r = wheel_parts(corners[q], hubs[q][0])

        for o, r0, r1, x0, x1 in sorted(stats, key=lambda s: -tri_count(s[0])):
            if tri_count(o) >= 40:
                print("WPART", q, o.name.split("_")[0], tri_count(o), round(r0, 3), round(r1, 3), round(x0, 3), round(x1, 3))

    if os.environ.get("PROBE"):
        probe(body_objects)
        sys.exit(0)

    wheels = {}

    for q, label in (((False, False), "wheel"), ((False, True), "wheelR")):
        wheel_cats(corners[q], hubs[q][0], hubs[q][1])
        w = join(corners[q], label)
        w.data.transform(Matrix.Translation(-Vector([float(v) for v in hubs[q][0]])))
        wheels[label] = w

    for q, objs in corners.items():
        if q[0]:
            for o in objs:
                bpy.data.objects.remove(o)

    hidden = [o for o in body_objects if re.search(HIDDEN, o.name)]
    lamp_parts = [o for o in body_objects if re.search(cfg["lamps"], o.name)]
    body_objects = [o for o in body_objects if o not in hidden and o not in lamp_parts]
    inside = join(hidden, "inside") if hidden else bpy.data.objects.new("inside", bpy.data.meshes.new("inside"))

    if not hidden:
        scene.collection.objects.link(inside)

    if lamp_parts:
        lamps = join(lamp_parts, "lamps")
    else:
        lamps = bpy.data.objects.new("lamps", bpy.data.meshes.new("lamps"))
        scene.collection.objects.link(lamps)
    body = join(body_objects, "body")
    dedupe(body)
    drop_lamp_glass(body, lamps if cfg.get("lamp_glass") == "keep" else None)
    fix_textures()
    recat(body, lambda p: p.normal.z < -0.55 and p.center.z < 0.32, "BLACK", "UNDER", 0.25)
    face_out(body)
    blo, bhi = extent([body])
    full = copy_object(body, "body_full")
    bm = bmesh.new()
    bm.from_mesh(full.data)
    wins = {i for i, m in enumerate(full.data.materials) if m["cat"] in ("WINDOW", "GLASS", "LAMP")}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in wins], context="FACES")
    bm.to_mesh(full.data)
    bm.free()
    full.hide_render = True
    cull_hidden(body, (blo + bhi) / 2)

    for w in wheels.values():
        cull_wheel(w)

    gp, gd = gap_points(body)
    np.savez_compressed(os.path.join(work, "gaps.npz"), pts=gp, dirs=gd)
    json.dump({"hubs": [[list(q), [float(v) for v in h[0]], h[1], h[2]] for q, h in hubs.items()]}, open(os.path.join(work, "stage1.json"), "w"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "stage1.blend"))

    return body, inside, lamps, wheels, hubs


stage = os.path.join(work, "stage1.blend")

if os.environ.get("RESUME") and os.path.exists(stage):
    bpy.ops.wm.open_mainfile(filepath=stage)
    scene = bpy.context.scene
    hubs = {tuple(q): (np.array(c, np.float32), r, w) for q, c, r, w in json.load(open(os.path.join(work, "stage1.json")))["hubs"]}
    body, inside, lamps = bpy.data.objects["body"], bpy.data.objects["inside"], bpy.data.objects["lamps"]
    wheels = {k: bpy.data.objects[k] for k in ("wheel", "wheelR")}
else:
    body, inside, lamps, wheels, hubs = build_stage()

front, rear = hubs[(False, False)], hubs[(False, True)]

for ob in [body, inside, lamps, bpy.data.objects["body_full"]] + list(wheels.values()):
    for ca in ob.data.color_attributes:
        ca.data.foreach_set("color", np.ones(len(ca.data) * 4, np.float32))

weights = {"LAMP": 2.2, "WINDOW": 0.8, "PAINT": float(os.environ.get("PAINT_WEIGHT", "2.0")), "CARBON": 1.6}

for m in body.data.materials:
    if m["cat"] in weights:
        m["weight"] = weights[m["cat"]]

have_all = tri_count(body) + 2 * tri_count(wheels["wheel"]) + 2 * tri_count(wheels["wheelR"])
fit = min(1.0, total_budget / have_all)
wheel_budget = {k: int(tri_count(w) * fit) for k, w in wheels.items()}
budget = total_budget - 2 * wheel_budget["wheel"] - 2 * wheel_budget["wheelR"]
print("BUDGET body", budget, "have", tri_count(body), "wheels", {k: tri_count(w) for k, w in wheels.items()}, flush=True)

for ob in [body, inside, lamps] + list(wheels.values()):
    setup_materials(ob)

for ob in [body] + list(wheels.values()):
    prep_low(ob)

subd = int(os.environ.get("SUBD", "1"))
body_high = high_copy(body, "body_high", 38, subd)
body_high.hide_render = True
highs = {}

for label, w in wheels.items():
    highs[label] = high_copy(w, f"{label}_high", 38, int(os.environ.get("WHEEL_SUBD", "1")))
    highs[label].hide_render = True

    if os.environ.get("REDUCER", "gltfpack") == "gltfpack":
        pack_reduce(w, wheel_budget[label], 0.01, texcoords=False, permissive=True)
    else:
        reduce_wheel(w, wheel_budget[label])

def split_reduce(ob, budget):
    me = ob.data
    inner = {i for i, m in enumerate(me.materials) if m["cat"] == "INSIDE"}
    cabin = copy_object(ob, "cabin_low")

    for target, drop in ((ob, inner), (cabin, set(range(len(me.materials))) - inner)):
        bm = bmesh.new()
        bm.from_mesh(target.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in drop], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(target.data)
        bm.free()

    share = int(os.environ.get("INSIDE_BUDGET", "3400"))
    print("SPLIT outer", tri_count(ob), "inner", tri_count(cabin), "inner budget", share, flush=True)
    pack_reduce(cabin, share, 0.02)
    pack_reduce(ob, budget - min(share, tri_count(cabin)), 0.02)
    deselect()
    cabin.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()
    print("JOINED", tri_count(ob), flush=True)


if os.environ.get("REDUCER", "gltfpack") == "gltfpack":
    split_reduce(body, budget)
else:
    reduce_body(body, budget)


def body_weight(me, p):
    m = me.materials[p.material_index]
    w = m["weight"]

    if p.normal.z < -0.7 and p.center.z < 0.65 and m["cat"] in ("PAINT", "ACCENT", "INSIDE", "BLACK", "UNDER", "SRC", "CARBON"):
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


atlas(body, body_weight, float(os.environ.get("MARGIN", "0.0016")))

for w in wheels.values():
    atlas(w, wheel_weight, 0.003)

cabin_body = bpy.data.objects["body_full"]
cabin_body.hide_render = True
inside.hide_render = True
spots = []

for q, h in hubs.items():
    src = wheels["wheelR" if q[1] else "wheel"]
    c = bpy.data.objects.new(f"occ_{int(q[0])}{int(q[1])}", src.data)
    scene.collection.objects.link(c)
    flip = Matrix.Rotation(math.pi, 4, "Z") if q[0] else Matrix.Identity(4)
    c.matrix_world = Matrix.Translation(Vector([float(v) for v in h[0]])) @ flip
    spots.append(c)

for w in wheels.values():
    w.hide_render = True

inside.hide_render = False
lamps.hide_render = True
maps(body, res, "body", 0.55, body_high, None, lamps if len(lamps.data.polygons) else None)
inside.hide_render = True

for c in spots:
    bpy.data.objects.remove(c)

body.hide_render = True

for label, w in wheels.items():
    for other in wheels.values():
        other.hide_render = other is not w

    maps(w, wheel_res, label, 0.2, highs[label], None)

for o in [body_high, cabin_body, inside, lamps] + list(highs.values()):
    bpy.data.objects.remove(o)

hero = {"front": [float(front[0][0]), float(front[0][2]), float(-front[0][1])], "rear": [float(rear[0][0]), float(rear[0][2]), float(-rear[0][1])], "wheel": front[1], "rear_wheel": rear[1]}
info = {"hero": hero, "body_tris": tri_count(body), "wheel_tris": tri_count(wheels["wheel"]), "rear_tris": tri_count(wheels["wheelR"])}
info["total"] = info["body_tris"] + 2 * info["wheel_tris"] + 2 * info["rear_tris"]
json.dump(info, open(os.path.join(work, "info.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "bake.blend"))
print("STATS", json.dumps(info))
