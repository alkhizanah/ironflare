"""Construction kit for the temporary works, structural steel and shoring studies.
Dimensions in metres, Z up. Reuse the DFKit box's six faces in local beam axes.
"""
from pathlib import Path
from math import sin, cos, pi, tau
import sys, json
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]/'kit'))
import dfkit
ROOT=Path.home()/'ssd/ironflare/rebuild323'
SPEC=json.loads((ROOT/'spec.json').read_text())
OUT=ROOT/'dfkit'
X,Y,Z=(V(p) for p in ((1,0,0),(0,1,0),(0,0,1)))
UV=((0,0),(1,0),(1,1),(0,1))

class Model:
    def __init__(self,num,tier,chart):
        self.num,self.t,self.chart=num,tier,chart
        self.verts,self.faces,self.maps,self.labels,self.groups=[],[],[],[],[]
        self.weld={}
        ob=dfkit.box('Local beam',(1,1,1),(0,0,-.5))
        ob.data.update()
        self.sides=[]
        for f in ob.data.polygons:
            normal=f.normal.copy()
            axis=max(range(3),key=lambda a:abs(normal[a]))
            key=('lr','fb','du')[axis][int(normal[axis]>0)]
            self.sides.append((key,axis,[ob.data.vertices[j].co.copy() for j in f.vertices]))
        bpy.data.objects.remove(ob,do_unlink=True)

    def face(self,tex,p,n=None,uv=None,group=None):
        uv=uv if uv is not None else UV[:len(p)]
        assert len(uv)==len(p)
        if n is not None and (V(p[1])-V(p[0])).cross(V(p[2])-V(p[0])).dot(n)<0:p=p[::-1];uv=uv[::-1]
        ids=[]
        for v in p:
            key=(group,tuple(round(a,6) for a in v))
            if key not in self.weld:
                self.weld[key]=len(self.verts)
                self.verts.append(tuple(v))
            ids.append(self.weld[key])
        self.faces.append(ids)
        self.maps.extend(self.chart.uv(tex,*a) for a in uv)
        self.labels.append(self.chart.roles[tex])
        self.groups.append(group)

    def block(self,tex,c,dims,hide='',faces=None,basis=(X,Y,Z),grain=None):
        c=V(c)
        faces=faces or {}
        for key,j,pts in self.sides:
            if key in hide:continue
            a,b=sorted([i for i in range(3) if i!=j],key=lambda i:-(100 if i==grain else dims[i]))
            p=[c+sum((basis[i]*(v[i]*dims[i]) for i in range(3)),V()) for v in pts]
            tc=[(v[a]+.5,v[b]+.5) for v in pts]
            self.face(faces.get(key,tex),p,basis[j]*pts[0][j],tc)
    def box(self,tex,x,X,y,Y,z,Z,*args,**kw):
        assert x<X and y<Y and z<Z,(tex,x,X,y,Y,z,Z)
        self.block(tex,((x+X)/2,(y+Y)/2,(z+Z)/2),(X-x,Y-y,Z-z),*args,**kw)

    def axes(self,start,end,up=Z):
        a=V(start)
        b=V(end)
        u=(b-a).normalized()
        if abs(u.dot(up))>.999:up=Y
        v=up.cross(u).normalized()
        w=u.cross(v)
        return a,b,u,v,w

    def bar(self,k,p,q,b,h,hide='lr',up=Z,faces=None):
        a,b1,u,v,w=self.axes(p,q,up)
        self.block(k,(a+b1)*.5,((a-b1).length,b,h),hide,faces,(u,v,w),grain=0)

    def shaft(self,k,p,q,r,n,caps='',end=None,smooth=True):
        a,b,u,v,w=self.axes(p,q)
        D=[v*cos(tau*(j+.5)/n)+w*sin(tau*(j+.5)/n) for j in range(n)]
        lo,hi=([c+z*r for z in D] for c in (a,b))
        group=len(self.faces)+1 if smooth else None
        for i in range(n):
            j=(i+1)%n
            self.face(k,[lo[i],hi[i],hi[j],lo[j]],D[i]+D[j],
                      [(0,i/n),(1,i/n),(1,(i+1)/n),(0,(i+1)/n)],group)
        uv=[(.5+.499*z.dot(v),.5+.499*z.dot(w)) for z in D]
        if 'a' in caps:self.face(end or k,lo,-u,uv)
        if 'b' in caps:self.face(end or k,hi,u,uv)

    def rolled(self,a,b,width,height,t=.025,web=.025,up=Z,flange='flange',body='web',caps=False):
        a,b,u,v,w=self.axes(a,b,up)
        x,y,z=width/2,height/2,web/2
        P=[(-x,-y),(x,-y),(x,-y+t),(z,-y+t),(z,y-t),(x,y-t),
           (x,y),(-x,y),(-x,y-t),(-z,y-t),(-z,-y+t),(-x,-y+t)]
        lo,hi=([c+v*i+w*j for i,j in P] for c in (a,b))
        for i in range(len(P)):
            j=(i+1)%len(P)
            self.face(body if i in (3,9) else flange,[lo[i],hi[i],hi[j],lo[j]],(lo[j]-lo[i]).cross(u))
        if caps:
            tc=[(.5+i/width,.5+j/height) for i,j in P]
            for c,n in ((lo,-u),(hi,u)):
                for i,j,l,h in ((0,1,2,11),(3,4,9,10),(5,6,7,8)):
                    self.face(flange,[c[o] for o in (i,j,l,h)],n,[tc[o] for o in (i,j,l,h)])

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def save(self,path,caps):
        key=self.num+('','-medium','-high')[self.t]
        print('MODEL',key,self.count(),caps[self.t],flush=True)
        if '--measure' in sys.argv:return
        mesh=bpy.data.meshes.new(SPEC[self.num]['asset']+' sections')
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        ob=bpy.data.objects.new(SPEC[self.num]['asset'],mesh)
        bpy.context.collection.objects.link(ob)
        ob.select_set(True)
        bpy.context.view_layer.objects.active=ob
        image=bpy.data.images.load(str(path))
        image.pack()
        mesh.uv_layers.new(name='Surface charts').data.foreach_set('uv',[z for uv in self.maps for z in uv])
        labs=sorted(set(self.labels))
        for lab in labs:
            rough,metal=self.chart.settings[lab]
            m=bpy.data.materials.new(self.num+' | '+lab)
            m.use_nodes=True
            surf=m.node_tree.nodes.get('Principled BSDF')
            surf.inputs['Roughness'].default_value=rough
            surf.inputs['Metallic'].default_value=metal
            surf.inputs['Specular IOR Level'].default_value=.24
            im=m.node_tree.nodes.new('ShaderNodeTexImage')
            im.image=image
            im.location=(-500,265)
            m.node_tree.links.new(im.outputs[0],surf.inputs['Base Color'])
            mesh.materials.append(m)
        for f,k,group in zip(mesh.polygons,self.labels,self.groups):
            f.material_index=labs.index(k)
            f.use_smooth=group is not None
        assert not mesh.validate()
        stats=dfkit.stats(ob)
        assert stats['tris']==self.count()<=caps[self.t]
        for j in range(3):
            for mode,attr in ((min,'lo'),(max,'hi')):
                found=mode(p[j] for p in self.verts)
                assert abs(found-SPEC[self.num][attr][j])<.0001,(attr,j,found,SPEC[self.num][attr][j])
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',
                                  export_animations=False,export_yup=True)

def build(num,caps,model,paint):
    dest=Path.home()/'ssd/tmp'/(SPEC[num]['asset'].split('/')[-1]+'_dfkit')
    dest.mkdir(exist_ok=True)
    path=dest/(num+'.jpg')
    if '--measure' not in sys.argv:paint.write(path)
    for tier in ([2] if '--high' in sys.argv else range(1 if '--low' in sys.argv else 3)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory=str(dest)
        ob=Model(num,tier,paint)
        model(ob)
        ob.save(path,caps)
