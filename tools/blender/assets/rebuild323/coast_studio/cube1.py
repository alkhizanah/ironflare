"""Studio recipe for the Cycladic cottage. Right-handed local axes on each elevation."""
from math import sin,cos,pi
from layout import charts,ATLAS,openings

height,charts213 = charts(213)
verts,polys,coords,mats = [],[],[],[]
indices = {}
side = 0
W = 2.14
END = -.15657
UV = ((0,0),(1,0),(1,1),(0,1))
def world(p):
    x,y,z = p
    y -= W
    return ((x,y,z),(-y,x,z),(-x,-y,z),(y,-x,z))[side]

def face(points, mat, uv=None):
    if uv is None:
        uv = UV if len(points)==4 else [(.5+.47*cos(2*pi*i/len(points)), .5+.47*sin(2*pi*i/len(points))) for i in range(len(points))]
    x,y,w,h = charts213[mat]
    coords.extend([((x+4+(w-8)*u)/ATLAS, (y+4+(h-8)*v)/height) for u,v in uv])
    pts=[]
    for p in points:
        pt=tuple(round(c,6) for c in world(p))
        if pt not in indices:
            indices[pt]=len(verts)
            verts.append(pt)
        pts.append(indices[pt])
    assert len(pts)==len(set(pts)),points
    polys.append(pts)
    mats.append({'glass':1,'iron':2,'brass':2}.get(mat,0))

def panel(l,r,a,b,y):
    return [(l,y,a),(r,y,a),(r,y,b),(l,y,b)]
def plan(l,r,f,b,z):
    return [(l,f,z),(r,f,z),(r,b,z),(l,b,z)]
def strip(a,b,mat,skip=(),mapping=None):
    for j in range(len(a)):
        if j in skip:
            continue
        k=(j+1)%len(a)
        vs=[a[j],a[k],b[k],b[j]]
        face(vs,mat,mapping(vs) if mapping else None)
def box(l,r,f,b,z,t,mat,skip='B',front=None):
    lo,hi=plan(l,r,f,b,z),plan(l,r,f,b,t)
    if 'd' not in skip:face(lo[::-1],mat)
    if 'u' not in skip:face(hi,mat)
    for i,k in enumerate('FrBl'):
        if k not in skip:
            j=(i+1)%4
            face([lo[i],lo[j],hi[j],hi[i]],front if i==0 and front is not None else mat)

def course(l,r,f,b,z,t,mat,edge=.016,top=True):
    """Hand-dressed projecting horizontal slab with a cut arris."""
    a=plan(l+edge,r-edge,f+edge,b-edge,z)
    m=plan(l,r,f,b,z+edge)
    n=plan(l,r,f,b,t-edge)
    p=plan(l+edge,r-edge,f+edge,b-edge,t)
    face(a[::-1],mat)
    strip(a,m,mat)
    strip(m,n,mat)
    strip(n,p,mat)
    if top:face(p,mat)

def trim(l,r,z,t,f,b,mat,edge):
    a = panel(l,r,z,t,b)
    m = panel(l,r,z,t,f+edge)
    n = panel(l+edge,r-edge,z+edge,t-edge,f)
    strip(a,m,mat)
    strip(m,n,mat)
    face(n,mat)

def pin(x,y,z,r,mat,n=6):
    # Domed rivet or turned knob, facing out of the plane of the door.
    def ring(depth,size):
        return [(x+size*cos(i*2*pi/n),depth,z+size*sin(i*2*pi/n)) for i in range(n)]
    a=ring(y,r*.83)
    b=ring(y-r*.63,r)
    c=ring(y-r*1.27,r*.56)
    strip(a,b,mat)
    strip(b,c,mat)
    face(c,mat)

def walluv(points):
    return [(.5+x/(W*2),z/3.5) for x,y,z in points]

