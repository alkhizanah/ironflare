"""Five interlocked courses. The canvas pinches at the closure and settles over the joint below."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from forge import *
from random import Random
from math import sin,cos
H=(0,.193,.402,.638,.909,1.20)
def plane(x,i,y):
    if not i:return 0
    if i==5:return 1.191+.009*cos(6*x-3*y)
    return H[i]+.009*sin(6.17*x+1.38*i)+.008*cos(11.16*x+3.2*i+y*3)+.013*sin(7*x+2*i+y*6)

def bag(t,row,num,k,count,left,right):
    rng=Random(498+num)
    phase=rng.uniform(-3,3)
    lean=rng.uniform(-.039,.039)
    loose=rng.uniform(-.067,.071)
    twist=rng.uniform(-.016,.016)
    center=rng.uniform(-.013,.013)
    depth=(.304,.283,.272,.25,.24)[row]+rng.uniform(-.012,.014)
    # Six profile corners in Low/Medium. High adds the saddle and the flattened sole.
    section=[(-.616,0),(-1,.46),(-.615,1),(.604,1),(1,.47),(.617,0)]
    if t==2:section=section[:3]+[(0,1)]+section[3:]+[(0,0)]
    hero=k in (0,count-1) or row==4 or (row==2 and k in (1,4))
    stations=([0,.16,.82,1] if hero else [0,.51,1]) if t==0 else [0,.134,.504,.842,1]
    rows=[]
    for u in stations:
        end=(u==0 or u==1)
        sign=-1 if u<.5 else 1
        outside=(k==0 and u==0) or (k==count-1 and u==1)
        cx=left+(right-left)*u
        rows.append([])
        for j,(a,b) in enumerate(section):
            seam=.1<b<.9
            # A projecting folded ear and asymmetrical neck soften the end of each bag.
            neck=.867 if end else 1
            y=center+(u-.5)*twist+depth*a*neck
            y+=.011*sin(phase+7*u+4*a+3*b)
            if seam:
                y+=a*(.018*sin(3.142*u)+.009*sin(phase+4*u))
                if end:y+=a*.007
            y=max(-.30229,min(.30989,y))
            if num==2 and abs(u-.5)<.11 and seam:y=-.30229 if a<0 else .30989
            x=cx+(b-.46)*lean+a*loose*.37
            if end:x+=sign*(.023 if seam else .015)
            if outside:x=cx-sign*(.009+.012*(1-abs(a))+.005*sin(phase+4*a+2*b))
            if outside and seam and a<0:x=cx
            x=max(-1.996,min(1.996,x))
            lo=plane(x,row,y)
            hi=plane(x,row+1,y)
            if row:lo-=.024-.024*abs(a)
            if row<4:hi+=.022-.023*abs(a)
            if end:
                lo+=.011 if row else .003
                hi-=.011 if row<4 else .042
            if seam:
                b+=.10*sin(phase+u*4.3+a*1.4)+.062*sign*end
            if row==4 and not end:
                hi+=.013*cos(5*u+phase)-.021*abs(a)-.015*sin(pi*u)
                if num in (26,28,30) and .05<u<.22:hi=1.2
            z=max(0,min(1.2,lo+(hi-lo)*b))
            rows[-1].append(V((x,y,z)))
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        u,v=stations[i:i+2]
        for j,(y,z) in enumerate(section):
            h=(j+1)%len(section)
            y2,z2=section[h]
            # Large front and back faces retain their own closures. The narrow chart
            # at the crest follows the cloth across the crown.
            if y<0 and y2<0 or y>0 and y2>0:
                piece=num*2+(y>0)
                p=.075+.86*z;q=.075+.86*z2
            else:
                piece=74
                p=.5+.552*y;q=.5+.552*y2
                if (num%2==0) == (z==0):p=1-p;q=1-q
            face([a[j],b[j],b[h],a[h]],piece,[(u,p),(v,p),(v,q),(u,q)],True)
    for side,pts in enumerate((rows[0],rows[-1])):
        face(pts,64+row*2+side,[(.5+.485*a,.5+(.88-.045*a*a)*(b-.5)) for a,b in section],True)

def build(t):
    for row,(start,count) in enumerate(ROWS):
        js=[0,1,2,3,4,5,6] if not row%2 else [0,.5,1.5,2.5,3.5,4.5,5.5,6]
        limits=[-1.996+3.992*v/6+(.032*sin(11*v+4*row) if 0<v<6 else 0) for v in js]
        for k,(l,r) in enumerate(zip(limits,limits[1:])):
            bag(t,row,start+k,k,count,l,r)
main(build)
