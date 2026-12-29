"""019 alpine European larch. Prepare with needles.py, then run in Blender
with -- 019 019-medium 019-high. Geometry is in the original tree's axes."""
from pathlib import Path
from math import sin,cos,pi,exp,atan2
from random import Random
import sys,json,struct
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'kit'))
import dfkit as K
TEMP=Path.home()/'ssd/tmp/larch_dfkit'
OUT=Path.home()/'ssd/ironflare/rebuild323/dfkit'
SPEC=json.loads((OUT.parent/'spec.json').read_text())['019']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))

# Trunk survey. Keep the old foot pivot and the bend toward the light.
# x, y, elevation and clear stem radius at each station.
TRUNK=[
 (.112,.048,.000,.222),(.110,.053,.079,.169),(.102,.058,.228,.117),
 (.105,.049,.449,.10),(.112,.045,.803,.095),(.092,.026,1.373,.092),
 (.073,.009,1.951,.086),(.055,-.024,2.611,.081),
 (.049,-.046,3.211,.079),(.069,-.064,3.664,.073),
 (.079,-.038,4.021,.067),(.086,.005,4.473,.059),
 (.159,.019,4.792,.054),(.225,.052,5.117,.048),
 (.349,.081,5.432,.04),(.509,.073,5.799,.034),
 (.589,.056,6.068,.029),(.658,.031,6.352,.023),
 (.733,.006,6.629,.013),(.769,-.016,6.861,.007),(.753,-.019,7.169,.002)]

# Height at the collar, terminal xyz, vertical sweep, lateral bend.
# The scaffold is laid out by eye, with separate landmarks in both elevations.
BOUGHS=[
 (3.23,-1.445,.672,2.47, .083, .056),
 (3.49,.727,1.026,2.99,-.093, .012),
 (3.76,-.467,-1.129,3.317,-.018,-.101),
 (3.842,1.942,-.293,3.752,-.216, .093),
 (3.928,-1.185,.522,3.703,-.179, .116),
 (4.077,.216,1.57,3.645,-.11,-.105),
 (4.168,.777,-1.41,3.462,-.203,.073),
 (4.304,-.675,.882,4.076,-.116,-.135),
 (4.366,-1.423,-.296,4.792,-.173,.055),
 (4.511,2.143,.255,4.492,-.265,.129),
 (4.599,-.416,-1.5,4.813,-.116,.19),
 (4.702,1.006,1.502,4.655,-.191,-.09),
 (4.841,-.621,.855,4.951,-.15,-.133),
 (5.004,-.839,-.708,5.227,-.148,.058),
 (5.173,1.399,-.674,5.189,-.094,.144),
 (5.304,-.711,.344,5.849,-.067,-.083),
 (5.362,.207,1.315,5.573,-.112,-.148),
 (5.516,.528,-1.214,5.751,-.129,.102),
 (5.625,1.274,.682,5.687,-.114,.088),
 (5.767,-.214,-.302,6.271,-.057,.053),
 (5.897,1.566,-.209,6.136,-.092,.034),
 (5.948,.273,.941,6.282,-.07,-.102),
 (6.118,.508,-.701,6.45,-.081,-.06),
 (6.233,1.253,.414,6.582,-.051,.085),
 (6.292,.185,.173,6.759,-.037,.024),
 (6.441,1.08,-.515,6.813,-.049,-.05),
 (6.516,.407,-.355,6.966,-.034,.036),
 (6.65,.759,.422,6.958,-.035,.024),
 (6.73,.991,-.038,6.968,-.024,.012),
]


def face(pts,uv,material=0,smooth=True):
    parts.append((pts,uv,material,smooth))


def collar(z):
    for a,b in zip(TRUNK,TRUNK[1:]):
        if a[2]<=z<=b[2]:
            t=(z-a[2])/(b[2]-a[2])
            return V(a[:3]).lerp(V(b[:3]),t),a[3]+(b[3]-a[3])*t
    raise ValueError(z)


