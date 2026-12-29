"""MifBlender #005. Armless larch bench, reclined mild-steel frame and windswept snow."""
import bpy,sys,json
from math import tau,sin,cos,sqrt
from mathutils import Vector as V
from pathlib import Path
from collections import Counter
sys.path[:0]=[str(Path(__file__).parent),'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons']
from MifBlender.ops_create import op_create_mesh
from layout import *
SPEC=json.loads((OUT.parent/'spec.json').read_text())['005']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
UP=(Y*.208+Z).normalized()
FRONT=X.cross(UP)
regions={'granite':(1536,0,512,384),'snow':(1536,384,512,256),
         'iron':(1536,640,256,384),'ends':(1792,640,256,192),'steel':(1792,832,256,192)}
def face(points,m,uv):
    ox,oy,w,h=(0,m*128,1536,128) if isinstance(m,int) else regions[m]
    tex=[((ox+2.5+u*(w-5))/2048,1-(oy+2.5+(1-v)*(h-5))/1024) for u,v in uv]
    assert all(.0<q<1 for p in tex for q in p)
    uvs.append(tex)
    faces.append([vertices.setdefault(tuple(round(c,7) for c in p),len(vertices)) for p in points])
    smooth.append(m in ('snow','steel'))
    tris[part]+=len(points)-2
def quad(points,m,va=0,vb=1,ua=0,ub=1):
    face(points,m,[(ua,va),(ub,va),(ub,vb),(ua,vb)])
def bolt(c,n,r,teeth,depth):
    v=n.cross(X)
    def ring(R,h):return [c+n*h+R*(X*cos(j*tau/teeth)+v*sin(j*tau/teeth)) for j in range(teeth)]
    bottom=ring(r,-.00035)
    if tier==2 and r>.015:
        upper=ring(r*.82,depth*.64)
        for i in range(teeth):quad([bottom[i-1],bottom[i],upper[i],upper[i-1]],'steel')
        bottom=upper
    for i in range(teeth):
        face([bottom[i-1],bottom[i],c+n*depth],'steel',[(0,0),(1,0),(.45,1)])
