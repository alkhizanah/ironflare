"""Larix decidua. Measured scaffold plus attached whips and tapering lateral forks."""
from pathlib import Path
import bpy,sys,os,math,random,json
from math import pi,tau,sin,cos
from mathutils import Vector as V
from collections import Counter
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
TMP=Path(os.environ['TMPDIR'])/'larch_asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['019']
UP=V((0,0,1))
# Centreline and radius. The lower tree keeps the existing game pivot (10 cm
# east of origin). The mature bend gradually gives way to a short leader.
stem=[
 (.106,.003,0,.188),(.106,.003,.065,.173),(.110,.005,.153,.138),
 (.106,.014,.315,.109),(.108,.014,.541,.100),(.102,.008,1.13,.094),
 (.089,.015,1.61,.090),(.054,.004,2.32,.085),(.042,-.009,2.86,.079),
 (.044,-.013,3.21,.077),(.070,.006,3.79,.068),(.091,.029,4.32,.057),
 (.141,.047,4.84,.051),(.225,.068,5.20,.046),(.406,.057,5.56,.039),
 (.535,.032,5.96,.032),(.635,.054,6.26,.024),(.697,.04,6.54,.016),
 (.716,.052,6.79,.011),(.722,.054,7.028,.003)]
# In elevation: branch collar height; tip xyz; signed bow of the centreline.
# Explicitly stagger the collars where two distinct limbs meet a shared tier.
arms=[
 (3.19,-1.38,-.61,2.59,.12),(3.38,.86,.56,3.04,-.036),
 (3.52,-.44,1.04,3.23,.102),(3.65,-.73,-.85,3.40,.04),
 (3.74,1.21,-1.09,3.35,.066),(3.91,2.08,.16,3.65,-.063),
 (4.06,-1.07,.81,3.86,.109),(4.13,.33,1.55,3.82,.124),
 (4.26,-.77,-1.46,4.04,.139),(4.34,.84,-.87,4.18,-.029),
 (4.50,-1.29,-.25,4.79,-.057),(4.55,2.10,.32,4.46,-.182),
 (4.62,-.54,1.23,4.82,.084),(4.71,.12,-1.18,4.61,.153),
 (4.87,1.05,-1.33,4.80,-.04),(4.95,-.83,.41,5.04,.083),
 (5.04,.36,1.28,4.88,.114),(5.15,-.65,-.94,5.28,-.071),
 (5.23,1.39,.03,5.36,-.135),(5.30,-.68,.06,5.82,-.034),
 (5.38,1.03,.94,5.54,.068),(5.49,.32,-.89,5.73,-.087),
 (5.65,-.15,.77,5.86,.044),(5.75,1.21,-.33,5.74,-.096),
 (5.84,-.04,-.57,5.92,.023),(5.99,1.52,.28,6.14,-.052),
 (6.06,-.21,.05,6.28,.017),(6.13,.68,-.64,6.41,-.048),
 (6.22,.46,.72,6.52,.026),(6.34,1.27,-.15,6.58,-.068),
 (6.44,.17,-.18,6.75,.006),(6.52,.99,.41,6.77,.025),
 (6.63,.43,.32,6.94,-.035),(6.71,.97,-.22,6.91,-.023)]
def along(path,t):
    q=t*(len(path)-1)
    j=max(0,min(len(path)-2,int(q)))
    return path[j].lerp(path[j+1],q-j)
def bole(z):
    for a,b in zip(stem,stem[1:]):
        if a[2]<=z<=b[2]:
            t=(z-a[2])/(b[2]-a[2])
            return V(a[:3]).lerp(V(b[:3]),t),a[3]*(1-t)+b[3]*t
    raise ValueError(z)
def face(indices,uv):
    faces.append(indices)
    coords.extend([(u/2048,1-v/1024) for u,v in uv])
    budget[stage]+=len(indices)-2
def tube(path,radii,sides,trunk=False,cap=False):
    start=len(verts)
    for j,(p,r) in enumerate(zip(path,radii)):
        tangent=(path[min(j+1,len(path)-1)]-path[max(0,j-1)]).normalized()
        if not j:
            axis=V((1,0,0)) if abs(tangent.z)>.83 else UP
        side=tangent.cross(axis).normalized()
        axis=side.cross(tangent).normalized()
        for k in range(sides):
            a=tau*k/sides
            offset=axis*cos(a)+side*sin(a)
            radius=r
            if trunk:
                flare=max(0,1-p.z/.381)
                radius*=1+.034*sin(5.13*a+2.2*p.z)+.028*cos(1.99*a-p.z)+flare*(.406*cos(5*a+.91)+.113*cos(3*a-.36))
            v=p+offset*radius
            if trunk and not j:v.z=0
            verts.append(v)
        if not j:continue
        # All branches use a smaller warm grey swatch than the trunk.
        if trunk:
            i=0 if j<=9 else 9 if j<=14 else 14
            scale=310 if i==0 else 350 if i==9 else 510
            v0=(1017 if i==0 else 856)-(path[j-1].z-path[i].z)*scale
            v1=v0-(path[j].z-path[j-1].z)*scale
            u,w=6,383
        else:
            v0=1009-990*(j-1)/(len(path)-1)
            v1=1009-990*j/(len(path)-1)
            u,w=400,106
        base=start+(j-1)*sides
        for k in range(sides):
            a=base+k;b=base+(k+1)%sides
            l=u+k*w/sides;r=l+w/sides
            face((a,b,b+sides,a+sides),[(l,v0),(r,v0),(r,v1),(l,v1)])
    if cap:
        idx=len(verts)-sides
        face(tuple(range(idx,idx+sides)),[(451+36*cos(tau*j/sides),112-36*sin(tau*j/sides)) for j in range(sides)])
