"""Rebuild the three trough tiers from the owner references in Blender Asset Studio."""
import bpy
from pathlib import Path
from math import pi,tau,cos,sin,radians,sqrt
from mathutils import Vector as V
import random,sys,json

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trough040_art import D,N,RECT
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['040']
Z=V((0,0,1))
UV=[(0,0),(1,0),(1,1),(0,1)]
KEYS=['040','040-medium','040-high']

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
    role=1 if key in ("end","inner") else 2 if key in ("band","steel","black","rivet") else 3 if key=="snow" else 4 if key=="water" else 0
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

def section(a,b,c,d):
    return [(a,c),(b,c),(b,d),(a,d)]

A,B=-.876,.92987
def channel():
    # The two end cuts retain the complete contiguous tree-ring pattern.
    n=[10,14,18][tier]
    q=[(-.313,.711),(-.335,.69)]+[(-.335*cos(i*pi/n),.644-.344*sin(i*pi/n)) for i in range(n+1)]+[(.335,.69),(.313,.711)]
    m=n-2
    inside=[(-.25,.711),(-.239,.696)]+[(-.239*cos(i*pi/m),.637-.208*sin(i*pi/m)) for i in range(m+1)]+[(.239,.696),(.25,.711)]
    for path,k,l,h,rev in ((q,'shell',A,B,True),(inside,'inner',A+.086,B-.086,False)):
        r=len(path)-1
        for i,((x,z),(u,v)) in enumerate(zip(path,path[1:])):
            face([(x,l,z),(u,l,v),(u,h,v),(x,h,z)],k,[(0,i/r),(0,(i+1)/r),(1,(i+1)/r),(1,i/r)],i>0 and i<r-1,rev)
        for i,y in enumerate((l,h)):
            face([(x,y,z) for x,z in path],'end' if rev else 'inner',[(.5+x/.681,(z-.291)/.43) for x,z in path],reverse=i==rev)
    for l,h,y1,y2 in [(-.313,-.25,A,B),(.25,.313,A,B),(-.25,.25,A,A+.086),(-.25,.25,B-.086,B)]:
        face([(x,y,.711) for x,y in section(l,h,y1,y2)],'lip' if abs(l-h)<.1 else 'inner',[(0,0),(0,1),(1,1),(1,0)] if abs(l-h)<.1 else UV)
    face([(x,y,.521) for x,y in section(-.204,.204,A+.0859,B-.0859)],'water',[(0,0),(0,1),(1,1),(1,0)])
    for cy in [-.647,.698]:
        outer=[(x*1.025,.615+(z-.615)*1.033) for x,z in q]
        distance=[0]
        for (a,b),(c,d) in zip(outer,outer[1:]):distance.append(distance[-1]+sqrt((c-a)**2+(d-b)**2))
        distance=[v/distance[-1] for v in distance]
        for j,((x,z),(u,v)) in enumerate(zip(outer,outer[1:])):
            lo,hi=cy-.043,cy+.043
            face([(x,lo,z),(u,lo,v),(u,hi,v),(x,hi,z)],'band',section(distance[j],distance[j+1],0,1),True,True)
            if tier or j in [0,n+3]:
                for end,y in enumerate((lo,hi)):
                    face([(x,y,z),(u,y,v),(q[j+1][0],y,q[j+1][1]),(q[j][0],y,q[j][1])],'steel',reverse=end)
        if tier==2:
            # Nail centers track the marks painted in the band. The heads
            # project from the galvanized surface, with the rim just buried.
            for u in (57,106,156,404,454,503):
                t=u/560
                j=next(i for i in range(n+4) if distance[i+1]>t)
                v=(t-distance[j])/(distance[j+1]-distance[j])
                a,b=outer[j]
                c,d=outer[j+1]
                center=V((a+(c-a)*v,cy,b+(d-b)*v))
                tangent=V((c-a,0,d-b)).normalized()
                normal=V((tangent.z,0,-tangent.x))
                ring=[center-normal*.002+(tangent*cos(i*tau/8)+V((0,1,0))*sin(i*tau/8))*.014 for i in range(8)]
                for i in range(8):
                    face([ring[i],ring[(i+1)%8],center+normal*.009],'rivet',[(.25,.35),(.45,.35),(.45,.62)],True,True)
        for j in (0,-1):
            x,z=outer[j]
            face([(x,lo,z),(x,hi,z),(q[j][0],hi,q[j][1]),(q[j][0],lo,q[j][1])],'steel',reverse=j==-1)
    print('channel',count())

def chamfer(w,h,c):
    return [(-w+c,-h),(w-c,-h),(w,-h+c),(w,h-c),(w-c,h),(-w+c,h),(-w,h-c),(-w,-h+c)]

