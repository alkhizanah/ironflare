"""Winter alpine pine. MifBlender mesh recipe, run with build.sh from repo root."""
from pathlib import Path
from random import Random
import json
import os
import sys
from math import pi, sin, cos
import bpy
from mathutils import Vector as V
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh

ROOT=Path.home()/'ssd/ironflare/rebuild323'
SPEC=json.loads((ROOT/'spec.json').read_text())['027']
OUT=ROOT/'mif'
TEX=Path(os.environ['TMPDIR'])/'pine_mif'
UP=V((0,0,1))
# Surveyed central leader and root position. First crown wavers left,
# upper leader reaches toward the right in front elevation.
HEART=[
 (0,-.108,.014,.229),(.24,-.115,.025,.188),(.67,-.118,.031,.167),
 (1.1,-.124,.017,.153),(1.8,-.132,.058,.142),(2.29,-.14,.09,.133),
 (2.78,-.165,.167,.123),(3.26,-.161,.152,.118),(3.85,-.126,.129,.113),
 (4.68,-.082,.066,.098),(5.37,-.034,.03,.087),(6.08,.028,-.004,.071),
 (6.48,.105,.038,.059),(7.05,.209,.091,.052),(7.50,.31,.1,.04),
 (7.98,.39,.066,.03),(8.46,.45,.02,.021),(8.82,.49,-.033,.013),
 (9.09,.494,-.056,.009)]
# Height at the trunk, terminal shoot x y z, amount of retained snow.
# The widest lower limbs and the run of clear gaps are set individually.
BOUGHS=[
 (1.18,-1.38,1.85,.52,.32),(1.35,.76,-1.41,.58,.63),
 (1.63,-2.59,-.84,.46,.82),(1.78,.14,3.24,.58,.91),
 (1.92,2.79,.69,1.36,1.03),(1.98,-.93,-2.16,.48,.74),
 (2.14,1.36,-1.98,.99,.49),(2.23,-2.16,1.69,1.28,.62),
 (2.44,1.65,2.05,1.46,.37),(2.61,-1.68,-1.17,1.71,.95),
 (2.74,.52,-3.06,2.01,1.14),(2.91,.72,2.64,2.02,.88),
 (3.07,2.03,-.76,2.22,.82),(3.23,-2.28,.86,2.57,.89),
 (3.48,-.99,-1.95,2.62,.44),(3.53,-1.21,2.61,2.72,1.02),
 (3.82,2.22,.64,3.44,.6),(3.97,-2.14,-.72,3.56,.81),
 (4.12,1.31,2.12,3.41,1.03),(4.24,.71,-2.35,3.54,.94),
 (4.35,-.55,2.16,3.94,.5),(4.41,-2.35,.34,4.19,.93),
 (4.56,1.81,-1.14,4.09,.51),(4.86,-.85,-1.86,4.47,.71),
 (5.02,1.94,.98,4.62,.96),(5.16,-1.25,1.65,4.64,.45),
 (5.42,-1.81,-.36,5.11,.82),(5.54,.11,-1.62,4.93,.90),
 (5.63,1.74,-.51,5.18,.91),(5.75,.53,1.83,5.21,.88),
 (6.01,-1.28,1.12,5.70,.32),(6.15,.61,-1.34,5.93,.52),
 (6.32,1.57,.31,6.09,.94),(6.43,-1.17,-.21,6.21,.88),
 (6.65,.48,1.12,6.52,.71),(6.82,-.24,-1.20,6.54,.75),
 (6.91,1.17,-.51,6.91,.81),(7.13,-.99,.36,6.96,.54),
 (7.27,.94,.82,7.11,.43),(7.46,.34,-.96,7.29,.23),
 (7.56,-.48,-.28,7.53,.0),(7.71,1.05,-.12,7.68,.0),
 (7.84,.28,.76,7.92,.0),(8.03,.16,-.61,8.08,.0),
 (8.14,-.09,.29,8.23,.0),(8.28,.9,.08,8.41,.0),
 (8.47,.21,-.29,8.61,.0),(8.59,.66,.25,8.74,.0),
 (8.67,.13,.08,8.89,.0),(8.82,.73,-.15,8.97,.0)]
