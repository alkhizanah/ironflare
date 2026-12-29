"""Four timber elevations, each built in local (across, outward, height) coordinates."""
import bpy
from pathlib import Path
from math import pi,tau,cos,sin,radians
from mathutils import Vector as V
import random,sys,json

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from patrol025_art import D,N,RECT
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['025']
Z=V((0,0,1))
UV=[(0,0),(1,0),(1,1),(0,1)]
KEYS=['025','025-medium','025-high']

def shader(name,metal,rough,im):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nt=m.node_tree
    shader=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=im
    tex.location=(-545,210)
    shader.inputs['Metallic'].default_value=metal
    shader.inputs['Roughness'].default_value=rough
    nt.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    return m

def face(points,key,uv=UV,smooth=False,reverse=False):
    assert len(points)==len(uv)
    x,y,w,h=RECT[key]
    role=1 if key.startswith("glass") else 2 if key in ("iron","tin","blind") else 3 if key=="snow" else 4 if key=="ice" else 0
    ids=[]
    for pt in points:
        a=tuple(pt)
        if a not in lookup:
            lookup[a]=len(verts)
            verts.append(a)
        ids.append(lookup[a])
    assert len(ids)==len(set(ids))
    faces.append(ids[::-1] if reverse else ids)
    attrs.append((role,smooth))
    uvs.extend([((x+2+(w-4)*u)/N,1-(y+2+(h-4)*(1-v))/N) for u,v in (uv[::-1] if reverse else uv)])

def count():
    return sum(len(f)-2 for f in faces)

def orient(j):
    global X,F
    X=[V((1,0,0)),V((0,1,0)),V((-1,0,0)),V((0,-1,0))][j]
    F=X.cross(Z)

def p(x,d,z):
    return X*x+F*d+Z*z

def section(a,b,c,d):
    return [(a,c),(b,c),(b,d),(a,d)]

def panel(l,r,d,b,t,k,uv=UV):
    face([p(x,d,z) for x,z in section(l,r,b,t)],k,uv)

def box(l,r,back,front,b,t,key,faces='flrtbu',end=None):
    pts=[p(x,y,z) for y in (front,back) for x,z in section(l,r,b,t)]
    # Grain runs along the largest visible dimension.
    for j,(ids,w,h) in enumerate([((0,1,2,3),r-l,t-b),((4,0,3,7),front-back,t-b),
                ((1,5,6,2),front-back,t-b),((3,2,6,7),r-l,front-back),
                ((4,5,1,0),r-l,front-back),((5,4,7,6),r-l,t-b)]):
        if 'flrtbu'[j] not in faces:continue
        k=end if not j and end else key
        if k=='end':
            uv=UV
        else:
            w,h,rotate=(h,w,True) if h>w else (w,h,False)
            sw=min(1,max(.09,w/(3.75 if k!='tin' and k!='iron' else .68)))
            sh=min(1,max(.22,h/.15))
            s=(1-sw)*((abs(l)+t)*3.18%1)
            uv=section(s,s+sw,0,sh)
            if rotate:uv=uv[-1:]+uv[:-1]
        face([pts[i] for i in ids],k,uv)

