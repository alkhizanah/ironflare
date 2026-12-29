"""Build the three #069 deliverables in isolated Blender from the measured recipe."""

import bpy
import json
import os
import sys
from pathlib import Path

tmp = Path(os.environ["TMPDIR"]) / "pipes_asset"
dest = Path("/home/siduck/ssd/ironflare/rebuild323/asset")
for key in sys.argv[sys.argv.index("--") + 1 :]:
    assert key in ("069", "069-medium", "069-high")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    spec, charts, groups = json.loads((tmp / (key + ".json")).read_text())
    mesh = bpy.data.meshes.new("Pipes • Construction")
    verts, idx, faces, uvs, regions = [], {}, [], [], {}
    rounds = []
    normals = []
    surfaces = []
    for region, parts in groups.items():
        selection = set()
        for polygon, surface, uv, shading in parts:
            normals.extend(shading or [(0,0,0)] * len(polygon))
            x, y, w, h = charts[surface]
            face = []
            for p, (u, v) in zip(polygon, uv, strict=True):
                pt = tuple(round(q, 6) for q in p)
                if pt not in idx:
                    idx[pt] = len(verts)
                    verts.append(pt)
                face.append(idx[pt])
                selection.add(idx[pt])
                uvs.extend(((x + w * u) / 2048, 1 - (y + h * (1 - v)) / 2048))
            faces.append(face)
            rounds.append(region.startswith("Rounded"))
            surfaces.append(surface)
        regions[region] = selection
    lo, hi = [list(map(fn, zip(*verts))) for fn in (min, max)]
    print("Native bounds", lo, hi, flush=True)
    assert all(
        abs(c - e) < 0.002 for a, b in ((lo, spec["lo"]), (hi, spec["hi"])) for c, e in zip(a, b)
    )
    mesh.from_pydata(verts, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Surface charts")
    uv.data.foreach_set("uv", uvs)
    for f, smooth in zip(mesh.polygons, rounds):
        f.use_smooth = smooth
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= spec["cap"]
    mesh.update()
    mesh.normals_split_custom_set(normals)
    ob = bpy.data.objects.new("pipes", mesh)
    bpy.context.scene.collection.objects.link(ob)
    for region, ids in regions.items():
        ob.vertex_groups.new(name=region).add(sorted(ids), 1, "REPLACE")
    image = bpy.data.images.load(str(tmp / (key[:3] + ".jpg")))
    image.name = ob.name + "_albedo"
    image.pack()
    image.filepath = "//" + image.name + ".jpg"
    for region, (rough, metal, labels) in enumerate(spec["materials"]):
        material = bpy.data.materials.new("Worksite | " + labels[0])
        material.use_nodes = True
        tree = material.node_tree
        shader = tree.nodes.get("Principled BSDF")
        shader.inputs["Roughness"].default_value = rough
        shader.inputs["Metallic"].default_value = metal
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.location = (-355, 300)
        tex.image = image
        tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        mesh.materials.append(material)
        for poly, surface in zip(mesh.polygons, surfaces):
            if surface in labels:
                poly.material_index = region
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(dest / (key + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
        export_normals=True,
        export_texcoords=True,
    )
