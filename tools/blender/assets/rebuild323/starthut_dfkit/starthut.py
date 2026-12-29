"""Generate the Race start mesh after baking colors.py with system Python."""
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
from layout037 import CHART,SIZE,WORK,STAGE

SPEC=json.loads((STAGE.parent/'spec.json').read_text())['037']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
FINISH={'Chestnut':(.71,0,.006),'Rime':(.88,0,.012),'Steel':(.49,.49,.002),
        'Varnish':(.54,.08,.003),'Glass':(.28,.21,.001),'Granite':(.93,0,.019)}
ROLES=dict.fromkeys(CHART,'Chestnut')
ROLES.update(dict.fromkeys(('iron','zinc','shoe','hinge','case','lip','bronze'),'Steel'))
ROLES.update(dict.fromkeys(('jamb','red','header','stripe','amber','clock'),'Varnish'))
ROLES.update(pane='Glass',stone='Granite',snow='Rime')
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
        if chart in ('jamb','peg','post'):uv=[(v,u) for u,v in uv]
        if chart in ('edge','rail') and direction in 'ud' and hi[1]-lo[1]>hi[0]-lo[0]:
            uv=[(v,u) for u,v in uv]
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



def footings():
    # Below-grade footings preserve the original asymmetric world envelope. The
    # above-grade launch is borne by two longitudinal timber runners.
    for x1,x2,y1,y2 in ((-1.13,1.33,-2.27,-1.82),(-1.13,-.67,-1.82,2.28),
                         (.37,1.33,-.78,.68),(-.67,1.33,.72,2.28)):
        block(((x1+x2)*.5,(y1+y2)*.5,-.505),(x2-x1,y2-y1,.99),'stone')
    for s in (-1,1):block((s*.813,0,.026),(.236,4.51,.082),'tar',skip='u')
    block((0,0,.133),(2.278,4.556,.146),'rail',{'u':'floor'})
    # Align ski tracks across transverse boards, even where they cross the joints.
    for i in range(9):
        y=-2.187+.189*i
        j=len(parts)
        block((0,y,.2225),(2.264,.184,.055),'edge',{'u':'wear'},skip='d')
        for p,role,uv,_ in parts[j:]:
            if min(v.z for v in p)<.249:continue
            x0,y0,w,h=CHART['wear']
            for q,v in enumerate(p):uv[q]=(uv[q][0],(y0+2+(h-4)*(v.y+2.285)/1.706)/SIZE)
    # Three folds make the radiused leading lip. Countersinks register to the strip.
    for a,b in zip([(-2.278,.155),(-2.28,.22),(-2.257,.252)],
                   [(-2.28,.22),(-2.257,.252),(-2.192,.252)]):
        face([(-1.107,a[0],a[1]),(1.107,a[0],a[1]),(1.107,b[0],b[1]),(-1.107,b[0],b[1])],
             'lip' if a[1]==.155 else 'zinc')
    if tier:
        for x in [-1.04,-.676,-.344,0,.344,.676,1.04]:
            tube([(x,-2.277,.187),(x,-2.286,.187)],.017,5+tier,'zinc','b',True)
    # Do not extend the fasteners beyond the original launch plane.
    for f,*_ in parts:
        for p in f:
            if p.y< -2.27:p.y=-2.27+(p.y+2.27)*(.625 if tier else 1)
    for s in (-1,1):drift((s*1.023,-1.39,.246),.116,.839,.146,False)
    drift((0,1.933,.2),.276,1.111,.206,True)


def drift(center,w,d,h,cross=False):
    n=5+2*tier
    sections=[]
    for j in range(n+1):
        u=j/n
        taper=.33 if j==0 or j==n else 1
        sec=[]
        for a,b in [(-1,-.04),(-.72,.68),(.06,.96),(.79,.63),(1,-.04)]:
            k=1+.086*math.sin(16*u+a*7+center[0])
            p=V((w*a*(.965+.029*math.cos(19*u+a))*(.77 if j in (0,n) else 1),d*(2*u-1)*(.977+.02*abs(a)),h*b*taper*k))
            if cross:p=V((p.y,-p.x,p.z))
            sec.append(V(center)+p)
        if sections:
            prev=sections[-1]
            for i in range(4):
                face([prev[i],prev[i+1],sec[i+1],sec[i]],'snow',soft=True)
        sections.append(sec)
    for j in [0,-1]:
        ring=sections[j] if j else sections[j][::-1]
        face(ring,'snow',[(.5+.46*(p[1]-center[1])/w if cross else .5+.46*(p[0]-center[0])/w,
                           .09+.84*(p.z-center[2])/h) for p in ring],True)


