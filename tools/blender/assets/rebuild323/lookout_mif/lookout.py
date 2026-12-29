"""Observation trestle with three internal stair flights. Run paint.py, then Blender -P lookout.py -- 022 022-medium 022-high."""
from mathutils import Vector as V
from math import sin,cos,pi,tau
from pathlib import Path
import bpy,sys,json,random
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
D=Path('/home/siduck/ssd/tmp/lookout_mif')
spec=json.loads((OUT.parent/'spec.json').read_text())['022']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
Q=[(.002,.002),(.998,.002),(.998,.998),(.002,.998)]
SIGNS=(-1,1)
SIDES=(-Y,X,Y,-X)
CORNERS=((-1,-1),(1,-1),(1,1),(-1,1))
WOOD=('Braces','Post','Beam','Trim','Girt','Fascia')

def mat(name):
    m=bpy.data.materials.new('Lookout | '+name)
    m.use_nodes=True
    tree=m.node_tree
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(D/(name+'.jpg')))
    node.image.pack()
    node.location=(-510,220)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Pane':.24,'Plate':.57,'Rail':.55,'Iron':.46}.get(name,.8)
    bs.inputs['Metallic'].default_value=.26 if name in ('Plate','Iron','Rail','Stud') else 0
    bs.inputs['Specular IOR Level'].default_value=.17
    tree.links.new(node.outputs[0],bs.inputs['Base Color'])
    return m.name

def face(ps,m,uv=None,axis=None,offset=0):
    def index(v):
        k=tuple(v)
        if k not in cache:
            cache[k]=len(verts)
            verts.append(k)
        return cache[k]
    p=list(map(V,ps))
    if uv is None:
        n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
        u=(axis if axis is not None else Z).cross(n)
        if u.length<.001:u=(Y if abs(n.y)<.85 else X).cross(n)
        u.normalize()
        v=n.cross(u)
        h=3.1 if m in WOOD else .61
        w=1.24 if m in WOOD else .61
        uv=[(offset+q.dot(u)/w,.16+q.dot(v)/h) for q in p]
    faces.append([index(q) for q in p])
    maps.append(uv)
    slots.append(mats.setdefault(m,len(mats)))

def beam(a,b,w,h,m='Post',guide=Z,caps=True,bevel=0):
    a,b=V(a),V(b)
    k=(b-a).normalized()
    i=guide.cross(k)
    if i.length<.02:i=Y.cross(k)
    i.normalize()
    j=k.cross(i)
    x=w*.5;y=h*.5;c=bevel
    outline=[(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)] if c else [(-x,-y),(x,-y),(x,y),(-x,y)]
    p=[a+i*u+j*v for u,v in outline]
    q=[b+i*u+j*v for u,v in outline]
    off=rng.random()
    for t in range(len(p)):
        if m=='Girt' and t in (0,2):
            face([p[t-1],p[t],q[t],q[t-1]],m,[(.001,.001),(.001,.999),(.999,.999),(.999,.001)])
        else:
            face([p[t-1],p[t],q[t],q[t-1]],'Braces' if m=='Girt' else m,axis=k,offset=off)
    if caps:
        end='End' if m in WOOD else m
        for row in ([q] if caps=='tip' else [p[::-1],q]):
            face(row,end,[(.5+(v-a).dot(i)*.995/w,.5+(v-a).dot(j)*.995/h) for v in row])

def block(c,size,m='Post',caps=True):
    x,y,z=size;c=V(c)
    if max(size)==z:beam(c-Z*z/2,c+Z*z/2,x,y,m,Y,caps)
    elif max(size)==x:beam(c-X*x/2,c+X*x/2,y,z,m,Z,caps)
    else:beam(c-Y*y/2,c+Y*y/2,x,z,m,Z,caps)

def panel(c,i,j,w,h,m,uv=Q):
    c=V(c)
    face([c+i*.5*w*a+j*.5*h*b for a,b in CORNERS],m,uv)

