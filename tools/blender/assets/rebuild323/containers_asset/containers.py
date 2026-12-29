"""Rebuild the three freight container tiers from the owner references in Blender Asset Studio."""
import bpy
from pathlib import Path
from math import pi,tau,cos,sin
from mathutils import Vector as V
import sys,json

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from coatings import D,N,RECT
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPECS=json.loads((ROOT/'spec.json').read_text())
Z=V((0,0,1))
UV=[(0,0),(1,0),(1,1),(0,1)]
CAPS=(902,1353,1804)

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
    shader.inputs['Specular IOR Level'].default_value=.155
    nt.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    return m

def face(points,key,uv=UV,smooth=False,reverse=False):
    assert len(points)==len(uv)
    x,y,w,h=RECT[key]
    role=1 if key in ('zinc','saddle','cam','pin','latch','plate','hinge') else 2 if key=='gasket' else 0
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
    return X*x+F*d+Z*z+V((.0125,0,0))

def section(a,b,c,d):
    return [(a,c),(b,c),(b,d),(a,d)]

def panel(l,r,d,b,t,k,uv=UV):
    face([p(x,d,z) for x,z in section(l,r,b,t)],k,uv)

def box(l,r,back,front,b,t,key,faces='flrtbu',end=None):
    pts=[p(x,y,z) for y in (front,back) for x,z in section(l,r,b,t)]
    for j,(ids,w,h) in enumerate([((0,1,2,3),r-l,t-b),((4,0,3,7),front-back,t-b),
                ((1,5,6,2),front-back,t-b),((3,2,6,7),r-l,front-back),
                ((4,5,1,0),r-l,front-back),((5,4,7,6),r-l,t-b)]):
        if 'flrtbu'[j] not in faces:continue
        k=end if not j and end else key
        uv=UV
        if k in ('rail','post','zinc','gasket'):
            sw=min(1,max(.16,max(w,h)/(.7 if k=='zinc' else 2.35)))
            s=(1-sw)*((abs(l)+t)*3.18%1)
            uv=section(s,s+sw,0,1)
            if h>w:uv=uv[-1:]+uv[:-1]
        face([pts[i] for i in ids],k,uv)

def slot(pts,key,recess):
    if not recess:
        face(pts,key)
        return
    a,b,c,d=pts
    normal=(b-a).cross(d-a).normalized()
    def at(uv,depth=0):
        return a+(b-a)*uv[0]+(d-a)*uv[1]-normal*depth
    outer=[(0,0),(.5,0),(1,0),(1,.5),(1,1),(.5,1),(0,1),(0,.5)]
    w,h=(.347,.251) if key=='topslot' else (.221,.336)
    inn=[(.5+w*cos(i*pi/4-3*pi/4),.5+h*sin(i*pi/4-3*pi/4)) for i in range(8)]
    for i in range(8):
        uv=[outer[i-1],outer[i],inn[i],inn[i-1]]
        face([at(pt) for pt in uv],key,uv)
        face([at(inn[i-1]),at(inn[i]),at(inn[i],.035),at(inn[i-1],.035)],'gasket')
    face([at(pt,.035) for pt in inn],key,inn)

def sill():
    box(-2.848,2.848,1.094,1.217,.008,.158,'rail','tb')
    if not tier:
        panel(-2.848,2.848,1.217,.008,.158,'sill')
        for sign in [-1,1]:
            x=sign*1.338
            panel(x-.194,x+.194,1.219,.019,.135,"pocket")
        return
    # Continuous painted fascia wrapping the two recessed forklift pockets.
    for a,b,c,d in [(-2.848,2.848,.008,.019),(-2.848,2.848,.135,.158),
                 (-2.848,-1.532,.019,.135),(-1.144,1.144,.019,.135),(1.532,2.848,.019,.135)]:
        panel(a,b,1.217,c,d,'sill',section(a/5.696+.5,b/5.696+.5,(c-.008)/.15,(d-.008)/.15))
    for x in [-1.338,1.338]:
        rim=section(x-.194,x+.194,.019,.135)
        for i in range(4):
            face([p(*args) for args in [(rim[j][0],dep,rim[j][1]) for j,dep in
                 ((i-1,1.217),(i,1.217),(i,1.11),(i-1,1.11))]],'edge')
        panel(x-.194,x+.194,1.11,.019,.135,'pocket')

