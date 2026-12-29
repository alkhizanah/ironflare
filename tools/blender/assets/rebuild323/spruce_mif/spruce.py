"""Winter alpine spruce. MifBlender mesh recipe, run with build.sh from repo root."""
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
SPEC=json.loads((ROOT/'spec.json').read_text())['036']
OUT=ROOT/'mif'
TEX=Path(os.environ['TMPDIR'])/'spruce_mif'
UP=V((0,0,1))
# Height, trunk axis in plan and stem radius. Root and kink locations from
# the original stem. The last half metre carries the bare leader.
HEART=[
 (0,-.287,.163,.117),(.12,-.29,.166,.107),(.39,-.296,.176,.098),
 (.81,-.303,.172,.09),(1.29,-.316,.147,.085),(1.73,-.321,.113,.078),
 (2.17,-.324,.121,.07),(2.46,-.326,.137,.068),(2.97,-.31,.145,.06),
 (3.37,-.306,.152,.056),(3.73,-.295,.164,.049),(4.06,-.278,.176,.04),
 (4.44,-.246,.183,.035),(4.87,-.209,.18,.029),(5.23,-.145,.165,.022),
 (5.46,-.098,.139,.016),(5.69,-.069,.113,.014),(5.84,-.034,.076,.011),
 (6.01,-.022,.053,.007)]
