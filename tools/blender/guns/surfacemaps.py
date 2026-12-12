import json
import os
import struct
import sys

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1 :]
glb, out = args[0], args[1]
bake_size = int(args[2]) if len(args) > 2 else 0
samples = int(os.environ.get("BAKE_SAMPLES", "48"))
reach = [float(r) for r in os.environ.get("BAKE_REACH", "0.012,0.06").split(",") if r]
bevel = float(os.environ.get("BAKE_BEVEL", "0.0018"))

os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
for leftover in list(bpy.data.materials):
    bpy.data.materials.remove(leftover)
bpy.ops.import_scene.gltf(filepath=glb)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = samples
scene.render.bake.margin = 6
scene.render.bake.margin_type = "EXTEND"
if scene.world is None:
    scene.world = bpy.data.worlds.new("w")

meshes = [o for o in scene.objects if o.type == "MESH" and o.data.uv_layers]


def image_of(mat):
    if mat is None or not mat.use_nodes:
        return None
    for node in mat.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image is not None:
            return node.image
    return None


with open(glb, "rb") as f:
    data = f.read()
doc = json.loads(data[20 : 20 + struct.unpack("<I", data[12:16])[0]])
source_of = {}
for m in doc.get("materials", []):
    tex = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")
    if tex is not None and "name" in m:
        source_of[m["name"]] = doc["textures"][tex["index"]]["source"]

groups = {}
for ob in meshes:
    for slot in ob.material_slots:
        img = image_of(slot.material)
        if img is not None:
            key = source_of.get(slot.material.name, source_of.get(slot.material.name.rsplit(".", 1)[0], img.name))
            groups.setdefault(img.name, [img, set(), key])[1].add(ob.name)


def bake_nodes(mat, img):
    nt = mat.node_tree
    target = nt.nodes.new("ShaderNodeTexImage")
    target.image = img
    for n in nt.nodes:
        n.select = False
    target.select = True
    nt.nodes.active = target
    return target


def emission_setup(mat, kind):
    nt = mat.node_tree
    out_node = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    keep = out_node.inputs["Surface"].links[0].from_socket if out_node.inputs["Surface"].links else None
    em = nt.nodes.new("ShaderNodeEmission")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    extra = []
    if kind == "edge":
        bv = nt.nodes.new("ShaderNodeBevel")
        bv.samples = 8
        bv.inputs["Radius"].default_value = bevel
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        nt.links.new(bv.outputs["Normal"], dot.inputs[0])
        nt.links.new(geo.outputs["Normal"], dot.inputs[1])
        nt.links.new(dot.outputs["Value"], em.inputs["Color"])
        extra += [bv, dot]
    elif kind == "pos":
        nt.links.new(geo.outputs["Position"], em.inputs["Color"])
    elif kind == "nrm":
        nt.links.new(geo.outputs["Normal"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out_node.inputs["Surface"])
    return out_node, keep, [em, geo] + extra


def restore(mat, state):
    out_node, keep, made = state
    nt = mat.node_tree
    for n in made:
        nt.nodes.remove(n)
    if keep is not None:
        nt.links.new(keep, out_node.inputs["Surface"])


def run_bake(img_src, names, kind, dist=0.0):
    w, h = img_src.size
    if bake_size:
        w = h = bake_size
    target = bpy.data.images.new(f"bake_{kind}", w, h, alpha=True, float_buffer=True)
    target.generated_color = (0, 0, 0, 0)
    obs = [bpy.data.objects[n] for n in names]
    states = []
    for ob in obs:
        for slot in ob.material_slots:
            if image_of(slot.material) is not img_src:
                continue
            node = bake_nodes(slot.material, target)
            st = emission_setup(slot.material, kind) if kind != "ao" else None
            states.append((slot.material, node, st))
    for o in scene.objects:
        o.select_set(False)
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if kind == "ao":
        scene.world.light_settings.distance = dist
        bpy.ops.object.bake(type="AO", margin=6, use_clear=True)
    else:
        bpy.ops.object.bake(type="EMIT", margin=6, use_clear=True)
    px = np.array(target.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]
    for mat, node, st in states:
        mat.node_tree.nodes.remove(node)
        if st is not None:
            restore(mat, st)
    bpy.data.images.remove(target)
    return px


for name, (img, names, index) in groups.items():
    maps = {}
    for i, d in enumerate(reach):
        maps[f"ao{i}"] = run_bake(img, names, "ao", d)[..., 0]
    edge = run_bake(img, names, "edge")
    maps["edge"] = edge[..., 0]
    pos = run_bake(img, names, "pos")
    maps["pos"] = pos[..., :3]
    maps["valid"] = pos[..., 3]
    maps["nrm"] = run_bake(img, names, "nrm")[..., :3]
    np.savez_compressed(os.path.join(out, f"img{index}.npz"), **{k: v.astype(np.float16) for k, v in maps.items()})
    print("BAKED", name, index, img.size[:], flush=True)
