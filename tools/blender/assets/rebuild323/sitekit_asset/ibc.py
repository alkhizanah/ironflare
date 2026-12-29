"""Blow moulded tote. The DN50 assembly sits in an open moulded pocket."""
group='Fork pallet'
block((0,0,.019),(1.2,1,.038),'rim','d',special={'t':'floor'})
block((0,0,.145),(1.2,1,.030),'rim',special={'d':'floor'})
for s in (-1,1):
    for i in (-1,0,1):
        block((i*.523,s*.423,.084),(.149 if i else .134,.15,.092),'feet','td')
group='Reservoir'
def squircle(w,d,r,z):
    pts=[]
    for j in range(4):
        for k in range(steps+1):
            t=(j-1+k/steps)*pi*.5
            pts.append(V(((w-r)*(1 if j in (0,1) else -1)+r*cos(t),(d-r)*(1 if j in (1,2) else -1)+r*sin(t),z)))
    return pts
steps=[1,2,3][level]
ring=squircle(.555,.455,.096,.16)
top=squircle(.555,.455,.096,1.003)
shoulder=squircle(.492,.392,.087,1.071)
def wall(p):
    return (.5+p.x/1.11,(p.z-.16)/.911)
def run(i,j):
    return [(cos((k//(steps+1)-1+k%(steps+1)/steps)*pi*.5),sin((k//(steps+1)-1+k%(steps+1)/steps)*pi*.5),0) for k in (i,j)]
for j in range(len(ring)):
    i=(j-1)%len(ring)
    a,b=map(V,run(i,j))
    if j:
        points=[ring[i],ring[j],top[j],top[i]]
        side=1 if j//(steps+1)%2==1 else 0
        face(points,'tank'+str(side),[(.5+(p.y/.91 if side else p.x/1.11),(p.z-.16)/.911) for p in points],ns=[a,b,b,a])
    face([top[i],top[j],shoulder[j],shoulder[i]],'shoulder',ns=[a,b,Z,Z])
face(shoulder,'lid',[(.5+p.x/.984,.5+p.y/.784) for p in shoulder])
# Split the front around a drafted, tapered outlet cavity.
def panel(l,r,z,t):
    pts=[V((x,-.455,h)) for x,h in [(l,z),(r,z),(r,t),(l,t)]]
    face(pts,'tank0',list(map(wall,pts)))
panel(-.459,.178,.16,1.003);panel(.407,.459,.16,1.003)
panel(.178,.407,.16,.19);panel(.178,.407,.408,1.003)
def pocket(l,r,z,t,y):
    return [(l,y,z),(r,y,z),(r,y,t),(l,y,t)]
outer=pocket(.178,.407,.19,.408,-.455)
inner=pocket(.216,.372,.204,.387,-.359)
for i in range(4):face([outer[i-1],outer[i],inner[i],inner[i-1]],'well')
face(inner,'inside')
group='Pallet cage'
heights=[.174,.458,.747,1.038]
# Roll the rails about a radiused corner. Low omits just the skin against the tank.
steps=[1,1,2][level]
for k,h in enumerate(heights):
    pts=squircle(.584,.484,.067,h)
    for j,p in enumerate(pts):
        i=(j-1)%len(pts)
        a,b=map(V,run(i,j))
        m=[2,3,3][level]
        for q in range(m):
            t,u=(q*pi/2-pi/2,(q+1)*pi/2-pi/2) if not level else ((q-1)*tau/3,q*tau/3)
            ns=[d*cos(v)+Z*sin(v) for d,v in ((a,t),(b,t),(b,u),(a,u))]
            face([v+.0154*f for v,f in zip((pts[i],p,p,pts[i]),ns)],'rail',ns=ns)
for side in range(4):
    for i,x in enumerate(([-.566,-.407,-.17,.17,.407] if side%2==0 else [-.466,-.293,-.096,.096,.293])):
        y=-(.471 if side%2==0 else .571)
        if not i:
            y=-(.455 if side%2==0 else .555)
            x+=.011
        x,y=[(x,y),(-y,x),(-x,-y),(y,-x)][side]
        rod((x,y,.16),(x,y,1.038),.0165,[3,4,5][level],'tube',phase=pi/2*side)
group='Inspection card'
block((-.08,-.462,.60),(.4,.012,.167),'tag','b')
block((-.08,-.487,.62),(.29,.011,.030),"strap","b")
group='Fill port'
rings=[(1.07,.129,None),(1.16,.125,'thread')]
if level:rings=[(1.07,.128,None),(1.089,.132,'capdark'),(1.09,.126,'capdark'),(1.153,.125,'thread'),(1.16,.12,'capdark')]
lathe((.18,-.10,0),Z,rings,[8,10,14][level],'captop')
group='Outlet'
k=[8,8,12][level]
rings=[(.355,.052,None),(.425,.052,'capdark'),(.43,.064,'red'),(.461,.064,'red')]
if not level:rings.pop(1)
if level:rings.extend([(.466,.060,'red')])
lathe((.292,0,.269),-Y,rings,k,'face')
block((.292,-.416,.341),(.044,.038,.051),'capdark','td')
block((.30,-.416,.368),(.146,.039,.024),"lever","bd" if not level else "")
