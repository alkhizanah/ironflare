"""Generate the Mortised trestle mesh after baking colors.py with system Python."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector as V, Matrix as M
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as K
from layout033 import CHART,SIZE,WORK,STAGE

SPEC=json.loads((STAGE.parent/'spec.json').read_text())['033']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
FINISH={'Mountain fir':(.69,0,.003),'Hot dip zinc':(.48,.56,.001),'Crust':(.88,0,.004)}
ROLES=dict.fromkeys(CHART,'Mountain fir')
ROLES.update(dict.fromkeys(('iron','strap','zinc'),'Hot dip zinc'))
ROLES['snow']='Crust'
QUAD=((0,0),(1,0),(1,1),(0,1))


def face(points,role,uv=QUAD,soft=False):
    u,v,w,h=CHART[role]
    chart=[((u+2+a*(w-4))/SIZE,(v+2+b*(h-4))/SIZE) for a,b in uv]
    assert len(points)==len(chart)
    parts.append((list(map(V,points)),ROLES[role],chart,soft))


def stock(ob,role,panels=None,skip='',rotate=None,center=None):
    """Map grain and hardware in the piece's local axes, including bevels."""
    me=ob.data
    lo=list(map(min,zip(*(v.co for v in me.vertices))))
    hi=list(map(max,zip(*(v.co for v in me.vertices))))
    for p in me.polygons:
        n=p.normal
        major=max(range(3),key=lambda j:abs(n[j]))
        direction='e'
        if abs(n[major])>.997:direction=('lr','fb','du')[major][int(n[major]>0)]
        if direction in skip:continue
        a,b=[j for j in range(3) if j!=major]
        points=[me.vertices[k].co.copy() for k in p.vertices]
        uv=[((q[a]-lo[a])/(hi[a]-lo[a]),(q[b]-lo[b])/(hi[b]-lo[b])) for q in points]
        chart=(panels or {}).get(direction,role)
        if chart.startswith('leg') or chart=='across':uv=[(v,u) for u,v in uv]
        if rotate:points=[rotate@(q-V(center))+V(center) for q in points]
        face(points,chart,uv)
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(me)


def block(at,size,role,panels=None,cut=0.,skip='',rotate=None):
    x,y,z=at
    ob=K.box('fitting',size,(x,y,z-size[2]/2))
    if cut:K.chamfer(ob,cut)
    stock(ob,role,panels,skip,rotate,at)


def tube(path,radius,sides,role,caps='',flat=False):
    """Parallel transport keeps the paint around a multiple-plane bend continuous."""
    path=list(map(V,path))
    d=[(b-a).normalized() for a,b in zip(path,path[1:])]
    tangent=[d[0]]+[(a+b).normalized() for a,b in zip(d,d[1:])]+[d[-1]]
    stations=[0.]
    for a,b in zip(path,path[1:]):stations.append(stations[-1]+(b-a).length)
    ax=X if abs(d[0].x)<.91 else Y
    ax=(ax-ax.dot(d[0])*d[0]).normalized()
    rings=[]
    for i,(pos,t) in enumerate(zip(path,tangent)):
        if i:ax=tangent[i-1].rotation_difference(t)@ax
        ay=t.cross(ax)
        r=radius[i] if isinstance(radius,list) else radius
        rings.append([pos+r*(math.cos(math.tau*j/sides)*ax+math.sin(math.tau*j/sides)*ay) for j in range(sides)])
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        for j in range(sides):
            k=(j+1)%sides
            u,v=stations[i]/stations[-1],stations[i+1]/stations[-1]
            t,w=j/sides,(j+1)/sides
            face([a[j],a[k],b[k],b[j]],role,[(u,t),(u,w),(v,w),(v,t)],not flat)
    for i,tag in [(0,'a'),(-1,'b')]:
        if tag not in caps:continue
        coords=[(.5+.5*math.cos(math.tau*j/sides),.5+.5*math.sin(math.tau*j/sides)) for j in range(sides)]
        if i==0:coords.reverse()
        face(rings[i][::-1] if i==0 else rings[i],role,coords)