# Only the outside is visible. Bottom returns physically close each overlapping course.
def wall(j):
    for i in range(18):
        b=.145+i*.173
        t=b+.173
        runs=[(-1.84,1.84)]
        if not j:
            runs=[(-1.84,.42),(1.64,1.84)]
            if 8<=i<=15:runs=[(-1.84,-1.5),(-.16,.42),(1.64,1.84)]
        if j in (1,3) and 7<=i<=14:runs=[(-1.84,-.76),(.76,1.84)]
        key='clad'+str((i*5+i//12*3+3*j)%12)
        for l,r in runs:
            a=(l+1.84)/3.68
            e=(r+1.84)/3.68
            if (i+j)%2:a,e=1-a,1-e
            face([p(l,1.98,b),p(r,1.98,b),p(r,1.945,t),p(l,1.945,t)],key,section(a,e,0,1))
            face([p(l,1.945,b),p(r,1.945,b),p(r,1.98,b),p(l,1.98,b)],key,section(a,e,.85,1))
    box(1.803,2.014,1.803,2.014,.13,3.258,'board2','fr')
    if tier:
        # Slim termination of a second face board at the exposed corner.
        box(1.803,1.985,2.01,2.03,.135,3.255,'board2','flr')
        box(-2.014,-1.813,2.01,2.029,.135,3.255,'board2','flr')

def bank(cx,half,back,depth,z,height,n,seed):
    # Drift anchored to a wall or sill, merging with the surface at the toe.
    rng=random.Random(seed)
    for i in range(n+1):
        f=i/n
        g=2*f-1
        a=.99-abs(g)**(1.25 if height>.12 else 8)*(.94 if height>.12 else .86)
        a=max(.06,a)
        x=cx+half*g
        width=depth*(a**.48)*rng.uniform(.64 if height<.05 else .91,1.08)
        h=height*a*rng.uniform(.84,1.16)
        row=[p(x,back+width,-.008 if height>.12 else z-.005),p(x,back+width*.78,z+.69*h),p(x,back,z+h)]
        if tier:row.insert(2,p(x,back+width*.46,z+.91*h))
        if height>.12:
            row[1].z*=.73
        if i:
            for k in range(1,len(row)):
                face([prev[k-1],row[k-1],row[k],prev[k]],'snow',section((i-1)/n,f,(k-1)/5,k/5),True)
        prev=row

def window(j):
    x=-.83 if not j else 0
    w=.67 if not j else .76
    b=.145+(.173*(8 if not j else 7))
    t=b+8*.173
    l,r=x-w,x+w
    panel(l,r,1.87,b,t,'glass'+str({0:0,1:1,3:2}[j]))
    for a in (l,r):
        box(a-.045,a+.045,1.865,2.043,b-.03,t+.018,'trim','flr')
        if tier:
            s=a+(.048 if a<x else -.048)
            box(s-.014,s+.014,1.868,1.994,b,t,'tin','flr')
            box(a-.038,a+.038,2.032,2.054,b,t,'trim','flr')
    box(l-.094,r+.094,1.864,2.078,t-.039,t+.047,'trim','flrtb')
    box(l-.128,r+.128,1.861,2.18,b-.064,b+.023,'trim','flrtb')
    box(x-.032,x+.032,1.865,1.942,b,t,'oak','flr')
    if j:
        mid=(b+t)/2
        box(l,r,1.863,1.951,mid-.031,mid+.031,'oak','flrtb')
    else:
        for i in range(8):
            z=t-.042-i*.086
            face([p(l+.044,2.022,z-.088),p(r-.044,2.022,z-.088),
                  p(r-.044,1.962,z),p(l+.044,1.962,z)],'blind',section(i*.043,.68+i*.043,0,1))
            if tier or i==7:box(l+.044,r-.044,1.959,2.022,z-.096,z-.084,'iron','fb')
    if tier==2:
        for a in (l+.048,r-.048,x-.031,x+.031):
            box(a-.007,a+.007,1.868,1.913,b,t,'iron','flr')
        for s in (l-.07,r+.07):
            box(s-.012,s+.012,2.068,2.084,t-.027,t-.002,'tin','flrtb')
    bank(x,w+.104,1.928,.243,b+.023,.087,[7,11,16][tier],470+j)

def entrance():
    l,r=.49,1.57
    # Inset reveal, vertical cedar door leaf and matching boarded transom.
    for i in range(8):
        x=l+i*.135
        d=1.845+.003*sin(i*2)
        panel(x,x+.135,d,.14,3.258,'board'+str(i%3),[(.04,0),(.04,1),(.99,1),(.99,0)])
        if tier==2:
            box(x-.004,x+.004,1.84,1.851,.2,3.25,'board0','flr')
    for x in (.42,1.64):
        box(x-.022,x+.022,1.82,1.987,.154,3.251,"trim","flr")
    for x in (l,r):
        box(x-.059,x+.059,1.82,1.958,.161,2.59,'red','flr')
        if tier:
            box(x-.053,x+.053,1.951,1.964,.174,2.534,'red','flr')
        box(x-.05,x+.05,1.831,1.947,2.574,3.268,'board2','flr')
    box(.428,1.632,1.833,1.979,2.516,2.66,'red','flrtb')
    for z in (.575,1.942):
        box(.592,1.468,1.838,1.905,z,z+.117,'trim','flrtb')
        if tier:
            for x in (.629,1.428):
                box(x-.013,x+.013,1.901,1.917,z+.046,z+.071,'iron','flrtb')
    box(1.38,1.447,1.835,1.875,1.18,1.457,'iron','flrtb')
    box(1.391,1.436,1.869,1.966,1.337,1.382,'iron','flrtb')
    box(1.249,1.432,1.955,1.994,1.348,1.377,'tin','flrtb')
    if tier:
        box(1.407,1.424,1.874,1.881,1.217,1.254,'iron','flrtb')
    box(.41,1.65,1.821,2.415,-.012,.154,'oak','flr')
    for i in range(3):
        a=.39+i*.427
        box(a,a+.424,1.842,2.44852,.135,.199+i*.002,'oak','flrtb')
    bank(1.03,.62,1.953,.082,.199,.025,[4,8,12][tier],41)
    for x in (.431,1.624):
        bank(x,.042,1.968,.392,.197,.042,[2,5,8][tier],int(x*40))

def tube(x,y,z0,z1,r,k,n,tip=None):
    pts=[[V((x+rad*cos(i*tau/n),y+rad*sin(i*tau/n),z)) for i in range(n)]
        for rad,z in ((r,z0),(tip if tip is not None else r,z1))]
    for i in range(n):
        j=(i+1)%n
        if tip==0:
            face([pts[0][i],pts[0][j],pts[1][i]],k,[(1,0),(1,1),(0,.5)],reverse=True)
        else:
            face([pts[0][i],pts[0][j],pts[1][j],pts[1][i]],k,[(0,0),(0,.45),(1,.45),(1,0)])
    if not tip and tip!=0:
        face(pts[1],k,[(.5+.45*cos(i*tau/n),.5+.45*sin(i*tau/n)) for i in range(n)])

def roof():
    orient(0)
    box(-2.345,2.345,-2.345,2.345,3.25,3.39,'trim')
    box(-2.37997,2.37997,-2.37997,2.37997,3.385,3.443,'iron')
    for j in range(4):
        orient(j)
        if tier:
            box(-2.36,2.36,2.336,2.358,3.254,3.277,'trim','ftb')
            box(-2.372,2.372,2.33,2.369,3.37,3.4,'tin','fb')
        m=7 if j%2==0 else 6
        for i in range(m):
            x=(2*i/(m-1)-1)*(2.19 if m==7 else 2.057)
            box(x-.071,x+.071,1.916,2.36,3.107,3.265,'oak','flrb' if abs(x)<1.88 else 'flrbu','end')
            if tier==2 and j!=2:
                box(x-.063,x+.063,2.353,2.371,3.119,3.25,'oak','flrtb','end')
    orient(0)
    for i,(x,h) in enumerate([(-2.003,.224),(-1.844,.285),(-1.687,.347),(-1.284,.251),(-1.11,.184),(-.965,.136),(-.628,.232),(-.49,.146),(-.23,.168)]):
        tube(x,-2.327,3.26,3.26-h,.012+.005*sin(i),'ice',[3,4,6][tier],0)
    tube(1.35,1.55,3.435,5.56,.032,'iron',[5,7,9][tier])
    tube(1.22,1.55,4.74,4.98,.031,'tin',[4,6,8][tier])
    box(1.212,1.365,-1.573,-1.527,4.84,4.889,'iron')
    if tier:
        tube(1.35,1.55,3.44,3.81,.064,'iron',7)
        tube(1.35,1.55,4.823,4.905,.045,'tin',6)
    # Wind scours the upwind edge of the snow pack back from the drip flashing.
    rng=random.Random(81)
    n=[7,10,15][tier]
    outlines=[]
    for j in range(4):
        orient(j)
        for i in range(n):
            a=i/n
            v=X*(a*2-1)+F
            r=2.373-rng.uniform(0,.006)-.0045*cos(j+4*a)
            h=.164+rng.uniform(-.058,.043)-.025*v.x+.012*v.y
            outlines.append([v*r+Z*3.433,v*(r-.031)+Z*(3.443+h*.71),
                        v*(r-rng.uniform(.096,.204))+Z*(3.443+h)])
            if tier:outlines[-1].append(v*1.55+Z*(3.663-.056*v.x+rng.uniform(-.02,.018)))
    for i,a in enumerate(outlines):
        b=outlines[(i+1)%len(outlines)]
        for j in range(1,len(a)):
            face([a[j-1],b[j-1],b[j],a[j]],'snow',section((i%n)/n,(i%n+1)/n,(j-1)*.074,j*.074),True)
        crown=[a[-1],b[-1],V((0,.15,3.723))]
        face(crown,'snow',[(.5+q.x*.203,.5+q.y*.203) for q in crown],True)
    orient(0)

def save(key):
    global tier,verts,faces,attrs,lookup,uvs
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    tier=KEYS.index(key)
    verts,faces,attrs,lookup,uvs=[],[],[],{},[]
    orient(0)
    box(-2.008,2.008,-2.008,2.008,-.99994,.005,'oak','flrbu')
    box(-2.01,2.01,-2.01,2.01,-.002,.151,'sleeper','flrtu')
    for j in range(4):
        orient(j)
        wall(j)
        if j!=2:window(j)
        if j==0:
            entrance()
            bank(-1.059,.705,1.927,.352,.041,.264,[6,10,14][tier],412)
        if j==1:bank(-.23,1.165,1.941,.341,.039,.328,[7,11,14][tier],206)
        print('elevation',j,count())
    roof()
    cap=[1439,2158,2878][tier]
    print(key,count(),'/',cap,flush=True)
    assert count()<=cap
    for which,fun in [('lo',min),('hi',max)]:
        assert all(abs(fun(coords)-lim)<1e-5 for coords,lim in zip(zip(*verts),SPEC[which]))
    me=bpy.data.meshes.new('Patrol cabin')
    me.from_pydata(verts,[],faces)
    assert not me.validate(verbose=True)
    im=bpy.data.images.load(str(D/'Patrol025.jpg'))
    im.pack()
    for name,m,r in [("Painted pine",0,.81),("Thermal glass",.17,.49),("Galvanized steel",.43,.55),("Powder",0,.92),("Ice",.13,.29)]:
        me.materials.append(shader(name,m,r,im))
    layer=me.uv_layers.new(name='Hut atlas')
    layer.data.foreach_set('uv',[v for pair in uvs for v in pair])
    for poly,(role,smooth) in zip(me.polygons,attrs):
        poly.material_index=role
        poly.use_smooth=smooth
    me.update()
    ob=bpy.data.objects.new('Patrol hut',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,
                              export_image_format='AUTO',export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    save(key)