def facade():
    holes = openings(213,side)
    cuts = sorted({0,3.5,*[z for _,b,_,h,_,_ in holes for z in (b,b+h)]})
    for a,b in zip(cuts,cuts[1:]):
        spans=sorted([(x-w/2,x+w/2) for x,z,w,h,_,_ in holes if z<(a+b)/2<z+h])
        for l,r in zip([-W+.035]+[s[1] for s in spans],[s[0] for s in spans]+[W-.035]):
            pts=panel(l,r,a,b,0)
            face(pts,side,walluv(pts))
    # A 35 mm weathered arris rather than a razor edge where façades meet.
    vs=[(W-.035,0,0),(W,.035,0),(W,.035,3.5),(W-.035,0,3.5)]
    face(vs,side,walluv(vs))
    spans=[(x-.609,x+.609) for x,_,_,_,k,_ in holes if k=='door']
    for l,r in zip([-W-.03]+[s[1] for s in spans],[s[0] for s in spans]+[W+.03]):
        p=panel(l,r,0,.198,-.03)
        face(p,side,walluv(p))
        face([(l,-.03,.198),(r,-.03,.198),(r,0,.219),(l,0,.219)],'wash')
    for x,z,w,h,k,_ in holes:
        l,r=x-w/2,x+w/2
        t=z+h
        d=.205 if k=='door' else .24
        outer=panel(l,r,z,t,0)
        inner=panel(l+.021,r-.021,z+.008,t-.021,.034)
        end=panel(l+.021,r-.021,z+.008,t-.021,d)
        strip(outer,inner,'wash')
        strip(inner,end,'limestone')
        strip(end,panel(l+.07,r-.07,z+.065,t-.07,d-.023),'dark')
        if k=='door':
            doorway(x,l,r,z,t,d)
        else:
            window(x,l,r,z,t,d)
    if side in (0,2):
        lamp(-.025 if side==0 else .025)
        x=.045 if side==0 else -.045
        box(x-.119,x+.119,-.044,.005,2.918,3.155,'limestone')
        lo=panel(x-.105,x+.105,2.931,3.143,-.044)
        hi=panel(x-.085,x+.085,2.951,3.123,-.061)
        strip(lo,hi,'wash')
        inn=panel(x-.077,x+.077,2.959,3.115,-.046)
        strip(hi,inn,'reveal')
        face(inn,'oak')
    elif side==3:
        box(1.58,1.745,-.06004,.006,3.156,3.27,'limestone')
        face(panel(1.603,1.722,3.177,3.249,-.0607),'soot')

def doorway(x,l,r,z,t,d):
    course(l-.15,r+.15,END,.042,0,z,'limestone',.018)
    for a in (l-.083,r-.025):
        box(a,a+.108,-.045,.003,.132,t,'wash','Bdu')
    course(l-.115,r+.115,-.075,.031,t,t+.122,'limestone',.014)
    l+=.064
    r-=.064
    z+=.049
    t-=.061
    h=t-z
    w=r-l
    y=d-.019
    def mapdoor(points):
        return [((a-l)/w,(b-z)/h) for a,_,b in points]
    def section(a,b,c,e):
        vs=panel(l+w*a,l+w*b,z+h*c,z+h*e,y)
        face(vs,'door',mapdoor(vs))
    # Fully inset raised panels, with grain continuing across the sculpted field.
    last=0.
    for a,b in [(.061,.25),(.29,.466),(.526,.946)]:
        section(0,1,last,a)
        last=b
        for p,q in [(0,.092),(.451,.549),(.908,1)]:
            section(p,q,a,b)
        for p,q in [(.092,.451),(.549,.908)]:
            def frame(E,Y):return panel(l+w*p+E,l+w*q-E,z+h*a+E,z+h*b-E,Y)
            near=frame(0,y)
            far=frame(.025,y+.032)
            strip(near,far,'door',mapping=mapdoor)
            if tier:
                beaded=frame(.049,y+.011)
                strip(far,beaded,'door',mapping=mapdoor)
                far=beaded
            face(far,'door',mapdoor(far))
    section(0,1,last,1)
    pin(r-.077,y,z+1.106,.044,'brass',6+2*tier)
    if tier:
        box(r-.111,r-.042,y-.009,y+.001,z+1.002,z+1.179,'iron')
        pin(r-.076,y-.008,z+1.041,.009,'soot',4)
    if tier==2:
        for a in (.203,1.004,1.99):
            box(l-.019,l+.008,y-.028,y+.021,z+a,z+a+.103,'brass','B')
        for a in (l-.027,r+.002):
            trim(a,a+.027,z,t,y-.028,d-.007,'paint',.005)