def slat(i,c,axis,normal,width,thick,length):
    # Each log is planed to an eight-sided section and grain follows the long axis.
    w,t,l=width/2,thick/2,length/2
    e=.011 if i<3 else .009
    profile=[(-w+e,-t),(w-e,-t),(w,-t+e),(w,t-e),(w-e,t),(-w+e,t),(-w,t-e),(-w,-t+e)]
    def pos(u,v,s):return c+X*s+axis*u+normal*v
    dl=.012 if tier else 0
    left=[pos(u,v,-l+dl) for u,v in profile]
    right=[pos(u,v,l-dl) for u,v in profile]
    for j in range(8):
        a=(j+1)%8
        pts=[left[j],left[a],right[a],right[j]]
        if i==5 and j==3:
            face(pts,5,[(0,.99),(0,.908),(1,.908),(1,.99)])
        elif j==4:
            uv=[(.5+p/length,.5+u/width) for p,u in [(-l+dl,profile[j][0]),(-l+dl,profile[a][0]),(l-dl,profile[a][0]),(l-dl,profile[j][0])]]
            face(pts,i,uv)
        else:
            # Alternate the end and reverse faces, avoid mirroring the seat frost.
            b=.036+((i*17+j*3)%33)*.01
            v=.60 if j==0 else .265 if j in (2,6) else .114
            start,end=(.986,.021) if i in (2,5) else (.015,.985)
            if j==0 and i==5:b=.322
            face(pts,6+(i+j)%2,[(start,b),(start,b+v),(end,b+v),(end,b)])
    # Saw cuts are distinct from long grain. Upper tiers chamfer both cut ends too.
    for end,sign in ((left,-1),(right,1)):
        def cut(pts):
            if sign<0:pts=pts[::-1]
            # Six individual heartwood sections in the original 256 x 192 region.
            xa,ya=i%2,i//2
            uv=[]
            for q in pts:
                u=.5+(q-c).dot(axis)/width
                v=.5+(q-c).dot(normal)/thick
                if sign<0: u=1-u
                uv.append(((xa+.03+.94*u)/2,(2-ya+.052+.896*v)/3))
            face(pts,'ends',uv)
        if tier:
            cap=[pos(s*(w-e),b*(t-e),sign*l) for s,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            for j in range(4):
                a=(j+1)%4
                pts=[end[2*j],end[2*j+1],cap[a],cap[j]]
                corner=[end[2*j+1],end[(2*j+2)%8],cap[a]]
                if sign<0:pts.reverse();corner.reverse()
                quad(pts,7,.2,.38,.13,.93)
                face(corner,7,[(.43,.12),(.61,.12),(.55,.27)])
            cut(cap)
        else:cut(end)
def foot(u):
    # Hand-dressed chamfers on a slightly tapered monolithic foot.
    def band(w,d,bevel,z):
        p=[(-w+bevel,-d),(w-bevel,-d),(w,-d+bevel),(w,d-bevel),(w-bevel,d),(-w+bevel,d),(-w,d-bevel),(-w,-d+bevel)]
        return [V((u+x+.0024*sin(j*8+u*4),y-.020+.005*cos(j*5+u),z)) for j,(x,y) in enumerate(p)]
    bands=[band(.099,.21,.026,0),band(.128,.246,.029,.041)]
    if tier:bands.append(band(.123,.230,.025,.399))
    bands.append(band(.114,.222,.022,.42))
    for lo,hi in zip(bands,bands[1:]):
        for j in range(8):
            a,b=lo[j-1],lo[j]
            offset=.117+((j*.233+u)%1)*.103
            quad([a,b,hi[j],hi[j-1]],'granite',lo[0].z/.42,hi[0].z/.42,offset,offset+(a-b).length/.605)
    face(bands[-1],'granite',[(.5+(p.x-u)*1.32,.5+p.y*1.78) for p in bands[-1]])
def brace(u):
    def band(z,front,back):
        return [V((u+s*.044,d,z)) for s,d in [(-1,front),(1,front),(1,back),(-1,back)]]
    bands=[band(.337,.189,.242),band(.412,strap(.412)-.0008,.240),band(.978,strap(.978)-.0008,.3409)]
    for lo,hi in zip(bands,bands[1:]):
        for j in range(4):
            quad([lo[j-1],lo[j],hi[j],hi[j-1]],'iron',(lo[0].z-.337)/.641,(hi[0].z-.337)/.641,.12,.914)
    quad(bands[0][::-1],'iron')
    quad(bands[-1],'iron')
    bolt(V((u,.241,.37)),Y,.0123,4 if tier==0 else 6,.005)
    for z in BACK:
        c=V((u,rear(z),z))
        bolt(c+FRONT*.0275,FRONT,.0174,[6,8,8][tier],.009)
        # Rear face follows the strap incline.
        by=.240+(.3409-.240)*(z-.412)/.566
        bolt(V((u,by,z)),-FRONT,.017,[6,8,8][tier],.009)
    if tier:
        for y in SEAT:
            if u<0:continue
            bolt(V((u,y,.49)),Z,.0143,6,.005)
def remnant(n):
    # Longitudinal profiles keep the drift's crest tied into the dressed stone.
    # Both ends feather to a single point, and the skirt closes onto a flat sole.
    from math import exp
    def coat(points,sole=False):
        face(points,'snow',[(.065+(p.x-.79)*2.5,.114+(p.y+.158)*2.11) for p in points])
        if sole:smooth[-1]=False
    start=V((.819,-.134,0))
    end=V((.827,.205,0))
    rows=[]
    for j in range(1,n):
        t=j/n
        y=-.134+.339*t
        fringe=sin(t*tau*.5)**.68
        bulge=.4+.6*exp(-((t-.691)/.234)**2)
        h=(.044+.113*bulge**1.22)*fringe*(1+.046*sin(26*t))
        half=.822+(.072+.067*bulge)*fringe
        reach=.851+(.166+.122*bulge)*fringe*(1+.039*sin(33*t))
        rows.append([V((.819,y,h)),V((half,y+.004*sin(t*19),h*(.692+.062*cos(18*t)))),
                     V((reach,y+.004*cos(t*23),0)),V((.812,y,0))])
    for j in range(3):
        coat([start,rows[0][j+1],rows[0][j]],j==2)
        for a,b in zip(rows,rows[1:]):
            coat([a[j],a[j+1],b[j+1],b[j]],j==2)
        coat([rows[-1][j],rows[-1][j+1],end],j==2)

def drift(idx,count):
    x,y,rx,ry,height,slope,phase=BANKS[idx]
    base=.489
    rings=[]
    for radius,depth in ((1,0),(.64,.729)):
        points=[]
        for j in range(count):
            angle=j*tau/count
            edge=1+.106*sin(angle*5+phase)+.064*sin(angle*9-2*phase)+.036*cos(angle*14+phase)
            a=cos(angle)*radius*edge
            b=sin(angle)*radius*edge
            X0=x+rx*a
            Y0=y+ry*b+slope*rx*a
            if idx==1:Y0=min(Y0,.185)
            if idx==0:
                X0=max(-.975,X0)
                Y0=max(-.315,Y0)
            Z0=base+height*depth*(1+.093*cos(angle*4+phase)+.084*sin(angle*3+phase))
            if idx==0 and depth:
                Z0=base+(Z0-base)*(.93+.11*sin(3*angle)+.064*cos(7*angle))
                X0-=.021
            points.append(V((X0,Y0,Z0)))
        rings.append(points)
    def patch(pts):
        face(pts,'snow',[(.5+.376*(p.x-x)/rx,.5+.366*(p.y-y)/ry) for p in pts])
    lo,hi=rings
    center=V((x+rx*.074*cos(phase),y+ry*.119*sin(phase),base+height))
    for j in range(count):
        patch([lo[j-1],lo[j],hi[j],hi[j-1]])
        patch([hi[j-1],hi[j],center])
def dust(count):
    # Broad rounded crest, overhanging the upper chamfer. The snow wraps
    # both edges, leaving a blue-grey rim before the worn wood underneath.
    prev=None
    for j in range(count+1):
        f=j/count
        x=-.956+1.912*f
        if j==1:x=-.898
        if j==count-1:x=.903
        y=rear(.997)
        edge=j in (0,count)
        h=.997 if edge else 1.032+.0034*sin(x*13)+.0019*cos(31*x)
        foot=.984+.0031*sin(17*x)+.0031*cos(31*x) if not edge else .995
        r=.024 if edge else .0345+.003*sin(27*x)
        row=[V((x,y-r,foot)),V((x,y-r*.67,h-.002)),
             V((x,y+r*.43,h)),V((x,y+r*.93,.986+.003*sin(x*16)))]
        if prev:
            for q in range(3):
                pts=[prev[q],row[q],row[q+1],prev[q+1]]
                quad(pts,'snow',[.005,.34,.66][q],[.34,.66,.995][q],(prev[0].x+1)/2,(x+1)/2)
        prev=row
def build():
    global part
    part='timber'
    for i,y in enumerate(SEAT):slat(i,V((0,y,.455)),Y,Z,.16,.07,1.98)
    for i,z in enumerate(BACK):slat(3+i,V((0,rear(z),z)),UP,FRONT,.11,.055,1.94)
    for u in FIX:
        part='granite';foot(u)
        part='iron';brace(u)
    part='snow'
    for i,n in enumerate([(14,9,7),(23,12,9),(28,16,12)][tier]):drift(i,n)
    dust([5,10,13][tier])
    remnant([8,10,13][tier])
def save(stem):
    raw=list(vertices)
    lo=list(map(min,zip(*raw)))
    hi=list(map(max,zip(*raw)))
    # The rightmost remnant controls the original asymmetric envelope, not the wood.
    def scale(a,j):
        if j==0:
            if a<.99:return a
            return .99+(a-.99)*(.13410/(hi[0]-.99))
        if j==1 and a>.318:return .318+(a-.318)*(.0229/(hi[1]-.318))
        if j==2 and a>1.011:return 1.011+(a-1.011)*(.02483/(hi[2]-1.011))
        return a
    pts=[[scale(p[j],j) for j in range(3)] for p in raw]
    cap=int(SPEC['cap']*(1+tier*.5))
    print('MifBlender',stem,sum(tris.values()),cap,tris,lo,hi,flush=True)
    assert sum(tris.values())<=cap
    for fn,key in [(min,'lo'),(max,'hi')]:
        assert all(abs(fn(v)-target)<.001 for v,target in zip(zip(*pts),SPEC[key]))
    m=bpy.data.materials.new('Alpine | Silvered larch and compressed snow')
    m.use_nodes=True
    nodes=m.node_tree
    tex=nodes.nodes.new('ShaderNodeTexImage')
    im=bpy.data.images.load(str(TEMP/'larch005.jpg'))
    im.pack()
    tex.image=im
    tex.location=(-510,120)
    bs=nodes.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.76
    bs.inputs['Specular IOR Level'].default_value=.185
    nodes.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    res=op_create_mesh(dict(name='Alpine | Trail bench',vertices=pts,faces=faces,uvs={'Larch 005':uvs},materials=[m.name],materialIndices=[0]*len(faces),smooth=smooth))
    assert not res.get('zeroAreaFaces'),res
    obj=bpy.data.objects[res['name']]
    mesh=obj.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==sum(tris.values())
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(stem+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)
for stem in sys.argv[sys.argv.index('--')+1:]:
    tier=['005','005-medium','005-high'].index(stem)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    vertices={};faces=[];uvs=[];smooth=[];tris=Counter()
    build()
    save(stem)
