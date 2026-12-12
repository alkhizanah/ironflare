import json
import sys
from pathlib import Path

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
npz, out_dir = Path(argv[0]), Path(argv[1])
x0, z0, x1, z1, px, tile = [float(v) for v in argv[2:8]]
tile = int(tile)
meta = json.loads(npz.with_suffix(".json").read_text())
data = np.load(npz)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
materials = []

for i, path in enumerate(meta["textures"]):
    m = bpy.data.materials.new(f"m{i}")
    m.use_nodes = True
    nodes = m.node_tree.nodes
    nodes.clear()
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path)
    tex.interpolation = "Cubic"
    emit = nodes.new("ShaderNodeEmission")
    out = nodes.new("ShaderNodeOutputMaterial")
    m.node_tree.links.new(tex.outputs["Color"], emit.inputs["Color"])
    m.node_tree.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    materials.append(m)

for i in range(meta["parts"]):
    pos = data[f"pos{i}"]
    idx = data[f"idx{i}"]
    uv = data[f"uv{i}"]
    verts = np.stack([pos[:, 0], -pos[:, 2], pos[:, 1]], 1)
    mesh = bpy.data.meshes.new(f"p{i}")
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", verts.ravel())
    mesh.loops.add(idx.size)
    mesh.loops.foreach_set("vertex_index", idx.ravel().astype(np.int32))
    mesh.polygons.add(len(idx))
    mesh.polygons.foreach_set("loop_start", np.arange(0, idx.size, 3, dtype=np.int32))
    mesh.polygons.foreach_set("loop_total", np.full(len(idx), 3, dtype=np.int32))
    layer = mesh.uv_layers.new(name="UV")
    loop_uv = uv[idx.ravel()].copy()
    loop_uv[:, 1] = 1 - loop_uv[:, 1]
    layer.data.foreach_set("uv", loop_uv.ravel())
    mesh.update()
    mesh.materials.append(materials[int(data[f"mat{i}"][0])])
    obj = bpy.data.objects.new(f"p{i}", mesh)
    scene.collection.objects.link(obj)

scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 16
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.render.film_transparent = True
scene.render.resolution_x = tile
scene.render.resolution_y = tile
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
world = bpy.data.worlds.new("w")
scene.world = world
cam_data = bpy.data.cameras.new("cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = tile * px
cam_data.clip_start = 1
cam_data.clip_end = 2000
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
span = tile * px
nx = int(np.ceil((x1 - x0) / span))
nz = int(np.ceil((z1 - z0) / span))
out_dir.mkdir(parents=True, exist_ok=True)

for tz in range(nz):
    for tx in range(nx):
        target = out_dir / f"tile_{tz}_{tx}.png"

        if target.exists():
            continue

        cx = x0 + (tx + 0.5) * span
        cz = z0 + (tz + 0.5) * span
        cam.location = (cx, -cz, 900)
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)

(out_dir / "tiles.json").write_text(json.dumps({"x0": x0, "z0": z0, "px": px, "tile": tile, "nx": nx, "nz": nz}))