# Height, shoot extremity, snow retention. Skirts stagger around the foot
# and break up at mid-height. The longest southwest limb clears the floor.
BOUGHS=[
 (.98,-1.86,-.75,.18,.33),(.95,.71,1.34,.24,.46),
 (1.08,-.076,-1.91,.44,.94),(1.12,-2.19,.53,.49,.79),
 (1.14,1.28,-.49,.16,.48),(1.20,-.81,1.84,.28,.85),
 (1.29,-1.34,1.35,.35,.22),(1.39,1.44,.74,.48,.79),
 (1.49,.27,-1.42,.86,.86),(1.57,-1.43,-1.33,.55,.52),
 (1.78,-.03,1.82,.84,.4),(1.86,.96,-1.21,.83,.48),
 (1.98,-1.92,1.24,1.13,.37),(1.98,-.85,-1.54,1.08,.83),
 (2.06,1.46,.43,1.15,.92),(2.12,-2.17,-.37,1.47,.98),
 (2.24,.59,1.52,1.42,.67),(2.47,.09,-1.46,1.94,.61),
 (2.56,-1.28,1.38,1.70,.66),(2.69,1.09,-.66,1.86,.82),
 (2.84,.21,1.34,2.02,.45),(2.90,-.72,-1.44,2.39,.84),
 (2.99,-2.09,.24,2.28,.86),(3.12,.94,.71,2.57,.41),
 (3.32,-1.27,-.72,2.83,.57),(3.48,-.04,1.37,2.95,.74),
 (3.56,.27,-1.22,3.16,.86),(3.72,1.00,.02,3.32,.87),
 (3.80,-1.33,.73,3.20,.93),(3.94,-.73,-.76,3.59,.87),
 (4.01,-.23,1.19,3.66,.43),(4.16,.46,-.51,3.86,.74),
 (4.26,-1.28,-.06,3.95,.72),(4.39,.52,.81,4.09,.63),
 (4.47,-.49,-.76,4.06,.38),(4.61,-.84,.61,4.23,.63),
 (4.66,.61,.01,4.44,.75),(4.73,-.94,-.23,4.83,.18),
 (4.86,-.41,-.58,4.57,.55),(4.91,.39,.53,4.64,.79),
 (5.03,-.61,.55,4.83,.42),(5.21,.34,-.02,5.04,.45),
 (5.27,-.53,-.06,5.33,.0),(5.37,.27,.28,5.49,0),
 (5.40,-.29,.36,5.61,0),(5.63,.15,.05,5.76,0),
 (5.65,-.19,-.02,5.78,0),(5.79,-.22,.17,5.92,0),
 (5.81,.16,.00,5.96,0)]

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
        n=1+int(tier>=1 and span.length>.586)+int(tier==2 and span.length>.680)
        rows=[]
        for i in range(n+1):
            u=i/n
            a=turn+.21*u
            centre=p+span*u+normal*(bow*(4*u*(1-u)))
            spread=(side*cos(a)+normal*sin(a))*width
            rows.append([centre-spread,centre+spread])
        patch(rows,tile)

    for i,(z,x,y,h,load) in enumerate(BOUGHS):
        rnd=Random(36071+i)
        r=rnd.uniform
        foot,tr=stem(z)
        end=V((x,y,h))
        ray=end-foot
        distance=ray.length
        size=min(1,distance/1.66)
        side=UP.cross(ray).normalized()
        crown=z>5.23
        arch=size*r(.04,.168)
        swing=size*r(-.13,.13)
        def curve(t):
            return foot+ray*t+(UP*arch+side*swing)*(4*t*(1-t))+UP*(size*.032*sin(2*pi*t))
        n=(1 if crown else 2 if distance<1.17 else 3)+tier*int(not crown)
        limb=[curve(.86*j/n) for j in range(n+1)]
        radius=min(tr*.48,.007+.028*size)
        wood(limb,[radius*(1-.85*(j/n)**.83) for j in range(n+1)],
             (3,3,4)[tier] if distance>1.2 else 3)
        if crown:
            # New growth rises from the tip, leaving the leader visible.
            for j in range(2):
                p=along(limb,.029+.151*j)
                q=end+side*(j*.040)+UP*(j*.041)
                spray(p,q,(q-p).length*.246,r(-.23,.29)+1.46*j,.013,4 if j else i%3)
            continue
        # Alternating pairs of pendant lateral sprays. Lower, older limbs
        # carry the longest pendants while the new growth lies nearly level.
        count=round(4.5+9*size)
        bare=r(.19,.38) if 2.2<z<4.43 else r(.18,.31) if z>=4.43 else r(.075,.208)
        for j in range(count):
            u=(j+r(.13,.84))/count
            t=bare+(1-bare)*u
            p=along(limb,t)
            sign=(-1 if (j+i)%2 else 1)
            extent=(.217+.548*size)*r(.85,1.18)*(1-.368*u**3)
            if z>4.46:
                extent*=.942
            dx=r(.48,.87)
            lateral=r(.51,.90)*sign
            dz=r(-1.34,-.66)-.08*size
            if j%5==1:
                dz=r(-.16,.12)
                lateral*=.77
            f=(ray.normalized()*dx+side*lateral+UP*dz).normalized()
            q=p+f*extent
            q.z=max(q.z,.151+r(0,.107))
            angle=r(-1.2,1.22)
            # Needle combs drape below the load. Keep the spreading arms
            # near horizontal and draw the low ends out into narrow fingers.
            width=r(.225,.281) if j%5!=1 else r(.247,.317)
            flex=r(.051,.114)
            tile=rnd.randrange(4)
            if z>4.37:
                tile=(3 if j%2 else (i+j)%3)
                width*=1.09
            elif z<3.8:
                width*=1.14-.138*u
            elif j%5!=1 and tile==3:tile=i%3
            spray(p,q,extent*width,angle,extent*flex,tile)
        for j in range(2):
            p=along(limb,.718-j*.013)
            q=end+side*(j*.095*size)+UP*(.03-j*.097)*size
            spray(p,q,(q-p).length*.190,r(-.53,.53)+1.47*j,.032*size,rnd.randrange(5))
        # Split woody forks support the heavy clusters on longer arms.
        if distance>1.17:
            p=along(limb,.346+r(-.037,.068))
            sign=1 if i%2 else -1
            direction=ray.normalized()*.388+side*(sign*.316)-UP*r(.071,.183)
            q=p+direction*size
            mid=p.lerp(q,.49)+UP*.065
            wood([p,mid,q],[radius*.61,radius*.32,.004],3)
            for k in range(4):
                a=along([p,mid,q],.281+.235*k)
                b=a+(direction+side*r(-.34,.27)-UP*r(.102,.44)).normalized()*r(.353,.544)*size
                b.z=max(.143,b.z)
                spray(a,b,(b-a).length*.255,r(-1.32,1.09),.049*size,rnd.randrange(4))
        # Dark undersides give weight to the long lower combs.
        if z<3.96:
            for j in range(2):
                p=along(limb,.42+.272*j+r(-.06,.03))
                q=p+(ray.normalized()*r(.28,.45)+side*r(-.13,.14)-UP*r(.274,.51))*size
                q.z=max(.151,q.z)
                spray(p,q,(q-p).length*.215,1.38+r(-.61,.61),.038*size,(i+j)%4)
        if i in (3,5,7,9,12,14,15,18,21,22,24,29,32,33,35,36,38,39,40,41):
            # Separate pendent combs point down between the broader fans.
            for j in (-1,1):
                p=along(limb,.56+.21*j)
                q=p+(ray.normalized()*.362+side*.314*j-UP*(.475+.089*sin(7*i+j)))*size
                q.z=max(.15,q.z)
                spray(p,q,.124*size,1.11*sin(i*4.5+j),.063*size,(i+j)%4)
        if load<.3:continue
        # The snow follows the upper surfaces of primary branches and
        # drapes down their forks, tapering back to expose the terminal buds.
        rows=[]
        n=(3,4,5)[tier]
        ribs=(2,3,4)[tier]
        onset=bare*r(.87,1.4)
        off=r(.842,.931)
        drift=(.051+.178*size)*load
        for j in range(n+1):
            f=j/n
            t=onset+(off-onset)*f
            base=along(limb,t/.86)
            span=drift*(.77+.396*sin(pi*f))*(1+.109*sin(6*f+3*i))
            ridge=(.022+.058*size)*(.61+.39*load)*(.55+.49*sin(pi*f)**.62)
            row=[]
            for k in range(ribs+1):
                v=k/ribs*2-1
                pt=base+side*(v*span+sin(i*2+f*8)*.024*size)+UP*(.011*size*sin(7*f+i*3.7+v*2))
                pt+=UP*(ridge-span*(.52+.107*sin(i+f*13))*abs(v)**1.59)
                row.append(pt)
            rows.append(row)
        patch(rows,5+((i+int(i/4))%3))
    for i in range(7):
        # Short side shoots at the base of the annual leader.
        z=4.89+i*.078
        p,_=stem(z)
        a=2.39*i
        q=p+V((.31*cos(a),.28*sin(a),-.12+.077*sin(i*3)))*(1-.039*i)
        spray(p,q,.088,.32+1.31*i,.026,i%3)
    for i in range(3):
        p,r=stem(5.785+i*.057)
        q=p+V((.019*cos(i*2.36),.018*sin(i*2.36),6.028-p.z))
        spray(p,q,.036,i*1.23,.008,3)
    for p in verts[len(HEART)*(9,12,15)[tier]:]:
        if p.z<.106:p.z=.106+.32*(p.z-.106)
    lo,hi=[list(map(fn,zip(*verts))) for fn in (min,max)]
    # Retain the original trunk placement under asymmetrical crown extents.
    def fit(v,i):
        anchor=(-.287,.163,0)[i]
        edge='lo' if v<anchor else 'hi'
        current=lo if edge=='lo' else hi
        return anchor+(v-anchor)*(SPEC[edge][i]-anchor)/(current[i]-anchor)
    scaled=[[fit(v,i) for i,v in enumerate(p)] for p in verts]
    mats=[material('Spruce scales',False),material('Pendulous spruce',True)]
    result=op_create_mesh(dict(name='Alpine / Norway spruce',vertices=scaled,faces=faces,
            materials=[m.name for m in mats],materialIndices=slots,uvs={'Norway spruce atlas':uvs},smooth=True))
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

tiers=['036','036-medium','036-high']
for name in sys.argv[sys.argv.index('--')+1:]:
    build(name,tiers.index(name))
