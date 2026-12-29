"""Audit the packed DFKit containers in Blender, including hardware seating."""
from pathlib import Path
import bpy
import hashlib
import numpy as np
import json

root=Path.home()/'ssd/ironflare/rebuild323'
spec=json.loads((root/'spec.json').read_text())
for num in ('047','048','049'):
    shared=None
    for suffix,cap in zip(('', '-medium', '-high'), (902,1353,1804)):
        key=num+suffix
        bpy.ops.wm.open_mainfile(filepath=str(root/'dfkit'/(key+'.blend')),load_ui=False,use_scripts=False)
        ob,=bpy.context.scene.objects
        assert ob.type=='MESH' and ob.matrix_world.is_identity and not ob.modifiers
        mesh=ob.data
        mesh.calc_loop_triangles()
        assert len(mesh.loop_triangles)<=cap and mesh.uv_layers.active
        p=np.array([v.co[:] for v in mesh.vertices])
        assert np.allclose(p.min(0),spec[num]['lo'],atol=.00001)
        assert np.allclose(p.max(0),spec[num]['hi'],atol=.00001)
        assert all(f.area>1e-9 and abs(f.normal.length-1)<1e-5 for f in mesh.polygons)
        strips=[f.center for f in mesh.polygons if f.area>.25 and abs(f.center.z-1.3045)<.001]
        for s in (-1,1):
            assert sum(abs(c.y-s*1.123)<1e-4 for c in strips)==13
        # Probe the top sockets, recessed gasket, door leaf, latch and keepers.
        for x in (-2.935,2.935):
            for y in (-1.132,1.132):
                hit,point,_,_=ob.ray_cast((x,y,3),(0,0,-1))
                assert hit and abs(point.z-2.554)<.0001
        def depth(y,z):
            hit,point,_,_=ob.ray_cast((3.4,y,z),(-1,0,0))
            assert hit
            return point.x
        assert depth(0,1.23)<depth(.049,1.23)-.02
        for y in (-.73,-.242,.242,.73):
            assert depth(y,.088)>3.05 and depth(y,2.505)>3.05
            assert depth(y,1.09)>3.059 and depth(y,.294)>3.054
            assert depth(y,2.305)>3.054 and depth(y,1.451)>3.03
        charts={}
        for mat in mesh.materials:
            surf=mat.node_tree.nodes.get('Principled BSDF')
            image=surf.inputs['Base Color'].links[0].from_node.image
            assert image.packed_file
            charts[mat.name]=hashlib.sha256(image.packed_file.data).digest()
        assert len(set(charts.values()))==1
        if shared:assert charts==shared
        shared=charts
        print(key,len(mesh.loop_triangles),'triangles. All 26 presses, four sockets, rods, saddles, cams and seal seated.')
