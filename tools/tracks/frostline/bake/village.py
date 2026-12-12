import bpy
import bmesh
import math
import sys
from pathlib import Path

ROOT = Path("/home/siduck/ssd/frostline")
OUT = ROOT / "pack/props"
RES = 1024
only = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def tex_mat(name, tex, scale, tint=(1, 1, 1), emit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    out = nt.nodes["Material Output"]

    if emit:
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = emit
        e.name = "e_albedo"
        b.inputs["Base Color"].default_value = emit
        e2 = nt.nodes.new("ShaderNodeEmission")
        e2.name = "e_emit"
        e2.inputs["Color"].default_value = emit
        e3 = nt.nodes.new("ShaderNodeEmission")
        e3.name = "e_rough"
        e3.inputs["Color"].default_value = (0.08, 0.08, 0.08, 1)
        m["out"] = out.name

        return m

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.inputs["Scale"].default_value = (1 / scale, 1 / scale, 1 / scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    imgs = {}

    for key in ("albedo", "normal", "rough"):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(ROOT / f"pack/tex/{tex}_{key}.png"), check_existing=True)
        t.projection = "BOX"
        t.projection_blend = 0.2
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])

        if key != "albedo":
            t.image.colorspace_settings.name = "Non-Color"

        imgs[key] = t

    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1
    mul.inputs["B"].default_value = (*tint, 1)
    nt.links.new(imgs["albedo"].outputs["Color"], mul.inputs["A"])
    nt.links.new(mul.outputs["Result"], b.inputs["Base Color"])
    nt.links.new(imgs["rough"].outputs["Color"], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(imgs["normal"].outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.name = "e_albedo"
    nt.links.new(mul.outputs["Result"], e.inputs["Color"])
    e2 = nt.nodes.new("ShaderNodeEmission")
    e2.name = "e_emit"
    e2.inputs["Color"].default_value = (0, 0, 0, 1)
    e3 = nt.nodes.new("ShaderNodeEmission")
    e3.name = "e_rough"
    nt.links.new(imgs["rough"].outputs["Color"], e3.inputs["Color"])
    m["out"] = out.name

    return m


def box(bm, x0, y0, z0, x1, y1, z1, mi):
    vs = [bm.verts.new(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

    for f in fs:
        bm.faces.new([vs[i] for i in f]).material_index = mi


def prism(bm, x0, x1, y0, y1, z0, ridge, mi, over=0.0):
    ym = (y0 + y1) / 2
    a = [bm.verts.new(p) for p in ((x0, y0 - over, z0), (x0, y1 + over, z0), (x0, ym, ridge))]
    b = [bm.verts.new(p) for p in ((x1, y0 - over, z0), (x1, y1 + over, z0), (x1, ym, ridge))]
    bm.faces.new([a[0], a[2], a[1]]).material_index = mi
    bm.faces.new([b[0], b[1], b[2]]).material_index = mi


def roof(bm, x0, x1, y0, y1, z0, ridge, thick, mi_roof, mi_snow, over, snow):
    ym = (y0 + y1) / 2

    for side in (-1, 1):
        ye = y0 - over if side < 0 else y1 + over
        drop = (ridge - z0) * over / ((y1 - y0) / 2)
        ze = z0 - drop
        p = [(x0 - over, ye, ze), (x1 + over, ye, ze), (x1 + over, ym, ridge), (x0 - over, ym, ridge)]
        lo = [bm.verts.new(v) for v in p]
        hi = [bm.verts.new((v[0], v[1], v[2] + thick)) for v in p]
        top = [bm.verts.new((v[0], v[1] + (0.06 * -side if i < 2 else 0), v[2] + thick + snow)) for i, v in enumerate(p)]
        order = (lambda q: q) if side > 0 else (lambda q: q[::-1])
        bm.faces.new(order([lo[3], lo[2], lo[1], lo[0]])).material_index = mi_roof
        bm.faces.new(order([lo[0], lo[1], hi[1], hi[0]])).material_index = mi_roof
        bm.faces.new(order([hi[0], hi[1], top[1], top[0]])).material_index = mi_snow
        bm.faces.new(order([top[0], top[1], top[2], top[3]])).material_index = mi_snow
        bm.faces.new(order([lo[1], lo[2], top[2], top[1]])[::-1]).material_index = mi_snow
        bm.faces.new(order([lo[0], top[0], top[3], lo[3]])[::-1]).material_index = mi_snow


def window(bm, cx, y, cz, w, h, normal_y, mi_frame, mi_glass):
    d = 0.12 * normal_y
    box(bm, cx - w / 2 - 0.1, y, cz - h / 2 - 0.12, cx + w / 2 + 0.1, y + d, cz + h / 2 + 0.1, mi_frame)
    g = [bm.verts.new(p) for p in ((cx - w / 2, y + d * 1.05, cz - h / 2), (cx + w / 2, y + d * 1.05, cz - h / 2), (cx + w / 2, y + d * 1.05, cz + h / 2), (cx - w / 2, y + d * 1.05, cz + h / 2))]
    f = bm.faces.new(g if normal_y < 0 else g[::-1])
    f.material_index = mi_glass
    box(bm, cx - 0.03, y + d * 1.06, cz - h / 2, cx + 0.03, y + d * 1.4, cz + h / 2, mi_frame)


def window_x(bm, x, cy, cz, w, h, normal_x, mi_frame, mi_glass):
    d = 0.12 * normal_x
    box(bm, min(x, x + d), cy - w / 2 - 0.1, cz - h / 2 - 0.12, max(x, x + d), cy + w / 2 + 0.1, cz + h / 2 + 0.1, mi_frame)
    g = [bm.verts.new(p) for p in ((x + d * 1.05, cy - w / 2, cz - h / 2), (x + d * 1.05, cy + w / 2, cz - h / 2), (x + d * 1.05, cy + w / 2, cz + h / 2), (x + d * 1.05, cy - w / 2, cz + h / 2))]
    f = bm.faces.new(g[::-1] if normal_x < 0 else g)
    f.material_index = mi_glass


def chalet(name, L, D, floors, glow):
    bm = bmesh.new()
    H = floors * 2.8
    box(bm, -L / 2, -D / 2, -0.4, L / 2, D / 2, 0.9, 0)
    box(bm, -L / 2 + 0.05, -D / 2 + 0.05, 0.9, L / 2 - 0.05, D / 2 - 0.05, H, 1)
    ridge = H + D * 0.42
    prism(bm, -L / 2 + 0.05, L / 2 - 0.05, -D / 2 + 0.05, D / 2 - 0.05, H, ridge, 1)
    roof(bm, -L / 2, L / 2, -D / 2, D / 2, H, ridge + 0.05, 0.18, 2, 3, 0.7, 0.32)
    box(bm, L / 2 - 1.6, -0.4, ridge - 1.4, L / 2 - 0.9, 0.3, ridge + 1.2, 0)
    box(bm, L / 2 - 1.7, -0.5, ridge + 1.2, L / 2 - 0.8, 0.4, ridge + 1.45, 3)
    n = max(2, int(L / 2.4))

    for f in range(floors):
        z = 0.9 + 1.5 + f * 2.8

        for i in range(n):
            cx = -L / 2 + (i + 0.5) * L / n

            if f == 0 and i == n // 2:
                box(bm, cx - 0.55, -D / 2 - 0.1, 0.9, cx + 0.55, -D / 2 + 0.05, 3.0, 5)
                continue

            window(bm, cx, -D / 2 + 0.05, z, 0.9, 1.15, -1, 5, 4 if (i + f) % 3 != 2 or glow else 6)
            window(bm, cx, D / 2 - 0.05, z, 0.9, 1.15, 1, 5, 4 if (i + f) % 2 == 0 else 6)

        for j in (-1, 1):
            window_x(bm, j * (L / 2 - 0.05), 0, z, 0.9, 1.15, j, 5, 4 if f == 0 else 6)

    if floors > 1:
        z = 0.9 + 2.8
        box(bm, -L / 2 + 0.6, -D / 2 - 1.3, z - 0.15, L / 2 - 0.6, -D / 2 + 0.05, z + 0.05, 5)
        box(bm, -L / 2 + 0.6, -D / 2 - 1.3, z + 0.05, L / 2 - 0.6, -D / 2 - 1.18, z + 1.0, 5)
        box(bm, -L / 2 + 0.6, -D / 2 - 1.3, z + 0.05, L / 2 - 0.6, -D / 2 - 1.0, z + 0.2, 3)
        box(bm, -L / 2 + 0.7, -D / 2 - 1.35, z + 1.0, L / 2 - 0.7, -D / 2 - 1.05, z + 1.14, 3)

    box(bm, -L / 2 - 0.6, -D / 2 - 0.9, -0.3, -L / 2 + 0.3, D / 2 + 0.9, 0.55, 3)
    box(bm, L / 2 + 0.2, D / 2 - 2.2, -0.3, L / 2 + 1.3, D / 2 - 0.4, 1.25, 7)
    box(bm, L / 2 + 0.15, D / 2 - 2.25, 1.25, L / 2 + 1.35, D / 2 - 0.35, 1.45, 3)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    mats = [tex_mat("stone", "rock", 1.6), tex_mat("planks", "planks", 2.2), tex_mat("roof", "planks_dark", 1.4), tex_mat("snowm", "snow", 2.5), tex_mat("glow", None, 1, emit=(1.0, 0.66, 0.32, 1)), tex_mat("trim", "planks_dark", 1.0, (1.1, 1.1, 1.1)), tex_mat("dark", None, 1, emit=(0.05, 0.07, 0.1, 1)), tex_mat("wood", "bark", 0.8)]
    mats[6].node_tree.nodes["e_emit"].inputs["Color"].default_value = (0, 0, 0, 1)
    mats[6].node_tree.nodes["e_rough"].inputs["Color"].default_value = (0.05, 0.05, 0.05, 1)

    for m in mats:
        me.materials.append(m)

    return ob


def route(ob, which):
    for m in ob.data.materials:
        nt = m.node_tree
        nt.links.new(nt.nodes[which].outputs[0], nt.nodes[m["out"]].inputs["Surface"])


def bake(ob, name):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    uv = ob.data.uv_layers.new(name="bake")
    ob.data.uv_layers.active = uv
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=0.004)
    bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.bake.use_selected_to_active = False
    sc.render.bake.margin = 6
    imgs = {}

    for key, kind, node in (("albedo", "EMIT", "e_albedo"), ("emit", "EMIT", "e_emit"), ("rough", "EMIT", "e_rough"), ("normal", "NORMAL", None), ("ao", "AO", None)):
        img = bpy.data.images.new(f"{name}_{key}", RES, RES)
        img.colorspace_settings.name = "sRGB" if key in ("albedo", "emit") else "Non-Color"

        for m in ob.data.materials:
            nt = m.node_tree

            if node:
                nt.links.new(nt.nodes[node].outputs[0], nt.nodes[m["out"]].inputs["Surface"])
            else:
                nt.links.new(nt.nodes["Principled BSDF"].outputs[0], nt.nodes[m["out"]].inputs["Surface"])

            t = nt.nodes.get("bake_t") or nt.nodes.new("ShaderNodeTexImage")
            t.name = "bake_t"
            t.image = img
            uvn = nt.nodes.get("bake_uv") or nt.nodes.new("ShaderNodeUVMap")
            uvn.name = "bake_uv"
            uvn.uv_map = "bake"
            nt.links.new(uvn.outputs["UV"], t.inputs["Vector"])

            for n2 in nt.nodes:
                n2.select = False

            t.select = True
            nt.nodes.active = t

        bpy.ops.object.bake(type=kind)
        img.filepath_raw = str(OUT / f"{name}_{key}.png")
        img.file_format = "PNG"
        img.save()
        imgs[key] = img

    px = list(imgs["albedo"].pixels)
    ap = list(imgs["ao"].pixels)
    ep = list(imgs["emit"].pixels)

    for i in range(0, len(px), 4):
        k = 1.0 if ep[i] > 0.3 else 0.4 + 0.6 * ap[i]
        px[i] *= k
        px[i + 1] *= k
        px[i + 2] *= k

    imgs["albedo"].pixels = px
    imgs["albedo"].save()
    me = ob.data

    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[0])

    me.materials.clear()
    m = bpy.data.materials.new(name + "_mat")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]

    def img_node(img, sock, nonc=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img

        return t

    t = img_node(imgs["albedo"], None)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    r = img_node(imgs["rough"], None)
    nt.links.new(r.outputs["Color"], b.inputs["Roughness"])
    n = img_node(imgs["normal"], None)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    e = img_node(imgs["emit"], None)
    nt.links.new(e.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.0
    me.materials.append(m)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), use_selection=True, export_format="GLB", export_image_format="JPEG", export_jpeg_quality=90)
    print("BUILT", name, sum(len(p.vertices) - 2 for p in me.polygons), "tris", flush=True)


JOBS = [("chalet_big", 12.0, 8.0, 2, True), ("chalet_small", 8.0, 6.5, 1, True), ("cabin", 6.0, 5.0, 1, False)]

for job in JOBS:
    if only and job[0] not in only:
        continue

    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = chalet(job[0], job[1], job[2], job[3], job[4])
    bake(ob, job[0])
