"""Rebuild the three washhouse tiers from the owner references in Blender Asset Studio."""
import bpy
from pathlib import Path
from math import pi,tau,cos,sin,radians,sqrt
from mathutils import Vector as V
import random,sys,json

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from washhouse041_art import D,N,RECT
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['041']
Z=V((0,0,1))
UV=[(0,0),(1,0),(1,1),(0,1)]
KEYS=['041','041-medium','041-high']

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
    role=1 if key in ("iron","roof","latch","strap","silver","bolt") else 2 if key=="glass" else 3 if key in ("snow","path") else 4 if key=="stone" else 0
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
        if k in ('end','strap','bolt','latch','glass','void'):
            uv=UV if k!='latch' else UV[-1:]+UV[:-1]
        else:
            w,h,rotate=(h,w,True) if h>w else (w,h,False)
            sw=min(1,max(.09,w/(3.0 if k[0]=='w' else .69)))
            sh=min(1,max(.22,h/.25))
            s=(1-sw)*((abs(l)+t)*3.18%1)
            uv=section(s,s+sw,0,sh)
            if rotate:uv=uv[-1:]+uv[:-1]
        face([pts[i] for i in ids],k,uv)

def top(y):
    return 3.016-.149*y

def wood(i):
    return 'w'+str(i%15)

def jamb(x,d,z,k):
    box(x-.069,x+.069,1.815,d,.144,z,k,'flr')
    if tier:
        box(x-.054,x+.054,d-.015,d+.02,.156,z-.014,k,'flrtb')

def pin(x,d,z,r,h,k):
    n=(4,6,8)[tier]
    rings=[[p(x+r*cos(tau*i/n),d-r*sin(tau*i/n),a) for i in range(n)] for a in (z,z+h)]
    for i in range(n):
        j=(i+1)%n
        face([rings[0][i],rings[0][j],rings[1][j],rings[1][i]],k,smooth=True)
    for i in (0,1):face(rings[i],k,[(.5+.47*cos(tau*j/n),.5+.47*sin(tau*j/n)) for j in range(n)],reverse=not i)

def door(x,i):
    # Uprights break up short runs of horizontal siding on each side of a recessed leaf.
    for side in (-1,1):
        a,b=sorted((x+side*.679,x+side*.953))
        for j in range(7):
            z=.15+j*.38
            panel(a,b,2.067,z,z+.38,'clap',section(.04*j,.55+.04*j,0,1))
            if tier==2 and j%2==0:box(a,b,2.064,2.081,z,z+.016,'clap','ftb')
        jamb(x+.622*side,2.019,2.696,wood(i*3+3))
    panel(x-.695,x+.695,1.829,.147,2.817,'void')
    for a in range(5):
        u=x-.552+a*.221
        box(u,u+.217,1.827,1.906+.004*sin(a+i),.169,2.633,wood(4*i+a),'flr')
    box(x-.661,x+.661,1.83,2.113,2.616,2.76,wood(i*3+8),'flrtb')
    box(x-.94,x+.94,1.917,2.067,2.755,2.835,wood(i+5),'flrtb')
    panel(x-.945,x+.945,1.951,2.834,3.355,'void')
    for z in (2.878,3.009,3.139):
        box(x-.899,x+.899,1.943,2.088,z,z+.067,wood(i*7+int(z*20)),'ftb')
    # Grille is a dark pocket, overlaid with three raised horizontal louvers.
    panel(x-.196,x+.196,1.914,2.002,2.303,'void')
    for z in [2.012,2.129,2.246]:
        box(x-.215,x+.215,1.903,1.972,z,z+.048,'iron','flrtb')
        if tier:box(x-.21,x+.21,1.97,1.978,z+.037,z+.046,'roof','ft')
    if tier:
        for u in (x-.184,x+.184):
            box(u-.012,u+.012,1.91,1.927,2.0,2.307,'iron','flr')
    for z in (.487,2.312):
        box(x-.554,x-.256,1.891,1.958,z-.046,z+.046,'iron','flrtb','strap')
        box(x-.618,x-.52,1.902,1.973,z-.105,z+.105,'iron','flrtb')
        pin(x-.541,1.966,z-.10,.038,.201,'iron')
        if tier:
            for u in (x-.46,x-.304):
                box(u-.013,u+.013,1.956,1.97,z-.013,z+.013,'iron','flrtb','bolt')
        if tier==2:
            for b in (z-.111,z+.097):pin(x-.541,1.966,b,.043,.013,'iron')
    # The bright handle projects forward from its own shadow line.
    box(x+.343,x+.47,1.895,1.934,1.205,1.563,'iron','flrtb')
    box(x+.355,x+.459,1.933,1.956,1.215,1.551,'silver','flrtb','latch')
    box(x+.387,x+.425,1.944,2.029,1.362,1.416,'iron','flrtb')
    box(x+.38,x+.429,2.024,2.061,1.281,1.428,'silver','flrtbu')
    box(x-.639,x+.639,1.87,2.216,.128,.163,wood(8+i),'ft')
    if tier:
        for z in [2.623,2.728]:
            box(x-.65,x+.65,2.101,2.13,z,z+.019,wood(i+8),'ftb')
    print('door',i,count())

