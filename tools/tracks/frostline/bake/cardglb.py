import bpy
import sys
from pathlib import Path

ROOT = Path("/home/siduck/ssd/frostline")
OUT = ROOT / "pack/props"
args = sys.argv[sys.argv.index("--") + 1 :]
name, height = args[0], float(args[1])
bpy.ops.wm.read_factory_settings(use_empty=True)
half = height * 1.02 * 0.25
z0 = -0.01 * height
z1 = z0 + height * 1.02
planes = [
    ((-half, 0, z0), (half, 0, z0), (half, 0, z1), (-half, 0, z1), 0.0, 0.5),
    ((0, half, z0), (0, -half, z0), (0, -half, z1), (0, half, z1), 0.5, 1.0),
]


def build(label, which):
    verts, faces, uvs = [], [], []

    for p in which:
        a, b, c, d, u0, u1 = p
        base = len(verts)
        verts += [a, b, c, d]
        faces.append((base, base + 1, base + 2, base + 3))
        uvs.append([(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
        base = len(verts)
        verts += [a, b, c, d]
        faces.append((base + 3, base + 2, base + 1, base))
        uvs.append([(u0, 1), (u1, 1), (u1, 0), (u0, 0)])

    me = bpy.data.meshes.new(label)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new()

    for f, quad in zip(me.polygons, uvs):
        for li, co in zip(f.loop_indices, quad):
            uv.data[li].uv = co

    for f in me.polygons:
        f.use_smooth = False

    ob = bpy.data.objects.new(label, me)
    bpy.context.collection.objects.link(ob)
    m = bpy.data.materials.new(name + "_card")
    m.use_nodes = True
    m.blend_method = "CLIP" if hasattr(m, "blend_method") else None
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(OUT / f"{name}_albedo.png"))
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(OUT / f"{name}_normal.png"))
    n.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.8
    me.materials.append(m)

    return ob


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

cross = build(name, planes)
bpy.ops.object.select_all(action="DESELECT")
cross.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), use_selection=True, export_format="GLB", export_image_format="AUTO", export_tangents=True)
bpy.data.objects.remove(cross)
board = build(name + "_far", planes[:1])
board.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}_far.glb"), use_selection=True, export_format="GLB", export_image_format="AUTO", export_tangents=True)
print("CARDS", name)
