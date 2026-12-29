"""Alpine ranger kiosk. Run paint.py, then Blender -P build.py -- 030 030-medium 030-high."""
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
D=Path('/home/siduck/ssd/tmp/ranger_mif')
spec=json.loads((OUT.parent/'spec.json').read_text())['030']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
SIGNS=(-1,1)

def material(name):
    mat=bpy.data.materials.new('ranger | '+name)
    mat.use_nodes=True
    tree=mat.node_tree
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(D/(name+'.jpg')))
    node.image.pack()
    node.location=(-520,270)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Bolt':.47,'Iron':.61,'Glass':.405,'Zinc':.52,'Snow':.86}.get(name,.81)
    bs.inputs['Metallic'].default_value={'Bolt':.44,'Iron':.31}.get(name,0.)
    bs.inputs['Specular IOR Level'].default_value=.16
    tree.links.new(node.outputs[0],bs.inputs['Base Color'])
    mat.use_backface_culling=name!="Signal"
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
            h2=h+length/.14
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
    if m=='Stone' and h>.3:
        face(p,m,[(0,1-h/.442),(w/4.423,1-h/.442),(w/4.423,1),(0,1)])
    elif m=='Hip':
        # Each hip cap is dressed across the ridge, not along the shallow courses.
        face(p,m,[(.02,0),(.98,0),(.98,h/.307),(.02,h/.307)])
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

WOOD={'Pine','Counter','Gold','Post','Heart','Red'}
FIT={'Glass','Blind','Stone','Signal','End'}
PX,PY=-3.44,-1.14
L,R,F,B=-.38,4.18,-1.26,1.80
def panel(a,b,z0,z1,m='Boards',vertical=False):
    a=V((*a,z0));b=V((*b,z0));h=z1-z0
    p=[a,b,b+Z*h,a+Z*h]
    if vertical:
        uv=[(0,0),((b-a).length/1.84,0),((b-a).length/1.84,.999),(0,.999)]
    else:uv=[(0,0),(0,(b-a).length/3.28),(h/2.34,(b-a).length/3.28),(h/2.34,0)]
    face(p,m,uv)
def walls():
    panel((L,F),(R,F),.4,1.186)
    panel((L,F),(.55,F),1.186,2.434)
    panel((3.25,F),(R,F),1.186,2.434)
    panel((L,F),(R,F),2.434,3.09)
    panel((R,B),(L,B),.4,3.09)
    panel((L,B),(L,F),.4,3.09,vertical=True)
    panel((R,F),(R,-.33),.4,3.09,vertical=True)
    panel((R,.81),(R,B),.4,3.09,vertical=True)
    panel((R,-.33),(R,.81),2.39,3.09,vertical=True)
    for x in (L,R):
        for y in (F,B):
            box((x,y,1.687),(.213,.215,2.535),'Heart','td')
        box((x,.27,2.929),(.211,3.23,.362),'Heart','t')
    for x in [.01+i*.423 for i in range(10)]:
        box((x,1.829,1.594),(.069,.078,2.353),'Post','ftd')
    for y in (F,B):
        box((1.20,y,2.939),(6.087,.262,.358),'Heart','t')
        box((-1.76,y,1.573),(.247,.25,2.481),'Pine','td')
        for i in (1,-1):
            x=-1.76 if i==1 else -.405
            beam((x,y,2.087+.122*(i<0)),(x+.686*i,y,2.824),.159,.128,'Gold' if i==1 else 'Post',ends=False)
        beam((-1.76,y,2.189),(-1.76,y+(.701 if y<0 else -.701),2.818),.129,.125,'Post',ends=False)
    box((-1.76,.27,2.922),(.253,3.317,.342),'Post','t')
    if tier:
        for y in [-.84,-.294,.24,.778,1.336]:box((L-.028,y,1.59),(.084,.069,2.338),'Heart','rtd')
        for y in [-.827,1.318]:box((R+.028,y,1.59),(.084,.069,2.338),'Post','ltd')
        for y in [F,B]:
            for z in [.498,2.795]:
                box((1.9,y,z),(4.539,.183,.086),'Heart','t')
            for x in [-1.76,L,R]:
                t=1 if y>0 else -1
                for z in ((2.148,.61) if tier==2 else (2.148,)):
                    pipe([(x,y+t*.086,z),(x,y+t*.16,z)],.029,'Iron',5,caps='end',end='Bolt')
    if tier==2:
        for x in [L,R,-1.76]:
            for y in [F,B]:
                box((x,y,.515),(.259,.256,.046),'Iron','td')