def raise_plate(c,n,w,h,m,depth):
    i=Z.cross(n)
    panel(c,i,Z,w,h,m)
    if depth>0:
        ring=[c+i*(a*w*.5)+Z*(b*h*.5) for a,b in CORNERS]
        lower=[p-n*depth for p in ring]
        for k in range(4):face([lower[k-1],lower[k],ring[k],ring[k-1]],'Iron')
    if m=='Plate' and tier==2:
        for side in SIGNS:
            for level in SIGNS:
                pin(c+i*(side*w*.264)+Z*(level*h*.294),n,.039,.026)

def pin(c,n,r,d):
    i=Z.cross(n);j=Z
    a=[c+n*(-.002)+r*(i*cos(t*tau/4+pi/4)+j*sin(t*tau/4+pi/4)) for t in range(4)]
    b=[p+n*d for p in a]
    for t in range(4):face([a[t-1],a[t],b[t],b[t-1]],'Iron')
    face(b,'Stud',[(.5+.49*cos(t*tau/4+pi/4),.5+.49*sin(t*tau/4+pi/4)) for t in range(4)])

def span(z):
    return 2.4-.54*z/7.55

def legs():
    for a,b in CORNERS:
        def p(z):
            return V((a*span(z),b*span(z),z))
        beam((a*2.243,b*2.243,spec['lo'][2]),(a*2.243,b*2.243,.523),.71402,.71402,'Pier',Y,True,.027 if tier else 0)
        beam(p(.305),p(7.39),.327,.327,'Post',Y,False,.016 if tier else 0)
    # The rising brace follows the corner that its opposite face leaves.
    # The twelve brace ends land at the post axes just behind the iron straps.
    for index,n in enumerate(SIDES):
        i=Z.cross(n)
        for z in (2.90,5.15):
            c=n*(span(z)+.169)+Z*z
            w=span(z)+.124
            beam(c-i*w,c+i*w,.138,.266,'Girt')
            for s in SIGNS:
                raise_plate(c+i*s*span(z)+n*.084,n,.309,.306,'Stud',.032 if tier else 0)
            if tier:raise_plate(c+n*.074,n,.107,.126,'Stud',0)
        for b,(z0,z1) in enumerate([(.622,2.90),(2.90,5.15),(5.15,7.305)]):
            sign=1 if (index+b)%2==0 else -1
            a=n*(span(z0)+.055)+i*(sign*span(z0))+Z*z0
            d=n*(span(z1)+.055)-i*(sign*span(z1))+Z*z1
            beam(a,d,.137,.158,'Braces',Z,False)
        for s in SIGNS:
            c=i*s*1.88+n*2.096+Z*7.283
            raise_plate(c,n,.468,.577,'Plate',.094 if tier else .061)
            if tier:raise_plate(i*s*span(.644)+n*(span(.644)+.186)+Z*.644,n,.288,.285,'Stud',.044)
    # Each bent is carried on two solid members with a narrow packing gap.
    for s in SIGNS:
        for offset in (-.105,.105):
            y=1.863*s+offset
            block((0,y,7.35),(4.15,.185,.327),'Beam')
        block((s*1.858,0,7.356),(.294,3.383,.324),'Beam',False)
    if tier:
        for x in [-1.19,.32,1.115]:
            block((x,0,7.434),(.136,4.865,.146),'Braces')

