"""Studio recipe for #011. Right-handed local façades, with Z up in metres."""
from math import pi, sin, cos
from mathutils import Vector
from charts import CHART,SIZE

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
    materials.append({'glass':1,'metal':2,'latch':2,'ice':1}.get(tag,0))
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
        if typ in ('pine','cedar','batten','smoke','shutter','larch'):
            span=max(sizes[u],sizes[v])
            take=min(.998,.16+span*.155)
            shift=.5*(1+sin(sum(center)*31+u+v))*(1-take)
            uv=[(shift+take*a,b) for a,b in (UV if sizes[u]>=sizes[v] else [(b,1-a) for a,b in UV])]
        if typ=='stone':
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

def pad(l,r,f,b,z,t,s=.024,mat='stone'):
    a=horizontal(l,r,f,b,z)
    c=horizontal(l,r,f,b,t-s)
    d=horizontal(l+s,r-s,f+s,b-s,t)
    bridge(a,c,mat)
    bridge(c,d,mat)
    face(d,mat)


from mathutils.geometry import tessellate_polygon

def stud(x,y,z,sz=.037):
    loop=[(x+sz*cos(i*pi*.5),y,z+sz*sin(i*pi*.5)) for i in range(4)]
    for i in range(4):
        face([loop[i-1],loop[i],(x,y-.019,z)],'latch')

def baluster(cx,y,seed,across=False):
    # Thin cut planks pierced clean through. The front and reverse share the same
    # contour so the motif reads against the recess even when viewed obliquely.
    scale=.883 if across else 1.
    profile=[(.167,0),(.167,.111),(.101,.263),(.195,.50),(.101,.737),(.167,.889),(.167,1)]
    if tier==0 and seed%2==0:
        profile=[(.161,0),(.108,.247),(.197,.5),(.108,.753),(.161,1)]
    if tier:
        profile=[(.17,0),(.17,.126),(.126,.163),(.101,.259),(.147,.365),
                 (.195,.5),(.147,.635),(.101,.741),(.126,.837),(.17,.874),(.17,1)]
    if tier==1:
        profile=[p for i,p in enumerate(profile) if i not in (2,8)]
    if tier==2:
        profile[5:6]=[(.187,.434),(.201,.50),(.187,.566)]
    boundary=profile+[(-x,z) for x,z in reversed(profile)]
    if seed%2:
        half=[(0,.648),(.086,.521),(.038,.521),(.114,.406),(.022,.406),(.022,.365)]
        if tier:
            half=[(0,.659),(.072,.558),(.032,.558),(.094,.468),(.052,.468),
                  (.119,.397),(.021,.397),(.021,.357)]
        hole=half+[(-x,v) for x,v in half[:0:-1]]
    else:
        n=(4,5,6)[tier]
        hole=[((.119 if i%2==0 else .043)*sin(pi*i/n),.5+(.122 if i%2==0 else .044)*cos(pi*i/n)) for i in range(n*2)]
    pts=boundary+hole
    triangles=tessellate_polygon([[Vector((x,v,0)) for x,v in loop] for loop in (boundary,hole)])
    assert len(triangles)==len(pts),(seed,len(triangles),len(pts))
    def xyz(i,d):
        x,z=pts[i]
        return (cx+x*scale,y+d,3.689+1.035*z)
    def uv(i):
        x,z=pts[i]
        return (.043+((seed*137)%614)/1000+.279*z,.5-x*2.25)
    timber=('batten','larch','pine','larch','batten')[seed%5]
    for tri in triangles:
        a,b,c=map(pts.__getitem__,tri)
        if (b[0]-a[0])*(c[1]-a[1])<(c[0]-a[0])*(b[1]-a[1]):
            tri=tri[::-1]
        for t,d in ((tri,0),(tri[::-1],.065)):
            face([xyz(i,d) for i in t],timber,[uv(i) for i in t])
    for start,loop in ((0,boundary),(len(boundary),hole)):
        indices=range(start,start+len(loop))
        # Top and bottom tenons disappear inside the rails.
        omit=(len(profile)-1,len(boundary)-1) if not start else ()
        bridge([xyz(i,.065) for i in indices],[xyz(i,0) for i in indices],
               'cedar' if not start else 'smoke',skip=omit)