def feet():
    for center in [-.575,.63]:
        for i in (0,1):
            d=[.193,.164][i]
            r=[.365,.345][i]
            h=[.083,.086][i]
            z=[h,.164+h][i]
            path=chamfer(d,h,.036)
            xs=[-r,r] if not i or not tier else [-r,-.152,0,.152,r]
            def p(x,j):
                y,u=path[j]
                return x,y+center,z+u-(.036 if x==0 and u>0 else 0)
            for side,x in enumerate((-r,r)):
                face([p(x,j) for j in range(8)],'core',[(.5+y*.455/d,.5+u*.395/h+(.093 if i else -.061)) for y,u in path],reverse=not side)
            for j in range(8):
                k=(j+1)%8
                levels=xs if j in (3,4,5) else [-r,r]
                for a,b in zip(levels,levels[1:]):
                    face([p(a,j),p(a,k),p(b,k),p(b,j)],'sleeper',[(.5+a/(2*r),.02),(.5+a/(2*r),.96),(.5+b/(2*r),.96),(.5+b/(2*r),.02)])
    print('feet',count())

def feed():
    path=chamfer(.066,.065,.008)
    rings=[[(x,y-.935,z) for x,y in path] for z in (0,.859)]
    for j in range(8):
        k=(j+1)%8
        face([rings[0][j],rings[0][k],rings[1][k],rings[1][j]],'post',[(0,0),(0,1),(1,1),(1,0)])
    for j in [0,1]:
        face(rings[j],'core',[(.5+6*x,.5+6*y) for x,y in path],reverse=not j)
    # Folded metal chute with a sheared-back lip, a dark bore and thin stream.
    back=[(x,-.882,z+.773) for x,z in section(-.027,.027,-.023,.023)]
    lip=[(x,-.702-z*.56,z+.751) for x,z in section(-.027,.027,-.023,.023)]
    inset=[(x,-.704-z*.56,z+.751) for x,z in section(-.023,.023,-.018,.018)]
    for j in range(4):
        k=(j+1)%4
        face([back[j],back[k],lip[k],lip[j]],'steel',reverse=True)
        face([lip[j],lip[k],inset[k],inset[j]],'steel',reverse=True)
    face(inset,'black',reverse=True)
    for t in range(4):
        z=.733-.212*(t/3)**2
        y=-.693+t*.022
        a=[(.005*cos(j*tau/3),y+.005*sin(j*tau/3),z) for j in range(3)]
        if t:
            for j in range(3):
                k=(j+1)%3
                face([last[j],last[k],a[k],a[j]],'rivet',reverse=True)
        last=a
    for i in (0,1):
        row=[(x*(1.07-.26*i),y*(.99-.21*i)-.935,.851+i*.033+.004*sin(8*x+32*y)) for x,y in path]
        if i:
            for j in range(8):
                k=(j+1)%8
                face([last[j],last[k],row[k],row[j]],'snow',smooth=True)
                face([row[j],row[k],(0,-.933,.90909)],'snow',[(0,0),(1,0),(.5,1)],True)
        last=row
    print('post',count())

def snow():
    rng=random.Random(488)
    for side in [-1,1]:
        for a,b in [(-.802,-.09-.108*side),(.17-.085*side,.844)]:
            n=[5,8,12][tier]
            for i in range(n+1):
                f=i/n
                y=a+(b-a)*f
                x=.284*side+rng.uniform(-.007,.007)
                w=rng.uniform(.017,.028)*(.23 if i in (0,n) else 1)
                z=.711+rng.uniform(.008,.023)*(.16 if i in (0,n) else 1)
                row=[(x-w,y,.709),(x,y,z),(x+w,y,.709)]
                if i:
                    for j in range(2):
                        face([last[j],last[j+1],row[j+1],row[j]],'snow',[(f-1/n,.16*j),(f-1/n,.16*(j+1)),(f,.16*(j+1)),(f,.16*j)],True)
                last=row

def model():
    channel()
    feet()
    feed()
    snow()

def save(key):
    global tier,verts,faces,attrs,lookup,uvs
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    tier=KEYS.index(key)
    verts,faces,attrs,lookup,uvs=[],[],[],{},[]
    model()
    cap=[503,754,1006][tier]
    print(key,count(),'/',cap,flush=True)
    assert count()<=cap
    for which,fun in [('lo',min),('hi',max)]:
        assert all(abs(fun(coords)-lim)<1e-5 for coords,lim in zip(zip(*verts),SPEC[which]))
    me=bpy.data.meshes.new('trough')
    me.from_pydata(verts,[],faces)
    assert not me.validate(verbose=True)
    im=bpy.data.images.load(str(D/'Trough040.jpg'))
    im.pack()
    for name,m,r in [["Oiled fir",0,0.81],["Adzed basin",0,0.53],["Zinc",0.56,0.52],["Powder",0,0.9],["Spring water",0.16,0.18]]:
        me.materials.append(shader(name,m,r,im))
    layer=me.uv_layers.new(name='trough atlas')
    layer.data.foreach_set('uv',[v for pair in uvs for v in pair])
    for poly,(role,smooth) in zip(me.polygons,attrs):
        poly.material_index=role
        poly.use_smooth=smooth
    me.update()
    ob=bpy.data.objects.new('trough',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,
                              export_image_format='AUTO',export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    save(key)
