"""Studio recipe for #030. Ranger kiosk with right-handed local façades, with Z up in metres."""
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
    materials.append({'glass':1,'iron':2,'latch':2,'zinc':2,'shutter':2,'flag':3}.get(tag,0))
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
        if typ=='stone':
            uv=[(a*min(1,sizes[u]/4.7),b*min(1,sizes[v]/.44)) for a,b in UV]
        face(points,typ,uv)
def box(l,r,f,b,z,t,mat,skip='',end=None):
    stock(((l+r)/2,(f+b)/2,(z+t)/2),[(r-l,0,0),(0,b-f,0),(0,0,t-z)],mat,skip,end)

def beam(a,b,w,h,tag,skip='',end=None):
    p,q=Vector(a),Vector(b)
    X=q-p
    Y=Vector((0,0,1)).cross(X).normalized()
    Z=X.cross(Y).normalized()
    stock((p+q)*.5,[X,Y*w,Z*h],tag,skip,end)

def footings():
    # The buried skirt follows the gameplay anchor. The right door remains at grade.
    box(-.459,4.234,-1.336,1.871,-1.00017,.003,'stone','du')
    for l,r,f,b in [(-.476,4.271,-1.356,1.896),(-1.995,-1.525,-1.423,-.953),(-1.995,-1.525,1.493,1.963)]:
        if l< -1:box(l+.042,r-.042,f+.04,b-.04,-1,.017,'stone','du')
        if l> -1:
            box(l,4.061,f,b,0,.432,'stone','d')
            for a,c in ((f,-.411),(.891,b)):box(4.05,r,a,c,0,.431,'stone','ld')
        else:
            box(l,r,f,b,0,.468,'stone','d')
            box(l+.008,r-.008,f+.006,b-.006,.465,.492,'snow','d')
    for x in (-.33,4.13,-1.76):
        for y in (-1.191,1.732):
            box(x-.13,x+.13,y-.13,y+.13,.417 if x> -1 else .49,3.012,'pine','du')
            box(x-.144,x+.144,y-.144,y+.144,.443 if x> -1 else .482,.572,'cedar','ud')
            if x< -1:
                beam((x,y,2.32),(x+.69,y,3.013),.139,.151,'larch','lr')
                beam((x,y,2.372),(x,y+(.703 if y<0 else -.703),3.01),.151,.157,'pine','lr')
                box(x-.057,x+.057,y-.151,y-.113,2.28,2.606,'iron','b')
    for y in (-1.191,1.732):box(-1.942,4.355,y-.142,y+.142,2.777,3.1,'cedar','u','end')
    for x in (-1.76,-.335,4.128):box(x-.12,x+.12,-1.512,2.029,2.877,3.087,'smoke','u','end')
    box(-.38,4.18,-1.26,1.8,.421,2.933,'wall','drfu')
    face(vertical(-.38,4.18,-1.26,.421,2.935),'wall')
    face([(-.384,y,z) for y,z in ((1.8,.419),(-1.26,.419),(-1.26,2.93),(1.8,2.93))],'vertical')
    for y0,y1,a,b in [(-1.26,-.312,.42,2.917),(.794,1.80,.42,2.917),(-.312,.794,2.386,2.917)]:
        face([(4.18,y,z) for y,z in ((y0,a),(y1,a),(y1,b),(y0,b))],'vertical',
             [((y+1.26)/3.06,(z-.42)/2.57) for y,z in ((y0,a),(y1,a),(y1,b),(y0,b))])
    for j in range(9):
        x=.016+j*.471
        box(x-.034,x+.034,1.788,1.864,.436,2.803,'pine','fud')
        if tier:box(x-.03,x+.03,-1.307,-1.251,.458,1.19,'cedar','bud')
    for y in (-.686,-.219,.247,.71,1.176):
        box(-.444,-.379,y-.033,y+.033,.43,2.8,'cedar','rud')
    for x in (-.30,4.11):box(x-.085,x+.085,-1.251,1.777,.415,.525,'smoke','du')

