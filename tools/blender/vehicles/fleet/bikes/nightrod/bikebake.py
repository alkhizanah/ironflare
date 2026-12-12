import json
import math
import os
import subprocess

import bmesh
import bpy
import numpy as np
from mathutils import Vector, kdtree
from PIL import Image, ImageDraw

here = os.path.dirname(os.path.abspath(__file__))

SIZE = 2048
PARK = 12.0
MAP_SIZE = int(os.environ.get("BIKE_MAP", "1024"))

KINDS = {
    "source": None,
    "scan": None,
    "paint": (0.07, 0.22),
    "gloss": (0.11, 0.06),
    "plastic": (0.42, 0.0),
    "matte": (0.38, 0.55),
    "chrome": (0.05, 0.95),
    "alu": (0.2, 0.85),
    "steel": (0.32, 0.8),
    "cast": (0.38, 0.6),
    "rubber": (0.84, 0.0),
    "leather": (0.5, 0.0),
    "glass": (0.0, 0.0),
    "lens": (0.06, 0.0),
    "disc": (0.3, 0.75),
}
ORDER = list(KINDS)

BIKES = {
    "cafe": {
        "mats": {
            "BezierCurve.016__0": ("plastic",),
            "material": ("paint", (0.8, 0.13, 0.02)),
            "black_plastic": ("plastic",),
            "bak.001": ("paint",),
            "Material.005": ("plastic",),
            "black_paint": ("gloss", (0.016, 0.016, 0.018)),
            "brown_skin": ("leather", (0.2, 0.075, 0.025)),
            "Material.006": ("leather",),
            "metall": ("cast", (0.44, 0.44, 0.45)),
            "chrome": ("chrome", (0.72, 0.73, 0.75)),
            "red_paint": ("paint",),
            "greu_plastic": ("plastic",),
            "Material.003": ("paint",),
            "gold_paint": ("alu", (0.55, 0.3, 0.07)),
            "diskl": ("disc",),
            "fara": ("lens", (0.45, 0.5, 0.56)),
            "Material": ("plastic",),
            "yelow_plastic": ("gloss",),
            "Material.001": ("rubber",),
            "Material.004": ("source",),
            "new_black": ("matte", (0.02, 0.019, 0.018)),
        },
        "weights": {"Material.003": 1.6, "Material.001": 1.3},
    },
    "nomad": {
        "mats": {
            "bike_glass1": ("glass",),
            "bike_glass2": ("glass",),
            "bike_light1": ("lens",),
            "bike_light2": ("lens",),
            "bike_screen": ("lens",),
        },
        "weights": {"bike_screen": 3.0},
        "straight": True,
    },
    "scrambler": {
        "mats": {},
        "weights": {},
        "paint_out": {"Skelet": {"uv": [(0.857, 0.243), (0.91, 0.235), (0.865, 0.113), (0.835, 0.12)], "blue": True}},
    },
    "cruiser": {
        "mats": {
            "metal_rojo": ("paint", (0.2, 0.012, 0.014)),
            "aluminio": ("alu", (0.6, 0.61, 0.63)),
            "caucho": ("rubber", (0.018, 0.018, 0.019)),
            "metal_mate_negro": ("matte", (0.03, 0.03, 0.032)),
            "luces_rojas": ("lens",),
            "cuero_cafe": ("leather", (0.16, 0.058, 0.02)),
            "Root": ("paint",),
            "frame": ("gloss", (0.016, 0.016, 0.018)),
        },
        "weights": {"metal_rojo": 1.2},
        "split": [("metal_rojo", "frame", ("barras", "suspension", "Cube", "tanque.001"))],
    },
    "fz16": {
        "mats": {
            "BodyPaint": ("paint", (0.012, 0.03, 0.1)),
            "MetalCromado": ("chrome", (0.66, 0.67, 0.69)),
            "Asiento": ("leather", (0.045, 0.045, 0.048)),
            "BlackPlastic": ("plastic", (0.014, 0.014, 0.015)),
            "BlackRoughtMetal": ("matte", (0.022, 0.022, 0.024)),
            "GreyRoughMetal": ("alu", (0.5, 0.505, 0.52)),
            "Mirror": ("chrome", (0.34, 0.35, 0.37)),
            "RedGlass": ("lens", (0.42, 0.012, 0.01)),
            "OranjeGlass": ("lens", (0.85, 0.36, 0.02)),
            "Glass": ("lens", (0.46, 0.48, 0.52)),
            "EngineMetal": ("cast", (0.04, 0.04, 0.042)),
            "GreyPlastic": ("gloss", (0.52, 0.53, 0.55)),
            "BlackHardPlastic": ("gloss", (0.014, 0.014, 0.016)),
            "Rubber": ("rubber", (0.02, 0.02, 0.021)),
            "YellowMetal": ("gloss", (0.78, 0.56, 0.02)),
            "DarkGreyPlastic": ("plastic", (0.2, 0.2, 0.21)),
            "LogoYamaha": ("source",),
            "CastIronBlack": ("gloss", (0.03, 0.03, 0.032)),
            "RedPaint": ("gloss", (0.72, 0.72, 0.73)),
            "BlackBody": ("plastic", (0.016, 0.016, 0.017)),
        },
        "weights": {"BodyPaint": 1.4, "LogoYamaha": 2.0, "GreyPlastic": 1.2},
        "paint_rough": 0.058,
        "gloss_rough": 0.075,
        "paint_ao": 0.84,
    },
    "nightrod": {
        "mats": {
            "pasta": ("paint", (0.026, 0.028, 0.034)),
            "aluminio": ("chrome", (0.6, 0.61, 0.63)),
            "alumijnio": ("alu",),
            "caucho": ("rubber", (0.02, 0.02, 0.021)),
            "seat": ("leather", (0.03, 0.029, 0.028)),
            "luces": ("lens",),
            "vidrio": ("lens", (0.46, 0.48, 0.52)),
            "rejilla": ("cast",),
            "disc": ("disc", (0.5, 0.5, 0.52)),
        },
        "weights": {"pasta": 1.3},
        "split": [("caucho", "seat", ("defaultMaterial.010",)), ("aluminio", "disc", ("defaultMaterial.057", "defaultMaterial.058"))],
        "paint_rough": 0.058,
        "paint_metal": 0.7,
        "paint_ao": 0.84,
    },
    "sport": {
        "mats": {
            "Material_3": ("rubber",),
            "Material_4": ("gloss",),
            "Material_2": ("alu",),
            "Material_5": ("alu",),
            "Material_6": ("lens", (0.13, 0.16, 0.19)),
            "Material_7": ("lens",),
        },
        "weights": {},
        "delogo": "bikedelogo_sport.json",
        "badges": [((0.05, -0.31, 0.825), (0.3, -0.2, 0.905))],
    },
    "enduro": {
        "mats": {
            "caucho": ("rubber",),
            "plastico_naranja": ("gloss",),
            "luces_rojas": ("lens",),
        },
        "weights": {},
        "mirrors": True,
    },
    "vector": {"mats": {"tire": ("rubber", (0.021, 0.021, 0.023))}, "weights": {}, "tread": True, "tread_half": 0.17},
    "shade": {"mats": {}, "weights": {}},
    "diesel": {"mats": {}, "weights": {}},
    "classic": {
        "mats": {
            "textured_0": ("scan",),
            "tyre1": ("rubber", (0.017, 0.018, 0.02)),
            "tyre2": ("rubber", (0.017, 0.018, 0.02)),
            "rim1": ("chrome", (0.55, 0.56, 0.58)),
            "rim2": ("chrome", (0.55, 0.56, 0.58)),
            "hub1": ("cast", (0.3, 0.31, 0.32)),
            "hub2": ("cast", (0.3, 0.31, 0.32)),
            "disc1": ("disc", (0.42, 0.42, 0.43)),
            "disc2": ("disc", (0.42, 0.42, 0.43)),
            "forkchrome": ("chrome", (0.55, 0.56, 0.58)),
            "forkblack": ("gloss", (0.014, 0.015, 0.018)),
        },
        "weights": {"textured_0": 1.25},
        "tread": True,
        "ao": 0.22,
    },
}


