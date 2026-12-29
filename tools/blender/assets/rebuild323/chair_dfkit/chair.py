"""Lift 010. Run enamel.py with Python before building the three Blender tiers.
blender -b -t 1 --factory-startup -P chair.py -- 010 010-medium 010-high
"""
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
from layout010 import CHART,SIZE,WORK,STAGE,GRIP

SPEC=json.loads((STAGE.parent/'spec.json').read_text())['010']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
# Surface response is shared by all three tiers.
FINISH={'Fir enamel':(.44,.29,.003),'Galvanized':(.42,.6,.002),
        'Casting':(.61,.58,.005),'Varnish':(.47,0,.003),
        'Rubber':(.88,.0,.002),'Frost':(.89,.0,.008),'Porcelain':(.57,.06,.002)}
ROLES={**dict.fromkeys(('fir','strap','socket'),'Fir enamel'),
       **dict.fromkeys(('alloy','pin','hinge','bracket'),'Galvanized'),
       **dict.fromkeys(('iron','clamp','braid','strand'),'Casting'),
       **dict.fromkeys(('pad','black','sleeve','foot'),'Rubber'),
       'snow':'Frost','inset':'Porcelain'}
QUAD=((0,0),(1,0),(1,1),(0,1))


def face(points,role,uv=QUAD,soft=False):
    u,v,w,h=CHART[role]
    chart=[((u+2+a*(w-4))/SIZE,(v+2+b*(h-4))/SIZE) for a,b in uv]
    assert len(points)==len(chart)
    parts.append((list(map(V,points)),ROLES.get(role,'Varnish'),chart,soft))


def stock(ob,role,panels=None,skip=''):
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
        # The zinc heads are countersunk into the plank top only. Don't
        # duplicate them across the vertical cut or the underside.
        if role.startswith('board') and direction!='u':
            if direction in 'lr':
                uv=[(.25+.072*u,.088+.82*v) for u,v in uv]
            else:
                uv=[(.064+.872*u,.11+.68*v) for u,v in uv]
        face(points,chart,uv)
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(me)


def block(at,size,role,panels=None,cut=0.,skip=''):
    x,y,z=at
    ob=K.box('fitting',size,(x,y,z-size[2]/2))
    if cut:K.chamfer(ob,cut)
    stock(ob,role,panels,skip)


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
        face(rings[i][::-1] if i==0 else rings[i],{'braid':'strand','alloy':'pin'}.get(role,role),coords)


def arch(path,radius,sides,role,curve,caps=''):
    """A tangent arc at each through-corner with consistent tube diameter."""
    pts=list(map(V,path));out=[pts[0]]
    for a,p,b,(r,count) in zip(pts,pts[1:],pts[2:],curve):
        start=p+(a-p).normalized()*r
        end=p+(b-p).normalized()*r
        for k in range(count+1):
            t=k/count
            out.append((1-t)**2*start+2*t*(1-t)*p+t*t*end)
    tube(out+[pts[-1]],radius,sides,role,caps)


def grip():
    cx,cy,z=GRIP
    # The original lift places the haul rope 466 mm right of centre. Two
    # opposed castings enclose the strand along the actual longitudinal axis.
    upper=[(-.164,.006),(-.044,.006),(0,.046),(.044,.006),(.164,.006),
           (.164,.051),(.112,.103),(-.112,.103),(-.164,.051)]
    lower=[(-.164,-.009),(-.044,-.009),(0,-.046),(.044,-.009),(.164,-.009),
           (.164,-.111),(.083,-.176),(-.083,-.176),(-.164,-.111)]
    for shape in (upper,lower):
        stock(K.sweep('forged jaw',shape,.384,GRIP),'iron')
    tube([(cx,cy-.34,z),(cx,cy+.34,z)],.046,6+2*tier,'braid','ab')
    # Bridge straps lock both halves. The pins are cast into the lower charts
    # at distance and have distinct heads at the higher settings.
    for s in (-1,1):
        block((cx+s*.174,cy,z-.017),(.044,.358,.109),'iron',{'l':'clamp','r':'clamp'},skip='r' if s<0 else 'l')
        if tier:
            for y in (-.106,.106):
                tube([(cx+s*.188,cy+y,z-.017),(cx+s*.218,cy+y,z-.017)],.027,6,'alloy','b',True)
    tube([(cx,cy,3.539),(cx,cy,3.692)],[.084,.101],6+tier,'iron')
    if tier:
        tube([(cx,cy,3.539),(cx,cy,3.58)],.093,7+tier,'alloy')
        # Narrow axial retaining rib joining the casting cheeks. The wire
        # remains visible on each side of the rib in profile.
        for s in (-1,1):
            block((cx+s*.193,cy,3.821),(.029,.054,.219),'alloy',skip='r' if s<0 else 'l')
        if tier==2:
            for s in (-1,1):
                block((cx+s*.099,cy-.193,3.786),(.058,.021,.082),'alloy',skip='b')
    # The lower socket is at the rear of the seat. The upper bend brings
    # the carrier directly to the grip without a kink at either weld.
    path=[(0,.392,1.83),(0,.502,2.062),(0,.498,2.403),(.466,-.01,3.262),(.466,-.01,3.617)]
    arch(path,.07,6+tier,'fir',[(.098,1+tier),(.172,1+tier),(.189,2+tier)])
    block((0,.387,1.782),(.348,.234,.184),'fir',{'f':'socket','b':'socket'})
    tube([(0,.384,1.821),(0,.448,1.962)],.104,6+tier,'alloy','b')
    if tier==2:
        for s in [-1,1]:
            tube([(.119*s,.28,1.786),(.119*s,.248,1.786)],.025,6,'alloy','b',True)