def material(name,masked):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.use_backface_culling=False
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    tex=nodes.new('ShaderNodeTexImage')
    tex.location=(-600,150)
    tex.image=bpy.data.images.load(str(TEX/(name+'.png')))
    tex.image.pack()
    bs=nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value=.84 if masked else .88
    bs.inputs['Specular IOR Level'].default_value=.13
    link(tex.outputs['Color'],bs.inputs['Base Color'])
    if masked:
        gate=nodes.new('ShaderNodeMath')
        gate.location=(-300,-50)
        gate.operation='GREATER_THAN'
        gate.inputs[1].default_value=.30
        link(tex.outputs['Alpha'],gate.inputs[0])
        link(gate.outputs[0],bs.inputs['Alpha'])
    return m

def stem(z):
    for a,b in zip(HEART,HEART[1:]):
        if z<=b[0]:
            t=(z-a[0])/(b[0]-a[0])
            x,y,r=[a[i]*(1-t)+b[i]*t for i in [1,2,3]]
            return V((x,y,z)),r

def along(pts,t):
    f=t*(len(pts)-1)
    i=min(len(pts)-2,int(f))
    return pts[i].lerp(pts[i+1],f-i)

def build(name,tier):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts,faces,uvs,slots=[],[],[],[]
    def face(ids,uv,slot=0):
        faces.append(ids)
        uvs.append(uv)
        slots.append(slot)
    def wood(points,radii,n,trunk=False,cap=False):
        start=len(verts)
        nor=V((1,0,0)) if trunk else None
        d=.175
        u0=(start*.823)%1
        w=min(1,2*pi*radii[0]/.84)
        for row,(p,r) in enumerate(zip(points,radii)):
            fwd=(points[min(row+1,len(points)-1)]-points[max(row-1,0)]).normalized()
            if trunk and row<4:fwd=UP
            if nor is None:
                nor=fwd.cross(UP if abs(fwd.z)<.97 else V((1,0,0)))
            nor=(nor-fwd*nor.dot(fwd)).normalized()
            perp=fwd.cross(nor)
            for j in range(n):
                a=(j/n)*2*pi
                rr=r
                if trunk:
                    rr*=1+(.042+.113*max(0,1-p.z/.49))*(sin(a*5+.34*p.z)+.54*cos(a*3+.73*p.z))+.04*sin(a*2+p.z*4)
                verts.append(p+(nor*cos(a)+perp*sin(a))*rr)
            if not row:continue
            old=d
            if trunk:
                # Move each upper band off the mossy foot of the atlas.
                bands=(0,5,7,9,12,15,18)
                for first,last in zip(bands,bands[1:]):
                    if first<row<=last:
                        low=.002 if first==0 else .158
                        slope=(.995-low)/(points[last].z-points[first].z)
                        old=low+(points[row-1].z-points[first].z)*slope
                        d=low+(p.z-points[first].z)*slope
                        u0=first*.36
                        break
            else:
                d+=(p-points[row-1]).length/3.84
            for j in range(n):
                k=start+(row-1)*n
                a=k+j
                b=k+(j+1)%n
                s=u0+j*w/n
                e=u0+(j+1)*w/n
                face([a,b,b+n,a+n],[(s,old),(e,old),(e,d),(s,d)])
        if cap:
            face(list(range(len(verts)-n,len(verts))),
                 [(.55+.052*cos(i*2*pi/n),.38+.052*sin(i*2*pi/n)) for i in range(n)])
    axis=[V((x,y,z)) for z,x,y,r in HEART]
    wood(axis,[r for z,x,y,r in HEART],(9,12,15)[tier],True,True)
    def patch(rows,tile):
        """Map one twig or snow-bearing ridge, oriented from trunk to tip."""
        k=len(verts)
        stride=len(rows[0])
        for i,row in enumerate(rows):
            verts.extend(row)
            if not i:continue
            a=(tile%2+.003+.992*(i-1)/(len(rows)-1))*.5
            b=(tile%2+.003+.992*i/(len(rows)-1))*.5
            for j in range(stride-1):
                q=k+(i-1)*stride+j
                v=1-(tile//2+.005+.990*j/(stride-1))*.25
                w=1-(tile//2+.005+.990*(j+1)/(stride-1))*.25
                face([q,q+stride,q+stride+1,q+1],[(a,v),(b,v),(b,w),(a,w)],1)

    def spray(p,q,width,turn,bow,tile):
        span=q-p
        f=span.normalized()
        side=UP.cross(f).normalized()
        normal=f.cross(side)
        n=1+int(tier>=1 and span.length>.676)+int(tier==2 and span.length>.760)
        rows=[]
        for i in range(n+1):
            u=i/n
            a=turn+.21*u
            centre=p+span*u+normal*(bow*(4*u*(1-u)))
            spread=(side*cos(a)+normal*sin(a))*width
            rows.append([centre-spread,centre+spread])
        patch(rows,tile)

    for i,(z,x,y,h,load) in enumerate(BOUGHS):
        rnd=Random(27011+i)
        r=rnd.uniform
        foot,tr=stem(z)
        end=V((x,y,h))
        ray=end-foot
        distance=ray.length
        size=min(1,distance/2.22)
        side=UP.cross(ray).normalized()
        crown=z>7.85
        arch=size*r(.054,.237)
        swing=size*r(-.18,.18)
        def curve(t):
            return foot+ray*t+(UP*arch+side*swing)*(4*t*(1-t))+UP*(size*.046*sin(2*pi*t))
        n=(2 if crown else 3 if distance<2.35 else 4)+tier*int(not crown)
        limb=[curve(.86*j/n) for j in range(n+1)]
        radius=min(tr*.52,.014+.047*size)
        wood(limb,[radius*(1-.83*(j/n)**.82) for j in range(n+1)],
             (3,3,4)[tier] if distance>1.6 else 3)
        # Dense branchlets carried by a slimmer darker woody primary. The
        # drooping sisters to each side leave the central snow ridge exposed.
        count=6 if crown else round(4.5+12*size)
        for j in range(count):
            u=(j+r(.19,.79))/count
            t=.117+u*.864
            p=along(limb,t)
            sign=(-1 if (j+i)%2 else 1)
            extent=(.248+.688*size)*r(.8,1.16)*(1-.41*u**3)
            dx=r(.49,.99)
            lateral=r(.36,.98)*sign
            dz=r(-.71,-.13)-.19*size
            if j%5==2:
                dz=r(-.13,.18)
                lateral*=.63
            if crown:
                dz+=.59
                extent*=.86
            f=(ray.normalized()*dx+side*lateral+UP*dz).normalized()
            q=p+f*extent
            q.z=max(q.z,.24)
            width=extent*r(.24,.331)
            angle=r(-1.28,1.36)
            spray(p,q,width,angle,extent*r(.061,.181),rnd.randrange(5))
        # Natural narrowing at the ends, with individual buds beyond the snow.
        for j in range(2 if not crown else 1):
            p=along(limb,.778-j*.052)
            q=end+side*(j*.127*size)+UP*(.04-j*.14)*size
            spray(p,q,(q-p).length*.244,r(-.62,.62)+1.23*j,.071*size,rnd.randrange(5))
        # Small lateral forks support the hanging spray fans on longer boughs.
        for j in range(1 if distance>1.86 else 0):
            p=along(limb,.35+.225*j+r(-.039,.062))
            sign=1 if (i+j)%2 else -1
            direction=ray.normalized()*.54+side*(sign*.47)-UP*r(.106,.305)
            q=p+direction*size
            mid=p.lerp(q,.49)+UP*.088
            wood([p,mid,q],[radius*.5,radius*.28,.007],3)
            for k in range(3):
                a=along([p,mid,q],.35+.30*k)
                b=a+(direction+side*r(-.36,.28)-UP*r(.075,.36)).normalized()*r(.41,.67)*size
                b.z=max(.24,b.z)
                spray(a,b,(b-a).length*.284,r(-1.38,1.09),.079*size,rnd.randrange(5))
        if i in (2,4,5,10,13,15,19,23,25,27,28,31,33,35):
            # Shorter fans directly below the snow intercept glancing light.
            # Natural tips break up the margins of the more heavily loaded limbs.
            for sign in (-1,1):
                p=along(limb,.552+.066*sign+.056*sin(i))
                d=ray.normalized()*.54+side*sign*.37-UP*.24
                q=p+d*.73
                spray(p,q,.161,.63*sign+.58*sin(i),.034,(i+sign)%5)
        if i in (32,37):
            # The bright snow on the two spurs by the leader needs a dark
            # underside even when seen end-on against an overcast sky.
            for j in range(3):
                p=along(limb,.30+j*.164)
                q=p+ray.normalized()*.446+side*(.084*cos(4*j))-UP*(.14+.052*sin(j*3.4))
                spray(p,q,.135,1.06+.32*j,.042,(i+j)%5)
        if 6.37<z<8.27:
            # Adventitious short shoots fill the spaces between upper whorls.
            for k in range(2):
                yaw=i*2.4+k*2.2
                p=along(limb,.08+.134*k)
                extent=.40-.071*(z-6.37)
                q=p+V((cos(yaw),sin(yaw),.30+.47*sin(i+k)))*extent
                spray(p,q,.12,1.42*k+.314*i,.031,i%5)
        if load<.3:continue
        # Sculpt the snow as a ribbed surface bent over the longitudinal
        # branch and down the forks. Its scalloped alpha edge follows the tips.
        rows=[]
        n=(3,4,5)[tier]
        ribs=(2,3,4)[tier]
        onset=r(.043,.244)
        off=r(.925,1.038)
        drift=(.112+.445*size)*load
        for j in range(n+1):
            f=j/n
            t=onset+(off-onset)*f
            base=curve(t)
            span=drift*(.78+.42*sin(pi*f))*(1+.09*sin(6*f+3*i))
            ridge=(.049+.131*size)*(.55+.45*load)*(.89+.21*sin(f*4.51))
            row=[]
            for k in range(ribs+1):
                v=k/ribs*2-1
                pt=base+side*(v*span+sin(i*2+f*8)*.042*size)+UP*(.033*size*sin(7*f+i*3.7+v*2))
                pt+=UP*(ridge-span*(.595+.129*sin(i+f*13))*abs(v)**1.52)
                row.append(pt)
            rows.append(row)
        patch(rows,5+((i+int(i/4))%3))
    for i in range(3):
        p,r=stem(8.858+i*.066)
        q=p+V((.038*cos(i*2.36),.038*sin(i*2.36),9.105-p.z))
        spray(p,q,.031,i*1.23,.008,4)
    lo,hi=[list(map(fn,zip(*verts))) for fn in (min,max)]
    # Retain the original trunk placement under asymmetrical crown extents.
    def fit(v,i):
        anchor=(-.108,.014,0)[i]
        edge='lo' if v<anchor else 'hi'
        current=lo if edge=='lo' else hi
        return anchor+(v-anchor)*(SPEC[edge][i]-anchor)/(current[i]-anchor)
    scaled=[[fit(v,i) for i,v in enumerate(p)] for p in verts]
    mats=[material('Pine plates',False),material('Needles and powder',True)]
    result=op_create_mesh(dict(name='Alpine / Snow pine',vertices=scaled,faces=faces,
            materials=[m.name for m in mats],materialIndices=slots,uvs={'Winter pine atlas':uvs},smooth=True))
    assert not result.get('zeroAreaFaces'),result
    mesh=bpy.data.objects[result['name']].data
    mesh.calc_loop_triangles()
    count=len(mesh.loop_triangles)
    print(name,count,'triangles,',slots.count(1)*2,'foliage, unscaled bounds',lo,hi,flush=True)
    assert count<=int(SPEC['cap']*(1+tier*.5))
    assert len(bpy.context.scene.objects)==1
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_yup=True,
                              export_image_format='AUTO',export_animations=False)

tiers=['027','027-medium','027-high']
for name in sys.argv[sys.argv.index('--')+1:]:
    build(name,tiers.index(name))
