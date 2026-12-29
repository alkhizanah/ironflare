"""Construct 031 with Blender Studio. All wall coordinates are measured
along the elevation, outward from the center, and upward from local grade.
"""
from pathlib import Path
from math import sin,cos,pi,tau
from mathutils import Vector
from studio.ops import materials
from swatches import uv,ROWS

vertices=[]
polys=[]
texcoords=[]
soft=[]
def place(p,side=0):
    u,d,z=p
    return ((u,-d,z),(d,u,z),(-u,d,z),(-d,-u,z))[side]

def vertex(p):
    vertices.append(Vector(p))
    return len(vertices)-1

def face(p,kind,st=None,side=0,blend=0):
    if st is None: st=((0,0),(1,0),(1,1),(0,1))
    polys.append([vertex(place(v,side)) for v in p])
    texcoords.extend(uv(kind,*tc) for tc in st)
    soft.append(blend)

def count():
    return sum(len(p)-2 for p in polys)

# A bevel-free cut end can use a different island from the longitudinal grain.
def block(side,x0,x1,d0,d1,z0,z1,kind='pine',show='fblrtu',axis=None,cap=None,seed=0):
    assert x0<x1 and d0<d1 and z0<z1
    dims=(x1-x0,d1-d0,z1-z0)
    if axis is None:
        axis=dims.index(max(dims))
    corners=[(x,d,z) for z in (z0,z1) for d in (d0,d1) for x in (x0,x1)]
    coords=((0,0,0),(1,0,0),(0,1,0),(1,1,0),(0,0,1),(1,0,1),(0,1,1),(1,1,1))
    for tag,loop,normal in (('f',(2,3,7,6),1),('b',(1,0,4,5),1),('l',(0,2,6,4),0),
                            ('r',(3,1,5,7),0),('t',(6,7,5,4),2),('u',(0,1,3,2),2)):
        if tag not in show: continue
        text=cap if cap and normal==axis else kind
        axes=[i for i in range(3) if i!=normal]
        if axis==axes[1]:
            axes.reverse()
        row_count=ROWS.get(text,1)
        row=seed%row_count
        frac=min(1.,max(.17,dims[axes[0]]/3.45)) if text!='end' else 1.
        start=(.5+.48*sin(seed*7.7+normal*2.3))*(1-frac)
        st=[(start+frac*coords[k][axes[0]],(row+.031+.95*coords[k][axes[1]])/row_count) for k in loop]
        if text=='rock':
            # A single cut step uses one dressed face across its full width.
            st=[(.508+.231*coords[k][axes[0]],.046+.15*coords[k][axes[1]]) for k in loop]
        face([corners[k] for k in loop],text,st,side)

def plate(side,x0,x1,d,z0,z1,name,st=None):
    face(((x0,d,z0),(x1,d,z0),(x1,d,z1),(x0,d,z1)),name,st,side)

