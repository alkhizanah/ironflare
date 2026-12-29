"""043 Coconut palm. Prepare with fronds.py, then run in Blender
with -- 043 043-medium 043-high. Geometry is in the original tree's axes."""
from pathlib import Path
from math import sin,cos,pi,exp,atan2
from random import Random
import sys,json,struct
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'kit'))
import dfkit as K
TEMP=Path.home()/'ssd/tmp/palm_dfkit'
OUT=Path.home()/'ssd/ironflare/rebuild323/dfkit'
SPEC=json.loads((OUT.parent/'spec.json').read_text())['043']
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
                f=1+(.091*lobe-.027)*exp(-p.z*6.5)+.023*sin(a*3+p.z*2.42)+.009*sin(a*5+p.z*11)
                if j==0:f=1.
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
    # Calibrate horizontal spread around the measured crown. Maintain
    # the same anchor on all LODs even when secondary branch tips vary.
    org=TRUNK[-1][:3]
    leaf_verts={k for f,(_,_,slot,_) in zip(faces,parts) if slot for k in f}
    print('PRE',list(map(min,zip(*verts))),list(map(max,zip(*verts))))
    for i,(lo,hi) in enumerate(zip(SPEC['lo'],SPEC['hi'])):
        a,b=min(v[i] for v in verts),max(v[i] for v in verts)
        for idx in leaf_verts:
            v=verts[idx]
            c=org[i]
            if i==2 and v[i]<c:continue
            gain=(hi-c)/(b-c) if v[i]>=c else (lo-c)/(a-c)
            v[i]+=(gain-1)*(v[i]-c)*min(1.,abs(v[i]-c)/1.25)
    print('POST',list(map(min,zip(*verts))),list(map(max,zip(*verts))))
    me=bpy.data.meshes.new('Coconut palm')
    me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(SPEC['asset'],me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    cap=int(SPEC['cap']*(1+tier*.5))
    ob['lpm_budget']=cap
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print(name,stats,'frond triangles',sum(len(f)-2 for f,_,s,_ in parts if s),flush=True)
    if '--measure' in sys.argv:return
    assert stats['tris']<=cap
    assert not me.validate(verbose=True)
    me.materials.append(material('Palm • trunk','scars.jpg',False))
    me.materials.append(material('Palm • fronds','fronds.png',True))
    uv=me.uv_layers.new(name='Radial bark and fronds')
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


# Flared, recurved bole. The support at the crown finishes on the old
# game centreline, so silhouette adjustments cannot drag the trunk sideways.
TRUNK=[
 (0,0,0,.365),(.023,.01,.102,.309),(.054,.021,.292,.239),
 (.106,.046,.65,.202),(.173,.076,1.23,.187),(.275,.111,2.12,.173),
 (.407,.153,3.02,.164),(.568,.192,4.01,.158),(.713,.203,4.97,.152),
 (.823,.181,5.98,.148),(.857,.159,6.28,.158),(.86,.154,6.87,.205)]
# Azimuth, spread, tip height, bow above chord, half width, twist,
# pinna family. A frontal cascade, offset back fans and slim upright spears.
FRONDS=[
 (-32,3.37,3.74,1.0,.812,.13,0),
 (170,3.19,5.32,1.06,.723,-.29,1),
 (68,2.44,4.64,.88,.676,.19,2),
 (-125,2.43,4.94,.79,.614,-.25,2),
 (126,2.92,5.87,1.1,.685,.36,1),
 (17,3.24,6.33,1.08,.733,.28,3),
 (-78,3.05,5.05,1.08,.681,-.50,1),
 (-158,3.09,6.95,1.12,.722,.06,4),
 (93,2.58,6.58,1.24,.693,-.11,3),
 (-47,2.82,6.65,1.19,.718,-.58,4),
 (151,2.55,7.47,.99,.688,.41,5),
 (45,2.65,7.94,.73,.66,-.33,5),
 (-106,2.39,7.76,.92,.63,.23,3),
 (-157,2.26,8.72,.54,.645,-.66,6),
 (12,1.97,8.65,.43,.593,.63,6),
 (140,1.07,9.22,.14,.565,.32,7),
 (-70,.95,9.43,.07,.584,-.39,7)]


def leaf(i,profile):
    a,r,z,rise,width,twist,key=profile
    a*=pi/180
    d=V((cos(a),sin(a),0))
    lat=Z.cross(d)
    start=6.49+.021*i
    p=collar(start)[0]+.015*d
    steps=(4,6,8)[tier]
    rails=[]
    for j in range(steps+1):
        t=j/steps
        # Ease the tips of old leaves down into a near vertical tangent.
        ease=.77 if key<3 else .34 if key<6 else -.21
        s=t+ease*t*(1-t)
        centre=p+d*(r*s)+Z*((z-start)*t+4*rise*t*(1-t))
        centre+=lat*(.53*twist*sin(pi*t)+.047*sin(2*pi*t+i)*sin(pi*t))
        angle=twist*(.61+.84*t)+.12*sin(pi*2*t+i)
        dip=(1.053 if key<3 else .882 if key<6 else .23 if key==6 else .08)
        reach=width*(.43+.57*min(1.,t*4.1))*(1-.57*t**3)*(1.51 if key>=6 else 1.33)
        # Fold the middle of each mature frond into a steep inverted V.
        # Near the tip the two sides unfurl into separated filaments.
        row=[]
        for side in (-1,0,1):
            edge=centre.copy()
            if side:
                fold=dip*(1-.59*t**4)+side*angle
                if key>=6:
                    down=(d*(z-start+4*rise*(1-2*t))-Z*r*(1+ease*(1-2*t))).normalized()
                    edge+=reach*(side*lat*cos(fold)+down*sin(fold))
                else:
                    edge+=reach*(side*lat*cos(fold)-Z*sin(fold))
                    edge-=d*reach*(.055+.43*t*t)*sin(fold)
            row.append((edge,uv(key,side,t)))
        rails.append(row)
    loft(key,rails)


def husk(i):
    a=(i+.34)*2*pi/7
    d=V((cos(a),sin(a),0));lat=Z.cross(d)
    h=6.48+.038*sin(i*6.7)
    p=collar(h)[0]
    rails=[]
    steps=(3,3,5)[tier]
    for j in range(steps+1):
        t=j/steps
        c=p+d*(.056+(.56+.175*cos(i*11))*t**.68)+Z*(.114*sin(pi*t)-(.72+.29*sin(i*2.83))*t*t)
        rails.append([(c+(.32+.045*sin(i))*side*lat,uv(8,side,t)) for side in (-1,1)])
    loft(8,rails)


def build(name):
    global parts,tier
    parts=[]
    tier=['043','043-medium','043-high'].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.temporary_directory='/home/siduck/ssd/tmp'
    path=[[0,2,3,5,7,9,10,11],[0,1,2,3,5,6,7,9,10,11],range(12)][tier]
    stem([V(TRUNK[i][:3]) for i in path],[TRUNK[i][3] for i in path],(7,9,10)[tier],True)
    for i,row in enumerate(FRONDS):leaf(i,row)
    for i in range(7):husk(i)
    assemble(name)


if __name__=='__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag!='--measure':build(tag)
