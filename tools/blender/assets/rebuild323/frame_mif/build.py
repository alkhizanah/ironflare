"""Five by three bay steelwork. Preserve the original stair wells, joist pile and setbacks."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import sitekit as m
from sitekit import face,block,beam,X,Y,Z,V
from steel import rolled,foot,corrugation,stud
H=3.6
FLOORS=[{(i,j) for i in range(5) for j in range(3)}-holes
        for holes in [{(0,0)},{(0,2),(2,1),(4,2),(1,0),(4,0)}]]

def bay(i,j):return (4*i-2,2-j*4)
def structure(t):
    for i in range(6):
        for j in range(4):
            x,y=bay(i,j)
            levels=1 if (i,j) in ((0,3),(5,3)) else 2
            m.region='columns'
            foot(x,y,.6,.074,t)
            rolled((x,y,.093),(x,y,levels*H-.082),.274,.287,up=-Y)
            for storey in range(1,levels+1):
                h=storey*H
                block((x,y,h-.245),(.342,.342,.334),'splice' if storey==1 else 'head','ut')
                if t:
                    block((x,y,h-.392),(.372,.372,.04),'lip','tu')
                if t==2:
                    for s in (-1,1):
                        for u in (-.102,.102):
                            stud((x+u,y+s*.17,h-.229),.024,.027,5,'bolt',s*Y)
            block((x,y,levels*H-.052),(.311,.311,.09),'strap','u',top='head')
    for level in range(2):
        spans=set()
        h=(level+1)*H
        for i in range(5):
            for j in range(3):
                if level and (i,j) in ((0,2),(4,2)):continue
                spans.update([((i,j),(i+1,j)),((i,j+1),(i+1,j+1)),((i,j),(i,j+1)),((i+1,j),(i+1,j+1))])
                if (i+j+level)%4==1 and j in (0,2):
                    m.region='diagonals'
                    x,y=bay(i,j)
                    if j:y-=4
                    a,b=(x+.15,x+3.85) if (i+level)%2==0 else (x+3.85,x+.15)
                    beam((a,y,h-H+.1),(b,y,h-.38),.08,.088,'yellow')
                    for x,z in ((a,h-H+.20),(b,h-.48)):
                        block((x,y,z),(.279,.142,.294),'yellow',front='head',rear='head')
        m.region='girders'
        for a,b in sorted(spans):
            p=V((*bay(*a),h-.231));q=V((*bay(*b),h-.231))
            v=(q-p).normalized()*.17
            rolled(p+v,q-v,.221,.307,'strap')
        m.region='deck'
        for i,j in sorted(FLOORS[level]):
            x,y=bay(i,j)
            fr=(i,j+1) not in FLOORS[level]
            bk=(i,j-1) not in FLOORS[level]
            corrugation(x+.009,x+3.991,y-3.986,y-.014,h,.077,(5,8,9)[t],fr,bk,True)
            if t:
                for q in ((2,) if t==1 else (1.32,2.68)):
                    rolled((x+.107,y-q,h-.184),(x+3.893,y-q,h-.184),.117,.215,'under')
    m.region='loose joists'
    for k in range(6):
        x=1.2+k*.5
        rolled((x,-9,3.72),(x,-7,3.72),.3,.24,'yellow' if k%2 else 'metal',ends=True)

def stairs(t):
    m.region='stairs'
    for index,sign in enumerate((1,-1)):
        x=-1.8 if not index else 17.8
        h=index*H
        for k in range(12):
            xx=x+sign*(k+.5)*.3
            z=h+.3*(k+1)
            block((xx,.95,z-.04),(.299,1.396,.08),'metal',top='tread')
            if t==2:beam((xx-.132*sign,.255,z-.014),(xx-.132*sign,1.647,z-.014),.039,.028,'yellow')
        for y in (.21,1.69):
            a=V((x,y,h+.02));b=V((x+sign*3.6,y,h+H-.1))
            beam(a,b,.099,.3,'stair',ends='bt')
            if t:
                # Thin rolled lip follows the stair pitch without digging below the toe.
                beam(a+Z*.179,b+Z*.179,.115,.025,'lip',ends='bt')
        for y in ((.12,) if t<2 else (.12,1.78)):
            for k in range(4):
                u=x+sign*k*1.2
                block((u,y+(.051 if y<.5 else -.051),h+1.2*k+.003),(.093,.157,.086),"strap")
                beam((u,y,h+1.2*k-.05),(u,y,h+1.2*k+1.03),.061,.061,'guard',ends='t')
            beam((x,y,h+1),(x+sign*3.6,y,h+4.6),.063,.063,'yellow',ends='bt')

def rails(t):
    m.region='guardrails'
    for storey in (1,2):
        z=H*storey
        runs=[((-2 if storey==2 else 2,2.05),(18,2.05)),
              ((2 if storey==2 else -2,-10.05),(14 if storey==2 else 18,-10.05)),
              ((-2.05,-2 if storey==1 else 2),(-2.05,-10 if storey==1 else -6)),
              ((18.05,2),(18.05,-10 if storey==1 else -6))]
        for a,b in runs:
            p,q=V((*a,z)),V((*b,z))
            count=round((q-p).length/2)
            for k in range(count+1):
                pos=p.lerp(q,k/count)
                beam(pos-.123*Z,pos+1.074*Z,.073,.073,'guard')
            for dh,w,key in ((.55,.052,'yellow'),(1.065,.07,'guard'),(.086,.044,'strap')):
                beam(p+Z*dh,q+Z*dh,w,.148 if dh<.1 else w,key,ends='bt')

def build(t):
    structure(t);rails(t);stairs(t)
m.make(build)
