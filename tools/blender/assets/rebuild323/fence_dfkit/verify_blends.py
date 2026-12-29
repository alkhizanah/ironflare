"""Background Blender audit for the stored, packed native project files."""
import json
import math
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
from pathlib import Path

root = Path.home() / 'ssd/ironflare/rebuild323'
spec = json.loads((root / 'spec.json').read_text())['014']
for i, stem in enumerate(('014', '014-medium', '014-high')):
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
    slat_centres = []
    while unseen:
        todo, part = [min(unseen,key=lambda v:v.index)], set()
        while todo:
            v = todo.pop()
            if v not in unseen:
                continue
            unseen.remove(v)
            part.add(v)
            todo.extend(e.other_vert(v) for e in v.link_edges)
        z0,z1 = min(v.co.z for v in part),max(v.co.z for v in part)
        if z0 > .07 and z1-z0 > 1.25:
            # Recover top and bottom centroids from the saved picket geometry.
            lower = [v.co for v in part if v.co.z < .25]
            upper = [v.co for v in part if v.co.z > 1.30]
            def centre(group, axis):
                return sum(v[axis] for v in group)/len(group)
            lean = math.degrees(math.atan2(centre(upper,1)-centre(lower,1),
                                           centre(upper,2)-centre(lower,2)))
            assert abs(lean-13) < .08, lean
            slat_centres.append(centre(lower,0))
        if z0 < .002:
            seated.add(len(shells))
        faces = {f for v in part for f in v.link_faces}
        shells.append(BVHTree.FromPolygons(bounds, [[v.index for v in f.verts] for f in faces]))
    bm.free()
    assert len(slat_centres)==11
    slat_centres.sort()
    assert all(abs(b-a-.152)<.004 for a,b in zip(slat_centres,slat_centres[1:]))
    assert len(shells) == 17+2+2+1+8+22*(i>0)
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
