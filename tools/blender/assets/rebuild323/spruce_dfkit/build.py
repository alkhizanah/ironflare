"""036 Norway spruce. Prepare with sprays.py, then run in Blender
with -- 036 036-medium 036-high. Geometry is in the original tree's axes."""
from pathlib import Path
from math import sin,cos,pi,exp,atan2
from random import Random
import sys,json,struct
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'kit'))
import dfkit as K
TEMP=Path.home()/'ssd/tmp/spruce_dfkit'
OUT=Path.home()/'ssd/ironflare/rebuild323/dfkit'
SPEC=json.loads((OUT.parent/'spec.json').read_text())['036']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))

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
                f=1+(.25*lobe-.046)*exp(-p.z*6.5)+.038*sin(a*3+p.z*2.42)+.017*sin(a*7+p.z*11)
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
        for i in (0,-1):
            order=list(range(sides))
            if i==0:order.reverse()
            face([rings[i][j] for j in order],[(.5+.14*cos(2*pi*k/sides),.5+.14*sin(2*pi*k/sides)) for k in order],0,False)


def uv(key,s,t):
    return ((key%3+.5+.498*s)/3,(2-key//3+.006+t*.99)/3)


def loft(key,rails):
    for a,b in zip(rails,rails[1:]):
        for k in range(len(a)-1):
            pt,chart=zip(a[k],a[k+1],b[k+1],b[k])
            face(pt,chart,1)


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
    me=bpy.data.meshes.new('Mountain spruce')
    me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(SPEC['asset'],me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    cap=int(SPEC['cap']*(1+tier*.5))
    ob['lpm_budget']=cap
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print(name,stats,'needle triangles',sum(len(f)-2 for f,_,s,_ in parts if s),flush=True)
    if '--measure' in sys.argv:return
    assert stats['tris']<=cap
    assert not me.validate(verbose=True)
    me.materials.append(material('Spruce • trunk','scales.jpg',False))
    me.materials.append(material('Spruce • snow and needles','sprays.png',True))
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


# Straight base through the lower whorls, crooked leader. Stations and terminal
# points are in game metres, including the stem's offset from the pivot.
TRUNK=[
 (-.294,.167,0,.118),(-.294,.168,.16,.114),(-.287,.174,.72,.105),
 (-.289,.173,1.28,.096),(-.286,.168,1.92,.087),(-.301,.151,2.53,.076),
 (-.303,.134,3.09,.061),(-.288,.164,3.68,.049),(-.271,.18,4.09,.039),
 (-.222,.211,4.57,.032),(-.14,.17,4.97,.026),(-.062,.112,5.34,.02),
 (.010,.061,5.64,.016),(.116,-.037,5.85,.012),(.143,-.098,6.03384,.006)]
# Collar, tip, arch, proportion carrying powder.
BOUGHS=[
 (.87,-1.77,-.76,.192,.109,.22),(.93,.99,1.36,.224,.159,.4),
 (.98,.29,-1.59,.211,.171,.65),(1.02,-1.41,1.44,.18,.207,.23),
 (1.09,1.41,-.35,.148,.14,.2),(1.18,-2.095,.51,.36,.149,.75),
 (1.345,-.33,1.692,.52,.234,.79),(1.45,.49,-1.91,.54,.195,.88),
 (1.49,-1.19,-1.422,.5,.23,.18),(1.53,1.18,.835,.71,.13,.4),
 (1.66,-1.68,.963,.879,.194,.33),(1.77,1.292,-.391,.83,.185,.48),
 (1.94,-.493,-1.48,.97,.243,.31),(1.96,-.178,1.614,1.16,.143,.73),
 (2.023,-2.134,-.37,1.331,.202,.97),(2.074,1.075,.885,1.38,.205,.22),
 (2.203,.71,-1.11,1.413,.128,.48),(2.27,-1.22,1.395,1.658,.22,.44),
 (2.453,-.79,-1.451,1.69,.159,.94),(2.53,1.102,.11,1.82,.123,.41),
 (2.609,-1.039,.873,2.056,.207,.18),(2.74,-1.965,.309,2.109,.148,.82),
 (2.825,.27,1.389,2.14,.119,.51),(2.902,.361,-1.214,2.29,.139,.93),
 (3.011,-1.105,-.38,2.459,.08,.28),(3.121,.899,.763,2.437,.174,.6),
 (3.305,.129,-1.125,2.64,.15,.26),(3.41,-.924,1.359,2.89,.14,.54),
 (3.565,-1.29,-.066,3.08,.095,.29),(3.609,.984,-.51,3.214,.086,.83),
 (3.756,-.76,-.844,3.162,.149,.41),(3.92,.391,.917,3.521,.116,.32),
 (4.087,-1.158,.442,3.716,.14,.44),(4.153,.368,-.614,3.691,.107,.71),
 (4.224,-.585,-.574,3.873,.128,.31),(4.351,.614,.544,3.986,.117,.53),
 (4.433,-.738,.956,4.132,.124,.56),(4.543,.119,-.48,4.233,.079,.25),
 (4.681,-.87,-.031,4.719,.031,.23),(4.774,.493,.206,4.567,.058,.21),
 (4.897,-.331,.788,4.765,.046,.15),(5.074,.321,-.217,4.861,.048,.11),
 (5.171,-.59,-.058,4.999,.061,.14),(5.266,.291,.436,5.124,.065,.08)]
LEADER=[(5.308,-.35,.38,5.412),(5.36,.351,.064,5.498),(5.412,-.227,-.198,5.566),
        (5.566,.27,-.195,5.685),(5.65,-.126,.102,5.761),
        (5.764,.057,-.226,5.888),(5.807,.296,.01,5.943),(5.864,-.026,-.044,5.959)]


def root_clear(p):
    if p.z<.227:p.z=.049+.178*exp((p.z-.227)/.178)
    return p


def spray(a,b,width,key,tilt,bow,turn,enhance=False):
    # The older sprays have a strongly downward curved midrib. A tipped blade
    # and twisted ends expose the pendant combs from the front and both sides.
    axis=(b-a).normalized()
    sideways=Z.cross(axis)
    if sideways.length<.01:sideways=X
    sideways.normalize()
    up=axis.cross(sideways)
    subdivisions=1 if bow==0 else 2+int(tier==2 or (tier==1 and enhance))
    cuts=[-1,0,1] if enhance and tier==2 and width>.66 else [-1,1]
    rows=[]
    for j in range(subdivisions+1):
        t=j/subdivisions
        angle=tilt+turn*(t-.5)
        across=sideways*cos(angle)+up*sin(angle)
        mid=a.lerp(b,t)+Z*(4*bow*t*(1-t))
        half=width*.5*(.61+.39*sin(pi*t))
        rows.append([(root_clear(mid+across*(half*s)-Z*(.116*width*abs(s)*sin(pi*t) if len(cuts)==3 else 0)),uv(key,s,t)) for s in cuts])
    loft(key,rows)


def frost(guide,load,idx,width,start):
    key=6+idx%3
    rows=[]
    m=4+tier
    for j in range(m+1):
        t=j/m
        q=start+t*(.969-start)
        p=guide(q)+Z*(width*(.041+.039*load))
        side=Z.cross(guide(q+.002)-guide(q-.002)).normalized()
        # The narrow raised crest follows the wood, while the mantle edges
        # turn down into the fans, broken into individual dabs by the mask.
        half=width*(.38+.14*sin(pi*t))
        rows.append([(p+side*(s*half)-Z*(abs(s)*half*.61),uv(key,s,t)) for s in (-1,0,1)])
    loft(key,rows)


def branch(idx,arm):
    z,x,y,h,arch,load=arm
    rng=Random(6990+idx)
    u=rng.uniform
    a,r=collar(z)
    b=V((x,y,h))
    span=(b-a).length
    heading=V((x-a.x,y-a.y,0)).normalized()
    side=Z.cross(heading)
    wobble=u(-.083,.083)*span
    def guide(t):
        return a.lerp(b,t)+Z*(arch*sin(pi*t)+.024*span*sin(t*9.3)*t)+side*(wobble*sin(pi*t)+.024*span*sin(t*7.07)*t)
    wood=min(r*.45,.018+.011*span)
    steps=2+tier+int(span>1.10)
    ts=[.824*j/steps for j in range(steps+1)]
    stem([guide(t) for t in ts],[wood*(1-t)**1.2+.0029 for t in ts],3+tier,end=True)
    count=4+int(3.4*span)
    start=u(.18,.34) if z<3.65 else u(.12,.25)
    if idx%5 in (1,4):start*=.51
    if idx in (18,23,26,28,30,33,34,37,41):start=.41
    for j in range(count):
        s=(-1)**(j+idx)
        t=start+(.904-start)*(j+u(-.22,.21))/count
        foot=guide(t)
        drop=u(.53,1.19) if z<4.72 else u(-.08,.71)
        fan=(heading*u(.45,.99)+side*u(.5,.93)*s-Z*drop).normalized()
        length=(.248+.307*span)*u(.86,1.219)*(1-.368*t)
        if z>4.63:length*=.86
        tip=root_clear(foot+fan*length)
        width=length*u(.59,.84)
        key=rng.randrange(3)
        if load>.24 and rng.random()<load*.77 and drop<1.02:key+=3
        tilt=s*u(.22,.93)+u(-.47,.35)
        curvature=length*u(.084,.169)
        spray(foot,tip,width,key,tilt,curvature,u(-.65,.60),j%3==1)
        if tier and span>1.64 and j in (1,4):
            stem([foot,foot.lerp(tip,.49)+Z*curvature,foot.lerp(tip,.71)+Z*curvature*.813],
                 [wood*.4,wood*.18,.004],3,end=True)
    shoot=guide(.54)
    reach=(b-shoot).length
    spray(shoot,b,.69*reach,idx%3+3*int(load>.66),.16,.057*reach,.18,True)
    spray(guide(.58),b-Z*(.057*reach),.526*reach,idx%3,1.178,.038*reach,-.33)
    if load>.29:
        frost(guide,load,idx,min(1.,span*.79)*(.58+.49*load),max(.13,start-.03))


def tree():
    stem([V(p[:3]) for p in TRUNK],[p[3] for p in TRUNK],[10,12,15][tier],True)
    for j,arm in enumerate(BOUGHS):branch(j,arm)
    for j,(h,x,y,z) in enumerate(LEADER):
        a,r=collar(h)
        b=V((x,y,z))
        stem([a,b],[r*.73,.003],3,end=True)
        spray(a,b,min(.165,(b-a).length*.84),j%3,.47+j*1.27,.0,.12)
        spray(a.lerp(b,.38),b+Z*.044,.114,(j+1)%3,1.74+j*1.27,.0,.12)
        spray(a.lerp(b,.63),b+V((.041*cos(j),.06*sin(j),.048)),.094,(j+2)%3,.89+j*1.27,.0,.09)
    tip=V(TRUNK[-1][:3])
    spray(tip-Z*.171,tip,.099,1,.11,0,.04)
    spray(tip-Z*.174,tip,.092,2,1.55,0,.04)


if __name__=='__main__':
    for name in sys.argv[sys.argv.index('--')+1:]:
        if name=='--measure':continue
        tier=['036','036-medium','036-high'].index(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory=str(TEMP)
        parts=[]
        tree()
        assemble(name)