def window(x,l,r,z,t,d):
    course(l-.102,r+.102,END,.041,z-.103,z,'limestone',.017)
    course(l-.109,r+.109,-.07,.016,t,t+.118,'wash',.012)
    z0,z1=z+.061,t-.066
    m=(z0+z1)*.5
    a,b=l+.064,r-.064
    face(panel(a,b,z0,z1,d-.017),'glass')
    for x0,x1 in [(a-.008,a+.029),(b-.029,b+.008),(x-.035,x+.035)]:
        box(x0,x1,d-.064,d-.016,z0,z1,'paint','Bdu')
    for zc in (z0+.017,m,z1-.017):
        box(a,b,d-.054,d-.015,zc-.017,zc+.017,'paint','Blr')
    if tier:
        box(x-.005,x+.005,d-.069,d-.062,z0,z1,'dark','Bdu')
    if tier==2:
        for x0 in (a+.029,b-.042,x-.048,x+.035):
            box(x0,x0+.013,d-.04,d-.018,z0+.033,z1-.033,'light','Bdu')
    for sign in (-1,1):
        shutter((l if sign<0 else r)+sign*.041,sign,z,t)

def shutter(hinge,s,z,t):
    w=.394
    l,r=sorted((hinge,hinge+s*w))
    # Leaves stand off the wall. The free edge tips slightly towards the viewer.
    def y(x):return -.090-(x-hinge)*s*.084
    def leaf(a,b,c,e,depth=0):
        return [(x,y(x)+depth,v) for x,v in ((a,c),(b,c),(b,e),(a,e))]
    def st(points):
        return [((x-l)/w,(v-z)/(t-z)) for x,_,v in points]
    def wood(a,b,c,e):
        vs=leaf(a,b,c,e)
        face(vs,'fluted',st(vs))
    back=leaf(l,r,z,t,.062)
    face(back[::-1],'dark')
    strip(back,leaf(l,r,z,t),'paint')
    a,b=l+.048,r-.048
    m=(z+t)/2
    wood(l,a,z,t)
    wood(b,r,z,t)
    for c,e in [(z,z+.09),(m-.055,m+.055),(t-.09,t)]:
        wood(a,b,c,e)
    for c,e in [(z+.09,m-.055),(m+.055,t-.09)]:
        strip(leaf(a,b,c,e),leaf(a,b,c,e,.053),'dark')
        face(leaf(a,b,c,e,.053),'dark')
        for j in range(6):
            low = c+(e-c)*j/6
            top = c+(e-c)*(j+1)/6
            # Angled slats with a small vertical gap, overlapping the dark backing.
            p=leaf(a,b,low+.003,top-.001,.003)
            pts=[p[0],p[1],(b,y(b)+.046,top-.001),(a,y(a)+.046,top-.001)]
            uv=[(.085,.06+j*.143),(.915,.06+j*.143),(.915,.185+j*.143),(.085,.185+j*.143)]
            face(pts,'light' if j%3==0 else 'paint',uv)
            if tier:
                face([(a,y(a)+.006,low-.004),(b,y(b)+.006,low-.004),pts[1],pts[0]],'light',uv)
    for c in (z+.10,t-.10):
        u=hinge-s*.017
        box(u-.018,u+.018,-.104,.004,c-.046,c+.046,'iron','B')
        if tier or side==0:
            a,b=sorted((u,u+s*.089))
            box(a,b,-.106,-.088,c-.016,c+.016,'iron','B')
            if tier==2:
                pin(u+s*.067,-.106,c,.010,'brass',4)
    if tier:
        u=hinge+s*.218
        box(u-.014,u+.014,y(u)-.019,y(u)+.003,z-.048,z+.06,'iron')
        if tier==2:pin(u,y(u)-.018,z+.018,.013,'brass',4)


