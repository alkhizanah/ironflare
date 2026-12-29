"""Alpine twin floodlight. -Y faces the road. Z is up, in metres."""
from math import cos, sin, pi, hypot
from mathutils import Vector
from charts import W,H,CHART

verts,faces,uvs,mats,smooth=[],[],[],[],[]
lookup={}
UV=[(0,0),(1,0),(1,1),(0,1)]
def face(points,tag,uv=None,soft=False):
    n=len(points)
    if uv is None:
        uv=UV if n==4 else [(.5+.49*cos(i*2*pi/n),.5+.49*sin(i*2*pi/n)) for i in range(n)]
    assert len(uv)==n
    x,y,w,h=CHART[tag]
    uvs.extend([((x+4+(w-8)*a)/W,(y+4+(h-8)*b)/H) for a,b in uv])
    ix=[]
    for p in points:
        p=tuple(round(a,7) for a in p)
        if p not in lookup:
            lookup[p]=len(verts)
            verts.append(p)
        ix.append(lookup[p])
    assert len(set(ix))==n
    faces.append(ix)
    mats.append(1 if tag=='glass' else 2 if tag in ('lead','pad','snow','deck','trim') else 0)
    smooth.append(soft)

def bridge(a,b,tag,soft=False,wrap=False,skip=()):
    n=len(a)
    for i in range(n):
        if i in skip:continue
        j=(i+1)%n
        uv=[((i+u)/n,v) for u,v in UV] if wrap else UV
        face([a[i],a[j],b[j],b[i]],tag,uv,soft)
