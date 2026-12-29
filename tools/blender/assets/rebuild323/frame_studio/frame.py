"""Two elevated levels of primer-coated steel and composite decking.
Grid indices follow the original kit, with the two stairwells at the back.
"""
from workshop import *

H=3.6
def node(i,j):return i*4.-2.,2.-j*4.
def run(x,y,z,dx,dy,l,w,h,k):
    box((x-dy*w/2,y-dx*w/2,z-h/2),(x+dx*l+dy*w/2,y+dy*l+dx*w/2,z+h/2),k,'fbut' if dx else 'lrut')
def rolled(x,y,z,dx,dy,length,stock=False):
    # The flanges actually bear on the rim of each column head.
    depth=.24 if stock else .26
    width=.30 if stock else .248
    for s in (-1,1):
        run(x,y,z+s*(depth-.033)*.5,dx,dy,length,width,.033,'oxide' if not stock else ('paint' if x%1>.5 else 'pan'))
    box((x-dy*.016,y-dx*.016,z-depth/2+.032),
        (x+length*dx+dy*.016,y+length*dy+dx*.016,z+depth/2-.032),'web','fb' if dx else 'lr')
    if tier and not stock:
        # Short end stiffeners bridge the web onto the bearing flange.
        for d in (.08,length-.08):
            X=x+d*dx; Y=y+d*dy
            a=.015 if dx else .102
            b=.102 if dx else .015
            box((X-a,Y-b,z-.099),(X+a,Y+b,z+.099),'oxide','fblr')
    if stock:
        for Y in (y,y+length):
            for s in (-1,1):plate((x,Y,z+s*(depth-.033)/2),(0,(-1 if Y==y else 1),0),(width/2,0,0),(0,0,.0165),'edge')
            plate((x,Y,z),(0,(-1 if Y==y else 1),0),(.016,0,0),(0,0,.087),'edge')

def pillar(i,j):
    x,y=node(i,j)
    levels=1 if (i,j) in ((0,3),(5,3)) else 2
    # Cast plate and opposing anchor studs sit on the shallow concrete foot.
    box((x-.3,y-.3,0),(x+.3,y+.3,.07),'sill','fblrt',{'t':'foot'})
    for side in (-1,1):
        Y=y+side*.12
        box((x-.134,Y-.02,.069),(x+.134,Y+.02,H*levels-.38),'upright','fblr')
    box((x-.021,y-.101,.069),(x+.021,y+.101,H*levels-.38),'web','lr')
    for s in range(1,levels+1):
        h=H*s
        skin='washer' if s==levels else 'head'
        box((x-.168,y-.164,h-.382),(x+.168,y+.164,h-.095),'dark','fblrut',dict.fromkeys('fblr',skin))
        if tier:
            box((x-.196,y-.196,h-.41),(x+.196,y+.196,h-.377),'oxide')
        if tier==2:
            # Real fasteners on exposed column splices.
            for sign in (-1,1):
                if (sign==-1 and j!=3) or (sign==1 and j!=0):continue
                for d in (-.09,.09):
                    for q in (-.16,-.316):
                        rod((x+d,y+.16*sign,h+q),(x+d,y+.193*sign,h+q),.026,'dark',6,2,'sill')
        if s==levels:box((x-.182,y-.183,h-.097),(x+.182,y+.183,h-.004),'oxide','fblrt')
    box((x-.255,y-.255,.069),(x+.255,y+.255,.11),'web','fblrt',{'t':'foot'})
    for d in (-.198,.198):
        for e in (-.198,.198):
            if d!=e and tier<2:continue
            rod((x+d,y+e,.108),(x+d,y+e,.186),.036,'dark',5,2,'sill')

def decking(i,j,r,z):
    # Folded zinc sheet on a continuous shallow tray. The cut section
    # remains visible on both ends, including the rims of the openings.
    x,y=node(i,j)
    a,b=y-4*r+.02,y-.02
    n=12
    pan,fold=('pan','fold') if z>4 else ('shaded','lowfold')
    width=3.96/n
    box((x+.02,a,z-.104),(x+3.98,b,z-.041),fold,'fblrut',{'u':'under'})
    for m in range(n):
        X=x+.02+width*(m+.5)
        t=width*.368
        l=t-.040
        # Four points of the open underside corrugation.
        shape=[(X-t,z-.0412),(X-l,z),(X+l,z),(X+t,z-.0412)]
        A=[(p,a,q) for p,q in shape]
        B=[(p,b,q) for p,q in shape]
        for k in range(3):
            face([A[k],A[k+1],B[k+1],B[k]],pan if k==1 else fold,[(0,0),(0,1),(1,1),(1,0)])
        face(A[::-1],'dark')
        face(B,'dark')

