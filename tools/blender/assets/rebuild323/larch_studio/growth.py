"""Surveyed branch schedule. Z, bearing, reach, terminal height change, sag and sway."""
BOUGHS=[
 (3.24,183,1.57,-.613,.049,.114), (3.45,-52,1.028,-.474,.087,-.152),
 (3.69,103,1.18,-.272,.089,.143),(3.84,12,1.69,-.263,.185,-.11),
 (4.01,-145,1.245,-.06,.121,.218),(4.075,59,1.49,-.133,.151,.178),
 (4.195,-23,1.3,-.054,.16,-.085),(4.28,153,1.016,.03,.117,-.111),
 (4.445,-108,1.43,.07,.208,.081),(4.52,4,1.8,-.144,.182,-.133),
 (4.565,188,1.538,.147,.123,-.106),(4.68,94,1.401,.088,.091,.084),
 (4.865,-62,.941,.141,.114,-.134),(4.987,165,1.22,.092,.121,.124),
 (5.137,42,1.139,.196,.117,.164),(5.251,-136,1.09,.211,.133,.113),
 (5.386,-14,.975,.102,.144,-.124),(5.437,108,1.021,.208,.143,.039),
 (5.55,188,.95,.223,.05,-.114),(5.691,-73,.931,.194,.122,.1),
 (5.92,26,.853,.201,.075,.043),(6.052,156,.706,.262,.079,-.032),
 (6.136,-105,.617,.247,.082,.07),(6.231,92,.608,.253,.051,-.06),
 (6.314,-9,.565,.266,.064,-.054),(6.445,-169,.475,.22,.072,-.061),
 (6.582,69,.38,.15,.021,-.04),(6.646,-58,.299,.181,.033,.061),
 (6.72,174,.24,.169,.02,.01)]
# The root flare is continuous with the stem. These are absolute, axial locations.
STEM=[
 (0,0,0,.237),(.007,-.004,.067,.168),(.014,.006,.217,.136),(.017,.012,.46,.11),
 (.004,.015,1.13,.096),(-.023,-.008,1.77,.087),(-.044,-.021,2.38,.083),
 (-.058,-.018,3.12,.076),(-.057,-.01,3.64,.07),(-.037,.017,4.175,.065),
 (.009,.025,4.5,.059),(.1,.033,4.944,.052),(.198,.014,5.255,.044),
 (.346,-.014,5.553,.04),(.414,-.029,5.833,.033),(.482,.016,6.144,.028),
 (.538,.036,6.484,.019),(.609,.027,6.77,.012),(.616,.012,7.00,.005)]
def station(z):
    for p,q in zip(STEM,STEM[1:]):
        if p[2]<=z<=q[2]:
            t=(z-p[2])/(q[2]-p[2])
            return V(p[:3]).lerp(V(q[:3]),t),p[3]*(1-t)+q[3]*t