def staircase():
    # Negative Y is the front. The stair starts there on the left and
    # turns at the rear, front and rear landings in that order.
    for flight,(lo,hi,start) in enumerate([(.05,2.90,-1),(2.90,5.15,1),(5.15,7.52,-1)]):
        x=.42 if flight==1 else -.42
        a=V((x,start*1.35,lo));b=V((x,-start*1.35,hi))
        for s in SIGNS:
            # The upper end of each stringer disappears inside the landing.
            beam(b+X*s*.38,a+X*s*.38,.08,.187,'Braces',Z,'tip')
        for k in range(10):
            q=a.lerp(b,(k+.5)/10)
            block(q+Z*.036,(.762,.258,.072),'Trim',caps=bool(tier))
        y=-start*1.35
        landing=hi if flight<2 else 7.474
        block((0,y,landing-.026),(2.003,.603,.099),'Post')
        if tier:
            sidex=-1 if x<0 else 1
            base=a+X*.378*sidex
            end=b+X*.378*sidex
            for p in [base,end]:
                beam(p,p+Z*.76,.044,.047,'Rail',Y,False)
            beam(base+Z*.763,end+Z*.763,.046,.051,'Rail')
        if tier==2:
            beam((-.967,y,landing-.117),(.967,y,landing-.117),.139,.124,'Beam')
    # The underside of the stair hatch has its own pair of trimmers.
    for x in (-.9,.08):block((x,.823,7.466),(.092,1.51,.175),'Beam',False)

def balcony():
    # Recessed stair opening in the underside of the deck. A closed lid
    # finishes the floor of the observation room overhead.
    h=2.60001
    for n in SIDES:
        i=Z.cross(n)
        panel(n*h+Z*7.651,i,Z,h*2,.316,'Fascia',[(.005,.002),(.005,.998),(.269,.998),(.269,.002)])
    panel((0,0,7.809),X,Y,2*h,2*h,'Walkway')
    for x0,x1,y0,y1 in [(-h,-.867,-h,h),(.04,h,-h,h),(-.867,.04,-h,.068),(-.867,.04,1.586,h)]:
        panel(((x0+x1)/2,(y0+y1)/2,7.493),X,-Y,x1-x0,y1-y0,'Beam')
    panel((-.4135,.827,7.736),X,-Y,.921,1.527,'Boards')
    for n in SIDES:
        i=Z.cross(n)
        for z in [8.44,9.065]:
            c=n*2.453+Z*z
            beam(c-i*2.489,c+i*2.489,.06,.067,'Rail',Z,False)
        for x in [-2.453,-1.21,0,1.21]:
            c=i*x+n*2.453
            beam(c+Z*7.792,c+Z*9.093,.069,.069,'Rail',Y,False)
            if tier:panel(c+n*.041+Z*7.856,i,Z,.126,.178,'Stud')
        # Broken dusting on the top guard, avoiding a continuous white bar.
        for a,b in [(-2.39,-1.105),(.145,1.823)]:
            p=n*2.453+Z*9.099
            face([p+i*a-n*.027,p+i*b-n*.027,p+i*(b-.084)+n*.028,p+i*(a+.035)+n*.025][::-1],'Ice')
        # Windblown snow settles in a different corner of each return.
        p=n*2.174-i*1.948+Z*7.808
        rim=[p-i*.451,p-n*.224+i*.098,p+i*.365+n*.051,p+n*.274-i*.152]
        for j in range(4):
            face([rim[j],rim[j-1],p+Z*.103],'Ice')
        if tier:
            block(n*2.526+Z*7.805,(5.016,.107,.09) if n.y else (.107,5.016,.09),'Trim')