def stem(path,radii,sides,is_trunk=False,end=False):
    """Bend the rings of a DFKit lathe by parallel transport along a
    tapering path, retaining the radial seam and a continuous bark UV."""
    ds=[(v-u).normalized() for u,v in zip(path,path[1:])]
    ts=ds[:1]+[(a+b).normalized() for a,b in zip(ds,ds[1:])]+ds[-1:]
    if is_trunk:ts[0]=Z
    stations=[0.]
    for a,b in zip(path,path[1:]):stations.append(stations[-1]+(b-a).length)
    blank=K.lathe('Bent stock',list(zip(radii,stations)),sides)
    me=blank.data
    tangent=ts[0]
    normal=X if abs(tangent.x)<.87 else Y
    normal=(normal-tangent*normal.dot(tangent)).normalized()
    phase=.57*sin(path[-1].z*37.0)
    rings=[]
    for j,(p,t) in enumerate(zip(path,ts)):
        if j:normal=ts[j-1].rotation_difference(t)@normal
        cross=t.cross(normal)
        ring=[]
        for k in range(sides):
            v=me.vertices[j*sides+k].co
            a=atan2(v.y,v.x)
            # The buttress flutes die into the stem within 40 cm.
            if is_trunk:
                lobe=max(0,cos(5*a+.284+.25*p.z))**1.04
                f=1+(.5*lobe-.066)*exp(-p.z*6.5)+.038*sin(a*3+p.z*2.42)+.017*sin(a*7+p.z*11)
            else:f=1+.047*sin(3*a+p.z*8.6)
            ring.append(p+(normal*v.x+cross*v.y)*f)
        rings.append(ring)
    bpy.data.objects.remove(blank,do_unlink=True)
    bpy.data.meshes.remove(me)
    start=.0 if is_trunk else .16+.12*phase
    scale=.995 if is_trunk else min(.63,.055+stations[-1]*.29)
    du=1. if is_trunk else min(.73,2*pi*radii[0]*1.45+.104)
    off=.5*(1-du)*(1+phase)
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        low=start+scale*stations[j]/stations[-1]
        high=start+scale*stations[j+1]/stations[-1]
        for k in range(sides):
            n=(k+1)%sides
            u=off+du*k/sides;v=off+du*(k+1)/sides
            face([a[k],a[n],b[n],b[k]],[(u,low),(v,low),(v,high),(u,high)])
    if is_trunk or end:
        for i in ((0,-1) if is_trunk else (-1,)):
            order=list(range(sides))
            if i==0:order.reverse()
            face([rings[i][j] for j in order],[(.5+.14*cos(2*pi*k/sides),.5+.14*sin(2*pi*k/sides)) for k in order],0,False)


def frond(a,b,wide,roll,droop,key,twist=.3,subdivide=False):
    """Map a rosette spray along its rachis, bending and twisting the thin
    shoots away from the woody arc to open up the underside of the crown."""
    direction=(b-a).normalized()
    axis=Z.cross(direction)
    if axis.length<.06:axis=X
    axis.normalize()
    cross=direction.cross(axis)
    row0=key//3;column=key%3
    stations=[0.,.52,1.]
    if tier and subdivide:stations=[0.,.31,.689,1.]
    strips=[]
    for j,t in enumerate(stations):
        angle=roll+twist*(t-.5)
        side=axis*cos(angle)+cross*sin(angle)
        center=a.lerp(b,t)-Z*(4*t*(1-t)*droop)
        extent=(.89 if j==0 else (.44 if j==len(stations)-1 else 1.))
        strip=[]
        for s in (-1,1):
            p=center+side*(.5*wide*s*extent)
            uv=((column+.5+.497*s*extent)/3,(1-row0+.006+t*.99)/2)
            strip.append((p,uv))
        strips.append(strip)
    for a,b in zip(strips,strips[1:]):
        pts,uv=zip(a[0],a[1],b[1],b[0])
        face(pts,uv,1)


