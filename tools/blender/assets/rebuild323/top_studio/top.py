"""Construct 039 with Blender Studio. All wall coordinates are measured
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
def block(side,x0,x1,d0,d1,z0,z1,kind='light',show='fblrtu',axis=None,cap=None,seed=0):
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
        frac=min(1.,max(.17,dims[axes[0]]/6.75)) if text!='end' else 1.
        start=(.5+.48*sin(seed*7.7+normal*2.3))*(1-frac)
        st=[(start+frac*coords[k][axes[0]],(row+.039+.95*coords[k][axes[1]])/row_count) for k in loop]
        face([corners[k] for k in loop],text,st,side)

def plate(side,x0,x1,d,z0,z1,name,st=None):
    face(((x0,d,z0),(x1,d,z0),(x1,d,z1),(x0,d,z1)),name,st,side)

def poly(points,kind,st=None,blend=0):
    face([(x,-y,z) for x,y,z in points],kind,st,0,blend)
def box(a,b,k,show='fblrtu',seed=0):
    x,y,z=a
    X,Y,Z=b
    block(0,x,X,-Y,-y,z,Z,k,show,seed=seed)
def tube(A,B,l,h,kind,ends=0,n=4,rnd=False,scale=1):
    # Use a common tangent frame to keep the square girder faces aligned.
    a,b=Vector(A),Vector(B)
    t=(b-a).normalized()
    ax=Vector((1,0,0)) if abs(t.x)<.8 else Vector((0,1,0))
    v=t.cross(ax).normalized()
    u=v.cross(t)
    if rnd:
        section=[u*l*cos(tau*i/n)+v*h*sin(tau*i/n) for i in range(n)]
    else:
        section=[u*l*i*.5+v*h*j*.5 for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    ab=[a+p for p in section]
    bb=[b+p*scale for p in section]
    for i in range(n):
        j=(i+1)%n
        z0,z1=(i/n,(i+1)/n) if rnd else (.02,.98)
        if kind in ROWS:z0,z1=(.05/ROWS[kind],.965/ROWS[kind])
        if scale:
            poly((ab[i],ab[j],bb[j],bb[i]),kind,[(0,z0),(0,z1),(1,z1),(1,z0)],.71 if rnd else 0)
        else:poly((ab[i],ab[j],b),kind,[(0,z0),(0,z1),(1,.5)])
    tex=[(.5+.48*cos(tau*i/n),.5+.48*sin(tau*i/n)) for i in range(n)]
    if ends&1:poly(ab[::-1],kind,tex[::-1])
    if ends&2:poly(bb,kind,tex)
def rod(a,b,r,kind,n=6,ends=0,scale=1):tube(a,b,r,r,kind,ends,n,True,scale)
def cap(x,y,l,h,z,height,n,seed):
    def q(i,s):
        a=tau*i/n
        w=1+.072*sin(5*a+seed)+.056*sin(3*a+seed)
        return (x+l*s*w*cos(a),y+h*s*w*sin(a),z+height*(1-s**2)+.015*sin(seed+4*a))
    for i in range(n):
        poly((q(i,1.04),q(i+1,1.04),q(i+1,.66),q(i,.66)),'snow',blend=.79)
        poly((q(i,.66),q(i+1,.66),(x+.04,y-.018,z+height)),'snow',[(0,0),(1,0),(.5,1)],.84)
def bolt(s,x,d,z,r=.065):
    if tier==2 and (r>.045 or z<2.5):
        rod(place((x,d-.013,z),s),place((x,d+.03,z),s),r,'zinc',5,2)
    else:
        plate(s,x-r,x+r,d+.004,z-r,z+r,'zinc')
def legs(sign):
    # Exact 0.60 m seat under the four workdetail.zig anchor patterns.
    x=sign*3.75
    side=1 if sign>0 else 3
    for j,y in enumerate((-3.,5.)):
        m=1 if j==0 else -1
        lo=(x-.535 if sign>0 else spec['lo'][0])
        hi=(spec['hi'][0] if sign>0 else x+.535)
        box((lo,y-.49,spec['lo'][2]),(hi,y+.49,-.074),'concrete','flrbt')
        box((x-.61,y-.605,-.102),(x+.61,y+.605,.452),'concrete','flrbt')
        box((x-.367,y-.352,.442),(x+.367,y+.352,.60),'iron','flrbt')
        cap(x-.045*sign,y-.344*m,.578,.291,.445,.115,(5,7,9)[tier],sign*6+j)
        foot=(x,y,.553)
        joint=(sign*3.,y+.9*m,3.633)
        tube(foot,joint,.437,.431,'iron')
        # Endplates overlap the actual leg at the intermediate height.
        u=(y+m*.448)*sign
        block(side,u-.317,u+.32,3.488,3.628,1.861,2.34,'green','flrtu')
        for h in (1.981,2.233):
            for dx in (-.204,.204):
                bolt(side,u+dx,3.628,h,.045)
        if tier:
            box((x-.38,y-.374,.566),(x+.38,y+.378,.602),'zinc','flrbt')
            # Bolt sets are added in workdetail.zig.
        anchor=(sign*3.401,y+.452*m,2.106)
        tube(anchor,(sign*3.096,1.0-.122*m,3.609),.169,.144,'green')
    tube((sign*3.391,-2.607,2.092),(sign*3.391,4.604,2.092),.14,.191,'green')
    if tier:
        tube((sign*3.117,-2.24,3.397),(sign*3.117,4.267,3.397),.132,.193,'iron')
        box((sign*3.08-.211,.72,3.286),(sign*3.08+.211,1.28,3.567),'green')
for sign in (-1,1):legs(sign)
print('Trusses',count())

def deck():
    box((-4.14,-4.4,3.52),(4.14,5.34,3.929),'green','flrbu')
    for x in (-3.6,-1.2,1.2,3.6):
        box((x-.12,-4.3,3.3),(x+.12,5.2,3.54),'green','flrbu')
    # Continuous tongue and groove boarding and an exposed green edge.
    for j in range(3):
        y=-4.4+j*9.74/3
        poly(((-4.14,y,3.955),(4.14,y,3.955),(4.14,y+9.74/3,3.955),(-4.14,y+9.74/3,3.955)),'floor')
    box((-4.14,-4.4,3.913),(4.14,5.34,3.957),'light','flrb')
    for sign in (-1,1):
        for x,y in ((2.57,-4.296),(4.016,-4.296),(4.016,-2.489)):
            box((sign*x-.049,y-.049,3.85),(sign*x+.049,y+.049,5.063),'green','flrb')
        for a,b in (((sign*2.51,-4.296,5.049),(sign*4.076,-4.296,5.049)),
                    ((sign*4.016,-4.296,5.049),(sign*4.016,-2.416,5.049))):
            tube(a,b,.117,.111,'snow',3)
        for x in (2.62,3.75,4.01):
            bolt(0,x*sign,4.401,3.755,.046)
        for y in (-3.91,-1.92,.86,3.656,5.09):
            bolt(1 if sign>0 else 3,y*sign,4.141,3.743,.045)
        if tier:
            for y in (-4.296,-2.489):
                box((sign*4.016-.104,y-.114,3.938),(sign*4.016+.104,y+.114,4.056),'zinc','flrbt')
    for side in (1,2,3):
        d=5.299 if side==2 else 4.094
        a,b=(-4.139,4.139) if side==2 else (-2.39,5.27) if side==1 else (-5.27,2.39)
        n=(6,10,14)[tier]
        def point(i,j):
            x=a+(b-a)*i/n
            depth=(d-.575,d-.33,d+.021)[j]
            z=3.942+(0.,.101,.041)[j]+.038*sin(.73*side+2.41*i+j)
            if j==2:z=3.931
            return x,depth,z
        for i in range(n):
            for j in range(2):
                face((point(i,j+1),point(i+1,j+1),point(i+1,j),point(i,j)),'snow',side=side,blend=.87)
deck()

def ramp():
    # Thick worn apron seats on the hinge spanning the front deck girder.
    p=[(-2.446,-6.006,3.32),(2.446,-6.006,3.32),(2.446,-4.352,3.956),(-2.446,-4.352,3.956)]
    q=[(x,y,z-.164) for x,y,z in p]
    poly(p,'ramp')
    poly(q[::-1],'iron')
    for i in (1,3):
        poly((q[i],q[(i+1)%4],p[(i+1)%4],p[i]),'zinc')
    box((-2.498,spec['lo'][1],3.136),(2.498,-5.94,3.36),'yellow')
    rod((-2.475,-4.39,3.92),(2.475,-4.39,3.92),.083,'zinc',(6,8,10)[tier],3)
    for sign in (-1,1):
        x=sign*2.398
        tube((x,-5.995,3.327),(x,-4.353,3.96),.143,.183,'iron',3)
        tube((x,-5.934,3.438),(x,-4.366,4.037),.128,.042,'light',3)
        tube((x,-4.215,3.53),(x,-5.065,3.626),.145,.178,'green',3)
        if tier:
            for k in range(2*tier):
                a=sign*(.08+k*1.268/tier)
                rod((a,-4.39,3.921),(a+sign*.324,-4.39,3.921),.092,'iron',6)
            tube((x,-4.593,3.822),(x,-4.298,3.935),.246,.062,'zinc',3)
ramp()
print('Deck',count())
def window(s,c,d):
    z1=6.549 if s==2 else 6.653
    z0=5.447
    a,b=c-.684,c+.684
    plate(s,a,b,d+.012,z0,z1,'glass')
    for x in (a,b):
        block(s,x-.062,x+.062,d-.06,d+.134,z0-.044,z1+.072,'light','flr',seed=s+2)
    for z in (z0-.075,z1-.024):
        block(s,a-.071,b+.072,d-.088,d+.186,z,z+.105,'light','flrtu',seed=s)
        block(s,a-.062,b+.061,d+.102,d+.189,z+.103,z+.142,'snow','ft')
    block(s,c-.028,c+.028,d+.012,d+.072,z0,z1,'light','flr')
    z=(z0+z1)/2
    block(s,a,b,d+.012,d+.08,z-.028,z+.028,'light','ftu')
    if tier:
        for x in (a+.046,b-.079):
            block(s,x,x+.039,d+.048,d+.146,z0+.033,z1-.024,'beam','flr')

def wall(s):
    d=4.628 if s==2 else 3.385
    lo,hi=(-3.367,3.367) if s==2 else (-2.403,4.61) if s==1 else (-4.61,2.403)
    centers=(-1.55,0,1.55) if s==2 else (0,)
    for c in centers:window(s,c,d)
    # An actual cut-through under each fairlead keeps both rope runs visible.
    bounds=[lo,hi]+[x+dx for x in centers for dx in (-.671,.671)]
    if s==2:bounds.extend([x+dx for x in (-2.366,2.366) for dx in (-.135,.135)])
    bounds=sorted(set(bounds))
    j=0
    for a,b in zip(bounds,bounds[1:]):
        mid=(a+b)*.5
        spans=[(3.944,11.016)]
        if any(abs(mid-x)<.671 for x in centers):
            spans=[(3.944,5.455),(6.546 if s==2 else 6.636,11.016)]
        if s==2 and abs(abs(mid)-2.366)<.132:
            spans=[(3.944,10.442),(10.827,11.016)]
        n=max(1,round((b-a)/.337))
        for i in range(n):
            x=a+(b-a)*i/n
            y=a+(b-a)*(i+1)/n
            for z,Z in spans:
                offset=d-.005-.018*(.5+.5*cos(j*2.421+s*3))
                k=(3*j+s*7)%14
                h0=.01+(z-3.944)*.138
                h1=.01+(Z-3.944)*.138
                plate(s,x,y,offset,z,Z,'panel',[(h0,(k+.009)/14),(h0,(k+.989)/14),
                                               (h1,(k+.989)/14),(h1,(k+.009)/14)])
                if tier or j%2==0:
                    block(s,x,x+.013,d-.043,d-.002,z,Z,'panel','r',seed=j)
                if tier==2 and j%3==1:
                    block(s,x,x+.014,d-.029,d+.007,z,Z,'panel','fl',seed=j)
                # Inward-facing lining keeps the open machine room legible.
                block(s,x,y,d-.102,d-.098,z,Z,'panel','b',seed=j+s*7)
            j+=1
    if s!=2:
        block(s,lo,hi,d-.146,d+.177,7.802,8.048,'light','fbut',seed=s)
    else:
        block(s,lo,hi,d-.21,d-.081,7.802,8.048,'light','but',seed=3)
for s in (1,2,3):wall(s)
for sign in (-1,1):
    x=sign*3.424
    for j,y in enumerate((-2.38,1.1,4.58)):
        box((x-.17,y-.17,3.944),(x+.17,y+.17,11.036),'light','flrb',seed=j+1)
        if tier:
            box((x-.196,y-.193,3.934),(x+.196,y+.193,4.182),'iron','flrbt')
            box((x-.184,y-.187,10.754),(x+.184,y+.187,10.987),'beam','flrbu')
    if tier:
        for y in (-2.38,4.374):
            tube((sign*3.221,y,10.121),(sign*2.264,y,11.028),.158,.194,'beam')
for s,d in ((0,2.433),(2,4.653)):
    block(s,-3.467,3.467,d-.163,d+.089,10.883,11.178,'light','flrbu')
    n=(18,22,28)[tier]
    for i in range(n):
        a=(i/n-.5)*6.92
        b=((i+1)/n-.5)*6.92
        k=i%3
        face(((a,d,11.095),(b,d,11.095),(b,d,12.627-.43*abs(b)),(a,d,12.627-.43*abs(a))),
             'beam',[(.06,(k+.015)/3),(.06,(k+.989)/3),(.6,(k+.989)/3),(.6,(k+.015)/3)],s)
    if tier:
        for k in (-1,1):
            tube(place((0,d-.072,12.401),s),place((k*3.21,d-.072,11.087),s),.144,.147,'light')
print('Structure',count())

def roof():
    def under(x):return 12.588-abs(x)*.443
    for side,d in ((0,2.798),(2,5.208)):
        for sign in (-1,1):
            a,b=sorted((0,sign*4.012))
            face(((a,d,under(a)),(b,d,under(b)),(b,d,under(b)+.335),(a,d,under(a)+.335)),'beam',side=side)
            if tier:
                tube(place((a,d+.025,under(a)+.07),side),place((b,d+.025,under(b)+.07),side),.084,.062,'light',3)
    for sign in (-1,1):
        a,b=sorted((0,sign*4.012))
        poly(((a,5.208,under(a)),(b,5.208,under(b)),(b,-2.798,under(b)),(a,-2.798,under(a))),'beam')
        poly(((a,-2.798,under(a)+.199),(b,-2.798,under(b)+.199),(b,5.208,under(b)+.199),(a,5.208,under(a)+.199)),'beam')
        x=3.961*sign
        box((x-.063,-2.795,10.749),(x+.063,5.205,11.099),'beam','flrbu')
        for j in range(9):
            y=-2.693+.928*j+.172*sin(j*3.47+sign)
            length=.225+.272*(.5+.5*sin(j*7.01+sign))
            rod((x,y,10.82),(x,y,10.792-length),.038,'snow',3+tier,0,0)
        for j in range((3,5,7)[tier]):
            y=-2.649+7.741*j/((3,5,7)[tier]-1)
            tube((sign*3.18,y,11.136),(sign*3.99,y,10.767),.161,.126,'beam',2)
    nx,ny=((8,6),(10,9),(14,12))[tier]
    xs=[-4.051,-3.907]+[-3.612+7.224*i/(nx-4) for i in range(nx-3)]+[3.907,4.051]
    ys=[-2.829,-2.679]+[-2.405+7.16*i/(ny-4) for i in range(ny-3)]+[5.076,5.242]
    pts={}
    for i,x in enumerate(xs):
        for j,y in enumerate(ys):
            edge=min(i,nx-i,j,ny-j)
            h=(.253,.422,.527)[min(2,edge)]
            z=under(x)+h+.026*sin(3.1*x+2.3*y)+.034*cos(2.9*y-1.65*x)
            pts[i,j]=(x+.017*cos(y*4+x),y+.024*sin(x*3+y),z if edge else min(z,under(x)+.244))
    # Clamp the height only on the snow crown. The mechanics stay world aligned.
    peak=max(z for x,y,z in pts.values())
    for k,(x,y,z) in pts.items():
        pts[k]=(x,y,z+(spec['hi'][2]-peak)*max(0,1-abs(x)*.4))
    for i in range(nx):
        for j in range(ny):
            p=[pts[k] for k in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))]
            poly(p,'snow',[(.5+x*.121,.5+(y-1.18)*.12) for x,y,z in p],blend=.86)
roof()
print('Roof',count())

# In game, the span centred at z=54 terminates at z=58, six metres
# behind the origin of the unrotated top station at z=64. Blender +Y
# maps to game -Z. Both wire axes follow src/client/alpinelift.zig.
gauge=1.82*1.3
axis_y=-3.24
axis_z=9.60
endpoint=10.81
segments=(20,28,36)[tier]

def winding():
    # The two tangents meet the half-wrap at the centre line of the
    # bullwheel. Continue the straight ends through the two rear fairleads.
    rings=[]
    n=(4,6,8)[tier]
    def ring(a,y,z):
        pts=[]
        for i in range(n):
            q=tau*i/n
            radius=gauge+.041*cos(q)
            pts.append((radius*cos(a),y+radius*sin(a),z+.031*sin(q)))
        rings.append(pts)
    ring(pi,spec['hi'][1],endpoint)
    for i in range(segments//2+1):
        ring(pi+tau*i/segments,axis_y,axis_z)
    ring(2*pi,spec['hi'][1],endpoint)
    for a,b in zip(rings,rings[1:]):
        for i in range(n):
            j=(i+1)%n
            poly((a[i],b[i],b[j],a[j]),'rope',[(0,i/n),(1,i/n),(1,(i+1)/n),(0,(i+1)/n)],.84)
    for sign in (-1,1):
        # The line runs through an opening in the rear wall, not through
        # the timber cladding. A short plated sill supports the guide.
        x=sign*gauge
        z=axis_z+(endpoint-axis_z)*(4.65-axis_y)/(spec['hi'][1]-axis_y)
        box((x-.245,4.47,z-.21),(x+.245,4.81,z-.083),'iron','flrbt')
        rod((x-.194,4.679,z-.118),(x+.194,4.679,z-.118),.084,'zinc',6,3)
        if tier:
            for dx in (-.178,.178):
                box((x+dx-.034,4.506,z-.18),(x+dx+.034,4.794,z+.146),'zinc')
winding()

def sheave():
    section=[(2.205,-.174),(2.378,-.174),(2.33,-.042),
             (2.33,.042),(2.378,.174),(2.205,.174)]
    if tier:
        section[2:4]=[(2.376,-.073),(2.323,-.032),(2.323,.032),(2.376,.073)]
    def p(j,r,h):
        return (r*cos(j*tau/segments),axis_y+r*sin(j*tau/segments),axis_z+h)
    for j in range(segments):
        for k,(a,b) in enumerate(zip(section,section[1:]+section[:1])):
            blue=k not in (0,len(section)-1,len(section)-2,len(section)//2-1)
            m='blue' if blue else 'iron'
            phase=(j%4)/4
            poly((p(j,*a),p(j+1,*a),p(j+1,*b),p(j,*b)),m,
                 [(phase,0),(phase+.25,0),(phase+.25,1),(phase,1)])
    for i in range(6):
        a=i*tau/6+.24
        tube((.205*cos(a),axis_y+.205*sin(a),axis_z),(2.251*cos(a),axis_y+2.251*sin(a),axis_z),.158,.196,'blue')
    rod((0,axis_y,9.371),(0,axis_y,9.829),.413,'iron',segments//2,3)
    if tier:
        rod((0,axis_y,9.808),(0,axis_y,9.885),.476,'zinc',segments//2,2)
sheave()
print('Return', count())

def axle():
    box((-.607,-3.844,3.944),(.607,-2.636,4.149),'concrete','flrbt')
    box((-.49,-3.73,4.123),(.49,-2.75,4.247),'zinc','flrbt')
    box((-.318,-3.554,4.228),(.318,-2.926,9.301),'iron','flrb')
    box((-.405,-3.636,4.21),(.405,-2.844,4.567),'iron','flrbt')
    box((-.392,-3.626,9.136),(.392,-2.854,9.342),'zinc')
    rod((0,axis_y,9.271),(0,axis_y,10.481),.269,'zinc',(8,10,12)[tier])
    # Transverse beam connects back to each jamb with a continuous steel
    # shoe. The block straddles both flanges and seats over the shaft.
    box((-3.358,-3.434,10.016),(3.358,-3.012,10.474),'iron')
    box((-.455,-3.703,9.963),(.455,-2.844,10.485),'iron')
    box((-.536,-3.782,9.925),(.536,-2.76,10.048),'zinc')
    for sign in (-1,1):
        x=sign*3.215
        box((x-.211,-3.499,9.983),(x+.211,-2.287,10.52),'iron')
        box((x-.239,-3.542,9.969),(x+.239,-3.461,10.537),'case')
        for z in (10.064,10.429):
            for dx in (-.129,.129):bolt(0,x+dx,3.543,z,.058)
        for z in (4.332,9.225,10.251):
            bolt(0,.262*sign,3.71 if z>9.99 else 3.638,z,.054)
        if tier:
            tube((x,-3.173,10.052),(x,-2.463,9.381),.164,.202,'iron')
            box((x-.184,-2.647,9.266),(x+.184,-2.327,9.672),'zinc')
    if tier:
        for z in (10.01,10.441):
            box((-3.108,-3.47,z),(3.108,-2.98,z+.064),'case')
    if tier==2:
        for x in (-.42,.42):
            for y in (-3.631,-2.848):
                rod((x,y,4.204),(x,y,4.344),.053,'zinc',5,2)
axle()

def cabinets():
    for i,(a,b,y,z) in enumerate(((-1.32,-.324,1.617,5.366),(.42,1.391,1.865,5.916))):
        box((a,y,3.937),(b,y+1.16,z),'case','flrbt')
        plate(0,a+.063,b-.063,-y+.014,4.036,z-.067,'green')
        box((b-.18,y-.067,4.529),(b-.121,y,4.734),'zinc','flrtu')
        if tier:
            for j in range(6):
                bottom=z-.209-j*.051
                plate(0,a+.17,b-.17,-y+.021,bottom,bottom+.03,'iron')
cabinets()
print('Total',count())
mesh=bpy.data.meshes.new('Terminal | machine bay')
assert count()<=(2556,3873,5164)[tier],count()
mesh.from_pydata(vertices,[],polys)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Top station 039 | Alpine shelter',mesh)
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
mat=materials.build_material('Top | zinc and juniper','paper',overrides={
    'Roughness':.84,'Specular IOR Level':.16})[0]
tree=mat.node_tree
bsdf=tree.nodes['Principled BSDF']
paint=tree.nodes.new('ShaderNodeTexImage')
paint.location=(-550,240)
paint.image=bpy.data.images.load(str(Path(work)/'top.jpg'))
paint.image.pack()
tree.links.new(paint.outputs['Color'],bsdf.inputs['Base Color'])
mesh.materials.append(mat)
mesh.update()
