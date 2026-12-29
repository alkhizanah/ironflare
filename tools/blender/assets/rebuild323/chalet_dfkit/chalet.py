"""Alpine 011. Run surface.py once in system Python then
blender -b -t 1 --factory-startup -P chalet.py -- 011 011-medium 011-high
"""
import json,math,sys
from pathlib import Path
import bpy
from mathutils import Matrix as M, Vector as V
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as K
from layout011 import WORK,STAGE,W,D,TOP,POSTS,TILES,apertures
SPEC=json.loads((STAGE.parent/'spec.json').read_text())['011']
FINISH={'Alpine masonry':(.86,0,.038),'Chestnut':(.68,0,.011),'Lead':(.51,.52,.003),
        'Casements':(.24,.19,.001),'Winter snow':(.93,0,.021),'Fir paint':(.59,0,.006)}
ROLES={'leaf':'Fir paint','pin':'Lead','metal':'Lead','pane':'Casements','other':'Casements','snow':'Winter snow'}
QUAD=((0,0),(1,0),(1,1),(0,1))
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))


def frame(side=0,at=(0,0,0)):
    global datum
    datum=M.Translation(at)@M.Rotation(side*math.pi/2,4,'Z')


def face(points,role,uv=QUAD,soft=False):
    if role=='wall':
        chart=uv;mat='Alpine masonry'
    else:
        u,v,w,h=TILES[role]
        chart=[((u+2+a*(w-4))/1536,(v+2+b*(h-4))/1536) for a,b in uv]
        mat=ROLES.get(role,'Chestnut')
    assert len(points)==len(chart)
    parts.append(([datum@V(p) for p in points],mat,chart,soft))


def stock(ob,role,panels=None,skip='',rot=None):
    """UVs follow the grain on long pieces. Saw cuts use the end-ring chart."""
    me=ob.data
    lo=list(map(min,zip(*(v.co for v in me.vertices))))
    hi=list(map(max,zip(*(v.co for v in me.vertices))))
    span=[b-a for a,b in zip(lo,hi)]
    axis=max(range(3),key=span.__getitem__)
    for p in me.polygons:
        n=p.normal
        major=max(range(3),key=lambda j:abs(n[j]))
        d='e'
        if abs(n[major])>.997:d=('lr','fb','du')[major][int(n[major]>0)]
        if d in skip:continue
        a,b=[j for j in range(3) if j!=major]
        points=[me.vertices[k].co.copy() for k in p.vertices]
        key=(panels or {}).get(d,role)
        if key in ['grain','oiled']:
            if axis==major and d!='e':key='end'
            elif span[b]>span[a]:a,b=b,a
        uv=[((q[a]-lo[a])/span[a],(q[b]-lo[b])/span[b]) for q in points]
        if key in ['grain','oiled']:
            w=min(1.,span[a]/3.2)
            start=(1-w)*((lo[0]*2.71+lo[1]*1.41+lo[2]*.9)%1)
            uv=[(start+u*w,v) for u,v in uv]
        if rot is not None:points=[rot@v for v in points]
        face(points,key,uv)
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(me)


def block(at,size,role='grain',panels=None,skip='',cut=0.,tilt=0.):
    x,y,z=at
    ob=K.box('joinery',size,(x,y,z-size[2]/2))
    if cut:K.chamfer(ob,cut)
    rot=M.Translation(at)@M.Rotation(tilt,4,'Y')@M.Translation(-V(at)) if tilt else None
    stock(ob,role,panels,skip,rot)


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


