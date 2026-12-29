"""Two lifting skids, two hand-tied column cages and 7+6+5 stacked deformed bars."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from forge import *
from random import Random

def wrap(a,b,ring,mat,ends,tex='cut',smooth=False,shift=0):
    u,v=(Y,Z) if abs(a.x-b.x)>.1 else ((X,Z) if abs(a.y-b.y)>.1 else (X,Y))
    n=len(ring)
    rows=[[q+u*x+v*y for x,y in ring] for q in (a,b)]
    for j in range(n):
        l=(j+1)%n
        lo,hi=j/n,(j+1)/n
        uv=[(shift,lo),(.92+shift,lo),(.92+shift,hi),(shift,hi)]
        face([rows[0][j],rows[1][j],rows[1][l],rows[0][l]],mat,uv,smooth)
    for i in ends:
        r=max(abs(x) for x,y in ring);s=max(abs(y) for x,y in ring)
        face(rows[i],tex,[(.5+.49*x/r,.5+.49*y/s) for x,y in ring])
def rod(a,b,n,r,tex,s=0,phase=0):
    section=[(r*cos(tau*i/n+phase),r*sin(tau*i/n+phase)) for i in range(n)]
    wrap(a,b,section,tex,[1] if tex!='bundle' else [0,1],smooth=True,shift=s)
def stirrup(x,y,z,j,t):
    # Continuous bent stock, lap at one corner with a short 135 degree hook.
    rot=j%4
    def point(a,b,c=0):
        for _ in range(rot):a,b=-b,a
        return V((x+a,y+b,z+c))
    q=.305;d=q-.041
    profile=[(-q,-d),(-d,-q),(d,-q),(q,-d),(q,d),(d,q),(-d,q),(-q,d)]
    if not t:profile=profile[:4]+[(q,q),(-q,q)]
    pts=[point(*p) for p in profile]
    rings=[]
    for i,c in enumerate(pts):
        a=(c-pts[i-1]).normalized()
        b=(pts[(i+1)%len(pts)]-c).normalized()
        nor=(a+b).normalized().cross(Z)
        u=nor*.0128/max(.68,abs(nor.dot(a.cross(Z))))
        rings.append([c+u,c-u*.59+Z*.0125,c-u*.59-Z*.0125])
    rings.append(rings[0])
    rings.append([v+(point(-.207,-.192,.013)-pts[0]) for v in rings[0]])
    for k,(l,r) in enumerate(zip(rings,rings[1:])):
        for i in (range(3) if t else [0,2]):
            h=(i+1)%3
            span=min(1,(l[i]-r[i]).length/.52)
            face([l[i],r[i],r[h],l[h]],'tie',[(0,i/3),(span,i/3),(span,(i+1)/3),(0,(i+1)/3)],k!=len(rings)-2)
    # Dark wire at the bent corners, with clipped tails.
    for s in ((-1,1) if t else (1,)):
        p=point(s*.303,-.303)
        w=(point(s*.01,.01)-point(0,0))*.64
        u=(point(s*.01,-.01)-point(0,0))
        tip=p+u*3.5-Z*.052
        face([p-w+Z*.011,p+w+Z*.011,tip+w*.5,tip-w*.5],'wire')
        if t==2:
            loop=[p-u*1.7+Z*.014,p-u*.2+Z*.024,p+u*1.5+Z*.01,p+u*1.6-Z*.011,p-u*.2-Z*.023,p-u*1.7-Z*.012]
            for a,b in zip(loop,loop[1:]):
                face([a-w*.54,b-w*.54,b+w*.54,a+w*.54],'wire')
def build(t):
    rng=Random(8143)
    for x in (-.75,.75):
        section=[(-.1,-.06),(.1,-.06),(.1,.06),(-.1,.06)] if not t else [(-.09,-.06),(.09,-.06),(.1,-.049),(.1,.049),(.089,.06),(-.089,.06),(-.1,.049),(-.1,-.049)]
        wrap(V((x,-1,.06)),V((x,1,.06)),section,'wood',[0,1],'sawn',shift=.08*(x<0))
    for x,y,h,n in ((-.5,.5,2,6),(.5,.46,1.72,5)):
        for a,b in ((-1,-1),(1,-1),(1,1),(-1,1),(-1,0),(1,0),(0,1),(0,-1)):
            corner=a*b!=0
            u=x+a*.28;v=y+b*.28
            m=((4,5,6) if corner else (3,4,6))[t]
            rod(V((u,v,.12 if abs(u)>.65 else 0)),V((u,v,h if corner else h-.04)),m,.022 if corner else .0185,'rib' if corner else 'rod',rng.random()*.08,.45)
        for j in range(n):stirrup(x,y,.28+.30*j,j,t)
    for r in range(3):
        for j in range(7-r):
            dy=-.12-j*.10-r*.05
            dx= -.0592 if r==0 and j==3 else .04479 if r==2 and j==1 else rng.uniform(-.049,.041)
            z=.165+.084*r
            rod(V((-.93+dx,dy,z)),V((.93+dx,dy,z)),(5,5 if 0<j<6-r else 6,7)[t],.0485,'bundle',rng.random()*.08,-pi/2)
    for x in (-.4,.4):
        ring=[(-.746,.113),(-.775,.151),(-.772,.19),(-.659,.382),(-.627,.387),(-.21,.387),(-.18,.38),(-.063,.188),(-.063,.144),(-.091,.113)]
        for a,b in zip(ring,ring[1:]+ring[:1]):
            face([(x+i,y,z) for i,(y,z) in [(-.033,a),(.033,a),(.033,b),(-.033,b)]],'strap')
main(build)
