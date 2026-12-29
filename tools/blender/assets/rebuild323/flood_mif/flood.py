"""Alpine dual floodlight pole. Run paint.py, then Blender -P flood.py -- 017 017-medium 017-high."""
import json,sys,random
from pathlib import Path
from math import pi,sin,cos,tau
from mathutils import Vector as V
import bpy
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
D=Path('/home/siduck/ssd/tmp/flood_mif')
spec=json.loads((OUT.parent/'spec.json').read_text())['017']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
QUAD=[(.002,.002),(.998,.002),(.998,.998),(.002,.998)]
SIGNS=(-1,1)

def material(name):
    mat=bpy.data.materials.new('Flood | '+name)
    mat.use_nodes=True
    tree=mat.node_tree
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(D/(name+'.jpg')))
    node.image.pack()
    node.location=(-520,270)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Optic':.25,'Bezel':.36,'Zinc':.45,'Mast':.61,'Graphite':.57,'Collar':.51}.get(name,.7)
    bs.inputs['Metallic'].default_value={'Mast':.28,'Zinc':.31,'Bezel':.45,'Graphite':.19,'Nut':.21,'Collar':.30}.get(name,.0)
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
            h2=h+(1 if m=='Collar' else length/(1.52 if m=='Mast' else .56))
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

