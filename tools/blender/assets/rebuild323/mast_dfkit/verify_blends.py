"""Background Blender audit for the stored, packed native project files."""
import json
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
from pathlib import Path

root = Path.home() / 'ssd/ironflare/rebuild323'
spec = json.loads((root / 'spec.json').read_text())['023']
for i, stem in enumerate(('023', '023-medium', '023-high')):
    path = root / 'dfkit' / (stem + '.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    obj, = bpy.context.scene.objects
    assert obj.type == 'MESH' and obj.matrix_world.is_identity
    mesh = obj.data
    assert mesh.uv_layers.active and not obj.modifiers
    assert len(mesh.loop_triangles) <= int(spec['cap'] * (1 + .5*i))
    bounds = [tuple(v.co) for v in mesh.vertices]
    for f, key in [(min, 'lo'), (max, 'hi')]:
        assert all(abs(a-b) < .002 for a,b in zip(map(f,zip(*bounds)), spec[key]))
    bm = bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    # Every shell meets the ground or overlaps another supported shell.
    unseen = set(bm.verts)
    shells, seated = [], set()
    stayed = set()
    parts = {'skirts':0,'cups':0,'legs':0}
    while unseen:
        todo, part = [min(unseen,key=lambda v:v.index)], set()
        while todo:
            v = todo.pop()
            if v not in unseen:
                continue
            unseen.remove(v)
            part.add(v)
            todo.extend(e.other_vert(v) for e in v.link_edges)
        if min(v.co.z for v in part) < .002:
            seated.add(len(shells))
        faces = {f for v in part for f in v.link_faces}
        names = {mesh.materials[f.material_index].name for f in faces}
        if names == {'Mast stay'}:
            lower = [v for v in part if v.co.z<.21]
            upper = [v for v in part if v.co.z>3.68]
            assert lower and upper
            a = tuple(sum(v.co[k] for v in lower)/len(lower) for k in (0,1,2))
            b = tuple(sum(v.co[k] for v in upper)/len(upper) for k in (0,1,2))
            anchors = ((.85744,.49496),(-.85744,.49496),(-.00042,-.98997))
            matched, = [j for j,p in enumerate(anchors) if max(abs(p[k]-a[k]) for k in (0,1))<.003]
            assert abs(b[2]-3.70)<.005 and max(abs(b[k]-a[k]*.184) for k in (0,1))<.007
            stayed.add(matched)
        if names == {'Mast white'} and min(v.co.z for v in part)>4:
            parts['skirts'] += 1
        if names == {'Mast cup'}:
            parts['cups'] += 1
        if names == {'Mast graphite'} and max(v.co.z for v in part)-min(v.co.z for v in part)>4:
            parts['legs'] += 1
        shells.append(BVHTree.FromPolygons(bounds, [[v.index for v in f.verts] for f in faces]))
    bm.free()
    assert stayed == {0,1,2} and all(count==3 for count in parts.values()), (stayed,parts)
    for _ in shells:
        seated |= {j for j,shell in enumerate(shells) if j not in seated and
                   any(shell.overlap(shells[k]) for k in seated)}
    assert len(seated) == len(shells), sorted(set(range(len(shells)))-seated)
    for mat in mesh.materials:
        nodes = mat.node_tree.nodes
        bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
        tex = bsdf.inputs['Base Color'].links[0].from_node
        assert tex.type == 'TEX_IMAGE' and tex.image.packed_file
    print('Verified', stem, len(mesh.loop_triangles), 'triangles', len(mesh.materials), 'packed materials')