def shank():
    global stage
    stage='fluted trunk'
    tube([V(q[:3]) for q in stem],[q[3] for q in stem],(12,14,18)[tier],True)
    # Five blunt flutes enter the soil, continuously fused into the stem.
    stage='buttresses'
    for j in range(5):
        a=j*tau/5-.57
        ray=V((cos(a),sin(a),0));side=UP.cross(ray)
        for k,(z,t,r) in enumerate(((0,.293+.024*sin(j*2),.083),(.116,.195,.068),(.408,.095,.024))):
            p=bole(z)[0]+ray*t
            pts=[p+side*r-ray*r,p+ray*r*.37,p-side*r-ray*r,p-ray*(t-.054)]
            idx=len(verts);verts.extend(pts)
            if k:
                for i in (0,1,2,3):
                    if k==2 and i>1:continue
                    ax=idx+i;bx=idx+(i+1)%4;u=18+63*j+i*11
                    face((ax-4,ax,bx,bx-4),[(u,1015-(k-1)*83),(u,1015-k*83),(u+11,1015-k*83),(u+11,1015-(k-1)*83)])
    stage='scars'
    for z,a,s in [(1.90,3.88,.93),(2.49,-.55,.65),(2.79,3.43,.55),(2.94,-1.35,.49),(2.18,1.71,.65),(3.05,.45,.74)]:
        p,r=bole(z)
        d=V((cos(a),sin(a),.3))
        tube([p+d*r*.61,p+d*(r+.039*s)],[.047*s,.031*s],4+tier,False,True)

