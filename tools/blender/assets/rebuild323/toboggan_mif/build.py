"""Alpine toboggan. Run paint.py, then Blender -P build.py -- 038 038-medium 038-high."""
import json,sys
from pathlib import Path
from math import pi,sin,cos,tau
from mathutils import Vector as V
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import random
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
D=Path('/home/siduck/ssd/tmp/toboggan_mif')
spec=json.loads((OUT.parent/'spec.json').read_text())['038']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
SIGNS=(-1,1)

def material(name):
    mat=bpy.data.materials.new('toboggan | '+name)
    mat.use_nodes=True
    tree=mat.node_tree
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(D/(name+'.jpg')))
    node.image.pack()
    node.location=(-520,270)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Bolt':.47,'Iron':.61,'Top':.74,'Snow':.86}.get(name,.81)
    bs.inputs['Metallic'].default_value={'Bolt':.44,'Iron':.31}.get(name,0.)
    bs.inputs['Specular IOR Level'].default_value=.16
    tree.links.new(node.outputs[0],bs.inputs['Base Color'])
    return mat.name

def face(pts,mat,uv=None,norm=None):
    def index(p):
        v=tuple(p)
        if v not in cache:
            cache[v]=len(verts)
            verts.append(v)
        return cache[v]
    pts=list(map(V,pts))
    if uv is None:
        n=(pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
        t=Z if abs(n.z)<.83 else Y
        i=t.cross(n).normalized()
        j=n.cross(i)
        uv=[(.123+p.dot(i)/.48,.237+p.dot(j)/.48) for p in pts]
    faces.append([index(q) for q in pts])
    maps.append(uv)
    slots.append(mats.setdefault(mat,len(mats)))
    normals.extend(norm if norm else [(0,0,0)]*len(pts))

def pipe(path,r,m,n,guide=X,caps=False,smooth=True,end=None):
    path=list(map(V,path))
    axis=guide
    h=0
    cyclic=[]
    for j,p in enumerate(path):
        a=(p-path[j-1]).normalized() if j else V((0,0,0))
        b=(path[j+1]-p).normalized() if j<len(path)-1 else V((0,0,0))
        v=(a+b).normalized()
        if abs(axis.dot(v))>.99:axis=Y if abs(v.y)<.94 else Z
        side=v.cross(axis).normalized()
        axis=side.cross(v)
        directions=[axis*cos(i*tau/n)+side*sin(i*tau/n) for i in range(n)]
        radius=r[j] if isinstance(r,list) else r
        ring=[p+d*radius for d in directions]
        if j:
            length=(path[j]-path[j-1]).length
            h2=h+length/(.117 if m=='Hemp' else .388)
            for i in range(n):
                k=(i+1)%n
                uv=[(i/n,h),((i+1)/n,h),((i+1)/n,h2),(i/n,h2)]
                ns=[prev[i],prev[k],directions[k],directions[i]] if smooth else None
                face([lower[i],lower[k],ring[k],ring[i]],m,uv,ns)
            h=h2
        cyclic.append(ring)
        lower=ring
        prev=directions
    if caps:
        for row in ([cyclic[-1]] if caps=='end' else [cyclic[0][::-1],cyclic[-1]]):
            uv=[(.5+.496*cos(i*tau/n),.5+.496*sin(i*tau/n)) for i in range(n)]
            face(row,end or m,uv)

def chamfer(w,h,c):
    return [(-w+c,-h),(w-c,-h),(w,-h+c),(w,h-c),(w-c,h),(-w+c,h),(-w,h-c),(-w,-h+c)]


FULL=[(.002,.002),(.998,.002),(.998,.998),(.002,.998)]
def surface(p,m,along=None):
    p=list(map(V,p))
    tangent=(p[1]-p[0]).normalized()
    cross=(p[3]-p[0]).normalized()
    w=(p[1]-p[0]).length
    h=(p[3]-p[0]).length
    if m=='Batten':face(p,m,[(.002,.002),(.002,.998),(.998,.998),(.998,.002)])
    elif m in WOOD:
        if w>h: tangent,cross=cross,tangent;w,h=h,w
        length=max(3.1,h*1.022)
        x=rng.uniform(.015,max(.017,.97-w/1.62))
        y=rng.uniform(.003,max(.004,.987-h/length))
        face(p,m,[(x+(q-p[0]).dot(tangent)/1.62,y+(q-p[0]).dot(cross)/length) for q in p])
    else:face(p,m,FULL if m in FIT else None)

def beam(a,b,w,h,m,guide=Z,ends=True,c=0):
    a,b=V(a),V(b)
    v=(b-a).normalized()
    if abs(v.dot(guide))>.99:guide=X
    i=guide.cross(v).normalized()
    j=v.cross(i)
    shape=chamfer(w/2,h/2,c) if c else [(u*w/2,t*h/2) for u,t in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    p,q=[[loc+i*u+j*t for u,t in shape] for loc in (a,b)]
    for k in range(len(shape)):
        l=(k+1)%len(shape)
        surface([p[k],p[l],q[l],q[k]],m)
    if ends:
        for row in [p[::-1],q]:face(row,ends if isinstance(ends,str) else m)

def box(center,d,m,skip='',sides=None):
    x,y,z=center
    a,b,c=[i/2 for i in d]
    p=[V((x+i*a,y+j*b,z-c)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    q=[v+2*c*Z for v in p]
    for k,s in enumerate('frbl'):
        l=(k+1)%4
        if s not in skip:surface([p[k],p[l],q[l],q[k]],(sides or {}).get(s,m))
    if 't' not in skip:surface(q,(sides or {}).get('t',m))
    if 'd' not in skip:surface(p[::-1],(sides or {}).get('d',m))

WOOD=set()
FIT={'Column','Runner','Inside','Batten'}
def runners():
    # Steam-bent chestnut. Sweep a square section along an elliptical nose,
    # with continuous grain and tangent normals carried around the bend.
    n=[9,12,16][tier]
    def sample(t):
        p=V((0,-.279-.183*sin(t),.1612-.142*cos(t)))
        up=V((0,.142*sin(t),.183*cos(t))).normalized()
        return p,up
    lo=2.;hi=2.57
    for _ in range(26):
        p,u=sample((lo+hi)/2)
        if (p-.021*u).z<.27749:lo=(lo+hi)/2
        else:hi=(lo+hi)/2
    for s in SIGNS:
        prev=None;length=0
        for j in range(-1,n+1):
            p,up=sample(max(0,j)*hi/n)
            if j<0:p.y=.4787
            p+=X*(s*.2)
            ring=[p+X*(.025*a)+up*(b*.021) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            if prev:
                old=length
                length+=(p-last).length/1.235
                for k,m in enumerate(['Iron' if j<2 else 'Bow','Track','Inside','Track']):
                    l=(k+1)%4
                    side=(k==1)
                    a,b=(.999,.001) if side else (.001,.999)
                    ns=([previous_up*(-1 if k==0 else 1)]*2+[up*(-1 if k==0 else 1)]*2) if k in (0,2) else None
                    face([prev[k],prev[l],ring[l],ring[k]],m,[(a,old),(b,old),(b,length),(a,length)],ns)
                if tier and j<=2:
                    for a in [s]:
                        f=.0247*a*X
                        q=last+f-previous_up*.021
                        b=p+f-up*.021
                        pts=[q,b,b+up*.004,q+previous_up*.004]
                        if a>0:pts.reverse()
                        face(pts,'Iron',FULL)
            else:face(ring[::-1],'Cut0',FULL)
            prev=ring;last=p;previous_up=up
        face(ring,'Cut4',FULL)

def seat():
    for s in SIGNS:
        x=.2*s
        for y in [-.25,.31]:
            box((x,y,.11),(.04,.063,.154),'Column','td')
        # Rail runs under the outside slat, then kicks up to join the curl.
        lower=None
        for y,z,v in [(.45,.19,.001),(-.317,.194,.88),(-.436,.225,.999)]:
            row=[V((x+a*.022,y,z+b*.021)) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            if lower:
                for j in range(4):
                    k=(j+1)%4
                    m=('Runner','Side','Lip'+str(int(s>0)),'Side')[j]
                    face([lower[j],lower[k],row[k],row[j]],m,[(.003,1-last),(.997,1-last),(.997,1-v),(.003,1-v)])
            else:face(row[::-1],'Cut3',FULL)
            lower=row;last=v
        face(row,'Cut1',FULL)
    for k in range(5):
        x=(k-2)*.072
        shape=chamfer(.032,.0155,.0048)
        if not tier:shape=[(-.032,-.0155),(.032,-.0155),*shape[3:7]]
        a,b=[[V((x+u,y,.186+v)) for u,v in shape] for y in (.452,-.32)]
        for j in range(len(shape)):
            l=(j+1)%len(shape)
            uv=[(.5+shape[j][0]/.064),(.5+shape[l][0]/.064)]
            if shape[j][1]>0 and shape[l][1]>0:
                U,W=[(k+.01+.98*t)/5 for t in uv]
                face([a[j],a[l],b[l],b[j]],'Ash',[(U,.999),(W,.999),(W,.001),(U,.001)])
            else:face([a[j],a[l],b[l],b[j]],'Column',FULL)
        for row in [a[::-1],b]:
            face(row,'Cut'+str(k),[(.5+(p.x-x)/.065,.5+(p.z-.186)/.032) for p in row])
    for y in [-.25,.31]:
        box((0,y,.213),(.433,.041,.023),'Column','',{'t':'Batten'})
        if tier:
            box((0,y,.165),(.407,.044,.024),'Runner','t')
        if tier==2:
            for x in [-.201,-.144,-.072,0,.072,.144,.201]:
                ring=[V((x+.0064*sin(t*tau/7),y+.0064*cos(t*tau/7),.2257)) for t in range(7)]
                face(ring[::-1],'Iron')
    for x,y in [(-.201,.397),(.199,-.191),(-.204,.188)][:3 if tier else 1]:
        c=V((x,y,.213 if y>0 else .215))
        n=5 if tier<2 else 7
        for j in range(n):
            def rim(i):
                t=tau*i/n
                return c+V((.021*cos(t),.047*sin(t),-.0045))
            face([rim(j),rim(j+1),c+Z*.001],'Snow')

def tow():
    pipe([(-.202,-.434,.223),(.202,-.434,.223)],.015,'Runner',[6,8,10][tier])
    # One slack rope. Catenary endpoints seat inside both hitches.
    n=[8,12,16][tier];path=[]
    for j in range(n+1):
        t=2*j/n-1
        path.append(V((.19*t,-.461-.030*sin(pi*t)**2-.015*t*t,.054+.17*t*t)))
    pipe(path,.0079,'Hemp',[3,4,5][tier],guide=Y)
    for s in SIGNS:
        # The lashings wrap over the runner, then the towline threads under
        # the outer turn. Both ends are tied on the same transverse dowel.
        a=V((s*.20,-.446,.215))
        U=V((0,-.896,.444));T=V((0,.444,.896))
        for turn in range(1 if not tier else 2):
            steps=6 if not tier else (8 if tier==1 else 10)
            for j in range(steps+1):
                t=pi*(1.19-1.38*j/steps)
                r=(.03 if not turn else .035)
                p=a+X*(.025*cos(t))+U*(r*sin(t))
                p+=T*((.012 if turn else -.013)*cos(t))
                h=.014 if not turn else .009
                row=[p-T*h,p+T*h]
                if j:
                    u=(j-1)/steps;v=j/steps
                    face([lower[0],row[0],row[1],lower[1]],'Knot',[(u,0),(v,0),(v,1),(u,1)])
                lower=row

def build(key):
    global rng,tier,verts,cache,faces,slots,mats,maps,normals
    tier=['038','038-medium','038-high'].index(key)
    rng=random.Random(337)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts=[];cache={};faces=[];slots=[];mats={};maps=[];normals=[]
    for fn in (runners,seat,tow):
        before=sum(len(f)-2 for f in faces)
        fn()
        print(fn.__name__,sum(len(f)-2 for f in faces)-before)
    count=sum(len(f)-2 for f in faces)
    cap=[456,684,912][tier]
    print('TRIS',key,count,cap,flush=True)
    assert count<=cap
    end=min(y for x,y,z in verts)
    verts=[(x,y+(-.50278-end)*max(0,min(1,(-y-.481)/(-end-.481))),z) for x,y,z in verts]
    lo=V(map(min,zip(*verts)));hi=V(map(max,zip(*verts)))
    print(lo,hi)
    assert (lo-V(spec['lo'])).length<.002 and (hi-V(spec['hi'])).length<.002,(lo,hi)
    res=op_create_mesh(dict(name='Alpine toboggan',vertices=verts,faces=faces,uvs={'Larch':maps},materials=[material(m) for m in mats],materialIndices=slots,smooth=True))
    assert not res.get('zeroAreaFaces'),res
    obj=bpy.data.objects[res['name']]
    mesh=obj.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==count
    assert all(tuple(poly.vertices)==tuple(f) for poly,f in zip(mesh.polygons,faces))
    custom=[tuple(n) if any(n) else tuple(poly.normal) for poly in mesh.polygons for n in normals[poly.loop_start:poly.loop_start+poly.loop_total]]
    mesh.normals_split_custom_set(custom)
    assert all(i.packed_file for i in bpy.data.images if i.type=='IMAGE' and i.source=='FILE')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)
for key in sys.argv[sys.argv.index('--')+1:]:build(key)