def stone(side,x0,x1,z0,z1,j,d):
    k=(j*7+side*3)%16
    def tile(u,v):
        return ((k%4+.006+.988*u)/4,(k//4+.006+.988*v)/4)
    shift=.015*sin(j*14+side)
    a,b=d+shift,d-shift
    p=[(x0,a,z0),(x1,b,z0),(x1,b,z1),(x0,a,z1)]
    face(p,'rock',[tile(u,v) for u,v in ((0,0),(1,0),(1,1),(0,1))],side)
    for i in range((2,4,4)[tier]):
        idx=(1,3,2,0)[i]
        s,t=p[idx],p[(idx+1)%4]
        face([(s[0],2.832,s[2]),(t[0],2.832,t[2]),t,s],'rock',
             [tile(u,v) for u,v in ((.05,.07),(.95,.07),(.95,.24),(.05,.24))],side)
block(0,-2.854,2.854,-2.854,2.711,spec['lo'][2],1.007,'beam','flrbt')
for a,b in ((-2.854,-.18),(1.203,2.854)):
    block(0,a,b,2.684,2.833,.0,1.002,'beam','flrt')
for s in range(4):
    for j in range(2):
        n=5+(s+j)%2
        spans=[(-2.889,2.889,n)] if s else [(-2.889,-.18,3),(1.202,2.889,2)]
        for a,b,m in spans:
            edges=[a]+[a+(b-a)*i/m+.125*sin(3*i+8*j+s+5*a) for i in range(1,m)]+[b]
            for i,(l,r) in enumerate(zip(edges,edges[1:])):
                z=j*.503
                stone(s,l+.005,r-.005,z,z+.5,i+7*j+int(4*b),2.913+.01*sin(s+i+j))
print('Stones',count())

def window(s,c):
    a,b=c-.5,c+.5
    plate(s,a,b,2.77,1.704,2.561,'glass')
    for x in (a,b):
        block(s,x-.054,x+.054,2.739,2.925,1.652,2.605,'beam','flr',seed=s)
        if tier:
            block(s,x-.03,x+.03,2.901,2.937,1.706,2.56,'board','flr',seed=1)
    block(s,a-.156,b+.156,2.745,3.022,1.59,1.706,'light','flrtu',seed=8)
    block(s,a-.132,b+.132,2.745,2.977,2.545,2.672,'pine','flrtu',seed=3)
    block(s,c-.027,c+.027,2.755,2.849,1.689,2.57,'light','flr',seed=9)
    block(s,a,b,2.755,2.837,2.11,2.161,'light','ftu',seed=12)
    if tier:
        for x in (a,b):
            block(s,x-.053,x+.053,2.819,2.981,1.515,1.6,'beam','flru',seed=9)
    if tier==2:
        for z in (1.717,2.493):
            block(s,a+.03,b-.03,2.769,2.846,z,z+.047,'board','ftu',seed=8)

def siding(s):
    c=(-.9 if s==1 else .3)
    plate(s,-2.868,2.868,2.701,.94,3.084,'beam')
    if s in (1,3):
        window(s,c)
        for j in range(2):
            z=2.976+j*.212
            block(s,-2.818,2.818,2.78,2.846,z,z+.214,"board","f",seed=j+3)
    # Milled half-lap siding with mitered cutouts at both recessed windows.
    for i in range(9):
        z=1+i*.22
        spans=[(-2.82,2.82)]
        if s in (1,3) and 3<=i<=6:
            spans=[(-2.82,c-.489),(c+.489,2.82)]
        for a,b in spans:
            j=(i+3*s)%8
            d=2.859+.008*cos(i*1.72+s)
            profile=[(d,z,0),(2.835,z+.218,1)]
            if tier: profile.insert(0,(2.811,z-.002,.0));profile[1]=(d,z+.012,.074)
            if tier==2: profile.insert(-1,(2.842,z+.204,.925))
            for (d0,h0,v0),(d1,h1,v1) in zip(profile,profile[1:]):
                uv0,uv1=(a+2.82)/5.64,(b+2.82)/5.64
                face(((a,d0,h0),(b,d0,h0),(b,d1,h1),(a,d1,h1)),'board',
                     [(uv0,(j+v0)/8),(uv1,(j+v0)/8),(uv1,(j+v1)/8),(uv0,(j+v1)/8)],s)
for s in (1,2,3):
    siding(s)
# Purlins run into both walls. The gable changes grain above the lintel.
def ceiling(x):return 4.903-.527*abs(x)
for s in (0,2):
    z0=.97 if s==0 else 2.979
    plate(s,-2.82,2.82,2.717,z0,3.12,'beam')
    face(((-2.828,2.717,3.117),(2.828,2.717,3.117),(0,2.717,4.892)),'beam',[(0,0),(1,0),(.5,1)],s)
    for i in range(28):
        a,b=(i-14)*.2,(i-13)*.2-.004
        z=3.285 if not s and 10<=i<=21 else z0
        row=(i*7+s)%10
        d=2.842+.01*cos(i*6.86)
        def st(x,z):return (.043+.24*(z-.95),(row+(.025 if x==a else .975))/10)
        points=[(a,d,z),(b,d,z),(b,d,ceiling(b)),(a,d,ceiling(a))]
        face(points,'pine',[st(x,h) for x,_,h in points],s)
        if tier==2 or (tier and i%2==0):
            face((points[1],(b,2.806,z),(b,2.806,ceiling(b)),points[2]),'beam',side=s)
for s in range(4):
    block(s,2.659,2.914,2.659,2.914,.99,3.356,'pine','frlb',seed=5+s)
for j,x in enumerate((-2.16,-1.431,-.858,1.55,2.32)):
    block(0,x-.061,x+.061,2.81,2.904,.993,ceiling(x)-.035,'beam','flr',seed=j)
print('Walls',count())

def door():
    for i in range(11):
        z=1+i*.208
        block(0,-.815,1.604,2.722,2.796,z,z+.205,'board','f',seed=i)
    for x in (-.084,1.124):
        block(0,x-.066,x+.066,2.719,2.931,.178,2.571,'light','flr',seed=7)
    for i in range(7):
        x=-.028+i*.157
        block(0,x,x+.151,2.722,2.813+.005*sin(i),.189,2.566,'pine','f' if not tier else 'flr',seed=i)
    for z in (.637,2.034):
        block(0,.014,1.027,2.8,2.883,z,z+.124,'board','flrtu',seed=4)
        if tier:
            for x in (.062,.968):
                plate(0,x,x+.034,2.885,z+.039,z+.07,'iron')
    block(0,-.19,1.23,2.76,2.964,2.544,2.706,'light','flrtu',seed=5)
    block(0,-.208,1.248,2.77,2.912,2.84,3.118,'pine','flrtu',seed=2)
    block(0,.862,.944,2.804,2.938,1.23,1.47,'iron','flrtu')
    if tier:
        block(0,.879,.944,2.937,2.994,1.422,1.468,'iron','flrtu')
    block(0,-.156,1.206,2.736,3.388,.0,.218,'rock','flrt')
    # Worn iron pull, with the grip standing proud of the backing plate.
    block(0,.886,.929,2.931,2.986,1.254,1.444,'iron','flrtu')
    if tier:
        block(0,-.148,1.202,2.84,3.367,.216,.244,'rock','flrt')
door()
for x in (-2.15,-1):
    block(0,x-.078,x+.078,3.053,3.263,.0,.54,'board','flrb',seed=3)
block(0,-2.321,-.823,2.977,3.342,.496,.618,'light','flrtbu',seed=2)
block(0,-2.305,-.856,2.79,2.982,.998,1.195,'light','flrtu',seed=4)
if tier:
    block(0,-2.233,-.921,3.04,3.29,.424,.498,'board','flrbu',seed=4)
    for x in (-2.146,-1.012):
        plate(0,x-.015,x+.015,2.984,1.074,1.105,'iron')
print('Entry',count())

def bank(side,lo,hi,w,base,height,reach,n,m,phase):
    # Each ribbon starts inside the masonry and ends just below grade. The
    # windward flank and toe have different lengthwise profiles.
    rows=[]
    for i in range(n+1):
        t=i/n
        wave=.65*sin(8*t+phase)+.35*cos(21*t+.7*phase)+.19*sin(37*t+phase)
        h=height*(.026+.96*sin(pi*t)**.76)*(.98+.044*wave)
        if side==1:
            # The crest extends towards the lee corner. Two broad lobes
            # dissolve outward into an apron of redistributed powder.
            a=min(1,t/.515)
            b=min(1,(1-t)/.317)
            h=height*a*a*(3-2*a)*b*b*(3-2*b)*(.93+.049*sin(10*t+1)+.026*wave)+.006
        length=reach*(.121+.85*sin(pi*t)**.44)*(.99+.12*sin(13*t+phase)+.052*wave)
        col=[]
        for j in range(m+1):
            q=j/m
            x=lo+(hi-lo)*t+.047*sin(phase+11*t)*q*sin(pi*t)**.5
            d=w+q*length
            z=base+h*(1-q**1.41)**1.46*(1+.033*sin(18*t+phase+5*q))-.009*q
            col.append((x,d,z))
        rows.append(col)
    for i in range(n):
        for j in range(m):
            loop=((i,j),(i,j+1),(i+1,j+1),(i+1,j))
            face([rows[a][b] for a,b in loop],'snow',[(a/n,b/m) for a,b in loop],side,.88)
bank(1,-1.19,2.948,2.765,0,1.133,1.127,(8,11,14)[tier],(3,4,6)[tier],2)
bank(2,-2.58,1.349,2.745,0,.785,.869,(7,9,13)[tier],(2,3,4)[tier],4)
# A small remnant on one end of the bench, with contact down to the seat.
def cushion():
    n=(6,8,11)[tier]
    def pt(i,s):
        a=tau*i/n
        return (-1.976+.308*s*cos(a),3.172-.159*s*sin(a),.619+.119*(1-s**2)+.004*sin(4*a))
    for i in range(n):
        face((pt(i,1.08),pt(i+1,1.08),pt(i+1,.68),pt(i,.68)),'snow',blend=.71)
        face((pt(i,.68),pt(i+1,.68),(-1.962,3.178,.756)),'snow',[(0,0),(1,0),(.5,1)],blend=.82)
cushion()
print('Drifts',count())

def roof():
    w,h=spec['hi'][:2]
    # The roof deck itself spans the whole gable and seals the wall edges.
    for sign in (-1,1):
        u,v=(-w,0) if sign<0 else (0,w)
        def p(x,d,k):return (x,d,4.868-.527*abs(x)+k)
        for s in (0,2):
            face([p(x,3.694,k) for x,k in ((u,0),(v,0),(v,.232),(u,.232))],'beam',side=s)
            if tier:
                face([p(x,3.708,k) for x,k in ((u,.16),(v,.16),(v,.193),(u,.193))],'board',side=s)
        face([p(x,d,0) for x,d in ((u,-3.692),(v,-3.692),(v,3.692),(u,3.692))],'beam')
        face([p(x,d,.232) for x,d in ((u,3.692),(v,3.692),(v,-3.692),(u,-3.692))],'beam')
        block(1 if sign>0 else 3,-3.692,3.692,w-.091,w,2.753,2.988,'beam','flrbu')
    for side in (0,2):
        for i,x in enumerate((-3.44,-2.106,-.878,0,.878,2.106,3.44)):
            # Full round timber ends are cut square across the grain.
            n=(6,7,9)[tier]
            radius=.123 if i==3 else .111
            pos=4.787-.527*abs(x)-(.014 if not x else 0)
            def pp(k,d):return x+radius*cos(tau*k/n),d,pos+radius*sin(tau*k/n)
            for j in range(n):
                face((pp(j,2.79),pp(j+1,2.79),pp(j+1,h),pp(j,h)),'board',
                     ((0,0),(0,.125),(.69,.125),(.69,0)),side)
            face([pp(j,h) for j in range(n)],'end',[(.5+.49*cos(tau*j/n),.5+.49*sin(tau*j/n)) for j in range(n)],side)
    nx,ny=((8,7),(10,9),(14,11))[tier]
    rx=[-w+.03,-w+.213]+[(i*2/(nx-4)-1)*(w-.52) for i in range(nx-3)]+[w-.213,w-.03]
    ry=[3.71,3.516]+[3.26*(1-2*i/(ny-4)) for i in range(ny-3)]+[-3.516,-3.71]
    pts={}
    for i,x in enumerate(rx):
        for j,d in enumerate(ry):
            edge=min(i,nx-i,j,ny-j)
            xx=x+.024*sin(3*d+1.4*x) if i in (0,nx) else x
            dd=d+.009*cos(3*x+1.7*d) if j in (0,ny) else d
            z=5.094-.527*abs(xx)+(.019,.184,.255)[min(2,edge)]
            z+=.026*sin(2*x+.87*d)+.019*cos(4*d-x*5)+.011*sin(9*d+2*x)
            if not edge:z-=.018
            pts[i,j]=(xx,dd,z)
    for i in range(nx):
        for j in range(ny):
            loop=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
            verts=[pts[k] for k in loop]
            face(verts,'snow',[(.5+x*.124,.5-d*.134) for x,d,z in verts],blend=.79)
roof()
print('Roof',count())

def flue():
    x,y=1.25,.55
    def stack(rings,material,n,cap=False,center=(x,y)):
        def pt(i,k):
            r,z,slope=rings[k]
            a=tau*i/n
            return center[0]+r*cos(a),-center[1]-r*sin(a),z-r*cos(a)*slope
        for k in range(len(rings)-1):
            for i in range(n):
                face((pt(i,k),pt(i+1,k),pt(i+1,k+1),pt(i,k+1)),material,
                     [(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)],blend=.38)
        if cap:
            face([pt(i,-1) for i in range(n)],material,[(.5+.48*cos(tau*i/n),.5+.48*sin(tau*i/n)) for i in range(n)])
    k=(8,10,14)[tier]
    stack([(.146,4.47,0),(.146,5.597,0)],'iron',k,True)
    stack([(.222,5.681,0),(.206,5.73,0)],'iron',k,True)
    for a in (-.09,.09):
        stack([(.022,5.591,0),(.022,5.692,0)],'iron',3,False,(x+a,y))
    stack([(.426,4.45,.527),(.42,4.859,.485),(.147,4.906,.417)],'zinc',k)
    if tier:
        stack([(.431,4.824,.485),(.433,4.86,.485)],'iron',k)
        stack([(.155,5.528,0),(.155,5.567,0)],'zinc',k)
    if tier==2:
        stack([(.188,4.902,.42),(.181,4.926,.42),(.154,5.008,0)],'iron',k)
        stack([(.155,5.564,0),(.159,5.602,0)],'iron',k)
flue()
print('Total',count())
mesh=bpy.data.meshes.new('Refuge | gable and drifts')
assert count()<=(1362,2043,2724)[tier],count()
mesh.from_pydata(vertices,[],polys)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Refuge 031 | Alpine shelter',mesh)
bpy.context.scene.collection.objects.link(obj)
layer=mesh.uv_layers.new()
assert len(layer.data)==len(texcoords)
for j,t in enumerate(texcoords):
    layer.data[j].uv=t
sums={}
for f,w in zip(mesh.polygons,soft):
    if w:
        for j in f.vertices:
            key=tuple(vertices[j])
            sums.setdefault(key,Vector())
            sums[key]+=f.normal
normals=[]
for f,w in zip(mesh.polygons,soft):
    f.use_smooth=True
    for j in f.vertices:
        n=f.normal
        if w:
            n=n.lerp(sums[tuple(vertices[j])].normalized(),w).normalized()
        normals.append(n)
mesh.normals_split_custom_set(normals)
mat=materials.build_material('Refuge | split granite and larch','paper',overrides={
    'Roughness':.84,'Specular IOR Level':.16})[0]
tree=mat.node_tree
bsdf=tree.nodes['Principled BSDF']
paint=tree.nodes.new('ShaderNodeTexImage')
paint.location=(-550,240)
paint.image=bpy.data.images.load(str(Path(work)/'refuge.jpg'))
paint.image.pack()
tree.links.new(paint.outputs['Color'],bsdf.inputs['Base Color'])
mesh.materials.append(mat)
mesh.update()
