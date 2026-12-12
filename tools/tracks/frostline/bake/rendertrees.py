import bpy
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path("/home/siduck/ssd/frostline")
OUT = ROOT / "pack/props"
args = sys.argv[sys.argv.index("--") + 1 :]
name, src, pick, snow_amount = args[0], args[1], args[2], float(args[3])
W, H = 512, 1024
VIEWS = [0.0, 90.0]
ONLY = args[4] if len(args) > 4 else ""

bpy.ops.wm.read_factory_settings(use_empty=True)
gl = next((ROOT / "dl/models" / src).glob("*.gltf"))
bpy.ops.import_scene.gltf(filepath=str(gl))

for o in list(bpy.data.objects):
    if o.type != "MESH" or pick not in o.name:
        bpy.data.objects.remove(o)

tree = bpy.data.objects[0]
tree.rotation_mode = "XYZ"
tree.parent = None
tree.location = (0, 0, 0)
tree.rotation_euler = (0, 0, 0)
bpy.context.view_layer.update()
co = np.empty(len(tree.data.vertices) * 3, np.float32)
tree.data.vertices.foreach_get("co", co)
pts = co.reshape(-1, 3)
lo, hi = pts.min(0), pts.max(0)
tree.location = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])
height = float(hi[2] - lo[2])
radius = float(max(hi[0] - lo[0], hi[1] - lo[1]) / 2)
print("TREE", name, "height", height, "radius", radius, flush=True)


def node(nt, kind):
    return nt.nodes.new(kind)


def prep(mat, mode):
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")

    if "orig_base" not in mat:
        bc = bsdf.inputs["Base Color"]
        mat["orig_base"] = 1
        base = bc.links[0].from_socket if bc.links else None
        alpha = bsdf.inputs["Alpha"].links[0].from_socket if bsdf.inputs["Alpha"].links else None
        geo = node(nt, "ShaderNodeNewGeometry")
        sep = node(nt, "ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
        noise = node(nt, "ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.7
        noise.inputs["Detail"].default_value = 4.0
        add = node(nt, "ShaderNodeMath")
        add.operation = "MULTIPLY_ADD"
        nt.links.new(noise.outputs["Fac"], add.inputs[0])
        add.inputs[1].default_value = 0.7
        nt.links.new(sep.outputs["Z"], add.inputs[2])
        rng = node(nt, "ShaderNodeMapRange")
        rng.interpolation_type = "SMOOTHSTEP"
        rng.inputs["From Min"].default_value = 1.05 - snow_amount * 0.5
        rng.inputs["From Max"].default_value = 1.25 - snow_amount * 0.4
        nt.links.new(add.outputs[0], rng.inputs["Value"])
        hsv = node(nt, "ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = 1.15
        hsv.inputs["Value"].default_value = 0.62

        if base:
            nt.links.new(base, hsv.inputs["Color"])
        else:
            hsv.inputs["Color"].default_value = bc.default_value

        mix = node(nt, "ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.name = "snowmix"
        nt.links.new(rng.outputs["Result"], mix.inputs["Factor"])
        nt.links.new(hsv.outputs["Color"], mix.inputs["A"])
        mix.inputs["B"].default_value = (0.82, 0.87, 0.95, 1)
        emit = node(nt, "ShaderNodeEmission")
        emit.name = "e_albedo"
        nt.links.new(mix.outputs["Result"], emit.inputs["Color"])
        ao = node(nt, "ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = 0.8
        ao.samples = 16
        e_ao = node(nt, "ShaderNodeEmission")
        e_ao.name = "e_ao"
        nt.links.new(ao.outputs["AO"], e_ao.inputs["Color"])
        cam = node(nt, "ShaderNodeVectorTransform")
        cam.vector_type = "NORMAL"
        cam.convert_from = "WORLD"
        cam.convert_to = "CAMERA"
        nt.links.new(geo.outputs["Normal"], cam.inputs["Vector"])
        sepc = node(nt, "ShaderNodeSeparateXYZ")
        nt.links.new(cam.outputs["Vector"], sepc.inputs["Vector"])
        comb = node(nt, "ShaderNodeCombineXYZ")
        nt.links.new(sepc.outputs["X"], comb.inputs["X"])
        nt.links.new(sepc.outputs["Y"], comb.inputs["Y"])
        neg = node(nt, "ShaderNodeMath")
        neg.operation = "MULTIPLY"
        neg.inputs[1].default_value = -1.0
        nt.links.new(sepc.outputs["Z"], neg.inputs[0])
        nt.links.new(neg.outputs[0], comb.inputs["Z"])
        sc_ = node(nt, "ShaderNodeVectorMath")
        sc_.operation = "MULTIPLY_ADD"
        nt.links.new(comb.outputs["Vector"], sc_.inputs[0])
        sc_.inputs[1].default_value = (0.5, 0.5, 0.5)
        sc_.inputs[2].default_value = (0.5, 0.5, 0.5)
        e_n = node(nt, "ShaderNodeEmission")
        e_n.name = "e_normal"
        nt.links.new(sc_.outputs["Vector"], e_n.inputs["Color"])
        tr = node(nt, "ShaderNodeBsdfTransparent")
        tr.name = "transp"
        mixs = node(nt, "ShaderNodeMixShader")
        mixs.name = "alphamix"

        if alpha:
            nt.links.new(alpha, mixs.inputs[0])
        else:
            mixs.inputs[0].default_value = 1.0

        nt.links.new(tr.outputs[0], mixs.inputs[1])
        nt.links.new(mixs.outputs[0], out.inputs["Surface"])

    nt.links.new(nt.nodes[f"e_{mode}"].outputs[0], nt.nodes["alphamix"].inputs[2])


sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.use_denoising = False
sc.cycles.max_bounces = 0
sc.cycles.transparent_max_bounces = 24
sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x = W
sc.render.resolution_y = H
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.render.image_settings.color_depth = "16"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = height * 1.02
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (0, -60, height / 2)
cam.rotation_euler = (math.radians(90), 0, 0)
tmp = ROOT / "tmp"
tmp.mkdir(exist_ok=True)
mats = {m for m in tree.data.materials if m}

for vi, az in enumerate(VIEWS):
    tree.rotation_euler = (0, 0, math.radians(az))

    for mode, spp in (("albedo", 8), ("normal", 8), ("ao", 32)):
        if ONLY and f"{vi}_{mode}" not in ONLY.split(","):
            continue

        for m in mats:
            prep(m, mode)

        sc.cycles.samples = spp
        sc.render.filepath = str(tmp / f"{name}_{vi}_{mode}.png")
        bpy.ops.render.render(write_still=True)
        print("VIEW", vi, mode, flush=True)

(OUT / f"{name}_card.txt").write_text(f"height {height:.3f}\nradius {radius:.3f}\nwidth {height * 1.02 * W / H:.3f}\n")
