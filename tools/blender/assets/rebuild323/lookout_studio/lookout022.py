"""Studio recipe for #022. Observation room with right-handed local façades, with Z up in metres."""
from math import pi, sin, cos
from mathutils import Vector
from charts import CHART,SIZE,TIMBER

vertices,faces,uvs,materials,soft=[],[],[],[],[]
cache={}
side=0
UV=[(0,0),(1,0),(1,1),(0,1)]
def transform(p):
    x,y,z=p
    return ((x,y,z),(-y,x,z),(-x,-y,z),(y,-x,z))[side]

def face(points,tag,uv=None,smooth=False):
    if uv is None:
        uv=UV if len(points)==4 else [(.5+.465*cos(2*pi*i/len(points)),.5+.465*sin(2*pi*i/len(points))) for i in range(len(points))]
    ox,oy,w,h=CHART[tag]
    uvs.extend([((ox+4+(w-8)*a)/SIZE,(oy+4+(h-8)*b)/SIZE) for a,b in uv])
    ix=[]
    for pt in points:
        p=tuple(round(c,6) for c in transform(pt))
        if p not in cache:
            cache[p]=len(vertices)
            vertices.append(p)
        ix.append(cache[p])
    assert len(set(ix))==len(ix),points
    faces.append(ix)
    materials.append({'glass':1,'iron':2,'latch':2,'rail':2,'plate':2,'bolt':2}.get(tag,0))
    soft.append(smooth)

def count():
    return sum(len(p)-2 for p in faces)

def horizontal(l,r,a,b,z):
    return [(l,a,z),(r,a,z),(r,b,z),(l,b,z)]
def vertical(l,r,y,a,b):
    return [(l,y,a),(r,y,a),(r,y,b),(l,y,b)]

def bridge(a,b,tag,skip=(),smooth=False):
    for j in range(len(a)):
        if j in skip:continue
        k=(j+1)%len(a)
        face([a[j],a[k],b[k],b[j]],tag,smooth=smooth)

