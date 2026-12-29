"""Two in-place pour lifts. Each tie recess interrupts the actual wall surface."""
import sys
from pathlib import Path
from math import cos,sin,tau,pi
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cabins_mif'))
import geometry as geo
from geometry import face,box
materials={'Face_paste':(.85,0,.16),'Back_paste':(.85,0,.16),'Tie_socket':(.91,0,.13),
           'Ochre_insert':(.71,.04,.22),'Starter_steel':(.64,.47,.25)}
def wall_face(side,pts,m,uv):
    # Both faces share world coordinates for matching through-ties.
    if side==1:pts=pts[::-1];uv=uv[::-1]
    face(pts,m,uv)
def stitch(count_a,count_b,fn):
    i=j=0
    while i<count_a or j<count_b:
        f=(i+1)*count_b-(j+1)*count_a
        row=[(0,i)]
        if f<=0:
            i+=1;row.append((0,i))
        if f>=0:
            j+=1;row.append((1,j))
        row.append((1,j-int(f>=0)))
        fn(row)
def shutter(a,b,c,d,x,z,side,m,level):
    y=side*.15
    n=(5,6,8)[level];k=(1,3,6)[level]
    lo=[(a,y,c),(b,y,c),(b,y,d),(a,y,d)]
    def ring(n,r,h):
        return [(x+r*cos(tau*i/n-3*pi/4),y-side*h,z+r*sin(tau*i/n-3*pi/4)) for i in range(n)]
    outer=ring(n,.054,0)
    inner=ring(k,.035 if level else 0,.030 if level else .045)
    def wall(idx):
        p=[(lo,outer)[j][i%(4,n)[j]] for j,i in idx]
        wall_face(side,p,m,[((e+2)/4,f/6.4) for e,_,f in p])
    def socket(p):
        wall_face(side,p,'Tie_socket',[(.5+(e-x)/.112,.5+(f-z)/.112) for e,_,f in p])
    stitch(4,n,wall)
    if level:
        stitch(n,k,lambda idx:socket([(outer,inner)[j][i%(n,k)[j]] for j,i in idx]))
        socket(inner)
    else:
        for i in range(n):socket([outer[i],outer[(i+1)%n],inner[0]])
def concrete(level):
    geo.section='Tied shutter faces'
    w=1.988
    top=6.4
    for side,m in [(-1,'Face_paste'),(1,'Back_paste')]:
        for col in range(4):
            a=max(-w,col-2);b=min(w,col-1)
            for j,(c,d,z) in enumerate([(0,1.55,.7),(1.55,3.28,2.4),(3.28,4.86,4.01),(4.86,top,5.71)]):
                shutter(a,b,c,d,col-1.75+(j%2)*.5,z,side,m,level)
    geo.section='Arrises'
    for t,m in [(-1,'Face_paste'),(1,'Back_paste')]:
        # Narrow chamfer on each long edge catches the sky at near-profile angles.
        for y in (-1,1):
            a=(w*t,y*.15);b=(2*t,y*.138)
            if y*t>0:a,b=b,a
            face([(*a,0),(*b,0),(*b,top),(*a,top)],m,[(.011,0),(.014,0),(.014,1),(.011,1)])
        a=(2*t,-t*.138);b=(2*t,t*.138)
        face([(*a,0),(*b,0),(*b,top),(*a,top)],m,[(.014,0),(.083,0),(.083,1),(.014,1)])
    for z in (top,0):
        pts=[(-w,-.15),(w,-.15),(2,-.138),(2,.138),(w,.15),(-w,.15),(-2,.138),(-2,-.138)]
        if z==0:pts.reverse()
        face([(x,y,z) for x,y in pts],'Face_paste',[(.5+x*.245,.372+y*.145) for x,y in pts])
    geo.section='Inserts'
    for sign in (-1,1):
        for x in (-1.498,0,1.498):
            box((x,.15*sign,3.11),(.28,.016,.18),'Ochre_insert',('f' if sign==1 else 'b')+('rlu' if not level else ''))
def reinforcement(level):
    geo.section='Starter cage'
    heights=[[6.5235,6.5791,6.5433,6.5838,6.5889,6.5208,6.6017,6.5382,6.5594],
             [6.5694,6.5456,6.5231,6.596,6.5458,6.6147,6.6143,6.5598,6.63199]]
    n=(3,4,5)[level]
    for j,y in enumerate([-.08,.08]):
        for index,h in enumerate(heights[j]):
            x=.4543*(index-4)
            r=(.020,.018,.017)[level]
            circle=[(cos(tau*i/n+.32),sin(tau*i/n+.32)) for i in range(n)]
            for i,(a,b) in enumerate(circle):
                c,d=circle[(i+1)%n]
                p=[(x+r*u,y+r*v,z) for u,v,z in [(a,b,6.39),(c,d,6.39),(c,d,h),(a,b,h)]]
                face(p,'Starter_steel',[(i/n,0),((i+1)/n,0),((i+1)/n,(h-6.39)/.2),(i/n,(h-6.39)/.2)],[(a,b,0),(c,d,0),(c,d,0),(a,b,0)])
            face([(x+r*a,y+r*b,h) for a,b in circle],'Starter_steel',[(.5+.47*a,.5+.47*b) for a,b in circle])
        box((0,y+(-.012 if j==0 else .012),6.5),(3.754,.021,.021),'Starter_steel',uv={t:[(0,0),(0,.17),(16,.17),(16,0)] for t in 'fbtu'})
def build(level):
    concrete(level)
    reinforcement(level)
geo.make('052',materials,build)
