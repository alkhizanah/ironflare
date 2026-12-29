"""Island masonry modules. Run paint.py IDS first, then blender -b -P build.py -- IDS."""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as K
from plan import SCHEDULE,WORK,OUT,CHART,elevation,openings

spec=json.loads((OUT.parent/'spec.json').read_text())
Z=Vector((0,0,1))
white=(1,1,1)

def start(key):
    global ident,mesh,parts,side,offset,records,cap,detail
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    ident=key
    cap=spec[str(key)]['cap']
    random.seed(ident)
    parts=[]
    records=[]
    detail=key not in (216,219)
    local()

def local(direction=0,depth=0):
    global side,offset,transform
    side,offset=direction,depth
    transform=Matrix.Rotation(direction*math.pi/2,4,'Z')@Matrix.Translation((0,-depth,0))

def color(tone):
    if isinstance(tone,(float,int)): return [tone]*3
    return list(tone)

def poly(points,role='lime',tone=1.,uv=None,smooth=False):
    pts=[Vector(p) for p in points]
    if uv is None:
        n=(pts[1]-pts[0]).cross(pts[-1]-pts[0])
        axis=max(range(3),key=lambda k:abs(n[k]))
        a,b=[k for k in range(3) if k!=axis]
        xy=[(p[a],p[b]) for p in pts]
        if role=='wall':
            w,h=elevation(ident,side)
            uv=[((side%2+.005+.99*(.5+p.x/w))*.5,(side//2+.005+.99*p.z/h)*.5) for p in pts]
        else:
            u0,v0=map(min,zip(*xy))
            u1,v1=map(max,zip(*xy))
            du,dv=max(.0001,u1-u0),max(.0001,v1-v0)
            if role in ('lime','iron','brass'):
                # Preserve scale across side faces while breaking repetitions.
                sx,sy=min(.95,du/2.9),min(.95,dv/2.9)
                a0=random.uniform(0,1-sx);b0=random.uniform(0,1-sy)
            else:sx=sy=1.;a0=b0=0.
            uv=[(a0+sx*(u-u0)/du,b0+sy*(v-v0)/dv) for u,v in xy]
    if role!='wall':
        a,b,w,h=CHART[role]
        uv=[((a+2+u*(w-4))/1024,(b+2+v*(h-4))/1024) for u,v in uv]
    records.append(([transform@p for p in pts],uv,color(tone),role,smooth))

def solid(ob,role='lime',tone=1.,skip=(),front=None,tilt=None):
    # Recover local charts before placement, keeping timber grain along each member.
    me=ob.data
    for p in me.polygons:
        n=p.normal
        face=('l' if n.x<-.99 else 'r' if n.x>.99 else 'd' if n.z<-.99 else 'u' if n.z>.99 else 'f' if n.y<-.99 else 'b' if n.y>.99 else 'e')
        if face in skip: continue
        xyz=[me.vertices[j].co.copy() for j in p.vertices]
        use=front if front and face=='f' else role
        shade=.76 if face=='d' else (1.05 if face=='u' else 1)
        if tilt:
            pivot,theta=tilt
            xyz=[Matrix.Rotation(theta,3,'Z')@(q-pivot)+pivot for q in xyz]
        poly(xyz,use,[v*shade for v in color(tone)])
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(me)

def box(name,x,y,z,w,d,h,role='lime',tone=1.,bevel=0,**opts):
    ob=K.box(name,(w,d,h),(x,y,z))
    if bevel: K.chamfer(ob,bevel)
    solid(ob,role,tone,**opts)

def rod(a,b,r,role='iron',tone=1,sides=5):
    solid(K._bar('pin',Vector(a),Vector(b),r,0,sides=sides),role,tone)

def face(a,b,z,t,y=0,role='wall',tone=1):
    if b-a>1e-5 and t-z>1e-5:
        poly([(a,y,z),(b,y,z),(b,y,t),(a,y,t)],role,tone)

def flashing(x,z,w,depth=.18,t=.092):
    # Weathered bullnose sill with a chamfered outer edge and a dark drip underside.
    contour=[(-depth+.026,z-t),(.26,z-t),(.26,z),(-depth+.025,z-.007),(-depth,z-.029),(-depth,z-t+.021)]
    ob=K.sweep('stone nose',contour,w)
    ob.data.transform(Matrix.Translation((x,0,0))@Matrix.Rotation(math.pi/2,4,'Z'))
    solid(ob,'lime',(.88,.83,.76),skip='b')

def wall_body(width,h,ops):
    # Each row is continuous across the original storey joint.
    cuts={0.,h}
    for _,_,z,_,r in ops:cuts.update((z,z+r))
    spans=sorted(cuts)
    for a,b in zip(spans,spans[1:]):
        cur=-width/2
        for k,x,z,w,r in sorted(ops,key=lambda q:q[1]):
            if z<=(a+b)*.5<=z+r:
                face(cur,x-w/2,a,b)
                cur=x+w/2
        face(cur,width/2,a,b)
    
def edge_ring(ring1,ring2,role='lime',tone=1.,skip=()):
    for n in range(len(ring1)):
        if n in skip:continue
        p=(n+1)%len(ring1)
        poly([ring1[n],ring1[p],ring2[p],ring2[n]],role,tone)

def rectangle(x,y,z,w,h):
    return [(x-w/2,y,z),(x+w/2,y,z),(x+w/2,y,z+h),(x-w/2,y,z+h)]

def reveal(x,z,w,h,kind):
    d=.235 if kind in ('win','closed','port') else .265
    # Splayed plaster arris, shadowed return, timber stop and recessed leaf.
    mouth=rectangle(x,0,z,w,h)
    arris=rectangle(x,.031,z+.01,w-.05,h-.038)
    deep=rectangle(x,d-.046,z+.02,w-.092,h-.063)
    inner=rectangle(x,d-.046,z+.071,w-.207,h-.163)
    back=rectangle(x,d,z+.084,w-.227,h-.193)
    edge_ring(mouth,arris,'lime',.95)
    edge_ring(arris,deep,'lime',.68)
    edge_ring(deep,inner,'rail',.7)
    edge_ring(inner,back,'rail',.42)
    if kind=='closed':
        for s in [-1,1]:
            box('folded leaf',x+s*(w-.211)/4,d-.071,z+.067,(w-.219)/2,.074,h-.155,'rail',1,skip='b',front='leaf')
        poly(back,'iron',.4)
        return
    glass=kind in ('win','port','eye')
    poly(back,'pane' if glass else 'panel',1.04 if glass else .96)
    if glass:
        box('astragal',x,d-.039,z+.075,.039,.054,h-.176,'rail',.65,skip='bud')
        box('meeting rail',x,d-.045,z+h*.58,w-.191,.044,.038,'rail',.64,skip='blr')
    else:
        knob=x+w*.278
        box('escutcheon',knob,d-.007,z+.88,.058,.017,.167,'iron',.94,skip='b')
        rod((knob,d-.015,z+.994),(knob,d-.083,z+.994),.041,'brass',1.14,7)

def shutter(x,z,w,h,s,fold=.055):
    hinge=x+s*(w/2+.045)
    cx=hinge+s*(w*.232)
    # Keep hinge leaves offset from the bevel. Opposing shutters fold independently.
    pivot=Vector((hinge,-.069,z))
    angle=-s*fold
    box('louvered shutter',cx,-.068,z-.028,w*.464,.091,h+.056,'rail',1.04 if s>0 else .94,
        front='leaf',tilt=(pivot,angle))
    for b in (z+.124,z+h-.119):
        box('strap',hinge+s*.084,-.126,b-.021,.196,.023,.042,'iron',1.24,tilt=(pivot,angle),skip='b')
        if detail:
            box('pintle',hinge,-.061,b-.058,.034,.159,.116,'iron',.88,skip='b')
    if detail:
        for sign in [-1,1]:
            box('stile',cx+sign*(w*.232-.022),-.123,z-.028,.044,.022,h+.056,'rail',1.16,skip='b',tilt=(pivot,angle))

def lamp(x,z):
    box('sconce',x,-.019,z+.1,.081,.045,.18,'iron',1.06,skip='b')
    box('gooseneck',x,-.081,z+.213,.035,.164,.033,'iron',1)
    solid(K.prism('lantern',6,.081,.16,(x,-.144,z-.035),radius_top=.101),'lime',(1.07,.72,.31),skip='du')
    solid(K.lathe('shade',[(.121,.117),(.121,.146),(.034,.201),(.033,.223)],6,(x,-.144,z)),'iron',1.27)
    solid(K.prism('base',6,.091,.035,(x,-.144,z-.066)),'iron',.98,skip='u')

def landing(x,z,w):
    flashing(x,z,w+.3,.29,.116)
    for s in (-1,1):
        c=x+s*.473
        ob=K.sweep('cut stone bracket',[(-.249,z-.11),(-.013,z-.365),(.014,z-.365),(.014,z-.11)],.133)
        ob.data.transform(Matrix.Translation((c,0,0))@Matrix.Rotation(math.pi/2,4,'Z'))
        solid(ob,'lime',.87,skip='bu')
        box('rail return',x+s*.572,-.102,z+.903,.038,.239,.044,'iron',1.12,skip='b')
    for j in range(7):
        box('spindle',x+.19*(j-3),-.213,z,.024,.025,.92,'iron',1.31,skip='du')
    for h in [.105,.466,.903]:
        box('Juliet rail',x,-.211,z+h,1.186,.043,.04,'iron',1.36)

def dress(kind,x,z,w,h):
    reveal(x,z,w,h,kind)
    if kind=='landing':
        landing(x,z,w)
    elif kind=='entry':
        flashing(x,z,w+.31,.191,.09)
        lamp(x+(.762 if x<0 else -.762),1.863)
    else:
        flashing(x,z+.008,w+.185)
        if kind=='win':
            for s in [-1,1]:shutter(x,z,w,h,s,random.uniform(.057,.148))

def chimney(top,spin):
    x=1.285 if spin%2 else -1.285
    y=1.37
    box('flashing',x,y,top,.724,.724,.122,'lime',.79,skip='d')
    ob=K.box('flue',(.64,.64,1.055),(x,y,top+.08),0,(.901,.901))
    solid(K.chamfer(ob,.037),'lime',.92,skip='d')
    box('collar',x,y,top+1.018,.655,.655,.083,'lime',.87,skip='d')
    box('soot',x,y,top+1.097,.461,.461,.175,'iron',.32,skip='du')
    for sx in [-1,1]:
        for sy in [-1,1]:
            box('throat',x+.234*sx,y+.234*sy,top+1.098,.116,.116,.174,'lime',.75,skip='du')
    ob=K.box('cowl',(.777,.777,.138),(x,y,top+1.262),0,(.69,.69))
    solid(K.chamfer(ob,.025),'lime',.99)

def roof(top):
    def loop(r,h):
        return [(-r,-r,h),(r,-r,h),(r,r,h),(-r,r,h)]
    levels=[(2.16,.2),(2.211,.219),(2.211,.289),(2.183,.318),(1.931,.318),(1.9,.279),(1.9,0)]
    for j,(a,b) in enumerate(zip(levels,levels[1:])):
        edge_ring(loop(a[0],a[1]+top),loop(b[0],b[1]+top),'lime',[.64,.92,1.05,1.01,.96,.73][j])
    poly(loop(1.9,top),'tiles',.93)
    poly(loop(2.16,0)[::-1],'lime',.65)

def house():
    floors,spin,_=SCHEDULE[ident]
    top=floors*3.3
    for a in range(4):
        local(a,2.16)
        ops=openings(ident,a)
        wall_body(*elevation(ident,a),ops)
        for opening in ops:dress(*opening)
        if a in (1,3):
            box('rain spout',1.67,-.072,top-.093,.155,.184,.114,'lime',.86,skip='b')
            face(1.616,1.724,top-.076,top+.002,-.165,'iron',.4)
    local()
    roof(top)
    if ident in (222,223):dome(top)
    else:chimney(top,spin)
    if ident in (216,219):vines(top)

def material(role,atlas):
    mat=bpy.data.materials.new('Cyclades • '+role)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes;wire=mat.node_tree.links.new
    p=nodes['Principled BSDF'];p.location=(100,200)
    p.inputs['Roughness'].default_value={'pane':.225,'iron':.56,'brass':.34,'wood':.71}.get(role,.88)
    p.inputs['Metallic'].default_value={'iron':.51,'brass':.72}.get(role,0.)
    p.inputs['Specular IOR Level'].default_value=.18 if role!='pane' else .52
    im=nodes.new('ShaderNodeTexImage');im.location=(-780,300);im.image=atlas
    col=nodes.new('ShaderNodeVertexColor');col.location=(-735,0);col.layer_name='Col'
    mix=nodes.new('ShaderNodeMixRGB');mix.location=(-300,350);mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1.
    wire(im.outputs['Color'],mix.inputs[1]);wire(col.outputs['Color'],mix.inputs[2])
    wire(mix.outputs[0],p.inputs['Base Color'])
    if role!='pane':
        bump=nodes.new('ShaderNodeBump');bump.location=(-222,-120)
        bump.inputs['Strength'].default_value=.47
        bump.inputs['Distance'].default_value=.042 if role=='wall' else .013
        wire(im.outputs['Color'],bump.inputs['Height']);wire(bump.outputs[0],p.inputs['Normal'])
    return mat

def finish():
    data=spec[str(ident)]
    lo,hi=map(Vector,(data['lo'],data['hi']))
    verts=[];idx={};faces=[]
    for points,*_ in records:
        f=[]
        for p in points:
            key=tuple(round(e,6) for e in p)
            if key not in idx:idx[key]=len(verts);verts.append(p)
            f.append(idx[key])
        faces.append(f)
    lower=Vector(map(min,zip(*verts)));upper=Vector(map(max,zip(*verts)))
    for v in verts:
        for a in range(3):
            v[a]=lo[a]+(hi[a]-lo[a])*(v[a]-lower[a])/(upper[a]-lower[a])
    name=data['asset'].split('/')[1]
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    ob['lpm_budget']=cap
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print('COAST',ident,stats,flush=True)
    assert stats['tris']<=cap,stats
    maps={}
    for key in ['wall','trim']:
        img=bpy.data.images.load(str(WORK/(key+str(ident)+'.jpg')))
        img.pack()
        maps[key]=img
    layer=mesh.uv_layers.new(name='Masonry and joinery')
    colors=mesh.color_attributes.new(name='Col',type='FLOAT_COLOR',domain='CORNER')
    slots={}
    for p,(points,uv,tint,role,smooth) in zip(mesh.polygons,records):
        key={'leaf':'wood','panel':'wood','rail':'wood','tiles':'lime'}.get(role,role)
        if key not in slots:
            slots[key]=len(slots)
            mesh.materials.append(material(key,maps['wall' if key=='wall' else 'trim']))
        p.material_index=slots[key]
        p.use_smooth=smooth
        for l,tc in zip(p.loop_indices,uv):
            layer.data[l].uv=tc
            colors.data[l].color=(*tint,1)
    assert not mesh.validate(verbose=True)
    OUT.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f'{ident}.blend'),compress=True)

if __name__=='__main__':
    for arg in sys.argv[sys.argv.index('--')+1:]:
        start(int(arg))
        if ident in (206,210):vaulted()
        else:house()
        finish()
