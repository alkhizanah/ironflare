"""Suspended three-place chair. Original IFM pivot, cable grip and four seat boards."""
import json
import os
import sys
from math import pi,cos,sin,tau
from pathlib import Path
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chair010_art import RECT,N

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['010']
ATLAS=Path(os.environ['TMPDIR'])/'chair_asset323/Chair010.jpg'
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
STYLES=[('Fir enamel',.47,.32),('Oiled ash',.43,.0),('Forged iron',.5,.68),
        ('Zinc plate',.34,.59),('Rubber',.76,.0),('Soft frost',.89,.0)]
TYPES={'bright':3,'jaw':2,'keeper':2,'fastener':3,'hinge':3,'black':4,'steel':2,'cut':2,'rope':2,'snow':5,
       'slat0':1,'slat1':1,'slat2':1,'slat3':1,'grain':1,'end':1}
UV=((0,0),(1,0),(1,1),(0,1))

def material(info,img):
    name,rough,metal=info
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.location=(-530,240)
    tex.image=img
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    return mat

def face(points,patch,uv=UV,smooth=False):
    a,b,w,h=RECT[patch]
    assert len(points)==len(uv)
    ids=[]
    for point in points:
        k=tuple(point)
        if k not in lookup:
            lookup[k]=len(verts)
            verts.append(k)
        ids.append(lookup[k])
    assert len(set(ids))==len(ids)
    faces.append(ids)
    roles.append((TYPES.get(patch,0),smooth))
    uvs.extend([((a+2+(w-4)*u)/N,1-(b+h-2-(h-4)*v)/N) for u,v in uv])

def meter():
    return sum(len(f)-2 for f in faces)

def tube(path,r,patch,n,axis=X,caps=(False,False),ends=None):
    path=list(map(V,path))
    radii=r if isinstance(r,list) else [r]*len(path)
    target=axis
    distances=[0]
    for a,b in zip(path,path[1:]):
        distances.append(distances[-1]+(b-a).length)
    rings=[]
    enduv=[(.5+.48*cos(i*tau/n),.5+.48*sin(i*tau/n)) for i in range(n)]
    for j,p in enumerate(path):
        before=(p-path[j-1]).normalized() if j else V((0,0,0))
        after=(path[j+1]-p).normalized() if j<len(path)-1 else V((0,0,0))
        forward=(before+after).normalized()
        y=forward.cross(target).normalized()
        assert y.length>.5
        target=y.cross(forward)
        ring=[p+radii[j]*(target*cos(i*tau/n)+y*sin(i*tau/n)) for i in range(n)]
        if j:
            prev=rings[-1]
            u0,u1=[d/distances[-1] for d in distances[j-1:j+1]]
            for i in range(n):
                k=(i+1)%n
                face([prev[i],prev[k],ring[k],ring[i]],patch,
                     [(u0,i/n),(u0,(i+1)/n),(u1,(i+1)/n),(u1,i/n)],True)
        rings.append(ring)
    if caps[0]:
        face(rings[0][::-1],ends or patch,enduv[::-1])
    if caps[1]:
        face(rings[-1],ends or patch,enduv)

def plate(center,span1,span2,half,shape,base,front=None,rear=None,top=None):
    # CCW cross-section of two broad faces normal to span1 cross span2.
    center=V(center)
    rings=[[center+span1*x+span2*y+sign*half for x,y in shape] for sign in [-1,1]]
    coords=[((x+1)/2,(y+1)/2) for x,y in shape]
    face(rings[0][::-1],rear or base,coords[::-1])
    face(rings[1],front or base,coords)
    for j in range(len(shape)):
        k=(j+1)%len(shape)
        patch=top if top and shape[j][1]==shape[k][1]==1 else base
        face([rings[0][j],rings[0][k],rings[1][k],rings[1][j]],patch,
             [(0,0),(0,1),(1,1),(1,0)])

def outline(w,h,bevel=0,bottom=True):
    if not bevel:
        return [(-1,-1),(1,-1),(1,1),(-1,1)]
    f,g=bevel*2/w,bevel*2/h
    start=[(-1,-1+g),(-1+f,-1),(1-f,-1),(1,-1+g)] if bottom else [(-1,-1),(1,-1)]
    return start+[(1,1-g),(1-f,1),(-1+f,1),(-1,1-g)]

