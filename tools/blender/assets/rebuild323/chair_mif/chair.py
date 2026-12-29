"""Vintage detachable three-seat carrier. Run paint.py, then Blender -P chair.py -- 010 010-medium 010-high."""
import json,sys,random
from pathlib import Path
from math import pi,sin,cos,tau
from mathutils import Vector as V
import bpy
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
D=Path('/home/siduck/ssd/tmp/chair_mif')
spec=json.loads((OUT.parent/'spec.json').read_text())['010']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
QUAD=[(.002,.002),(.998,.002),(.998,.998),(.002,.998)]
SIGNS=(-1,1)

def material(name):
    mat=bpy.data.materials.new('Carrier | '+name)
    mat.use_nodes=True
    tree=mat.node_tree
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(D/(name+'.jpg')))
    node.image.pack()
    node.location=(-520,270)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Pine':.42,'Nickel':.35,'Iron':.52,'Hawser':.47,'Larch':.50}.get(name,.7)
    bs.inputs['Metallic'].default_value={'Nickel':.46,'Iron':.33,'Hawser':.52,'Jaw':.31,'Strands':.18}.get(name,.0)
    bs.inputs['Specular IOR Level'].default_value=.24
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
            h2=h+length/(.47 if m=='Hawser' else .55)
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

def box(c,d,m,caps=True,front=None,rear=None,side=None):
    c=V(c)
    w,a,h=[k*.5 for k in d]
    p=[c+X*(i*w)+Y*(j*a)-Z*h for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    q=[v+Z*h*2 for v in p]
    for i in range(4):
        j=(i+1)%4
        name=front if i==0 else rear if i==2 else side
        face([p[i],p[j],q[j],q[i]],name or m,QUAD if name else None)
    if caps:
        face(p[::-1],m)
        face(q,m)

def casting(axis, rings):
    # Rolled front and side shoulders narrow into the dark split. The open
    # gap reveals the real haul sleeve between the two forged bodies.
    rows=[]
    for z,w,d in rings:
        rows.append([V((axis+sx*w,-.01+sy*d,z))
                     for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))])
    face(rows[0][::-1],'Iron')
    face(rows[-1],'Iron')
    for lower, upper in zip(rows,rows[1:]):
        for i in range(4):
            j=(i+1)%4
            pt=[lower[i],lower[j],upper[j],upper[i]]
            if i%2:
                uv=[(.5+(v.y+.01)/.292,(v.z-3.59)/.354) for v in pt]
                face(pt,'Jaw',uv)
            else:
                uv=[(.5+(v.x-axis)/.358,(v.z-3.59)/.354) for v in pt]
                face(pt,'Casting',uv)


