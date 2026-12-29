"""027 winter pine. Prepare with winter.py, then run in Blender
with -- 027 027-medium 027-high. Geometry is in the original tree's axes."""
from pathlib import Path
from math import sin,cos,pi,exp,atan2
from random import Random
import sys,json,struct
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'kit'))
import dfkit as K
TEMP=Path.home()/'ssd/tmp/pine_dfkit'
OUT=Path.home()/'ssd/ironflare/rebuild323/dfkit'
SPEC=json.loads((OUT.parent/'spec.json').read_text())['027']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))

# Pivot and lean are inherited from the old tree. The crown is open enough
# to read the slight dogleg in the stem at 6–7 metres.
TRUNK=[(-.064,.063,0.,.211),(-.063,.063,.195,.186),(-.071,.072,.52,.177),
       (-.086,.085,1.14,.167),(-.129,.087,1.907,.157),(-.152,.133,2.671,.143),
       (-.145,.141,3.312,.134),(-.112,.08,3.871,.123),(-.081,.043,4.662,.112),
       (-.027,.036,5.265,.104),(.015,.009,5.88,.089),(.062,-.007,6.29,.073),
       (.102,.012,6.775,.059),(.172,.019,7.206,.054),(.227,.035,7.665,.043),
       (.289,.026,8.087,.035),(.341,.033,8.728,.023),(.355,.042,9.09903,.014)]
# Collar height, terminal xyz, arch above the drooping chord, and local
# snow load. Staggered by hand so that each elevation has a different rhythm.
ARMS=[
 (1.21,-.731,-1.734,.584,.102,.44),
 (1.36,1.709,1.56,.486,.17,.29),
 (1.562,-2.658,.393,.172,.193,.48),
 (1.483,1.114,-2.272,.534,.218,.74),
 (1.748,-1.078,2.471,.39,.207,.33),
 (1.89,-2.335,-1.389,.794,.176,.41),
 (2.13,2.947,-.355,1.351,.174,.91),
 (2.18,.14,3.437,.906,.151,.95),
 (2.30,-1.561,-1.739,1.548,.139,.06),
 (2.456,1.598,-1.851,1.575,.102,.79),
 (2.68,-2.146,1.13,1.438,.161,.67),
 (2.71,1.868,2.107,1.963,.174,.68),
 (2.952,-2.362,-.702,2.169,.172,.82),
 (3.077,-.068,-3.135,2.413,.15,.82),
 (3.219,-1.189,2.475,2.466,.173,.56),
 (3.413,2.155,.291,2.683,.124,.28),
 (3.47,.569,1.989,2.912,.128,.19),
 (3.682,-.947,-1.754,2.994,.148,.44),
 (3.873,1.747,-1.205,3.27,.145,.97),
 (4.011,-2.313,.272,3.665,.105,.84),
 (4.157,1.497,1.905,3.284,.093,.63),
 (4.312,-1.107,2.083,3.747,.117,.43),
 (4.424,.297,-2.215,3.957,.129,.47),
 (4.617,1.747,-.298,4.128,.144,.84),
 (4.741,-1.794,-1.127,4.194,.109,.39),
 (4.851,.111,1.633,4.339,.111,.64),
 (5.083,-1.694,.963,4.757,.102,.93),
 (5.198,.876,-1.557,4.713,.095,.78),
 (5.302,1.93,.328,4.763,.088,.88),
 (5.483,-1.057,-1.285,5.114,.098,.29),
 (5.634,1.20,1.354,5.236,.09,.21),
 (5.827,-1.227,-.301,5.584,.075,.89),
 (5.954,.241,-1.67,5.639,.094,.68),
 (6.041,-.682,1.353,5.621,.11,.44),
 (6.168,1.489,-.476,5.944,.091,.94),
 (6.421,.895,1.015,6.178,.087,.66),
 (6.559,-1.34,.513,6.431,.084,.76),
 (6.638,-.264,-1.184,6.476,.098,.43),
 (6.813,.957,-.831,6.624,.084,.91),
 (6.924,-.39,1.066,6.796,.072,.54),
 (7.053,.979,.22,7.006,.052,.24),
 (7.201,-.742,-.2,7.257,.068,.36),
 (7.348,.253,-.846,7.366,.062,.08),
 (7.454,.526,.765,7.56,.047,.11),
 (7.611,-.417,.22,7.765,.023,0),
 (7.734,.861,-.099,7.871,.043,0),
]
# Sparse terminal twigs are intentionally visible, with little snow.
SPIRE=[(7.895,-.358,-.22,8.181),(7.988,.675,.187,8.239),
       (8.092,.273,-.462,8.249),(8.183,-.019,.341,8.412),
       (8.292,.62,-.209,8.426),(8.411,.064,-.198,8.623),
       (8.512,.459,.344,8.711),(8.579,.653,.028,8.801),
       (8.721,-.028,.136,8.976),(8.82,.429,-.12,8.962)]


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
        for i in ((0,-1) if is_trunk else (-1,)):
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


def fan(a,b,width,roll,sag,key,twist,detail=False):
    axis=(b-a).normalized()
    n=Z.cross(axis)
    if n.length<.05:n=X
    n.normalize()
    across=axis.cross(n)
    cuts=1 if sag==0 else (3 if tier==2 or (tier and detail) else 2)
    strips=[]
    for i in range(cuts+1):
        t=i/cuts
        ang=roll+twist*(t-.5)
        side=n*cos(ang)+across*sin(ang)
        center=a.lerp(b,t)+Z*(4*t*(1-t)*sag)
        spread=.68 if not i else (.449 if i==cuts and cuts>1 else .99)
        strips.append([(center+side*(width*s/2),uv(key,s,t)) for s in (-spread,spread)])
    for rail in strips:
        for v,_ in rail:
            if v.z<.331:v.z=.071+.26*exp((v.z-.331)/.26)
    loft(key,strips)


