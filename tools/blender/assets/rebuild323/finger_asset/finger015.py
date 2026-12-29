"""Alpine trail marker. Local coordinates along each blank blade are (run, width, rise)."""
import bpy
from pathlib import Path
from math import pi,tau,cos,sin,radians
from mathutils import Vector as V
import random,sys,json

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from finger015_art import D,N,RECT
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['015']
Z=V((0,0,1))
UV=[(0,0),(1,0),(1,1),(0,1)]
RULES=[(2.16,162),(1.88,-18),(1.60,-140),(1.38,42)]
KEYS=['015','015-medium','015-high']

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
    role=1 if key.startswith('face') or key=='end' else 2 if key in ('plate','bend','iron','bolt') else 3 if key=='blue' else 4 if key=='snow' else 0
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

def square(r,c):
    return [(-r,-r+c),(-r+c,-r),(r-c,-r),(r,-r+c),(r,r-c),(r-c,r),(-r+c,r),(-r,r-c)]

def post(key,levels,close=False):
    for t,(z,r,c) in enumerate(levels):
        ring=[V((x,y,z)) for x,y in square(r,c)]
        if t:
            for j in range(8):
                k=(j+1)%8
                if key=='shaft':
                    tile='shaft'+str(j//2)
                    uv=[(0,0),(0,1 if j%2 else .14),(1,1 if j%2 else .14),(1,0)]
                else:
                    tile=key if j%2 else ('timber' if key=='cap' else key)
                    width=1 if j%2 else .102
                    uv=[(0,0),(width,0),(width,1),(0,1)]
                face([last[j],last[k],ring[k],ring[j]],tile,uv)
        last=ring
        if close and t in (0,len(levels)-1):
            uv=[(.5+.475*p.x/r,.5+.475*p.y/r) for p in ring]
            face(ring,key,uv,reverse=(t==0))

def drift(ground):
    # Low banks and wind-cut folds along the outside, rounder where the snow
    # sits against the timber. Project continuous UVs from above.
    n=([12,16,22] if ground else [8,8,12])[tier]
    depth=([3,3,4] if ground else [1,2,2])[tier]
    rng=random.Random(195 if ground else 731)
    U=rng.uniform
    def uv(pts):
        s=.76 if ground else 1.65
        return [(.5+p.x*s,.5+p.y*s) if ground else (.244+p.x*s,.254+p.y*s) for p in pts]
    top=V((.012,-.009,.265 if ground else 2.4634))
    for t in range(depth):
        row=[]
        for j in range(n):
            a=tau*(j+.24*t)/n
            x,y=cos(a),sin(a)
            if ground:
                radius=[1,.783,.44] if depth==3 else [1,.838,.599,.422]
                r=radius[t]*(.985+.042*sin(4*a+.32)+.048*cos(7*a+2.7)+U(-.039,.037))
                z=([0,.117,.213] if depth==3 else [0,.092,.165,.226])[t]
                p=V((.525*r*x,.46*r*y,z+(U(-.041,.042) if t else 0)))
                p.y=max(-.479,min(.482,p.y))
            else:
                r=((.101+.0045*sin(a*3.41)) if not t else (.074+.006*sin(a*4.38)))/max(abs(x),abs(y))**.67
                p=V((x*r,y*r,(2.393 if not t else 2.437)+U(-.004,.003)))
            row.append(p)
        if t:
            for j in range(n):
                k=(j+1)%n
                pts=[last[j],last[k],row[k],row[j]]
                face(pts,'snow',uv(pts),True)
        last=row
    for j in range(n):
        pts=[row[j],row[(j+1)%n],top]
        face(pts,'snow',uv(pts),True)

def attachment(direction,normal,z,side):
    # Two bent wrought straps hug the square post before pinching the blade.
    # Solve the edge of the rotated post in the blade's local frame.
    def run(u):
        limits=[(.085-(u*d)*(1 if v>0 else -1))/abs(v)
                for d,v in zip(direction.xy,(side*normal).xy) if abs(v)>.001]
        return min(limits)
    path=[(-.021,run(-.021)-.011),(.052,run(.052)),(.13,.030),(.211,.030)]
    def point(u,v,h):
        return direction*u+normal*(v*side)+Z*(h+z)
    rows=[]
    for i,(u,v) in enumerate(path):
        # 11 mm stock, embedded about half its thickness in the post.
        rows.append([point(u,v+dy,dz) for dy,dz in ((-.006,-.029),(.006,-.029),(.006,.029),(-.006,.029))])
    for i in range(3):
        for j in range(4):
            if j==3 and (i!=1 or not tier):
                continue
            k=(j+1)%4
            key=['iron','bend','plate'][i] if j==1 else 'bend'
            face([rows[i][j],rows[i][k],rows[i+1][k],rows[i+1][j]],key,
                 [(0,0),(0,1),(1,1),(1,0)],reverse=side<0)
    # End grain of the strap. The opposite end is seated in the timber.
    face(rows[-1],'bend',reverse=side<0)
    if tier:
        n=5 if tier==1 else 6
        unit=[(cos(tau*j/n+.202),sin(tau*j/n+.202)) for j in range(n)]
        for i,(r,v) in enumerate([(.015,.035),(.013,.045)]):
            row=[point(.1872+r*x,v,r*y) for x,y in unit]
            if i:
                for j in range(n):
                    k=(j+1)%n
                    face([last[j],last[k],row[k],row[j]],'bend',reverse=side>0)
            last=row
        face(row,'bolt',[(.5+.487*x,.5+.487*y) for x,y in unit],reverse=side>0)

def edge_snow(p,i,start,end,h):
    # Thin snow with a broken natural leading edge, set into the upper arris.
    vals=[[0,.34,.7,1],[0,.23,.53,.78,1],[0,.18,.36,.49,.69,.88,1]][tier]
    for j,t in enumerate(vals):
        u=start+(end-start)*t
        r=.028+.0047*sin(j*2.41+i*1.93)
        height=(.009 if t in (0,1) else .026)+.007*sin(j*2.7+i*3.71)
        row=[(-r,-.002),(r,-.002)]
        if tier:
            row+=[(r*.61,height),(-r*.63,height-.002)]
        else:
            row+=[(.004,height+.004)]
        pts=[p(u,y,h+z) for y,z in row]
        if j:
            for k in range(1,len(row)): # underside embedded in timber
                m=(k+1)%len(row)
                face([last[k],last[m],pts[m],pts[k]],'snow',
                     [(prev,.04),(prev,.31),(t,.31),(t,.04)],True)
        prev=t
        last=pts
        if t in (0,1):
            face(pts,'snow',[(.5+10*y,.32+19*z) for y,z in row],True,reverse=not t)

def blade(i,z,degrees):
    angle=radians(degrees)
    d=V((cos(angle),sin(angle),0))
    n=V((-d.y,d.x,0))
    u0=.072
    half=.025
    axis=0 if i<2 else 1
    extent=[.73721,.73721,.49949,.50513][i]
    u1=(extent-abs(n[axis])*half)/abs(d[axis])
    h=[.096,.097,.095,.093][i]
    cut=.079
    def p(u,v,w):
        return d*u+n*v+Z*(z+w)
    section=[(u0,-h),(u1,-h),(u1,h-cut),(u1-cut,h),(u0,h)]
    sides=[[p(u,v,w) for u,w in section] for v in (-half,half)]
    faceUV=[((u-u0)/(u1-u0),(w+h)/(h*2)) for u,w in section]
    for j,points in enumerate(sides):
        face(points,'face'+str(i),faceUV,reverse=(j==1))
    for j,key in enumerate(['edge','end','top','edge','timber']):
        k=(j+1)%len(section)
        pts=[sides[0][j],sides[1][j],sides[1][k],sides[0][k]]
        face(pts,key,UV if key=='end' else [(0,0),(0,1),(1,1),(1,0)])
    edge_snow(p,i,.10+.009*i,u1-cut+.003,h)
    for side in (-1,1):
        attachment(d,n,z,side)
    print('blade',i,z,degrees,round(u1-u0,4),count())

def save(key):
    global tier,verts,faces,attrs,lookup,uvs
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    tier=KEYS.index(key)
    verts,faces,attrs,lookup,uvs=[],[],[],{},[]
    post('shaft',[(.13,.08,.009),(2.353,.08,.009)])
    blue=[(.952,.094,.009),(1.068,.094,.009)]
    crown=[(2.345,.113,.01),(2.397,.113,.01)]
    if tier==2:
        blue=[(.952,.086,.008),(.959,.094,.009),(1.061,.094,.009),(1.068,.086,.008)]
        crown=[(2.339,.092,.01),(2.351,.113,.01),(2.391,.113,.01),(2.397,.107,.01)]
    post('blue',blue,True)
    post('cap',crown,True)
    drift(False)
    drift(True)
    print(key,'shaft',count())
    for i,(h,a) in enumerate(RULES):
        blade(i,h,a)
    cap=[428,642,856][tier]
    print(key,count(),'/',cap,flush=True)
    assert count()<=cap
    for which,fun in [('lo',min),('hi',max)]:
        assert all(abs(fun(coords)-lim)<1e-5 for coords,lim in zip(zip(*verts),SPEC[which]))
    me=bpy.data.meshes.new('Four trails')
    me.from_pydata(verts,[],faces)
    assert not me.validate(verbose=True)
    im=bpy.data.images.load(str(D/'Larch015.jpg'))
    im.pack()
    for name,m,r in [('Larch',0,.82),('Limewash',0,.79),('Black iron',.42,.59),('Blue enamel',.14,.48),('Powder',0,.92)]:
        me.materials.append(shader(name,m,r,im))
    layer=me.uv_layers.new(name='Timber and snow')
    layer.data.foreach_set('uv',[v for pair in uvs for v in pair])
    for poly,(role,smooth) in zip(me.polygons,attrs):
        poly.material_index=role
        poly.use_smooth=smooth
    me.update()
    ob=bpy.data.objects.new('Fingerpost',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,
                              export_image_format='AUTO',export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    save(key)