def knuckle(x,z):
    n=5 if tier==1 else 8
    d,r=3.025,.021
    rod(x,d,z-.088,z+.088,r,n)
    for side in [-1,1]:
        pts=[(cos(i*tau/n),sin(i*tau/n)) for i in range(n)]
        face([p(x+r*u,d-r*v,z+side*.088) for u,v in pts],'zinc',[(.5+.48*u,.5+.48*v) for u,v in pts],reverse=side<0)

def frame():
    for side in (0,2):
        orient(side)
        for sign in [-1,1]:
            l,r=sorted([sign*2.84,sign*3.0475])
            box(l+.008,r-.008,1.051,1.223,.153,2.441,'post','flru')
            for b,t in [(0,.154),(2.44,2.59)]:
                pts=[p(x,y,z) for y in (1.232,1.043) for x,z in section(l,r,b,t)]
                for i,inds in enumerate([(0,1,2,3),(4,0,3,7),(1,5,6,2),(3,2,6,7),(4,5,1,0),(5,4,7,6)]):
                    q=[pts[k] for k in inds]
                    if i==0 or i==(1 if sign<0 else 2):
                        slot(q,'socket',tier==2 and b>0)
                    elif i==3 and b>0:slot(q,'topslot',tier>=1)
                    elif i==4 and b>0 or i==3 and b==0:continue
                    else:face(q,'edge')
        box(-2.848,2.848,1.094,1.217,2.441,2.566,'rail','ftbu')
        sill()
        for sign in [-1,1]:
            x=sign*2.603
            box(x-.128,x+.128,1.142,1.223,2.037,2.223,'edge','flrtb' if tier else 'ft','vent')
    for side in (1,3):
        orient(side)
        box(-1.055,1.055,2.832,3.016,2.441,2.568,'rail','ftb')
        box(-1.055,1.055,2.832,3.016,.006,.158,'rail','ftb')
    orient(0)
    face([p(x,d,.025) for x,d in section(-2.865,2.865,-1.121,1.121)],'rail')

def ribs(n):
    yield 0,0
    for i in range(n):
        for u,dep in [(0.152,0),(.304,1),(.696,1),(.848,0)]:
            yield (i+u)/n,dep
    yield 1,0

def panels():
    for j,name,span,outer in [(0,'front',2.86,1.204),(2,'rear',2.86,1.204),(3,'fixed',1.071,3.003)]:
        orient(j)
        path=list(ribs(13 if j!=3 else 5))
        for (u,y),(v,z) in zip(path,path[1:]):
            face([p(span*(2*a-1),outer-.061*b,t) for a,b,t in
                [(u,y,.146),(v,z,.146),(v,z,2.451),(u,y,2.451)]],name,section(u,v,0,1))
    orient(0)
    path=list(ribs(11))
    for (u,y),(v,z) in zip(path,path[1:]):
        face([p(2.874*(2*a-1),d,2.563-.048*b) for a,b,d in
            [(u,y,1.123),(v,z,1.123),(v,z,-1.123),(u,y,-1.123)]],'roof',[(0,1-u),(0,1-v),(1,1-v),(1,1-u)])

def rod(x,d,z0,z1,r,n):
    def point(i,z):
        t=i*tau/n
        return p(x+r*cos(t),d-r*sin(t),z)
    for i in range(n):
        face([point(i,z0),point((i+1)%n,z0),point((i+1)%n,z1),point(i,z1)],'zinc',
            [(0,i/n),(0,(i+1)/n),(1,(i+1)/n),(1,i/n)],True)

