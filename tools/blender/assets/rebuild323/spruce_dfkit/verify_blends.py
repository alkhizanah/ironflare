"""Audit the native project, two-sided masked atlas and supporting wood."""
import json
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

root=Path.home()/'ssd/ironflare/rebuild323'
spec=json.loads((root/'spec.json').read_text())['036']
for tier,name in enumerate(['036','036-medium','036-high']):
    bpy.ops.wm.open_mainfile(filepath=str(root/'dfkit'/(name+'.blend')),load_ui=False,use_scripts=False)
    obj,=bpy.context.scene.objects
    assert obj.type=='MESH' and obj.matrix_world.is_identity and not obj.modifiers
    me=obj.data
    assert me.uv_layers.active and len(me.materials)==2
    assert len(me.loop_triangles)<=int(spec['cap']*(1+tier*.5))
    for i,mat in enumerate(me.materials):
        bs=mat.node_tree.nodes['Principled BSDF']
        tex=bs.inputs['Base Color'].links[0].from_node
        assert tex.type=='TEX_IMAGE' and tex.image.packed_file
        if i:
            clip=bs.inputs['Alpha'].links[0].from_node
            assert clip.operation=='GREATER_THAN' and abs(clip.inputs[1].default_value-.325)<1e-5
            assert clip.inputs[0].links[0].from_node==tex and not mat.use_backface_culling
    verts=[v.co.copy() for v in me.vertices]
    for fun,key in [(min,'lo'),(max,'hi')]:
        assert max(abs(x-y) for x,y in zip(map(fun,zip(*verts)),spec[key]))<.002
    bm=bmesh.new()
    bm.from_mesh(me)
    bark={v for f in bm.faces if f.material_index==0 for v in f.verts}
    assert all(e.is_manifold and e.is_contiguous for v in bark for e in v.link_edges)
    assert all(e.is_manifold or e.is_boundary for e in bm.edges)
    ground=[v.co for v in bark if abs(v.co.z)<.0001]
    means=sum(ground,Vector())/len(ground)
    assert abs(means.x+.294)<.007 and abs(means.y-.167)<.007
    supports=[]
    while bark:
        todo=[min(bark,key=lambda x:x.index)]
        section=set()
        while todo:
            v=todo.pop()
            if v not in bark:continue
            section.add(v)
            bark.remove(v)
            todo.extend(e.other_vert(v) for e in v.link_edges)
        faces={f for v in section for f in v.link_faces}
        supports.append(BVHTree.FromPolygons(verts,[[v.index for v in f.verts] for f in faces]))
    bm.free()
    grown={0}
    for i in range(3):
        grown|={i for i,bvh in enumerate(supports) if i not in grown and any(bvh.overlap(supports[q]) for q in grown)}
    assert len(grown)==len(supports), sorted(set(range(len(supports)))-grown)
    print(name,len(me.loop_triangles),'triangles,',len(grown),'connected wood sections, one two-sided mask')
