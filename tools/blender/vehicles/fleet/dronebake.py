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

import msimp

DRONES = {
    "heavy": {
        "src": "c75dea6e3ae441ac87f292efb17f5bae",
        "forward": (0.0, 1.0),
        "hubs": [(0.317, 0.287), (-0.317, 0.287), (0.317, -0.287), (-0.317, -0.287)],
        "span": 0.75,
        "tris": 10400,
        "prop_tris": 1600,
        "albedo": 2048,
        "maps": 1024,
    },
    "kamikaze": {
        "src": "87f5bbb5b08641b782bc084ddd4082a7",
        "forward": (0.0, -1.0),
        "hubs": [(0.09, 0.088), (-0.09, 0.088), (0.09, -0.088), (-0.09, -0.088)],
        "prop_z": (0.011, 0.045),
        "used_texels": True,
        "span": 0.72,
        "tris": 10400,
        "prop_tris": 1600,
        "albedo": 2048,
        "maps": 1024,
    },
    "lite": {
        "src": "370fa7dd443c409789c9b0a2794a61ac",
        "forward": (0.0, 1.0),
        "discs": "Material.005",
        "drop": ["Material.005"],
        "span": 0.6,
        "tris": 4000,
        "prop_tris": 320,
        "albedo": 1024,
        "maps": 512,
    },
}

args = sys.argv[sys.argv.index("--") + 1 :]
key = args[0]
root = args[1]
dest = args[2]
cfg = DRONES[key]
os.makedirs(dest, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"

gpu_path = os.path.join(here, "..", "..", "gpu.py")
gspec = __import__("importlib.util").util.spec_from_file_location("dfgpu", gpu_path)
dfgpu = __import__("importlib.util").util.module_from_spec(gspec)
gspec.loader.exec_module(dfgpu)
print("GPU", dfgpu.enable(scene) if os.environ.get("GPU", "1") != "0" else False, flush=True)


def world_points(o):
    m = o.matrix_world

    return [m @ v.co for v in o.data.vertices]


def import_source():
    bpy.ops.import_scene.gltf(filepath=os.path.join(root, cfg["src"], "scene.gltf"))
    meshes = [o for o in scene.objects if o.type == "MESH"]
    hubs = []

    for o in meshes:
        names = [s.material.name if s.material else "" for s in o.material_slots]

        if cfg.get("discs") and cfg["discs"] in names:
            pts = world_points(o)
            c = sum(pts, Vector()) / len(pts)
            r = max((Vector((p.x, p.y)) - Vector((c.x, c.y))).length for p in pts)
            hubs.append((c.x, c.y, c.z, r))

        if any(n in cfg.get("drop", []) for n in names) or len(o.data.polygons) == 0:
            bpy.data.objects.remove(o)

    for o in [o for o in scene.objects if o.type != "MESH"]:
        bpy.data.objects.remove(o)

    meshes = [o for o in scene.objects if o.type == "MESH"]

    for o in meshes:
        o.data = o.data.copy()
        o.data.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)

    bpy.ops.object.select_all(action="DESELECT")

    for o in meshes:
        o.select_set(True)

    bpy.context.view_layer.objects.active = meshes[0]

    if len(meshes) > 1:
        bpy.ops.object.join()

    ob = bpy.context.view_layer.objects.active
    ob.name = "drone"

    return ob, hubs


def normalise(ob, hubs):
    co = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    centre = (co.min(0) + co.max(0)) / 2
    fx, fy = cfg["forward"]
    turn = math.atan2(fy, fx) - math.pi / 2
    rot = Matrix.Rotation(-turn, 4, "Z")
    move = Matrix.Translation(-Vector(centre))
    turned = np.array([(rot @ Vector(p))[:] for p in (co - centre)])
    reach = np.abs(turned[:, :2]).max()
    scale = cfg["span"] / 2 / reach
    full = Matrix.Scale(scale, 4) @ rot @ move
    ob.data.transform(full)
    out = []

    for h in hubs:
        p = full @ Vector((h[0], h[1], h[2] if len(h) > 2 else centre[2]))
        out.append((p, h[3] * scale if len(h) > 3 else None))

    print("NORMALISE", key, "scale", round(scale, 5), "turn", round(math.degrees(turn), 2), flush=True)

    return out


def loose_parts(bm):
    seen = set()
    parts = []

    for f in bm.faces:
        if f.index in seen:
            continue

        stack = [f]
        comp = []
        seen.add(f.index)

        while stack:
            g = stack.pop()
            comp.append(g)

            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)

        parts.append(comp)

    return parts


