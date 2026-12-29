"""Background Blender audit for the stored, packed native project files."""
import json
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
from pathlib import Path

root = Path.home() / 'ssd/ironflare/rebuild323'
spec = json.loads((root / 'spec.json').read_text())['054']
for i, stem in enumerate(('054', '054-medium', '054-high')):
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
    parts = []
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
        parts.append([v.co.copy() for v in part])
        shells.append(BVHTree.FromPolygons(bounds, [[v.index for v in f.verts] for f in faces]))
    bm.free()
    # Build the overlap graph once. Test only shells with overlapping boxes.
    boxes=[([min(v[k] for v in section) for k in range(3)],[max(v[k] for v in section) for k in range(3)]) for section in parts]
    # Original tandem arrangement. Seven deck planks run front to back
    # per pallet, with three full-width runners on the floor under each.
    assert len(seated)==6
    decks=[(a,b) for a,b in boxes if .26<b[0]-a[0]<.28 and .94<b[1]-a[1]<1.01]
    assert len(decks)==14
    assert sum(b[1]<0 for a,b in decks)==7
    assert abs(min(a[1] for a,b in decks if b[1]>0)-max(b[1] for a,b in decks if b[1]<0)-.04)<.001
    drums=[(a,b) for a,b in boxes if b[2]-a[2]>.78]
    assert len(drums)==4
    for a,b in drums:
        assert .149<a[2]<.151 and abs(b[2]-1.011)<.001
        plugs=[(lo,hi) for lo,hi in boxes if lo[2]>.988 and a[0]<lo[0]<b[0] and a[1]<lo[1]<b[1]]
        assert len(plugs)==2 and max(hi[2] for lo,hi in plugs)>1.019
    todo=list(seated)
    pending=set(range(len(shells)))-seated
    while todo:
        j=todo.pop()
        a,b=boxes[j]
        for k in list(pending):
            c,d=boxes[k]
            if all(a[i]<=d[i] and c[i]<=b[i] for i in range(3)) and shells[j].overlap(shells[k]):
                pending.remove(k)
                seated.add(k)
                todo.append(k)
    assert not pending,[boxes[i] for i in sorted(pending)[:8]]
    for mat in mesh.materials:
        nodes = mat.node_tree.nodes
        bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
        tex = bsdf.inputs['Base Color'].links[0].from_node
        assert tex.type == 'TEX_IMAGE' and tex.image.packed_file
    print('Verified', stem, len(mesh.loop_triangles), 'triangles', len(mesh.materials), 'packed materials')