def to_srgb(c):
    c = np.clip(c, 0, 1)

    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def principled(m):
    if m is None or not m.use_nodes:
        return None

    found = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]

    return found[0] if found else None


def output_of(m):
    outs = [n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"]

    for n in outs:
        if n.is_active_output:
            return n

    return outs[0] if outs else m.node_tree.nodes.new("ShaderNodeOutputMaterial")


def base_node(m):
    if m is None or not m.use_nodes:
        return None

    b = principled(m)
    stack = []

    if b is not None:
        stack = [l.from_node for l in b.inputs["Base Color"].links]

    else:
        stack = [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE"]

    while stack:
        n = stack.pop(0)

        if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 0:
            return n

        for i in n.inputs:
            stack.extend(l.from_node for l in i.links)

    return None


def look_of(cfg, name):
    if name in cfg["mats"]:
        return cfg["mats"][name]

    return ("source",)


def paint_out(cfg):
    for name, rule in cfg.get("paint_out", {}).items():
        m = bpy.data.materials.get(name)
        base = base_node(m).image
        images = {n.image.name: n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}

        for img in images.values():
            w, h = img.size
            px = np.empty(w * h * img.channels, np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(h, w, img.channels)
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).polygon([(u * w, v * h) for u, v in rule["uv"]], fill=255)
            inside = np.asarray(mask) > 0
            values = px[inside][:, :3]

            if rule.get("blue") and img == base:
                values = values[values[:, 2] > values[:, 0] + 0.1]

            colour = np.median(values, 0)
            noise = np.random.default_rng(1).normal(0, 0.006, (int(inside.sum()), 1))
            region = px[..., :3]
            region[inside] = np.clip(colour + (noise if img == base else 0), 0, 1)
            img.pixels.foreach_set(px.ravel())
            img.update()
            print("PAINTOUT", name, img.name, int(inside.sum()), np.round(colour, 3))


def weld(ob):
    me = ob.data
    n = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", n)
    attr = me.attributes.new("keepn", "FLOAT_VECTOR", "CORNER")
    attr.data.foreach_set("vector", n)
    before = len(me.vertices)
    bm = bmesh.new()
    bm.from_mesh(me)
    seen = set()
    keep = set()

    for f in bm.faces:
        key = frozenset(tuple(round(c * 20000) for c in v.co) for v in f.verts)

        if key in seen:
            keep.update(f.verts)

        seen.add(key)

    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v not in keep], dist=2e-5)
    bm.to_mesh(me)
    bm.free()
    attr = me.attributes["keepn"]
    n = np.empty(len(me.loops) * 3, np.float32)
    attr.data.foreach_get("vector", n)
    me.attributes.remove(me.attributes["keepn"])
    n = n.reshape(-1, 3).astype(np.float64)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    me.normals_split_custom_set(n.tolist())
    print("WELD", before, "->", len(me.vertices), "faces", len(me.polygons))


def straighten(ob, data, axles):
    saved = np.load(data)
    me = ob.data
    part = np.zeros(len(me.polygons), np.int32)
    me.attributes["part"].data.foreach_get("value", part)
    normals = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", normals)
    normals = normals.reshape(-1, 3).astype(np.float64)
    old = np.array([v.co for v in me.vertices], np.float64)
    moved = old.copy()
    fresh = normals.copy()
    done = np.zeros(len(me.vertices), bool)
    trees = {}

    for value, key in enumerate(("body", "wheelF", "wheelR")):
        tree = kdtree.KDTree(len(saved[key + "_before"]))

        for i, p in enumerate(saved[key + "_before"]):
            tree.insert(p, i)

        tree.balance()
        trees[value] = (tree, saved[key + "_before"], saved[key + "_before_n"], saved[key + "_after"], saved[key + "_after_n"])

    worst = 0.0

    for p in me.polygons:
        own = int(part[p.index])
        misses = []

        for value in (own, 0, 1, 2):
            tree = trees[value][0]
            misses.append((max(tree.find(old[me.loops[li].vertex_index])[2] for li in p.loop_indices), value))

            if misses[-1][0] < 0.0015:
                break

        gap, picked = min(misses)
        part[p.index] = picked
        tree, before, before_n, after, after_n = trees[picked]

        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            near = tree.find_range(old[vi], 0.0015) or tree.find_n(old[vi], 1)
            best = min(near, key=lambda hit: hit[2] * 400 + float(np.linalg.norm(before_n[hit[1]] - normals[li])))
            j = best[1]
            worst = max(worst, best[2])

            if not done[vi]:
                moved[vi] = old[vi] + after[j] - before[j]
                done[vi] = True

            n = before_n[j]
            m = after_n[j]
            axis = np.cross(n, m)
            c = float(np.dot(n, m))
            v = normals[li]
            fresh[li] = v * c + np.cross(axis, v) + axis * float(np.dot(axis, v)) / max(1 + c, 1e-6)

    me.vertices.foreach_set("co", moved.astype(np.float32).ravel())
    me.attributes["part"].data.foreach_set("value", part)
    me.update()
    fresh /= np.maximum(np.linalg.norm(fresh, axis=1, keepdims=True), 1e-9)
    me.normals_split_custom_set(fresh.tolist())
    print("STRAIGHTEN worst match", round(worst, 4))
    front, rear = saved["axles"]

    return (np.array(front, np.float32), axles[0][1]), (np.array(rear, np.float32), axles[1][1])


