"""Prepare packed Low baselines from the game's IFM1 captures. No rendering.

From the repository root, run Blender with -b -P tools/blender/assets/rebuild323/before.py
-- 002 003 106 213. Each ID is explicit so earlier comparisons stay intact.
"""
import json
import os
import struct
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(os.environ.get("IRONFLARE_REVIEW", Path.home() / "ssd/ironflare/rebuild323"))
SPECS = json.loads((ROOT / "spec.json").read_text())
CAPTURES = Path("zig-out/environment-review/edits323/meshes/0")
ASSETS = Path("src/client/assets").resolve()


def atlas(asset, material):
    # propart.zig: leafCards/plantMaterials take precedence over kitAtlas.
    if material.get("name") == "plants":
        return "frontier_sage.png" if asset == "frontier/sage" else "plants.png"
    if asset == 'battle/palm' and material.get('name') == 'bark':
        return None
    if asset.startswith("construction/"):
        if asset.startswith('construction/box_') or Path(asset).name in ('hoarding', 'barrier', 'pedbar'):
            return 'cargo_steel.jpg'
        return None
    if asset.startswith("alpine/"):
        return "alpine.jpg"
    if asset.startswith(("islands/cube", "islands/dome")):
        return "islands_climbers.png" if material.get("alphaMode") == "MASK" else "islands_harbour.jpg"
    if asset.startswith("forest/") and material["name"] == "kit":
        return "forest_camp.jpg"
    raise ValueError(f"Check propart.zig for the atlas of {asset} / {material['name']}")


def base_map(asset, source, doc, glb):
    # Trees carry their own bark and masked sprays. The kit atlas is only
    # a fallback for models that don't provide a base colour image.
    binding = source.get("pbrMetallicRoughness", {}).get("baseColorTexture")
    if binding is None:
        name = atlas(asset, source)
        if name is None:
            return None
        return bpy.data.images.load(str(ASSETS / "textures" / name), check_existing=True)
    texture = doc["textures"][binding["index"]]
    picture = doc["images"][texture["source"]]
    view = doc["bufferViews"][picture["bufferView"]]
    chunk = 20 + struct.unpack_from("<I", glb, 12)[0]
    size, kind = struct.unpack_from("<I4s", glb, chunk)
    offset = view.get("byteOffset", 0)
    if view["buffer"] or kind != b'BIN\0' or offset + view["byteLength"] > size:
        raise ValueError(f"Invalid embedded texture for {asset}")
    start = chunk + 8 + offset
    suffix = {"image/png": ".png", "image/jpeg": ".jpg"}[picture["mimeType"]]
    with tempfile.TemporaryDirectory(dir=Path.home() / "ssd/tmp") as folder:
        path = Path(folder) / (Path(asset).name + "-" + str(texture["source"]) + suffix)
        path.write_bytes(glb[start:start + view["byteLength"]])
        image = bpy.data.images.load(str(path))
        image.pack()
        return image


def material_for(asset, source, doc, glb):
    image = base_map(asset, source, doc, glb)
    material = bpy.data.materials.new(source.get("name", asset))
    material.use_nodes = True
    nodes = material.node_tree.nodes
    connect = material.node_tree.links.new
    tint = nodes.new("ShaderNodeVertexColor")
    tint.layer_name = "Tint"
    tint.location = (-780, -50)
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = .8
    if image is None:
        # The runtime leaves the default white texture in these slots.
        connect(tint.outputs["Color"], bsdf.inputs["Base Color"])
        return material
    if not image.packed_file:
        image.pack()
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.extension = 'EXTEND'
    tex.location = (-780, 300)
    mix = nodes.new("ShaderNodeMixRGB")
    mix.location = (-390, 300)
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1
    connect(tex.outputs["Color"], mix.inputs[1])
    connect(tint.outputs["Color"], mix.inputs[2])
    connect(mix.outputs[0], bsdf.inputs["Base Color"])
    # The game's vertex alpha stores finish IDs, not surface transparency.
    mode = source.get("alphaMode", "OPAQUE")
    if mode == "MASK":
        cut = nodes.new("ShaderNodeMath")
        cut.location = (-390, -70)
        cut.operation = 'GREATER_THAN'
        cut.inputs[1].default_value = source.get("alphaCutoff", .5)
        connect(tex.outputs["Alpha"], cut.inputs[0])
        connect(cut.outputs[0], bsdf.inputs["Alpha"])
    elif mode == "BLEND":
        connect(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    return material


def z_up(values):
    return values[:, (0, 2, 1)] * np.array((1, -1, 1), dtype=np.float32)


def build(key):
    spec = SPECS[key]
    asset = spec["asset"]
    glb = (ASSETS / "props" / (asset + ".glb")).read_bytes()
    doc = json.loads(glb[20:20 + struct.unpack_from("<I", glb, 12)[0]])
    raw = (CAPTURES / (asset + ".glb.mesh")).read_bytes()
    magic, parts = struct.unpack_from("=4sI", raw)
    if magic != b"IFM1":
        raise ValueError(f"Invalid IFM1 capture for {asset}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    materials = {}
    offset = 8
    triangles = 0

    def read(dtype, rows, width):
        nonlocal offset
        data = np.frombuffer(raw, dtype, rows * width, offset).reshape(rows, width)
        offset += data.nbytes
        return data

    for _ in range(parts):
        v, t, flags, slot = struct.unpack_from("=4I", raw, offset)
        offset += 16
        triangles += t
        if not slot or flags != 15:
            raise ValueError(f"{asset} needs special handling for slot {slot} / flags {flags}")
        positions = z_up(read("=f4", v, 3))
        normals = z_up(read("=f4", v, 3))
        uv = read("=f4", v, 2).copy()
        uv[:, 1] = 1 - uv[:, 1]
        colors = read("u1", v, 4)
        faces = read("=u2", t, 3)
        mesh = bpy.data.meshes.new(asset)
        mesh.from_pydata(positions.tolist(), [], faces.tolist(), shade_flat=False)
        mesh.update()
        mesh.normals_split_custom_set_from_vertices(normals.tolist())
        mesh.uv_layers.new(name="Atlas").data.foreach_set("uv", uv[faces].ravel())
        attr = mesh.color_attributes.new(name="Tint", type="BYTE_COLOR", domain="POINT")
        attr.data.foreach_set("color_srgb", (colors.astype(np.float32) / 255).ravel())
        obj = bpy.data.objects.new(asset + " before", mesh)
        bpy.context.scene.collection.objects.link(obj)
        # Raylib reserves material zero. The remaining slots are one-based GLB indices.
        if slot not in materials:
            materials[slot] = material_for(asset, doc["materials"][slot - 1], doc, glb)
        mesh.materials.append(materials[slot])
    if offset != len(raw):
        raise ValueError(f"Unexpected bytes at the end of {asset}")
    objects = list(bpy.context.scene.objects)
    points = np.array([tuple(v.co) for o in objects for v in o.data.vertices])
    count = sum(len(o.data.loop_triangles) for o in objects)
    bounds = np.array([points.min(axis=0), points.max(axis=0)])
    if count != triangles or count > spec["cap"]:
        raise ValueError(f"{asset}: got {count}, expected {triangles}, cap {spec['cap']}")
    np.testing.assert_allclose(bounds, [spec["lo"], spec["hi"]], rtol=0, atol=.0000051)
    path = ROOT / "before" / (key + ".blend")
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    print(key, asset, count, "/", spec["cap"], bounds.round(5).tolist(), flush=True)


for arg in sys.argv[sys.argv.index("--") + 1:]:
    build(arg.zfill(3))