def roof():
    # Build the hipped shell course by course, trimming each row to the hips.
    left,right=-2.42,4.77971
    def corners(j,z):
        d=j*(2.40008/9)
        return [V((a,b,z)) for a,b in [(left+d,-2.40008+d),(right-d,-2.40008+d),(right-d,2.40008-d),(left+d,2.40008-d)]]
    # Set the fascia behind its raised trims to prevent coplanar faces in the viewer.
    base=corners(.014*9/2.40008 if tier else 0,3.123)
    face(base[::-1],'Heart',FULL)
    for k in range(4):
        j=(k+1)%4
        a,b=base[k],base[j]
        p,q=a+Z*.224,b+Z*.224
        surface([a,b,q,p],'Gold')
        if tier:
            lip=corners(0,3.347)
            face([lip[j],lip[k],p,q],'Iron')
            trim=(q-p).normalized().cross(Z)*(-.014)+Z*.043
            beam(a+trim,b+trim,.056,.042,'Pine',ends=False)
    for h in range(9):
        z=3.347+h*.157
        lower=corners(h,z)
        lip=corners(h,z+.044)
        upper=corners(h+1,z+.157)
        for i in range(4):
            j=(i+1)%4
            surface([lower[i],lower[j],lip[j],lip[i]],'Iron')
            p=[lip[i],lip[j],upper[j],upper[i]]
            if h==8 and i%2:p.pop()
            axis=(lip[j]-lip[i]).normalized()
            face(p,'Slate',[(.521+q.dot(axis)/5.66,(h+int(a>=2)+.004*(1 if a<2 else -1))/9) for a,q in enumerate(p)])
    for a,b in zip(corners(0,3.372),corners(9,4.771)):
        beam(a+(b-a)*.027,b,.088,.054,'Hip',ends=False)
    beam((-.072,0,4.791),(2.438,0,4.791),.176,.103,'Gold',c=.022 if tier else 0.)
    for y in (-1,1):
        for x in [-1.672,-.521,.623,1.771,2.922,4.064]:
            box((x,y*1.833,3.053),(.178,1.003,.169),'Post','tb' if y<0 else 'tf',{'f' if y<0 else 'b':'End'})
    for k,x in enumerate([-2.129,4.49]):
        for y in [-1.721,-.61,.512,1.624]:
            box((x,y,3.058),(.493,.169,.163),'Post','tr' if not k else 'tl',{'l' if not k else 'r':'End'})
    if tier:
        for k in range(4):
            for h in range(1,9):
                a,b=corners(h,3.392+h*.157)[k],corners(h+1,3.549+h*.157)[k]
                beam(a,b,.102,.031,'Hip',ends=False)
    if tier==2:
        for k in range(4):
            a,b=corners(0,3.288)[k],corners(0,3.288)[(k+1)%4]
            beam(a+(b-a)*.007-((b-a).normalized().cross(Z))*.025,b-(b-a)*.007-((b-a).normalized().cross(Z))*.025,.05,.045,'Pine',ends=True)
def hatch():
    # A real recess with glazed panes, slatted roller and projecting ledge.
    # Give each pane the same reflection horizon across the timber mullions.
    face([(.48,-1.206,1.222),(3.32,-1.206,1.222),(3.32,-1.206,1.844),(.48,-1.206,1.844)],'Glass',FULL)
    box((1.90,-1.264,1.313),(2.716,.135,.079),'Post','db')
    for x in (.528,3.272):
        box((x,-1.286,1.838),(.192,.209,1.28),'Red','dt')
        box((x+(.083 if x<1 else -.083),-1.343,1.839),(.032,.067,1.162),'Iron','bdt')
    for x in (1.474,2.326):
        box((x,-1.252,1.564),(.079,.149,.686),'Post','dt')
    box((1.90,-1.288,2.139),(2.591,.105,.596),'Blind','bt')
    box((1.90,-1.334,1.846),(2.659,.118,.084),'Zinc','b')
    box((1.90,-1.455,1.218),(3.225,.717,.145),'Counter','b')
    box((1.90,-1.768,1.167),(3.201,.1,.052),'Post','t')
    for x in (.664,1.9,3.136):
        box((x,-1.309,.909),(.128,.142,.514),'Pine','tb')
        beam((x,-1.311,.671),(x,-1.688,1.157),.108,.107,'Gold',ends=False)
    # Canopy folds back to the wall over both roller guides.
    a=V((.325,-2.365,2.314));b=V((3.475,-2.365,2.314))
    v=V((0,1.146,.262));w=Z*.055
    p=[a,b,b+v,a+v];q=[t+w for t in p]
    face(p[::-1],'Iron');face(q,'Zinc')
    for i in (0,1,3):
        j=(i+1)%4
        surface([p[i],p[j],q[j],q[i]],'Zinc')
    for x in (.513,3.287):
        beam((x,-1.349,1.705),(x,-2.254,2.35),.048,.053,'Iron')
    for x in [.36,1.131,1.9,2.669,3.44]:
        a=V((x,-2.35,2.379))
        beam(a,a+v-.022*Y,.031,.043,'Bolt',ends=False)
    for i in range(6):
        z=1.884+.09*i
        beam((.599,-1.346,z),(3.201,-1.346,z),.019,.012,'Zinc',ends=False)
    for x in [.625,1.47,2.33,3.175]:
        pipe([(x,-1.369,1.848),(x,-1.402,1.848)],.016,'Iron',5,caps='end')
    if tier==2:
        for x in [.513,3.287]:
            pipe([(x,-1.375,1.726),(x,-1.436,1.726)],.048,'Iron',7,caps='end',end='Bolt')
        for x in (.664,1.9,3.136):
            box((x,-1.498,1.108),(.149,.453,.083),'Post','t')
            pipe([(x,-1.717,1.106),(x,-1.751,1.106)],.022,'Iron',6,caps='end')
