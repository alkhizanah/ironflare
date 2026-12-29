"""Avalanche probe, rescue shovel and freshly cut drift. Build via build.sh."""
from pathlib import Path
import bpy,json,os,sys
from random import Random
from mathutils import Vector as V
from math import tau,cos,sin
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
OUT=Path.home()/'ssd/ironflare/rebuild323/mif'
SPEC=json.loads((OUT.parent/'spec.json').read_text())['028']
TEX=Path(os.environ['TMPDIR'])/'probe_mif'
Z=V((0,0,1))
Y=V((0,1,0))
X=V((1,0,0))
def mat(name,metal):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    tex=m.node_tree.nodes.new('ShaderNodeTexImage')
    tex.location=(-500,200)
    tex.image=bpy.data.images.load(str(TEX/(name+'.png')))
    tex.image.pack()
    bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value=.48 if metal else .84
    bs.inputs['Metallic'].default_value=.24 if metal else 0.
    bs.inputs['Specular IOR Level'].default_value=.28
    m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    return m

def build(name,tier):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts={}
    faces,uvs,slots,sm=[],[],[],[]
    def face(pts,tile=-1,uv=None,smooth=True):
        faces.append([verts.setdefault(tuple(round(x,7) for x in p),len(verts)) for p in pts])
        sm.append(smooth)
        if tile<0:
            slots.append(0)
            n=(pts[1]-pts[0]).cross(pts[2]-pts[0])
            j=max(range(3),key=lambda k:abs(n[k]))
            if uv is None:
                # Metric planar projection on the dominant side of exposed snow.
                axis1,axis2=[(1,2),(0,2),(0,1)][j]
                mid=sum((p[axis2] for p in pts))/len(pts)
                uv=[(.43+p[axis1]*.91,.763+(p[axis2]-mid)*.814) for p in pts]
        else:
            slots.append(1)
            x,y,w,h=[(0,0,128,1024),(128,0,128,512),(256,0,128,512),(384,0,128,512),(128,512,384,512)][tile]
            uv=uv or [(0,0),(1,0),(1,1),(0,1)]
            uv=[((x+1+a*(w-2))/512,1-(y+1+(1-b)*(h-2))/1024) for a,b in uv]
        uvs.append(uv)
    def stitch(a,b,tile=-1,t0=0,t1=1):
        n=len(a)
        for i in range(n):
            j=(i+1)%n
            face([a[i],a[j],b[j],b[i]],tile,None if tile<0 else [(i/n,t0),((i+1)/n,t0),((i+1)/n,t1),(i/n,t1)])
    def rod(a,b,r,n,tile,caps=True,tip=None):
        axis=(b-a).normalized()
        ex=(Y if abs(axis.y)<.975 else X).cross(axis).normalized()
        ey=axis.cross(ex)
        points=[ex*cos(tau*i/n)+ey*sin(tau*i/n) for i in range(n)]
        ring=[a+p*r for p in points]
        end=[b+p*(tip or r) for p in points]
        stitch(ring,end,tile)
        if caps:
            uv=[(.5+.45*cos(tau*i/n),.5+.45*sin(tau*i/n)) for i in range(n)]
            face(ring[::-1],tile,uv[::-1],False)
            face(end,tile,uv,False)
    # The probe, three distinct depth collars, top ferrule and open pull ring.
    base=V((-.06,.020,0))
    rod(base+Z*.333,base+Z*1.533,.021,(6,8,10)[tier],0,False)
    for z,m in [(.62,2),(.92,3),(1.22,2),(1.522,3)]:
        rod(base+Z*(z-.021),base+Z*(z+.021),.029,(5,6,7)[tier],m)
    rings=[]
    n=(12,16,20)[tier]
    cross=(4,5,6)[tier]
    for i in range(n):
        u=X*cos(tau*i/n)+Z*sin(tau*i/n)
        rings.append([base+Z*1.5777+u*(.051+.016*cos(tau*j/cross))+Y*(.017*sin(tau*j/cross)) for j in range(cross)])
    for i in range(n):stitch(rings[i-1],rings[i],3)
    # Blade top is the hinge datum. The scoop is pressed forwards on each edge.
    up=V((.225,0,.97436)).normalized()
    across=Y.cross(up)
    hinge=V((.278,-.183,.512))
    def shovel(x,z,y=0):
        return hinge+across*x+up*z+Y*y
    n=(6,8,10)[tier]
    rod(shovel(0,-.035,-.016),shovel(0,.445,-.016),.027,n,1,False)
    rod(shovel(0,-.235,-.028),shovel(0,.011,-.018),.022,n,3,True,.036)
    for sign in (-1,1):
        rod(shovel(0,.416,-.016),shovel(.099*sign,.588,-.016),.025,n-2,2,False)
    rod(shovel(-.108,.587,-.016),shovel(.108,.587,-.016),.025,n,2)
    outline=[(-.155,-.354),(0,-.354),(.155,-.354),(.155,-.077),(.105,0),(0,0),(-.105,0),(-.155,-.077)]
    def vertex(x,z,back):
        return shovel(x,z,back*.022-.032*(x/.155)**2-.051*z)
    def bladeuv(x,z):
        return x/.31+.5,1+z/.354
    A,B=[[vertex(x,z,t) for x,z in outline] for t in (0,1)]
    for i in range(len(outline)):
        face([A[i-1],B[i-1],B[i],A[i]],3,smooth=False)
    for t,sign in [(0,1),(1,-1)]:
        for side in [-1,1]:
            p=[(0,-.354),(.155*side,-.354),(.155*side,-.077),(.105*side,0),(0,0)]
            if sign*side<0:p=p[::-1]
            face([vertex(x,z,t) for x,z in p],4,[bladeuv(x,z) for x,z in p],False)
    if tier:
        for side in (-1,1):
            p=vertex(.094*side,-.04,0)
            rod(p+Y*.004,p-Y*.008,.013,n-2,0)
    # Seven surveyed points create the cut face on the near edge. Other
    # points wrap around the high rounded back and the collapsed side wall.
    corner=[(-.656,-.107),(-.512,-.362),(-.323,-.491),(-.19,-.527),(.006,-.587),
            (.22,-.519),(.417,-.444),(.552,-.274),(.585,-.10),(.53,.15),(.389,.414),
            (.122,.548),(-.136,.584),(-.37,.473),(-.51,.299),(-.622,.121)]
    cut=[(-.486,-.102),(-.385,-.303),(-.29,-.348),(-.197,-.227),(-.018,-.179),(.159,-.224),
         (.32,-.24),(.446,-.205),(.461,-.073),(.389,.128),(.305,.27),(.113,.395),
         (-.144,.419),(-.315,.323),(-.437,.199),(-.473,.096)]
    apex=V((-.077,.082,.442))
    rng=Random(672)
    def bank(a,b,f,level):
        p=V((*a,0)).lerp(V((*b,0)),f)
        p.z=level
        return p
    rings=[[],[],[],[],[]]
    for j,(a,b) in enumerate(zip(corner,cut)):
        wall=3<=j<=6
        crest=[.258,.272,.231,.262,.257,.227,.191,.171,.163,.209,.217,.231,.279,.236,.265,.249][j]
        rings[0].append(bank(a,b,.18,-.091))
        rings[1].append(bank(a,b,.014,rng.uniform(.008,.037)))
        rings[2].append(bank(a,b,.843 if wall else .49,.047 if wall else crest*.58))
        rings[3].append(bank(a,b,1,crest+.017*sin(4.5*j)))
        p=rings[3][-1].lerp(apex,rng.uniform(.37,.53))
        p.z+=rng.uniform(.026,.076)
        rings[4].append(p)
    def fray(row,amount):
        result=[]
        for i,p in enumerate(row):
            result.append(p)
            if tier and i%2==0:
                q=p.lerp(row[(i+1)%len(row)],.46)
                q+=V((rng.uniform(-amount,amount),rng.uniform(-amount,amount),rng.uniform(-amount,amount)))
                q.z=max(-.091,q.z)
                result.append(q)
        return result
    rings=[fray(row,.017 if j else .0) for j,row in enumerate(rings)]
    if tier==2:
        for j in (4,3):
            extra=[a.lerp(b,.48)+V((rng.uniform(-.024,.024),rng.uniform(-.02,.02),rng.uniform(-.018,.02))) for a,b in zip(rings[j-1],rings[j])]
            rings.insert(j,extra)
    vv=[.01,.129,.23,.455,.628] if tier<2 else [.01,.129,.23,.351,.455,.525,.628]
    for k,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(len(a)):
            j=(i+1)%len(a)
            pts=[a[i],a[j],b[j],b[i]]
            face(pts,uv=[(.50+p.x*.69,t) for p,t in zip(pts,[vv[k],vv[k],vv[k+1],vv[k+1]])]
                 if .115<=i/len(a)<.444 else None)
    for j,p in enumerate(rings[-1]):
        face([rings[-1][j-1],p,apex],uv=[(.50+v.x*.69,.834+v.y*.62) for v in [rings[-1][j-1],p,apex]])
    # Four fractured compacted chunks, plus a trail of granules.
    for i,(x,y,r,h) in enumerate([(.132,-.571,.09,.126),(.395,-.487,.128,.188),
         (.652,-.185,.109,.145),(.578,.219,.098,.13),(.232,-.534,.048,.046),(.566,-.369,.053,.041)]):
        sides=(5,5,6)[tier] if i<4 else 3
        rows=[]
        for j,(q,z) in enumerate([(1,0),(.98,.46),(.48,1)] if (tier or i<2) and i<4 else [(1,0),(.57,1)]):
            row=[]
            for k in range(sides):
                a=(k+.18*j)*tau/sides+.65*i
                d=r*q*rng.uniform(.80,1.19)
                row.append(V((x+d*cos(a),y+d*.83*sin(a),h*z*rng.uniform(.68,1.08) if z else -.012)))
            rows.append(row)
        for a,b in zip(rows,rows[1:]):stitch(a,b)
        face(rows[-1])
    lo,hi=[list(map(fn,zip(*verts))) for fn in (min,max)]
    def fit(x,j):
        return x*SPEC['lo' if x<0 else 'hi'][j]/(lo if x<0 else hi)[j]
    scaled=[[fit(x,j) if (j==2 or abs(x)>.55) else x for j,x in enumerate(p)] for p in verts]
    mats=[mat('Packed powder',False),mat('Rescue hardware',True)]
    result=op_create_mesh(dict(name='Alpine / Avalanche probe and shovel',vertices=scaled,faces=faces,
            materials=[m.name for m in mats],materialIndices=slots,uvs={'Kit':uvs},smooth=sm))
    assert not result.get('zeroAreaFaces'),result
    mesh=bpy.data.objects[result['name']].data
    mesh.calc_loop_triangles()
    count=len(mesh.loop_triangles)
    print(name,count,'triangles,',slots.count(1),'hardware faces, unscaled bounds',lo,hi,flush=True)
    assert count<=int(SPEC['cap']*(1+tier*.5))
    assert len(bpy.context.scene.objects)==1
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',export_yup=True,
                              export_image_format='AUTO',export_animations=False)

tiers=['028','028-medium','028-high']
for name in sys.argv[sys.argv.index('--')+1:]:
    build(name,tiers.index(name))
