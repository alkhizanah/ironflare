"""One bay, four posts, 34 independent rounds. Run cordwood012.sh from project root."""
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
from cordwood012_art import RECT,N,D

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['012']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
UV=((0,0),(1,0),(1,1),(0,1))
DIAM=[
    [.192,.210,.184,.154,.218,.204,.190,.179,.174],
    [.201,.181,.198,.216,.194,.174,.184,.215],
    [.172,.199,.214,.154,.235,.178,.18,.201,.18],
    [.223,.195,.163,.18,.147,.16,.206,.239],
]

# Vertical calipers vary separately from the plan diameters, so flattened
# splits can sit across taller rounds while retaining a tight top course.
HEIGHT=[
    [.195,.203,.190,.176,.201,.189,.195,.196,.185],
    [.196,.201,.204,.193,.210,.189,.201,.211],
    [.222,.193,.203,.173,.208,.204,.208,.202,.187],
    [.220,.203,.207,.205,.181,.211,.218,.206],
]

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
        x,y,w,h=(tile%6)*170,(tile//6)*170,170,170
        pad=.6
        role=1
    else:
        x,y,w,h=RECT[tile]
        pad=2
        role=3 if tile=='snow' else 2 if tile in ('steel','plate','nut') else 0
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

def beam(a,b,across,height,tile,bevel=0,ends=False,skip=()):
    # All long faces follow the grain, caps inside a mortise can be omitted.
    a,b=V(a),V(b)
    w=V(across)*.5
    t=(b-a).cross(w).normalized()*height*.5
    p=[(-1,-1),(1,-1),(1,1),(-1,1)]
    if bevel:
        k,l=bevel/w.length,bevel/t.length
        p=[(-1,-1+l),(-1+k,-1),(1-k,-1),(1,-1+l),(1,1-l),(1-k,1),(-1+k,1),(-1,1-l)]
    rows=[[center+w*xx+t*yy for xx,yy in p] for center in (a,b)]
    for j in range(len(p)):
        if j in skip:continue
        k=(j+1)%len(p)
        patch=tile
        if tile.startswith('post'):
            patch='post'+str((int(tile[-1])+j)%4)
        if tile=='plate' and j in [0,2]:
            patch='steel'
        face([rows[0][j],rows[0][k],rows[1][k],rows[1][j]],patch,
             ((0,0),(0,1),(1,1),(1,0)))
    if ends:
        uv=[(.5+.5*x,.5+.5*y) for x,y in p]
        face(rows[0][::-1],tile if tile!='plate' else 'steel',uv[::-1])
        face(rows[1],tile if tile!='plate' else 'steel',uv)
    return rows[-1]

def bolt(x,y,z,r):
    # Iron strap already carries the seating washer in the shared texture.
    sign=1 if x>0 else -1
    uv=[(.5+.49*cos(j*pi/3),.5+.49*sin(j*pi/3)) for j in range(6)]
    rows=[[V((x+sign*d,y+r*cos(j*pi/3),z+sign*r*sin(j*pi/3))) for j in range(6)] for d in [-.002,.012]]
    for j in range(6):
        k=(j+1)%6
        face([rows[0][j],rows[0][k],rows[1][k],rows[1][j]],'steel')
    face(rows[1],'nut',uv)

def frame():
    for side in (-1,1):
        for back in (0,1):
            y=[-.205,.194][back]
            z=[.925,.994][back]
            x=side*.907
            ring=beam((x,y,.02),(x,y,z),X*.124,.109,
                      'post'+str((2*back+side+1)%4),.012 if tier else 0)
            mid=V((x,y,z))
            if tier:
                for turn in range(tier):
                    ratio=[.825,.465][turn]
                    last=ring
                    ring=[]
                    for j,p in enumerate(last):
                        d=(p-mid).xy.normalized()
                        ring.append(mid+V((d.x*.073*ratio,d.y*.073*ratio,.022+turn*.016+.003*sin(j*3.74))))
                    for j in range(len(ring)):
                        k=(j+1)%len(ring)
                        face([last[j],last[k],ring[k],ring[j]],'snow',smooth=True)
            for j in range(len(ring)):
                face([ring[j],ring[(j+1)%len(ring)],mid+V((.003,-.002,.046 if back else .04))],
                     'snow',((.13,.13),(.84,.18),(.52,.77)),True)
        # Diagonal sits flush inside the strap and enters both posts.
        beam((side*.93,-.193,.136),(side*.93,.19,.889),X*side*.056,.082,'brace',.006 if tier==2 else 0)
        # Width direction is X so positive X face is edge 1. The obscured back
        # face of each iron strap sits in the timber and is omitted on Low.
        beam((side*.966,-.249,.551),(side*.966,.239,.551),X*side*.017,.084,
             'plate',ends=True,skip=[3] if not tier else [])
        bolt(side*.974,-.208,.551,.022)
        if tier==2:
            bolt(side*.974,.198,.551,.015)
        # Cross-bearers bridge the long rails behind each pair of posts.
        # Their top face sits under the split ends of the bottom course.
        beam((side*.852,-.205,.093),(side*.852,.194,.093),X*.091,.077,'runner',skip=(0,))
    for y in (-.171,.151):
        beam((-.915,y,.093),(.915,y,.093),Y*.102,.077,'runner',.008 if tier==2 else 0,skip=(() if tier else ((1,) if y<0 else (3,))))
    beam((-.887,-.004,.913),(.887,-.004,.913),V((0,.485,.095)),.029,'runner')
    # One thin swept blanket. Its bottom is seated in the sloping cover board.
    length=[3,6,9][tier]
    for i in range(length+1):
        u=i/length
        x=(u-.5)*1.789
        ripple=.0065*sin(i*1.87)+.0045*cos(i*3.2)
        row=[V((x,y,z)) for y,z in [(-.249,.882),(-.253+ripple,.905+ripple),
            (-.218,.919+ripple),(.195,1.002-ripple),(.241, .994+ripple),(.243,.968)]]
        # Looking down X this contour is clockwise. Reverse for a positive end.
        if not tier:
            row.pop(4)
        row.reverse()
        if i:
            for j in range(len(row)-1):
                k=j+1
                face([last[j],last[k],row[k],row[j]],'snow',
                     [((i-1)/length,j/5),((i-1)/length,k/5),(u,k/5),(u,j/5)],True)
        last=row
        if i in (0,length):
            uv=[((v.y+.26)/.53,(v.z-.855)/.165) for v in row]
            face(row if i else row[::-1],'snow',uv if i else uv[::-1])

def settle(logs):
    # Drop convex cross sections onto the actual upper edges of the previous
    # row, so smaller rounds settle lower into their gaps. Tangency is measured
    # in profile, independent of the individual cut depths.
    def sky(poly,x):
        for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1]):
            if min(a,c)<=x<=max(a,c) and abs(c-a)>1e-8:
                yield b+(d-b)*(x-a)/(c-a)
    prior=[]
    for row in logs:
        for log in row:
            profile=log['outline']
            shift=.13-min(z for x,z in profile)
            for below in prior:
                for x,z in profile:
                    for t in sky(below,x):
                        shift=max(shift,t-z-.001)
                for x,z in below:
                    for t in sky(profile,x):
                        shift=max(shift,z-t-.001)
            log['z']=shift
            log['outline']=[(x,y+shift) for x,y in profile]
        prior=[l['outline'] for l in row]
    ymax=max(z for row in logs for log in row for x,z in log['outline'])
    return (.855-.13)/(ymax-.13)

