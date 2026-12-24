import math
import sys

import bpy
import numpy as np


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add(name, v, f):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], f.tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    return ob


def unwrap(source, out):
    clear()
    data = np.load(source)
    ob = add("low", data["v"], data["f"])
    me = ob.data
    chart = data["chart"]
    edges = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("edge_index", edges)
    owner = np.repeat(chart, 3)
    low, high = np.full(len(me.edges), 1 << 30), np.full(len(me.edges), -1)
    np.minimum.at(low, edges, owner)
    np.maximum.at(high, edges, owner)
    me.edges.foreach_set("use_seam", low != high)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", data["uv"].astype(np.float32).ravel())
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    margin = float(data["margin"])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", margin_method="FRACTION", margin=margin, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    np.savez(out, uv=uv.reshape(-1, 3, 2), f=loops.reshape(-1, 3))


def save(folder, name):
    clear()

    for path in sys.argv[sys.argv.index("--") + 4 :]:
        bpy.ops.import_scene.gltf(filepath=path)

    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]

    for i, ob in enumerate(obs):
        ob.location.x += i * ob.dimensions.x * 1.3

    mat = obs[0].data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(f"{folder}/{name}_normal.png")
    img.image.colorspace_settings.name = "Non-Color"
    bump = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(img.outputs[0], bump.inputs["Color"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])

    for ob in obs:
        ob.data.materials[0] = mat

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=f"{folder}/{name}.blend", compress=True)
    print("SIZE", [round(x, 4) for x in obs[0].dimensions], len(obs[0].data.polygons))


args = sys.argv[sys.argv.index("--") + 1 :]

if args[0] == "unwrap":
    unwrap(args[1], args[2])
else:
    save(args[1], args[2])
