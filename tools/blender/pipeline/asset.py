import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clean
import common
from common import REPORT, bake_image, coords, decimate, set_active, stage, surface_samples, tri_array, tris, warn

argv = sys.argv[sys.argv.index("--") + 1 :]
NAME, SRC, WORK = argv[:3]
CLASS = os.environ.get("CLASS", "character")
BUDGET = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "classes.json")))[CLASS]
SIZE = float(os.environ.get("SIZE", BUDGET["size"]))
TOTAL = int(os.environ.get("TRIS", BUDGET["tris"]))
TARGETS = (TOTAL, int(TOTAL * BUDGET["lod1"]), int(TOTAL * BUDGET["lod2"]))
NRES = int(os.environ.get("NRES", BUDGET["normal"]))
AORES = int(os.environ.get("AORES", "1024"))
SAMPLES = int(os.environ.get("BAKE_SAMPLES", "4"))
AO_SAMPLES = int(os.environ.get("AO_SAMPLES", "24"))
CULL = os.environ.get("CULL", "1") == "1"
CLEAN = [k for k in os.environ.get("CLEAN", "").split(",") if k]
READY = os.environ.get("READY", "0") == "1"
os.makedirs(WORK, exist_ok=True)

if CLASS == "character":
    import humanoid as layer
else:
    import rigid as layer


def import_source():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    if SRC.lower().endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=SRC)
    else:
        bpy.ops.import_scene.gltf(filepath=SRC)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]

    for o in list(bpy.data.objects):
        if o.type != "MESH":
            for c in o.children:
                mw = c.matrix_world.copy()
                c.parent = None
                c.matrix_world = mw

    for o in meshes:
        o.data = o.data.copy()
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)

    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o)

    set_active(meshes, meshes[0])

    if len(meshes) > 1:
        bpy.ops.object.join()

    ob = bpy.context.view_layer.objects.active
    ob.name = "High"
    lit_unlit(ob)
    textured = any(n.type == "TEX_IMAGE" and n.image and (n.image.packed_file or n.image.has_data or os.path.exists(bpy.path.abspath(n.image.filepath))) for m in ob.data.materials if m and m.use_nodes for n in m.node_tree.nodes)

    if not textured and ob.data.uv_layers:
        textured = sibling_textures(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if os.environ.get("READY", "0") != "1" or os.environ.get("WELD", "0") == "1":
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)

    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(ob.data)
    bm.free()

    for p in ob.data.polygons:
        p.use_smooth = True

    REPORT["source_textured"] = textured

    return ob, textured