def firewood(tier):
    rng=random.Random(8931)
    U=rng.uniform
    n=[6,9,12][tier]
    stack=[]
    index=0
    for row,widths in enumerate(DIAM):
        span=[1.701,1.526,1.707,1.54][row]
        left=-span/2+([0,.013,-.003,-.007][row])
        level=[]
        for j,d in enumerate(widths):
            rx=d*.5*span/sum(widths)
            rz=.5*HEIGHT[row][j]*U(.993,1.007)
            x=left+rx
            left+=rx*2
            angle=U(-.106,.112)+(.17 if tier==0 else 0)
            front=-([.281,.175,.246,.198][(j+row*3)%4]+U(-.019,.017))
            back=[.195,.242,.178,.219][(j*3+row)%4]+U(-.021,.012)
            if index==6:front=-.296
            if index==14:back=.263
            skew=U(-.13,.13)
            tilt=U(-.076,.076)
            outline=[]
            for s in range(n):
                a=s*tau/n+angle
                b=.992+.017*sin(3*a+index*1.22)
                outline.append((x+rx*cos(a)*b,rz*sin(a)*b))
            level.append(dict(outline=outline,x=x,rx=rx,rz=rz,ends=[front,back],
                              skew=skew,tilt=tilt,index=index))
            index+=1
        stack.append(level)
    multiplier=settle(stack)
    for level in stack:
        for item in level:
            x=item['x']
            z=item['z']
            i=item['index']
            def pos(a,b,y):
                return V((a,y+item['skew']*(a-x)+item['tilt']*(b-z),.13+(b-.13)*multiplier))
            front,back=[[pos(a,b,y) for a,b in item['outline']] for y in item['ends']]
            for j in range(n):
                k=(j+1)%n
                va=.01+.978*j/n
                vb=.01+.978*(j+1)/n
                face([front[j],back[j],back[k],front[k]],'bark'+str(i%2),
                     [(0,va),(1,va),(1,vb),(0,vb)],True)
            # Small overhangs at the sawn ends keep the fibrous silhouette
            # round even where deeply buried longitudinal bark facets are coarse.
            for side,y in enumerate(item['ends']):
                # The exposed saw plane seats 0.4 mm inside the bark sleeve.
                y+=-.0004 if side else .0004
                dx=item['rx']*1.088
                dz=item['rz']*1.084
                points=[pos(x+a*dx,z+b*dz,y) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
                face(points[::-1] if side else points,i,UV[::-1] if side else UV)

def save(key):
    global verts,faces,uvs,attrs,lookup,tier
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    tier=['012','012-medium','012-high'].index(key)
    verts,faces,uvs,attrs,lookup=[],[],[],[],{}
    frame()
    print(key,'frame',count(),flush=True)
    firewood(tier)
    limit=int(SPEC['cap']*(1+.5*tier))
    print(key,count(),'/',limit,flush=True)
    assert count()<=limit
    lo,hi=map(V,[SPEC['lo'],SPEC['hi']])
    a,b=V(map(min,zip(*verts))),V(map(max,zip(*verts)))
    points=[tuple(lo[j]+(v[j]-a[j])*(hi[j]-lo[j])/(b[j]-a[j]) for j in range(3)) for v in verts]
    me=bpy.data.meshes.new('Cordwood')
    me.from_pydata(points,[],faces)
    assert not me.validate(verbose=True)
    timber=bpy.data.images.load(str(D/'Timber012.jpg'))
    cut=bpy.data.images.load(str(D/'Cuts012.png'))
    timber.pack()
    cut.pack()
    me.materials.append(shader('Weathered spruce',timber,0,.86))
    me.materials.append(shader('End grain',cut,0,.85,True))
    me.materials.append(shader('Forged strap',timber,.48,.59))
    me.materials.append(shader('Settled snow',timber,0,.90))
    layer=me.uv_layers.new(name='Bark and sapwood')
    layer.data.foreach_set('uv',[v for pair in uvs for v in pair])
    for poly,(role,smooth) in zip(me.polygons,attrs):
        poly.material_index=role
        poly.use_smooth=smooth
    me.update()
    ob=bpy.data.objects.new('Cordwood',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,
                              export_image_format='AUTO',export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    save(key)