def rect(x,y,z,w,d):
    return [(x+i*w*.5,y+j*d*.5,z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
def block(x,y,w,d,z,h,tag,ends='du',door=False):
    a,b=rect(x,y,z,w,d),rect(x,y,h,w,d)
    if 'd' in ends:face(a[::-1],tag)
    if 'u' in ends:face(b,'deck' if tag=='pad' else tag)
    if door:
        bridge(a,b,'panel',skip=(0,))
        face([a[0],a[1],b[1],b[0]],'door')
    else:bridge(a,b,tag)
def pipe(path,r,n,tag='lead'):
    rows=[]
    for i,pt in enumerate(path):
        direction=(Vector(path[min(len(path)-1,i+1)])-Vector(path[max(0,i-1)])).normalized()
        p=direction.cross(Vector((0,1,0))).normalized()
        q=direction.cross(p)
        rows.append([Vector(pt)+r*(cos(j*2*pi/n)*p+sin(j*2*pi/n)*q) for j in range(n)])
    for a,b in zip(rows,rows[1:]):bridge(a,b,tag,True)
def count():return sum(len(f)-2 for f in faces)

def support():
    block(-.02,.23502,1.24,1.21,0,.18,'pad','u')
    block(.315,.585,.53,.47,.175,.613,'door','',True)
    block(.315,.585,.555,.497,.596,.634,'steel','u')
    # Snow thrown forward onto the plinth, and a separate drift on the box lid.
    for x,y,z,w,d,t in ((-.258,.029,.178,.394,.398,.165),(.314,.58,.633,.269,.239,.110)):
        n=(6,8,10)[tier]
        edge=[]
        for j in range(n):
            a=2*pi*j/n
            k=(.955+.04*cos(a*3)) if x<0 else .987
            if x<0:
                X=x+w*k*cos(a)*(.992+.24*cos(a))-.022
                Y=y+d*k*sin(a)*(.92+.08*sin(4*a))-.024
                edge.append((max(-.64,X),max(-.37,Y),z))
            else:
                edge.append((x+w*k*cos(a),y+d*k*sin(a),z))
        if tier:
            upper=[(x+(X-x)*.7,y+(Y-y)*.66,z+t*(.63+.125*sin(j*1.65+x))) for j,(X,Y,Z) in enumerate(edge)]
            bridge(edge,upper,'snow',True)
            edge=upper
        for j in range(n):face([edge[j-1],edge[j],(x-.016,y-.015,z+t)],'snow',soft=True)
    def mast(z,extra=0):
        k=(z-.18)/5
        x,y,r=-.26+.055*k,.05+.027*k,.151-.061*k+extra
        return [(x+r*cos(i*2*pi/N),y+r*sin(i*2*pi/N),z) for i in range(N)]
    N=(8,8,10)[tier]
    bridge(mast(.18),mast(5.167),'mast',True,True)
    for i,(z,top,dr) in enumerate([(.18,.409,.054),(2.342,2.462,.026),(4.28,4.40,.026)]):
        a,b=mast(z,dr),mast(top,dr)
        tag='steel' if not i else 'aluminium'
        bridge(a,b,tag,True,True)
        if tier or not i:bridge(b,mast(top-.005,-.001),'steel')
        if tier==2 and i:bridge(mast(z+.005,-.001),a,'steel')
    path=[(.161,.40,.59),(.127,.334,.813),(-.049,.204,1.094),(-.067,.183,1.335),(-.082,.177,5.165)]
    if tier:path.insert(2,(.086,.274,.914))
    pipe(path,.021,(3,4,5)[tier])
    if tier==2:
        for j in range(4):
            a=pi*.25+j*pi*.5
            x,y=-.258+.174*cos(a),.053+.174*sin(a)
            ring=lambda z:[(x+.026*cos(i*pi/2),y+.026*sin(i*pi/2),z) for i in range(4)]
            bridge(ring(.408),ring(.438),'steel')
            face(ring(.438),'zinc')

def rig():
    block(0,-.031,1.656,.307,5.102,5.193,'steel')
    # Diagonal tension straps share the off-centre mast joint.
    for x in (-.596,.572):
        a=rect(-.207,.057,4.782,.14,.071)
        b=rect(x,-.041,5.129,.14,.071)
        bridge(a,b,'aluminium')
    for sign in (-1,1):
        X=sign*.427
        for side in (-1,1):
            x=X+.386*side
            block(x,-.099,.034,.123,5.167,5.628,'aluminium','u')
            # Through-pin connects the inner casting to the yoke and ends in a hex head.
            n=(6,8,8)[tier]
            def loop(u,r):
                return [(X+side*u,-.1+r*cos(i*2*pi/n),5.565+side*r*sin(i*2*pi/n)) for i in range(n)]
            outside=(.43562 if sign<0 else .43359) if side==sign else .421
            bridge(loop(.342,.053),loop(outside,.052),'steel',True)
            face(loop(outside,.052),'zinc')
        if tier:
            block(X,-.099,.799,.111,5.18,5.219,'aluminium','u')
    # A second short, protected harness carries current from the rail into the backs.
    if not tier:
        for sign in (-1,1):
            x=.427*sign
            pipe([(x,.097,5.393),(x,.18,5.286),(x*.77,.102,5.18)],.018,3)
    else:
        for sign in (-1,1):
            x=.427*sign
            path=[(x,.096,5.391),(x,.191,5.354),(x*.94,.207,5.231),(x*.7,.174,5.17),(-.168,.074,5.147)]
            pipe(path,.019,3 if tier==1 else 4)

def head(sign):
    # Lamp coordinates use +D towards the road. The whole optical assembly shares
    # the pivot and tilt. The visor stays independently attached to each casting.
    x=.427*sign
    C,S=cos(.092),sin(.092)
    def pt(u,d,t):
        return (x+u,-.104-C*d-S*t,5.562-S*d+C*t)
    def casting(d,w,h,r):
        return [(u,t) for u,t in ((w-r,h),(-w+r,h),(-w,h-r),(-w,-h+r),(-w+r,-h),(w-r,-h),(w,-h+r),(w,h-r))]
    layers=[(-.233,.346,.2845,.048),(.236,.346,.2845,.048)]
    if tier:layers.insert(0,(-.261,.318,.261,.047))
    if tier==2:layers.insert(-1,(.2,.354,.293,.048))
    rows=[]
    for d,w,h,r in layers:
        outline=casting(d,w,h,r)
        points=[pt(u,d,t) for u,t in outline]
        rows.append(points)
    for a,b in zip(rows,rows[1:]):bridge(a,b,'casting')
    for k,tag in ((0,'ribbed'),(-1,'socket')):
        d,w,h,r=layers[k]
        stride=1 if k else -1
        uv=[(.5+u/(2*w),.5+t/(2*h)) for u,t in casting(d,w,h,r)]
        face(rows[k][::stride],tag,uv[::stride])
    # The full circular glass sits behind the gasket. The surrounding silver
    # ring projects in front of the lens and catches a separate specular rim.
    N=(12,16,16)[tier]
    def roundel(d,r):
        return [pt(r*cos(j*2*pi/N),d,r*sin(j*2*pi/N)) for j in range(N)]
    profile=[(.233,.27),(.282,.263),(.281,.228),(.242,.215)]
    if tier==2:profile.insert(1,(.273,.266))
    lens=[roundel(d,r) for d,r in profile]
    for j,(a,b) in enumerate(zip(lens,lens[1:])):
        tag='trim' if j==len(lens)-2 else 'bezel'
        bridge(a,b,tag,tag=='trim',True)
    middle=pt(0,.26,0)
    uv=[(.5+.499*cos(j*2*pi/N),.5+.499*sin(j*2*pi/N)) for j in range(N)]
    for j in range(N):
        face([lens[-1][j-1],lens[-1][j],middle],'glass',[uv[j-1],uv[j],(.5,.5)],True)
    # Light gauge hood with folded ends. Frontmost lip fixes overall depth.
    a=[(x-.363,-.63024,5.804),(x+.363,-.63024,5.804),(x+.352,-.281,5.824),(x-.352,-.281,5.824)]
    b=[(X,Y,Z+.023) for X,Y,Z in a]
    face(a[::-1],'trim')
    bridge(a,b,'steel',skip=(2,))
    face(b,'casting')
    if tier:
        for side in (-1,1):
            i=0 if side<0 else 1
            P=[a[i],a[3-i],(x+side*.349,-.329,5.727)]
            face(P[::(-side)],'steel')
    if tier==2:
        # Relief on the cast heat sink. Secondary ribs remain in the albedo.
        for j in (-2,0,2):
            u=.110*j
            t=-.192 if j else -.096
            def rib(v):
                return [pt(U,D,v) for U,D in ((u-.013,-.26),(u-.008,-.299),(u+.008,-.299),(u+.013,-.26))][::-1]
            lo,hi=rib(t),rib(.205)
            bridge(lo,hi,'steel',skip=(3,))
            face(hi,'steel')
            face(lo[::-1],'steel')

def snowcap():
    # Snow bridges the gap at the crown only, leaving the underside of each
    # thin projecting visor and the housing sides unobstructed.
    row=[(-.778,5.902),(-.673,5.930),(-.438,5.97592),(-.154,5.923),
         (-.01,5.903),(.206,5.945),(.473,5.961),(.69,5.938),(.779,5.909)]
    if not tier:row=row[::2]
    if tier==2:row[3]=(-.144,5.937)
    stations=[]
    for i,(x,z) in enumerate(row):
        y=-.374-.023*sin(5*i)
        b=.129+.019*cos(1.9*i)
        stations.append([(x,y,5.818+.009*sin(i)),(x,y+.038,z-.025),(x,-.095,z),(x,b-.044,z-.024),(x,b,5.827+.007*sin(i))])
    for i,(a,b) in enumerate(zip(stations,stations[1:])):
        for j in range(4):
            face([a[j],b[j],b[j+1],a[j+1]],'snow',soft=True)
        if a[0][0]<.105 and b[0][0]>-.105:
            face([a[0],a[-1],b[-1],b[0]],'snow')
    face(stations[0],'snow')
    face(stations[-1][::-1],'snow')

def make():
    for f in (support,rig,lambda:head(-1),lambda:head(1),snowcap):
        before=count();f()
        print(f.__name__,count()-before)
    n=count()
    if n>limit:raise ValueError((tier,n,limit))
    mesh=bpy.data.meshes.new('Floodlight pole')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new('017 | alpine twin flood',mesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas=bpy.data.images.load('/home/siduck/ssd/tmp/flood_studio/flood017.jpg')
    atlas.pack()
    for name,roughness,metalness in [('Fixture',.54,.34),('Reflector',.24,.38),('Snow, cement, rubber',.81,0)]:
        mat=bpy.data.materials.new('017 | '+name)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-325,375)
        tx.image=atlas
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metalness
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',mats)
    mesh.polygons.foreach_set('use_smooth',smooth)
    uv=mesh.uv_layers.new(name='flood')
    uv.data.foreach_set('uv',[v for pair in uvs for v in pair])
    assert not mesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        bounds=list(map(op,zip(*verts)))
        assert all(abs(a-b)<.002 for a,b in zip(bounds,spec[label])),(label,bounds)
    return n
result=make()