def guard(a,b,z):
    start,end=V((*a,z)),V((*b,z))
    d=(end-start).normalized()
    N=round((end-start).length/2)
    for i in range(N+1):
        p=start+(end-start)*i/N
        if tier==2:
            box((p.x-.085,p.y-.085,z-.021),(p.x+.085,p.y+.085,z+.05),'web')
        beam(p-V((0,0,.104)),p+V((0,0,1.068)),.074,.074,'paint')
    for h,w in ((.55,.047),(1.065,.07),(.075,.044)):
        rise=V((0,0,h))
        beam(start+rise-d*.035,end+rise+d*.035,w,.15 if h==.075 else w,'paint' if h>.15 else 'oxide',3)
def inclined(a,b,w,h,k):
    # Extrude a vertical web symmetrically across the stair.
    p,q=V(a),V(b)
    u=V((0,w*.5,0)); v=(q-p).cross(u).normalized()*h*.5
    X=[p-u-v,p+u-v,p+u+v,p-u+v]
    Y=[q-u-v,q+u-v,q+u+v,q-u+v]
    for i in range(4):face((X[i-1],X[i],Y[i],Y[i-1]),k,[(0,0),(0,1),(1,1),(1,0)])
    face(X[::-1],k);face(Y,k)
def stair(upper):
    x=17.8 if upper else -1.8
    z=H*upper
    sign=-1 if upper else 1
    for n in range(12):
        X=x+(n+upper)*sign*.3
        Z=z+.3*(n+1)
        box((X,.26,Z-.08),(X+.30,1.64,Z),'fold',mapface={'t':'tread','l':'noser','r':'noser'})
    for y in (.21,1.69):
        a=(x,y,z+.02 if not upper else z-.1)
        b=(x+3.6*sign,y,z+(3.50 if not upper else 3.62))
        inclined(a,b,.106,.3,'oxide')
        if tier:
            for edge in (-1,1):
                d=(V(b)-V(a)).cross(V((0,1,0))).normalized()*.135*edge
                inclined(V(a)+d,V(b)+d,.156,.029,'edge')
        l,r=sorted([x+3.6*sign,x+3.85*sign])
        box((l,y-.09,z+3.48),(r,y+.09,z+3.6),'oxide')
    if tier:
        for n in range(12):
            X=x+.3*sign*n
            Z=z+.3*(n+1)
            box((X-.025,.253,Z-.045),(X+.025,1.647,Z+.001),'noser')
    for i in range(4):
        px=x+1.2*i*sign
        beam((px,.12,z+1.2*i-.048),(px,.12,z+1.2*i+1),.076,.076,'paint')
    inclined((x,.12,z+1),(x+sign*3.6,.12,z+4.6),.067,.067,'paint')
    l,r=sorted([x+3.6*sign,x+3.835*sign])
    box((l,.26,z+3.52),(r,1.64,z+3.6),'fold',mapface={'t':'tread'})
    if upper:box((14.2,.2,z-.12),(17.8,1.7,z-.085),'fold')
def brace(i,j,li):
    x,y=node(i,j)
    if j:y-=4
    u,v=(x+.15,x+3.85) if (i+li)%2==0 else (x+3.85,x+.15)
    lo,hi=li*H+.1,(li+1)*H-.38
    inclined((u,y,lo),(v,y,hi),.10,.10,'paint')
    for X,Z in ((u,lo+.1),(v,hi-.1)):
        box((X-.17,y-.075,Z-.17),(X+.17,y+.075,Z+.17),'paint')
for i in range(6):
    for j in range(4):pillar(i,j)
print('column count',count())
for level in range(2):
    h=(level+1)*H
    empty={(0,2),(4,2)} if level else set()
    open_cells=empty|({(2,1),(1,0),(4,0)} if level else {(0,0)})
    edges=set()
    for i in range(5):
        start=None
        for j in range(4):
            if j<3 and (i,j) not in open_cells:
                if start is None:start=j
            elif start is not None:
                decking(i,start,j-start,h)
                start=None
            if (i,j) in empty or j==3:continue
            edges.update(((i,j,1),(i,j+1,1),(i,j+1,0),(i+1,j+1,0)))
            if (i+j+level)%4==1 and j in (0,2):brace(i,j,level)
    print('deck count',count())
    for i,j,dx in sorted(edges):
        x,y=node(i,j);dy=1-dx
        rolled(x+.163*dx,y+.163*dy,h-.233,dx,dy,3.674)
    print('beams count',count())
    guard((-2 if level else 2,2.05),(18,2.05),h)
    guard((2 if level else -2,-10.05),(14 if level else 18,-10.05),h)
    guard((-2.05,2 if level else -2),(-2.05,-6 if level else -10),h)
    guard((18.05,2),(18.05,-6 if level else -10),h)
    stair(level)
for i in range(6):rolled(1.2+i*.5,-9,H+.12,0,1,2,True)
print('TOTAL',tier,count())
assert count()<=(7212,11034,14712)[tier],count()
finish('Erection steel and galvanized decking',Path(work)/'frame.jpg')