def door():
    p=[V((4.141,y,z)) for y,z in [(-.369,.046),(.849,.046),(.849,2.437),(-.369,2.437)]]
    face(p,'Entry',FULL)
    for y in [-.39,.87]:
        box((4.182,y,1.211),(.181,.157,2.426),'Red','dlt')
    box((4.188,.24,2.442),(.191,1.512,.172),'Red','l')
    box((4.237,.24,.033),(.39,1.403,.105),'Stone','ld')
    for z in (.488,1.986):
        box((4.156,.037,z),(.058,.763,.085),'Iron','l')
        box((4.202,-.321,z),(.102,.047,.151),'Iron','l')
        if tier:
            for y in (-.222,.219):
                pipe([(4.176,y,z),(4.201,y,z)],.022,'Iron',5,caps='end',end='Bolt')
    box((4.162,.671,1.204),(.055,.092,.311),'Iron','l')
    beam((4.19,.508,1.231),(4.19,.692,1.231),.055,.046,'Bolt')
    if tier==2:
        for y in [-.218,-.101,.011,.124,.24,.359,.466,.58,.698]:
            box((4.147,y,1.206),(.011,.012,2.323),'Heart','ltd')
def pole():
    def c(z):return V((PX,PY,z))
    n=[8,10,12][tier]
    for i in range(n):
        a=tau*i/n;b=tau*(i+1)/n
        e=.087*V((cos(a),sin(a),0))
        f=.087*V((cos(b),sin(b),0))
        face([c(.09)+e,c(.09)+f,c(7.208)+f,c(7.208)+e],'Post',[(i/n,0),((i+1)/n,0),((i+1)/n,3.77),(i/n,3.77)])
    pipe([c(7.163),c(7.224)],.143,'Gold',n,caps=True)
    pipe([c(7.222),c(7.316),c(7.44659)],[.059,.145,.009],'Gold',n,caps='end',smooth=False)
    for z in (6.227,6.968):
        pipe([c(z-.046),c(z+.046)],.109,'Iron',n,caps=True)
        box((PX-.127,PY,z),(.154,.107,.091),'Iron','r')
        for s in SIGNS:
            pipe([(PX-.143,PY+s*.043,z),(PX-.143,PY+s*.086,z)],.031,'Bolt',5,caps='end')
    box((PX-.156,PY,6.6),(.06,.056,.842),'Iron','dt')
    for z in [6.227,6.968]:
        box((PX-.014,PY-.104,z),(.109,.021,.081),'Bolt','tbdr')
    # Two-sided sail, diamond creases converge near the iron hoist.
    cols,rows=[(10,4),(11,4),(14,6)][tier]
    def sheet(i,j):
        u=i/cols;v=j/rows
        tip=max(0,1-abs(v-.5)*2)
        x=PX-.158-1.18171*u+.261*tip*max((u-.554)/.446,0)
        y=PY-.137*u+.071*sin(u*10.55+v*1.32)*sin(2.5*u)+.105*u*sin(7.76*u+.95*v)
        z=6.598-.125*u+.035*sin(6.5*u)+(v-.5)*(.812-.412*u)+.018*u*sin(9.38*u+v*5.22)
        return V((x,y,z))
    for i in range(cols):
        for j in range(rows):
            a=[(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
            face([sheet(k,l) for k,l in a],'Signal',[(.001+.998*k/cols,.001+.998*l/rows) for k,l in a])
def lump(x,y,z,w,d,h,k,snow):
    n=[5,6,7][tier]
    randomizer=random.Random(k)
    row=[];top=[]
    cairn=x<PX+1.0
    for i in range(n):
        t=(i+randomizer.uniform(-.158,.158))*tau/n
        q=V((w*cos(t),d*sin(t),0))
        row.append(V((x,y,z))+q*randomizer.uniform(.85,1.083))
        top.append(V((x-.066*w,y+.13*d,z+h*randomizer.uniform(.62,.847)))+q*randomizer.uniform(.54 if cairn else .608,.82 if cairn else .934))
    peak=V((x+w*.059,y-d*.117,z+h))
    for i in range(n):
        j=(i+1)%n
        if cairn:
            u=(k*.27+i/n)%1
            face([row[i],row[j],top[j],top[i]],'Fieldstone',[(u,0),(u+.302,0),(u+.302,.998),(u,.998)])
        else:face([row[i],row[j],top[j],top[i]],'Rock')
        face([top[i],top[j],peak],'Snow' if snow else 'Rock')
def stone():
    # Door opening passes all the way down to the original threshold.
    box((1.789,.27,-.284),(4.638,3.35,1.43234),'Stone','d',{'t':'Rock'})
    for y in (-.87,1.41):
        box((4.236,y,.18),(.207,1.061,.506),'Stone','ld',{'t':'Snow'})
    for y in (F,B):
        box((-1.76,y,-.319),(.562,.55,1.36234),'Stone','d',{'t':'Snow'})
    for k in range(7):
        a=k*tau/7
        lump(PX+.336*cos(a),PY+.297*sin(a),-.061,.292,.243,.323+.041*cos(6*a),k,k%3==0)
    for k in range(4):
        a=k*tau/4+.26
        lump(PX+.201*cos(a),PY+.187*sin(a),.186,.252,.244,.344+.062*sin(a),k+59,k!=3)
    lump(PX-.032,PY+.051,.421,.341,.271,.319,61,True)
    # The masonry first course picks up thick deposits at mortar joints.
    for y,t in [(-1.40,-1),(1.94,1)]:
        for i in range(7 if tier==0 else 11):
            x=-.233+i*(.684 if tier==0 else .429)
            lump(x,y,.372,.212+.04*sin(i),.082,.088+.029*sin(4*i),55+i,True)
    for i,(x,y,w) in enumerate([(.552,-1.564,.212),(.761,-1.594,.103),(2.183,-1.473,.154),(3.247,-1.523,.158)]):
        lump(x,y,1.261,w,.095,.041+.009*sin(i),i+87,True)
    for y in (F,B):
        for i in SIGNS:
            lump(-1.76+.143*i,y,.323,.124,.201,.093+.023*i,75+i,True)
    for y in (F,B):
        box((-1.76,y,.397),(.32,.322,.105),'Iron','td')
    if tier==2:
        for y in (F,B):
            for x in (L,R):
                for z in (2.23,2.44):
                    pipe([(x-.101 if x<0 else x+.101,y,z),(x-.14 if x<0 else x+.14,y,z)],.029,'Iron',6,caps='end',end='Bolt')
        for i in range(13):
            x=-2.082+i*.547
            lump(x,-2.252,3.392,.26,.103,.067+.017*sin(5*i),87+i,True)


def build(key):
    global rng,tier,verts,cache,faces,slots,mats,maps,normals
    tier=['030','030-medium','030-high'].index(key)
    rng=random.Random(337)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts=[];cache={};faces=[];slots=[];mats={};maps=[];normals=[]
    for fn in (walls,roof,hatch,door,pole,stone):
        before=sum(len(f)-2 for f in faces)
        fn()
        print(fn.__name__,sum(len(f)-2 for f in faces)-before)
    count=sum(len(f)-2 for f in faces)
    cap=[1878,2817,3756][tier]
    print('TRIS',key,count,cap,flush=True)
    assert count<=cap
    lo=V(map(min,zip(*verts)));hi=V(map(max,zip(*verts)))
    print(lo,hi)
    assert (lo-V(spec['lo'])).length<.002 and (hi-V(spec['hi'])).length<.002,(lo,hi)
    res=op_create_mesh(dict(name='Alpine ranger',vertices=verts,faces=faces,uvs={'Larch':maps},materials=[material(m) for m in mats],materialIndices=slots,smooth=True))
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
