"""Build the staged alpine fingerpost.

blender -b -t 1 --factory-startup --python-exit-code 1 -P \
    tools/blender/assets/rebuild323/finger_dfkit/finger.py -- 015 015-medium 015-high
"""
import sys
import json
from math import pi, tau, cos, sin, radians
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
import pigments

OUT=Path.home()/'ssd/ironflare/rebuild323/dfkit'
SPEC=json.loads((OUT.parent/'spec.json').read_text())['015']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
PAIR=(-1,1)


class Post:
    def __init__(self,tier):
        self.tier=tier
        self.verts=[]
        self.faces=[]
        self.mats=[]
        self.uv=[]
        self.smooth=[]
        self.weld={}

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,key,pts,normal,axis=Z,uv=None,smooth=None):
        pts=[V(p) for p in pts]
        n=(pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
        assert n.length>.99
        if n.dot(normal)<0:
            pts.reverse()
            n=-n
            if uv is not None:
                uv=uv[::-1]
        if uv is None:
            v=axis.normalized()
            if abs(n.dot(v))>.99:
                v=Y if abs(n.y)<.99 else X
            u=v.cross(n).normalized()
            v=n.cross(u).normalized()
            if key=='Powder':
                uv=[((p.x+.23*p.z)/.55,(p.y+.29*p.z)/.55) for p in pts]
            elif key=='Marker':
                uv=[((p.dot(u)+.1)/.20, (p.z-.95)/.12) for p in pts]
            else:
                uv=[(p.dot(u)/.49+.29, p.dot(v)/1.26) for p in pts]
        ids=[]
        for p in pts:
            token=(smooth,tuple(p))
            if token not in self.weld:
                self.weld[token]=len(self.verts)
                self.verts.append(tuple(p))
            ids.append(self.weld[token])
        self.faces.append(ids)
        self.mats.append(key)
        self.uv.extend(uv)
        self.smooth.append(smooth is not None)

    def finish(self,label):
        me=bpy.data.meshes.new('Fingerpost')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        ob=bpy.data.objects.new('Alpine trail sign',me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active=ob
        ob.select_set(True)
        uv=me.uv_layers.new(name='Paint and grain')
        uv.data.foreach_set('uv',[q for p in self.uv for q in p])
        for key in sorted(set(self.mats)):
            me.materials.append(pigments.material(key))
        for f,mat,smooth in zip(me.polygons,self.mats,self.smooth):
            f.material_index=me.materials.find(mat)
            f.use_smooth=smooth
        for axis in range(3):
            a=min(p[axis] for p in self.verts)
            b=max(p[axis] for p in self.verts)
            assert abs(a-SPEC['lo'][axis])<.002 and abs(b-SPEC['hi'][axis])<.002,(axis,a,b)
        assert not me.validate(verbose=True)
        assert all(f.area>1e-7 for f in me.polygons)
        bpy.context.scene['triangles']=self.count()
        bpy.context.scene['recipe']='alpine/finger'
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(label+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(label+'.glb')),export_format='GLB',
            export_image_format='JPEG',export_jpeg_quality=93,export_yup=True,export_animations=False)


def cut_square(half,d):
    a=half-d
    return [(-a,-half),(a,-half),(half,-a),(half,a),(a,half),(-a,half),(-half,a),(-half,-a)]


def column(s,key,half,d,low,high,caps=''):
    outline=cut_square(half,d)
    ob=k.sweep(key,outline,high-low,(0,0,low),axis='z')
    for f in ob.data.polygons:
        if f.normal.z>.9 and 't' not in caps or f.normal.z<-.9 and 'b' not in caps:
            continue
        pts=[ob.data.vertices[i].co for i in f.vertices]
        if key=='Marker' and abs(f.normal.z)>.9:
            s.face(key,pts,f.normal,uv=[(.5+p.x*4.8,.5+p.y*4.8) for p in pts])
        else:
            s.face(key,pts,f.normal)
    bpy.data.objects.remove(ob,do_unlink=True)


def bands(s,rows,center,group):
    for a,b in zip(rows,rows[1:]):
        for i,p in enumerate(a):
            j=(i+1)%len(a)
            s.face('Powder',[p,a[j],b[j],b[i]],V((p.x,p.y,.25)),smooth=group)
    for i,p in enumerate(rows[-1]):
        s.face('Powder',[p,rows[-1][(i+1)%len(rows[-1])],center],Z,smooth=group)


def timber(s):
    column(s,'Larch',.08,.014,.105,2.337)
    column(s,'Edge',.111,.013,2.326,2.39,'b')
    if s.tier:
        column(s,'Edge',.099,.012,2.303,2.33,'b')
    column(s,'Marker',.098,.011,.95,1.07,'tb')
    rows=[]
    for r,z in [(1,2.388),(.76,2.438)][:1+int(s.tier>0)]:
        rows.append([V((r*x,r*y,z+(.002+.004*sin(i*1.68) if r<1 else 0))) for i,(x,y) in enumerate(cut_square(.111,.013))])
    bands(s,rows,V((.003,-.006,2.4634)),'cap')


def drift(s):
    n=(13,17,23)[s.tier]
    rows=[]
    layers=([(1,0),(.732,.124),(.4,.202)],
            [(1,0),(.81,.10),(.60,.157),(.32,.229)],
            [(1,0),(.88,.06),(.73,.129),(.52,.188),(.30,.235)])[s.tier]
    for j,(r,h) in enumerate(layers):
        row=[]
        for i in range(n):
            a=i*tau/n+.088*j+.028*sin(17*i+7*j)
            radius=r*(1+.052*cos(4*a+.5)+.052*sin(3*a+2)+.043*sin(21*a-7*j))
            z=h if j==0 else h+.025*cos(5*a-j*2)+.015*sin(13*a+j*.3)
            row.append(V((.51*radius*cos(a),.451*radius*sin(a),z)))
        rows.append(row)
    bands(s,rows,V((0,0,.247)),'mound')


def fixture(s,U,W,z,side):
    # A low-profile steel stirrup wraps the rectangular post, with a
    # weathered rivet near the fixed end. Both cheeks join this stirrup.
    if side==-1:
        h=.061
        ob=k.box('Mount',(.165,.165,h),(0,0,z-h*.5))
        for f in ob.data.polygons:
            if abs(f.normal.z)>.99:
                continue
            pts=[ob.data.vertices[i].co for i in f.vertices]
            T=Z.cross(f.normal)
            uv=[(.327+1.78*p.dot(T),.5+(p.z-z)/h) for p in pts]
            s.face('Clamp',pts,f.normal,uv=uv)
        bpy.data.objects.remove(ob,do_unlink=True)
    # Two folded iron straps sit against each blade and return to the post.
    # The bend angle is adjusted to the actual post face at each heading.
    N=side*W
    c=V((0,0,z))
    h=.064
    root=.082/max(abs(N.x),abs(N.y))
    start=-.014
    end=.202
    def point(u,v,d):
        return c+U*u+N*v+Z*h*d
    line=[(start,root),(.124,.034),(end,.034)]
    outer=[(point(u,v,-.5),point(u,v,.5)) for u,v in line]
    inner=[(a-.010*N,b-.010*N) for a,b in outer]
    def uv(u,d):
        return ((u-start)/(end-start),d+.5)
    for i in range(2):
        a,b=outer[i]
        d,e=outer[i+1]
        f,g=inner[i]
        j,l=inner[i+1]
        a0,a1=line[i][0],line[i+1][0]
        mapping=[uv(a0,-.5),uv(a1,-.5),uv(a1,.5),uv(a0,.5)]
        s.face('Clamp',[a,d,e,b],N,uv=mapping)
        if i==0:
            s.face('Clamp',[f,j,l,g],-N,uv=mapping)
        s.face('Clamp',[b,e,l,g],Z,axis=U)
        s.face('Clamp',[a,d,j,f],-Z,axis=U)
    for i,normal in [(0,-U),(2,U)]:
        a,b=outer[i]
        d,e=inner[i]
        s.face('Clamp',[a,b,e,d],normal)
    if s.tier:
        # The stepped head uses the very same island as the small baked bolt.
        u=start+.817*(end-start)
        n=6 if s.tier==2 else 4
        center=point(u,.0339,0)
        uv=lambda a:(.817+.063*cos(a),.5+.19*sin(a))
        axes=[tau*i/n+pi/6 for i in range(n)]
        wheel=[U*cos(a)+Z*sin(a) for a in axes]
        a0=[center+.015*t for t in wheel]
        a1=[center+.012*t+N*.007 for t in wheel]
        for i,p in enumerate(a0):
            j=(i+1)%n
            s.face('Clamp',[p,a0[j],a1[j],a1[i]],wheel[i],uv=[(.809,.49),(.829,.49),(.829,.51),(.809,.51)])
        s.face('Clamp',a1,N,uv=[uv(a) for a in axes])


def ridge(s,idx,U,W,z,length):
    # Snow thins above the clipped outer corner. Each windward lip retains a
    # different profile, leaving a strip of bare wood under the white crest.
    n=(3,5,8)[s.tier]
    rows=[]
    for i in range(n+1):
        t=i/n
        x=.075+(length-.154)*t
        top=.036+.007*sin(14*t+idx)+.004*cos(23*t+idx*4)
        spread=.032+.004*cos(19*t+idx)
        if i in (0,n):
            top=.018
            spread=.023
        base=x*U+(z-.002+.001*cos(12*t+idx))*Z
        rows.append([base-spread*W,base+top*Z+.003*sin(idx+i)*W,base+spread*W])
    for a,b in zip(rows,rows[1:]):
        for j in (0,1):
            s.face('Powder',[a[j],b[j],b[j+1],a[j+1]],Z,smooth=idx)
    for row,sign in [(rows[0],-1),(rows[-1],1)]:
        s.face('Powder',row,U*sign,smooth=idx)


def blades(s):
    for idx,(z,angle,h) in enumerate([(2.16,162,.20),(1.88,-18,.20),(1.60,-140,.20),(1.38,42,.18)]):
        a=radians(angle)
        U=V((cos(a),sin(a),0))
        W=V((-sin(a),cos(a),0))
        # Hold the extreme corners against the measured game envelope.
        bound=(.73721,.73721,.49949,.50513)[idx]
        axis=0 if idx<2 else 1
        x1=(bound-.025*abs(W[axis]))/abs(U[axis])
        x0=.066
        bot=z-h*.5
        top=z+h*.5
        outline=[(x0,bot),(x1,bot),(x1,top-.065),(x1-.065,top),(x0,top)]
        if s.tier==2:
            outline[1:2]=[(x1-.009,bot),(x1,bot+.009)]
        ob=k.sweep('Blade',outline,.05)
        for f in ob.data.polygons:
            pts=[ob.data.vertices[i].co for i in f.vertices]
            n=f.normal
            if n.x<-.98:
                continue
            world=[U*p.x+W*p.y+Z*p.z for p in pts]
            normal=U*n.x+W*n.y+Z*n.z
            if abs(n.y)>.98:
                slot=idx
                uv=[(.015+.97*(p.x-x0)/(x1-x0), (slot+.045+.91*(p.z-bot)/h)/4) for p in pts]
                s.face('Limewash',world,normal,uv=uv)
            else:
                s.face('Edge',world,normal,axis=U)
        bpy.data.objects.remove(ob,do_unlink=True)
        ridge(s,idx,U,W,top-.001,x1)
        for side in PAIR:
            fixture(s,U,W,z,side)


def build(label):
    tier=['015','015-medium','015-high'].index(label)
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.temporary_directory='/home/siduck/ssd/tmp'
    s=Post(tier)
    for component in (timber,drift,blades):
        n=s.count()
        component(s)
        print(label,component.__name__,s.count()-n,flush=True)
    print('Triangle count',s.count(),flush=True)
    assert s.count()<=(428,642,856)[tier]
    s.finish(label)


for label in sys.argv[sys.argv.index('--')+1:]:
    build(label)