def snow(guide,width,amount,key,start=.12):
    # Deep narrow ridges have actual crown and falloff. Roll down their
    # outer lips into the bases of the needle fans beneath each fork.
    rows=[]
    cuts=[4,5,6][tier]
    for j in range(cuts+1):
        f=j/cuts
        t=start+f*(.992-start)
        center=guide(t)
        side=Z.cross(guide(t+.01)-guide(t-.01)).normalized()
        forw=sin(pi*f)
        h=width*(.043+.085*forw)*(.7+.42*amount)
        crest=center+Z*h+side*(width*.066*forw*sin(f*4.91+key*2.32))
        extent=.68 if j==0 else (.38 if j==cuts else .997)
        cross=[]
        for s in (-extent,0,extent):
            lateral=width*.5*s
            lift=h*(.86*s*s+(.147 if j%2 else -.041)*s)
            cross.append((crest+side*lateral-Z*lift,uv(key,s,f)))
        rows.append(cross)
    loft(key,rows)


def bough(idx,survey):
    z,x,y,h,arc,load=survey
    rng=Random(13270+idx);u=rng.uniform
    a,r=collar(z);b=V((x,y,h))
    span=(b-a).length
    # Weathered branches extend beyond the mass of needles, particularly
    # the rising right shoulder and the sparse shoots below the leader.
    b.x=a.x+(b.x-a.x)*(1.+.172*min(1.,max(0,(z-1.72)/3.6)))
    b.y=a.y+(b.y-a.y)*(1.+.126*min(1.,max(0,(z-3.1)/2.4)))
    d=V((x-a.x,y-a.y,0)).normalized()
    side=Z.cross(d)
    bend=span*u(-.063,.063)
    def guide(t):
        return a.lerp(b,t)+Z*(arc*sin(pi*t)+.037*span*sin(t*5.9)*t)+side*(bend*sin(pi*t)+.022*span*sin(t*8.32)*t)
    stations=([3,4,5][tier] if span>1.06 else [2,3,4][tier])
    w=min(.45*r,.031+.018*span)
    ts=[.94*i/stations for i in range(stations+1)]
    stem([guide(t) for t in ts],[w*(1-t)**1.17+.003 for t in ts],3+tier)
    # Preserve continuous wood under each fork. Needle and snow masks start
    # inside the wood and the hanging tips extend beyond the snow load.
    count=4+int(span*2.62)
    for j in range(count):
        t=.132+.71*(j+u(-.31,.31))/count
        s=(-1)**(idx+j)
        root=guide(t)
        length=(.47+.262*span)*u(.81,1.236)*(1.-.291*t)
        if span<1.25:length*=(.6+.43*span/1.25)
        droop=u(.39,.98) if z<6.83 else u(-.17,.44)
        direction=(d*u(.48,1.04)+side*u(.425,.927)*s-Z*droop).normalized()
        if z<2.7:length*=.89
        end=root+length*direction
        if end.z<.105:end.z=.105+abs(end.z)*.035
        width=length*u(.475,.686)
        key=rng.randrange(3)
        if load>.26 and rng.random()<.72*load and droop<.82:key+=3
        lean=u(-.65,.65)+.318*s
        rise=length*u(.035,.132)
        fan(root,end,width,lean,rise,key,u(-.63,.63),j%3==0)
        if tier and span>(2.03 if tier==1 else 1.7) and j in (0,3):
            mid=root.lerp(end,.36)+Z*(rise*.932)
            stem([root,mid,root.lerp(end,.69)+Z*(rise*.851)],[w*.356,w*.196,.0039],3)
    first=guide(.484);tip=guide(1.)
    L=(tip-first).length
    fan(first,tip,.653*L,.07,.058*L,(idx%3)+(3 if load>.39 else 0),-.27,True)
    fan(guide(.537),tip-Z*(.081*L),L*.488,1.053,.053*L,idx%3,.376)
    if load>.3:
        width=min(1.65,.89*span)*(.557+load*.62)
        snow(guide,width,load,6+idx%3,start=u(.048,.20))


def tree():
    stem([V(p[:3]) for p in TRUNK],[p[3] for p in TRUNK],[11,14,18][tier],True)
    for idx,arm in enumerate(ARMS):bough(idx,arm)
    for i,(h,x,y,z) in enumerate(SPIRE):
        a,r=collar(h);b=V((x,y,z))
        stem([a,b],[r*.62,.006],3+tier)
        fan(a,b,.147 if i>4 else .214,.85+i*.91,.0,i%3,.16)
        p=a.lerp(b,.439)
        fan(p,p+(b-a)*.53+Z*.095,.105,i*2.1,.0,(i+1)%3,.23)
        if tier:
            fan(p,p+(b-a)*.33+V((.023,.117*(-1)**i,-.037)),.094,i*2.1+.9,.0,i%3,.17)
    tip=V(TRUNK[-1][:3])
    fan(tip-Z*.239,tip,.104,.019,0,0,.06)
    fan(tip-Z*.217,tip,.101,1.585,0,2,.09)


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
    me=bpy.data.meshes.new('Winter pine')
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
    me.materials.append(material('Pine • trunk','scales.jpg',False))
    me.materials.append(material('Pine • snow and needles','fans.png',True))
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
        tier=['027','027-medium','027-high'].index(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory=str(TEMP)
        parts=[]
        tree()
        assemble(name)