def door():
    global side
    side=1
    box(-.337,.817,-4.129,-4.037,.032,2.455,'door','bd')
    for x in (-.388,.868):
        box(x-.087,x+.087,-4.293,-4.108,.025,2.479,'red','du')
    box(-.569,1.049,-4.308,-4.156,2.393,2.543,'red','b','end')
    box(-.485,.963,-4.561,-4.061,.002,.066,'rock','d')
    for z in (.478,2.082):
        box(-.382,.362,-4.183,-4.113,z-.042,z+.042,'iron','b')
        box(-.369,-.303,-4.284,-4.161,z-.087,z+.087,'iron','b')
        if tier:
            for x in (-.217,.041,.291):stud(x,-4.183,z,.019)
    box(.594,.694,-4.178,-4.111,.941,1.31,'iron','b')
    box(.46,.663,-4.254,-4.165,1.129,1.173,'zinc','b')
    if tier:
        for x in (-.144,.031,.204,.379,.556):box(x,x+.015,-4.142,-4.128,.057,2.415,'smoke','bud')
    side=0

def stud(x,y,z,r):
    p=[(x+r*cos(i*pi/2),y,z+r*sin(i*pi/2)) for i in range(4)]
    for i in range(4):face([p[i-1],p[i],(x,y-.014,z)],'zinc')

def counter():
    # Three individually glazed bays, shutter guides and an iron drip lip.
    box(.338,3.462,-1.291,-1.249,1.224,2.608,'smoke','b')
    for j in range(3):
        x=.519+j*.921
        face(vertical(x,x+.92,-1.298,1.294,2.54),'glass',[(j*.19+u*.57,v) for u,v in UV])
    for x in (.532,1.44,2.36,3.268):
        box(x-.036,x+.036,-1.383,-1.278,1.248,2.452,'pine','bud')
    for x in (.42,3.38):
        box(x-.096,x+.096,-1.448,-1.258,1.248,2.661,'red','bud')
        box(x-.031,x+.031,-1.496,-1.423,1.853,2.536,'iron','b')
    box(.299,3.501,-1.449,-1.251,2.552,2.682,'red','b')
    box(.508,3.292,-1.41,-1.321,1.972,2.599,'shutter','b')
    box(.502,3.298,-1.444,-1.353,1.941,2.007,'zinc','b')
    for j in range(5):
        z=2.001+j*.109
        box(.522,3.278,-1.43,-1.404,z,z+.026,'iron','b')
    # A folded zinc awning and its independent stays.
    stock((1.9,-1.822,2.61),[(3.256,0,0),(0,.896,.293),(0,0,.072)],'zinc','b')
    box(.267,3.533,-2.308,-2.226,2.414,2.5,'zinc','b')
    for x in (.436,3.364):
        beam((x,-1.423,1.754),(x,-2.208,2.45),.053,.061,'iron','lr')
        box(x-.044,x+.044,-1.503,-1.439,1.722,1.982,'iron','b')
    for x in (1.052,1.907,2.741):beam((x,-1.37,2.795),(x,-2.26,2.506),.038,.039,'zinc')
    box(.291,3.509,-1.84,-1.252,1.158,1.294,'larch','b','end')
    box(.337,3.463,-1.83,-1.3,1.127,1.174,'pine','bu')
    for x in (.67,1.9,3.13):
        box(x-.067,x+.067,-1.425,-1.248,.739,1.18,'pine','bu')
        beam((x,-1.35,.774),(x,-1.73,1.15),.114,.115,'pine','lr')
        if tier:stud(x,-1.423,.82,.044)
    if tier:
        for j in range(6):stud(.612+j*.516,-1.444,1.98,.018)