def hanger():
    # The game places this chair on an off-center carrier. Keep the jaw
    # axis at x=.466 while the lower bearing meets the middle of the frame.
    # Match alpinelift.fit at the midpoint of each span. Both chair yaw
    # choices put this sleeve on the uphill or downhill cable respectively.
    axis=1.82*1.3-1.9
    cable_z=3.84
    paths=[
        (0,.393,1.834),(.001,.467,1.977),(.006,.497,2.128),
        (.021,.476,2.329),(.093,.36,2.581),(.281,.088,2.999),
        (.405,.009,3.27),(.456,-.01,3.461),(.466,-.01,3.631)]
    if tier:
        def bez(a,b,c,t):return (1-t)**2*V(a)+2*t*(1-t)*V(b)+t*t*V(c)
        n=2 if tier==1 else 3
        centers=[(V(p)+V(q))*.5 for p,q in zip(paths,paths[1:])]
        curve=[V(paths[0])]
        for j in range(1,len(paths)-1):
            for k in range(n):
                curve.append(bez(centers[j-1],paths[j],centers[j],k/n))
        curve.append(V(paths[-1]))
        intervals=[0,9,12][tier]
        paths=[curve[round(i*(len(curve)-1)/intervals)] for i in range(intervals+1)]
    pipe(paths,.07,'Pine',[6,7,8][tier])
    box((0,.379,1.784),(.35,.224,.187),'Pine',front='Socket',rear='Socket')
    pipe([(0,.39,1.851),(0,.421,1.94)],.099,'Nickel',[6,8,10][tier],caps=False if tier else 'end')
    pipe([(.448,-.01,3.464),(.466,-.01,3.655)],[.088,.121],'Iron',[6,8,10][tier])
    # Both halves enclose the unchanged lifting axis. The running faces are
    # set back from the split so it stays legible down to the lowest tier.
    casting(axis, [(3.593,.099,.083),(3.658,.158,.123),
                   (cable_z-.052,.175,.139),(cable_z-.019,.145,.111)])
    casting(axis, [(cable_z+.019,.147,.113),(3.898,.176,.142),
                   (3.943,.118,.084)])
    pipe([(axis,-.238,cable_z),(axis,.218,cable_z)],.064,'Hawser',[8,10,12][tier],caps=True,end='Strands')
    # Narrow keeper straps bridge the top/bottom halves, leaving a broad
    # visible channel either side of the yoke. Twin shouldered cross pins
    # are painted on Low and projected as actual hex heads on both ends above.
    for s in SIGNS:
        box((axis+s*.171,-.01,3.783),(.049,.055,.272),'Nickel')
    if tier:
        for sign in SIGNS:
            y=-.01+sign*.079
            pipe([(axis-.205,y,3.739),(axis+.205,y,3.739)],.036,'Nickel',6,
                 guide=Z,caps=True,smooth=False)
    if tier:
        for z in [3.605]:
            pipe([(axis-.009,-.01,z),(axis-.009,-.01,z+.026)],.109,'Nickel',8)
        pipe([(-.203,.379,1.783),(.203,.379,1.783)],.069,'Iron',8,guide=Z)
    if tier==2:
        for side in SIGNS:
            pipe([(axis,-.01+side*.096,cable_z),(axis,-.01+side*.16,cable_z)],.078,'Tread',10)

def rim(s):
    # Bend the two painted cheek frames in both planes. All changes of
    # direction remain tangent to the long seat supports and top tube.
    path=[(.125,.38,1.781),(.704,.38,1.781),(.795,.379,1.751),(.897,.366,1.641),(.925,.352,1.544),(.925,.31,1.013),(.925,.264,.886),(.925,.14,.792),(.925,-.347,.792)]
    if tier:
        path.insert(5,(.925,.316,1.105))
        path.insert(8,(.925,.211,.821))
        if tier==2:path.insert(-1,(.925,.05,.792))
    pipe([(s*x,y,z) for x,y,z in path],.042,'Pine',[5,6,7][tier],guide=Z,caps='end')
    # Articulated front guard with a black grip and a low transverse footrail.
    path=[(.952,.318,1.186),(.952,-.326,1.184),(.946,-.419,1.146),(.934,-.537,.989),(.912,-.558,.914),(.83,-.55,.318)]
    if tier:path.insert(2,(.952,-.374,1.174))
    pipe([(s*x,y,z) for x,y,z in path],.028,'Nickel',[4,5,6][tier])
    pipe([(s*.952,.103,1.186),(s*.952,-.228,1.184)],.0398,'Tread',[4,6,8][tier])
    box((s*.921,.31,1.186),(.14 if not tier else .116,.132,.127),'Nickel',side='Hinge')
    if tier:
        pipe([(s*.923,.309,1.186),(s*.99095,.309,1.186)],.05,'Iron',6,caps=True,smooth=False)
    pipe([(s*.839,-.55,.32),(s*.679,-.55,.041)],.024,'Pine',4)
    # The two steel suspension straps are continuous behind the back panel.
    box((s*.497,.349,1.144),(.088,.041,.676),'Pine',caps=True,rear='Braces')
    box((s*.497,-.011,.802),(.088,.724,.048),'Pine')
    if tier==2:
        for z in [1.096,1.434]:
            pipe([(s*.497,.369,z),(s*.497,.391,z)],.027,'Nickel',5,caps=True,smooth=False)