def carcass():
    for j in (1,2,3):
        orient(j)
        span,width,size=(4.249,2.077,29) if j==2 else (2.049,4.295,15)
        for i in range(size):
            a=-span+2*span*i/size
            b=-span+2*span*(i+1)/size
            k=wood(i*7+j*4+i//15)
            def at(u,d,z):
                q=p(u,d,z)
                return p(u,d,top(q.y)+.026) if z>1 else q
            def plank(l,r,d,e,u,v):
                face([at(l,d,.145),at(r,e,.145),at(r,e,3),at(l,d,3)],k,[(0,u),(0,v),(1,v),(1,u)])
            if not tier:plank(a,b,width,width,0,1)
            else:
                plank(a,a+.017,width-.019,width,0,.082)
                plank(a+.017,b-.017,width,width,.082,.918)
                plank(b-.017,b,width,width-.019,.918,1)
            if tier==2 and i%5==0:
                box(a+.045,a+.063,width-.002,width+.006,.246,.264,'iron','flrtb','bolt')
        if j!=2:
            box(-2.04,2.04,4.245,4.384,1.543,1.72,'w8','flrtb')
            if tier:
                for a in (-1.834,1.834):
                    box(a-.031,a+.031,4.376,4.402,1.601,1.663,'iron','flrtb','bolt')
    orient(0)
    for j in range(5):
        x=(j-2)*2.1
        box(x-.145,x+.145,1.802,2.181,.141,3.334,wood(j*3+1),'flru')
        if tier:
            box(x-.115,x+.115,2.17,2.198,.16,3.334,wood(j*3+1),'flr')
    for x in (-4.2,4.2):box(x-.148,x+.148,-2.139,-1.878,.141,2.739,'w4','flru')
    print('structure',count())

def furnishings():
    orient(1)
    box(-.60,1.4,4.26,4.465,.961,1.255,'w12','flrtb')
    box(-.60,1.4,4.7,5.16,.62,.718,'w9')
    for y in (-.45,1.25):
        box(y-.067,y+.067,4.92,5.066,0,.629,'w5')
        box(y-.043,y+.043,4.28,5.067,.551,.628,'w6','flrb')
        for z in (.999,1.197):
            box(y-.017,y+.017,4.46,4.478,z,z+.034,'iron','flrtb','bolt')
    orient(0)
    box(-.034,.034,2.15,2.37,2.345,2.428,'iron','flrtb')
    box(-.109,.109,2.214,2.421,2.024,2.328,'glass')
    box(-.144,.144,2.185,2.455,2.312,2.389,'iron')
    box(-.119,.119,2.2,2.439,2.011,2.062,'iron')
    for x in [-.1,.1]:
        for y in (2.224,2.409):
            box(x-.012,x+.012,y-.012,y+.012,2.032,2.331,'iron','flru')
    if tier:
        pin(0,2.32,2.383,.067,.061,'iron')
        pin(0,2.32,1.976,.052,.051,'iron')
    print('bench and lamp',count())

def eaves():
    orient(0)
    def layer(l,r,a,b,h,t,k,visible='flrtbu',end=None):
        # Tilt the full beam before insertion so shared vertices retain one elevation.
        pts=[(x,y,top(y)+z) for y in (a,b) for x,z in section(l,r,h,t)]
        for j,ids in enumerate(((0,1,2,3),(4,0,3,7),(1,5,6,2),(3,2,6,7),(4,5,1,0),(5,4,7,6))):
            if 'flrtbu'[j] in visible:
                tile=end if end and j in (0,5) else k
                uv=section(0,1,.17,.71) if tile.startswith('w') and j in (0,5) else UV
                face([pts[i] for i in ids],tile,uv)
    layer(-4.80993,4.80993,-2.45,2.45,0,.113,'w6')
    layer(-4.8,4.8,-2.443,2.443,.113,.167,'roof')
    for i in range(17):
        x=-4.56+.57*i
        layer(x-.044,x+.044,-2.412,2.412,.159,.284028,'roof','flrtu')
        if tier:
            layer(x-.056,x+.056,-2.412,2.412,.253,.284028,'iron','flrbu')
        if not i%2:
            layer(x-.088,x+.088,-2.409,-1.981,-.154,.018,'w4','flrbu','end')
            layer(x-.088,x+.088,1.98,2.408,-.154,.016,'w5','flrbu','end')
    if tier:
        for x in (-4.54,4.54):
            for j in range(5):
                y=(j-2)*1.041
                layer(x-.23,x+.23,y-.078,y+.078,-.143,.023,'w7','flrbu','end')
    # Wind has swept the standing seams bare near the drip edges.
    rng=random.Random(31415)
    n=(26,30,40)[tier]
    for i in range(n+1):
        x=-4.711+9.422*i/n
        l=-1.98+.181*sin(2*x)-.102*cos(3*x)+rng.uniform(-.194,.194)
        r=1.95+.268*cos(x*1.65)+rng.uniform(-.12,.12)
        pts=[(l,.149),(l+.108,.217),(0,.273),(r-.212,.266),(r,.151)]
        if tier==2:pts.insert(2,(l*.51,.271))
        row=[(x,y,top(y)+z+(rng.uniform(-.027,.023) if j not in (0,len(pts)-1) else 0)) for j,(y,z) in enumerate(pts)]
        if i:
            for j in range(len(row)-1):
                f=[prev[j],row[j],row[j+1],prev[j+1]]
                face(f,'snow',[(.5+x/9.6,.5+y/5.2) for x,y,z in f],True)
        if i in (0,n):
            for j in range(len(row)-1):
                a,b=row[j],row[j+1]
                face([a,b,(x,b[1],b[2]-.16),(x,a[1],a[2]-.16)],'snow',reverse=i==n)
        prev=row
    print('roof',count())

def ground():
    orient(0)
    box(-4.449,4.449,-2.183,2.184,-.99997,.055,'stone')
    box(-4.489,4.489,-2.23,2.229,.039,.151,'stone')
    box(-4.434,4.434,1.96,2.259,.099,.153,'w12','ftb')
    rng=random.Random(541)
    for rear in (False,True):
        n=[16,24,32][tier]
        for i in range(n+1):
            x=(2*i/n-1)*(3.956 if rear else 4.473)
            if rear:
                f=min(1,i*.51,(n-i)*.51)
                h=f*(.427+.078*sin(x*2)+rng.uniform(-.066,.064))
                pts=[(2.067,.067+h),(2.221,.056+h*.83),(2.49583 if i==n//2 else 2.42+rng.uniform(-.045,.063),-.007)]
                if tier:pts.insert(2,(2.327,h*.54))
            else:
                h=.027+.122*max(0,cos(x*pi/1.05))**2+rng.uniform(-.009,.007)
                pts=[(-2.68228 if i==n//2 else -2.624+rng.uniform(-.05,.052),-.007),(-2.447,h*.696),(-2.218,h+.018)]
                if tier:pts.insert(1,(-2.542,h*.31))
            row=[(x,y,z) for y,z in pts]
            if i:
                for j in range(len(pts)-1):
                    face([prev[j],row[j],row[j+1],prev[j+1]],'snow' if rear else 'path',section(((i-1)%(n//2))*2/n,((i-1)%(n//2)+1)*2/n,j/(len(row)-1),(j+1)/(len(row)-1)),True)
            if i in (0,n):
                for a,b in zip(row,row[1:]):
                    face([a,b,(x,b[1],-.008),(x,a[1],-.008)],'snow',reverse=bool(i))
            prev=row

def model():
    ground()
    carcass()
    for i in range(4):door((i-1.5)*2.1,i)
    furnishings()
    eaves()

def save(key):
    global tier,verts,faces,attrs,lookup,uvs
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    tier=KEYS.index(key)
    verts,faces,attrs,lookup,uvs=[],[],[],{},[]
    model()
    cap=[2300,3453,4604][tier]
    print(key,count(),'/',cap,flush=True)
    assert count()<=cap
    for which,fun in [('lo',min),('hi',max)]:
        assert all(abs(fun(coords)-lim)<1e-5 for coords,lim in zip(zip(*verts),SPEC[which]))
    me=bpy.data.meshes.new('washhouse')
    me.from_pydata(verts,[],faces)
    assert not me.validate(verbose=True)
    im=bpy.data.images.load(str(D/'Washhouse041.jpg'))
    im.pack()
    for name,m,r in [["Oiled larch",0,0.79],["Zinc",0.46,0.56],["Lantern glass",0.2,0.33],["Snow",0,0.92],["Stone",0,0.93]]:
        me.materials.append(shader(name,m,r,im))
    layer=me.uv_layers.new(name='washhouse atlas')
    layer.data.foreach_set('uv',[v for pair in uvs for v in pair])
    for poly,(role,smooth) in zip(me.polygons,attrs):
        poly.material_index=role
        poly.use_smooth=smooth
    me.update()
    ob=bpy.data.objects.new('washhouse',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,
                              export_image_format='AUTO',export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    save(key)