def joinery(n,x):
    i=Z.cross(n)
    c=n*1.866+i*x+Z*10.109
    def ring(offset,w,h):
        return [c+n*offset+i*(a*w/2)+Z*(b*h/2) for a,b in CORNERS]
    rings=[ring(0,1.119,1.462),ring(.131,1.119,1.462),ring(.131,.933,1.251),ring(.016,.933,1.251)]
    for k,(a,b) in enumerate(zip(rings,rings[1:])):
        for j in range(4):
            axis=Z if j%2==0 else i
            face([a[j-1],a[j],b[j],b[j-1]],['Beam','Trim','Braces'][k],axis=axis,offset=.55+x*.21)
    # Vary the reflected tree line across bays while keeping the glass upright.
    margin=(.039 if x<0 else .103 if x>0 else .005)
    u1,u2=(.994,.027) if x<0 else (.012,.985)
    panel(c+n*.014,i,Z,.965,1.299,'Pane',[(u1,margin),(u2,margin),(u2,.991),(u1,.991)])
    mid=c+n*.066
    beam(mid-Z*.639,mid+Z*.639,.041,.048,'Braces',i,False)
    beam(mid-i*.488,mid+i*.488,.049,.051,'Braces',Z,False)
    sill=c+n*.105-Z*.709
    if tier:
        beam(sill-i*.594,sill+i*.594,.271,.08,'Trim')
    else:
        panel(sill+n*.109,i,Z,1.17,.072,'Trim')
        face([sill-i*.585+n*.013+Z*.036,sill-i*.585+n*.109+Z*.036,sill+i*.585+n*.109+Z*.036,sill+i*.585+n*.013+Z*.036],'Trim',axis=i)
    if tier==2:
        near=mid+n*.075
        for k in SIGNS:
            a=near+i*(k*.464)
            beam(a-Z*.639,a+Z*.639,.028,.029,'Post',i,False)
        face([sill-i*.463+n*.076+Z*.04,sill-i*.31+n*.139+Z*.04,sill+i*.276+n*.141+Z*.04,sill+i*.397+n*.067+Z*.04],'Ice')

def room():
    for x,y in CORNERS:
        beam((x*1.864,y*1.864,7.794),(x*1.864,y*1.864,11.374),.212,.212,'Beam',Y,False,.016 if tier else 0)
    for side,n in enumerate(SIDES):
        i=Z.cross(n)
        panel(n*1.861+Z*9.55,i,Z,3.75,3.5,'Boards')
        for z in [9.304,11.15]:
            c=n*1.931+Z*z
            if not side and z<10:
                for k in SIGNS:beam(c+i*.584*k,c+i*1.94*k,.149,.142,'Post',Z,False)
            else:beam(c-i*1.933,c+i*1.933,.149,.142 if z<10 else .221,'Post',Z,False)
        for x in ([-1.205,1.205] if not side else [-1.205,0,1.205]):
            joinery(n,x)
        if tier:
            beam(n*1.938-i*1.972+Z*7.883,n*1.938+i*1.972+Z*7.883,.105,.116,'Beam',Z,False)
        if tier==2:
            for k in range(1,16):
                x=3.75*k/16-1.875
                if not side and abs(x)<.61:continue
                beam(n*1.869+i*x+Z*7.898,n*1.869+i*x+Z*9.257,.026,.036,'Braces',i,False)
    # A single centred plank entry, snug against the balcony threshold.
    panel((0,-1.898,9.328),X,Z,1.025,3.01,'Door',[(0,.01),(.378,.01),(.378,.98),(0,.98)])
    for s in SIGNS:
        block((s*.574,-1.958,9.351),(.129,.215,3.12),'Trim',False)
    block((0,-1.965,10.905),(1.268,.226,.153),'Beam')
    for z in (8.284,9.319,10.364):
        block((0,-1.951,z),(.995,.114,.11),'Post',False)
        if tier:
            for s in SIGNS:panel((s*.383,-2.013,z),X,Z,.083,.087,'Stud')
    block((-.421,-2.027,9.292),(.071,.104,.243),'Iron')
    if tier:block((-.37,-2.092,9.306),(.187,.045,.045),'Iron')
    if tier==2:
        for z in (8.284,10.364):
            block((.363,-2.017,z),(.385,.036,.07),'Iron')

