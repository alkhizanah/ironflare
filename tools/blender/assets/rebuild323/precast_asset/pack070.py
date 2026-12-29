"""Build the three #070 deliverables in isolated Blender from the measured recipe."""

import bpy
import json
import os
import sys
from pathlib import Path

tmp = Path(os.environ["TMPDIR"]) / "precast_asset"
dest = Path("/home/siduck/ssd/ironflare/rebuild323/asset")
for key in sys.argv[sys.argv.index("--") + 1 :]:
    assert key in ("070", "070-medium", "070-high")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    spec, charts, groups = json.loads((tmp / (key + ".json")).read_text())
    mesh = bpy.data.meshes.new("Precast • Construction")
    verts, idx, faces, uvs, regions = [], {}, [], [], {}
    rounds = []
    surfaces = []
    # Cut the four recessed lifting pockets directly into the upper decks.
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector
    for label,a,b,y,z,holes in spec["pockets"]:
        points=[(a,y-.345),(b,y-.345),(b,y+.345),(a,y+.345)]
        loops=[[0,1,2,3]]
        for ring in holes:
            loops.append(list(range(len(points),len(points)+len(ring))))
            points.extend((u,v) for u,v,w in ring)
        coords,edges,triangles,source,_,included=delaunay_2d_cdt(
            [Vector(q) for q in points],[],loops,1,1e-7,True)
        facets=[]
        for tri,inside in zip(triangles,included):
            if inside==[0]:
                pts=[points[source[i][0]] for i in tri]
                facets.append(([(x,v,z) for x,v in pts],label,
                            [((x-a)/(b-a),.5+(v-y)/.69) for x,v in pts]))
        assert len(facets)==2+sum(len(ring)+2 for ring in holes)
        groups["Deck | "+label]=facets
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
    ob = bpy.data.objects.new("precast", mesh)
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
        if "cut0" in labels:
            material.use_backface_culling = False
            tex.image = bpy.data.images.load(str(tmp / "cores.png"))
            tex.image.name = "precast_cut_ends"
            tex.image.pack()
            tex.image.filepath = "//precast_cut_ends.png"
            test = tree.nodes.new("ShaderNodeMath")
            test.operation = "GREATER_THAN"
            test.inputs[1].default_value = .5
            test.location = (-255, -130)
            tree.links.new(tex.outputs["Alpha"], test.inputs[0])
            tree.links.new(test.outputs[0], shader.inputs["Alpha"])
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