def split_parts(cfg, parts):
    for source, fresh, names in cfg.get("split", []):
        base = bpy.data.materials.get(source)
        m = base.copy()
        m.name = fresh
        moved = 0

        for o in parts:
            if o.data.materials and o.data.materials[0] == base and o.name.startswith(names):
                o.data.materials[0] = m
                moved += len(o.data.polygons)

        print("SPLITMAT", source, fresh, moved)


def drop_badges(cfg, parts):
    for lo, hi in cfg.get("badges", []):
        removed = 0

        for o in parts:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            groups = {}

            for v in bm.verts:
                groups.setdefault(tuple(round(c * 5000) for c in v.co), []).append(v)

            near = {v: peers for peers in groups.values() for v in peers}
            seen = set()
            doomed = []

            for start in bm.verts:
                if start in seen:
                    continue

                seen.add(start)
                stack = [start]
                island = []

                while stack:
                    v = stack.pop()
                    island.append(v)

                    for other in [e.other_vert(v) for e in v.link_edges] + near[v]:
                        if other not in seen:
                            seen.add(other)
                            stack.append(other)

                if all(lo[0] <= abs(v.co.x) <= hi[0] and lo[1] <= v.co.y <= hi[1] and lo[2] <= v.co.z <= hi[2] for v in island):
                    doomed.extend(island)

            if doomed:
                removed += len({f for v in doomed for f in v.link_faces})
                bmesh.ops.delete(bm, geom=doomed, context="VERTS")
                bm.to_mesh(o.data)

            bm.free()

        print("BADGE", lo, hi, "faces", removed)


def mirror_parts(scene, parts):
    removed = []

    for o in parts:
        me = o.data
        drop = []

        for p in me.polygons:
            co = [me.vertices[v].co for v in p.vertices]
            centre = sum(co, Vector()) / len(co)

            for side in (-1, 1):
                if centre.z > 1.222 and centre.x * side > 0.245 and min(c.z for c in co) > 1.2:
                    drop.append(p.index)
                    removed.append((side, [(c.x, c.z, -c.y) for c in co]))

        if drop:
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[i] for i in drop], context="FACES")
            bm.to_mesh(me)
            bm.free()

    mats = {}

    for key, colour in (("mirror_shell", (0.012, 0.013, 0.016)), ("mirror_trim", (0.5, 0.52, 0.55)), ("mirror_glass", (0.55, 0.64, 0.74))):
        m = bpy.data.materials.new(key)
        m.use_nodes = True
        principled(m).inputs["Base Color"].default_value = (*colour, 1)
        mats[key] = m

    BIKES["enduro"]["mats"].update({"mirror_shell": ("gloss",), "mirror_trim": ("alu",), "mirror_glass": ("chrome",)})
    made = []

    for side in (-1, 1):
        pts = np.array([p for s, tri in removed if s == side for p in tri if p[1] > 1.228])

        if len(pts) == 0:
            continue

        lo, hi = pts.min(0), pts.max(0)
        mid = (lo + hi) / 2
        half = (hi - lo) / 2
        rear, front = lo[2], hi[2]
        segments = 28
        angles = np.linspace(0, 2 * np.pi, segments, endpoint=False)
        ring = np.stack([np.sign(np.cos(angles)) * np.abs(np.cos(angles)) ** 0.55, np.sign(np.sin(angles)) * np.abs(np.sin(angles)) ** 0.55], 1)
        verts, normals, faces = [], [], {}

        def vertex(p, normal):
            verts.append((p[0], -p[2], p[1]))
            n = normal / np.linalg.norm(normal)
            normals.append((n[0], -n[2], n[1]))

            return len(verts) - 1

        def band(scale, z, normal_out, normal_z):
            return [vertex(np.array([mid[0] + c[0] * half[0] * scale, mid[1] + c[1] * half[1] * scale, z]), np.array([c[0] * normal_out, c[1] * normal_out, normal_z])) for c in ring]

        def join(a, b, flip, key):
            for k in range(segments):
                q = (a[k], a[(k + 1) % segments], b[(k + 1) % segments], b[k])

                for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                    faces[t[::-1] if flip else t] = key

        outer_front = band(1.0, front - (front - rear) * 0.45, 1.0, 0.25)
        inner_rim = band(0.9, front - (front - rear) * 0.2, 1.0, 0.7)
        join(outer_front, inner_rim, False, "mirror_trim")
        previous = band(0.88, front - (front - rear) * 0.18, 1.0, 0.7)
        join(inner_rim, previous, False, "mirror_shell")

        for scale, depth, tilt in ((0.7, 0.0, 1.4), (0.4, -0.05, 3.0)):
            current = band(scale, front - (front - rear) * depth, 1.0, tilt)
            join(previous, current, False, "mirror_shell")
            previous = current

        tip = vertex(np.array([mid[0], mid[1], front + (front - rear) * 0.07]), np.array([0.0, 0, 1]))

        for k in range(segments):
            faces[(previous[k], previous[(k + 1) % segments], tip)] = "mirror_shell"

        outer_rear = band(1.0, rear, 1.0, -0.25)
        join(outer_rear, outer_front, False, "mirror_shell")
        lip = band(0.86, rear - 0.001, 0.2, -1.0)
        join(lip, outer_rear, False, "mirror_shell")
        previous = band(0.84, rear, 0.0, -1.0)
        join(previous, lip, False, "mirror_trim")

        for scale in (0.62, 0.4, 0.18):
            current = band(scale, rear - 0.0003, 0.0, -1.0)
            join(current, previous, False, "mirror_glass")
            previous = current

        core = vertex(np.array([mid[0], mid[1], rear - 0.0003]), np.array([0.0, 0, -1]))

        for k in range(segments):
            faces[(previous[(k + 1) % segments], previous[k], core)] = "mirror_glass"

        for key, m in mats.items():
            mine = [t for t, owner in faces.items() if owner == key]
            used = sorted({v for t in mine for v in t})
            index = {v: i for i, v in enumerate(used)}
            me = bpy.data.meshes.new(f"{key}{side}")
            me.from_pydata([verts[v] for v in used], [], [[index[v] for v in t] for t in mine])
            me.uv_layers.new(name="UVMap")
            me.materials.append(m)

            for p in me.polygons:
                p.use_smooth = True

            me.normals_split_custom_set([normals[used[me.loops[i].vertex_index]] for i in range(len(me.loops))])
            me.attributes.new("part", "INT", "FACE")
            ob = bpy.data.objects.new(me.name, me)
            scene.collection.objects.link(ob)
            made.append(ob)

        print("MIRROR", side, np.round(mid, 3), np.round(half, 3))

    return made