def seat():
    # Slats run across the full frame. U is always along the varnished grain.
    for i,y in enumerate([-.34,-.17,0,.17]):
        p=[(-.077,.822),(.077,.822),(.077,.888),(-.077,.888)]
        if tier:
            p=[(-.077,.822),(.077,.822),(.077,.873),(.064,.888),(-.064,.888),(-.077,.873)]
        a=[V((-.913,y+d,z)) for d,z in p]
        b=[v+X*1.826 for v in a]
        for j in range(len(p)):
            k=(j+1)%len(p)
            v1,v2=[1-(i+.5+d/.16)*.25 for d in [p[j][0],p[k][0]]]
            if abs(v1-v2)<.001:
                # Exposed vertical edges retain the grain of their own board.
                # The top receives most of the light, the split below stays dark.
                v1=1-(i+.5)*.25
                v2=1-(i+.977)*.25
            face([a[j],a[k],b[k],b[j]],'Larch',[(0,v1),(0,v2),(1,v2),(1,v1)])
        for end in [a[::-1],b]:
            face(end,'Larch',[(.54+(q.y-y)*.63,.19+(q.z-.85)) for q in end])
    box((0,.294,1.283),(1.752,.09,.476),'Pine',front='Squab',rear='Squab')
    face([(-.36,.247,1.14),(.36,.247,1.14),(.36,.247,1.42),(-.36,.247,1.42)],'Badge',QUAD)
    rng=random.Random(117)
    n=[4,7,10][tier]
    last=None
    for j in range(n+1):
        x=-.846+j*1.692/n
        h=rng.uniform(.033,.057)*(.34 if j in [0,n] else 1)
        row=[V((x,.247,1.517)),V((x,.289,1.521+h)),V((x,.346,1.516))]
        if last:
            for k in [0,1]:
                face([last[k],row[k],row[k+1],last[k+1]],'Snow')
        last=row
    pipe([(-.85,-.55,.314),(.85,-.55,.314)],.034,'Pine',[5,6,8][tier],guide=Z)
    for x in [-.553,0,.553]:
        pipe([(x,-.55,.018),(x,-.55,.322)],.024,'Pine',4+tier)
        box((x,-.555,.026),(.337,.086,.056),'Tread')
        if tier:
            pipe([(x-.032,-.55,.315),(x+.032,-.55,.315)],.052,'Nickel',5,guide=Z)
        if tier==2:
            pipe([(x,-.55,.039),(x,-.55,.094)],.042,'Iron',6,caps=True)

def build(key):
    global tier,verts,cache,faces,slots,mats,maps,normals
    tier=['010','010-medium','010-high'].index(key)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts=[];cache={};faces=[];slots=[];mats={};maps=[];normals=[]
    for fn in [hanger,lambda:rim(-1),lambda:rim(1),seat]:
        before=sum(len(f)-2 for f in faces)
        fn()
        print(fn.__name__,sum(len(f)-2 for f in faces)-before)
    count=sum(len(f)-2 for f in faces)
    cap=[738,1107,1476][tier]
    print('TRIS',key,count,cap,flush=True)
    assert count<=cap
    lo=V(map(min,zip(*verts)));hi=V(map(max,zip(*verts)))
    # Register the swept elbow against the original rear extremum. Keep
    # the cable sleeve centered at (.466,-.010,3.840).
    verts=[(x*spec['hi'][0]/hi.x if abs(x)>.795 else x,
            y*spec['hi'][1]/hi.y if y>.375 and z>1.94 else y*spec['lo'][1]/lo.y if y<-.30 else y,
            spec['lo'][2] if z<.001 else z) for x,y,z in verts]
    lo=V(map(min,zip(*verts)));hi=V(map(max,zip(*verts)))
    print(lo,hi)
    assert (lo-V(spec['lo'])).length<.002 and (hi-V(spec['hi'])).length<.002,(lo,hi)
    res=op_create_mesh(dict(name='Carrier 10',vertices=[list(v) for v in verts],faces=faces,uvs={'Alpine':maps},materials=[material(m) for m in mats],materialIndices=slots,smooth=True))
    assert not res.get('zeroAreaFaces'),res
    ob=bpy.data.objects[res['name']]
    mesh=ob.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==count
    assert all(tuple(poly.vertices)==tuple(f) for poly,f in zip(mesh.polygons,faces))
    custom=[tuple(n) if any(n) else tuple(poly.normal) for poly in mesh.polygons for n in normals[poly.loop_start:poly.loop_start+poly.loop_total]]
    mesh.normals_split_custom_set(custom)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)
for key in sys.argv[sys.argv.index('--')+1:]:build(key)