def cover():
    # Hip panels share the same corner edges. Eaves are slightly ragged,
    # with copper showing through the lower courses beneath the snow.
    h=2.5
    panel((0,0,11.284),X,-Y,h*2,h*2,'Beam')
    # The last 60 mm of each slope folds onto the next one. The
    # adjoining faces share their vertices all the way from the
    # drip edge to the square collar. Every tier uses this fold.
    intervals=[4,9,12][tier]
    stations=[0,.012]+[j/intervals for j in range(1,intervals)]+[.988,1]
    shoulder=.19
    peak=12.247
    seat=.147
    for s,n in enumerate(SIDES):
        i=Z.cross(n)
        beam(n*2.423-i*2.50+Z*11.336,n*2.423+i*2.50+Z*11.336,.154,.140,'Post',Z,False)
        beam(n*2.49-i*2.514+Z*11.402,n*2.49+i*2.514+Z*11.402,.076,.061,'Iron',Z,False)
        for x in ([-1.82,-.63,.63,1.82] if not tier else [-1.9,-1.265,-.633,0,.633,1.265,1.9]):
            a=n*1.845+i*x+Z*11.132
            b=n*2.481+i*x+Z*11.265
            beam(a,b,.133,.145,'Beam',Z,'tip')
        tips=[n*shoulder+i*(sign*shoulder)+Z*peak for sign in SIGNS]
        head=[n*seat+i*(sign*seat)+Z*12.354 for sign in SIGNS]
        face([*tips,*head[::-1]],'Iron')
        lip=[n*.172+i*(sign*.172)+Z*12.354 for sign in SIGNS]
        rim=[p+Z*.056 for p in lip]
        face([*head,*lip[::-1]],'Iron')
        face([*lip,*rim[::-1]],'Beam',axis=i)
        prev=None
        for j,t in enumerate(stations):
            offset=.065 if t in (0,1) else .05 if t in (.012,.988) else rng.uniform(.018,.099)
            bottom=n*h+i*((t-.5)*5)+Z*11.415
            edge=n*2.425+i*((t-.5)*4.85)+Z*(11.43+offset)
            if prev:
                a,b,x=prev
                outer=j in (1,len(stations)-1)
                metal='Iron' if outer else 'Hip'
                face([a,bottom,edge,b],metal,[(x,0),(t,0),(t,.075),(x,.075)])
                half=int(j>len(stations)//2)
                face([b,edge,tips[half]],metal,[(x,.075),(t,.075),(.464+.072*half,.999)])
                if j==len(stations)//2:
                    face([edge,tips[1],tips[0]],'Hip',[(t,.075),(.536,.999),(.464,.999)])
            prev=(bottom,edge,t)
    # The weather cap starts at the ring of flashing, with a narrow
    # overhang. The bottom flange is one continuous web with the roof.
    panel((0,0,12.41),X,Y,.344,.344,'Beam')

def build(key):
    global tier,verts,cache,faces,maps,slots,mats,rng
    tier=['022','022-medium','022-high'].index(key)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts=[];cache={};faces=[];maps=[];slots=[];mats={}
    rng=random.Random(222)
    for fn in [legs,staircase,balcony,room,cover]:
        before=sum(len(f)-2 for f in faces)
        fn()
        print(fn.__name__,sum(len(f)-2 for f in faces)-before)
    count=sum(len(f)-2 for f in faces)
    cap=[2062,3159,4212][tier]
    print('TRIS',key,count,cap,flush=True)
    assert count<=cap
    lo=V(map(min,zip(*verts)));hi=V(map(max,zip(*verts)))
    print(lo,hi)
    verts=[(x,y,spec['lo'][2] if z<0 else z) for x,y,z in verts]
    lo=V(map(min,zip(*verts)));hi=V(map(max,zip(*verts)))
    assert (lo-V(spec['lo'])).length<.002 and (hi-V(spec['hi'])).length<.002,(lo,hi)
    res=op_create_mesh(dict(name='Lookout 22',vertices=verts,faces=faces,uvs={'Trestle':maps},materials=[mat(m) for m in mats],materialIndices=slots,smooth=False))
    assert not res.get('zeroAreaFaces'),res
    obj=bpy.data.objects[res['name']]
    mesh=obj.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==count
    assert all(im.packed_file for im in bpy.data.images if im.type=='IMAGE' and im.source=='FILE')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)

for key in sys.argv[sys.argv.index('--')+1:]:build(key)
