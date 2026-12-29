"""Generate the Twin bank tower mesh after baking colors.py with system Python."""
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
from layout029 import CHART,SIZE,WORK,STAGE

SPEC=json.loads((STAGE.parent/'spec.json').read_text())['029']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
FINISH={'Winter enamel':(.47,.34,.003),'Galvanized':(.45,.53,.002),'Tread':(.78,0,.002),
        'Mortar':(.84,0,.015),'Corn snow':(.87,.0,.006)}
ROLES=dict.fromkeys(('shaft','green','splice','yellow','plate','bogie','fascia','rim','dish'),'Winter enamel')
ROLES.update(dict.fromkeys(('zinc','grate','rail'),'Galvanized'))
ROLES.update(stone='Mortar',slab='Mortar',snow='Corn snow',rubber='Tread')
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



def support():
    block((0,0,.19),(2.12,1.96,.38),'stone',{'u':'slab'},cut=.056)
    block((0,0,.442),(1.11,1.11,.163),'stone',{'u':'slab'},cut=.022 if tier else 0,skip='d')
    for s in (-1,1):
        drift([(-1.014*s,-.84*s,.37),(-.82*s,-.978*s,.342),(-.36*s,-.964*s,.356),
               (-.24*s,-.79*s,.382),(-.45*s,-.53*s,.38),(-.58*s,-.26*s,.377),
               (-.83*s,-.16*s,.37),(-1.025*s,-.4*s,.365)],.159)
    n=12+4*tier
    tube([(0,0,.54),(0,0,9.17)],[.363,.23],n,'shaft')
    for z,r in ((.58,.52),(3.57,.392),(6.47,.335)):
        tube([(0,0,z-.064),(0,0,z+.064)],r,n,'splice','ab')
        if tier or z<1:
            count=(12 if z<1 else 8) if tier else 8
            for i in range(count):
                a=(i+.5)*math.tau/count
                x,y=(r-.037)*math.cos(a),(r-.037)*math.sin(a)
                tube([(x,y,z+.063),(x,y,z+.108)],.032,[4,5,6][tier],'zinc','b',True)
                if tier==2 and z>1:
                    tube([(x,y,z-.102),(x,y,z-.062)],.031,5,'zinc','a',True)
    for i in range(8):
        a=i*math.pi/4
        rib=K.sweep('web',[(.34,.636),(.465,.636),(.352,.938)],.037)
        stock(rib,'green',rotate=M.Rotation(a,3,'Z'),center=(0,0,0))


def drift(foot,h):
    c=sum(map(V,foot),V((0,0,0)))/len(foot)
    crown=[V(p)*.63+c*.37+Z*(h*(.66+.28*math.sin(i*1.92))) for i,p in enumerate(foot)]
    if (V(foot[1])-V(foot[0])).cross(c-V(foot[0])).z<0:
        crown.reverse();foot.reverse()
    for i,j in enumerate(list(range(1,len(foot)))+[0]):
        face([foot[i],foot[j],crown[j],crown[i]],'snow',soft=True)
        face([crown[i],crown[j],c+Z*h],'snow',[(0,0),(1,0),(.5,1)],True)


def access():
    def y(z):return -.623+.022*(z-.6)
    for s in (-1,1):
        x=s*.215
        tube([(x,y(z),z) for z in (.528,7.264)],.038,4+2*tier,'rail','a')
        for z in (.88,2.02,3.16,4.30,5.44,6.58,7.19):
            tube([(x,y(z),z),(x,-.107,z)],.031,4,'green',flat=True)
    for i in range(18):
        z=.864+.36*i
        tube([(-.221,y(z),z),(.221,y(z),z)],.026,4+tier,'zinc')
    block((0,y(2.124)-.006,2.124),(.361,.032,.34),'yellow',{'f':'plate'},cut=.009 if tier else 0)
    # The notched toe plate seats on the two stiles, with matching rail terminals above.
    block((0,.027,7.24),(1.62,1.04,.135),'green',{'u':'grate','d':'grate'})
    for s in (-1,1):
        block((s*.5175,-.6135,7.24),(.585,.241,.135),'green',{'u':'grate','d':'grate'},skip='b')
        for x,w in [(.777,-.694),(.777,.504),(.228,-.694)]:
            tube([(s*x,w,7.29),(s*x,w,8.03)],.043,4+tier,'rail','b')
        for z in (7.667,8.016):
            tube([(.224*s,-.694,z),(.777*s,-.694,z),(.777*s,.504,z),(0,.504,z)],.035,4+tier,'rail', 'a')
        if tier:
            tube([(.22*s,-.058,6.89),(.714*s,-.064,7.192)],.049,5,'green')
            block((s*.506,-.713,7.32),(.567,.052,.057),'snow',skip='d')


