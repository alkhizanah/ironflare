import bpy
import bmesh
import math
import sys
from pathlib import Path

ROOT = Path("/home/siduck/ssd/frostline")
OUT = ROOT / "pack/props"
RES = 1024

JOBS = [
    ("rock_boulder", "boulder_01", 2.4, 320, 0.55, False),
    ("rock_slab", "rock_face_01", 6.5, 520, 0.5, False),
    ("rock_crag", "rock_face_02", 4.2, 480, 0.5, False),
    ("rock_cliff", "namaqualand_cliff_01", 16.0, 1000, 0.45, False),
    ("rock_stone", "rock_07", 1.5, 240, 0.6, False),
    ("stump", "tree_stump_01", 1.3, 300, 0.7, True),
    ("log", "dead_tree_trunk", 7.0, 260, 0.7, True),
]

only = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def node(nt, kind, loc=(0, 0)):
    n = nt.nodes.new(kind)
    n.location = loc

    return n


def snow_material(src_mat, wood):
    m = src_mat.copy()
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    base_link = bsdf.inputs["Base Color"].links[0]
    src = base_link.from_socket
    hsv = node(nt, "ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.75 if wood else 0.32
    hsv.inputs["Value"].default_value = 0.9 if wood else 1.05
    nt.links.new(src, hsv.inputs["Color"])
    tint = node(nt, "ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    tint.inputs["B"].default_value = (0.92, 0.95, 1.04, 1) if not wood else (1.0, 0.96, 0.92, 1)
    nt.links.new(hsv.outputs["Color"], tint.inputs["A"])
    geo = node(nt, "ShaderNodeNewGeometry")
    sep = node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    noise = node(nt, "ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 6.0
    add = node(nt, "ShaderNodeMath")
    add.operation = "ADD"
    nt.links.new(sep.outputs["Z"], add.inputs[0])
    sub = node(nt, "ShaderNodeMath")
    sub.operation = "MULTIPLY_ADD"
    nt.links.new(noise.outputs["Fac"], sub.inputs[0])
    sub.inputs[1].default_value = 0.5
    sub.inputs[2].default_value = -0.25
    nt.links.new(sub.outputs[0], add.inputs[1])
    ramp = node(nt, "ShaderNodeMapRange")
    ramp.interpolation_type = "SMOOTHSTEP"
    ramp.inputs["From Min"].default_value = 0.5
    ramp.inputs["From Max"].default_value = 0.72
    nt.links.new(add.outputs[0], ramp.inputs["Value"])
    mix = node(nt, "ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(ramp.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(tint.outputs["Result"], mix.inputs["A"])
    mix.inputs["B"].default_value = (0.80, 0.85, 0.93, 1)
    emit = node(nt, "ShaderNodeEmission")
    nt.links.new(mix.outputs["Result"], emit.inputs["Color"])
    rmix = node(nt, "ShaderNodeMix")
    rmix.data_type = "FLOAT"
    nt.links.new(ramp.outputs["Result"], rmix.inputs["Factor"])
    rough_in = bsdf.inputs["Roughness"]

    if rough_in.links:
        nt.links.new(rough_in.links[0].from_socket, rmix.inputs["A"])
    else:
        rmix.inputs["A"].default_value = rough_in.default_value

    rmix.inputs["B"].default_value = 0.55
    remit = node(nt, "ShaderNodeEmission")
    nt.links.new(rmix.outputs["Result"], remit.inputs["Color"])
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    m["emit_colour"] = emit.name
    m["emit_rough"] = remit.name
    m["out"] = out.name
    m["bsdf"] = bsdf.name

    return m


def route(mat, which):
    nt = mat.node_tree
    out = nt.nodes[mat["out"]]
    src = nt.nodes[mat[which]].outputs[0] if which != "bsdf" else nt.nodes[mat["bsdf"]].outputs[0]
    nt.links.new(src, out.inputs["Surface"])


def bake_image(name, colour):
    img = bpy.data.images.new(name, RES, RES, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if colour else "Non-Color"

    return img


def set_target(low, img):
    mat = low.data.materials[0]
    nt = mat.node_tree

    for n in nt.nodes:
        n.select = False

    t = nt.nodes.get("bake_target") or nt.nodes.new("ShaderNodeTexImage")
    t.name = "bake_target"
    t.image = img
    t.select = True
    nt.nodes.active = t


def run(name, src, size, tris, cage, wood):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    gl = next((ROOT / "dl/models" / src).glob("*.gltf"))
    bpy.ops.import_scene.gltf(filepath=str(gl))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]

    for o in bpy.data.objects:
        if o.type != "MESH":
            bpy.data.objects.remove(o)

    if len(meshes) > 1:
        meshes = [max(meshes, key=lambda o: len(o.data.polygons))]

        for o in list(bpy.data.objects):
            if o not in meshes:
                bpy.data.objects.remove(o)

    high = meshes[0]
    bpy.context.view_layer.objects.active = high
    high.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    dims = high.dimensions
    s = size / max(dims)
    high.scale = (s, s, s)
    bpy.ops.object.transform_apply(scale=True)
    bb = [v.co for v in high.data.vertices]
    minz = min(v.z for v in bb)
    cx = (min(v.x for v in bb) + max(v.x for v in bb)) / 2
    cy = (min(v.y for v in bb) + max(v.y for v in bb)) / 2

    for v in high.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= minz

    high.data.update()
    low = high.copy()
    low.data = high.data.copy()
    low.name = name
    bpy.context.collection.objects.link(low)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = low
    low.select_set(True)
    bm = bmesh.new()
    bm.from_mesh(low.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * 0.0005)
    bm.to_mesh(low.data)
    bm.free()

    while low.data.uv_layers:
        low.data.uv_layers.remove(low.data.uv_layers[0])

    if low.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()

    mod = low.modifiers.new("dec", "DECIMATE")
    mod.ratio = min(1.0, tris / max(1, sum(len(p.vertices) - 2 for p in low.data.polygons)))
    bpy.ops.object.modifier_apply(modifier="dec")
    low.data.materials.clear()
    lm = bpy.data.materials.new(name + "_mat")
    lm.use_nodes = True
    low.data.materials.append(lm)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.006)
    bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()
    hm = snow_material(high.data.materials[0], wood)
    high.data.materials[0] = hm

    for i in range(1, len(high.data.materials)):
        high.data.materials[i] = hm

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 16
    sc.render.bake.use_selected_to_active = True
    sc.render.bake.cage_extrusion = cage * size * 0.08
    sc.render.bake.max_ray_distance = cage * size * 0.2
    sc.render.bake.margin = 8
    bpy.ops.object.select_all(action="DESELECT")
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    imgs = {}

    for key, kind, colour, route_to in (("albedo", "EMIT", True, "emit_colour"), ("rough", "EMIT", False, "emit_rough"), ("normal", "NORMAL", False, "bsdf"), ("ao", "AO", False, "bsdf")):
        route(hm, route_to)
        img = bake_image(f"{name}_{key}", colour)
        set_target(low, img)
        bpy.ops.object.bake(type=kind)
        img.filepath_raw = str(OUT / f"{name}_{key}.png")
        img.file_format = "PNG"
        img.save()
        imgs[key] = img

    alb = imgs["albedo"]
    ao = imgs["ao"]
    px = list(alb.pixels)
    ap = list(ao.pixels)

    for i in range(0, len(px), 4):
        k = 0.45 + 0.55 * ap[i]
        px[i] *= k
        px[i + 1] *= k
        px[i + 2] *= k

    alb.pixels = px
    alb.save()
    nt = lm.node_tree
    nt.nodes.remove(nt.nodes["bake_target"])
    bsdf = nt.nodes["Principled BSDF"]
    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = alb
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    t_r = nt.nodes.new("ShaderNodeTexImage")
    t_r.image = imgs["rough"]
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = imgs["normal"]
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    bpy.data.objects.remove(high)
    bpy.ops.object.select_all(action="DESELECT")
    low.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), use_selection=True, export_format="GLB", export_image_format="JPEG", export_jpeg_quality=90)
    print("BAKED", name, len(low.data.polygons), "faces", tuple(round(d, 2) for d in low.dimensions), flush=True)


for job in JOBS:
    if not only or job[0] in only:
        run(*job)