def lateral(index,record):
    z,x,y,h,sag,flex=record
    a,r=collar(z);b=V((x,y,h))
    d=V((x-a.x,y-a.y,0)).normalized();side=Z.cross(d)
    span=(b-a).length
    lush=min(1.,span/1.22)
    rng=Random(36519+index);u=rng.uniform
    def center(t):
        # A short elevated collar merges into a pendulous older branch.
        return (a.lerp(b,t)+Z*(sag*sin(pi*t)+(.079*lush)*sin(pi*min(1,t/.37)))+
                side*(flex*sin(pi*t)+.032*lush*sin(pi*t*4.1)))
    n=[4,5,6][tier] if span>.91 else [3,4,5][tier]
    knots=([0,.154,.40,.653,.911] if n==4 else [0,.16,.47,.68,.87,.93] if n==5 else
           [0,.134,.281,.445,.668,.798,.923] if n==6 else [0,.213,.59,.905])
    points=[center(t) for t in knots]
    def point(t):
        for j,(t0,t1) in enumerate(zip(knots,knots[1:])):
            if t0<=t<=t1:return points[j].lerp(points[j+1],(t-t0)/(t1-t0))
        return center(t)
    radius=min(.039,.54*r,.015+.013*span)
    rs=[radius*(1-t)**.93*(1.27 if not t else 1)+.001 for t in knots]
    sides=(4 if span>1.22 else 3)+tier
    stem(points,rs,sides)
    # Separate shoots alternate across each primary. The first ones are
    # partly bare so the branch junctions show through the crown.
    count=4+int(span*2.19)
    for j in range(count):
        s=-1 if (index+j)%2 else 1
        t=.22+.645*(j+u(-.24,.24))/count
        start=point(t)
        reach=(.354+.222*lush)*u(.795,1.246)*min(1.,span/.79)
        if index==0:reach*=.93
        if z>6.34:reach*=.727
        rise=u(-.76,.57)+.24*(z-4.62)+.18*t
        if index==0:rise=u(-.84,.23)
        orient=(d*u(.43,.89)+side*s*u(.39,.9)+Z*rise).normalized()
        tip=start+orient*reach
        label=rng.randrange(3)+(3 if u(0,1)<.21+.35*t+.14*(z-5.2) else 0)
        width=reach*u(.52,.705)
        roll=u(-1.32,1.32)
        droop=reach*u(.025,.148)*min(1.,1.7-lush)
        got_fork=(j in (0,2,3) and span>.82) or (j==1 and span<=.82)
        if got_fork and (tier or j!=3 or index%4==0):
            mid=start.lerp(tip,.41)-Z*droop*.965
            fork_end=start.lerp(tip,.78)-Z*droop*.69
            curve=[start,mid,fork_end]
            r0=.365*radius*(1-t*.71)
            if not tier:stem(curve[:2],[r0,r0*.52],3)
            else:stem(curve,[r0,r0*.54,.0017],3+(tier==2))
            if tier==2 and span>.8:
                frond(mid,mid+orient*reach*.47-side*(.122*s)-Z*.091,width*.51,roll+1.11,.027,label)
        frond(start,tip,width,roll,droop,label,u(-.75,.749),got_fork)
    # A continuous mantle of pendulous short shoots bridges the middle of
    # each bough. These occupy different planes from the terminal spray.
    inner=.218 if index else .296
    bend=point(.806)-point(inner)
    frond(point(inner),point(.806),.369*bend.length,.98*sin(index),.013 if index else -.043,index%3,.43,True)
    for j in range(2 if span>.83 else 1):
        t=.426+.257*j
        p=point(t)
        n=(d*.67+side*(-1)**(index+j)*u(.21,.64)-Z*(.81-.103*(z-4))).normalized()
        L=u(.32,.573)*(.31+.69*lush)
        frond(p,p+n*L,L*.537,1.11*(-1)**j,L*.06,(index+j)%3,.5)
    if index in (0,3,4,8,9,15,20):
        # The longest branches carry a second, finer tier of hanging
        # shoots. Their tips bend back toward the tree under gravity.
        for j in range(4):
            p=point(.306+.148*j)
            along=side*(-1)**(index+j)
            drop=(.33+.07*cos(j*4+index))*(.84 if index==0 else 1.)
            n=p+d*(.132+.032*j)+along*.086-Z*drop
            frond(p,n,.18+.048*sin(j+index),1.11-j*.784,.022,(j+index)%3,.25)
    # Model the continuation of the terminal leader instead of enclosing
    # the end of each bough in a dense clump.
    for j in range(2):
        start=point(.595+j*.103)
        reach=(b-start).length
        delta=side*(.039*span*j)+Z*(.054*j*lush)
        frond(start,b+delta,reach*(.595-.068*j),.31+1.354*j+u(-.22,.22),
              reach*.044,3+rng.randrange(3),u(-.42,.42),True)


