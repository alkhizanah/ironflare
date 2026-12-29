"""Fifteen spruce rounds nested on two transverse skids. Run logs021.sh from repository root."""
import os
import sys
import json
import random
from pathlib import Path
from math import pi,cos,sin,tau,sqrt
import bpy
from mathutils import Vector as V

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from logs021_art import RECT,N,D

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['021']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
UV=((0,0),(1,0),(1,1),(0,1))
def shader(name,image,metal,rough,cutout=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nt=m.node_tree
    bs=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=image
    tex.location=(-580,240)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    if cutout:
        cut=nt.nodes.new('ShaderNodeMath')
        cut.operation='GREATER_THAN'
        cut.location=(-260,-115)
        cut.inputs[1].default_value=.43
        nt.links.new(tex.outputs['Alpha'],cut.inputs[0])
        nt.links.new(cut.outputs[0],bs.inputs['Alpha'])
    return m

def face(points,tile,uv=UV,smooth=False):
    assert len(points)==len(uv)
    if isinstance(tile,int):
        x,y,w,h=(tile%4)*256,(tile//4)*256,256,256
        pad=.6
        role=1
    elif tile in ['snow','flurry']:
        x,y,w,h=(512 if tile=='flurry' else 0),0,512,1024
        pad=3
        role=2
    else:
        x,y,w,h=RECT[tile]
        pad=2
        role=0
    ids=[]
    for pt in points:
        key=tuple(pt)
        if key not in lookup:
            lookup[key]=len(verts)
            verts.append(key)
        ids.append(lookup[key])
    assert len(ids)==len(set(ids))
    faces.append(ids)
    attrs.append((role,smooth))
    uvs.extend([((x+pad+(w-pad*2)*u)/N,1-(y+pad+(h-pad*2)*(1-v))/N) for u,v in uv])

def count():
    return sum(len(f)-2 for f in faces)


WIDTHS=[[.310,.322,.325,.327,.331,.332],
        [.324,.322,.318,.323,.333],
        [.340,.316,.308,.332]]
# Surveyed from the front saw-line. Offset either end independently.
FRONT=[-.766,-.657,-.779,-.686,-.726,-.644,
       -.692,-.771,-.683,-.747,-.721,-.745,-.641,-.775,-.686]
BACK=[.673,.768,.654,.743,.645,.764,.742,.658,.769,.683,.759,.684,.753,.649,.741]
KEYS=['021','021-medium','021-high']
EXPOSED=[0,5,6,10,11,14]

def layout():
    # Tangent circles place each round in the hollow of the pair below.
    # The collars compress the bark by 1.5 mm at contact.
    stack=[]
    x=-sum(WIDTHS[0])*.5
    for widths in WIDTHS:
        row=[]
        for j,width in enumerate(widths):
            r=width*.5
            if not stack:
                p=(x+r,.169+r,r)
                x+=width
            else:
                (x1,z1,r1),(x2,z2,r2)=stack[-1][j:j+2]
                dx=x2-x1
                dz=z2-z1
                d=sqrt(dx*dx+dz*dz)
                a,b=r1+r-.0015,r2+r-.0015
                along=(d*d+a*a-b*b)/(2*d)
                high=sqrt(a*a-along*along)
                p=(x1+(along*dx-high*dz)/d,z1+(along*dz+high*dx)/d,r)
            row.append(p)
        stack.append(row)
    return [v for row in stack for v in row]

def trunk(i,x,z,r):
    n=[12,18,24][tier]
    rng=random.Random(500+i)
    U=rng.uniform
    tilt=U(-.105,.102)
    shear=U(-.106,.11)
    skew=U(-.022,.021)
    shift=U(-.002,.002)
    at=[0,.5,1] if i in EXPOSED else [0,1]
    # The UV seam sits underneath the trunk or on its hidden flank.
    seam=(.75 if i not in [0,6,11] else .96)
    offset=round(seam*n)
    for step,u in enumerate(at):
        y=FRONT[i]*(1-u)+BACK[i]*u
        bow=sin(pi*u)*.0045*sin(5.91*i+.763)
        a0=x+shift*(2*u-1)+bow
        rx=r*(1+skew*(1-2*u)+.014*sin(u*pi))
        rz=r*(1+(.006 if i<6 else .016)*cos(7*i+.5+u*pi*1.03))
        def p(dx,dz,epsilon=0):
            return V((a0+dx,y+dx*shear+dz*tilt+epsilon,z+dz))
        ring=[]
        for j in range(n):
            t=tau*(j+offset)/n
            scale=(1.014 if n==18 else 1.008)+.010*sin(3*t+i)+.009*sin(5*t+1.1*i)+.008*sin(6*t+u*2.71+i)
            ring.append(p(rx*cos(t)*scale,rz*sin(t)*scale))
        if step:
            for j in range(n):
                k=(j+1)%n
                a,b=j/n,(j+1)/n
                uv=[(prev,a),(u,a),(u,b),(prev,b)]
                if i%3==1:uv=[(1-s,t) for s,t in uv]
                if i%4>1:uv=[(s,1-t) for s,t in uv]
                # Offset bark on each individual, keeping the whole outer flank continuous.
                uv=[(.007*(i%5)+s*(.94+.013*(i%3)),.018*(i%6)+.88*t) for s,t in uv]
                kind=0 if i<6 else 1 if i<11 else 2
                face([last[j],ring[j],ring[k],last[k]],'pine'+str(kind),uv,True)
        last=ring
        prev=u
        if u in (0,1):
            # Serrated cut rim and small Cambium splits are alpha tested.
            # Saw planes seat 0.45 mm inside each bark sleeve.
            quad=[p(dx*rx*1.077,dz*rz*1.077,.00045*(1-2*u)) for dx,dz in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            face(quad[::-1] if u else quad,i,UV[::-1] if u else UV)

def skid(s):
    n=[8,12,16][tier]
    y=[-.498,.502][s]
    for j in range(2):
        x=2*j-1
        ring=[]
        for k in range(n):
            a=k*tau/n
            r=.082*(1+.017*sin(3*a+.7*s)*cos(a))
            ring.append(V((x,y+r*cos(a)+.011*x,.0941+r*sin(a))))
        uv=[(.5+.484*cos(k*tau/n+s),.5+.484*sin(k*tau/n+s)) for k in range(n)]
        face(ring if j else ring[::-1],15,uv if j else uv[::-1])
        if j:
            for k in range(n):
                m=(k+1)%n
                uv=[(0,k/n),(0,(k+1)/n),(1,(k+1)/n),(1,k/n)]
                if s:uv=[(1-u,v) for u,v in uv]
                face([last[k],last[m],ring[m],ring[k]],'skid',uv,True)
        last=ring

def valley(logs,i):
    left,right=logs[i:i+2]
    x0=(left[0]+left[2]+right[0]-right[2])*.5
    start=max(FRONT[i],FRONT[i+1])+.068+.072*sin(i*3.52)**2
    end=min(BACK[i],BACK[i+1])-.106-.056*cos(i*3.97)**2
    h=max(left[1]+left[2],right[1]+right[2])
    steps=[5,8,8][tier]
    cols=[4,4,6][tier]
    # Sculpt an arched lens down into each saddle. Its outer vertices
    # disappear into both logs, while the centre keeps a soft raised crest.
    for j in range(steps+1):
        t=j/steps
        section=[]
        for k in range(cols+1):
            s=k/cols*2-1
            a=abs(s)
            b=sin(t*pi)**.44
            q=sin(46*t+9*i+4*s)
            u0=.112+.016*sin(15*t+i*7+s*3)+.006*q
            x=x0+s*(.037+u0*b)+b*.014*sin(18*t+3*i)
            y=start+(end-start)*t+(.0021+.014*b)*cos(9*t+s*9+i*3)
            crest=h+.016+.014*sin(i*3+9*t)+.009*cos(s*4+17*t+i)
            def surface(item):
                return item[1]+sqrt(max(0,item[2]**2-(item[0]-x)**2))
            z=crest-(1-b)*.069-a**2*.042+.005*q
            if a==1:
                z=max(surface(left),surface(right))-.024
            if not b or j==steps:
                z=min(left[1],right[1])+.049+.023*a
            section.append(V((x,y,z)))
        if j:
            for k in range(cols):
                uv=[(k/cols,(j-1)/steps),((k+1)/cols,(j-1)/steps),((k+1)/cols,t),(k/cols,t)]
                if i%2:uv=[(1-u,v) for u,v in uv]
                if i==12:uv=[(u,1-v) for u,v in uv]
                face([last[k],last[k+1],section[k+1],section[k]],'snow',uv,True)
        last=section

def pocket(logs,i,start,end,scale,shoulder=False):
    # Isolated pockets against the upper log, leaving the exposed outer
    # bark shoulders clear. Wind scallops the two lateral limits.
    outward=-1 if i in [0,6,11] else 1
    x,z,r=logs[i]
    steps=2 if shoulder else 3 if not tier else 4
    cols=2 if shoulder or not tier else 3
    for j in range(steps+1):
        t=j/steps
        b=sin(t*pi)**.61
        section=[]
        for k in range(cols+1):
            s=k/cols*2-1
            run=.021+.014*sin(22*t+i*3.34)+s*(.039+b*scale*.058)
            if shoulder:run=run*.78+.013
            y=start+t*(end-start)+.028*sin(s*7+t*5+i*8)
            height=z+sqrt(max(0,r*r-run*run))
            dz=.032*scale*b*(1-s*s)-.008+.0085*sin(18*t+s*4+i)
            if shoulder:
                # The only raised vertex is surrounded by embedded edges.
                dz=.011 if j==1 and k==1 else -.011
            section.append(V((x+run*outward,y,height+dz)))
        if j:
            for k in range(cols):
                uv=[(k/cols,(j-1)/steps),((k+1)/cols,(j-1)/steps),((k+1)/cols,t),(k/cols,t)]
                pts=[last[k],last[k+1],section[k+1],section[k]]
                if outward>0:uv=[(v0,1-v1) for v0,v1 in uv]
                if i in [6,5]:uv=[(1-v0,v1*.78+.10) for v0,v1 in uv]
                face(pts if outward>0 else pts[::-1],'snow' if shoulder else 'flurry',uv if outward>0 else uv[::-1],True)
        last=section

def save(key):
    global verts,faces,uvs,attrs,lookup,tier
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    tier=KEYS.index(key)
    verts,faces,uvs,attrs,lookup=[],[],[],[],{}
    logs=layout()
    for i,p in enumerate(logs):trunk(i,*p)
    for i in range(2):skid(i)
    print(key,'timber',count())
    for i in range(11,14):valley(logs,i)
    for patch in [(0,-.56,.11,1.13),(5,-.28,.40,1.00),(6,-.19,.56,1.14),(10,-.58,.06,.94)]:
        pocket(logs,*patch)
    if tier==2:
        pocket(logs,11,-.41,.05,1.11,True)
        pocket(logs,14,-.05,.59,1.03,True)
    limit=int(SPEC['cap']*(1+.5*tier))
    print(key,count(),'/',limit,flush=True)
    assert count()<=limit
    lo,hi=map(V,[SPEC['lo'],SPEC['hi']])
    a,b=V(map(min,zip(*verts))),V(map(max,zip(*verts)))
    print('scanned bounds',tuple(a),tuple(b))
    assert abs(a.z-.0121)<.0001 and a.x==-1 and b.x==1
    points=[tuple(lo[j]+(v[j]-a[j])*(hi[j]-lo[j])/(b[j]-a[j]) for j in range(3)) for v in verts]
    me=bpy.data.meshes.new('Roundwood')
    me.from_pydata(points,[],faces)
    assert not me.validate(verbose=True)
    timber=bpy.data.images.load(str(D/'Pine021.jpg'))
    cut=bpy.data.images.load(str(D/'Saw021.png'))
    snow=bpy.data.images.load(str(D/'Flurries021.png'))
    snow.pack()
    timber.pack()
    cut.pack()
    me.materials.append(shader('Scaly pine',timber,0,.84))
    me.materials.append(shader('End grain',cut,0,.83,True))
    me.materials.append(shader('Powder snow',snow,0,.89,True))
    layer=me.uv_layers.new(name='Scots pine')
    layer.data.foreach_set('uv',[v for pair in uvs for v in pair])
    for poly,(role,smooth) in zip(me.polygons,attrs):
        poly.material_index=role
        poly.use_smooth=smooth
    me.update()
    ob=bpy.data.objects.new('Roundwood',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,
                              export_image_format='AUTO',export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    save(key)
