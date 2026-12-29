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
    for i in range(13):
        for a,b in ((.245,.097),(.59,-.20)):
            x=-3.963+7.926*(a+i)/13
            assert abs(cast((x,-1,-4.79),(0,1,0)).y-b)<1e-4
            assert abs(cast((x,1,-4.79),(0,-1,0)).y-b-.023)<1e-4
    for j in range(240):
        x=-3.994+7.988*j/239
        assert cast((x,-1,-.272),(0,1,0)) and cast((x,1,-7.12),(0,-1,0))
    for h in (-1.,-3.4,-5.8):
        for x in (-3.2,-.6,2.,3.5):
            assert cast((x,-1,h),(0,1,0)).y<-.62
            assert cast((x,-1,h-.297),(0,1,0)).y<-.369
    for x in (-2.48,1.52):
        assert cast((x,-1,-2.45),(0,1,0)).y<-.70
        assert cast((x,-1,-4.03),(0,1,0)).y>-.25
for num in ('068',):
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
