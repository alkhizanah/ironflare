"""Alpine skis. Run paint.py, then Blender -P build.py -- 034 034-medium 034-high."""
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
D=Path('/home/siduck/ssd/tmp/skis_mif')
spec=json.loads((OUT.parent/'spec.json').read_text())['034']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
SIGNS=(-1,1)

def material(name):
    mat=bpy.data.materials.new('skis | '+name)
    mat.use_nodes=True
    tree=mat.node_tree
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(D/(name+'.jpg')))
    node.image.pack()
    node.location=(-520,270)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Bolt':.47,'Iron':.61,'Ash':.59,'Snow':.86}.get(name,.81)
    bs.inputs['Metallic'].default_value={'Bolt':.44,'Iron':.31}.get(name,0.)
    bs.inputs['Specular IOR Level'].default_value=.16
    tree.links.new(node.outputs[0],bs.inputs['Base Color'])
    mat.use_backface_culling=False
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
            h2=h+(.998 if m=='Grip' else length/.14)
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
    if m in WOOD:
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

FIT={'Heel','Toe','Track','Cuff'}
WOOD=set()
# Height at the turned nose, lean tangent, half-width at the waist, depth of scoop.
PAIRS=[(-.48,1.6736,-.05241,.039,.122),(.02,1.6756,.08749,.036,.103),(.50,1.6792,.03492,.040,.131)]
def origin(i,s,z):
    x,h,l,w,d=PAIRS[i]
    return V((x+s*.052+(z-.02)*l,0,z))
