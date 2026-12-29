"""Luffing tower crane. Preserve the pinned boom, reach and hook datum at all tiers."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fabrication import Parts, build, Vector, cos, sin, tau

def crane(name,tier):
    cells={i:(0,(256*(i%4)+4)/1024,(256*(i//4)+4)/1024,248/1024,248/1024) for i in range(16)}
    m=Parts('crane_mif',[('Crane enamel',.61,.43)],cells)
    box,tube=m.box,m.tube
    n=(4,6,8)[tier]
    major=(6,8,10)[tier]
    thin=(3,4,5)[tier]
    def pin(x,y,z,half,radius,mat):
        tube((x,y-half,z),(x,y+half,z),radius,mat,major+2,True)
    def cheek(profile,y,half,mat):
        idx=len(m.v)
        for s in (-1,1):
            m.v.extend((x,y+s*half,z) for x,z in profile)
        size=len(profile)
        for k in range(size):
            a=idx+k;b=idx+(k+1)%size
            m.face([a,a+size,b+size,b],mat)
        x0,z0=map(min,zip(*profile));x1,z1=map(max,zip(*profile))
        uv=[((x-x0)/(x1-x0),(z-z0)/(z1-z0)) for x,z in profile]
        m.face(range(idx,idx+size),mat,uv)
        m.face(reversed(range(idx+size,idx+size*2)),mat,uv[::-1])
    # Wide spread foundation with diagonal knees into the mast.
    corners=[(-1,-1),(1,-1),(1,1),(-1,1)]
    half=1.32
    for s,t in corners:
        x,y=s*3,t*3
        box((x,y,.55),(1.8,1.8,1.1),8,(5,))
        box((x,y,1.17),(1.39,1.39,.14),4,(5,))
        box((x,y,1.34),(1.18,1.18,.20),3,(5,))
        tube((x,y,1.43),(s*half,t*half,1.43),.21,1,4,True,False,True)
        tube((x,y,1.4),(s*half,t*half,6.65),.28,0,major,True)
        if tier:
            for a,b in corners:
                ax=x+.46*a;ay=y+.46*b
                tube((ax,ay,1.42),(ax,ay,1.58),.092,5,6,True)
        box((s*half,t*half,21.855),(.452,.452,41.27),0)
    # Single Warren web on each face. The opposite face supplies the
    # mirrored leg in elevation. All diagonal endpoints sit inside collars.
    for k in range(16):
        z=1.47+(42.44-1.47)*k/15
        for i,(s,t) in enumerate(corners):
            u,v=corners[(i+1)%4]
            x,y=s*half,t*half
            p=(x,y,z);q=(u*half,v*half,z)
            box(p,(.61,.61,.47 if k%5 else .66),2)
            tube(p,q,.147 if k else .19,1,n)
            if k<15:
                a,b=(p,q) if k%2 else (q,p)
                tube(a,(*b[:2],z+(42.44-1.47)/15),.149,13,n)
            if tier==2 and k%3==0:
                pin(x,y+t*.31,z,.066,.095,5)
    for xx in (.13,.79):
        tube((xx,0,1.41),(xx,0,42.47),.044,5,n)
    for k in range(108):
        z=1.54+.38*k
        tube((.13,0,z),(.79,0,z),.035,5,thin)
    for z in (1.45,15.12,28.77,42.41):
        box((-.55,0,z),(1.30,2.61,.10),5)
        for t in (-1,1):
            box((.605,t*.41,z),(.99,.13,.105),5)
            box((.797,t*.211,z),(.085,.44,.087),5)
        if tier:
            for t in (-1,1):
                tube((-.96,t*1.305,z),(.93,t*1.305,z),.119,1,n)
    # Bolted crown bearing, turntable and counterdeck.
    box((0,0,42.59),(3.30,3.30,.52),3)
    tube((0,0,42.83),(0,0,43.30),1.52,4,major*2)
    tube((0,0,43.12),(0,0,43.27),1.6,1,major*2,True)
    box((4.42,0,43.52),(12.52,3.05,.56),12)
    box((5.21,0,43.185),(10.67,2.94,.13),4,(4,))
    for k in range(3):
        x=8.28+k*.966
        box((x,0,42.075),(.888,2.92,2.106),9,(4,))
        box((x,0,41.067),(.91,2.96,.105),5,(4,))
        if k<2:box((x+.483,0,42.09),(.094,2.85,2.08),4,(4,5))
        if tier:
            for t in (-1,1):
                box((x,t*1.467,43.034),(.3,.09,.465),5)
    # Offset operator station. Wide windows, two mullions and projecting visor.
    box((4.92,-.96,43.699),(4.24,3.2,.193),1)
    box((4.92,-1.20,44.06),(3.88,2.45,.54),6,(5,))
    box((5.91,-1.20,45.15),(1.9,2.45,1.66),6,(4,5),{1:14})
    box((3.974,-1.20,45.15),(2.0,2.406,1.65),7,(4,5))
    for s in (-1,1):
        for x in (3.,4.94):
            box((x,-1.20+s*1.2,45.15),(.106,.106,1.75),6,(4,5))
        if tier:
            box((5.18,-1.20+s*1.23,45.11),(.066,.066,1.67),5,(4,5))
            box((6.47,-1.20+s*1.23,44.92),(.77,.04,1.025),14)
    box((4.92,-1.20,46.037),(4.13,2.62,.19),6)
    box((7.65,.05,44.33),(1.02,1.82,1.08),6,(5,),{0:14,2:14})
    # Guardrail returns across both ends of the deck.
    for t in (-1,1):
        y=t*1.485
        for x0,x1 in ([(-1.52,2.96),(6.89,10.58)] if t==-1 else [(-1.52,4.53),(4.53,10.58)]):
            for x in ((x0,(x0+x1)/2,x1) if x0!=4.53 else ((x0+x1)/2,x1)):
                tube((x,y,43.74),(x,y,44.995),.069,1,thin)
            for z in (44.34,44.978):
                tube((x0,y,z),(x1,y,z),.059,1,thin)
        for z in (44.34,44.978):
            x=-1.52 if t<0 else 10.58
            if x>0:tube((x,-1.485,z),(x,1.485,z),.05,12,thin)
    # Triangular masthead and the backstays to the counterdeck.
    for t in (-1,1):
        apex=(3.44,.37*t,50.84)
        tube((.02,t*1.27,43.73),apex,.212,0,major)
        # The aft leg runs past the inboard cab wall. The winch housing
        # occupies the remaining space between the deck legs and ballast.
        tube((6.81,1.31 if t>0 else .648,43.73),apex,.188,0,major)
        tube(apex,(10.45,1.25*t,43.72),.073,15,n)
        box((.08,t*1.27,43.98),(.62,.47,.42),10)
        if tier:
            pin(.088,t*1.27,43.99,.287,.11,5)
    for frac in (.46,.79):
        x=.02+3.42*frac
        y=1.27-.90*frac
        z=43.73+(50.84-43.73)*frac
        tube((x,-y,z),(x,y,z),.094,1,n)
    pin(3.44,0,50.84,.59,.326,1)
    pin(3.44,0,50.84,.69,.165,4)
    # The three longitudinal chords run uninterrupted across the centre
    # eleven bays, then taper to the heel clevis and the nose sheave.
    foot=Vector((-1.62,0,44.19))
    tip=Vector((-39.4,0,57.61))
    axis=(tip-foot).normalized()
    up=Vector((axis.z,0,-axis.x))
    def joint(i,side):
        p=foot.lerp(tip,i/15)
        width=min(1,.47+.265*i,.245+.3775*(15-i))
        return p+(Vector((0,side*.91*width,0)) if side else up*(1.52*width))
    for s in (-1,0,1):
        for i,j in [(0,2),(2,13),(13,15)]:
            tube(joint(i,s),joint(j,s),.191 if s else .174,0,major)
    for i in range(15):
        peak=joint(i+.5,0)
        for t in (-1,1):
            for j in (i,i+1):
                tube(joint(j,t),peak,.148,13,n)
        side=-1 if i%2 else 1
        tube(joint(i,side),joint(i+1,-side),.089,1,n)
        if tier:
            tube(joint(i,-1),joint(i,1),.073,1,n)
    for t in (-1,1):
        cheek([(-2.92,44.51),(-1.97,43.75),(-1.07,43.75),(-1.44,44.98),(-2.69,45.42)],t*.47,.16,13)
        cheek([(-2.17,43.73),(-.91,43.73),(-1.33,44.49),(-1.79,44.62)],t*.812,.17,1)
        tube((3.44,t*.27,50.69),joint(11,0)+Vector((0,t*.06,0)),.052,15,n)
    tube((3.44,0,51.126),(-39.4,0,58.146),.064,15,n)
    pin(-1.62,0,44.19,1.06,.34,4)
    pin(-1.62,0,44.19,1.14,.185,5)
    pin(-39.4,0,57.60918,.34,.58,4)
    pin(-39.4,0,57.60918,.405,.49,12)
    pin(-39.4,0,57.60918,.492,.198,5)
    pin(-39.4,0,57.60918,.541,.107,4)
    # Small bolted nose plates enclose the wire-rope axle.
    for t in (-1,1):
        cheek([(-39.66,57.235),(-39.35,57.104),(-38.19,57.3),(-38.24,57.99),(-39.45,58.25918),(-39.72,57.99)],t*.37,.057,12)
    hx=-39.94527
    tube((hx,0,57.66),(hx,0,35.47),.077,15,n)
    cheek([(hx-.55,34.34),(hx+.55,34.34),(hx+.55,35.34),(hx+.31,35.65),(hx-.31,35.65),(hx-.55,35.34)],0,.36,3)
    box((hx,0,34.26),(.82,.658,.245),4)
    pin(hx,0,34.78,.416,.144,5)
    path=[(0,34.23,.124),(0,33.84,.115),(-.236,33.656,.122),(-.336,33.39,.119),(-.231,33.10,.118),(.036,32.978,.123),(.316,33.087,.102),(.414,33.35,.068),(.379,33.53,.023)]
    start=len(m.v)
    for k,(x,z,r) in enumerate(path):
        dx,dz,_=[b-a for a,b in zip(path[max(0,k-1)],path[min(k+1,len(path)-1)])]
        d=(dx*dx+dz*dz)**.5
        for j in range(n):
            a=tau*j/n
            m.v.append((hx+x+r*cos(a)*dz/d,r*sin(a),z-r*cos(a)*dx/d))
        if k:
            for j in range(n):
                a=start+(k-1)*n+j;b=start+(k-1)*n+(j+1)%n
                m.face([a,b,b+n,a+n],4,smooth=True)
    m.save(name,'Construction / Luffing tower crane',tier)

build('053',crane)
