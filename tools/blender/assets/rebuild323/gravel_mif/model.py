"""Low relief crushed aggregate. Keep the large opening between the four spills."""
import sys
from pathlib import Path
from random import Random
from math import cos, sin, tau

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'genset_mif'))
import worksite as ws
from worksite import V, Z, face

# Center, long and short axes, height in cm, bearing and palette.
rocks=[
    (-1.276,-.44,.43,.267,5.7,-14,1),(-1.074,-.215,.31,.266,5.87,27,2),
    (-1.048,-.031,.25,.138,4.2,21,0),(-.92,-.402,.247,.125,3.65,18,2),
    (-1.208,.206,.217,.105,2.2,12,3),(-1.41,-.21,.139,.107,2.5,-12,0),
    (-1.514,-.45,.146,.082,1.6,15,3),(-.818,-.061,.157,.081,2.1,26,3),
    (-1.296,-.17,.142,.067,1.8,-31,3),(-1.018,-.342,.111,.057,1.12,9,0),
    (-.627,-1.113,.314,.178,4.2,23,3),(-.06,-.805,.211,.083,1.6,17,0),
    (.005,-1.096,.197,.124,2.9,13,3),(.186,-1.334,.276,.197,5.1,-29,2),
    (1.024,-1.093,.132,.057,1.24,32,3),(.72,-.615,.261,.128,4.2,-27,3),
    (1.181,-.823,.177,.119,2.94,6,3),(1.349,-.712,.242,.132,3.3,-22,1),
    (.923,-.226,.207,.117,3,-13,0),(1.306,-.164,.244,.12,3.05,-16,2),
    (1.446,.019,.301,.176,4.87,21,0),(1.471,.168,.261,.135,3.2,-18,2),
    (1.136,.37,.157,.087,1.63,-10,0),(1.27,.56,.284,.167,4.17,15,0),
    (1.104,.936,.259,.151,3.56,-15,3),(.91,1.074,.178,.13,3.8,3,0),
    (.251,1.317,.128,.07,1.41,0,3),(.049,1.16,.218,.124,3.7,-16,3),
    (-.253,1.391,.208,.141,4.4,14,0),(-.382,1.286,.131,.065,1.81,10,2),
    (-.489,1.184,.178,.09,2.43,7,1),(-.514,1.36,.102,.057,1.31,16,3)]
pockets=[(-1.178,-.29,.748),(-1.10,-.141,.434),(-.607,-1.14,.356),(.175,-1.31,.417),
         (1.398,-.05,.534),(1.283,.53,.328),(1.302,-.771,.337),(-.407,1.304,.484),
         (.05,1.16,.234),(1.11,.92,.393)]


def chip(idx,p,tier,shard=False):
    x,y,w,h,ht,bearing,color=p
    rng=Random(1348+idx)
    n=3 if shard else (4 if w<.20 else 5)+tier
    phi=bearing*tau/360
    start=rng.random()*.84
    offset=rng.uniform(-.13,.13)
    rise=rng.uniform(-.32,.32)
    tilt=rng.uniform(-.37,.37)
    def toworld(a,b,z):
        return V((x+w*a*cos(phi)-h*b*sin(phi),y+w*a*sin(phi)+h*b*cos(phi),ht*.01*z))
    base=[];top=[];topuv=[]
    for j in range(n):
        ang=start+(j+rng.uniform(-.16,.16))*tau/n
        ax,ay=.53*cos(ang),.53*sin(ang)
        base.append(toworld(ax,ay,0))
        shrink=rng.uniform(.55,.958)
        a,b=ax*shrink+offset*.55,ay*shrink
        top.append(toworld(a,b,max(.23,.70+rise*a+tilt*b+rng.uniform(-.16,.14))))
        topuv.append((a+.5,b+.5))
    if idx==1 and not tier: top[1].z=.0587
    peak=toworld(offset,-.03,1)
    def emit(pts,uv,side=False):
        tile=color+(idx%2)*4+8*side
        face(pts,'Chips',uv=[((tile%4+.048+.904*u)/4,1-(tile//4+.048+.904*v)/4) for u,v in uv])
    if shard:
        for j in range(n):
            emit([base[j-1],base[j],peak],[(.05,.91),(.98,.86),(.62,.13)])
        return
    for j in range(n):
        emit([base[j-1],base[j],top[j]],[(.04,.97),(.98,.96),(.87,.03)],True)
        emit([base[j-1],top[j],top[j-1]],[(.04,.97),(.87,.03),(.10,.02)],True)
    if tier and w>.225:
        for j in range(n):
            emit([top[j-1],top[j],peak],[topuv[j-1],topuv[j],(.5+offset,.47)])
    else:
        for j in range(2,n):
            emit([top[0],top[j-1],top[j]],[topuv[0],topuv[j-1],topuv[j]])


def fines():
    for i,(x,y,w) in enumerate(pockets):
        u,v=i%2,i//2%2
        xy=[(0,0),(1,0),(1,1),(0,1)]
        corners=[(max(-1.49,min(1.51,x+w*(a-.5))),max(-1.34,min(1.45,y+w*(b-.5))),.00014+.00014*i) for a,b in xy]
        face(corners,'Fines',Z,uv=[((u+a)/2,(v+b)/2) for a,b in xy])


def build(tier):
    for i,p in enumerate(rocks):
        chip(i,p,tier)
    # Pin the outermost stones to the measured game envelope, before
    # adding sub-centimetre fines in the interior of the footprint.
    lo,hi=(V(ws.SPEC['060'][key]) for key in ('lo','hi'))
    start,end=map(V,(list(map(min,zip(*ws.points))),list(map(max,zip(*ws.points)))))
    for i,q in enumerate(ws.points):
        ws.points[i]=tuple(lo[k]+(q[k]-start[k])*(hi[k]-lo[k])/(end[k]-start[k]) for k in range(3))
    bounds=len(ws.points)
    fines()
    rng=Random(2741)
    desired=(414,622,830)[tier]
    i=0
    while ws.count()+3<=desired:
        x,y,d=pockets[i%len(pockets)]
        phi=rng.uniform(0,tau)
        x+=d*rng.uniform(.16,.48)*cos(phi)
        y+=d*rng.uniform(.13,.47)*sin(phi)
        w=rng.uniform(.022,.078)
        if -1.49<x<1.586 and -1.32<y<1.49:
            chip(i+41,(x,y,w,w*rng.uniform(.3,.89),w*rng.uniform(9,22),rng.uniform(0,360),rng.randrange(4)),tier,True)
        i+=1
    # Apply the same fit to debris and its parent fragments.
    for i in range(bounds,len(ws.points)):
        q=ws.points[i]
        ws.points[i]=tuple(lo[k]+(q[k]-start[k])*(hi[k]-lo[k])/(end[k]-start[k]) for k in range(3))


for name in sys.argv[sys.argv.index('--')+1:]:
    build(ws.reset(name))
    ws.export({'Fines':(.96,0,True),'Chips':(.94,)})