def blade(i,s):
    x,h,lean,w,d=PAIRS[i]
    # Thickness follows the tangent around the steam bend. End sections get
    # successively narrower to round the shovel in plan as well as in profile.
    rows=[(.018,.046,.015,0),(.718,w,.012,0),(1.299,.046,.014,0),
          (h-.219,.049,.009,.094),(h-.13,.050,-.009,.309),
          (h-.069,.048,-.009-d*.288,.606),(h-.028,.039,-.009-d*.597,.86),
          (h-.008,.023,-.009-d*.829,1.05),(h,.007,-d,1.17)]
    if tier:rows.insert(1,(.39,.042,.017,0))
    if tier==2:
        for j in [7,5]:
            mid=[(a+b)*.5 for a,b in zip(rows[j-1],rows[j])]
            mid[0]+=.00124;mid[1]+=.00123;mid[2]+=.00128
            rows.insert(j,tuple(mid))
    old=None;k=2*i+(s>0)
    for z,r,y,angle in rows:
        p=origin(i,s,z)+Y*y
        t=.0115 if z<1.34 else .0096-.0033*angle
        up=Y*cos(angle)+Z*sin(angle)
        row=[p+X*(a*r)+up*(t*b)-Z*(sin(angle)*t) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        if old:
            for j,m in enumerate(['Ash','Edge','Base','Edge']):
                n=(j+1)%4
                a,b=(k+.011)/6,(k+.989)/6
                if j%2:a,b=.009,.991
                face([old[j],old[n],row[n],row[j]],m,[(a,prev),(b,prev),(b,z/h),(a,z/h)])
        old=row;prev=z/h
    face(row,'Edge',FULL)
def blades():
    for i in range(3):
        for s in SIGNS:blade(i,s)
def binding(i,s):
    def point(x,y,z):
        return origin(i,s,z)+V((x,y,0))
    def plate(name,z0,z1,w,y,c):
        shape=[(-w,z0),(w,z0),(w,z1-c)]
        if c:shape.extend([(w-c,z1),(-w+c,z1)])
        shape.append((-w,z1-c))
        p=[point(x,y,z) for x,z in shape]
        q=[point(x,.004,z) for x,z in shape]
        face(p,name,[(.5+.984*x/(2*w),.008+.984*(z-z0)/(z1-z0)) for x,z in shape])
        for j in range(1,len(p)):
            n=(j+1)%len(p)
            face([p[j],q[j],q[n],p[n]],'Ring')
    plate('Toe',.801,.99,.027,-.015,.017)
    plate('Heel',.534,.604,.034,-.021,.008 if tier else 0.)
    face([point(x,-.004,z) for x,z in [(-.015,.591),(.015,.591),(.015,.859),(-.015,.859)]],'Track',FULL)
    count=[4,6,8][tier]
    last=None
    for j in range(count+1):
        t=pi*j/count
        x=-(.036+.016*sin(t))*cos(t);y=.011-.078*sin(t)
        z=.827+.026*sin(t)
        row=[point(x,y,z),point(x,y,z+.058),point(x*.87,y*.85,z+.056),point(x*.87,y*.85,z+.002)]
        if last:
            u=(j-1)/count;v=j/count
            face([last[0],row[0],row[1],last[1]],'Cuff',[(u,0),(v,0),(v,1),(u,1)])
            if tier:
                for k in [1,3]:
                    n=(k+1)%4
                    face([last[k],row[k],row[n],last[n]],'Leather')
        last=row
    if tier:
        for sign in SIGNS:
            p=point(.036*sign,-.011,.845)
            box(p,(.012,.036,.059),'Steel','tb')
    if tier==2:
        for xx,z in [(-.017,.564),(.017,.564),(.0,.953)]:
            p=point(xx,-.013,z)
            pipe([p,p-Y*.012],.0063,'Steel',4,caps='end')
def bindings():
    for i in range(3):
        for s in SIGNS:binding(i,s)
def pole(i,s):
    x,h,l,w,d=PAIRS[i]
    a=V((x+s*.17,-.08,.018));b=V((x+s*.204+l*.858,-.02,1.143))
    if i==0 and s<0:b.x=-.701
    if i==2 and s>0:b.x=.701
    if i==1 and s>0:b.x=.254
    if i==2 and s<0:b.x=.362
    def pos(z):return a+(b-a)*((z-a.z)/(b.z-a.z))
    pipe([a,pos(1.01)],.0096,'Steel',4 if tier<2 else 6)
    pipe([pos(.989),b],.024,'Grip',5 if not tier else 6,caps='end')
    # A bent doubled strip forms the leather lanyard, alongside the grip.
    strap=[(0,1.123),(.049,.979),(.04,.943),(.015,.957),(0,1.074)]
    if tier:strap=[(0,1.124),(.034,1.04),(.049,.979),(.045,.949),(.028,.945),(.017,.965),(0,1.074)]
    for j,(off,z) in enumerate(strap):
        t=j/(len(strap)-1)
        p=pos(z)+X*(s*(.014+off*(.641 if (i,s) in [(1,1),(2,-1)] else 1)))-Y*.004
        # Align the strip to each bend in the wrist loop to avoid a disappearing edge.
        ax,az=strap[max(0,j-1)]
        bx,bz=strap[min(j+1,len(strap)-1)]
        direction=(V((az-bz,0,s*(bx-ax))).normalized()+Y*.42)*.00476
        row=[p-direction,p+direction]
        if j:face([previous[0],previous[1],row[1],row[0]],'Leather',FULL)
        previous=row
    n=[6,8,11][tier]
    center=pos(.144)
    v=V((0,.985,.171))
    for j in range(n+1):
        t=tau*j/n
        q=X*cos(t)+v*sin(t)
        row=[center+q*.046-Z*.004,center+q*.056+Z*.004]
        if j:face([previous[0],previous[1],row[1],row[0]],'Ring',FULL)
        previous=row
    for u in [X,v] if tier else [X]:
        p=center-u*.053;q=center+u*.053
        k=(Z+V((.5,.3,0)))*.0037
        face([p-k,q-k,q+k,p+k],'Ring',FULL)
def poles():
    for i in range(3):
        for s in SIGNS:pole(i,s)
def powder():
    for i,(x,h,l,w,d) in enumerate(PAIRS):
        n=[8,12,16][tier]
        rows=[]
        rr=random.Random(405+i)
        for j in range(n):
            angle=j*tau/n
            dx=(.26799 if not j and i==2 else .28369 if i==0 and j==n//2 else rr.uniform(.218,.253))*cos(angle)
            dy=(.15862 if j==n//4 else .15868 if j==n*3//4 else rr.uniform(.128,.156))*sin(angle)
            a=V((x+dx,dy-.01,0))
            b=V((x+dx*.69,dy*.695-.015,rr.uniform(.036,.085)))
            rows.append([a,b])
        for j in range(n):
            k=(j+1)%n
            a,b=rows[j];p,q=rows[k]
            def outward(pt,up):
                return V(((pt.x-x)*2.19,(pt.y+.01)*4.8,up)).normalized()
            face([a,p,q,b],'Snow',norm=[outward(a,.7),outward(p,.7),outward(q,.866),outward(b,.866)])
            face([b,q,(x-.031,-.016,.095)],'Snow',norm=[outward(b,.866),outward(q,.866),Z])

def build(key):
    global rng,tier,verts,cache,faces,slots,mats,maps,normals
    tier=['034','034-medium','034-high'].index(key)
    rng=random.Random(337)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts=[];cache={};faces=[];slots=[];mats={};maps=[];normals=[]
    for fn in (blades,bindings,poles,powder):
        before=sum(len(f)-2 for f in faces)
        fn()
        print(fn.__name__,sum(len(f)-2 for f in faces)-before)
    count=sum(len(f)-2 for f in faces)
    cap=[924,1386,1848][tier]
    print('TRIS',key,count,cap,flush=True)
    assert count<=cap
    lo=V(map(min,zip(*verts)));hi=V(map(max,zip(*verts)))
    print(lo,hi)
    assert (lo-V(spec['lo'])).length<.002 and (hi-V(spec['hi'])).length<.002,(lo,hi)
    res=op_create_mesh(dict(name='Alpine skis',vertices=verts,faces=faces,uvs={'Larch':maps},materials=[material(m) for m in mats],materialIndices=slots,smooth=True))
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