def tree():
    stem([V(p[:3]) for p in TRUNK],[p[3] for p in TRUNK],[12,16,22][tier],True)
    for j,(h,az) in enumerate([(1.913,-1.88),(2.521,-.442),(2.807,3.54),(2.976,.845),(3.912,-1.103),(4.97,.322)]):
        p,r=collar(h)
        d=V((cos(az),sin(az),0.))
        stem([p+d*r*.63,p+d*r*1.11+Z*.017,p+d*r*1.26+Z*.03],[.037,.024,.021],5+tier,end=True)
    for k,branch in enumerate(BOUGHS):lateral(k,branch)
    for k in range(2):
        frond(collar(6.732)[0],V((.755,-.02,7.231)),.172,k*pi/2,.0,4+k,.11,True)


def material(name,filename,foliage):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    p=nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value=.75 if foliage else .91
    p.inputs['Specular IOR Level'].default_value=.14 if foliage else .23
    tex=nt.nodes.new('ShaderNodeTexImage');tex.location=(-769,330)
    tex.image=bpy.data.images.load(str(TEMP/filename));tex.image.pack()
    nt.links.new(tex.outputs['Color'],p.inputs['Base Color'])
    if foliage:
        mat.use_backface_culling=False
        clip=nt.nodes.new('ShaderNodeMath')
        clip.operation='GREATER_THAN';clip.inputs[1].default_value=.325
        clip.location=(-442,71)
        nt.links.new(tex.outputs['Alpha'],clip.inputs[0])
        nt.links.new(clip.outputs[0],p.inputs['Alpha'])
    else:
        bump=nt.nodes.new('ShaderNodeBump');bump.location=(-317,-117)
        bump.inputs['Distance'].default_value=.009
        bump.inputs['Strength'].default_value=.59
        nt.links.new(tex.outputs['Color'],bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return mat


def assemble(name):
    verts=[];index={};faces=[]
    for points,uv,slot,_ in parts:
        f=[]
        for v,t in zip(points,uv):
            key=tuple(round(c,6) for c in v)+(slot,)
            if key not in index:index[key]=len(verts);verts.append(v.copy())
            f.append(index[key])
        faces.append(f)
    # Calibrate horizontal spread around the measured trunk foot. Maintain
    # the same anchor on all LODs even when secondary branch tips vary.
    org=TRUNK[0][:3]
    print('PRE',list(map(min,zip(*verts))),list(map(max,zip(*verts))))
    for i,(lo,hi) in enumerate(zip(SPEC['lo'],SPEC['hi'])):
        a,b=min(v[i] for v in verts),max(v[i] for v in verts)
        for v in verts:
            c=org[i]
            v[i]=c+(v[i]-c)*((hi-c)/(b-c) if v[i]>=c else (lo-c)/(a-c))
    print('POST',list(map(min,zip(*verts))),list(map(max,zip(*verts))))
    me=bpy.data.meshes.new('Larix decidua')
    me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(SPEC['asset'],me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    cap=int(SPEC['cap']*(1+tier*.5))
    ob['lpm_budget']=cap
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print(name,stats,'needle triangles',sum(len(f)-2 for f,_,s,_ in parts if s),flush=True)
    assert stats['tris']<=cap
    assert not me.validate(verbose=True)
    me.materials.append(material('Larch • scaly bark','scales.jpg',False))
    me.materials.append(material('Larch • short shoots','rosettes.png',True))
    uv=me.uv_layers.new(name='Radial bark and sprays')
    for poly,(_,mapping,slot,smooth) in zip(me.polygons,parts):
        poly.use_smooth=smooth;poly.material_index=slot
        for li,t in zip(poly.loop_indices,mapping):uv.data[li].uv=t
    OUT.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
    glb=OUT/(name+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',export_image_format='AUTO',
                              export_animations=False,export_yup=True)
    blob=glb.read_bytes();l=struct.unpack_from('<I',blob,12)[0]
    doc=json.loads(blob[20:20+l])
    bark,leaf=doc['materials']
    assert bark.get('alphaMode','OPAQUE')=='OPAQUE'
    print('MASK',leaf.get('alphaMode'),leaf.get('alphaCutoff'),leaf.get('doubleSided'))
    assert leaf['alphaMode']=='MASK' and leaf['doubleSided'] and abs(leaf['alphaCutoff']-.325)<.0001


if __name__=='__main__':
    for name in sys.argv[sys.argv.index('--')+1:]:
        tier=['019','019-medium','019-high'].index(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory=str(TEMP)
        parts=[]
        tree()
        assemble(name)