def refine_hubs(ob, hubs):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    span = cfg["span"]
    out = []

    for h, _ in hubs:
        best = None

        for comp in loose_parts(bm):
            vs = np.array([v.co[:] for f in comp for v in f.verts])
            lo, hi = vs.min(0), vs.max(0)
            d = hi - lo
            c = (lo + hi) / 2
            round_part = abs(d[0] - d[1]) < 0.12 * max(d[0], d[1]) and 0.02 * span < max(d[0], d[1]) < 0.12 * span
            near = math.hypot(c[0] - h.x, c[1] - h.y)

            if round_part and near < 0.08 * span and (best is None or near < best[0]):
                best = (near, c)

        out.append(Vector((best[1][0], best[1][1], best[1][2])) if best else h)

    bm.free()

    return out


def mark_props(ob, hubs):
    me = ob.data
    attr = me.attributes.get("prop") or me.attributes.new("prop", "INT", "FACE")
    vals = np.full(len(me.polygons), -1, np.int32)
    flat = [Vector((h.x, h.y)) for h in hubs]
    gaps = [(a - b).length for i, a in enumerate(flat) for b in flat[i + 1 :]]
    radius = 0.5 * min(gaps) * 1.05
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    picks = [[] for _ in hubs]

    for comp in loose_parts(bm):
        vs = np.array([v.co[:] for f in comp for v in f.verts])

        for i, h in enumerate(flat):
            d = np.hypot(vs[:, 0] - h.x, vs[:, 1] - h.y)
            thin = vs[:, 2].max() - vs[:, 2].min() < 0.25 * radius
            band = cfg.get("prop_z")

            if band:
                if d.max() < radius and d.min() < 0.3 * radius and band[0] <= vs[:, 2].min() and vs[:, 2].max() <= band[1]:
                    picks[i].append(([f.index for f in comp], vs))
                    break

                continue

            if d.max() < radius and d.max() > 0.45 * radius and thin:
                picks[i].append(([f.index for f in comp], vs))
                break

    out = []

    for i, h in enumerate(hubs):
        if not picks[i]:
            out.append(h)
            continue

        biggest = max(picks[i], key=lambda p: len(p[0]))
        plane = biggest[1][:, 2].mean()
        keep = [p for p in picks[i] if abs(p[1][:, 2].mean() - plane) < 0.03 * cfg["span"]]

        for faces, _ in keep:
            vals[faces] = i

        if cfg.get("prop_z"):
            every = np.concatenate([p[1] for p in keep])
            xy = every[:, :2]
            reach = np.linalg.norm(xy - xy.mean(0), axis=1)
            tips = xy[reach > 0.8 * reach.max()]
            fit = np.linalg.lstsq(np.c_[2 * tips, np.ones(len(tips))], (tips**2).sum(1), rcond=None)[0]
            out.append(Vector((float(fit[0]), float(fit[1]), float(every[:, 2].min()))))
            continue

        out.append(Vector((h.x, h.y, float(plane))))

    bm.free()
    attr.data.foreach_set("value", vals)
    print("PROPFACES", key, [(int((vals == i).sum())) for i in range(len(hubs))], "radius", round(radius, 4), flush=True)

    return out