def balcony():
    global side
    # Five projecting brackets, four equal bays, and an uninterrupted support beam.
    box(-5.21,5.21,-5.308,-4.163,3.397,3.533,'cedar','b')
    box(-5.257,5.257,-5.345,-5.047,3.207,3.47,'smoke','bu')
    box(-5.229,5.229,-5.312,-5.123,3.534,3.715,'batten','d')
    box(-5.302,5.302,-5.365,-5.061,4.70,4.845,'pine')
    for j in range(5):
        x=-5.1+j*2.55
        box(x-.118,x+.118,-5.377,-5.147,3.395,4.714,'batten','ud')
        box(x-.143,x+.143,-5.42,-4.042,3.062,3.361,'pine','ub','end')
        beam((x,-4.066,2.745),(x,-4.978,3.267),.192,.183,'cedar','lr')
        stud(x,-5.38,3.563)
        if tier:
            stud(x,-5.38,4.577)
            box(x-.14,x+.14,-5.396,-5.118,4.594,4.704,'cedar','u')
            box(x-.118,x+.118,-4.316,-4.08,2.687,3.171,'cedar','bu')
        if j==4:continue
        for k in range(5):
            baluster(x+.128+(k+.5)*.4588,-5.251,j*5+k)
    # Wind-scoured cap with rounded front lip.
    n=7+3*tier
    rows=[]
    for i in range(n+1):
        x=-5.296+10.592*i/n
        t=4.942+.023*sin(x*3.42)+.012*sin(x*5.03)
        rows.append([(x,-5.354,4.835),(x,-5.327,t-.022),(x,-5.177,t),(x,-5.083,4.837)])
    for a,b in zip(rows,rows[1:]):
        for j in range(3):
            face([a[j],b[j],b[j+1],a[j+1]],'snow',smooth=True)
    face(rows[0],'snow')
    face(rows[-1][::-1],'snow')
    # Short guard returns over the two outboard cantilevers.
    for side in (1,3):
        direction=1 if side==3 else -1
        p,q=sorted((4.167*direction,5.191*direction))
        box(p,q,-5.233,-5.067,3.531,3.715,'batten','dlr')
        box(p,q,-5.264,-5.027,4.7,4.841,'pine','lr')
        box(p,q,-5.25,-5.04,4.841,4.918,'snow','dlr')
        for k in range(2):baluster(direction*(4.422+.425*k),-5.184,20+k,True)
    side=0

def window(x,y,z,w,h):
    a,b=x-w/2,x+w/2
    t=z+h
    bridge(vertical(a,b,y,z,t),vertical(a+.034,b-.034,y+.16,z+.034,t-.034),'smoke')
    face(vertical(a+.034,b-.034,y+.16,z+.034,t-.034),'glass', UV if x<0 else [(1-u,v) for u,v in UV])
    box(a-.108,b+.108,y-.178,y+.041,z-.093,z+.012,'batten','b')
    for s in (-1,1):
        l,r=sorted((x+s*(w*.5+.047),x+s*(w*.5+.659)))
        near=vertical(l,r,y-.121,z-.01,t+.009)
        back=vertical(l,r,y-.012,z-.01,t+.009)
        bridge(back,near,'shutter')
        face(near,'louver')
        if tier==2:
            for v in (z+.086,t-.164):
                u=x+s*(w*.5+.032)
                box(u-.054,u+.054,y-.145,y+.013,v,v+.084,'latch','bdu')
        if tier==2 and side==0:
            u=x+s*(w*.5+.045)
            box(u-.03,u+.03,y-.138,y-.077,z+.004,t-.002,'shutter','bdu')
    if tier:
        box(a-.093,b+.093,y-.132,y+.034,t,t+.098,'pine','b')
        box(x-.027,x+.027,y+.104,y+.163,z+.044,t-.044,'larch','bud')
        box(a+.035,b-.035,y+.116,y+.164,z+h*.5-.032,z+h*.5+.032,'larch','blr')
    if tier==2:
        box(a-.091,b+.091,y-.168,y-.024,z+.011,z+.056,'snow','bd')
        for u in (a+.05,b-.112):
            box(u,u+.063,y+.088,y+.162,z+.044,t-.047,'batten','bdu')