def roof():
    box(-2.418,4.77971,-2.40008,2.40008,3.118,3.319,'pine','u')
    for y in (-2.341,2.341):box(-2.412,4.768,y-.058,y+.058,3.13,3.271,'larch','u','end')
    for x in (-2.357,4.712):box(x-.047,x+.047,-2.354,2.354,3.126,3.299,'larch','u','end')
    for j in range(6):
        x=-1.679+j*1.144
        box(x-.085,x+.085,-2.261,2.292,2.98,3.136,'cedar','u','end')
    for j in range(4):
        y=-1.692+j*1.14
        for a,b in [(-2.318,-1.711),(4.13,4.661)]:
            box(a,b,y-.073,y+.073,2.981,3.13,'cedar','u','end')
    def course(level,dr,z):
        x=3.59-2.335*level/9+dr
        y=2.39-2.335*level/9+dr
        return horizontal(1.18-x,1.18+x,-y,y,z)
    # Nine courses of overlapping mineral slate. Each exposed edge stands off
    # from the next course. UVs stay tiled in metre space across the hips.
    for k in range(9):
        z=3.302+.161*k
        a=course(k,0,z);b=course(k,0,z+.037);c=course(k+1,-.008,z+.162)
        for j in range(4):
            f=(j+1)%4
            def uv(pt,level):
                x,y,Z=pt
                return (.5+(x-1.18,y,1.18-x,-y)[j]/7.2,level/9)
            face([a[j],a[f],b[f],b[j]],'iron')
            face([b[j],b[f],c[f],c[j]],'slate',[uv(b[j],k),uv(b[f],k),uv(c[f],k+1),uv(c[j],k+1)])
    box(-.122,2.482,-.109,.109,4.722,4.844,'larch','d','end')
    if tier:
        for j in range(4):
            a=course(0,-.031,3.33)[j];b=course(9,-.007,4.771)[j]
            beam(a,b,.057,.049,'zinc','lr')
    if tier==2:
        for y in (-2.39,2.39):box(-2.408,4.761,y-.009,y+.009,3.254,3.301,'iron','du')


def stone(x,y,z,r,h,k):
    n=(5,6,7)[tier]
    def ring(height,s):
        row=[]
        for i in range(n):
            a=2*pi*i/n+k
            t=r*s*(1+.14*sin(29*i+k*6.5))
            row.append((x+t*cos(a),y+t*sin(a),z+h*(height+(.0 if not height else .079*sin(i+k)))))
        return row
    a=ring(0,.844)
    b=ring(.54,1)
    c=ring(.881,.68)
    bridge(a,b,'rock')
    bridge(b,c,'rock')
    for j in range(n):face([c[j-1],c[j],(x-.012,y,z+h)],'snow' if k%3 else 'rock',smooth=True)

def pole():
    # A pin-mounted double strap leaves the flag halyard visible on the left.
    x,y=-3.44,-1.14
    box(x-.18,x+.18,y-.18,y+.18,-1,.394,'stone','du')
    for i in range(7):
        a=2*pi*i/7
        stone(x+.339*cos(a),y+.339*sin(a),0,.273+.025*sin(i*17),.348+.076*cos(i),i)
    for i in range(4):
        a=2*pi*i/4+.36
        stone(x+.172*cos(a),y+.172*sin(a),.241,.254,.41+.049*sin(i*2.1),i+11)
    n=(8,10,12)[tier]
    def loop(r,z):
        return [(x+r*cos(i*2*pi/n),y+r*sin(i*2*pi/n),z) for i in range(n)]
    a,b=loop(.099,.26),loop(.079,7.213)
    for j in range(n):
        uv=[(.04+.91*v,.076+.775*u) for u,v in UV]
        face([a[j-1],a[j],b[j],b[j-1]],'pine',uv)
    for z in (6.165,6.919):
        bridge(loop(.115,z),loop(.115,z+.083),'iron')
        box(x-.179,x-.061,y-.057,y+.057,z+.012,z+.076,'iron','r')
        stud(x-.136,y-.057,z+.048,.029)
    box(x-.167,x-.124,y-.036,y+.036,6.092,7.042,'iron','ud')
    box(x-.135,x+.135,y-.135,y+.135,7.164,7.23,'larch','d')
    bridge(loop(.071,7.21),loop(.132,7.291),'cedar')
    P=loop(.132,7.291)
    for i in range(n):face([P[i-1],P[i],(x,y,7.44659)],'larch')
    # A forked, fluttering fly with a curved top hem. One continuous two-sided
    # fabric surface, with the cleft cut into the actual silhouette.
    cols,rows=((8,4),(13,6),(18,8))[tier]
    def fly(i,j):
        t=i/cols;v=j/rows
        notch=.197*max(0,1-abs(v-.5)*2)*max(0,(t-.71)/.29)
        X=x-.152-(4.77971-3.592)*t+notch
        Y=y+t*(-.137+.061*cos(5.8*v+t*4)+.113*sin(10*t+v*2.72))
        Z=6.117+.893*v-t*(.449*v-.088)+t*.039*sin(t*6.476+v*3.04)
        return (X,Y,Z),(t,v)
    for i in range(cols):
        for j in range(rows):
            pairs=[fly(i+a,j+b) for a,b in ((1,0),(0,0),(0,1),(1,1))]
            face([x for x,uv in pairs],'flag',[uv for x,uv in pairs],True)