def high_copy(scene, parts, level):
    copies = []

    for o in parts:
        c = o.copy()
        c.data = o.data.copy()
        scene.collection.objects.link(c)
        copies.append(c)

    bpy.ops.object.select_all(action="DESELECT")

    for c in copies:
        c.select_set(True)

    bpy.context.view_layer.objects.active = copies[0]

    if len(copies) > 1:
        bpy.ops.object.join()

    h = bpy.context.view_layer.objects.active
    h.name = "high"
    me = h.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bm.to_mesh(me)
    bm.free()
    me.update()
    crease = me.attributes.get("crease_edge") or me.attributes.new("crease_edge", "FLOAT", "EDGE")
    vals = np.zeros(len(me.edges), np.float32)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    limit = math.radians(float(os.environ.get("HIGH_CREASE", "38")))

    for e in bm.edges:
        if len(e.link_faces) != 2:
            vals[e.index] = 1.0
            continue

        a, b = e.link_faces

        if a.material_index != b.material_index or a.normal.angle(b.normal, 0) > limit:
            vals[e.index] = 1.0

    bm.free()
    crease.data.foreach_set("value", vals)

    for p in me.polygons:
        p.use_smooth = True

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.tris_convert_to_quads(face_threshold=math.radians(40), shape_threshold=math.radians(40), seam=False, sharp=True, materials=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    mod = h.modifiers.new("sub", "SUBSURF")
    mod.levels = level
    mod.render_levels = level
    mod.boundary_smooth = "PRESERVE_CORNERS"
    mod.use_creases = True
    mod.uv_smooth = "NONE"
    bpy.ops.object.modifier_apply(modifier="sub")
    h.hide_render = True
    part = np.zeros(len(h.data.polygons), np.int32)

    if "part" in h.data.attributes:
        h.data.attributes["part"].data.foreach_get("value", part)

    print("HIGH", len(h.data.polygons), "parts", np.bincount(part, minlength=3).tolist(), flush=True)

    return h


def face_weights(ob, cfg):
    mats = [m.name if m else "" for m in ob.data.materials]
    out = np.ones(len(ob.data.polygons))
    images = [base_node(m) for m in ob.data.materials]
    sizes = [n.image.size[0] * n.image.size[1] if n else 0 for n in images]
    source = ob.data.uv_layers["UVMap"].data
    dense = np.zeros(len(ob.data.polygons))

    for p in ob.data.polygons:
        if sizes[p.material_index] and p.area > 1e-8:
            uvs = [source[i].uv for i in p.loop_indices]
            flat = abs(sum(uvs[i].x * uvs[i - 1].y - uvs[i - 1].x * uvs[i].y for i in range(len(uvs)))) / 2
            dense[p.index] = math.sqrt(flat * sizes[p.material_index] / p.area)

    usual = float(np.median(dense[dense > 0])) if (dense > 0).any() else 0.0

    for p in ob.data.polygons:
        name = mats[p.material_index]
        k = cfg["weights"].get(name, 1.0)
        c = p.center

        if c.z > 0.72 and c.y < -0.15:
            k *= 1.5

        if dense[p.index] > 0:
            k *= min(max(math.sqrt(dense[p.index] / usual), 0.85), 1.8)

        if look_of(cfg, name)[0] in ("chrome", "matte", "rubber", "plastic") and k == 1.0:
            k = 0.85

        out[p.index] = k

    return out


def unwrap(ob, cfg):
    me = ob.data
    uv = me.uv_layers.new(name="Atlas", do_init=False)
    me.uv_layers.active = uv
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(float(os.environ.get("ATLAS_ANGLE", "66"))), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    weights = face_weights(ob, cfg)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    layer = bm.loops.layers.uv["Atlas"]
    parent = list(range(len(bm.faces)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]

        return x

    edges = {}

    for f in bm.faces:
        loops = f.loops

        for i, l in enumerate(loops):
            m = loops[(i + 1) % len(loops)]
            a = (l.vert.index, round(l[layer].uv.x, 5), round(l[layer].uv.y, 5))
            b = (m.vert.index, round(m[layer].uv.x, 5), round(m[layer].uv.y, 5))
            key = (a, b) if a < b else (b, a)

            if key in edges:
                parent[find(f.index)] = find(edges[key])
            else:
                edges[key] = f.index

    islands = {}

    for f in bm.faces:
        islands.setdefault(find(f.index), []).append(f)

    for faces in islands.values():
        area = sum(f.calc_area() for f in faces) or 1e-12
        k = sum(weights[f.index] * f.calc_area() for f in faces) / area
        loops = [l for f in faces for l in f.loops]
        cx = sum(l[layer].uv.x for l in loops) / len(loops)
        cy = sum(l[layer].uv.y for l in loops) / len(loops)

        for l in loops:
            l[layer].uv.x = cx + (l[layer].uv.x - cx) * k
            l[layer].uv.y = cy + (l[layer].uv.y - cy) * k

    bm.to_mesh(me)
    bm.free()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    shape = os.environ.get("PACK_SHAPE", "CONCAVE")
    bpy.ops.uv.pack_islands(rotate=True, margin=float(os.environ.get("PACK_MARGIN", "0.001")), margin_method="FRACTION", shape_method=shape)
    bpy.ops.object.mode_set(mode="OBJECT")
    uvs = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers["Atlas"].data.foreach_get("uv", uvs)
    uvs = uvs.reshape(-1, 2)
    me.calc_loop_triangles()
    used = 0.0

    for t in me.loop_triangles:
        a, b, c = uvs[list(t.loops)]
        used += abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2

    surface = sum(p.area for p in me.polygons)
    print("UNWRAP islands", len(islands), shape, "coverage", round(used, 3), "texels per metre", round(SIZE * math.sqrt(used / surface)))


def prepare(mats, source_uv):
    info = {}

    for m in mats:
        if not m.use_nodes:
            m.use_nodes = True

        nt = m.node_tree
        b = principled(m)
        base = base_node(m)

        for n in list(nt.nodes):
            if n.type == "TEX_IMAGE" and not n.inputs["Vector"].links:
                uvn = nt.nodes.new("ShaderNodeUVMap")
                uvn.uv_map = source_uv
                nt.links.new(uvn.outputs["UV"], n.inputs["Vector"])

            if n.type in ("UVMAP", "NORMAL_MAP"):
                n.uv_map = source_uv

        if b is None:
            colour = base.outputs["Color"] if base is not None else None
            b = nt.nodes.new("ShaderNodeBsdfPrincipled")

            if colour is not None:
                nt.links.new(colour, b.inputs["Base Color"])

            nt.links.new(b.outputs[0], output_of(m).inputs["Surface"])

        info[m.name] = b

    return info


def input_value(nt, socket, target):
    if socket.links:
        nt.links.new(socket.links[0].from_socket, target)

        return

    value = socket.default_value

    if hasattr(value, "__len__"):
        target.default_value = (value[0], value[1], value[2], 1) if len(target.default_value) == 4 else tuple(value[:3])
    elif hasattr(target.default_value, "__len__"):
        target.default_value = (value,) * len(target.default_value)
    else:
        target.default_value = value


class Baker:
    def __init__(self, scene, low, ground, info):
        self.scene = scene
        self.low = low
        self.ground = ground
        self.info = info
        self.mats = list(low.data.materials)

    def target(self, name, size):
        img = bpy.data.images.new(f"bake_{name}", size, size, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        img.generated_color = (0, 0, 0, 0)

        for m in self.mats:
            nt = m.node_tree
            node = nt.nodes.get("bake_target") or nt.nodes.new("ShaderNodeTexImage")
            node.name = "bake_target"
            node.image = img
            node.select = True
            nt.nodes.active = node

        return img

    def read(self, img):
        size = img.size[0]
        px = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)

        return px.reshape(size, size, 4)

    def run(self, name, size, kind, samples, grounded=False, **kw):
        img = self.target(name, size)
        self.scene.cycles.samples = samples
        self.ground.hide_render = not grounded
        bpy.ops.object.select_all(action="DESELECT")
        self.low.select_set(True)
        bpy.context.view_layer.objects.active = self.low
        bpy.ops.object.bake(type=kind, margin=max(4, size // 256), margin_type="EXTEND", use_clear=True, **kw)
        print("BAKED", name, size, flush=True)

        return self.read(img)

    def emit(self, name, size, samples, build):
        keep = {}
        made = []

        for m in self.mats:
            nt = m.node_tree
            out = output_of(m)
            keep[m.name] = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
            before = set(nt.nodes)
            em = nt.nodes.new("ShaderNodeEmission")
            build(nt, em, self.info[m.name], m)
            nt.links.new(em.outputs[0], out.inputs["Surface"])
            made.append((nt, [n for n in nt.nodes if n not in before]))

        px = self.run(name, size, "EMIT", samples)

        for nt, nodes in made:
            for n in nodes:
                nt.nodes.remove(n)

        for m in self.mats:
            if keep[m.name] is not None:
                m.node_tree.links.new(keep[m.name], output_of(m).inputs["Surface"])

        return px


def halve(px, mask):
    h, w = mask.shape
    m = mask.reshape(h // 2, 2, w // 2, 2).astype(np.float32)
    v = px.reshape(h // 2, 2, w // 2, 2, -1) * m[..., None]
    count = m.sum((1, 3))
    out = v.sum((1, 3)) / np.maximum(count, 1)[..., None]

    return out, count > 0


def fill(px, mask):
    if mask.all():
        return px

    if mask.shape[0] <= 1:
        return np.where(mask[..., None], px, px[mask].mean(0) if mask.any() else 0)

    small, small_mask = halve(px, mask)
    small = fill(small, small_mask)
    big = np.repeat(np.repeat(small, 2, 0), 2, 1)

    return np.where(mask[..., None], px, big)


def lattice(p, seed):
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0

    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = (i[:, 0] + dx) * 374761393 + (i[:, 1] + dy) * 668265263 + (i[:, 2] + dz) * 1274126177 + seed * 1442695041
                h = (h ^ (h >> 13)) * 1103515245
                h = (h ^ (h >> 16)) & 0xFFFF
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * (h / 65535.0)

    return out


def noise(p, scale, seed=0):
    return lattice(p * np.asarray(scale, np.float32) + 17.31, seed)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def bump_height(kind, p):
    if kind == "leather":
        return 0.00035 * noise(p, 260, 3) + 0.0007 * smooth(0.35, 0.65, noise(p, 55, 4))

    if kind == "cast":
        return 0.00028 * noise(p, 240, 5) + 0.00018 * noise(p, 90, 6)

    if kind == "matte":
        return 0.0001 * noise(p, 300, 7)

    if kind == "rubber":
        return 0.00012 * noise(p, 320, 8)

    return None


def tread_height(p, axle, radius):
    dy = p[:, 1] - axle[1]
    dz = p[:, 2] - axle[2]
    d = np.hypot(dy, dz)
    x = np.abs(p[:, 0] - axle[0])
    s = np.arctan2(dz, dy) * radius
    band = smooth(radius * 0.88, radius * 0.93, d)
    pitch = 0.052
    phase = np.mod((s + x * 1.35) / pitch, 1.0)
    sipe = (1 - smooth(0.07, 0.15, np.minimum(phase, 1 - phase))) * smooth(0.008, 0.016, x)
    rib = 1 - smooth(0.0035, 0.007, np.abs(x - 0.021))
    groove = np.clip(np.maximum(sipe, rib), 0, 1) * band

    return -0.0032 * groove, groove


def compose(name, cfg, maps, ids, axles):
    base, surf, pos, nrm, ao, edge, emis, mask = (maps[k] for k in ("base", "surf", "pos", "nrm", "ao", "edge", "emis", "mask"))
    flat = mask
    p = (pos[flat][:, :3].astype(np.float64) - 0.5) / 0.2
    albedo = base[flat][:, :3].astype(np.float64)
    rough = surf[flat][:, 0].astype(np.float64)
    metal = surf[flat][:, 1].astype(np.float64)
    ident = np.clip(np.rint(surf[flat][:, 2] * 255).astype(int), 0, len(ids) - 1)
    normals = nrm[flat][:, :3].astype(np.float64) * 2 - 1
    occl = np.clip(ao[flat][:, 0].astype(np.float64), 0, 1)
    sharp = np.clip(edge[flat][:, 0].astype(np.float64), 0, 1)
    glow = emis[flat][:, :3].astype(np.float64)
    kinds = np.empty(len(p), np.int32)

    for i, (mat, rule) in enumerate(ids):
        sel = ident == i

        if not sel.any():
            continue

        kind = rule[0]
        kinds[sel] = ORDER.index(kind)

        if len(rule) > 1:
            colour = np.array(rule[1])

            if rule[0] == "glass":
                albedo[sel] = colour
            else:
                lum = albedo[sel] @ np.array((0.2126, 0.7152, 0.0722))
                mean = max(float(lum.mean()), 1e-4)
                shade = np.clip(lum / mean, 0.7, 1.3) if lum.std() > 0.01 else np.ones(sel.sum())
                albedo[sel] = colour * shade[:, None]

        if KINDS[kind] is not None:
            r, m = KINDS[kind]

            if mat.startswith("Material_") and name == "sport" and kind == "alu":
                lum = albedo[sel] @ np.array((0.2126, 0.7152, 0.0722))
                bright = smooth(0.03, 0.2, lum)
                rough[sel] = 0.36 - 0.14 * bright
                metal[sel] = 0.35 + 0.6 * bright
            else:
                rough[sel] = r
                metal[sel] = m
        elif kind == "source":
            c = to_srgb(albedo[sel])
            lum = c @ np.array((0.2126, 0.7152, 0.0722))
            sat = (c.max(1) - c.min(1)) / np.maximum(c.max(1), 1e-3)
            paint = np.maximum(smooth(0.22, 0.45, sat) * smooth(0.1, 0.25, lum), smooth(0.55, 0.75, lum) * (1 - smooth(0.1, 0.25, sat)) * 0.6)
            metal[sel] *= 0.75 - 0.6 * paint
            gloss_k = cfg.get("src_gloss", 0.45)
            rough[sel] = rough[sel] - (rough[sel] - 0.1) * gloss_k * paint
            metal[sel] = metal[sel] + cfg.get("src_flake", 0.15) * smooth(0.22, 0.45, sat) * smooth(0.1, 0.25, lum)
            shiny = smooth(0.55, 0.8, metal[sel]) * smooth(0.35, 0.55, lum) * (1 - smooth(0.3, 0.5, rough[sel]))
            rough[sel] = rough[sel] * (1 - 0.4 * shiny)
            rough[sel] = np.clip(rough[sel], 0.07, 1.0)
        elif kind == "scan":
            c = to_srgb(albedo[sel])
            lum = c @ np.array((0.2126, 0.7152, 0.0722))
            sat = (c.max(1) - c.min(1)) / np.maximum(c.max(1), 1e-3)
            white = smooth(0.62, 0.74, lum)
            silver = smooth(0.28, 0.5, lum) * (1 - smooth(0.12, 0.28, sat)) * (1 - white)
            colourful = smooth(0.3, 0.55, sat)
            dark = 1 - smooth(0.08, 0.2, lum)
            rough[sel] = 0.52 + 0.1 * dark - 0.38 * np.maximum(colourful, white) - 0.2 * silver
            metal[sel] = 0.32 * silver

    v = 1 + 0.07 * (noise(p, 11, 1) - 0.5) + 0.05 * (noise(p, 47, 2) - 0.5)
    heights = np.zeros((len(p), 3))
    d = 0.0012

    for kind in ORDER:
        sel = kinds == ORDER.index(kind)

        if not sel.any():
            continue

        q = p[sel]

        if kind == "leather":
            v[sel] *= 1 + 0.3 * (noise(q, 55, 4) - 0.5) + 0.2 * (noise(q, 260, 3) - 0.5)
            rough[sel] += 0.2 * (noise(q, 30, 9) - 0.5)
        elif kind == "rubber":
            v[sel] *= 1 + 0.22 * (noise(q, 320, 8) - 0.5) + 0.18 * (noise(q, 28, 10) - 0.5)
        elif kind == "cast":
            v[sel] *= 1 + 0.14 * (noise(q, 240, 5) - 0.5) + 0.14 * (noise(q, 22, 11) - 0.5)
            rough[sel] += 0.16 * (noise(q, 35, 12) - 0.5)
        elif kind in ("alu", "steel", "disc"):
            streak = noise(q, (240, 14, 240), 13)
            v[sel] *= 1 + 0.07 * (streak - 0.5)
            rough[sel] += 0.14 * (streak - 0.5)
        elif kind == "chrome":
            rough[sel] += 0.07 * noise(q, 18, 14)
        elif kind == "paint":
            v[sel] *= 1 + 0.05 * (noise(q, 420, 15) - 0.5)

        if bump_height(kind, q[:1]) is not None:
            for axis in range(3):
                step = np.zeros(3)
                step[axis] = d
                heights[sel, axis] = (bump_height(kind, q + step) - bump_height(kind, q - step)) / (2 * d)

    groove = np.zeros(len(p))

    if cfg.get("tread"):
        rubber = kinds == ORDER.index("rubber")

        for axle, radius in axles:
            sel = rubber & (np.hypot(p[:, 1] - axle[1], p[:, 2] - axle[2]) < radius * 1.05) & (np.abs(p[:, 0] - axle[0]) < cfg.get("tread_half", 0.08))

            if not sel.any():
                continue

            q = p[sel]
            groove[sel] = tread_height(q, axle, radius)[1]

            for axis in range(3):
                step = np.zeros(3)
                step[axis] = d
                heights[sel, axis] += (tread_height(q + step, axle, radius)[0] - tread_height(q - step, axle, radius)[0]) / (2 * d)

    for kind, sel in ((k, kinds == ORDER.index(k)) for k in ("paint", "gloss")):
        if sel.any():
            q = p[sel]
            rough[sel] += 0.025 * (noise(q, 700, 21) - 0.5) + 0.02 * (noise(q, 60, 22) - 0.5)

            if kind == "paint":
                c = to_srgb(albedo[sel])
                sat = (c.max(1) - c.min(1)) / np.maximum(c.max(1), 1e-3)
                metal[sel] = np.clip(metal[sel] * np.clip(sat * 1.4, 0.15, 1.0) + 0.12 * (noise(q, 1400, 23) - 0.5) * sat, 0, 1)

    sel = kinds == ORDER.index("lens")

    if sel.any():
        lum = albedo[sel] @ np.array((0.2126, 0.7152, 0.0722))
        grey = lum[:, None] + (albedo[sel] - lum[:, None]) * np.where(lum < 0.05, 0.4, 1.0)[:, None]
        albedo[sel] = np.clip(grey * 1.6 + 0.01, 0, 0.9)

    for axle, radius in axles:
        dy = p[:, 1] - axle[1]
        dz = p[:, 2] - axle[2]
        r = np.hypot(dy, dz)
        side = np.abs(normals[:, 0]) > 0.6
        tyre = (kinds == ORDER.index("rubber")) & (r < radius * 1.04) & (r > radius * 0.6) & side

        if tyre.any():
            ring = (1 - smooth(0.0015, 0.003, np.abs(r - radius * 0.87))) + 0.7 * (1 - smooth(0.001, 0.002, np.abs(r - radius * 0.935)))
            bead = smooth(radius * 0.8, radius * 0.76, r)
            v[tyre] *= (1 + 0.45 * ring[tyre]) * (1 - 0.3 * bead[tyre])
            rough[tyre] = np.clip(rough[tyre] - 0.12 - 0.15 * ring[tyre], 0.3, 1)

        disc = (kinds == ORDER.index("disc")) & (r < radius * 0.95) & side

        if disc.sum() > 50:
            lo_r, hi_r = np.percentile(r[disc], 4), np.percentile(r[disc], 97)
            span = hi_r - lo_r
            ang = np.arctan2(dz, dy)
            hole = np.zeros(len(p), bool)
            size = max(span * 0.055, 0.0025)

            for k, at in enumerate((0.45, 0.62, 0.79)):
                rr = lo_r + span * at
                count = max(12, int(2 * math.pi * rr / (size * 5.5)))
                a = np.mod(ang / (2 * math.pi) * count + k * 0.33, 1)
                hole |= disc & (np.hypot(r - rr, (a - 0.5) * 2 * math.pi * rr / count) < size)

            v[disc] *= 1 + 0.06 * np.sin(r[disc] * 1100)
            albedo[hole] = 0.012
            rough[hole] = 0.9
            metal[hole] = 0.0
            print("DISC holes", int(hole.sum()), "of", int(disc.sum()), round(float(lo_r), 3), round(float(hi_r), 3))

    albedo *= v[:, None]
    albedo *= (1 - 0.55 * groove)[:, None]
    grad = np.stack([heights[:, 0], heights[:, 2], -heights[:, 1]], -1)
    grad -= (grad * normals).sum(1)[:, None] * normals
    normals = normals - grad
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-6)
    wheel = np.zeros(len(p), bool)

    for axle, radius in axles:
        wheel |= np.hypot(p[:, 1] - axle[1], p[:, 2] - axle[2]) < radius * 1.02

    dust = smooth(0.42, 0.03, p[:, 2]) * smooth(0.3, 0.75, noise(p, 7, 16) * 0.6 + noise(p, 31, 17) * 0.4) * np.where(wheel, 0.25, 1.0)
    glassy = (kinds == ORDER.index("glass")) | (kinds == ORDER.index("lens"))
    dust[glassy] = 0
    albedo = albedo + (np.array((0.16, 0.115, 0.07)) - albedo) * (0.16 * dust)[:, None]
    rough = rough + 0.2 * dust
    strength = cfg.get("ao", 0.7) * (1 - 0.4 * np.clip(metal, 0, 1))
    shade = 1 - strength * (1 - np.power(occl, 1.15))
    albedo *= shade[:, None]
    shown = to_srgb(albedo)
    hard = smooth(0.08, 0.55, sharp) * smooth(0.45, 0.85, occl) * np.where(glassy | (kinds == ORDER.index("rubber")), 0.2, 1.0) * (0.2 if cfg.get("ao", 0.7) < 0.5 else 1.0)
    metallic = np.clip(metal, 0, 1)
    shown = shown + (hard * (0.07 + 0.08 * metallic))[:, None] * (0.35 + 0.65 * (1 - shown))
    rough = rough - 0.06 * hard
    lit = to_srgb(glow)
    shown = 1 - (1 - np.clip(shown, 0, 1)) * (1 - lit)
    peak = shown.max(1)
    shown = np.where((metallic > 0.5)[:, None], shown * np.minimum(1.0, 0.86 / np.maximum(peak, 1e-4))[:, None], shown)
    shown = np.clip(shown, 0, 0.95)
    rough = np.where(kinds == ORDER.index("glass"), 0.0, np.clip(rough, 0.07, 1.0))

    for kind, key in (("paint", "paint_rough"), ("gloss", "gloss_rough")):
        if key in cfg:
            sel = kinds == ORDER.index(kind)
            rough[sel] = np.clip(cfg[key] + (rough[sel] - KINDS[kind][0]) * 0.25, cfg[key] - 0.004, cfg[key] + 0.006)

    if "paint_metal" in cfg:
        metallic[kinds == ORDER.index("paint")] = cfg["paint_metal"]

    if "paint_ao" in cfg:
        sel = np.isin(kinds, [ORDER.index("paint"), ORDER.index("gloss")])
        occl[sel] = np.maximum(occl[sel], cfg["paint_ao"] + (1 - cfg["paint_ao"]) * occl[sel])
    size = mask.shape[0]

    def spread(values):
        out = np.zeros((size, size, values.shape[1]), np.float32)
        out[flat] = values

        return out

    colour_map = fill(spread(shown), mask)
    mat_map = spread(np.stack([rough, metallic, 1 - (1 - occl) * (1 - 0.6 * metallic)], -1))
    nrm_map = spread(normals)

    for _ in range(int(math.log2(size // MAP_SIZE))):
        mat_map, _ = halve(mat_map, mask)
        nrm_map, mask = halve(nrm_map, mask)

    nrm_map /= np.maximum(np.linalg.norm(nrm_map, axis=-1, keepdims=True), 1e-6)
    mat_map = fill(mat_map, mask)
    nrm_map = fill(nrm_map * 0.5 + 0.5, mask)

    return colour_map, mat_map, nrm_map


def save_png(px, path):
    data = (np.clip(px[::-1], 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(data, "RGB").save(path, optimize=True)


def apart(low, shift):
    me = low.data
    part = np.zeros(len(me.polygons), np.int32)
    me.attributes["part"].data.foreach_get("value", part)
    users = [set() for _ in me.vertices]

    for p in me.polygons:
        for v in p.vertices:
            users[v].add(int(part[p.index]))

    if any(len(u) > 1 for u in users):
        bm = bmesh.new()
        bm.from_mesh(me)
        layer = bm.faces.layers.int.get("part")
        seams = [e for e in bm.edges if len({f[layer] for f in e.link_faces}) > 1]
        bmesh.ops.split_edges(bm, edges=seams)
        bm.to_mesh(me)
        bm.free()
        part = np.zeros(len(me.polygons), np.int32)
        me.attributes["part"].data.foreach_get("value", part)

    owner = np.zeros(len(me.vertices), np.int32)

    for p in me.polygons:
        owner[list(p.vertices)] = part[p.index]

    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    co[:, 0] += np.where(owner == 1, shift, 0) - np.where(owner == 2, shift, 0)
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def bake(name, scene, low, out, axles, high=None):
    cfg = BIKES[name]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = int(os.environ.get("BAKE_THREADS", "8"))
    mats = list(low.data.materials)
    source = "UVMap"
    info = prepare(mats, source)

    for layer in low.data.uv_layers:
        layer.active_render = layer.name == source

    low.data.uv_layers.active = low.data.uv_layers["Atlas"]

    world = bpy.data.worlds.new("bikebake")
    scene.world = world
    world.use_nodes = True
    mesh = bpy.data.meshes.new("ground")
    mesh.from_pydata([(-3, -3, -0.004), (3, -3, -0.004), (3, 3, -0.004), (-3, 3, -0.004)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("ground", mesh)
    scene.collection.objects.link(ground)
    ground.hide_render = True
    baker = Baker(scene, low, ground, info)
    apart(low, PARK)

    if high is not None:
        apart(high, PARK)

    ids = [(m.name, look_of(cfg, m.name)) for m in baker.mats]
    index = {m.name: i for i, m in enumerate(baker.mats)}
    print("MATS", [(n, r[0]) for n, r in ids])

    def base(nt, em, b, m):
        input_value(nt, b.inputs["Base Color"], em.inputs["Color"])

    def surf(nt, em, b, m):
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        input_value(nt, b.inputs["Roughness"], comb.inputs[0])
        input_value(nt, b.inputs["Metallic"], comb.inputs[1])
        comb.inputs[2].default_value = index[m.name] / 255
        nt.links.new(comb.outputs[0], em.inputs["Color"])

    def emis(nt, em, b, m):
        socket = b.inputs["Emission Color"]
        strength = b.inputs["Emission Strength"].default_value
        linked = bool(socket.links)

        if linked:
            input_value(nt, socket, em.inputs["Color"])
            em.inputs["Strength"].default_value = min(1.0, strength)
        elif strength > 0 and max(socket.default_value[:3]) > 0:
            em.inputs["Color"].default_value = socket.default_value
            em.inputs["Strength"].default_value = min(0.6, strength)
        else:
            em.inputs["Color"].default_value = (0, 0, 0, 1)

    def position(nt, em, b, m):
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        packed = nt.nodes.new("ShaderNodeVectorMath")
        packed.operation = "MULTIPLY_ADD"
        nt.links.new(geo.outputs["Position"], packed.inputs[0])
        packed.inputs[1].default_value = (0.2, 0.2, 0.2)
        packed.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(packed.outputs[0], em.inputs["Color"])

    def edges(nt, em, b, m):
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        bevel = nt.nodes.new("ShaderNodeBevel")
        bevel.samples = 6
        bevel.inputs["Radius"].default_value = 0.007
        diff = nt.nodes.new("ShaderNodeVectorMath")
        diff.operation = "DISTANCE"
        nt.links.new(bevel.outputs["Normal"], diff.inputs[0])
        nt.links.new(geo.outputs["Normal"], diff.inputs[1])
        nt.links.new(diff.outputs["Value"], em.inputs["Color"])

    colour = baker.emit("base", SIZE * 2, 1, base)
    covered = colour[..., 3] > 0.5
    colour, mask = halve(colour[..., :3], covered)
    glow, _ = halve(baker.emit("emis", SIZE * 2, 1, emis)[..., :3], covered)
    surfaces = baker.emit("surf", SIZE, 1, surf)
    spot = baker.emit("pos", SIZE, 1, position)
    sharp = baker.emit("edge", SIZE, 12, edges)

    for m in baker.mats:
        nt = m.node_tree
        b = info[m.name]
        bevel = nt.nodes.new("ShaderNodeBevel")
        bevel.samples = 8
        bevel.inputs["Radius"].default_value = 0.0035

        if b.inputs["Normal"].links:
            nt.links.new(b.inputs["Normal"].links[0].from_socket, bevel.inputs["Normal"])

        nt.links.new(bevel.outputs["Normal"], b.inputs["Normal"])

    nmap = dict(normal_space="OBJECT", normal_r="POS_X", normal_g="POS_Z", normal_b="NEG_Y")
    normal = baker.run("nrm", SIZE, "NORMAL", 12, **nmap)

    if high is not None:
        high.hide_render = False
        img = baker.target("nrm_high", SIZE)
        scene.cycles.samples = 8
        bpy.ops.object.select_all(action="DESELECT")
        high.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        bpy.ops.object.bake(type="NORMAL", margin=8, margin_type="EXTEND", use_clear=True, use_selected_to_active=True, cage_extrusion=float(os.environ.get("HIGH_CAGE", "0.004")), max_ray_distance=float(os.environ.get("HIGH_RAY", "0.02")), **nmap)
        hn = baker.read(img)
        high.hide_render = True
        a = normal[..., :3] * 2 - 1
        b = hn[..., :3] * 2 - 1
        bl = np.linalg.norm(b, axis=-1)
        a /= np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-6)
        b /= np.maximum(bl, 1e-6)[..., None]
        agree = (a * b).sum(-1)
        w = smooth(float(os.environ.get("HIGH_AGREE", "0.94")), float(os.environ.get("HIGH_FULL", "0.99")), agree) * (bl > 0.5) * (hn[..., 3] > 0.5) * (normal[..., 3] > 0.5)
        mixed = a + (b - a) * w[..., None]
        mixed /= np.maximum(np.linalg.norm(mixed, axis=-1, keepdims=True), 1e-6)
        normal[..., :3] = mixed * 0.5 + 0.5
        print("HIGHNRM used", round(float(w[normal[..., 3] > 0.5].mean()), 3), flush=True)
    world.light_settings.distance = 0.16
    occlusion = baker.run("ao", SIZE // 2, "AO", int(os.environ.get("AO_SAMPLES", "96")), grounded=True)
    ao_mask = occlusion[..., 3] > 0.5
    occlusion = fill(occlusion[..., :3], ao_mask)
    occlusion = np.repeat(np.repeat(occlusion, 2, 0), 2, 1)
    soft = occlusion.copy()

    for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
        soft += np.roll(occlusion, step, axis)

    occlusion = soft / 5
    maps = {"base": colour, "emis": glow, "mask": mask}

    for key, px in (("surf", surfaces), ("pos", spot), ("edge", sharp), ("nrm", normal)):
        maps[key] = fill(px[..., :3], px[..., 3] > 0.5)

    maps["ao"] = occlusion
    spots = maps["pos"][..., 0]
    far = np.abs(spots - 0.5) > PARK * 0.1
    spots -= np.where(far, np.sign(spots - 0.5) * PARK * 0.2, 0).astype(np.float32)
    albedo, mat_map, nrm_map = compose(name, cfg, maps, ids, axles)

    if cfg.get("delogo"):
        me_pos, me_uv = [], []
        me = low.data
        me.calc_loop_triangles()

        for t in me.loop_triangles:
            co = np.array([tuple(me.vertices[me.loops[i].vertex_index].co) for i in t.loops])

            if abs(co[:, 0].mean()) > PARK / 2:
                co[:, 0] -= PARK * np.sign(co[:, 0].mean())

            me_pos.append(co)
            me_uv.append([tuple(me.uv_layers["Atlas"].data[i].uv) for i in t.loops])

        np.savez(os.path.join(out, "delogo_mesh.npz"), pos=np.array(me_pos), uv=np.array(me_uv))
        plain = os.path.join(out, "delogo_in.png")
        save_png(albedo, plain)
        subprocess.run([os.environ.get("PYTHON", "/usr/bin/python3"), "-I", os.path.join(here, "bikedelogo.py"), os.path.join(out, "delogo_mesh.npz"), plain, os.path.join(here, cfg["delogo"]), os.path.join(out, "albedo.png")], check=True, env={"PATH": "/usr/bin:/bin"})
    else:
        save_png(albedo, os.path.join(out, "albedo.png"))

    save_png(mat_map, os.path.join(out, "body.mat.png"))
    save_png(nrm_map, os.path.join(out, "body.nrm.png"))
    bpy.data.objects.remove(ground)

    if high is not None:
        bpy.data.objects.remove(high)

    apart(low, -PARK)

    return os.path.join(out, "albedo.png")