def doorway(y):
    box(-.825,.825,y-.318,y+.183,0,.108,'block','bd')
    a,b=-.764,.764
    bridge(vertical(a,b,y,.071,2.79),vertical(a,b,y+.196,.071,2.79),'cedar')
    face(vertical(a,b,y+.202,.072,2.799),'soot')
    for j in range(7):
        x=-.712+j*.203
        box(x,x+.197,y+.144,y+.204,.11,2.742,['cedar','pine','batten'][j%3],'bdu')
    for x in (a-.065,b-.035):
        box(x,x+.101,y-.067,y+.206,.091,2.786,'smoke','bdu')
    box(-.893,.893,y-.085,y+.102,2.74,2.889,'cedar','b')
    for z in (.534,2.245):
        box(-.704,.699,y+.108,y+.149,z,z+.089,'latch','b')
        if tier:
            for x in (-.613,-.374,.368,.611):stud(x,y+.106,z+.045,.024)
    box(.509,.591,y+.096,y+.146,1.166,1.451,'latch','b')
    box(.395,.569,y+.029,y+.106,1.364,1.413,'latch','b')

def envelope():
    global side
    box(-5.399,5.399,-4.199,4.199,-.99998,.0001,'smoke','d')
    for side in range(4):
        w,y=(4.2,-5.4) if side%2 else (5.4,-4.2)
        for upper in (False,True):
            a,b=(3.43,6.55) if upper else (.0,3.432)
            xs=[-2.059,2.059] if side%2 else ([-3.17,0,3.17] if upper and side==0 else [-3.193,3.193])
            tag='clapboard' if upper and side%2==0 else 'stone'
            bottom,h=(4.749,1.631) if upper else (1.201,1.527)
            width=1.375 if upper else 1.348
            holes=[(x,bottom,width,h) for x in xs]
            if not upper and side==0:holes.append((0,.071,1.528,2.719))
            cuts=sorted({a,b,*[v for _,t,_,h0 in holes for v in (t,t+h0)]})
            for z,t in zip(cuts,cuts[1:]):
                gaps=sorted((x-s*.5,x+s*.5) for x,o,s,h0 in holes if o<(z+t)/2<o+h0)
                for l,r in zip([-w]+[g[1] for g in gaps],[g[0] for g in gaps]+[w]):
                    vertices0=vertical(l,r,y,z,t)
                    face(vertices0,tag,[(.5+(u/(2*w))*(-1 if side in (2,3) else 1),(v-a)/(b-a)) for u,_,v in vertices0])
            for x in xs:window(x,y,bottom,width,h)
        if side==0:doorway(y)
        box(-w-.074,w+.074,y-.144,y+.04,3.285,3.537,'smoke','b')
        if side%2==0:
            g=[(-w,y,6.55),(w,y,6.55),(w,y,6.881),(0,y,8.999),(-w,y,6.881)]
            face(g,'boards',[(.5+x/10.8,(z-6.55)/2.45) for x,_,z in g])
            box(-w,w,y-.148,y+.011,6.465,6.652,'cedar','b')
            box(-.079,.079,y-.125,y+.037,6.594,8.912,'batten','bdu')
            if tier==2 and side==0:
                for j in range(1,29):
                    x=-w+10.8*j/29
                    t=8.88-abs(x)*.384
                    box(x-.021,x+.021,y-.034,y+.035,6.651,t,'pine','bdu')
    side=0
    for sx in [-1,1]:
        for sy in [-1,1]:
            x,y=5.388*sx,4.188*sy
            box(x-.134,x+.134,y-.134,y+.134,3.326,6.87,'smoke','du')
            for i in range(6):
                w=.63 if i%2 else .49
                l,r=sorted((5.455*sx,(5.455-w)*sx))
                a,b=sorted((4.255*sy,(4.255-(1.12-w))*sy))
                z=.007+.544*i
                skip=('b' if sy<0 else 'f')+('l' if sx>0 else 'r')
                box(l,r,a,b,z,z+.532,'block',skip+'du')


