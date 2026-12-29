"""Young alpine larch. MifBlender mesh recipe, run with build.sh from repo root."""
from pathlib import Path
from random import Random
import json
import os
import sys
from math import pi, sin, cos, sqrt
import bpy
from mathutils import Vector as V
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh

ROOT=Path.home()/'ssd/ironflare/rebuild323'
SPEC=json.loads((ROOT/'spec.json').read_text())['019']
OUT=ROOT/'mif'
TEX=Path(os.environ['TMPDIR'])/'larch_mif'
UP=V((0,0,1))
X=V((1,0,0))

# Growth years. The leader has drifted east since breaking out of the shade.
# Heights, x, y, radius just above each ring.
HEART=[
    (0,.121,.048,.253),(.057,.121,.048,.202),(.16,.121,.048,.147),
    (.37,.117,.055,.11),(.82,.10,.049,.096),(1.42,.081,.02,.087),
    (2.10,.089,-.013,.079),(2.71,.094,-.042,.075),(3.25,.089,-.08,.069),
    (3.76,.11,-.087,.064),(4.17,.124,-.074,.059),(4.52,.153,-.048,.056),
    (4.97,.205,.008,.050),(5.33,.29,.027,.042),(5.65,.421,.052,.039),
    (6.02,.536,.093,.032),(6.42,.617,.11,.023),(6.82,.72,.109,.012),
    (7.095,.76,.12,.002)]