def stock(center,vectors,mat,skip='',end=None):
    # Map the long axis down the grain on each exposed face of a sawn beam.
    axes=[Vector(a)*.5 for a in vectors]
    sizes=[v.length*2 for v in axes]
    for u,v,w,key in [(0,2,1,'f'),(1,2,0,'r'),(0,2,1,'b'),(1,2,0,'l'),(0,1,2,'u'),(0,1,2,'d')]:
        if key in skip:continue
        c=Vector(center)+axes[w]*(-1 if key in 'fld' else 1)
        su=-1 if key in 'bld' else 1
        points=[c+axes[u]*(su*i)+axes[v]*j for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        typ=end if end and sizes[w]==max(sizes) else mat
        uv=UV
        if typ in TIMBER:
            span=max(sizes[u],sizes[v])
            take=min(.998,.16+span*.155)
            shift=.5*(1+sin(sum(center)*31+u+v))*(1-take)
            uv=[(shift+take*a,b) for a,b in (UV if sizes[u]>=sizes[v] else [(b,1-a) for a,b in UV])]
        if typ=='floor':
            uv=[(a*min(1,sizes[u]/4.1),b*min(1,sizes[v]/3.25)) for a,b in UV]
        face(points,typ,uv)
def box(l,r,f,b,z,t,mat,skip='',end=None):
    stock(((l+r)/2,(f+b)/2,(z+t)/2),[(r-l,0,0),(0,b-f,0),(0,0,t-z)],mat,skip,end)

def beam(a,b,w,h,tag,skip='',end=None):
    p,q=Vector(a),Vector(b)
    X=q-p
    Y=Vector((0,0,1)).cross(X).normalized()
    Z=X.cross(Y).normalized()
    stock((p+q)*.5,[X,Y*w,Z*h],tag,skip,end)

def radius(z):
    return 2.40-.54*(z-.26)/6.985

def pier(x,y):
    def sq(r,z):
        return horizontal(x-r,x+r,y-r,y+r,z)
    if not tier:
        bridge(sq(.259,0),sq(.243,.447),'stone')
        face(sq(.243,.447),'stone')
    else:
        bridge(sq(.259,0),sq(.259,.417),'stone')
        bridge(sq(.259,.417),sq(.229,.456),'stone')
        face(sq(.229,.456),'stone')

def stud(x,y,z,r):
    loop=[(x+r*cos(i*pi*.5),y,z+r*sin(i*pi*.5)) for i in range(4)]
    for i in range(4):
        face([loop[i-1],loop[i],(x,y-.026,z)],'latch')

def post():
    # Corner shafts batter inward equally in both axes.
    pier(2.341,-2.341)
    Z=7.245
    r=radius(.43)
    q=radius(Z)
    size=.292
    stock(((r+q)/2,-(r+q)/2,(.43+Z)/2),
          [(size,0,0),(0,size,0),(q-r,r-q,Z-.43)],'pine','ud')
    box(r-.163,r+.163,-r-.163,-r+.163,.441,.649,'latch','ud')
    if tier==2:
        box(r-.188,r+.188,-r-.188,-r+.188,.452,.515,'iron','d')

def framing():
    global side
    for side in range(4):
        post()
        # Front rises right-to-left, then left-to-right, then right-to-left.
        # Quarter-turns keep opposing braces crossed in each elevation.
        for i,(z,t) in enumerate([(.615,2.91),(2.91,5.146),(5.146,7.243)]):
            s=1 if i!=1 else -1
            r=radius(z)
            q=radius(t)
            beam((s*r,-r,z),(-s*q,-q,t),.119,.142,'batten','rl')
        for z in (2.9,5.15):
            r=radius(z);y=-r-.115
            a=r+.216
            box(-a,a,y-.093,y+.064,z-.134,z+.134,'pine','f','end')
            face(vertical(-a,a,y-.093,z-.134,z+.134),'girt')
            if tier:
                for s in (-1,1):
                    box(r*s-.133,r*s+.133,y-.124,y-.088,z-.146,z+.146,'bolt','b')
        # Independent bearing plates sit over the leg heads and timber seats.
        for s in (-1,1):
            x=1.864*s
            box(x-.184,x+.184,-2.098,-1.978,7.005,7.501,'latch','bf')
            face(vertical(x-.184,x+.184,-2.098,7.005,7.501),'plate')
            if tier==2:
                for X in (x-.099,x+.099):
                    for Z in (7.108,7.397):stud(X,-2.098,Z,.043)
        # Twin X beams carry the room. Cross-joists frame to them on the other faces.
        for j,y in enumerate((-1.764,-1.964)):
            extent=2.444 if side%2==0 else 1.701
            box(-extent,extent,y-.09,y+.09,7.228,7.53,'batten' if j else 'cedar','u','end')
        if tier:
            if tier==2:
                for s in (-1,1):
                    for z in (2.9,5.15):
                        r=radius(z)
                        stud(s*r,-r-.239,z,.064)
                    # Short steel shoe strapping over the post feet.
                    x=radius(.5)*s
                    box(x-.064,x+.064,-2.546,-2.496,.452,.961,'latch','db')
                    stud(x,-2.546,.872,.035)
            for s in (-1,1):
                beam((s*1.904,-1.913,6.762),(s*1.327,-1.92,7.31),.114,.143,'cedar','lr')
    side=0

def stairs():
    # The game layout has ten treads per flight, with centre lines 84 cm apart.
    # Low and high flights are on the west side and rise north. Middle rises south.
    for i,(lo,hi) in enumerate(((.0,2.918),(2.918,5.167),(5.167,7.476))):
        direction=1 if i!=1 else -1
        x=-.42*direction
        base=-.01174 if i==0 else lo-.089
        for X in (x-.385,x+.385):
            stock((X,0,(base+hi-.12)/2+.075),
                  [(.074,0,0),(0,2.802,direction*(hi-base-.12)),(0,0,.15)],'batten','b' if i==0 else 'fb')
        for j in range(10):
            a=(j+.5)/10
            y=direction*2.7*(a-.5)
            z=lo+a*(hi-lo)+(.099 if i==0 else .026)
            box(x-.379,x+.379,y-.13,y+.13,z-.069,z,'pine' if (j+i)%3 else 'cedar','lr')
        # Landings seat on crossbeams connected to both parallel girts.
        y=direction*1.35
        box(-1,1,y-.3,y+.3,hi-.105,hi,'cedar')
        if i<2:
            r=radius(hi)
            box(-r-.16,r+.16,y-.095,y+.095,hi-.255,hi-.094,'batten','lr')
        if tier:
            # A handrail follows the outer stringer and leaves the turn clear.
            X=-.827*direction
            tips=[]
            for f in (.058,.5,.942):
                Y=direction*(f-.5)*2.802
                Z=base+f*(hi-base-.12)+.053
                top=Z+.757
                box(X-.032,X+.032,Y-.034,Y+.034,Z,top,'iron','du')
                tips.append((X,Y,top-.012))
            beam(tips[0],tips[2],.069,.068,'iron')
    if tier:
        for Y in (1.4,-1.4):
            Z=2.91 if Y>0 else 5.15
            for X in (-.93,.93):
                box(X-.054,X+.054,Y-.26,Y+.26,Z-.213,Z-.084,'smoke','u')

def gallery():
    global side
    # The deck has an opening below the back of the room for the upper flight.
    for l,r,a,b in [(-2.60,-.943,-2.60,2.60),(.071,2.60,-2.60,2.60),
                    (-.943,.071,-2.60,-1.03),(-.943,.071,1.678,2.60)]:
        for z in (7.49,7.81):
            p=horizontal(l,r,a,b,z)
            uv=[(.5+x/5.2,.5+y/5.2) for x,y,_ in p]
            direction=1 if z>7.5 else -1
            face(p[::direction],'floor',uv[::direction])
    bridge(horizontal(-2.60001,2.60001,-2.60001,2.60001,7.49),
           horizontal(-2.60001,2.60001,-2.60001,2.60001,7.81),'fascia')
    bridge(horizontal(-.943,.071,-1.03,1.678,7.81),horizontal(-.943,.071,-1.03,1.678,7.49),'smoke')
    for X in (-1.32,.222,1.317):
        box(X-.074,X+.074,-2.535,2.535,7.387,7.507,'batten','u','end')
    for side in range(4):
        for x in (-2.505,-1.258,0,1.258):
            box(x-.042,x+.042,-2.547,-2.463,7.802,9.009,'latch','ud')
            if tier:
                box(x-.072,x+.072,-2.565,-2.445,7.771,7.931,'latch','ud')
        box(-2.546,2.546,-2.546,-2.464,8.962,9.048,'rail')
        box(-2.50,2.50,-2.539,-2.471,8.401,8.467,'iron','lr')
        if tier:
            box(-2.504,2.504,-2.536,-2.474,9.043,9.069,'snow','d')
            box(-2.504,2.504,-2.53,-2.48,7.8,7.889,'iron','dlr')
        if tier==2:
            for j in range(4):
                x=-1.892+j*1.25
                box(x-.059,x+.059,-2.52,-1.745,7.365,7.502,'cedar','ub','end')
    side=0

def window(x):
    # The sill, frame and both muntins stand proud of a separate recessed pane.
    w=.45
    face(vertical(x-w,x+w,-1.907,9.414,10.855),'glass',
         [(1-u,v) if (x<0)!=(side==1) else (u,v) for u,v in UV])
    for s in (-1,1):
        a=x+s*.475
        box(a-.046,a+.046,-2.042,-1.85,9.409,10.856,'batten','bud')
    box(x-.572,x+.572,-2.123,-1.852,9.293,9.442,'pine','b','end')
    box(x-.543,x+.543,-2.076,-1.852,10.819,10.946,'cedar','b','end')
    box(x-.022,x+.022,-1.962,-1.896,9.428,10.837,'batten','bud')
    box(x-.443,x+.443,-1.979,-1.9,10.102,10.164,'pine','blr')
    if tier:
        box(x-.492,x+.492,-2.114,-1.991,9.442,9.471,'snow','db')
    if tier==2:
        # Recessed glazing beads around each opening.
        for s in (-1,1):
            a=x+s*.417
            box(a-.021,a+.021,-1.984,-1.89,9.44,10.823,'smoke','bud')
        box(x-.451,x+.451,-2.005,-1.92,10.779,10.828,'smoke','bulr')

def room():
    global side
    for side in range(4):
        face(vertical(-1.86,1.86,-1.86,7.807,11.316),'wall')
        box(1.762,1.979,-1.979,-1.762,7.80,11.32,'pine','du')
        box(-1.919,1.919,-2.013,-1.851,11.015,11.298,'smoke','blu')
        for x in ((-1.186,1.186) if not side else (-1.18,0,1.18)):window(x)
        for l,r in ([(-1.9,-.55),(.55,1.9)] if not side else [(-1.9,1.9)]):
            box(l,r,-1.942,-1.838,7.805,7.941,'smoke','dblr')
            box(l,r,-1.961,-1.837,9.176,9.308,'cedar','ublr')
        if tier:
            for x in [-.588,.588]:
                if side:box(x-.054,x+.054,-1.989,-1.847,7.87,11.17,'pine','dub')
        if tier==2:
            for j in range(9):
                x=-1.52+.38*j
                if not side and abs(x)<.61:continue
                box(x-.017,x+.017,-1.894,-1.841,7.905,9.196,'pine','bdu')
    side=0
    face(vertical(-.509,.509,-1.928,7.81,10.195),'door')
    for x in (-.555,.555):
        box(x-.075,x+.075,-2.091,-1.851,7.81,10.214,'cedar','bdu')
    box(-.662,.662,-2.123,-1.85,10.183,10.361,'pine','b','end')
    for z in (8.14,8.979,9.835):
        box(-.451,.451,-2.002,-1.916,z,z+.137,'pine','b','end')
        if tier:
            for x in (-.336,.336):stud(x,-2.003,z+.069,.039)
    if tier:
        for z in (8.14,9.835):
            box(-.58,-.234,-2.042,-1.994,z+.012,z+.103,'latch','b')
            if tier==2:
                for x in (-.474,-.276):stud(x,-2.042,z+.058,.021)
    box(.346,.42,-2.039,-1.924,8.649,8.967,'latch','b')
    box(.222,.405,-2.1,-2.03,8.805,8.876,'iron','b')

def roof():
    global side
    box(-2.505,2.505,-2.505,2.505,11.274,11.427,'batten','u','end')
    for side in range(4):
        # Outriggers terminate under the projecting timber fascia.
        for i in range((4,6,8)[tier]):
            x=-1.821+3.642*i/(3+2*tier)
            box(x-.061,x+.061,-2.426,-1.845,11.115,11.296,'cedar','ub','end')
        n=(3,6,9)[tier]
        def vertex(i,level):
            k=i/n
            x=2*k-1
            if level==0:return x*2.489,-2.489,11.416
            if level==1:
                ch=sin(12.8*k+side*7.1) if i not in (0,n) else 0
                return x*2.431,-2.431,11.477+ch*.037
            # Broken courses under a thin snow blanket, including raised hip lips.
            f=(.204,.404,.605,.807,1.0)[level-2]
            w=2.431-2.277*f
            ch=sin(i*2.3+side*11.1+level*2.74) if i not in (0,n) and f<1 else 0
            return x*w,-w,11.485+.834*f+.037*ch
        for i in range(n):
            for j in range(6):
                p=[vertex(i,j),vertex(i+1,j),vertex(i+1,j+1),vertex(i,j+1)]
                angle=2.489
                uv=[(.5+x/(2*angle),(angle+y)/angle) for x,y,z in p]
                face(p,'iron' if not j else 'roof',uv,smooth=j>0)
        if tier:
            beam((-2.401,-2.401,11.467),(-.105,-.105,12.32),.106,.073,'iron','lr')
    side=0
    box(-.162,.162,-.162,.162,12.298,12.371,'latch','d')
    box(-.129,.129,-.129,.129,12.358,12.41,'snow','d')

def make():
    for fn in (framing,stairs,gallery,room,roof):
        before=count()
        fn()
        print(fn.__name__,count()-before)
    n=count()
    if n>limit:raise ValueError((tier,n,limit))
    objmesh=bpy.data.meshes.new('022 | trestle')
    objmesh.from_pydata(vertices,[],faces)
    objmesh.update()
    obj=bpy.data.objects.new('022 | observation room',objmesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas=bpy.data.images.load('/home/siduck/ssd/tmp/lookout_studio/lookout022.jpg')
    atlas.pack()
    for name,roughness,metalness in [('Chestnut and snow',.754,0),('Smoke glass',.29,.34),('Ironwork',.59,.43)]:
        mat=bpy.data.materials.new('022 | '+name)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-325,375)
        tx.image=atlas
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metalness
        objmesh.materials.append(mat)
    objmesh.polygons.foreach_set('material_index',materials)
    objmesh.polygons.foreach_set('use_smooth',soft)
    uv=objmesh.uv_layers.new(name='Lookout')
    uv.data.foreach_set('uv',[v for pair in uvs for v in pair])
    assert not objmesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        bounds=list(map(op,zip(*vertices)))
        assert all(abs(a-b)<.002 for a,b in zip(bounds,spec[label])),(label,bounds)
    return n

result=make()