def box(c,d,m,caps=True,front=None,rear=None,side=None,right=None):
    c=V(c)
    w,a,h=[k*.5 for k in d]
    p=[c+X*(i*w)+Y*(j*a)-Z*h for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    q=[v+Z*h*2 for v in p]
    for i in range(4):
        j=(i+1)%4
        name=front if i==0 else rear if i==2 else right if i==1 and right else side
        face([p[i],p[j],q[j],q[i]],name or m,QUAD if name else None)
    if caps:
        if caps != "top":face(p[::-1],m)
        face(q,m)

def chamfer(w,h,c):
    return [(-w+c,-h),(w-c,-h),(w,-h+c),(w,h-c),(w-c,h),(-w+c,h),(-w,h-c),(-w,-h+c)]

def drift(x,y,z,w,d,h,n):
    rows=[]
    for i in range(n):
        t=i*tau/n+rng.uniform(-.10,.10)
        v=V((w*cos(t),d*sin(t),0))*rng.uniform(.89,1.08)
        a=V((x,y,z))+v-Z*.003
        b=V((x,y,z))+v*rng.uniform(.48,.83)+Z*h*rng.uniform(.34,.80)
        rows.append((a,b))
    for i,(a,b) in enumerate(rows):
        p,q=rows[i-1]
        face([p,a,b,q],'Snow')
        face([q,b,(x,y,z+h)],'Snow')

def foundation():
    if not tier:
        ring=[V((x,y,0)) for x,y in [(-.64,-.37),(.6,-.37),(.6,.84002),(-.64,.84002)]]
    else:
        ring=[V((x-.02,y+.23502,0)) for x,y in chamfer(.62,.605,.036)]
    t=[v+Z*.18 for v in ring]
    for i in range(len(t)):
        face([ring[i-1],ring[i],t[i],t[i-1]],'Rock')
    face(t,'Deck',[(.5+v.x*.745,.74-v.y*.64) for v in t])
    # Keep the slab and peg positions fixed. The cabinet opens on the
    # outboard side so the door clears the pedestal and its power lead.
    box((.273,.513,.481),(.566,.545,.602),'Weather',caps=False,
        front='Case',rear='Case',side='Case',right='Door' if not tier else 'Weather')
    box((.281,.513,.795),(.606,.588,.045),'Weather',caps=True if tier else 'top')
    if tier:
        box((.566,.513,.484),(.029,.522,.568),'Weather',right='Door')
    if tier==2:
        box((.593,.702,.478),(.033,.095,.068),'Zinc',right='Nut')
        box((.617,.701,.448),(.028,.029,.127),'Zinc')
    drift(-.291,-.025,.180,.354,.321,.151,[6,9,10][tier])
    drift(.308,.501,.817,.255,.264,.149,[6,8,10][tier])

def tower():
    a=V((-.26,.05,.172));b=V((-.2,.08,5.19))
    pipe([a,b],[.15,.09],'Mast',[8,10,12][tier])
    for z,r in [(.266,.20),(2.402,.157),(4.34,.132)]:
        c=a.lerp(b,(z-a.z)/(b.z-a.z))
        foot=z<1
        h=.084 if foot else .06
        n=[8,9,12][tier]
        pipe([c-Z*h,c+Z*h],r,'Graphite' if foot else 'Collar',n,caps='end' if foot else False)
    
    if tier:
        pipe([a+Z*.004,a+Z*.047],.231,'Graphite',10,caps='end')
    if tier==2:
        for i in range(4):
            t=tau*i/4+.45
            p=a+V((.173*cos(t),.173*sin(t),.164))
            pipe([p,p+Z*.051],.027,'Zinc',4,caps='end',smooth=False,end='Nut')
    # Curve from the cable gland to a vertical run next to the mast.
    # Horizontal tangents vanish at both ends to avoid sharp elbows.
    cable=[]
    steps=max(3,2+tier)
    for i in range(steps+1):
        t=i/steps
        u=t*t*(3-2*t)
        cable.append((.077-.166*u,.337-.207*u,.792+.793*t))
    cable.extend([(-.091,.126,2.402),(-.086,.12,4.34),(-.103,.028,5.178)])
    pipe(cable,[.037]+[.021]*(len(cable)-1),'Rubber',[4,5,5][tier])
    box((0,-.044,5.17),(1.655,.219,.101),'Graphite')
    for s in SIGNS:
        pipe([(-.2+s*.056,.052,4.779),(-.167+s*.506,-.069,5.149)],.049,'Zinc',4,guide=Y,smooth=False)
        if tier==2:
            box((-.2+s*.089,.061,4.814),(.033,.122,.134),'Weather',side='Nut')
    if tier:
        box((-.2,.021,5.11),(.284,.249,.051),'Graphite')

def unit(s):
    # Local forward direction is pitched down by five degrees. Build the
    # reflector in that same basis so the recess stays concentric.
    t=.085
    u=Y*cos(t)+Z*sin(t)
    v=Z*cos(t)-Y*sin(t)
    c=V((s*.439,-.104,5.561))
    def p(x,y,z):
        return c+x*X+y*u+z*v
    outlines=[]
    for d,w,h in [(-.238,.341,.282),(.224,.341,.282)]:
        ring=[p(x,d,z) for x,z in chamfer(w,h,.049)]
        if outlines:
            for i in range(8):
                points=[outlines[-1][i-1],ring[i-1],ring[i],outlines[-1][i]]
                if i in [3,7]:
                    face(points,'Cheek',QUAD)
                else:
                    face(points,'Graphite')
        outlines.append(ring)
    for ring,m in [(outlines[0],'Cowl'),(outlines[-1][::-1],'Fins')]:
        face(ring,m,[(.5+(q-c).x/.682,.5+(q-c).dot(v)/.564) for q in ring])
    seg=[10,12,16][tier]
    # Separate metal rim, polished land and return surrounding the optic.
    prev=None
    for d,r,m in [(-.237,.267,None),(-.329,.267,'Weather'),(-.329,.224,'Bezel'),(-.293,.224,'Rubber')]:
        ring=[p(r*cos(i*tau/seg),d,r*sin(i*tau/seg)) for i in range(seg)]
        if prev:
            for i in range(seg):
                a=[prev[i-1],prev[i],ring[i],ring[i-1]]
                uv=[(.5+(q-c).x/.535,.5+(q-c).dot(v)/.535) for q in a] if m=='Bezel' else None
                face(a,m,uv)
        prev=ring
    uv=[(.5+(q-c).x/.451,.5+(q-c).dot(v)/.451) for q in ring]
    if tier==2:
        for i in range(seg):face([ring[i-1],ring[i],p(0,-.309,0)],'Optic',[uv[i-1],uv[i],(.5,.5)])
    else:face(ring,'Optic',uv)
    # Independent folded visors. A narrow triangular return shades each side.
    corners=[(-.352,-.252,5.852),(-.377,-.63024,5.814),(.377,-.63024,5.814),(.352,-.252,5.852)]
    a=[V((c.x+x,y,z)) for x,y,z in corners]
    b=[q-Z*.023 for q in a]
    face(a,'Graphite');face(b[::-1],'Rubber')
    for i in range(4):face([b[i-1],b[i],a[i],a[i-1]],'Graphite')
    for k in SIGNS:
        i,j=(0,1) if k<0 else (2,3)
        point=V((c.x+.341*k,-.341,5.717))
        face([b[i],point,b[j]],'Graphite')
    for k in SIGNS:
        x=c.x+k*.368
        box((x,-.104,5.399),(.034,.102,.408),'Zinc',caps='top')
        if s==k:
            pipe([c+X*(k*.336),c+X*(k*.413)],.063,'Weather',[6,8,10][tier],guide=Z,caps='end',end='Nut')
        else:
            pipe([c+X*(k*.331),c+X*(k*.398)],.046,'Weather',6,guide=Z,caps='end',end='Nut')
    if tier:
        # Cast cooling fins stand proud of the back plate.
        for j in range(-3,4):
            x=j*.0682+.014
            a,b=p(x-.015,.223,-.196),p(x+.015,.223,-.196)
            d=p(x,.264,-.196)
            for first,last in ((a,d),(d,b)):
                face([first,first+v*.405,last+v*.405,last],'Weather')
            if tier==2:
                face([b+v*.405,d+v*.405,a+v*.405],'Graphite')
        pipe([p(0,.226,-.158),p(0,.317,-.158)],.061,'Zinc',6,caps='end',end='Nut')
        pipe([p(0,.306,-.156),p(0,.317,-.248),(s*.404,.131,5.205),(s*.281,.049,5.17)],.018,'Rubber',4)
    if tier==2:
        for k in SIGNS:
            pipe([p(k*.285,-.237,-.226),p(k*.285,-.256,-.226)],.023,'Zinc',5,caps='end',end='Nut')

def snowcap():
    # Keep a low saddle over the dark gap between the individual reflectors.
    xs=[-.798,-.676,-.398,-.145,0,.181,.511,.699,.797]
    if tier:xs.extend([-.066,.087])
    if tier==2:xs.extend([-.731,-.227,.328,.773])
    prev=None
    rng.seed(1741)
    for x in sorted(xs):
        k=max(.25,min(1,(.852-abs(x))/.19,abs(x)/.216+.19))
        edge=abs(x)>.76
        front=-.394+rng.uniform(-.047,.049)+(.146 if edge else 0)
        back=.136+rng.uniform(-.023,.016)-(.079 if edge else 0)
        high=5.866+k*rng.uniform(.050,.109)
        if x==-.398:high=5.97592
        if edge:high=5.871
        row=[V((x,front,5.838-.017*abs(sin(x*22)))),V((x,front*.57-.043,high-rng.uniform(.003,.018))),V((x,back*.55,high)),V((x,back,5.840))]
        if prev:
            for i in range(3):face([prev[i],row[i],row[i+1],prev[i+1]],'Snow')
        else:face(row,'Snow')
        prev=row
    face(prev[::-1],'Snow')

def build(key):
    global tier,verts,cache,faces,slots,mats,maps,normals,rng
    tier=['017','017-medium','017-high'].index(key)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts=[];cache={};faces=[];slots=[];mats={};maps=[];normals=[]
    rng=random.Random(317)
    for fn in (foundation,tower,lambda:unit(-1),lambda:unit(1),snowcap):
        before=sum(len(f)-2 for f in faces)
        fn()
        print(fn.__name__,sum(len(f)-2 for f in faces)-before)
    count=sum(len(f)-2 for f in faces)
    cap=[586,882,1176][tier]
    print('TRIS',key,count,cap,flush=True)
    assert count<=cap
    # The surveyed slab and mast pivot stay fixed. Only the very ends of the
    # tilt axes define the overall width in the original asset.
    verts=[(spec['lo'][0] if x<-.8519 else spec['hi'][0] if x>.8519 else x,y,z) for x,y,z in verts]
    lo=V(map(min,zip(*verts)));hi=V(map(max,zip(*verts)))
    print(lo,hi)
    assert (lo-V(spec['lo'])).length<.002 and (hi-V(spec['hi'])).length<.002,(lo,hi)
    res=op_create_mesh(dict(name='Summit floods',vertices=verts,faces=faces,uvs={'Castings':maps},materials=[material(m) for m in mats],materialIndices=slots,smooth=True))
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