def handle(x,sign,length):
    # The folded lever tapers into a chamfered free end. Only the side
    # facing its hub is fully buried in the pivot block.
    profile=[(0,0),(length-.012,.004),(length,.015),(length,.029),(length-.012,.04),(0,.044)]
    uv=[(u/length,v/.044) for u,v in profile]
    ring=lambda depth:[p(x+u*sign,depth,1.096+v) for u,v in profile]
    near,far=ring(3.042),ring(3.002)
    face(near,'zinc',uv,reverse=sign<0)
    for j in range(5):
        if not tier and j in (1,3):continue
        face([far[j],far[j+1],near[j+1],near[j]],'zinc',reverse=sign<0)

def doors():
    orient(3)
    box(-1.004,-.774,2.938,3.023,.606,.869,'zinc','flrtb','plate')
    orient(1)
    panel(-1.076,1.076,2.866,.136,2.462,'gasket')
    box(-.033,.033,2.865,2.94,.141,2.46,'gasket','flr')
    for sign in [-1,1]:
        l,r=sorted([sign*.038,sign*1.017])
        panel(l,r,2.90,.199,2.405,'door',section(.5+l/2.068,.5+r/2.068,0,1))
        box(l,r,2.861,2.90,.199,2.405,'rail','lrtb')
        for z in (.747,1.738):
            box(l+.049,r-.049,2.898,2.938,z-.047,z+.047,'rail','flrtb' if tier else 'ftb')
        x=sign*1.094
        for z in (.431,1.286,2.211):
            box(x-.111,x+.111,2.897,3.042,z-.067,z+.067,'edge','ftb','hinge')
            if tier:knuckle(x,z)
        for inner in (True,False):
            x=sign*(.23 if inner else .69)
            rod(x,2.974,.109,2.479,.032,(6,9,12)[tier])
            for z in (.107,2.48):
                box(x-.066,x+.066,2.948,3.034,z-.033,z+.033,'zinc','flrtb' if tier else 'ftb','cam')
                if tier==2:box(x-.028,x+.028,2.964,3.042,z-.048,z+.048,'zinc','flrtb')
            for z in (.272,2.336):
                box(x-.083,x+.083,2.89,3.017,z-.061,z+.061,'zinc','flrtb','saddle')
            box(x-.062,x+.062,2.938,3.027,1.052,1.186,'zinc','flrtb','pin')
            handle(x,sign,.337 if inner else .225)
            if inner:
                xc=x+sign*.161
                box(xc-.029,xc+.029,2.898,3.032,1.026,1.207,'zinc','flrtb' if tier else 'f','latch')
    box(-.979,-.756,2.895,2.921,.452,.707,'zinc','flrtb','plate')

def model():
    panels()
    frame()
    doors()

def save(key):
    global tier,verts,faces,attrs,lookup,uvs,unit
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    unit=key[:3]
    SPEC=SPECS[unit]
    tier=('', '-medium','-high').index(key[3:])
    verts,faces,attrs,lookup,uvs=[],[],[],{},[]
    model()
    cap=CAPS[tier]
    print(key,count(),'/',cap,flush=True)
    assert count()<=cap
    for which,fun in [('lo',min),('hi',max)]:
        assert all(abs(fun(coords)-lim)<1e-5 for coords,lim in zip(zip(*verts),SPEC[which]))
    me=bpy.data.meshes.new('freight container')
    me.from_pydata(verts,[],faces)
    assert not me.validate(verbose=True)
    im=bpy.data.images.load(str(D/f'{unit}.jpg'))
    im.pack()
    for name,m,r in [('Enamel',.075,.67),('Galvanized steel',.37,.59),('Rubber seal',0,.85)]:
        me.materials.append(shader(name,m,r,im))
    layer=me.uv_layers.new(name='freight container atlas')
    layer.data.foreach_set('uv',[v for pair in uvs for v in pair])
    for poly,(role,smooth) in zip(me.polygons,attrs):
        poly.material_index=role
        poly.use_smooth=smooth
    me.update()
    ob=bpy.data.objects.new('freight container',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,
                              export_image_format='AUTO',export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    save(key)