def cladding(side):
    # Lay each exposed edge over the course below. Split the right wall into
    # short runs around a real opening, retaining a continuous grain datum.
    def world(u,v,z):
        if side==0:return (-u,1.555+v,z)
        return (side*(.933+v),.56+side*u,z)
    left,right=(-.941,.941) if side==0 else (-1.043,1.043)
    for j in range(10):
        lo=.228+j*.266;hi=lo+.266
        segments=[(left,right)]
        if side==1 and 4<=j<=8:segments=[(left,-.744),(-.056,right)]
        for a,b in segments:
            def skirt(x1,z1,x2,z2,role,uv0=0.,uv1=1.):
                coords=[world(a,x1,z1),world(a,x2,z2),world(b,x2,z2),world(b,x1,z1)]
                t0=.5+a/2.09;t1=.5+b/2.09
                face(coords[::-1],role,[(t1,uv0),(t1,uv1),(t0,uv1),(t0,uv0)])
            key='clad'+str((j*3+int(side)+1)%8)
            skirt(.066,lo,.029,hi,key)
            skirt(.022,lo-.009,.066,lo,'tar')
            if tier==2:skirt(.066,lo,.066,lo+.009,'edge')
    if side==0:
        block((0,1.517,1.554),(1.84,.106,2.661),'rear',skip='bdu')
    else:
        x=side*.915
        runs=[(-.466,1.582,.228,2.89)] if side<0 else [
              (-.466,1.582,.228,1.292),(-.466,1.582,2.622,2.89),
              (-.466,-.183,1.292,2.622),(.504,1.582,1.292,2.622)]
        for y1,y2,z1,z2 in runs:
            block((x,(y1+y2)*.5,(z1+z2)*.5),(.105,y2-y1,z2-z1),'lining',skip='r' if side>0 else 'l')


def shell():
    for side in (-1,0,1):cladding(side)
    for s in (-1,1):
        for y in (-.46,1.58):
            block((s*.95,y,1.535),(.194,.202,2.663),'post',cut=.012 if tier else 0,skip='ud')
        block((s*.842,-.575,1.496),(.144,.111,2.544),'jamb',skip='ud')
    block((0,-.561,2.804),(1.906,.139,.157),'red',{'f':'header'},skip='u')
    for y in (-.463,1.587):
        stock(K.sweep('infill',[(-1.041,2.83),(1.041,2.83),(0,3.594)],.122,(0,y,0)),'gable')
    block((0,.457,.227),(1.73,2.018,.042),'floor',skip='dlrb')
    block((0,1.237,.997),(1.747,.46,.085),'edge',skip='blr')
    block((0,1.455,2.415),(1.25,.067,.401),'linen',skip='b')
    if tier:
        for s in (-1,1):block((s*.641,1.222,.88),(.091,.417,.165),'tar',skip='ub')
    block((0,-.565,.24),(1.664,.062,.043),'edge')
    for s in (-1,1):
        block((s*.838,-.579,.289),(.153,.137,.098),'iron',{'f':'shoe'},skip='d')
        if tier==2:
            for z in (1.024,2.274):tube([(s*.839,-.63,z),(s*.839,-.647,z)],.012,6,'iron','b',True)


def window():
    # A single recessed four-light sash, right side of the start area only.
    block((.931,.16,1.953),(.042,.703,1.338),'pane')
    for s in (-1,1):
        block((1.004,.16+s*.342,1.956),(.132,.088,1.322),'post',skip='ud')
        block((1.054,.16+s*.314,1.168),(.154,.081,.212),'post',skip='u')
    block((1.009,.16,2.593),(.232,.874,.098),'rail',skip='l')
    block((1.033,.16,1.264),(.294,.933,.092),'edge',skip='l')
    block((.974,.16,1.958),(.062,.043,1.279),'post',skip='ud')
    block((.972,.16,1.956),(.055,.632,.048),'rail',skip='fb')
    drift((1.078,.16,1.307),.094,.444,.089)