def wall(side):
    # A strip mesh around the actual rough openings keeps the return
    # thickness visible from both oblique views.
    width=W if not side%2 else D
    frame(side,[(0,-D,0),(W,0,0),(0,D,0),(-W,0,0)][side])
    def section(a,b,z,t):
        if b-a<.001 or t-z<.001:return
        flat=[(a,z),(b,z),(b,t),(a,t)]
        face([(x,0,h) for x,h in flat],'wall',
             [((side%2+.004+.992*(.5+x/(2*width)))*.5,(side//2+.004+.992*h/TOP)*.5) for x,h in flat])
    holes=apertures(side)
    z0=0
    for z1 in sorted(set([h for _,_,z,_,k in holes for h in (z,z+k)]+[TOP])):
        x0=-width
        for _,x,z,w,h in sorted(holes,key=lambda a:a[1]):
            if z<=(z0+z1)*.5<=z+h:
                section(x0,x-w*.5,z0,z1)
                x0=x+w*.5
        section(x0,width,z0,z1)
        z0=z1
    if not side%2:
        pts=[(-W,TOP),(W,TOP),(W,6.99),(0,9.02),(-W,6.99)]
        face([(x,0,h) for x,h in pts],'boards',[((h-TOP)/2.39,.5+x/10.8) for x,h in pts])
        block((0,-.063,7.756),(.226,.157,2.3),skip='bdu')
    else:
        face([(-width,0,TOP),(width,0,TOP),(width,0,6.94),(-width,0,6.94)],'oiled')
    for k,(kind,x,z,w,h) in enumerate(holes):
        window(kind,x,z,w,h,(k+side)%2)
    for h in (3.377,6.681):
        block((0,-.056,h),(width*2+.17,.163,.222),'oiled' if h<4 else 'grain',skip='b')
    if side%2:
        for s in [-1,1]:
            block((s*(D-.065),-.027,5.038),(.243,.205,3.133),'grain',skip='du')


def window(kind,x,z,w,h,variant):
    isdoor=kind=='door'
    a,b=x-w/2,x+w/2
    depth=.192 if isdoor else .132
    pts=[(a,0,z),(b,0,z),(b,0,z+h),(a,0,z+h)]
    for d0,d1,offset,role in ([(0,depth,0,'oiled')] if tier<2 else
                  [(0,.078,0,'oiled'),(.078,depth,.032,'grain')]):
        front=[(u,d0,v) for u,_,v in pts]
        back=[(u+(offset if u<x else -offset),d1,v+(offset if v==z else -offset)) for u,_,v in pts]
        for i in range(4):
            j=(i+1)%4
            face([front[i],front[j],back[j],back[i]],role)
    face(back,'door' if isdoor else ['pane','other'][variant])
    block((x,-.072,z+h+.051),(w+.31,.213,.131),skip='b')
    if isdoor:
        for s in (-1,1):block((x+s*(w/2+.052),-.065,z+h*.5),(.141,.18,h+.015),skip='bud')
        for height in (.566,2.195):
            block((0,.121,height),(1.5,.06,.09),'metal',{'f':'pin'},skip='b')
        block((.558,.114,1.393),(.097,.045,.3),'metal',{'f':'pin'},skip='b')
        block((.558,.046,1.395),(.061,.109,.085),'metal',cut=.016 if tier else 0.)
        block((0,-.08,.036),(1.946,.59,.087),'ashlar',skip='bd')
        return
    block((x,-.081,z-.044),(w+.19,.247,.107),skip='b')
    for s in (-1,1):
        cx=x+s*(w*.5+.39)
        block((cx,-.076,z+h*.5),(.621,.15,h+.052),'oiled',{'f':'leaf'},skip='b')
        if tier:
            block((x+s*(w*.5+.039),-.047,z+h*.5),(.092,.119,h),skip='bdu')
    if tier:
        block((x,.077,z+h*.5),(.056,.075,h),skip='bdu')
        block((x,.082,z+h*.5),(w,.055,.054),skip='blr')
        block((x,-.084,z+.029),(w+.043,.204,.047),'snow',skip='bd',tilt=.003*(variant*2-1))


def carving(cx,cy,scale=1.):
    """Mirror two pierced cheeks around a single cut. The central seam is
    shared, with no faces over the carved aperture or at the tenons."""
    profile=[(.175,0),(.098,.226),(.192,.5),(.098,.774),(.175,1)]
    if tier==1:profile=[(.176,0),(.172,.111),(.094,.235),(.184,.419),(.197,.5),
                     (.184,.581),(.094,.765),(.172,.889),(.176,1)]
    if tier==2:
        profile=[(.167,0),(.168,.11),(.109,.173),(.086,.241),(.102,.294),
                 (.18,.411),(.201,.5),(.18,.589),(.102,.706),(.086,.759),(.109,.827),(.168,.89),(.167,1)]
    cut=[(0,.645),(.042,.543),(.115,.5),(.042,.457),(0,.355)]
    if tier==2:cut=[(0,.644),(.047,.589),(.017,.517),(.086,.548),(.135,.5),(.086,.452),(.017,.483),(.047,.411),(0,.356)]
    # Top and bottom center are explicitly split at the edge of the hole.
    for s in [-1,1]:
        line=[(0,0)]+profile+[(0,1)]+cut
        if s<0:line.reverse()
        line=[(u*s,v) for u,v in line]
        front=[(cx+u*scale,cy-.041,3.66+v*1.073) for u,v in line]
        back=[(x,y+.082,z) for x,y,z in front]
        uv=[(.5+u/.41,v) for u,v in line]
        tris=K._earclip2d(line)
        assert len(tris)==len(line)-2
        for t in tris:
            for ring,ids in [(front,t),(back,t[::-1])]:
                face([ring[j] for j in ids],'pierced',[uv[j] for j in ids])
        for i,(u,v) in enumerate(line):
            j=(i+1)%len(line)
            if (not u and not line[j][0]) or (v==line[j][1] and v in (0,1)):continue
            face([front[i],back[i],back[j],front[j]],'oiled',[(0,0),(0,1),(.09,1),(.09,0)])


def balcony():
    frame()
    block((0,-4.809,3.461),(10.567,1.275,.136),'oiled',{'u':'boards','d':'boards'})
    block((0,-5.092,3.312),(10.452,.323,.23),'oiled')
    block((0,-5.206,3.601),(10.47,.188,.149))
    block((0,-5.206,4.79),(10.592,.239,.148))
    block((0,-5.205,4.904),(10.624,.255,.094),'snow',cut=.034 if tier else 0.)
    for j,x in enumerate(POSTS):
        block((x,-5.206,4.092),(.251,.293,1.438),'grain',{'f':'post','b':'post'},skip='du')
        block((x,-4.796,3.24),(.264,1.215,.312),'grain',skip='bu')
        if tier:
            block((x,-5.351,4.061),(.154,.036,1.244),'grain',{'f':'post'},skip='b')
        frame(1,(x,0,0))
        block((-4.596,0,3.017),(1.107,.18,.144),'oiled',skip='lr',tilt=.394 if not x else .534)
        frame()
        if j:
            for k in range(5):carving(x-2.55+.132+(k+.5)*(2.55-.264)/5,-5.206)
        if tier==2 and j:
            block((x-1.275,-4.747,3.298),(.197,1.12,.204),'grain',skip='bu')
    for s in [-1,1]:
        frame(s,(s*5.1,0,0))
        for z,d,w,h,role in [(3.60,4.69,.189,.133,'grain'),(4.788,4.673,.235,.139,'grain'),
                              (4.901,4.673,.254,.095,'snow')]:
            block((-s*d,0,z),(.975,w,h),role,skip='lr')
        for y in [4.435,4.868]:carving(-s*y,0,.917)
    frame()


def blanket():
    # The upper skin rolls over the gutter metal at each eave.
    rows=[5,7,10][tier]
    half=[(0,9.482),(.27,9.41),(6.533,6.969),(6.742,6.858),(6.814,6.608)]
    if tier==2:half[2:2]=[(2.844,8.416),(5.703,7.292)]
    across=[(-x,z) for x,z in reversed(half[1:])]+half
    strips=[]
    for j in range(rows+1):
        edge=j in (0,rows)
        y=10.92*(j/rows-.5)
        strip=[]
        for k,(x,z) in enumerate(across):
            wave=.045*math.sin(26.33*j+.86*k)+.023*math.sin(j+1.919*k)
            dy=(1 if j==0 else -1)*.043*(1+math.sin(k*2.682)) if edge and x else 0.
            strip.append((x,y+dy,z+wave-(.076 if edge else .0)))
        strips.append(strip)
    for j,(a,b) in enumerate(zip(strips,strips[1:])):
        for k in range(len(a)-1):
            pt=[a[k],a[k+1],b[k+1],b[k]]
            face(pt,'snow',[(.5+x/13.75,.5+y/10.92) for x,y,z in pt],True)
    for i in (0,-1):
        a=strips[i]
        b=[(max(-6.70,min(x,6.7)),y+(.096 if i==0 else -.096),9.072-abs(x)*.387) for x,y,z in a]
        for k in range(len(a)-1):
            pt=[b[k],b[k+1],a[k+1],a[k]]
            if i:pt.reverse()
            face(pt,'snow',soft=True)


def roof():
    slope=math.atan(.387)
    span=6.758/math.cos(slope)
    for s in [-1,1]:
        block((s*3.379,0,7.696),(span,10.636,.222),'oiled',{'d':'boards'},tilt=s*slope)
        for end in [-1,1]:
            block((s*3.312,end*5.311,7.636),(span-.003,.169,.243),'grain',tilt=s*slope)
            if tier:block((s*3.326,end*5.379,7.696),(span-.035,.087,.069),'oiled',tilt=s*slope)
        block((s*6.664,0,6.357),(.195,10.618,.238))
        block((s*6.778,0,6.547),(.1752,10.728,.173),'metal')
        for j in range(9 if not tier else 11):
            block((s*6.004,(1.255*(j-4) if not tier else 1.004*(j-5)),6.416),(1.368,.192,.226),'grain',skip='lu' if s>0 else 'ru',tilt=s*slope)
        tube([(s*6.778,3.834,6.514),(s*6.658,3.834,6.005),(s*5.527,3.834,5.639),
              (s*5.527,3.834,.215),(s*5.667,3.834,.091)],.088,5+tier,'metal','b')
        if tier==2:
            for z in (.48,3.0,5.21):
                tube([(s*5.527,3.834,z-.047),(s*5.527,3.834,z+.047)],.116,6+tier,'metal','ab')
        for x in (-5.281,-3.672,-1.854,0,1.854,3.672,5.281):
            block((x,s*4.775,8.759-.387*abs(x)),(.257,1.116,.381),'grain',skip='fu' if s>0 else 'bu')
    blanket()
    block((0,1.929,9.254),(1.072,1.062,1.007),'ashlar',skip='du')
    block((0,1.929,9.786),(1.233,1.226,.174),'ashlar',skip='u')
    block((0,1.929,9.9412),(1.239,1.238,.1644),'snow',skip='d',cut=.065 if tier else 0.)
    if tier:
        block((0,1.929,9.157),(1.193,1.185,.205),'metal',skip='d')
        block((0,1.929,9.676),(1.148,1.146,.062),'metal',skip='du')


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
    me=bpy.data.meshes.new('Savoy joinery')
    me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(SPEC['asset'],me)
    bpy.context.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    ob['lpm_budget']=limit
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print('CHALET',stem,stats,flush=True)
    assert stats['tris']<=limit
    assert not me.validate(verbose=True)
    atlas=bpy.data.images.load(str(WORK/'finish.jpg'));atlas.pack()
    stone=bpy.data.images.load(str(WORK/'walls.jpg'));stone.pack()
    for name in FINISH:me.materials.append(material(name,stone if name=='Alpine masonry' else atlas))
    uv=me.uv_layers.new(name='Chalet construction')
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
        tier=['011','011-medium','011-high'].index(stem)
        limit=int(SPEC['cap']*(1+tier*.5))
        frame()
        block((0,0,-.49999),(10.842,8.434,.99998),'ashlar')
        for side in range(4):wall(side)
        def count():return sum(len(p)-2 for p,*_ in parts)
        print('WALLS',count())
        balcony()
        print('WALLS + BALCONY',count())
        roof()
        print('FINAL',count())
        assemble(stem)
