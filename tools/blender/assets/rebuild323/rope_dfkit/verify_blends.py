"""Background Blender audit for the stored, packed native project files."""
import json
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
from pathlib import Path

root = Path.home() / 'ssd/ironflare/rebuild323'
spec = json.loads((root / 'spec.json').read_text())['032']
for i, stem in enumerate(('032', '032-medium', '032-high')):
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
    # The haul rope is a through-running member. Every closed swage envelops one run.
    # Compare fitted coordinates to the runtime transverse scale and support levels.
    spans=(.344585+10.08, *[z+1.3*9.115 for z in (.163422,1.449454,3.106811,4.492760)],5.387988+10.81)
    chairs=(7.021407,8.656439,10.128132,11.649786,12.172598)
    rollers={}; crimps=[]
    max_error=0.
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
        n=4+2*i
        center=sum((v.co for v in part), next(iter(part)).co*0)/len(part)
        xc=1 if center.x>0 else -1
        assert abs(center.x-xc*1.79869)<.001
        if max(v.co.y for v in part)-min(v.co.y for v in part)>11:
            assert len(part)==n*10
            verts=sorted(part,key=lambda v:v.co.y)
            rings=[sum((v.co for v in verts[k:k+n]),center*0)/n for k in range(0,len(part),n)]
            assert all(abs(p.x*1.82*1.3/1.799-xc*1.82*1.3)<.0006 for p in rings)
            assert abs((rings[4].z+rings[5].z)*.5+.4)<.001
            for point in (rings[0],rings[-1]):
                assert abs(abs(point.y)-6.01196)<.001 and abs(point.z)<.001
                for lo,hi,c in zip(spans,spans[1:],chairs):
                    m=(lo+hi)*.5
                    actual=m+(hi-lo)*point.y/12+(m-c-3.84)*point.z/.4
                    max_error=max(max_error,abs(actual-(lo if point.y<0 else hi)))
            rollers[xc]=len(shells)
        else:
            assert abs(abs(center.y)-5.19495)<.001
            crimps.append((xc,len(shells)))
        faces = {f for v in part for f in v.link_faces}
        shells.append(BVHTree.FromPolygons(bounds, [[v.index for v in f.verts] for f in faces]))
    bm.free()
    assert len(rollers)==2 and len(crimps)==4
    assert all(shells[j].overlap(shells[rollers[x]]) for x,j in crimps)
    assert max_error<.003, max_error
    print('Worst fitted endpoint vertical error in mm',round(max_error*1000,3))
    for mat in mesh.materials:
        nodes = mat.node_tree.nodes
        bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
        tex = bsdf.inputs['Base Color'].links[0].from_node
        assert tex.type == 'TEX_IMAGE' and tex.image.packed_file
    print('Verified', stem, len(mesh.loop_triangles), 'triangles', len(mesh.materials), 'packed materials')