def panel(x,y,z,w,d,h,patch,front=None,rear=None,bevel=0):
    plate((x,y,z),X*(w/2),Z*(h/2),-Y*(d/2),outline(w,h,bevel),patch,front,rear)

def grip():
    # Measured offset is intentional. The centreline above the backrest curves
    # outward into the original haul-rope position, not the art sheet's midpoint.
    cx=.466
    path=[(0,.347,1.856),(0,.374,2.043),(.005,.439,2.219),(.027,.451,2.384),
          (.094,.388,2.56),(.342,.125,3.012),(.423,.028,3.184),
          (.46,-.004,3.346),(cx,-.01,3.566)]
    if tier:
        for i in ([5] if tier==1 else [6,5,3,2]):
            p,q,r,s=[V(path[k]) for k in [i-1,i,i+1,min(i+2,len(path)-1)]]
            path.insert(i+1,tuple((q+r)*.5625-(p+s)*.0625))
    tube(path,.07,'pine',[7,8,9][tier])
    # Forged socket, keeper collar and two split grip jaws.
    panel(0,.349,1.785,.363,.21,.196,'pine','socket','socket',.023 if tier else 0)
    tube([(0,.35,1.866),(0,.365,1.976)],.106,'bright',6+tier*2,caps=(False,True))
    tube([(cx,-.01,3.467),(cx,-.01,3.653)],[.088,.119],'steel',6+tier*2,caps=(True,False))
    lower=[(-1,-.38),(-.64,-1),(.64,-1),(1,-.38),(1,1),(-1,1)]
    upper=[(-1,-1),(1,-1),(1,.12),(.62,1),(-.62,1),(-1,.12)]
    plate((cx,-.01,3.708),.164*X,.092*Z,-.197*Y,lower,'steel','jaw','jaw')
    plate((cx,-.01,3.879),.168*X,.064*Z,-.189*Y,upper,'steel','keeper','keeper')
    tube([(cx,-.335,3.808),(cx,.315,3.808)],.063,'rope',6+2*tier,
         caps=(True,True),ends='cut')
    tube([(cx-.223,-.01,3.745),(cx+.223,-.01,3.745)],.048,'bright',6,Y,(True,True),'fastener')
    if tier:
        for sign in [-1,1]:
            panel(cx+sign*.164,-.01,3.8,.031,.082,.203,'steel')

        tube([(0,.353,1.87),(0,.355,1.897)],.126,'steel',8,caps=(False,True))
    if tier==2:
        for sign in [-1,1]:
            for offset in [-.133,.133]:
                tube([(cx+sign*.156,offset-.01,3.746),(cx+sign*.187,offset-.01,3.746)],
                    .038,'bright',6,Y,(False,True),'fastener')
        tube([(cx,-.01,3.487),(cx,-.01,3.514)],.096,'bright',9)

def carrier():
    # One continuous rail starts under the front left slat, loops over the
    # back frame and returns underneath the seat at the other side.
    left=[(-.85,-.354,.786),(-.85,.155,.786),(-.89,.299,.833),
          (-.939,.367,.968),(-.939,.382,1.55),(-.906,.382,1.647),
          (-.808,.382,1.746),(-.72,.382,1.779)]
    if tier:
        left.insert(2,(-.861,.237,.796))
        left.insert(6,(-.934,.382,1.603))
        if tier==2:
            left.insert(4,(-.921,.346,.897))
            left.insert(-1,(-.77,.382,1.768))
    tube(left+[(-x,y,z) for x,y,z in left[::-1]],.042,'pine',min(6,5+tier),X,(True,True))
    for i in range(4):
        y=-.34+.17*i
        profile=outline(.14,.069,.009 if tier else 0,tier==2)
        plate((0,y,.8545),Y*.07,Z*.0345,X*.9,profile,'grain','end','end','slat'+str(i))
    panel(0,.295,1.28,1.72,.076,.48,'pine','passenger','back',.024 if tier else 0)
    # Backrest straps are bent continuously under the seat with a small return.
    for x in (-.476,.476):
        path=[(.145,.807),(.323,.807),(.355,.845),(.355,1.463)]
        if tier==0:
            path.pop(1)
        rows=[]
        for i,(y,z) in enumerate(path):
            dy=path[min(i+1,len(path)-1)][0]-path[max(i-1,0)][0]
            dz=path[min(i+1,len(path)-1)][1]-path[max(i-1,0)][1]
            c=V((x,y,z))
            e=V((0,dz,-dy)).normalized()*.026
            ring=[c-X*.053-e,c+X*.053-e,c+X*.053+e,c-X*.053+e]
            if i:
                for j in range(4):
                    k=(j+1)%4
                    face([rows[-1][j],rows[-1][k],ring[k],ring[j]],'strap' if j==2 and i==len(path)-1 else 'pine')
            rows.append(ring)
        face(rows[-1],'pine')
    # A trace of frost lies on the upper edge, with tapered ends.
    length=[2,4,5][tier]
    for i in range(length+1):
        f=i/length
        h=.015+sin(pi*f)*(.025+.013*sin(17*f))
        x=1.678*(f-.5)
        row=[V((x,y,z)) for y,z in ((.251,1.515),(.339,1.515),(.329,1.522+h),(.267,1.525+h))]
        if i:
            for j in [1,2,3]:
                k=(j+1)%4
                face([prev[j],prev[k],row[k],row[j]],'snow')
        else:
            face(row[::-1],'snow')
        prev=row
    face(row,'snow')