def build_props(ob, hubs):
    mat = bpy.data.materials.new("prop_plastic")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.045, 0.04, 0.055, 1)
    b.inputs["Roughness"].default_value = 0.38
    made = []

    for i, (h, r) in enumerate(hubs):
        bm = bmesh.new()
        r = r * 0.95
        steps = 5
        spin = 1 if i % 2 == 0 else -1

        for blade in range(2):
            ring = []

            for s in range(steps + 1):
                t = s / steps
                rad = r * (0.12 + 0.88 * t)
                chord = r * (0.2 - 0.09 * t)
                twist = math.radians(22 - 14 * t) * spin
                thick = r * 0.012
                ang = blade * math.pi
                ca, sa = math.cos(ang), math.sin(ang)
                pts = []

                for u, w in ((-0.5, -1), (0.5, -1), (0.5, 1), (-0.5, 1)):
                    cx = u * chord
                    lift = cx * math.sin(twist) + w * thick
                    run = cx * math.cos(twist)
                    x, y = rad, run
                    pts.append(bm.verts.new((h.x + x * ca - y * sa, h.y + x * sa + y * ca, h.z + lift)))

                ring.append(pts)

            for s in range(steps):
                a, c = ring[s], ring[s + 1]

                for k in range(4):
                    bm.faces.new((a[k], a[(k + 1) % 4], c[(k + 1) % 4], c[k]))

            bm.faces.new(ring[0][::-1])
            bm.faces.new(ring[-1])

        bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r * 0.1, radius2=r * 0.06, depth=r * 0.12, matrix=Matrix.Translation(h + Vector((0, 0, r * 0.05))))
        me = bpy.data.meshes.new(f"prop{i}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        o = bpy.data.objects.new(f"prop{i}", me)
        scene.collection.objects.link(o)
        a = me.attributes.new("prop", "INT", "FACE")
        a.data.foreach_set("value", np.full(len(me.polygons), i, np.int32))
        made.append(o)

    me = ob.data

    if "prop" not in me.attributes:
        me.attributes.new("prop", "INT", "FACE").data.foreach_set("value", np.full(len(me.polygons), -1, np.int32))

    bpy.ops.object.select_all(action="DESELECT")

    for o in made:
        o.select_set(True)

    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()

    return [h for h, _ in hubs]


def atlas(ob):
    me = ob.data
    first = me.uv_layers[0].name if me.uv_layers else None
    uv = me.uv_layers.new(name="atlas")
    me.uv_layers.active = uv

    if first:
        me.uv_layers[first].active_render = True

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0, scale_to_bounds=True)
    bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    for m in me.materials:
        if m is None or not m.use_nodes:
            continue

        nt = m.node_tree

        for n in list(nt.nodes):
            if n.type == "TEX_IMAGE" and not n.inputs["Vector"].links and first:
                um = nt.nodes.new("ShaderNodeUVMap")
                um.uv_map = first
                nt.links.new(um.outputs["UV"], n.inputs["Vector"])

    return first


def principled(m):
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n

    return None


def output_of(m):
    for n in m.node_tree.nodes:
        if n.type == "OUTPUT_MATERIAL" and n.is_active_output:
            return n

    return next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL")


def target(ob, size):
    img = bpy.data.images.new(f"bake{size}", size, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"

    for m in ob.data.materials:
        nt = m.node_tree
        node = nt.nodes.get("df_target") or nt.nodes.new("ShaderNodeTexImage")
        node.name = "df_target"
        node.image = img
        nt.nodes.active = node

    return img


def bake(ob, btype, size, samples, **kw):
    img = target(ob, size)
    scene.cycles.samples = samples
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    scene.render.bake.use_selected_to_active = False
    bpy.ops.object.bake(type=btype, margin=16, margin_type="EXTEND", use_clear=True, **kw)
    px = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    print("BAKED", key, btype, size, flush=True)

    return px.reshape(size, size, 4)[..., :3].copy()


def emit_mask(ob):
    keep = {}

    for m in ob.data.materials:
        nt = m.node_tree
        out = output_of(m)
        keep[m.name] = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
        b = principled(m)
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "df_emit"
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        comb.name = "df_comb"

        for slot, name in ((0, "Roughness"), (1, "Metallic")):
            s = b.inputs[name] if b else None

            if s is not None and s.links:
                nt.links.new(s.links[0].from_socket, comb.inputs[slot])
            else:
                comb.inputs[slot].default_value = s.default_value if s is not None else (0.6 if slot == 0 else 0.0)

        nt.links.new(comb.outputs[0], em.inputs["Color"])
        nt.links.new(em.outputs[0], out.inputs["Surface"])

    return keep


def restore(ob, keep):
    for m in ob.data.materials:
        nt = m.node_tree

        for n in list(nt.nodes):
            if n.name in ("df_emit", "df_comb"):
                nt.nodes.remove(n)

        if keep.get(m.name) is not None:
            nt.links.new(keep[m.name], output_of(m).inputs["Surface"])


def half(a, normal=False):
    h, w = a.shape[:2]
    b = a.reshape(h // 2, 2, w // 2, 2, a.shape[2]).mean((1, 3))

    if normal:
        v = b * 2 - 1
        v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-4)
        b = v * 0.5 + 0.5

    return b


def shrink(a, size, normal=False):
    while a.shape[0] > size:
        a = half(a, normal)

    return a


def srgb(c):
    c = np.clip(c, 0, 1)

    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def save(px, path):
    size = px.shape[0]
    img = bpy.data.images.new(os.path.basename(path), size, size, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    out = np.ones((size, size, 4), np.float32)
    out[..., :3] = np.clip(px, 0, 1)
    img.pixels.foreach_set(out.ravel())
    img.update()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print("WROTE", path, flush=True)


def bake_all(ob):
    big = cfg["albedo"] * 2
    small = cfg["maps"] * 2
    albedo = bake(ob, "DIFFUSE", big, 4, pass_filter={"COLOR"})
    nrm = bake(ob, "NORMAL", small, 4, normal_space="OBJECT", normal_r="POS_X", normal_g="POS_Z", normal_b="NEG_Y")
    keep = emit_mask(ob)
    gloss = bake(ob, "EMIT", small, 4)
    restore(ob, keep)
    world = bpy.data.worlds.new("aoworld")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    world.light_settings.distance = cfg["span"] * 0.08
    ao = bake(ob, "AO", small, 64)[..., 0]
    mask = np.stack([np.clip(gloss[..., 0], 0.06, 1), gloss[..., 1], np.clip(ao, 0, 1)], -1)
    paths = {
        "albedo": os.path.join(dest, "albedo.png"),
        "nrm": os.path.join(dest, "body.nrm.png"),
        "mat": os.path.join(dest, "body.mat.png"),
    }
    save(srgb(shrink(albedo, cfg["albedo"])), paths["albedo"])
    save(shrink(nrm, cfg["maps"], True), paths["nrm"])
    save(shrink(mask, cfg["maps"]), paths["mat"])

    return paths


def finish_material(ob, albedo_path):
    m = bpy.data.materials.new("drone")
    m.use_nodes = True
    nt = m.node_tree
    b = principled(m)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(albedo_path)
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.5
    me = ob.data
    me.materials.clear()
    me.materials.append(m)
    me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))

    for layer in [l for l in me.uv_layers if l.name != "atlas"]:
        me.uv_layers.remove(layer)

    me.uv_layers["atlas"].name = "UVMap"

    return m