def bank(s):
    # A 28 mm rope tangent on both 45 degree shoulders at the lift's 9.115 datum.
    x=s*1.82
    z=9.115-.178-.028*math.sqrt(2)
    block((x,0,9.342),(.294,1.96,.246),'green',{'l':'bogie','r':'bogie'},cut=.033 if tier else 0)
    tube([(x+s*.137,0,9.344),(x+s*.154,0,9.344)],.095,8,'green','b')
    for yc in (-.72,-.24,.24,.72):
        n=[8,12,16][tier]
        coords=[(math.cos(i*math.tau/n),math.sin(i*math.tau/n)) for i in range(n)]
        rings=[]
        for dx,r in [(-.086,.217),(-.039,.217),(0,.178),(.039,.217),(.086,.217)]:
            rings.append([(x+dx,yc+r*u,z+r*v) for u,v in coords])
        for j,(a,b) in enumerate(zip(rings,rings[1:])):
            for i in range(n):
                k=(i+1)%n
                face([a[i],a[k],b[k],b[i]],'rubber' if j in (1,2) else 'rim',soft=True)
        uv=[(.5+u*.5,.5+v*.5) for u,v in coords]
        face(rings[0][::-1],'dish',uv[::-1])
        face(rings[-1],'dish',uv)
        # Inboard straps leave the cable path clear and the blue dishes exposed.
        block((x-s*.118,yc,9.086),(.048,.107,.448),'green',skip='u')
        tube([(x-s*.154585,yc,z),(x+s*.154585,yc,z)],.060,6+2*tier,'zinc','ab',True)
        if tier==2:
            tube([(x+s*.083,yc,z),(x+s*.113,yc,z)],.082,8,'green','b')
    drift([(x-.134,-.84,9.45),(x+.118,-.78,9.45),(x+.129,.64,9.448),(x-.08,.83,9.449)],.086)


def build():
    support()
    access()
    block((0,0,9.258),(3.51,.385,.344),'green',{'f':'fascia','b':'fascia'},cut=.028)
    for s in (-1,1):
        tube([(s*.16,0,8.245),(s*1.284,0,9.135)],.079,6+2*tier,'green')
        bank(s)
    drift([(-1.62,-.137,9.423),(-.58,-.177,9.419),(.19,-.17,9.421),(1.27,-.155,9.419),
           (1.59,.134,9.42),(.93,.17,9.42),(-.37,.173,9.417),(-1.49,.144,9.42)],.129913)
    print('triangles',sum(len(f)-2 for f,*_ in parts))
    # Crown height is measured at the soft peak of the wind crust.
    peak=max(p.z for f,*_ in parts for p in f)
    for f,*_ in parts:
        for p in f:
            if p.z>9.47:p.z=9.47+(p.z-9.47)*(SPEC['hi'][2]-9.47)/(peak-9.47)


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
    me=bpy.data.meshes.new('Twin bank tower')
    me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(SPEC['asset'],me)
    bpy.context.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    ob['lpm_budget']=limit
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print('pylon',stem,stats,flush=True)
    assert stats['tris']<=limit
    assert not me.validate(verbose=True)
    atlas=bpy.data.images.load(str(WORK/'pylon.jpg'));atlas.pack()
    for name in FINISH:me.materials.append(material(name,atlas))
    uv=me.uv_layers.new(name='pylon')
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
        tier=['029','029-medium','029-high'].index(stem)
        limit=int(SPEC['cap']*(1+tier*.5))
        if tier==0:limit=min(limit,1924)
        build()
        assemble(stem)
