"""A frost-wedged Alpine outcrop. Build all tiers via run.sh."""

import os, sys, json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from form import bedrock, refine

root = Path.home() / "ssd/ironflare/rebuild323"
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "outcrop_asset"
spec = json.loads((root / "spec.json").read_text())["024"]


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = 0.88 if name == "Granite" else 0.82
    b.inputs["Specular IOR Level"].default_value = 0.29
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(str(scratch / (name + ".jpg")), check_existing=True)
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


def normals(mesh, tags):
    # Restrict the smoothing arc at the mouth of the joint, preserving the hard inward-facing lip.
    adj = [[] for _ in mesh.vertices]
    for p in mesh.polygons:
        for i in p.vertices:
            adj[i].append(p.index)
    custom = []
    for p, tag in zip(mesh.polygons, tags):
        n = p.normal
        for i in p.vertices:
            total = Vector((0, 0, 0))
            for j in adj[i]:
                other = mesh.polygons[j].normal
                if tag == "Snow" or n.dot(other) > 0.45:
                    total += other
            smooth = total.normalized()
            w = 1 if tag == "Snow" else (0.14 if tag == "Joint" else 0.32)
            custom.append(tuple(n.lerp(smooth, w).normalized()))
    mesh.normals_split_custom_set(custom)
    mesh.update()


def main(name):
    tier = ["024", "024-medium", "024-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Frost-wedged outcrop")
    mesh.materials.append(material("Granite"))
    mesh.materials.append(material("Firn"))
    base = bedrock()
    uv = json.loads((scratch / "uv.json").read_text())
    v, f, uv, tags = refine(base.vertices, base.faces, uv, base.tags, [315, 473, 631][tier])
    mesh.from_pydata(v, [], f)
    assert not mesh.validate(verbose=True)
    charts = mesh.uv_layers.new(name="Drift and mineral field")
    charts.data.foreach_set("uv", np.asarray(uv, dtype="f").ravel())
    for p, tag in zip(mesh.polygons, tags):
        p.material_index = int(tag == "Snow")
        p.use_smooth = True
    mesh.update()
    normals(mesh, tags)
    mesh.calc_loop_triangles()
    cap = int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Frost-wedged outcrop", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(folder / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


for name in sys.argv[sys.argv.index("--") + 1 :]:
    main(name)