def wood(points,radii,sides,flared=False,cap=False):
    # Transport one radial axis between rings to avoid twists at elbows.
    distance=0.
    for j,center in enumerate(points):
        direction=(points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
        if j==0:
            left=direction.cross(Z if abs(direction.z)<.86 else Y).normalized()
        else:
            left=(left-direction*left.dot(direction)).normalized()
        forward=direction.cross(left)
        ring=[]
        for i in range(sides):
            a=i*tau/sides
            r=radii[j]
            if flared:
                r*=1+(.324*exp(-center.z*8)+.044)*cos(a*5+.22)+.045*sin(a*3+center.z*2)
            ring.append(center+r*(cos(a)*left+sin(a)*forward))
        if j:
            new_distance=distance+(points[j-1]-center).length
            for i in range(sides):
                k=(i+1)%sides
                a,b=i/sides,(i+1)/sides
                c,d=distance/1.37,new_distance/1.37
                face([last[i],last[k],ring[k],ring[i]],BARK,uv=[(a,c),(b,c),(b,d),(a,d)],soft=True)
            distance=new_distance
        last=ring
    if cap:face(last,BARK)

def spray(p,q,orientation,width,panel,fold=False,sag=0):
    # Every twig's texture stem begins directly on the parent wood, never in space.
    tangent=(q-p).normalized()
    right=tangent.cross(Z if abs(tangent.z)<.944 else Y).normalized()
    side=right*cos(orientation)+tangent.cross(right)*sin(orientation)
    x=panel%NX;y=panel//NX
    prev=None
    steps=(2 if fold else 1)
    for j in range(steps+1):
        t=j/steps
        center=p.lerp(q,t)-Z*(sag*sin(t*pi))
        axis=(side+tangent.cross(side)*sin(t*pi)*.366).normalized()
        row=[center+axis*width*(k-.5) for k in range(2)]
        a=(x+.006+.988*t)/NX
        if j:
            uv=[(b,(y+.012)/NY),(a,(y+.012)/NY),(a,(y+.988)/NY),(b,(y+.988)/NY)]
            face([prev[0],row[0],row[1],prev[1]],LEAF,uv=uv)
        prev=row;b=a

def limb(j,definition):
    z,angle,length,rise,dip,bend=definition
    a=radians(angle)
    d=V((cos(a),sin(a),0))
    sideways=Z.cross(d)
    base,r=station(z)
    radius=min(.038,r*.573)*min(1,length+.16)
    def curve(t):
        # Collar rises out of the stem, dips at two thirds length, then turns up.
        return (base+length*t*d+sideways*(bend*sin(pi*t)+.022*sin(t*7))+
                Z*(rise*t-dip*(sin(pi*t)**2)+.055*sin(2*pi*t)*min(1,length)))
    count=(4,5,6)[tier] if length>.7 else (3,4,5)[tier]
    ts=[i/count for i in range(count+1)]
    knots=[curve(t) for t in ts]
    wood(knots,[radius*(1-.917*t)**.939 for t in ts],(3 if z>3.5 else 4,4,5)[tier])
    def attached(t):
        i=min(int(t*count),count-1)
        return knots[i].lerp(knots[i+1],t*count-i)
    R=Random(j*17+199)
    rnd=R.uniform
    n=round(2+2.45*length)
    for i in range(n):
        t=.23+(.65*i+rnd(-.057,.057))/max(n-1,1)
        s=(-1 if (j+i)%2 else 1)
        p=attached(t)
        # Secondary laterals have a real, tapering wood core and a pendant tip.
        reach=min(.652,length*.536+.089)*rnd(.77,1.053)*(1-.235*t)
        droop=rnd(-.67,.17)+.58*max(0,z-4.7)/2.3
        if i%3==2:droop+=.38
        delta=(d*rnd(.26,.79)+sideways*s*rnd(.45,.89)+Z*droop).normalized()*reach
        tip=p+delta
        lower=Z*max(0,4.9-z)*.015
        fork=p.lerp(tip,.525)-lower+Z*.018
        thick=radius*(.49-.255*t)
        if tier==0:
            wood([p,tip],[thick,.0023],3)
        else:
            wood([p,fork,tip],[thick,thick*.592,.002],3)
        panel=(j*3+i)%4+(4 if z>=5.33 or i==n-1 else 0)
        yaw=rnd(.45,1.27)*s
        q=p+delta*1.24+Z*rnd(-.075,.062)
        width=reach*rnd(.776,1.022)
        spray(p,q,yaw,width,panel,True,.012)
        spray(p.lerp(tip,.32) if tier==0 else p.lerp(fork,.61),tip+delta*.355+Z*.04,yaw+1.534,width*.883,(panel+2)%8,tier>=1,.031)
        if i%2==0 or j==0:
            # Larch side shoots hang in uneven curtains beneath the larger laterals.
            baselet=attached(min(.95,t+.036))
            pitch=-.72 if z<5.31 else -.412
            endlet=baselet+reach*(d*.465+sideways*s*.177+Z*(pitch+.178*cos(i*4.53+j*2.19)))
            spray(baselet,endlet,-s*1.085,width*.62,(panel+3)%8,tier==2,.051)
        if tier==2:
            extra=Z*(-.31 if z<5.5 else .247)
            twig=fork+reach*(sideways*s*.39+d*.29+extra)
            spray(fork,twig,yaw-.59,width*.611,(panel+1)%8,True,.022)
    # Each visible main shaft ends in a fresh tuft continuing the line of growth.
    a=attached(.681);b=attached(1)+d*min(.166,length*.28)+Z*.046
    spray(a,b,1.247,.446*length**.55,4+j%4,True,.031)
    spray(a,b,.063,.381*length**.55,j%4,True,.022)

def grow():
    wood([V(p[:3]) for p in STEM],[p[-1] for p in STEM],(10,12,14)[tier],True,True)
    for i,z in enumerate([.77,1.605,1.88,2.196,2.67,2.803,3.047]):
        a=2.4*i-.32
        p,r=station(z)
        d=V((cos(a),sin(a),.26))
        wood([p+d*(.72*r),p+d*(1.27*r)],[.035,.021],5,cap=True)
    for j,data in enumerate(BOUGHS):
        limb(j,data)
    for i in range(3):
        p,_=station(6.742+i*.035)
        spray(p,V((.615,.02,7.10307)),i*pi/3,.22-i*.03,5+i,True,.005)
    lo=V(tuple(map(min,zip(*verts))));hi=V(tuple(map(max,zip(*verts))))
    for p in verts:
        for i in range(3):
            p[i]*=spec['hi'][i]/hi[i] if p[i]>=0 else spec['lo'][i]/lo[i]
