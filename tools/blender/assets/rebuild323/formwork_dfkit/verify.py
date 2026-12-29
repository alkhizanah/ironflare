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
    if num=='056':
        for s in (-1,1):
            for x,y in [(1.156*s,-.85),(1.491*s,.852)]:
                assert .058<z(x+.131,y,.2)<.06
                assert z(x,y,.2)>.15
            for x in (-1.5,-.5,.5,1.5):
                for h in (.945,2.45):
                    assert cast((x+s*.214,-.4,h),(0,1,0)).y<-.125
                for h in (.695,2.39):
                    assert cast((x,.33,h),(0,-1,0)).y>.219
        for x in (-1.9,-.65,.65,1.9):
            assert z(x,.83,3.5)>3.31
            assert abs(z(x,.43,3.3)-2.872)<.001
    if num=='057':
        for i in range(6):
            for j in range(4):
                x,y=4*i-2,2-4*j
                assert .13<z(x+.258,y,.2)<.14
                assert z(x,y,8.5)>(3.48 if j==3 and i in (0,5) else 7.09)
        for i in range(5):
            for j in range(3):
                x,y=4*i, -4*j-.69
                for level,missing in [(1,{(0,0)}),(2,{(0,2),(4,2),(1,0),(2,1),(4,0)})]:
                    h=level*3.6
                    assert (z(x,y,h+.31)>h-.11)==((i,j) not in missing),(level,i,j)
        for level in range(2):
            for j in range(12):
                x=17.65-j*.30 if level else -1.65+j*.30
                top=level*3.6+(j+1)*.3
                assert abs(z(x,.958,top+.19)-top)<.001
        for k in range(6):assert abs(z(1.20+.5*k,-8.35,4.1)-3.84)<.001
        for v in [(4,2,1.677),(12,-10,1.677),(0,2,5.277),(8,-10,5.277),(16,2,5.277)]:
            x,y,h=v
            assert abs(cast((x,y-.25,h),(0,1,0)).y-y)<.07
    if num=='058':
        for x in (-1.84,1.84):
            for y in (-1.84,1.84):
                assert abs(z(x,y,3.4)-3.095)<.001
                for u in (-.119,.119):
                    for v in (-.119,.119):
                        assert z(x+u,y+v,.24)>.18
            assert z(x,0.,3.5)>3.04 and z(x,0.,2.82)<0
        for j in range(7):
            assert abs(z(-1.741+2.361*(j+.305)/7,.1,4)-3.095)<.0001
        for y in (-1.7,0.,1.7):assert z(1.27,y,4)<0
        for s in (-1,1):
            assert z(-1.415,s*1.84,2.79)>2.45
            assert z(s*1.84,-1.415,2.79)>2.45

for num in [n for n in ('056','057','058') if not args or n in args]:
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
        assert len(set(charts.values()))==1
        if shared:assert charts==shared
        shared=charts
        check(ob,num)
        print(key,len(mesh.loop_triangles),'triangles, measurements passed.')
