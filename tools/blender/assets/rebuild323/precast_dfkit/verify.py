"""Offline seating and framing checks. Pass the IDs after --, optionally with --low."""
from pathlib import Path
import bpy
from mathutils import Vector as V
import numpy as np
import json,hashlib,sys
root=Path.home()/'ssd/ironflare/rebuild323'
spec=json.loads((root/'spec.json').read_text())
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
def check(ob,num):
    def cast(origin,direction):
        hit,point,_,_=ob.ray_cast(origin,direction)
        return point if hit else None
    def z(x,y,top):
        hit=cast((x,y,top),(0,0,-1))
        return -99 if hit is None else hit.z
    for level in range(3):
        a=(-2.004,-1.884,-2.004)[level]
        h=.26*level+.17
        for x in (-1.325,1.325):
            assert abs(z(x,.19,h-.074)-h+.09)<1e-4
        for y in (.38,-.38):
            b=2.004 if level<2 else (1.904 if y>0 else 1.004)
            if level==2:
                for x in (a+.5,b-.5):
                    assert abs(z(x,y,1.)-.846313715)<1e-5
                    assert abs(z(x,y,.798)-.760)<.0001
            for x in (a+.14,b-.14):
                assert abs(z(x,y,h+.095)-h-.09)<1e-4
            for d in (-.21,0.,.21):
                assert cast((a+.01,y+d,h),(1,0,0)).x>b-.0001
                assert cast((b-.01,y+d,h),(-1,0,0)).x<a+.0001
                for x in (a+.011,(a+b)*.5,b-.011):
                    r=cast((x,y+d,h),(0,0,1)).z-h
                    assert .056<r<.067
    assert z(.91,-.381,.608)>.599
    assert z(1.32,-.381,.707)<.602
    assert z(1.24,.381,.797)>.779
    assert z(0.,0.,1.)<0
    cut=next(m for m in ob.data.materials if m.name.endswith('Saw cut'))
    p=cut.node_tree.nodes.get('Principled BSDF')
    tex=p.inputs['Base Color'].links[0].from_node
    alpha=p.inputs['Alpha'].links[0].from_node
    assert alpha.operation=='GREATER_THAN' and alpha.inputs[0].links[0].from_node==tex
    img=tex.image
    plane=np.array(img.pixels[:]).reshape(256,1024,4)[:,:,3]
    assert np.mean(plane<.5)>.205
    # Cross-check actual per-corner mapping of all 12 cut faces. The
    # aperture radius must lie inside the corresponding faceted bore.
    cuts=[f for f in ob.data.polygons if ob.data.materials[f.material_index]==cut]
    assert len(cuts)==12
    mesh=ob.data
    for face in cuts:
        assert abs(face.normal.x)>.999
        for loop in face.loop_indices:
            p=mesh.vertices[mesh.loops[loop].vertex_index].co-face.center
            uv=mesh.uv_layers.active.data[loop].uv
            assert abs(uv.x-(.5+p.y*1016/(.72*1024)))<1.e-5
            assert abs(uv.y-(.5+p.z*248/(.18*256)))<1.e-5
    for u in (4,77,364,661,935,1000):
        assert plane[128,u]>.99
    for u in (-.21,0,.21):
        for t in (0,-.04,.04):
            assert plane[128,int(512+1016*(u+t)/.72)]<.01
for num in ('070',):
    shared=None
    for j,suffix in enumerate(('','-medium','-high')):
        if j and '--low' in args:break
        key=num+suffix
        bpy.ops.wm.open_mainfile(filepath=str(root/'dfkit'/(key+'.blend')),load_ui=False,use_scripts=False)
        ob,=bpy.context.scene.objects
        assert ob.type=='MESH' and ob.matrix_world.is_identity and not ob.modifiers
        mesh=ob.data
        mesh.calc_loop_triangles()
        limit=spec[num]['cap']*(1+.5*j) if j else json.loads((root/'before'/(num+'.stats.json')).read_text())['triangles']
        assert len(mesh.loop_triangles)<=limit and mesh.uv_layers.active
        p=np.array([v.co[:] for v in mesh.vertices])
        assert np.allclose(p.min(0),spec[num]['lo'],atol=.0001)
        assert np.allclose(p.max(0),spec[num]['hi'],atol=.0001)
        assert all(f.area>1e-9 and abs(f.normal.length-1)<1e-5 for f in mesh.polygons)
        charts={}
        for mat in mesh.materials:
            surf=mat.node_tree.nodes.get('Principled BSDF')
            image=surf.inputs['Base Color'].links[0].from_node.image
            assert image.packed_file
            charts[mat.name]=hashlib.sha256(image.packed_file.data).digest()
        assert len(set(charts.values()))==2
        if shared:assert charts==shared
        shared=charts
        check(ob,num)
        print(key,len(mesh.loop_triangles),'triangles, measurements passed.')