SLOTS=tuple(-.66+.19*i for i in range(8))
FOOT=-.043084


def frame(s,t):
    x=.84*s
    w=.057
    c=.009
    section=[(-w+c,-w),(w-c,-w),(w,-w+c),(w,w-c),
             (w-c,w),(-w+c,w),(-w,w-c),(-w,-w+c)]
    ob=K.sweep('hewn stile',section,1.446,(0,0,FOOT),axis='z')
    start=len(parts)
    i=(2 if s>0 else 0)+(t>0)
    stock(ob,'leg'+str(i),{'l':'leg'+str((i+2)%4),'r':'leg'+str((i+1)%4),
                         'u':'heart','d':'heart'},skip='u')
    for f,*_ in parts[start:]:
        for p in f:
            p.x+=x
            p.y+=t*(.465-.414*(p.z-FOOT)/1.446)
    y=t*.309
    block((x+s*.061,y,.523),(.015,.086,.101),'iron',{'l':'strap','r':'strap'},
          skip='l' if s>0 else 'r',rotate=M.Rotation(t*.271,3,'X'))
    if tier:
        tube([(x+s*.064,y,.523),(x+s*.081,y,.523)],.014,5,'zinc','b',True)
    if tier==2:
        tube([(x,y+t*.047,.523),(x,y+t*.076,.523)],.012,5,'zinc','b',True)
    # Thin pressure ridges ring each foot. The front right has caught windblown snow.
    bank=s==1 and t==-1
    n=(8 if bank else 6)+2*tier
    center=V((.776 if bank else x,-.391 if bank else t*.462,-.0065))
    rim=[];lip=[]
    for j in range(n):
        a=math.tau*j/n
        u,v=math.cos(a),math.sin(a)
        p=center+V((u*(.24941 if bank else .124),v*(.17981 if bank else .10882),0))
        if abs(v)>.84 and not bank:p.y=t*.462+math.copysign(.10882,v)
        rim.append(p)
        z=(.102 if bank else .021)*(1+.16*math.cos(a*3+s))
        lip.append(center+(p-center)*.58+Z*z)
    for i in range(n):
        j=(i+1)%n
        face([rim[i],rim[j],lip[j],lip[i]],'snow',soft=True)
        face([lip[i],lip[j],center+Z*(.148 if bank else .029)],'snow',[(0,.25),(1,.25),(.44,.91)],True)


def comb():
    profile=[(-.99,1.332),(-.958,1.30)]
    for x in SLOTS:
        profile.extend([(x-.038,1.30),(x-.038,1.399),(x+.038,1.399),(x+.038,1.30)])
    profile.extend([(.958,1.30),(.99,1.332),(.99,1.428),(.958,1.46),(-.958,1.46),(-.99,1.428)])
    stock(K.sweep('housed through tenons',profile,.222),'beam',{'l':'heart','r':'heart','d':'shade','e':'edge'})
    for i,x in enumerate(SLOTS):
        ends={'f':'cut'+str(i%4),'b':'cut'+str((i+1)%4),'u':'across','d':'across'}
        if tier==0:
            block((x,0,1.353),(.077,.616,.094),'peg',ends)
        elif tier==1:
            c=.006;w=.0385;h=.047
            profile=[(-w+c,-h),(w-c,-h),(w,-h+c),(w,h-c),
                     (w-c,h),(-w+c,h),(-w,h-c),(-w,-h+c)]
            stock(K.sweep('eased peg',profile,.616,(x,0,1.353)),'peg',ends)
        else:
            block((x,0,1.353),(.077,.616,.094),'peg',ends,cut=.006)