def lit_unlit(ob):
    for m in ob.data.materials:
        if not m or not m.use_nodes:
            continue

        nt = m.node_tree

        if any(n.type == "BSDF_PRINCIPLED" for n in nt.nodes):
            continue

        image = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image), None)
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)

        if image is None or out is None:
            continue

        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(image.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        print("UNLIT material", m.name, "relit from", image.image.name, flush=True)


def sibling_textures(ob):
    stem = os.path.splitext(SRC)[0]
    colour = next((stem + e for e in (".png", ".jpg", "_basecolor.png", "_color.png") if os.path.exists(stem + e)), None)

    if not colour:
        return False

    mat = bpy.data.materials.new("source")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(colour)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    normal = stem + "_normal.png"

    if os.path.exists(normal):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(normal)
        ntex.image.colorspace_settings.name = "Non-Color"
        out = ntex.outputs["Color"]

        if os.environ.get("NORMAL_DX", "0") == "1":
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            inv = nt.nodes.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            comb = nt.nodes.new("ShaderNodeCombineColor")
            nt.links.new(out, sep.inputs[0])
            nt.links.new(sep.outputs[1], inv.inputs[1])
            nt.links.new(sep.outputs[0], comb.inputs[0])
            nt.links.new(inv.outputs[0], comb.inputs[1])
            nt.links.new(sep.outputs[2], comb.inputs[2])
            out = comb.outputs[0]

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(out, nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    ob.data.materials.clear()
    ob.data.materials.append(mat)
    print("TEXTURES from files", os.path.basename(colour), "normal", os.path.exists(normal), flush=True)

    return True


def normalise(ob):
    P = coords(ob)
    ext = P.max(0) - P.min(0)

    if CLASS == "character" and ext.argmax() != 2:
        ob.data.transform(Matrix.Rotation(math.pi / 2, 4, "X") if ext.argmax() == 1 else Matrix.Rotation(-math.pi / 2, 4, "Y"))

    P = coords(ob)
    ext = P.max(0) - P.min(0)
    z0 = P[:, 2].min()
    s = SIZE / (ext[2] if CLASS == "character" else ext.max())
    ob.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation((0, 0, -z0)))
    common.HEIGHT = SIZE if CLASS == "character" else float(ext[2] * s)
    S = surface_samples(coords(ob), tri_array(ob), 300000)
    S = layer.orient(ob, S)
    REPORT["normalise"] = {"scale": s, "size": SIZE, "class": CLASS}
    print("NORMALISE scale", round(s, 4), "class", CLASS, flush=True)

    return S


def remove_marked(ob, S, hit):
    if not hit.any():
        return 0

    vox = 0.008
    keys = set(map(tuple, np.floor(S[hit] / vox).astype(int).tolist()))
    near = set()

    for k in keys:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    near.add((k[0] + dx, k[1] + dy, k[2] + dz))

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    dead = [f for f in bm.faces if tuple(np.floor(np.array(f.calc_center_median()) / vox).astype(int).tolist()) in near]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()

    return len(dead)


def cull(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    gold = math.pi * (3 - math.sqrt(5))
    dirs = []

    for i in range(48):
        y = 1 - 2 * (i + 0.5) / 48
        r = math.sqrt(1 - y * y)
        dirs.append(Vector((math.cos(gold * i) * r, math.sin(gold * i) * r, y)))

    depth = 0.012 * common.HEIGHT
    dead = []

    for f in bm.faces:
        a, b, c = [v.co for v in f.verts]
        n = f.normal
        seen = False

        for p in ((a + b + c) / 3, a * 0.6 + b * 0.2 + c * 0.2, a * 0.2 + b * 0.6 + c * 0.2, a * 0.2 + b * 0.2 + c * 0.6):
            for s in (1, -1):
                for d in dirs:
                    if d.dot(n) * s > 0.05 and tree.ray_cast(p + n * s * 0.0008, d, 4.0)[0] is None:
                        seen = True
                        break

                if seen:
                    break

            if seen:
                break

        if not seen:
            hit = tree.ray_cast(f.calc_center_median() + n * 0.0008, n, 1.0)

            if hit[0] is None or hit[3] > depth:
                dead.append(f)

    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    REPORT["culled_faces"] = len(dead)
    print("CULL hidden faces", len(dead), flush=True)

    return len(dead)


def unwrap(ob):
    set_active([ob], ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(float(os.environ.get("UV_ANGLE", "78"))), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, margin_method="FRACTION", margin=0.003, shape_method=os.environ.get("UV_SHAPE", "CONCAVE"))
    bpy.ops.object.mode_set(mode="OBJECT")


def save(img, name):
    img.filepath_raw = os.path.join(WORK, name)
    img.file_format = "PNG"
    img.save()


def bake(high, low, textured):
    H = common.HEIGHT
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = int(os.environ.get("BLENDER_THREADS", "3"))
    sc.render.bake.margin = 8
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_selected_to_active = True
    sc.render.bake.cage_extrusion = float(os.environ.get("CAGE", "0.012")) * H
    sc.render.bake.max_ray_distance = float(os.environ.get("RAY", "0.03")) * H
    mat = bpy.data.materials.new("bake")
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    mat.node_tree.nodes.active = tex
    low.data.materials.clear()
    low.data.materials.append(mat)

    if not textured:
        high.data.materials.clear()
        high.data.materials.append(bpy.data.materials.new("high"))

    set_active([high, low], low)

    if textured:
        for m in high.data.materials:
            if not m or not m.use_nodes:
                continue

            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    for key in ("Metallic", "Transmission Weight", "Coat Weight", "Specular IOR Level"):
                        if key in n.inputs:
                            for link in list(n.inputs[key].links):
                                m.node_tree.links.remove(link)

                            n.inputs[key].default_value = 0.0 if key != "Specular IOR Level" else 0.5

        size = int(os.environ.get("COLOUR_RES", BUDGET["albedo"]))
        cimg = bpy.data.images.new("colour", size, size, alpha=False)
        tex.image = cimg
        sc.cycles.samples = 1
        sc.render.bake.use_pass_direct = False
        sc.render.bake.use_pass_indirect = False
        sc.render.bake.use_pass_color = True
        bpy.ops.object.bake(type="DIFFUSE")
        save(cimg, "source_colour.png")
        stage("bake_colour")

    nimg = bake_image("normal", NRES)
    tex.image = nimg
    sc.cycles.samples = SAMPLES

    try:
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
    except RuntimeError as e:
        print("NORMAL bake retry without source normal maps:", e, flush=True)

        for m in high.data.materials:
            if m and m.use_nodes:
                for n in list(m.node_tree.nodes):
                    if n.type == "NORMAL_MAP":
                        m.node_tree.nodes.remove(n)

        set_active([high, low], low)
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")

    save(nimg, "normal.png")
    stage("bake_normal")
    aimg = bake_image("ao", AORES)
    tex.image = aimg

    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")

    sc.world.light_settings.distance = 0.1 * H
    sc.cycles.samples = AO_SAMPLES
    bpy.ops.object.bake(type="AO")
    save(aimg, "ao.png")
    low.data.materials.clear()
    stage("bake_ao")


def linked_image(socket):
    for link in socket.links:
        node = link.from_node

        if node.type == "TEX_IMAGE":
            return node.image

        for inp in node.inputs:
            found = linked_image(inp)

            if found:
                return found

    return None


def extract_textures(ob):
    colour = normal = None

    for m in ob.data.materials:
        if not m or not m.use_nodes:
            continue

        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                colour = colour or linked_image(n.inputs["Base Color"])
                normal = normal or linked_image(n.inputs["Normal"])

    for img, name in ((colour, "source_colour.png"), (normal, "normal.png")):
        if img is None:
            continue

        cp = img.copy()
        cp.filepath_raw = os.path.join(WORK, name)
        cp.file_format = "PNG"
        cp.save()

    if normal is not None and os.environ.get("NORMAL_DX", "0") == "1":
        path = os.path.join(WORK, "normal.png")
        img = bpy.data.images.load(path)
        px = np.array(img.pixels[:], np.float32).reshape(-1, 4)
        px[:, 1] = 1 - px[:, 1]
        img.pixels.foreach_set(px.ravel())
        img.save()

    print("READY textures colour", colour is not None, "normal", normal is not None, flush=True)

    return colour is not None


def bake_ao_only(low):
    H = common.HEIGHT
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = int(os.environ.get("BLENDER_THREADS", "3"))
    sc.render.bake.margin = 8
    sc.render.bake.use_selected_to_active = False
    mat = bpy.data.materials.new("bake")
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    mat.node_tree.nodes.active = tex
    saved = list(low.data.materials)
    low.data.materials.clear()
    low.data.materials.append(mat)
    set_active([low], low)
    aimg = bake_image("ao", AORES)
    tex.image = aimg

    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")

    sc.world.light_settings.distance = 0.1 * H
    sc.cycles.samples = AO_SAMPLES
    bpy.ops.object.bake(type="AO")
    save(aimg, "ao.png")
    low.data.materials.clear()
    stage("bake_ao")


def export_static(ob, path):
    set_active([ob], ob)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_materials="NONE", export_yup=True, export_skins=False, export_animations=False, export_apply=False)


def main():
    high, textured = import_source()
    REPORT["source_tris"] = tris(high)
    S = normalise(high)

    if CLEAN:
        hit, counts = clean.mark(S, common.HEIGHT, CLEAN)
        removed = remove_marked(high, S, hit)
        REPORT["cleaned"] = {"samples": counts, "faces": removed}
        print("CLEAN", counts, "faces removed", removed, flush=True)
        S = normalise(high)

    np.save(os.path.join(WORK, "samples.npy"), S.astype(np.float32))
    stage("normalise")
    ctx = layer.prepare(S)

    if READY:
        low = high
        low.name = "Low"
        extract_textures(low)

        if CULL:
            cull(low)

        layer.before_unwrap(low, ctx)
        stage("ready_cull")
        bake_ao_only(low)
        export_static(low, os.path.join(WORK, "low_src.glb"))
        out = os.path.join(WORK, "model")
        os.makedirs(out, exist_ok=True)
        lods = layer.build(low, ctx, TARGETS, NAME, out)
        REPORT["lod_tris"] = [tris(o) for o in lods]
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "lods.blend"))
        json.dump(REPORT, open(os.path.join(WORK, "body.json"), "w"), indent=1)
        stage("lods_export")

        return

    low = high.copy()
    low.data = high.data.copy()
    low.name = "Low"
    bpy.context.scene.collection.objects.link(low)
    decimate(low, TARGETS[0])

    if CULL:
        hidden = cull(low)

        if hidden > 0.1 * TARGETS[0]:
            bpy.data.objects.remove(low)
            low = high.copy()
            low.data = high.data.copy()
            low.name = "Low"
            bpy.context.scene.collection.objects.link(low)
            decimate(low, int(TARGETS[0] * TARGETS[0] / max(TARGETS[0] - hidden, 1) * 1.04))
            cull(low)
            decimate(low, TARGETS[0])

    layer.before_unwrap(low, ctx)
    unwrap(low)
    stage("decimate_cull_uv")
    bake(high, low, textured)
    bpy.data.objects.remove(high)
    export_static(low, os.path.join(WORK, "low_src.glb"))
    out = os.path.join(WORK, "model")
    os.makedirs(out, exist_ok=True)
    lods = layer.build(low, ctx, TARGETS, NAME, out)
    REPORT["lod_tris"] = [tris(o) for o in lods]
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "lods.blend"))
    json.dump(REPORT, open(os.path.join(WORK, "body.json"), "w"), indent=1)
    stage("lods_export")


main()