def restraint():
    for side in [-1,1]:
        x=.932*side
        plate((side*.923,.333,1.18),.109*Y,.069*Z,side*.068*X,
              [(a*side,b) for a,b in outline(.218,.138,0)],
              'bright','hinge','hinge')
        path=[(x,.28,1.183),(x,-.269,1.188),(x,-.416,1.147),
              (x,-.565,.929),(x,-.572,.864),(.827*side,-.543,.319)]
        if tier:
            path.insert(2,(x,-.36,1.179))
        if tier==2:
            path.insert(5,(x,-.577,.899))
        tube(path,.0205,'bright',4+tier)
        tube([(x,.127,1.184),(x,-.239,1.188)],.037,'black',6+tier,
             caps=(tier>0,True))
        tube([(.827*side,-.543,.319),(.682*side,-.552,.035)],.023,'pine',4+tier)
    tube([(-.851,-.543,.318),(.851,-.543,.318)],.033,'pine' if tier else 'rail',5+tier,Y,(True,True))
    for x in (-.55,0,.55):
        tube([(x,-.543,.32),(x,-.552,.027)],.023,'pine',4+tier)
        panel(x,-.555,.025,.32,.085,.054,'black')
        if tier:
            tube([(x-.032,-.543,.318),(x+.032,-.543,.318)],.047,'bright',5,Y)
        if tier==2:
            panel(x,-.552,.059,.085,.064,.031,'steel')

def save(key):
    global verts,faces,uvs,roles,lookup,tier
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    tier=['010','010-medium','010-high'].index(key)
    verts,faces,uvs,roles,lookup=[],[],[],[],{}
    for make in [grip,carrier,restraint]:
        begin=meter()
        make()
        print(key,make.__name__,meter()-begin,flush=True)
    limit=int(SPEC['cap']*(1+tier*.5))
    print(key,'total',meter(),'/',limit,flush=True)
    assert meter()<=limit
    lo,hi=map(V,[SPEC['lo'],SPEC['hi']])
    a,b=V(map(min,zip(*verts))),V(map(max,zip(*verts)))
    def fit(p):
        x,y,z=p
        return x*(hi.x/b.x if x>=0 else lo.x/a.x),y*(hi.y/b.y if y>=0 else lo.y/a.y),lo.z+(z-a.z)*(hi.z-lo.z)/(b.z-a.z)
    me=bpy.data.meshes.new('Alpine carrier')
    me.from_pydata([fit(p) for p in verts],[],faces)
    assert not me.validate(verbose=True)
    image=bpy.data.images.load(str(ATLAS))
    image.pack()
    for spec in STYLES:
        me.materials.append(material(spec,image))
    layer=me.uv_layers.new(name='Finish')
    layer.data.foreach_set('uv',[v for uv in uvs for v in uv])
    for poly,(role,smooth) in zip(me.polygons,roles):
        poly.use_smooth=smooth
        poly.material_index=role
    me.update()
    ob=bpy.data.objects.new('Alpine carrier',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',
                              export_image_format='AUTO',use_selection=True,export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    save(key)
