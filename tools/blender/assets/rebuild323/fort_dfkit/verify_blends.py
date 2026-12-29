"""Background Blender audit for the stored, packed native project files."""
import json
import math
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
from pathlib import Path

root = Path.home() / 'ssd/ironflare/rebuild323'
spec = json.loads((root / 'spec.json').read_text())['018']
for i, stem in enumerate(('018', '018-medium', '018-high')):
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
        shells.append(BVHTree.FromPolygons(bounds, [[v.index for v in f.verts] for f in faces]))
    bm.free()
    assert len(shells) == 4
    for _ in shells:
        seated |= {j for j,shell in enumerate(shells) if j not in seated and
                   any(shell.overlap(shells[k]) for k in seated)}
    assert len(seated) == len(shells), sorted(set(range(len(shells)))-seated)
    # Check the solid wall just above and below both horizontal joints.
    # First shell is the continuous 6/5/4 block sweep, excluding snow banks.
    for z,begin,end in ((.17,-43,223),(.30,-21,201),(.35,-21,201),
                        (.50,-21,201),(.655,3,177),(.72,3,177),(.97,3,177)):
        for degrees in range(begin,end+1):
            angle = math.radians(degrees)
            hit,normal,_,distance = shells[0].ray_cast((0,-.068,z),
                (math.cos(angle),math.sin(angle),0),2.)
            assert hit is not None and .37 < distance < 1.16, (stem,z,degrees,hit)
        assert shells[0].ray_cast((0,-.068,z),(0,-1,0),2.)[0] is None
    for mat in mesh.materials:
        nodes = mat.node_tree.nodes
        bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
        tex = bsdf.inputs['Base Color'].links[0].from_node
        assert tex.type == 'TEX_IMAGE' and tex.image.packed_file
    print('Verified', stem, len(mesh.loop_triangles), 'triangles', len(mesh.materials), 'packed materials')
