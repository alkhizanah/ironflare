"""Local Mif mesh and atlas helpers for the three construction pieces."""
import bpy, os, sys, json
from pathlib import Path
from mathutils import Vector
from math import tau, sin, cos
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh

OUT=Path.home()/'ssd/ironflare/rebuild323/mif'
SPEC=json.loads((OUT.parent/'spec.json').read_text())
square=[(0,0),(1,0),(1,1),(0,1)]
class Parts:
    def __init__(self,folder,materials,cells):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        self.v=[];self.f=[];self.u=[];self.m=[];self.s=[]
        self.mats=[];self.cells=cells
        for title,rough,met in materials:
            m=bpy.data.materials.new(title)
            m.use_nodes=True
            tex=m.node_tree.nodes.new('ShaderNodeTexImage')
            tex.image=bpy.data.images.load(str(Path(os.environ['TMPDIR'])/folder/(title+'.png')))
            tex.image.pack()
            tex.location=(-510,170)
            bs=m.node_tree.nodes['Principled BSDF']
            bs.inputs['Metallic'].default_value=met
            bs.inputs['Roughness'].default_value=rough
            m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
            self.mats.append(m.name)
    def face(self,idx,cell,uv=square,smooth=False):
        mat,u,v,w,h=self.cells[cell]
        self.f.append(list(idx));self.m.append(mat);self.s.append(smooth)
        self.u.append([(u+a*w,1-(v+(1-b)*h)) for a,b in uv])
    def box(self,center,size,cell,skip=(),override=None):
        x,y,z=center
        a,b,c=(d*.5 for d in size)
        i=len(self.v)
        self.v.extend([(x+s*a,y+t*b,z+r*c) for r in (-1,1) for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))])
        for j,p in enumerate(((0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0))):
            if j in skip:continue
            self.face([i+k for k in p],(override or {}).get(j,cell))
    def tube(self,p,q,r,cell,n=4,caps=False,smooth=True,flat=False):
        p,q=Vector(p),Vector(q)
        d=(q-p).normalized()
        a=Vector((0,0,1) if abs(d.z)<.95 else (0,1,0)).cross(d).normalized()
        b=d.cross(a)
        phase=tau/8 if flat and n==4 else 0
        ring=[(cos(tau*k/n+phase),sin(tau*k/n+phase)) for k in range(n)]
        if phase:r*=2**.5
        start=len(self.v)
        for c in (p,q):
            self.v.extend([tuple(c+r*(x*a+y*b)) for x,y in ring])
        for k in range(n):
            i=start+k;j=start+(k+1)%n
            self.face((i,j,j+n,i+n),cell,[(k/n,0),((k+1)/n,0),((k+1)/n,1),(k/n,1)],smooth)
        if caps:
            for k in [0,1]:
                order=range(n) if k else reversed(range(n))
                seq=list(order)
                self.face([start+k*n+i for i in seq],cell,[(.5+.49*ring[i][0],.5+.49*ring[i][1]) for i in seq])
    def count(self):return sum(len(f)-2 for f in self.f)
    def save(self,name,title,tier,finish=None):
        spec=SPEC[name[:3]]
        print(name,self.count(),'triangles',flush=True)
        assert self.count()<=int(spec['cap']*(1+tier*.5))
        for j in range(3):
            assert abs(min(p[j] for p in self.v)-spec['lo'][j])<.001
            assert abs(max(p[j] for p in self.v)-spec['hi'][j])<.001,(j,max(p[j] for p in self.v))
        result=op_create_mesh(dict(name=title,vertices=self.v,faces=self.f,
            uvs={'Fabrication details':self.u},materials=self.mats,materialIndices=self.m,smooth=self.s))
        assert not result.get('zeroAreaFaces'),result
        mesh=bpy.data.objects[result['name']].data
        if finish:finish(mesh)
        mesh.calc_loop_triangles()
        assert len(mesh.loop_triangles)==self.count()
        assert len(bpy.context.scene.objects)==1
        assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_yup=True,
                                  export_image_format='AUTO',export_animations=False)
def build(number,model):
    tiers=[number,number+'-medium',number+'-high']
    for name in sys.argv[sys.argv.index('--')+1:]:
        model(name,tiers.index(name))