def carrier():
    for s in (-1,1):
        x=.944*s
        # Taper into the underslung seat member after the lower return bend.
        path=[(.158*s,.386,1.78),(.787*s,.386,1.78),(x,.376,1.592),
              (x,.29,.801),(.849*s,-.35,.801)]
        arch(path,.044,5+tier,'fir',[(.064,1),(.068,1),(.184,1+tier)],'b')
        # Front panel is bolted to two rear support straps which meet the
        # seat subframe. Upper bolts pass through the upholstered pad.
        block((.479*s,.355,1.126),(.101,.045,.66),'fir',{'b':'strap'},skip='d')
        block((.479*s,.263,.812),(.101,.202,.064),'fir',skip='bf')
        if tier==2:
            for z in (1.095,1.378):
                tube([(.479*s,.372,z),(.479*s,.396,z)],.024,6,'alloy','b',True)
    # The original seat has exactly four slats and a slim supporting pan.
    block((0,-.072,.795),(1.817,.606,.051),'fir')
    for j in range(4):
        name='board'+str(j)
        d=.151
        if tier==2:
            # Ease the two upper edges while preserving the full bearing surface.
            ob=K.sweep('seat plank',[(-.0755,-.035),(.0755,-.035),(.0755,.025),
                         (.0655,.035),(-.0655,.035),(-.0755,.025)],1.808)
            ob.data.transform(M.Translation((0,-.34+.17*j,.855))@M.Rotation(math.pi/2,4,'Z'))
            stock(ob,name)
        else:
            block((0,-.34+.17*j,.855),(1.808,d,.070),name)
    block((0,.295,1.278),(1.736,.082,.47),'pad',cut=.021 if tier else 0.)
    if tier:block((0,.243,1.284),(.725,.029,.281),'alloy',{'f':'inset'},skip='b')
    else:face([(-.362,.2536,1.141),(.362,.2536,1.141),(.362,.2536,1.422),(-.362,.2536,1.422)],'inset')
    # Thin settling of snow, slightly higher on the sheltered edge.
    last=None
    steps=(5,8,10)[tier]
    for k in range(steps):
        f=k/(steps-1)
        x=-.828+1.662*f
        q=.17 if k==0 or k==steps-1 else .87+.11*math.sin(k*4.7)
        cross=[(x,.256,1.503),(x,.266,1.508+.044*q),(x,.325,1.508+.035*q),(x,.334,1.503)]
        if last:
            for j in range(3):
                face([last[j],cross[j],cross[j+1],last[j+1]],'snow',
                     [((k-1)/(steps-1),j/3),(f,j/3),(f,(j+1)/3),((k-1)/(steps-1),(j+1)/3)],True)
        last=cross


def restraint():
    for s in (-1,1):
        x=s*.942
        # The outside of the pivot is the widest point in the original envelope.
        block((s*.92295,.287,1.185),(.136,.147,.135),'alloy',{'r':'hinge','l':'hinge','f':'hinge'})
        points=[(x,.274,1.18),(x,-.394,1.196),(.937*s,-.529,1.019),(.833*s,-.539,.319)]
        arch(points,.026,4+tier,'alloy',[(.061,1),(.074,1+tier//2)])
        tube([(x,.134,1.184),(x,-.206,1.192)],.042,5+tier,'sleeve','ab' if tier else '')
        tube([(.837*s,-.54,.329),(.69*s,-.538,.044)],.0225,4+tier,'fir')
    tube([(-.863,-.539,.32),(.863,-.539,.32)],.036,5+tier,'fir','ab')
    for x in (-.57,0,.57):
        tube([(x,-.539,.335),(x,-.537,.025)],.0255,4+tier,'fir')
        block((x,-.51294,.03195),(.356,.17,.068),'black',{'u':'foot','f':'foot'})
        if tier:
            block((x,-.54,.32),(.072,.099,.104),'alloy',{'f':'bracket'},skip='du')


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
    # Calibrate only the hanger crown in Y, leaving the grip axis and the
    # chair's fixed mounting coordinates identical across tiers.
    far=max(v.y for v in verts)
    for v in verts:
        if v.y>.487:v.y=.487+(v.y-.487)*(SPEC['hi'][1]-.487)/(far-.487)
    lo=list(map(min,zip(*verts)));hi=list(map(max,zip(*verts)))
    print('BOUNDS',lo,hi,flush=True)
    assert max(abs(a-b) for a,b in zip(lo+hi,SPEC['lo']+SPEC['hi']))<.002
    me=bpy.data.meshes.new('Open triple')
    me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(SPEC['asset'],me)
    bpy.context.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    ob['lpm_budget']=limit
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print('CHAIR',stem,stats,flush=True)
    assert stats['tris']<=limit
    assert not me.validate(verbose=True)
    atlas=bpy.data.images.load(str(WORK/'lift.jpg'));atlas.pack()
    for name in FINISH:me.materials.append(material(name,atlas))
    uv=me.uv_layers.new(name='Chair construction')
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
        tier=['010','010-medium','010-high'].index(stem)
        limit=int(SPEC['cap']*(1+tier*.5))
        grip()
        carrier()
        restraint()
        assemble(stem)
