"""Four-sheet timber hoarding with three independent cast shoes and two open stays."""
import sys
from pathlib import Path
from math import sin,cos,tau
from random import Random

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'genset_mif'))
import worksite as ws
from worksite import V, X, Y, Z, face


def ring(width,height,b):
    a=width/2
    h=height/2
    if not b:return [(-a,-h),(a,-h),(a,h),(-a,h)]
    return [(-a+b,-h),(a-b,-h),(a,-h+b),(a,h-b),
            (a-b,h),(-a+b,h),(-a,h-b),(-a,-h+b)]


def beam(a,b,width,height,material,bevel=.005):
    # End-grain UVs are perpendicular to the long fibers on the other four faces.
    a,b=V(a),V(b)
    n=(b-a).normalized()
    u=Y if abs(n.x)>.85 else X
    v=n.cross(u).normalized()
    u=v.cross(n)
    section=ring(width,height,bevel)
    ends=[[c+u*x+v*y for x,y in section] for c in (a,b)]
    for direction,poly in zip((-n,n),ends):
        face(poly,'Cut',direction,uv=[(.5+.965*x/width,.5+.965*y/height) for x,y in section])
    for j in range(len(section)):
        edge=(ends[0][j]-ends[0][j-1]).length
        start=.019+(.43+.40*sin(6.8*a.x+17*b.y+j*1.572))*(.95-min(.95,(b-a).length/2.54))
        span=min(.955,(b-a).length/2.54)
        # The toe board keeps its darker weathered face towards the street.
        row=3 if material==1 and n.x>.85 and j==3 else material
        if material==0 and j in (3,7):
            row=3
        low=row*.25+.017
        high=low+min(.218,edge*1.77)
        face([ends[0][j-1],ends[0][j],ends[1][j],ends[1][j-1]],
             'Timber',uv=[(start,low),(start,high),(start+span,high),(start+span,low)])


def screw(c,n,r=.014):
    u=n.cross(Z).normalized()
    if u.length<.5:u=X
    v=n.cross(u)
    sides=(4,6,8)[tier]
    edge=[c+r*(u*cos(j*tau/sides)+v*sin(j*tau/sides)) for j in range(sides)]
    for j in range(sides):
        face([edge[j-1],edge[j],c+n*(.49*r)],'Steel')


def sheets():
    beam((-2,.018,2.34),(2,.018,2.34),.165,.12,3,.012)
    beam((-1.991,-.012,.12),(1.991,-.012,.12),.081,.24,1,.007)
    for j in range(4):
        middle=j-1.5
        z0,z1=.239,2.281
        section=ring(.989,.066,.004)
        bottom=[V((middle+x,y,z0)) for x,y in section]
        top=[V((middle+x,y,z1)) for x,y in section]
        for k in range(len(section)):
            p=[bottom[k-1],bottom[k],top[k],top[k-1]]
            # Wrap the paint slightly onto the sawn edges. Keep the seam inside
            # the panel's own tile so adjacent bands can differ in elevation.
            if abs(p[1].x-p[0].x) < .0001:
                # Sample a full 66 mm strip of wood on each narrow sawn edge.
                sign=1 if p[0].x>middle else -1
                uv=[((j+.5+sign*(.45+v.y))/4,.5*(.003+.994*(v.z-z0)/(z1-z0))) for v in p]
            else:
                rear=p[0].y>0
                uv=[((j+.5+.994*(v.x-middle))/4,.5*((0 if rear else 1)+.003+.994*(v.z-z0)/(z1-z0))) for v in p]
            face(p,'Ply',uv=uv)
        for a in [-1,1]:
            for z in (.326,1.009,2.192):
                screw(V((middle+.426*a,-.033,z)),-Y,.013)
            if tier:
                screw(V((middle+.426*a,.033,2.192)),Y,.013)
    # Recessed dark expansion strips keep the narrow gaps visible from both sides.
    for x in (-1,0,1):
        face([(x-.007,.002,.24),(x+.007,.002,.24),(x+.007,.002,2.28),(x-.007,.002,2.28)],'Steel',-Y)
    for x in (-1.933,-.678,.678,1.933):
        beam((x,.075,0),(x,.075,2.28),.111,.086,2,.006 if tier else 0)
        for z in (.13,2.195):
            screw(V((x,.118,z)),Y,.014)


def stays():
    for side in [-1,1]:
        a,b=.678*side,.906*side
        beam((b-.1,.396,.047),(b+.1,.396,.047),.146,.094,1,.008)
        start=V((b,.397,.091));end=V((a,.129,1.526))
        beam(start,end,.088,.084,0,.005)
        beam((a,.101,.176),(b,.382,.151),.082,.075,2,.004 if tier==2 else 0)
        n=(end-start).normalized()
        outward=n.cross(X).normalized()
        for t in (.042,.962):
            screw(start.lerp(end,t)+.042*outward,outward,.017)
        if tier:
            for t in (.12,.93):
                screw(start.lerp(end,t)+.044*outward.cross(n)*side,side*outward.cross(n),.012)


def shoes():
    rng=Random(416)
    for idx,x in enumerate((-1.448,0,1.448)):
        # Short near-vertical nose below a sloping cast top and flat rear pad.
        outline=[(-.475,.014),(-.456,0),(-.054,0),(-.054,.216),
                 (-.072,.226),(-.19,.226),(-.446,.118),(-.475,.093)]
        left,right=[[(x+s*.236,y,z) for y,z in outline] for s in [-1,1]]
        for p,n in ((left,-X),(right,X)):
            face(p,'Cast',n,uv=[(.02+.28*idx+(.475+y)*.87,.1+z*2.5) for _,y,z in p])
        for j in range(len(left)):
            span=V(right[j])-V(right[j-1])
            t=.03+.22*(j%2)+idx*.104
            face([left[j-1],left[j],right[j],right[j-1]],'Cast',
                 uv=[(.025,t),(.025,t+span.length*1.15),(.911,t+span.length*1.15),(.911,t)])
        x0,x1=x-.406,x+.406
        face([(x0,-.475,.0002),(x1,-.475,.0002),(x1,-.046,.0002),(x0,-.046,.0002)],'Dust',Z)
        # Mostly buried crumbs catch the grazing light at the edge of each shoe.
        for i in range((4,9,16)[tier]):
            point=V((x+rng.choice([-1,1])*rng.uniform(.228,.333),rng.uniform(-.446,-.14),0))
            r=rng.uniform(.004,.016)
            p=[point+V((cos(a)*r,sin(a)*r*.67,0)) for a in (0,1.86,4.24)]
            for j in range(3):
                face([p[j-1],p[j],point+Z*r*.72],'Cast')


for name in sys.argv[sys.argv.index('--')+1:]:
    tier=ws.reset(name)
    for fun in (sheets,stays,shoes):
        fun()
        print(fun.__name__,ws.count())
    ws.export({'Steel':(.59,.49),'Ply':(.84,),'Dust':(.95,0,True),'Cast':(.89,)})