def roof():
    # Split snow skin along the ridge, forming a rounded return into the gutters.
    span=6.752
    near,far=-5.322,5.322
    for s in (-1,1):
        surface=[(0,near,9.106),(s*span,near,6.494),(s*span,far,6.494),(0,far,9.106)][::s]
        lower=[(x,y,z-.221) for x,y,z in surface]
        face(surface,'metal')
        face(lower[::-1],'cedar')
        bridge(lower,surface,'pine',skip=(3,))
        for k in (-1,1):
            y=k*5.287
            beam((0,y,8.997),(s*6.707,y,6.409),.272,.237,'batten',end='end')
            if tier:
                beam((0,y*1.008,8.852),(s*6.659,y*1.008,6.284),.222,.096,'pine','u')
        a,b=sorted((s*6.637,s*6.8656))
        box(a,b,-5.44,5.44,6.346,6.523,'metal','')
        # Offset each rear downpipe from the gable corner. Two bends take the
        # water from the projecting gutter back to the side of the building.
        sections=[]
        segments=(4,6,8)[tier]
        for u,z,lean in [(5.597,.034,0),(5.597,5.826,.53),(6.738,6.173,.53),(6.738,6.42,0)]:
            ring=[]
            for j in range(segments):
                angle=2*pi*j/segments
                dx=.077*cos(angle)
                ring.append((s*u+dx,3.974+.077*sin(angle),z-s*lean*dx))
            sections.append(ring)
        for ab,cd in zip(sections,sections[1:]):
            bridge(ab,cd,'metal',smooth=True)
        if tier:
            for j in range(12):
                y=-5.118+j*10.236/11
                beam((s*5.244,y,6.741),(s*6.606,y,6.21),.155,.196,'pine','u','end')
    for x in (-5.34,-3.701,-1.965,0,1.965,3.701,5.34):
        z=8.998-abs(x)*.386
        box(x-.118,x+.118,-5.46,5.46,z-.382,z-.128,'cedar','u','end')
    n=(6,9,13)[tier]
    cross=[(-6.77,6.501),(-6.662,6.713),(-6.33,6.879),(-.35,9.219),
           (0,9.32),(.35,9.219),(6.33,6.879),(6.662,6.713),(6.77,6.501)]
    frost=[]
    for i in range(n+1):
        y=-5.362+10.724*i/n
        row=[]
        for j,(x,z) in enumerate(cross):
            d=sin(i*3.482+j*1.12)*.028+.018*cos(y*3+x*6)
            row.append((x+d*.52,y+d*.86,z+d))
        frost.append(row)
    for i in range(n):
        for j in range(len(cross)-1):
            pts=[frost[i][j],frost[i][j+1],frost[i+1][j+1],frost[i+1][j]]
            face(pts,'snow',[(.5+x/13.7,.5+y/10.9) for x,y,z in pts],True)
    for row,sign in [(frost[0],1),(frost[-1],-1)]:
        for j in range(len(row)-1):
            a,b=row[j:j+2]
            edge=lambda p:(p[0],p[1]-.028*sign,9.073-abs(p[0])*.386)
            face([edge(a),edge(b),b,a][::sign],'pale')
    box(-.53,.53,1.354,2.447,8.67,9.688,'stone','du')
    box(-.669,.669,1.218,2.587,9.655,9.838,'block')
    lo=horizontal(-.649,.649,1.248,2.56,9.829)
    hi=horizontal(-.545,.545,1.343,2.463,9.96)
    bridge(lo,hi,'snow')
    for j in range(4):face([hi[j-1],hi[j],(0,1.89,10.0234)],'snow')
    if tier:
        for s in (-1,1):
            beam((0,1.897,9.347),(s*.749,1.897,9.064),1.214,.074,'metal','d')

def chalet():
    for fn in (balcony,envelope,roof):
        before=count()
        fn()
        print(fn.__name__,count()-before)
    return count()

def finish():
    n=chalet()
    if n>limit:
        raise ValueError((n,limit))
    mesh=bpy.data.meshes.new('chalet | hand-hewn spruce')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new('chalet 011',mesh)
    bpy.context.scene.collection.objects.link(obj)
    albedo=bpy.data.images.load('/home/siduck/ssd/tmp/chalet_studio/chalet011.jpg')
    albedo.pack()
    for label,roughness,metalness in [('Timber and granite',.79,0),('Glass',.24,0),('Iron and lead',.54,.47)]:
        mat=bpy.data.materials.new('chalet | '+label)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-320,390)
        tx.image=albedo
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metalness
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',materials)
    mesh.polygons.foreach_set('use_smooth',soft)
    uv=mesh.uv_layers.new(name='chalet')
    uv.data.foreach_set('uv',[e for pair in uvs for e in pair])
    assert not mesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        v=list(map(op,zip(*vertices)))
        assert all(abs(a-b)<.002 for a,b in zip(v,spec[label])),(label,v)
    return n

result=finish()