def ridge(y,w,z,h,length,n):
    prev=None
    for j in range(n+1):
        u=j/n
        v=1 if 0<j<n else .67
        side=w*(.945+.055*math.cos(35*u+y))*v
        hh=h*v*(.88+.12*math.cos(24*u))
        if j==n//2:hh=h
        x=(u-.5)*length
        ring=[(x,y+dy*side,z+dh*hh) for dy,dh in ((-1,-.12),(-.84,.81),(.05,1),(.84,.71),(1,-.12))]
        if prev:
            for i in range(4):
                face([prev[i],ring[i],ring[i+1],prev[i+1]],'snow',[(0,.23),(1,.23),(1,.94),(0,.94)],True)
        if j in (0,n):
            pts=ring if not j else ring[::-1]
            face(pts,'snow',[((p[1]-y)/w*.5+.5,(p[2]-z)/h*.75+.24) for p in pts],True)
        prev=ring


def build():
    comb()
    ridge(0,.116,1.457,.052146,1.92,[7,8,11][tier])
    for s in (-1,1):
        for t in (-1,1):
            frame(s,t)
        block((s*.84,0,.524),(.106,.607,.092),'tie',skip='fb',cut=0)
        block((0,s*.309,.524),(1.612,.081,.098),'rail'+str(s>0),skip='lr',cut=.008 if tier else 0)
        if tier==2:ridge(s*.309,.039,.572,.018,1.53,4)
        else:block((0,s*.309,.5765),(1.53,.065,.014),'snow',skip='d')
    print('triangles',sum(len(f)-2 for f,*_ in parts))


def material(name,atlas):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    rough,metal,dist=FINISH[name]
    nt=mat.node_tree;p=nt.nodes['Principled BSDF']
    im=nt.nodes.new('ShaderNodeTexImage');im.image=atlas;im.location=(-681,220)
    nt.links.new(im.outputs['Color'],p.inputs['Base Color'])
    p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    bump=nt.nodes.new('ShaderNodeBump');bump.location=(-311,-120)
    bump.inputs['Distance'].default_value=dist;bump.inputs['Strength'].default_value=.35
    nt.links.new(im.outputs['Color'],bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return mat


def assemble(stem):
    indices={};verts=[];faces=[]
    for points,*_ in parts:
        f=[]
        for p in points:
            key=tuple(round(v,6) for v in p)
            if key not in indices:
                indices[key]=len(verts)
                verts.append(p)
            f.append(indices[key])
        faces.append(f)
    lo=list(map(min,zip(*verts)));hi=list(map(max,zip(*verts)))
    print('BOUNDS',lo,hi,flush=True)
    assert max(abs(a-b) for a,b in zip(lo+hi,SPEC['lo']+SPEC['hi']))<.002
    me=bpy.data.meshes.new('Mortised trestle')
    me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(SPEC['asset'],me)
    bpy.context.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    ob['lpm_budget']=limit
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print('skirack',stem,stats,flush=True)
    assert stats['tris']<=limit
    assert not me.validate(verbose=True)
    atlas=bpy.data.images.load(str(WORK/'skirack.jpg'));atlas.pack()
    for name in FINISH:me.materials.append(material(name,atlas))
    uv=me.uv_layers.new(name='skirack')
    for p,(_,role,chart,smooth) in zip(me.polygons,parts):
        p.material_index=me.materials.find(role)
        p.use_smooth=smooth
        for li,tc in zip(p.loop_indices,chart):uv.data[li].uv=tc
    STAGE.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(STAGE/(stem+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(STAGE/(stem+'.glb')),export_format='GLB',
                              export_image_format='AUTO',export_animations=False,export_yup=True)


if __name__=='__main__':
    for stem in sys.argv[sys.argv.index('--')+1:]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory='/home/siduck/ssd/tmp'
        parts=[]
        tier=['033','033-medium','033-high'].index(stem)
        limit=int(SPEC['cap']*(1+tier*.5))
        if tier==0:limit=min(limit,578)
        build()
        assemble(stem)