def split(ob, keep):
    dup = ob.copy()
    dup.data = ob.data.copy()
    scene.collection.objects.link(dup)
    me = dup.data
    vals = np.empty(len(me.polygons), np.int32)
    me.attributes["prop"].data.foreach_get("value", vals)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if vals[f.index] != keep], context="FACES")
    bm.to_mesh(me)
    bm.free()

    return dup


def tri_count(ob):
    ob.data.calc_loop_triangles()

    return len(ob.data.loop_triangles)


def reduce_to(ob, tris):
    have = tri_count(ob)

    if have <= tris:
        return have

    source = ob.data.copy()
    msimp.reduce(ob, [{"name": "all", "tris": tris, "error": 1.0, "options": 0, "protect": True}])
    got = tri_count(ob)

    if got <= tris * 1.05:
        return got

    for protect in (True, False):
        ob.data = source.copy()
        msimp.reduce(ob, [{"name": "all", "tris": tris, "error": 1.0, "options": msimp.PERMISSIVE, "protect": protect}])
        got = tri_count(ob)

        if got <= tris * 1.05:
            break

    return got


def socket_image(sock):
    if not sock.links:
        return None, None

    node = sock.links[0].from_node

    while node.type == "SEPARATE_COLOR" or node.type == "SEPRGB" or node.type == "SEPARATE_RGB":
        if not node.inputs[0].links:
            return None, None

        node = node.inputs[0].links[0].from_node

    if node.type != "TEX_IMAGE" or node.image is None:
        return None, None

    return node.image, sock.links[0].from_socket.name


def channel_mean(image, name):
    w, h = image.size
    px = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    pick = {"Red": 0, "R": 0, "Green": 1, "G": 1, "Blue": 2, "B": 2}.get(name, 0)

    if cfg.get("used_texels"):
        used = px[:, 1] > 0

        if used.any():
            return float(px[used, pick].mean())

    return float(px[:, pick].mean())


def faithful_materials(ob):
    for m in {s.material for s in ob.material_slots if s.material}:
        if not m.use_nodes:
            continue

        b = principled(m)

        if b is None:
            continue

        nt = m.node_tree
        rough = b.inputs["Roughness"].default_value
        metal = b.inputs["Metallic"].default_value

        for key, sock in (("Roughness", b.inputs["Roughness"]), ("Metallic", b.inputs["Metallic"])):
            image, name = socket_image(sock)

            if image is None:
                continue

            mean = channel_mean(image, name)

            if key == "Roughness":
                rough = mean
            else:
                metal = mean

            for link in list(sock.links):
                nt.links.remove(link)

        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        m["sourceRoughness"] = round(rough, 4)
        m["sourceMetallic"] = round(metal, 4)

        for name in ("Specular IOR Level", "Specular Tint", "Specular"):
            if name in b.inputs:
                for link in list(b.inputs[name].links):
                    nt.links.remove(link)

        glow = b.inputs.get("Emission Color") or b.inputs.get("Emission")
        power = b.inputs.get("Emission Strength")

        if glow is not None and not glow.links and not b.inputs["Base Color"].links:
            c = glow.default_value

            if max(c[0], c[1], c[2]) > 0.05 and (power is None or power.default_value > 0):
                b.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1)

        for n in nt.nodes:
            if n.type == "TEX_IMAGE" and n.image is not None and max(n.image.size) > 2048:
                n.image.scale(2048, 2048)

        print("SURFACE", m.name, round(rough, 3), round(metal, 3), flush=True)