def gable():
    for y in (-.725,1.759):
        for s in (-1,1):
            ang=M.Rotation(s*math.atan(.705),3,'Y')
            # Cut both rake boards to a plumb mitre at the ridge.
            mark=len(parts)
            block((s*.603,y,3.162),(1.475,.159,.191),'barge',skip='l' if s>0 else 'r',rotate=ang)
            for f,*_ in parts[mark:]:
                for q in f:
                    if abs(q.x)<.08:
                        q.z+=s*q.x*.705;q.x=0
            if tier:block((s*.612,y+(.081 if y>0 else -.081),3.127),(1.448,.038,.037),'edge',rotate=ang)
    stock(K.sweep('roof boards',[(-1.199,2.737),(0,3.578),(1.199,2.737),
                      (1.199,2.891),(0,3.73),(-1.199,2.891)],2.436,(0,.517,0)),'tar')
    for s in (-1,1):block((s*1.126,.521,2.769),(.101,2.518,.126),'rail')
    half=[(0,4.026),(.208,3.97),(.947,3.421),(1.162,3.199),
          (1.231,3.029),(1.2641,2.875),(1.148,2.84)]
    if tier:half[2:2]=[(.476,3.791),(.733,3.596)]
    cols=[(-x,z) for x,z in reversed(half[1:])]+half
    n=[5,7,11][tier]
    rows=[]
    for j in range(n+1):
        row=[]
        for i,(x,z) in enumerate(cols):
            y=-.794+2.627*j/n
            wave=math.sin(3.57*j+i*2.36)*.016+math.sin(j*.86-i)*.014
            if j in (0,n):
                y+=(-1 if j else 1)*.022*math.cos(i*2.4)
                wave-=.026
            h=z+wave if x else 4.041602-abs(math.cos(j*2.1))*.026
            if not x and j==n//2:h=4.041602
            row.append((x,y,h))
        if rows:
            prev=rows[-1]
            for k in range(len(cols)-1):
                q=[prev[k],prev[k+1],row[k+1],row[k]]
                face(q,'snow',[(i/(len(cols)-1),.309+y*.357) for i,(_,y,_) in zip([k,k+1,k+1,k],q)],0<k<len(cols)-2)
        rows.append(row)
    for j in (0,n):
        end=rows[j]
        inner=[(x*.965,(-.72 if not j else 1.772),3.618-.688*abs(x)) for x,y,z in end]
        for k in range(len(cols)-1):
            q=[inner[k],inner[k+1],end[k+1],end[k]]
            # Fold only once at the two returning eave corners.
            if k in (0,len(cols)-2):
                q=[inner[k+1 if k==0 else k],end[k+1],end[k]]
                face(q[::-1] if j else q,'snow',[(0,.12),(1,.2),(.68,.96)])
            else:
                face(q[::-1] if j else q,'snow',soft=1<k<len(cols)-3)


