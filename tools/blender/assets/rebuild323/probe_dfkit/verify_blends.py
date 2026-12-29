"""Background Blender audit for the stored, packed native project files."""
import json
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
from pathlib import Path

root = Path.home() / 'ssd/ironflare/rebuild323'
spec = json.loads((root / 'spec.json').read_text())['028']
for i, stem in enumerate(('028', '028-medium', '028-high')):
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
    collars=[]
    has_ring=False
    snowy=0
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
        names={mesh.materials[f.material_index].name for f in faces}
        name='Probe snow' if 'Probe snow' in names else next(iter(names))
        za,zb=[fun(v.co.z for v in part) for fun in (min,max)]
        if name=='Probe snow':
            assert za<.001
            snowy+=1
        if name=='Probe blade':
            assert .12<za<.18 and .50<zb<.55
        if za>.55 and name in ('Probe red','Probe black') and zb-za<.05:
            collars.append((round((za+zb)/2,2),name))
        if zb>1.60:
            assert len(part)-len({e for v in part for e in v.link_edges})+len(faces)==0
            has_ring=True
        shells.append(BVHTree.FromPolygons(bounds, [[v.index for v in f.verts] for f in faces]))
    assert snowy>=5 and has_ring
    assert sorted(collars)==[(.62,'Probe red'),(.92,'Probe black'),(1.22,'Probe red'),(1.52,'Probe black')],collars
    bm.free()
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
