"""Reproducible Low flora. Run inside Blender from project root with -- followed by padded IDs."""
import bpy, sys, random, json, os
from pathlib import Path
from math import sin, cos, pi, sqrt
from mathutils import Vector as V
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parents[2]/'kit')]
import dfkit as kit
import paint
from PIL import Image

root=Path('/home/siduck/ssd/ironflare/rebuild323')
tmp=Path('/home/siduck/ssd/tmp/green_dfkit')
tmp.mkdir(exist_ok=True)
specs=json.loads((root/'spec.json').read_text())
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
R=random.Random()
U=R.uniform
def ray(a): return X*cos(a)+Y*sin(a)

class Plant:
    def __init__(self,key):
        self.key=key
        self.spec=specs[key]
        self.v=[];self.faces=[];self.uv=[];self.gain=[]
        self.swatches={}
        R.seed(1981+int(key))
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0

    def atlas(self,w,h):
        self.tex=Image.new('RGBA',(w,h))

    def paste(self,role,x,y,pic):
        self.tex.paste(pic,(x,y))
        self.swatches[role]=(x,y,pic.width,pic.height)

    def vert(self,v,role,u,t,light):
        x,y,w,h=self.swatches[role]
        self.v.append(v)
        self.uv.append(((x+.75+u*(w-1.5))/self.tex.width,1-(y+.75+(1-t)*(h-1.5))/self.tex.height))
        self.gain.append(light)
        return len(self.v)-1

    def strip(self,path,role,gain):
        for j,(p,wide,t) in enumerate(path):
            for side in (-1,1):
                q=self.vert(p+wide*side,role,(1+side)*.5,t,gain*(.60+.47*t))
            if j:self.faces.append((q-3,q-2,q,q-1))

    def finish(self):
        spec=self.spec
        shell=kit.lpm._object(spec['asset'].split('/')[-1],kit.lpm._bm_from(self.v,self.faces),kit.c('white'))
        mesh=shell.data
        tags=mesh.attributes.new('Illustration','FLOAT_VECTOR','POINT')
        for i,v in enumerate(mesh.vertices):tags.data[i].vector=(*self.uv[i],self.gain[i])
        ob=kit.finish(spec['asset'],[shell],budget=spec['cap'],ground=False,center=False)
        for k,(lo,hi) in enumerate(zip(spec['lo'],spec['hi'])):
            raw=[v.co[k] for v in mesh.vertices]
            a,b=min(raw),max(raw)
            for v in mesh.vertices:v.co[k]=lo+(hi-lo)*(v.co[k]-a)/(b-a)
        mesh.update()
        uv=mesh.uv_layers.new(name='Botanical')
        colors=mesh.color_attributes['Col']
        for p in mesh.polygons:
            p.use_smooth=True
            for li in p.loop_indices:
                vi=mesh.loops[li].vertex_index
                u,t,g=mesh.attributes['Illustration'].data[vi].vector
                uv.data[li].uv=(u,t)
                colors.data[li].color=(g,g,g,1)
        mesh.attributes.remove(mesh.attributes['Illustration'])
        mat=mesh.materials[0];mat.name=spec['asset']+' • hand-painted'
        nodes=mat.node_tree.nodes;link=mat.node_tree.links.new
        bs=nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=.78
        bs.inputs['Specular IOR Level'].default_value=.13
        path=tmp/(self.key+'.png')
        self.tex.save(path,compress_level=2)
        im=bpy.data.images.load(str(path));im.pack();path.unlink()
        tex=nodes.new('ShaderNodeTexImage');tex.image=im;tex.location=(-810,350)
        pigment=nodes.new('ShaderNodeVertexColor');pigment.layer_name='Col';pigment.location=(-700,-5)
        mul=nodes.new('ShaderNodeMixRGB');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=1;mul.location=(-365,280)
        link(pigment.outputs[0],mul.inputs[2]);link(tex.outputs[0],mul.inputs[1])
        link(mul.outputs[0],bs.inputs['Base Color']);link(tex.outputs['Alpha'],bs.inputs['Alpha'])
        link(mul.outputs[0],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=.115
        bpy.context.view_layer.update()
        stats=kit.stats(ob)
        print('STATS',stats,flush=True)
        assert stats['tris']<=spec['cap']
        bpy.ops.wm.save_as_mainfile(filepath=str(root/'dfkit'/(self.key+'.blend')),compress=True)

def fern(m):
    m.atlas(960,1024)
    for j in range(3):m.paste(j,320*j,0,paint.frond(j))
    # Three cohorts emerge around one crown. The oldest fronds drop to the leaf litter.
    for j in range(17):
        ring=0 if j<7 else 1 if j<13 else 2
        angle=j*2.39996+U(-.155,.155)
        d=ray(angle);side=ray(angle+pi/2)
        radius=[.83,.635,.325][ring]*U(.82,1.075)
        z=[.11,.42,.665][ring]*U(.73,1.1)
        arch=[.275,.248,.088][ring]*U(.88,1.13)
        roll=U(-.87,.87)
        sway=U(-.085,.085)
        w=[.155,.147,.116][ring]*U(.88,1.11)
        path=[]
        steps=4 if j<13 else 3
        for i in range(steps+1):
            t=i/steps
            p=d*(.022+radius*t**1.33)+Z*(t*z+arch*sin(t*pi))+side*sway*sin(t*pi)
            tangent=(d*(1.33*radius*t**.33)+Z*(z+pi*arch*cos(t*pi))).normalized()
            twist=roll*(t+.2)+.19*sin(7*t+j)
            axis=side*cos(twist)+tangent.cross(side)*sin(twist)
            path.append((p,axis*w,t))
        m.strip(path,(j+ring)%3,[.82,1.04,1.19][ring]*U(.88,1.13))

def tube(m,path,radii,n,role='bark',exposure=1):
    """Parallel transport section rings so there are no open joints at a bend."""
    base=len(m.v)
    tangent=(path[1]-path[0]).normalized()
    axis=tangent.cross(Y if abs(tangent.y)<.8 else X).normalized()
    for j,(p,rad) in enumerate(zip(path,radii)):
        tang=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
        axis=(axis-tang*axis.dot(tang)).normalized()
        ortho=tang.cross(axis)
        for k in range(n+1):
            a=2*pi*k/n
            pt=p+(axis*cos(a)+ortho*sin(a))*rad
            i=m.vert(pt,role,k/n,j/(len(path)-1),exposure*(.64+.49*j/(len(path)-1)))
            if j and k:
                m.faces.append((i-n-2,i-n-1,i,i-1))

def fan(m,a,b,w,roll,slot,gain,bend=.10,fold=False):
    """A twisted, bowed shoot, with a raised central rib where space allows."""
    d=(b-a).normalized()
    orient=d.cross(Z if abs(d.z)<.993 else X).normalized()
    ortho=d.cross(orient)
    tangent=orient*cos(roll)+ortho*sin(roll)
    normal=d.cross(tangent)
    points=[]
    for i in range(3):
        t=i*.5
        axis=(tangent*cos(t*.43)+normal*sin(t*.43))*w
        p=a.lerp(b,t)+normal*(bend*(b-a).length*sin(t*pi))
        points.append((p,axis,t))
    if not fold:
        m.strip(points,slot,gain)
        return
    for j,(p,axis,t) in enumerate(points):
        for k in range(3):
            v=p+axis*(k-1)+normal*(w*.29*(k==1))
            i=m.vert(v,slot,k*.5,t,gain*(.61+.48*t))
            if j and k:m.faces.append((i-4,i-3,i,i-1))

def shrub(m):
    key=m.key
    m.atlas(896,896)
    for k in range(4):m.paste(k,k%2*384,k//2*448,paint.twig(key,k))
    m.paste('bark',768,0,paint.grain(128,512,414))
    roots={'209':8,'242':7,'246':7,'098':7}[key]
    for j in range(roots):
        az=2.39996*j+U(-.20,.20)
        d=ray(az);side=Z.cross(d)
        frac=(j+.5)/roots
        run=.175+.48*frac**.7+U(-.076,.065)
        rise=1.17-.64*frac**1.5+U(-.081,.094)
        if key=='242':
            rise-=.09*frac
            run+=.21*frac
        if key=='246':
            rise+=d.x*.11
            run+=.09*frac
        if key=='098':
            rise+=.13*frac
            run-=.08*frac
        base=d*U(.029,.129)
        lean=side*U(-.16,.16)
        path=[base]
        for k in range(1,6):
            t=k/5
            path.append(base+d*(run*t+U(-.045,.045))+lean*t+side*U(-.064,.064)+Z*(rise*t**.91+U(-.038,.038)))
        tube(m,path,[.038,.029,.022,.016,.011,.004],5)
        for k in range(1,6):
            a=path[k]
            turn=(-1)**(j+k)*U(.68,1.82)
            out=ray(az+turn)
            b=a+out*U(.101,.177)+Z*U(.036,.135)
            c=b+ray(az+turn*.78)*U(.042,.123)+Z*U(.084,.167)
            if k==5:
                b=a+Z*.058+d*.035
                c=b+d*.041+Z*.072
            if k==1 and j%3==1: continue
            tube(m,[a,b,c],[.014,.008,.003],3)
            # The shoots grow around their own local axis, not around the origin.
            for h in range(6):
                angle=az+turn+2.39996*h+U(-.34,.34)
                node=a if h==0 else b if h in (1,2) else c
                direct=(ray(angle)*U(.44,1)+out*.51+Z*U(-.38,1.26)).normalized()
                if h==5:direct=(Z+ray(angle)*.49).normalized()
                size=U(.218,.372)*(1.02-.20*(k==5))*(.89 if key=='098' else 1)
                if h==0:size*=1.09
                light=U(.81,1.13)*(.79+.39*min(1,node.z))*(1+.095*node.x)
                fan(m,node,node+direct*size,.43*size,U(-1.55,1.55),R.randrange(4),light,U(-.2,.19),h<3)

builders={'106':fern,'209':shrub,'242':shrub,'246':shrub,'098':shrub}
if __name__=='__main__':
    for key in sys.argv[sys.argv.index('--')+1:]:
        m=Plant(key);builders[key](m);m.finish()
