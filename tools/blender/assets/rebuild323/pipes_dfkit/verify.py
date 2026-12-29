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
    for i,x in enumerate((-1.13,0,1.13,-.565,.565)):
        yc=-1.13-.04*(i%2)
        for j in range(32):
            angle=j*np.pi/16
            direction=V((np.cos(angle),0,np.sin(angle)))
            seat=.657+(1.056**2-.565**2)**.5
            center=V((x,.17,.66 if i<3 else seat+(1.63-seat)*(.17-yc)/2.212))
            ok,hit,n,_=ob.ray_cast(center,direction)
            assert ok and .41<(hit-center).length<.430 and n.dot(direction)<-.97,(i,j,(hit-center).length,n.dot(direction))
            ok,hit,n,_=ob.ray_cast(center+direction*.538,-direction)
            assert ok and .51<(hit-center).length<.538 and n.dot(direction)>.97,(i,j,(hit-center).length,n.dot(direction))
        for s in (-.34,0.,.34):
            h=.66 if i<3 else 1.596
            assert cast((x+s,-1.29,h),(0,1,0)) is None
            assert cast((x+s,1.29,h),(0,-1,0)) is None
        assert abs(cast((x+.47,-1.29,.66 if i<3 else 1.562),(0,1,0)).y-yc)<.03
        assert abs(cast((x+.50,1.29,.66 if i<3 else 1.63),(0,-1,0)).y-yc-2.33)<.03
        if i<3:
            for y in (-.75,.75):
                assert abs(cast((x,y,.195),(0,0,-1)).z-.132)<.0001
        else:
            assert abs(z(x,1.089,2.4)-2.19)<1e-4
    for y in (-.75,.75):
        for s in (-1,1):
            assert z(s*1.58,y,.404)>.331
            assert abs(z(s*1.756,y,.160)-.132)<1e-4 or z(s*1.756,y,.6)>.175
for num in ('069',):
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
