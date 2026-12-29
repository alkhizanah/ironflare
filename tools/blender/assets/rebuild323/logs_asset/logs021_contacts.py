"""Check the whole assembly, then the bark shells alone, in the saved Blender scenes."""
import sys
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree

def check(key):
    path=Path.home()/'ssd/ironflare/rebuild323/asset'/(key+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    mesh=bpy.context.scene.objects[0].data
    mesh.calc_loop_triangles()
    vertices=[v.co[:] for v in mesh.vertices]
    for solids in (False,True):
        tris=[tuple(t.vertices) for t in mesh.loop_triangles if not solids or t.material_index==0]
        tree=BVHTree.FromPolygons(vertices,tris,all_triangles=True,epsilon=.0002)
        parents=list(range(len(vertices)))
        def head(i):
            while parents[i]!=i:
                i=parents[i]
            return i
        def join(i,j):
            parents[head(i)]=head(j)
        for a,b,c in tris:
            join(a,b)
            join(b,c)
        # In the source mesh, the fifteen trunks in row order precede the
        # two skids. The SAW and SNOW primitives have been filtered out.
        names={}
        parts=[names.setdefault(head(t[0]),len(names)) for t in tris]
        contacts=[set() for _ in names]
        for i,j in tree.overlap(tree):
            if parts[i]!=parts[j]:
                contacts[parts[i]].add(parts[j])
            join(tris[i][0],tris[j][0])
        assert len({head(t[0]) for t in tris})==1
        if solids:
            assert len(contacts)==17
            for i in range(15):
                required={15,16} if i<6 else {i-6,i-5} if i<11 else {i-5,i-4}
                assert required<=contacts[i],(key,i,required,contacts[i])
            print(key,'All 15 rounds seated on their intended pair of supports.')

for key in sys.argv[sys.argv.index('--')+1:]:
    check(key)