def gate():
    for s in (-1,1):
        x=s*.82
        block((x,-1.91,.724),(.146,.146,.983),'peg',skip='ud')
        block((x,-1.91,.301),(.176,.176,.121),'iron',{'f':'shoe'},skip='d')
        block((x,-1.91,1.267),(.192,.188,.155),'amber',cut=.032)
    block((0,-1.912,.861),(1.529,.071,.137),'red',{'f':'stripe','b':'stripe'},cut=.009 if tier else 0)
    block((-.749,-1.958,.861),(.123,.055,.249),'zinc',{'f':'hinge'})
    tube([(-.745,-1.989,.739),(-.745,-1.989,.978)],.024,6+2*tier,'iron','ab')
    block((.746,-1.932,.851),(.066,.113,.177),'zinc',{'f':'shoe'})
    block((-1.03,-2.078,.868),(.097,.105,1.362),'peg',skip='d')
    block((-1.03,-2.132,1.09),(.202,.199,.269),'zinc',{'f':'case','l':'case'},cut=.018)
    # A short armored line joins the timing case to the pivot outside the run.
    tube([(-.94,-2.114,1.04),(-.907,-2.081,.904),(-.888,-2.036,.831),
          (-.811,-2.012,.811),(-.771,-1.977,.861)],.013,4+tier,'iron')
    block((.721,-1.983,.806),(.117,.029,.048),'iron',skip='b')
    tube([(.749,-1.979,.883),(.749,-2.01,.883)],.016,5+tier,'zinc','b',True)
    if tier:
        for z in (.768,.948):
            for x in (-.784,-.713):tube([(x,-1.982,z),(x,-1.997,z)],.011,5,'zinc','b',True)
        for s in (-1,1):
            block((s*.82,-1.91,.256),(.213,.207,.025),'iron',skip='d')
        block((-1.03,-2.088,1.016),(.12,.139,.115),'iron')
    if tier==2:
        for x in (-.821,.821):
            for t in (-1,1):
                tube([(x+t*.077,-1.91,.328),(x+t*.098,-1.91,.328)],.012,6,'zinc','b',True)
        for s in (-1,1):
            x=s*.82
            for t in (-1,1):
                for u in (-1,1):
                    tube([(x+t*.084,-1.91+u*.078,.266),(x+t*.084,-1.91+u*.078,.285)],.011,5,'zinc','b',True)
            block((x,-1.91,1.198),(.179,.177,.037),'bronze',skip='u')
        for x in (-1.103,-.957):
            for z in (.994,1.186):tube([(x,-2.23,z),(x,-2.245,z)],.012,6,'iron','b',True)


def clock():
    n=16+tier*6
    # The movement is seated through the gable. The rolled rim projects beyond
    # the verge boards and the separately mapped enamel dial is recessed.
    tube([(0,-.49,3.143),(0,-.858,3.143)],.255,n,'bronze','b')
    ring=[];uv=[]
    for i in range(n):
        a=math.tau*i/n
        c,d=math.cos(a),math.sin(a)
        ring.append((.221*c,-.862,3.143+.221*d))
        uv.append((.5+.5*c,.5+.5*d))
    face(ring,'clock',uv)
    if tier:
        tube([(0,-.86,3.143),(0,-.882,3.143)],.017,7,'iron','b')
        for a,l in [(math.radians(-35),.154),(math.radians(38),.128)]:
            block((.49*l*math.cos(a),-.874,3.143+.49*l*math.sin(a)),(l,.013,.012),
                  'iron',rotate=M.Rotation(-a,3,'Y'))
    if tier==2:
        for k in range(n):
            a,b=[math.tau*i/n for i in (k,k+1)]
            def lip(t,r,y):return (r*math.cos(t),y,3.143+r*math.sin(t))
            face([lip(a,.255,-.858),lip(b,.255,-.858),lip(b,.226,-.877),lip(a,.226,-.877)],'bronze',soft=True)
        for a in (-1,1):
            block((a*.731,-.634,2.8),(.063,.018,.061),'iron')
            tube([(a*.731,-.637,2.8),(a*.731,-.66,2.8)],.017,6,'zinc','b',True)


def build():
    for stage in (footings,shell,window,gable,clock,gate):
        n=sum(len(f)-2 for f,*_ in parts)
        stage()
        print(stage.__name__,sum(len(f)-2 for f,*_ in parts)-n)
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
    me=bpy.data.meshes.new('Race start')
    me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(SPEC['asset'],me)
    bpy.context.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    ob['lpm_budget']=limit
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print('starthut',stem,stats,flush=True)
    assert stats['tris']<=limit
    assert not me.validate(verbose=True)
    atlas=bpy.data.images.load(str(WORK/'starthut.jpg'));atlas.pack()
    for name in FINISH:me.materials.append(material(name,atlas))
    uv=me.uv_layers.new(name='starthut')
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
        tier=['037','037-medium','037-high'].index(stem)
        limit=int(SPEC['cap']*(1+tier*.5))
        if tier==0:limit=min(limit,1424)
        build()
        assemble(stem)
