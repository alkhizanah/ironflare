"""Static mountain weather station. Measurements in metres, original game pivot."""
from pathlib import Path
from math import sin,cos,tau,pi
from mathutils import Vector as V
from collections import Counter
import bpy,sys,json
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from plan import TMP,OUT,ROOT,PATCH
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
SPEC=json.loads((ROOT/'spec.json').read_text())['023']
uv4=[(0,0),(1,0),(1,1),(0,1)]
def face(points,m,uv=uv4,smooth=False):
    ox,oy,w,h=PATCH[m]
    ids=[]
    for q,(u,v) in zip(points,uv,strict=True):
        ids.append(verts.setdefault(tuple(round(float(k),7) for k in q),len(verts)))
        texcoords.extend(((ox+2+u*(w-4))/1024,1-(oy+2+(1-v)*(h-4))/1024))
    faces.append(ids);smoothing.append(smooth)
    budget[region]+=len(ids)-2

def cap(ring,m,invert=False):
    n=len(ring)
    uv=[(.5+.49*cos(tau*i/n),.5+.49*sin(tau*i/n)) for i in range(n)]
    face(ring[::-1] if invert else ring,m,uv[::-1] if invert else uv)

def lathe(origin,axis,profile,n,m,ends='',arc=0,soft=True):
    # A profile of (axial offset,radius[,texture V]); optional per-strip materials.
    axis=axis.normalized()
    v=axis.cross(X if abs(axis.x)<.86 else Y).normalized()
    u=v.cross(axis)
    for j,q in enumerate(profile):
        z,r=q[:2]
        f=q[2] if len(q)>2 else j/(len(profile)-1)
        ring=[origin+axis*z+(u*cos(tau*i/n+arc)+v*sin(tau*i/n+arc))*r for i in range(n)]
        if not j:
            if 'b' in ends:cap(ring,m if isinstance(m,str) else m[0],True)
        else:
            mat=m if isinstance(m,str) else m[j-1]
            for i in range(n):
                k=(i+1)%n
                face([prev[i],prev[k],ring[k],ring[i]],mat,[(i/n,bot),((i+1)/n,bot),((i+1)/n,f),(i/n,f)],soft)
        prev=ring;bot=f
    if 't' in ends:cap(ring,m if isinstance(m,str) else m[-1])
def rod(a,b,r,n,m,ends='',soft=True):
    a,b=V(a),V(b)
    lathe(a,b-a,[(0,r),((b-a).length,r)],n,m,ends,soft=soft)
def block(center,size,m,omit='',front=None,top=None,rear=None):
    x,y,z=center;w,d,h=[q*.5 for q in size]
    p=[V((x+i*w,y+j*d,z+k*h)) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for tag,ind in zip('frbltu',[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)]):
        if tag not in omit:
            mat={'f':front,'t':top,'b':rear}.get(tag)
            face([p[i] for i in ind],mat or m)
def strip(a,b,width,depth,m,up=Z,half=False):
    # Formed angle iron on the inner bay faces, box-section on the ties.
    d=b-a
    v=d.cross(up).normalized()*depth*.5
    u=v.cross(d).normalized()*width*.5
    p=[a-u-v,a+u-v,a+u+v,a-u+v]
    for j in range(2 if half else 4):
        i=(j+1)%4
        face([p[j],p[i],p[i]+d,p[j]+d],m,[(0,0),(0,1),(1,1),(1,0)])
def foot(i,z):
    a=.52+tau*i/3
    return V((cos(a),sin(a),0))*(.27-.1*z/4.2)+Z*z
def frame():
    global region
    for i in range(3):
        region='tower'
        rod(foot(i,.182),foot(i,4.201),.037,(6,8,10)[tier],'leg')
        block(foot(i,.269),(.154,.153,.052),'iron','u',top='clamp')
        if tier:
            rod(foot(i,.289),foot(i,.42),.052,6,'iron','t')
        for j in range(6):
            z=.4+.62*j
            k=(i+1)%3
            a,b=foot(i,z),foot(k,z)
            region='ties'
            strip(a,b,.046,.034,'clamp',half=False)
            if j<5:
                region='bracing'
                # Opposed diagonal flanges sit either side of the joint plane.
                normal=(a+b-Z*2*z).normalized()
                for sign in (-1,1):
                    l,r=(i,k) if sign>0 else (k,i)
                    p,q=foot(l,z)+normal*sign*.009,foot(r,z+.62)+normal*sign*.009
                    strip(p,q,.018,.027,'brace',normal,half=True)