def export(ob, path, materials, images="AUTO", extras=False):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    for a in [a for a in ob.data.attributes if a.name == "prop"]:
        ob.data.attributes.remove(a)

    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_materials=materials,
        export_vertex_color="NONE",
        export_attributes=False,
        export_image_format=images,
        export_yup=True,
        export_apply=True,
        export_extras=extras,
    )
    print("EXPORT", path, tri_count(ob), os.path.getsize(path), flush=True)


ob, disc_hubs = import_source()

if cfg.get("discs"):
    placed = normalise(ob, disc_hubs)
    hubs = build_props(ob, placed)
else:
    placed = normalise(ob, [(h[0], h[1]) for h in cfg["hubs"]])
    hubs = refine_hubs(ob, placed)
    hubs = mark_props(ob, hubs)

ob = bpy.context.view_layer.objects.active if cfg.get("discs") else ob
print("HUBS", key, [tuple(round(x, 4) for x in h) for h in hubs], flush=True)
faithful = os.environ.get("FAITHFUL", "1") != "0"

if faithful:
    faithful_materials(ob)
else:
    atlas(ob)
    paths = bake_all(ob)
    finish_material(ob, paths["albedo"])
body = split(ob, -1)
props = []

for i, h in enumerate(hubs):
    p = split(ob, i)
    p.data.transform(Matrix.Translation(-h))
    props.append(p)

prop_have = sum(tri_count(p) for p in props)
cap = int(os.environ.get("DRONE_CAP", "30000"))
body_have = tri_count(body)
print("SOURCE", key, "body", body_have, "props", prop_have, flush=True)
lod0 = reduce_to(body, max(cap - prop_have, 1000)) if faithful else reduce_to(body, cfg["tris"])
lod1 = body.copy()
lod1.data = body.data.copy()
scene.collection.objects.link(lod1)
lod2 = body.copy()
lod2.data = body.data.copy()
scene.collection.objects.link(lod2)
n1 = reduce_to(lod1, int(lod0 * 0.35))
n2 = reduce_to(lod2, int(lod0 * 0.12))
prop_tris = [tri_count(p) for p in props] if faithful else [reduce_to(p, cfg["prop_tris"] // 4) for p in props]
export(body, os.path.join(dest, "body.glb"), "EXPORT", extras=faithful)
export(lod1, os.path.join(dest, "body.lod1.glb"), "EXPORT" if faithful else "PLACEHOLDER", "NONE" if faithful else "AUTO", faithful)
export(lod2, os.path.join(dest, "body.lod2.glb"), "EXPORT" if faithful else "PLACEHOLDER", "NONE" if faithful else "AUTO", faithful)
bpy.ops.object.select_all(action="DESELECT")

for p in props:
    for a in [a for a in p.data.attributes if a.name == "prop"]:
        p.data.attributes.remove(a)

    p.select_set(True)

bpy.context.view_layer.objects.active = props[0]
bpy.ops.export_scene.gltf(
    filepath=os.path.join(dest, "rotors.glb"),
    export_format="GLB",
    use_selection=True,
    export_texcoords=True,
    export_normals=True,
    export_tangents=False,
    export_materials="EXPORT" if faithful else "PLACEHOLDER",
    export_vertex_color="NONE",
    export_attributes=False,
    export_image_format="NONE" if faithful else "AUTO",
    export_yup=True,
    export_apply=True,
    export_extras=faithful,
)

with open(os.path.join(dest, "rotors.txt"), "w") as f:
    for h in hubs:
        f.write(f"{h.x:.5f} {h.z:.5f} {-h.y:.5f}\n")

json.dump({"lod0": lod0, "lod1": n1, "lod2": n2, "props": prop_tris}, open(os.path.join(dest, "tris.json"), "w"))
print("DONE", key, lod0, n1, n2, prop_tris, flush=True)