def masonry():
    global side
    # A staggered, deliberately irregular pair of stone courses, projecting
    # from the concealed strip footing. Near the door each course terminates.
    spans=[(0,-.477,4.272,1.356,9),(2,-4.272,.477,1.896,9)]
    if tier==2:spans.extend([(3,-1.897,1.355,.476,6),(1,-1.355,-.457,4.271,2),(1,.926,1.893,4.271,2)])
    for side,l,r,d,N in spans:
        for row in range(2):
            n=N+row
            for i in range(n):
                if not tier and ((row+n+i)%2 or (side==2 and i>6)):continue
                def mark(j):return l+(r-l)*(j+.119*sin(1.556*j+row*3.15+side) if 0<j<n else j)/n
                L=mark(i)+.01;R=mark(i+1)-.009
                b=.004+row*.211
                t=b+.20+.007*sin(i*2.04+side)
                k=.042+.012*cos(i+row)
                outline=[(L+k,b),(R-.04,b+.009),(R,t-k),(R-k,t),(L+.026,t-.006),(L,b+.048)]
                relief=.048+.032*sin(i*413+row+side)
                rim=[(x,-d+.006,z) for x,z in outline]
                front=[(x+(.012 if x<(L+R)/2 else -.012),-d-relief,z+(.013 if z<b+.1 else -.009)) for x,z in outline]
                bridge(rim,front,'rock')
                face(front,'rock',[(.048+.901*(x-L)/(R-L),.05+.84*(z-b)/.21) for x,y,z in front])
    side=0
    if tier==2:
        for x in (-1.76,-.327,4.135):
            for z in (.72,2.659):stud(x,-1.329,z,.045)
        # Bands of powder at the sheltered ends of the service shelf.
        for x,size in ((.647,.266),(1.267,.187),(2.911,.355)):
            base=horizontal(x-size,x+size,-1.50,-1.376,1.293)
            for j in range(4):face([base[j-1],base[j],(x+.039,-1.409,1.32)],'snow',smooth=True)
        for k in range(8):
            x=-1.89+k*.865
            box(x-.025,x+.025,-2.35,2.289,3.103,3.152,'pine','u')
        for x in (.723,1.9,3.077):
            for z in (2.033,2.141,2.252,2.36):stud(x,-1.43,z,.012)
    if tier:
        for y in (-1.191,1.732):
            x=-1.76
            box(x-.156,x+.156,y-.156,y+.156,.485,.571,'iron','du')
            for z in (2.346,2.533):stud(x,y-.151,z,.033)
        for z in (6.196,6.965):
            box(-3.628,-3.405,-1.249,-1.212,z-.028,z+.034,'iron','b')
            stud(-3.582,-1.25,z,.021)

def make():
    for fn in (footings,door,counter,roof,pole,masonry):
        before=count()
        fn()
        print(fn.__name__,count()-before)
    n=count()
    if n>limit:raise ValueError((tier,n,limit))
    objmesh=bpy.data.meshes.new('030 | ranger')
    objmesh.from_pydata(vertices,[],faces)
    objmesh.update()
    obj=bpy.data.objects.new('030 | ranger booth',objmesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas=bpy.data.images.load('/home/siduck/ssd/tmp/ranger_studio/ranger030.jpg')
    atlas.pack()
    for name,roughness,metalness in [('Chestnut and snow',.754,0),('Smoke glass',.29,.34),('Ironwork',.59,.43),('Canvas',.8,0)]:
        mat=bpy.data.materials.new('030 | '+name)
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
    uv=objmesh.uv_layers.new(name='Ranger')
    uv.data.foreach_set('uv',[v for pair in uvs for v in pair])
    assert not objmesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        bounds=list(map(op,zip(*vertices)))
        assert all(abs(a-b)<.002 for a,b in zip(bounds,spec[label])),(label,bounds)
    return n

result=make()