# Each branch is keyed by the insertion on the stem and the intended terminal
# shoot in space. Old low branches bow downwards. Upper tiers reach for light.
BOUGHS=[
 (3.27,-1.37,-.24,2.49), (3.41,.88,.76,3.01), (3.64,-.64,.78,3.47),
 (3.77,1.88,.31,3.58), (3.81,.81,-1.25,3.33), (3.9,-1.02,-.70,3.73),
 (4.00,.12,1.50,3.79), (4.1,1.61,-.65,4.12), (4.22,-.62,-1.44,4.02),
 (4.27,-1.04,.86,4.53), (4.39,1.36,1.19,4.07),
 (4.49,2.06,-.20,4.51), (4.52,-1.33,.13,4.79), (4.61,-.07,1.54,4.77),
 (4.63,.79,-1.21,4.42), (4.79,-.67,-.83,4.98),
 (4.94,1.18,.71,4.90), (5.05,-.62,.86,5.18), (5.23,1.34,-.36,5.42),
 (5.31,-.71,.02,5.72), (5.4,.33,-1.15,5.64), (5.52,.73,1.09,5.67),
 (5.73,1.47,.23,5.99), (5.82,-.28,-.78,6.16), (5.88,-.32,.55,6.30),
 (6.01,.92,-.74,6.34), (6.13,1.37,.19,6.28), (6.21,.42,.84,6.51),
 (6.25,-.13,-.075,6.62), (6.39,.75,-.49,6.74), (6.49,1.22,.16,6.72),
 (6.51,.34,.52,6.82), (6.58,.33,-.19,6.92), (6.75,.93,-.09,7.0)]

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
        gate.inputs[1].default_value=.329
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
        w=min(1,2*pi*radii[0]/.594)
        for row,(p,r) in enumerate(zip(points,radii)):
            fwd=(points[min(row+1,len(points)-1)]-points[max(row-1,0)]).normalized()
            if trunk and row<4:fwd=UP
            if nor is None:
                nor=fwd.cross(UP if abs(fwd.z)<.97 else X)
            nor=(nor-fwd*nor.dot(fwd)).normalized()
            perp=fwd.cross(nor)
            for j in range(n):
                a=(j/n)*2*pi
                rr=r
                if trunk:
                    rr*=1+(.045+.279*max(0,1-p.z/.49))*(sin(a*5+.34*p.z)+.54*cos(a*3+.73*p.z))+.04*sin(a*2+p.z*4)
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
                d+=(p-points[row-1]).length/2.35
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
    wood(axis,[r for z,x,y,r in HEART],(10,13,16)[tier],True,True)
    # Old branch scars curled around a small broken core below the live crown.
    for i,(z,yaw) in enumerate([(.64,1.1),(1.02,-1.89),(1.42,2.67),(1.7,-.82),(1.94,1.91),(2.32,-2.58),(2.64,.41),(2.86,-1.12),(3.06,2.91)]):
        p,r=stem(z)
        out=V((cos(yaw),sin(yaw),0))
        wood([p+out*r*.66,p+out*(r+.011)+UP*.013,p+out*(r+.029)+UP*(.022+.017*sin(i))],
             [.048,.032,.022],(4,5,6)[tier],cap=True)
    def card(base,end,tile,twist,span,bow):
        edge=end-base
        direction=edge.normalized()
        hori=direction.cross(UP if abs(direction.z)<.982 else X).normalized()
        vert=hori.cross(direction).normalized()
        half=(hori*cos(twist)+vert*sin(twist))*span
        # Allow individual young shoots to break the contour. Keep arc sampling
        # based on growth class, independent of the fine tips' extension.
        # Rounded crests and recurved tips catch different light around each bough.
        steps=1+tier-int(tier>0 and edge.length<.373)-int(tier==2 and edge.length<.347)
        edge*=1.048+.072*abs(sin(tile*1.37+base.z*9.8))
        half*=.925 if edge.length<.38 else .895
        k=len(verts)
        for j in range(steps+1):
            t=j/steps
            arch=4*t*(1-t)
            mid=base+edge*t+vert*bow*arch
            side=half*cos(t*.21)+direction.cross(half)*sin(t*.21)
            verts.extend([mid-side,mid+side])
            if j:
                x=k+2*(j-1)
                u0=((tile%2)+.003+.991*(j-1)/steps)/2
                u1=((tile%2)+.003+.991*t)/2
                v0=1-(tile//2+.006)/4
                v1=1-(tile//2+.994)/4
                face([x,x+1,x+3,x+2],[(u0,v0),(u0,v1),(u1,v1),(u1,v0)],1)

    inner=[]
    crown=[]
    for idx,(z,x,y,h) in enumerate(BOUGHS):
        rnd=Random(6541+idx)
        u=rnd.uniform
        a,rad=stem(z)
        # A few long windward and leeward twigs still define the original
        # depth. Shorten the other tiers in profile, keeping the front spread.
        depth=1.0 if idx in {8,13} else (.74 if idx>2 else .89)
        end=V((x,a.y+(y-a.y)*depth,h))
        reach=(V((x,y,h))-a).length
        arm=(end-a).normalized()
        side=UP.cross(arm).normalized()
        age=min(1,reach/1.48)
        # The heartwood runs well into the terminal spray. Forks begin on the
        # interpolated surface of a bough at every tier, never on empty air.
        sweep=u(-.125,.13)*age
        arch=(.091 if idx<2 else u(-.118,.074))*age
        def line(t):
            return a.lerp(end,t)+(UP*arch+side*sweep)*(4*t*(1-t))+UP*(.038*sin(2*pi*t)*age)
        steps=(4 if reach>1.1 else 3)+tier
        points=[line(.83*j/steps) for j in range(steps+1)]
        radius=min(rad*.6,.013+.027*age)
        wood(points,[radius*(1-.86*(j/steps)**.67) for j in range(steps+1)],(3,4,5)[tier])
        if z>=4.61 and z<=6.51:
            crown.append((points,arm,side))
        def fan(p,d,length,tip=False,redistribute=False):
            endp=p+d.normalized()*length*(1.045 if tip else 1.24)
            tile=rnd.choice([0,1,2,3,4,5] if z<5.25 else [1,2,3,4,6,7])
            if tip and z>5.1:tile=rnd.choice([3,6,7])
            turn,width,curve=u(-1.70,1.70),length*u(.275,.368),length*u(.015,.122)
            if redistribute:
                inner.append((tile,turn,width,curve,length))
            else:
                card(p,endp,tile,turn,width,curve)
        # Larch lateral shoots divide towards the light. Lower short shoots hang.
        for j in range(round(4+8.5*age)):
            f=(j+u(.16,.89))/round(4+8.5*age)
            start=.087 if z>=5.23 else .225
            p=along(points,start+f*(.995-start))
            polarity=(-1 if (idx+j)%2 else 1)
            droop=u(-1.12,.53)+.39*(1-age)
            if j%4==0:droop-=.44*age
            d=arm*u(.50,1.12)+side*(polarity*u(.19,.97))+UP*droop
            length=(.121+.362*age)*u(.72,1.20)*(1-.41*f*f)
            fan(p,d,length)
        fan(along(points,.915),end-along(points,.915),(end-along(points,.915)).length*1.09,True)
        for j in range(2 if reach>1.13 else 1 if reach>.69 else 0):
            f=u(.35,.51)+.185*j
            p=along(points,f)
            sign=(-1 if (idx+j)%2 else 1)
            length=reach*u(.235,.321)
            delta=(arm*.88+side*sign*.82+UP*u(-.58,.28)).normalized()*length
            q=p+delta
            fork=[p,p+delta*.49+UP*.041,q]
            wood(fork,[radius*.49,radius*.31,.005],3)
            for k in range(4):
                t=u(.25,.37)+k*.20
                pt=along(fork,t)
                d=delta.normalized()+UP*u(-1.02,.64)+side*u(-.46,.48)
                # Transfer redundant sprays from crowded lower forks to short
                # shoots in the upper crown. Keep the drooping lowest arm intact.
                transfer=(2<=idx<=19 and k==1) or (4<=idx<=12 and k==2 and j==0)
                fan(pt,d,u(.24,.421)*sqrt(age),redistribute=transfer)
            # Sparse vertical extensions break the contour at exposed older tips.
            if j==0 and idx in (0,3,6,8,11,12,14,19):
                p=along(points,.73)
                card(p,p+arm*.092-UP*(.25+.07*age),idx%4,idx*.92,.068,.024)
    # Two staggered ranks of short shoots on the inner wood, with intermittent
    # openings between whorls. Project partly across the central leader.
    for i,(tile,twist,width,bow,length) in enumerate(inner):
        n=i%len(crown)
        pts,arm,side=crown[n]
        odd=i//len(crown)
        p=along(pts,.075+.123*odd+.059*sin(i*1.852))
        d=arm*(.35+.28*cos(i*2.4))+side*((-1)**(n+odd))*.75+UP*(.34+.61*sin(3.46*i))
        extent=min(length*1.35,.403)
        card(p,p+d.normalized()*extent,1+(tile+n)%6,twist,width*.946,bow)
    # Tufted leading bud with a short whorl around its foot. The innermost
    # sprays rise upright, the lower spurs open broadly toward the sides.
    for j in range(16):
        yaw=j*2.39996
        radius=(.208,.169,.12,.052)[j//4]
        p,r=stem((6.43,6.59,6.73,6.815)[j//4]+.023*(j%4))
        tip=(6.76,6.925,7.032,7.121)[j//4]+.028*sin(j*3.84)
        end=p+V((radius*cos(yaw),radius*sin(yaw),tip-p.z))
        card(p,end,(3,6,7,4)[j%4],j*1.137,.091+.013*cos(j*1.4),.021)
    lo,hi=[list(map(fn,zip(*verts))) for fn in (min,max)]
    # Retain the original trunk placement under asymmetrical crown extents.
    def fit(v,i):
        anchor=(.121,.048,0)[i]
        edge='lo' if v<anchor else 'hi'
        current=lo if edge=='lo' else hi
        return anchor+(v-anchor)*(SPEC[edge][i]-anchor)/(current[i]-anchor)
    scaled=[[fit(v,i) for i,v in enumerate(p)] for p in verts]
    mats=[material('Larix scales',False),material('Larix summer shoots',True)]
    result=op_create_mesh(dict(name='Alpine / Larix decidua',vertices=scaled,faces=faces,
            materials=[m.name for m in mats],materialIndices=slots,uvs={'Larch atlas':uvs},smooth=True))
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

tiers=['019','019-medium','019-high']
for name in sys.argv[sys.argv.index('--')+1:]:
    build(name,tiers.index(name))
