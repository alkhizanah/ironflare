"""Build the three #052 deliverables in isolated Blender from the measured recipe."""

import bpy
import json
import os
import sys
from pathlib import Path

tmp = Path(os.environ["TMPDIR"]) / "core_asset"
dest = Path("/home/siduck/ssd/ironflare/rebuild323/asset")
for key in sys.argv[sys.argv.index("--") + 1 :]:
    assert key in ("052", "052-medium", "052-high")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    spec, charts, groups = json.loads((tmp / (key + ".json")).read_text())
    mesh = bpy.data.meshes.new("Core • Construction")
    verts, idx, faces, uvs, regions = [], {}, [], [], {}
    rounds = []
    surfaces = []
    # Constrained triangulation preserves all 32 tie sockets in one
    # continuous solid without shading seams across the face.
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector
    for label, side, holes in spec["perforations"]:
        points=[(-2.,0.),(2.,0.),(2.,6.4),(-2.,6.4)]
        loops=[[0,1,2,3]]
        for ring in holes:
            loops.append(list(range(len(points),len(points)+len(ring))))
            points.extend((x,z) for x,y,z in ring)
        coords, edges, triangles, source, _, included=delaunay_2d_cdt(
            [Vector(p) for p in points],[],loops,1,.0000001,True)
        facets=[]
        for tri,regions_in in zip(triangles,included):
            if regions_in!=[0]:
                continue
            p=[points[source[i][0]] for i in tri]
            if side>0: p.reverse()
            facets.append(([(x,side*.15,z) for x,z in p],
                           label,[((x+2)/4,z/6.4) for x,z in p]))
        assert len(facets)==2+sum(len(ring)+2 for ring in holes)
        groups["Formwork | "+label]=facets
    for region, parts in groups.items():
        selection = set()
        for polygon, surface, uv in parts:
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
    ob = bpy.data.objects.new("core", mesh)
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