def stays():
    global region
    for i,(x,y) in enumerate(((.85740,.494975),(-.85740,.494975),(-.00045,-.989955))):
        region='ground anchor'
        block((x,y,.116),(.22508,.22493,.232),'anchor','u',top='sole')
        if tier:
            block((x,y,.238),(.218,.219,.019),'snow','u',top='sole')
        apex=foot(i,3.70)
        root=V((x,y,.234))
        az=pi*(.19 if i==0 else -.23 if i==1 else .071)
        side=V((cos(az),sin(az),0))
        if not tier:
            # An annular forged eye, seen at only a few pixels in Low.
            eye=[root+Z*.026+(side*cos(j*tau/8)+Z*sin(j*tau/8))*.057 for j in range(8)]
            inner=[root+Z*.026+(side*cos(j*tau/8)+Z*sin(j*tau/8))*.024 for j in range(8)]
            for j in range(8):face([eye[j-1],eye[j],inner[j],inner[j-1]],'iron')
        else:
            steps=6 if tier==1 else 8
            N=3
            for j in range(steps+1):
                a=pi*(1.30-j*1.60/steps)
                u=side*cos(a)+Z*sin(a);v=side.cross(Z)
                # The lower ends of the curved shackle bury into the anchor.
                center=root+Z*.025+u*.054
                row=[center+.016*(u*cos(tau*l/N)+v*sin(tau*l/N)) for l in range(N)]
                if j:
                    for l in range(N):face([prev[l-1],prev[l],row[l],row[l-1]],'clamp',uv4,True)
                prev=row
        region='stays'
        a=root+Z*.075
        ray=(apex-a).normalized()
        rod(a,apex,.0138,3+tier,'wire')
        rod(foot(i,3.652),foot(i,3.757),.054,5+int(tier>0),'clamp','t')
        if tier==0:
            lathe(a,ray,[(0,.022),(.381,.031)],5,'sleeve')
        else:
            lathe(a,ray,[(0,.024,0),(.136,.029,.34),(.168,.019,.44),(.194,.035,.49),(.349,.032,.909),(.387,.019,1)],(4 if tier==1 else 5),'sleeve')
        if tier==2:rod(a-ray*.012,a+ray*.035,.032,6,'iron')
        if tier!=1:
            rod(apex-ray*.184,apex-ray*.035,.023,(3 if not tier else 5),'clamp')
def base():
    global region
    region='footing'
    block((0,0,.102),(.84,.84,.204),'wood','u',top='snow')
    # The blanket rolls over the timber and leaves a thin seam below the shoes.
    top=[V((-.385,-.396,.25)),V((.377,-.40,.256)),V((.402,.389,.249)),V((-.398,.395,.244))]
    bottom=[V((-.431,-.432,.181)),V((.431,-.432,.187)),V((.43,.429,.191)),V((-.43,.425,.172))]
    for i in range(4):face([bottom[i-1],bottom[i],top[i],top[i-1]],'snow',uv4,True)
    face(top,'snow',uv4,True)
    region='snow stake'
    p=V((-.68,-.55,0))
    n=(8,12,16)[tier]
    for j,(r,h) in enumerate([(1,0),(.643,.113),(.265,.253)]):
        row=[]
        for k in range(n):
            a=k*tau/n
            t=r*(1+.069*sin(3*a+.7)*j)
            height=h*(1+.1*cos(3*a)+.078*sin(a*5)+.083*cos(a))
            # The left shoulder melts down to expose the original rear eye.
            dx=.63108*t*cos(a)+(.069*j if j else 0)
            if dx<-.072:height*=.26
            if j==1 and dx<0:dx*=.63
            row.append(p+V((dx,.57124*t*sin(a),height)))
        if j:
            for k in range(n):face([prev[k-1],prev[k],row[k],row[k-1]],'snow',uv4,True)
        prev=row
    cap(row,'snow')
    rod(p,p+Z*1.30,.042,6+tier*2,'stake','t')
    if tier==2:
        for z in (.50,.9):rod(p+Z*z,p+Z*(z+.18),.045,5+tier,'dark')
def instruments():
    global region
    region='panel'
    block((.44,-.29,1.8),(.44,.06,.60),'back',front='panel')
    for z in (1.685,1.915):
        strip(foot(2,z),V((.461,-.244,z)),.049,.043,'clamp')
        if tier==2:rod((.419,-.231,z),(.419,-.204,z),.02,6,'iron','t')
    region='cabinet'
    block((-.167,-.321,1.15),(.352,.19,.504),'alloy',front='box')
    strip(foot(1,1.143),V((-.189,-.246,1.143)),.063,.049,'clamp')
    for f in (.62,.748,.876):
        z=.898+.504*f
        # Downward facing caps over three recessed dark slots.
        a=V((-.302,-.416,z+.029));b=a+X*.271
        c=a-Y*.043-Z*.018;d=c+X*.271
        face([c,d,b,a],'alloy')
        if tier:
            face([c-Z*.011,d-Z*.011,d,c],'iron')
            face([c,a,a-Z*.048],'clamp',[(0,0),(1,1),(1,0)])
            face([d,b-Z*.048,b],'clamp',[(0,0),(1,0),(1,1)])
    if tier:
        block((-.167,-.413,1.15),(.369,.027,.512),'alloy','b',front='box')
    if tier==2:
        for z in (.961,1.318):
            block((-.352,-.406,z),(.025,.044,.062),'clamp','r')
