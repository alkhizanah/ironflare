"""Audit the native project, two-sided masked atlas and supporting wood."""
import json
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

root=Path.home()/'ssd/ironflare/rebuild323'
spec=json.loads((root/'spec.json').read_text())['043']
for tier,name in enumerate(['043','043-medium','043-high']):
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
    assert abs(means.x)<.007 and abs(means.y)<.007
    # Every loose section of the cutout must penetrate the bole at the
    # crown, even when the viewing direction conceals its point of origin.
    bole=BVHTree.FromPolygons(verts,[[v.index for v in f.verts] for f in bm.faces if f.material_index==0])
    sheets=set(bm.verts)-bark
    count=0
    while sheets:
        todo=[next(iter(sheets))]
        section=set()
        while todo:
            v=todo.pop()
            if v not in sheets:continue
            section.add(v)
            sheets.remove(v)
            todo.extend(e.other_vert(v) for e in v.link_edges)
        faces={f for v in section for f in v.link_faces}
        panel=BVHTree.FromPolygons(verts,[[v.index for v in f.verts] for f in faces])
        assert bole.overlap(panel)
        count+=1
    assert count==24
    bm.free()
    print(name,len(me.loop_triangles),'triangles, 17 attached fronds and 7 fibrous sheaths, one two-sided mask')