def shoot(p,d,width,roll,slot,n=1):
    global stage
    stage='needle sprays'
    # The rachis at u=.5 starts on the centreline of its parent. Restrict
    # transparent area at the twig base on segmented sprays.
    direction=d.normalized()
    edge=direction.cross(UP if abs(direction.z)<.97 else V((1,0,0))).normalized()
    edge=edge*cos(roll)+direction.cross(edge)*sin(roll)
    normal=direction.cross(edge)
    u=512+384*(slot%4)+192;v=512*(slot//4)
    root=p-d*.012
    d*=1.152; width*=1.079
    for i in range(n+1):
        t=i/n
        mid=root+d*t+normal*width*.062*sin(pi*t)
        span=1 if n==1 else (.19 if i==0 else .86 if i==n else .999)
        axis=(edge*cos(t*.194)+normal*sin(t*.194))*width*.5*span
        k=len(verts)
        verts.extend((mid-axis,mid+axis))
        row=((u-190*span,v+506-504*t),(u+190*span,v+506-504*t))
        if i:
            face((k-2,k-1,k+1,k),(prev[0],prev[1],row[1],row[0]))
        prev=row

def limb(i,arm):
    global stage
    ran=random.Random(1341+i*11)
    u=ran.uniform
    z,x,y,h,bow=arm
    root,r=bole(z)
    tip=V((x,y,h))
    ray=tip-root
    L=ray.length
    forward=V((ray.x,ray.y,0)).normalized()
    side=UP.cross(forward)
    crown=max(0,(z-4.3)/2.62)
    profile=[]
    for j in range(7):
        t=j/6
        hump=4*(1-t)*t
        arc=bow*hump+.067*L*sin(2*pi*t)*(1-crown)
        point=root+ray*t+UP*(arc+hump*u(-.034,.034))+side*hump*(u(-.051,.051)+.05*sin(i))
        profile.append(point)
    stage='lateral wood'
    ids=[0,1,3,5,6] if tier==0 else list(range(7))
    path=[profile[q] for q in ids]
    radius=min(.61*r,.018+.015*L)
    tube(path,[radius*(1-j/6)**1.23+.004 for j in ids],(4 if i<12 else 3) if tier==0 else (3 if tier==1 and i>=25 else 3+tier))
    # Older whips hang below their parent. Young shoots reach for skylight.
    count=round(5+L*3.95)
    for j in range(count):
        loc=.178+.75*(j+u(-.19,.19))/count
        p=along(path,loc)
        sign=(-1 if (i+j)%2 else 1)
        elevated=j%4==2 or j%7==0
        lift=(u(.26,.83) if elevated else u(-1.32,-.29))+.63*crown
        if j%3==0:
            lift=lift*.42-.41+.57*crown
        direction=(forward*u(.69,1.18)+side*(sign*u(.35,1.06))+UP*lift).normalized()
        length=min(.56,.175+.236*L)*u(.70,1.12)*(1-.25*loc)
        # Broad lower side forks support two short needle shoots.
        if j%4==1:
            stage='twig forks'
            end=p+direction*length*.54
            tube([p,end],[radius*(1-loc)*.49+.006,.0045],3+tier)
            shoot(p.lerp(end,.7),direction*length*.77,length*.51,u(-1.45,1.45),ran.randint(1,5),1+tier)
            p=end
            direction=(direction+side*(-sign*.91)+UP*u(-.71,.21)).normalized()
            length*=.59
        slot=max(0,min(7,round(u(0,3.7)+loc*1.32+crown*2.51+(.44 if elevated else 0))))
        shoot(p,direction*length,length*u(.55,.83),u(-1.62,1.62),slot,1+(tier if j%2==0 else 0))
    # Longer older boughs have a lateral extension carrying a second fan.
    if i in (0,5,10,11):
        p=along(path,.40 if i==0 else .52)
        off=V((-1.32,-.22,2.92)) if i==0 else tip-forward*.23+side*(.34 if i%2 else -.31)-UP*.09
        fork=[p,p.lerp(off,.49)+UP*.054,off]
        stage='twig forks'
        tube(fork,[.023,.013,.004],3)
        for j in range(9):
            origin=along(fork,.125+.097*j)
            vector=forward*.77+side*(.39*(-1)**j)+UP*(.271 if j%3==1 else -.56)
            shoot(origin,vector*(.271+.0565*sin(9*j)),.183,j*1.21,2+(i+j)%4,1)
    if i in (0,5,10,11,18,19,23,25,26,29,30,32):
        for j in range(1 if not tier else (2 if tier==1 else 3)):
            p=along(path,.61+j*.105)
            vector=forward*.83+side*(-.23 if j%2 else .31)+UP*(-.57+.52*crown)
            shoot(p,vector*min(L*.52,.45),min(.196,L*.24),i*.82+j*1.4,3+j%4)
    # A terminal pair grows along the last internode, still exposing the
    # taper of the preceding segment in profile.
    for j in (0,1):
        vec=(tip-path[-2]).normalized()
        size=min(.405,L*.276)
        shoot(tip-vec*min(size*.92,(tip-path[-2]).length*.99),vec*size*.91,size*.467,j*1.49-.42,min(7,4+int(2*crown)+j),1+tier)

def material():
    m=bpy.data.materials.new('Larix | summer spurs and scaly bark')
    m.use_nodes=True;m.use_backface_culling=False
    nt=m.node_tree
    bs=nt.nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=.82
    bs.inputs['Specular IOR Level'].default_value=.12
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.location=(-610,310)
    tex.image=bpy.data.images.load(str(TMP/'Larix.png'));tex.image.pack()
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    cut=nt.nodes.new('ShaderNodeMath');cut.operation='GREATER_THAN'
    cut.location=(-280,-140);cut.inputs[1].default_value=.39
    nt.links.new(tex.outputs['Alpha'],cut.inputs[0])
    nt.links.new(cut.outputs[0],bs.inputs['Alpha'])
    return m

def save(key):
    shank()
    for i,arm in enumerate(arms):limb(i,arm)
    for i in range(8):
        z=6.604+.049*i
        p,_=bole(z)
        ray=V((.113*cos(i*2.4),.113*sin(i*2.4),.185-.012*(i%2)))
        shoot(p,ray,.128,i*.82,6+i%2,tier+1)
    count=sum(budget.values())
    print(key,'TRIS',count,dict(budget),flush=True)
    assert count<=SPEC['cap']*(1+tier*.5)
    a=V(map(min,zip(*verts)));b=V(map(max,zip(*verts)))
    lo,hi=map(V,(SPEC['lo'],SPEC['hi']))
    print('RAW BOUNDS',a,b,flush=True)
    def fit(p):
        # Preserve stem pivot whilst fitting outlying tips to the game box.
        xy=[p[k]*((hi[k]/b[k]) if p[k]>0 else (lo[k]/a[k])) for k in (0,1)]
        return (*xy,(p.z-a.z)/(b.z-a.z)*hi.z)
    me=bpy.data.meshes.new('Larix decidua')
    me.from_pydata([fit(p) for p in verts],[],faces)
    assert not me.validate(verbose=True)
    me.materials.append(material())
    uv=me.uv_layers.new(name='Scale plates and spurs')
    uv.data.foreach_set('uv',[t for q in coords for t in q])
    for poly in me.polygons:poly.use_smooth=True
    me.update();me.calc_loop_triangles()
    assert len(me.loop_triangles)==count
    ob=bpy.data.objects.new('Young larch',me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',
                              use_selection=True,export_yup=True,export_animations=False)
for key in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    verts=[];faces=[];coords=[];budget=Counter()
    tier=['019','019-medium','019-high'].index(key)
    save(key)