def head():
    global region
    region='insulators'
    lathe(Z*4.173,Z,[(0,.118),(.255,.118),(.265,.033),(.679,.033)],6,'dark','t')
    for i in range(3):
        z=4.15+i*.129
        r=.284-.004*i
        profile=[(0,r-.019),(.014,r),(.061,r-.006),(.086,r-.067)]
        if tier==0:profile=[(0,r),(.063,r-.009),(.087,r-.084)]
        if tier==2:profile.insert(-1,(.076,r-.024))
        lathe(Z*z,Z,profile,(9,10,12)[tier],'ceramic','bt',pi*.5)
    region='vane'
    vec=V((.903,-.429,0));right=Z.cross(vec)
    rod(Z*4.616-vec*.029,Z*4.616+vec*.46,.017,4+tier,'clamp','t')
    coords=[(.225,4.57),(.448,4.515),(.448,4.739),(.225,4.667)]
    front=[vec*u+Z*z-right*.01 for u,z in coords]
    rear=[p+right*.02 for p in front]
    face(front,'vane')
    face(rear[::-1],'vane',uv4[::-1])
    for i in range(4):face([front[i],front[i-1],rear[i-1],rear[i]],'vane')
    if tier:rod((0,0,4.58),(0,0,4.654),.048,5+tier,'clamp','t')
    region='cup rotor'
    hub=Z*(4.89406-.078)
    lathe(hub,Z,[(-.043,.05),(.029,.057),(.063,.03)],6+tier,'iron','t')
    for i in range(3):
        a=.293+tau*i/3
        radial=V((cos(a),sin(a),0))
        wind=Z.cross(radial)
        end=hub+radial*.344
        rod(hub,end-radial*.068-wind*.019,.015,3+tier,'clamp')
        # The bowls face tangentially, all opening into the same rotation.
        n=(8,8,10)[tier]
        ringcount=(2,3,4)[tier]
        pole=end-wind*.078
        for j in range(1,ringcount+1):
            angle=j*pi*.5/ringcount
            center=end-wind*(.078*cos(angle))
            row=[center+.078*sin(angle)*(Z*cos(tau*k/n)+radial*sin(tau*k/n)) for k in range(n)]
            for k in range(n):
                if j==1:face([pole,row[k],row[k-1]],'cup',[(.5,0),(1,.55),(0,.55)],True)
                else:face([prev[k-1],prev[k],row[k],row[k-1]],'cup',[(0,(j-1)/ringcount),(1,(j-1)/ringcount),(1,j/ringcount),(0,j/ringcount)],True)
            prev=row
        if tier:
            lip=[end+(q-end)*.85 for q in row]
            for k in range(n):face([row[k-1],row[k],lip[k],lip[k-1]],'clamp')
def save(name):
    count=sum(budget.values())
    limit=int(SPEC['cap']*(1+.5*tier))
    print(name,'MEASURE',count,limit,dict(budget),flush=True)
    assert count<=limit
    for key,fn in (('lo',min),('hi',max)):
        vals=list(map(fn,zip(*verts)))
        assert max(abs(x-y) for x,y in zip(vals,SPEC[key]))<.001,(vals,SPEC[key])
    me=bpy.data.meshes.new('Alpine met station')
    me.from_pydata(list(verts),[],faces)
    assert not me.validate(verbose=True)
    m=bpy.data.materials.new('Meteorology | galvanized steel and ceramic')
    m.use_nodes=True;m.use_backface_culling=False
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.617;bs.inputs['Specular IOR Level'].default_value=.27
    tex=m.node_tree.nodes.new('ShaderNodeTexImage');tex.location=(-425,265)
    tex.image=bpy.data.images.load(str(TMP/'weather.jpg'));tex.image.pack()
    m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    me.materials.append(m)
    uv=me.uv_layers.new(name='Instrument finishes')
    uv.data.foreach_set('uv',texcoords)
    for p,s in zip(me.polygons,smoothing):p.use_smooth=s
    me.update();me.calc_loop_triangles();assert len(me.loop_triangles)==count
    ob=bpy.data.objects.new('Mast | 023',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_image_format='AUTO',
                              use_selection=True,export_yup=True,export_animations=False)
for name in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    verts={};faces=[];smoothing=[];texcoords=[];budget=Counter()
    tier=['023','023-medium','023-high'].index(name)
    base();frame();stays();instruments();head()
    save(name)