def lamp(x):
    # Half-octagonal wall lantern with a folded metal hood and a turned finial.
    n=4+tier
    def cap(r,z):
        return [(x-r*cos(pi*i/n),-.026-r*sin(pi*i/n),z) for i in range(n+1)]
    foot=cap(.03,2.052)
    rail=cap(.085,2.095)
    rim=cap(.112,2.304)
    lip=cap(.13,2.316)
    crown=cap(.041,2.39)
    strip(foot,rail,'iron',skip=(n,))
    strip(rail,rim,'amber',skip=(n,))
    strip(rim,lip,'iron',skip=(n,))
    strip(lip,crown,'iron',skip=(n,))
    face(crown,'iron')
    box(x-.063,x+.063,-.029,.005,2.068,2.396,'iron','B')
    pin(x,-.035,2.415,.038,'iron',4+tier)
    if tier:
        strip(cap(.081,2.085),cap(.089,2.107),'iron',skip=(n,))
        strip(cap(.116,2.290),cap(.124,2.305),'iron',skip=(n,))
    if tier==2:
        for j in range(1,n):
            theta=j*pi/n
            def p(r,z,dx):
                return x-r*cos(theta)+dx*sin(theta),-.026-r*sin(theta)-dx*cos(theta),z
            face([p(.089,2.09,-.006),p(.089,2.09,.006),p(.117,2.302,.006),p(.117,2.302,-.006)],'iron')

def roof():
    global side
    side=0
    # Mitred coping, inside return and tiled floor of the roof terrace.
    def square(q,z):
        return plan(-q,q,W-q,W+q,z)
    rings=[(2.14,3.5),(2.18,3.506),(2.20004,3.529),(2.20004,3.598),
           (2.18,3.626),(1.936,3.626),(1.916,3.608),(1.916,3.31)]
    for i in range(len(rings)-1):
        strip(square(*rings[i]),square(*rings[i+1]),'wash' if i in (3,4) else 'lid')
    face(square(1.916,3.31),'tiles')
    face(square(W,0)[::-1],'shadow')
    # Rear-left chimney, weathered square flue and vented pyramidal hood.
    x,y=-1.412,W+1.473
    def cap(w,z): return plan(x-w,x+w,y-w,y+w,z)
    strip(cap(.344,3.31),cap(.302,4.304),'wash')
    course(x-.362,x+.362,y-.362,y+.362,4.304,4.39,'limestone')
    box(x-.16,x+.16,y-.16,y+.16,4.39,4.505,'soot','du')
    for dx in (-.228,.228):
        for dy in (-.228,.228):
            box(x+dx-.048,x+dx+.048,y+dy-.048,y+dy+.048,4.39,4.504,'wash','du')
    face(cap(.338,4.504)[::-1],'limestone')
    strip(cap(.338,4.504),cap(.35,4.551),'wash')
    strip(cap(.35,4.551),cap(.058,4.70),'lid')
    face(cap(.058,4.70),'lid')
    if tier:
        strip(cap(.344,3.31),cap(.379,3.326),'reveal')
        strip(cap(.379,3.326),cap(.336,3.449),'wash')

def build():
    global side
    for side in range(4):
        facade()
    roof()
    mesh=bpy.data.meshes.new('Limewashed masonry and blue joinery')
    mesh.from_pydata(verts,[],polys)
    mesh.update()
    obj=bpy.data.objects.new('Chora 213',mesh)
    bpy.context.scene.collection.objects.link(obj)
    albedo=bpy.data.images.load('/home/siduck/ssd/tmp/coast_studio/limewash213.jpg')
    albedo.pack()
    for label,roughness,metalness in [('Lime and painted timber',.80,0),('Sea glass',.28,0),('Patinated fittings',.48,.54)]:
        mat=bpy.data.materials.new('Chora 213 | '+label)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-310,390)
        tx.image=albedo
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metalness
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',mats)
    uv=mesh.uv_layers.new(name='Chora')
    uv.data.foreach_set('uv',[e for pair in coords for e in pair])
    assert not mesh.validate(verbose=True)
    count=sum(len(p)-2 for p in polys)
    for bound,func in [('lo',min),('hi',max)]:
        actual=list(map(func,zip(*verts)))
        assert all(abs(a-b)<.002 for a,b in zip(actual,spec[bound])),(bound,actual)
    assert count<=limit,(count,limit)
    return count
result=build()

