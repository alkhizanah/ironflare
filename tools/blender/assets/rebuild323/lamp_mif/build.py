"""Nine-metre telescoping construction mast. Six independently cased flood heads."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root),str(root.parent/'ibc_mif'),str(root.parent/'bag_mif')]
from forms import *
from coatings import MATS,textures

def line(g,m,p,q,r=.014,n=3):
    d=V(q)-V(p)
    lathe(g,p,d,m,[(0,r),(d.length,r)],n,0)

def cable(g,path,r=.013):
    for a,b in zip(path,path[1:]):line(g,7,a,b,r)

def louver(g,t,center,N):
    U=Z.cross(N)
    def pt(x,y,z):return V(center)+x*U+y*N+z*Z
    size=(.592,.042,.63) if abs(N.y)>.9 else (.042,.592,.63)
    box(g,4,center,size)
    def panel(x0,x1,z0,z1,d,m,uv=None):
        p=[pt(x0,d,z0),pt(x1,d,z0),pt(x1,d,z1),pt(x0,d,z1)]
        g.face(p,m,uv,out=N)
    panel(-.282,.282,-.302,.302,.023,8)
    for x0,x1 in [(-.303,-.269),(.269,.303)]:
        panel(x0,x1,-.319,.319,.036,2)
    for z in [-.304,.304]:panel(-.303,.303,z-.015,z+.015,.037,3)
    if t:
        for k in range(7):
            z=.246-k*.082
            g.face([pt(x,d,z+y) for x,d,y in [(-.269,.064,-.02),(.269,.064,-.02),(.269,.024,.016),(-.269,.024,.016)]],1,out=N)
            if t==2:
                g.face([pt(x,d,z+y) for x,d,y in [(-.269,.064,-.02),(.269,.064,-.02),(.269,.064,-.031),(-.269,.064,-.031)]],3,out=N)

def cabinet(g,t):
    box(g,1,(0,0,.211),(1.91,1.394,.169),.035)
    box(g,0,(0,0,.811),(1.79,1.228,1.056),.039)
    box(g,4,(0,0,1.331),(1.833,1.256,.047))
    box(g,0,(0,0,1.409),(1.861,1.295,.13),.033)
    for s in [-1,1]:
        louver(g,t,(-.405,.621*s,.85),s*Y)
        box(g,9,(.385,.628*s,.816),(.777,.034,.939))
        box(g,4,(.674,.662*s,.82),(.109,.035,.153))
        box(g,3,(.675,.683*s,.816),(.045,.026,.088))
        if t:
            for z in (.541,1.135):box(g,1,(.022,.654*s,z),(.088,.041,.116))
    louver(g,t,(.901,0,.846),X)
    for s in [-1,1]:
        x=.786*s
        box(g,1,(x,0,.085),(.218,1.225,.102))
        box(g,1,(x,0,.192),(.128,3.296,.102))
        for u in (-1,1):
            foot=(x,u*1.608,0)
            lathe(g,foot,Z,1,[(0,.131),(.042,.131)],(7,9,12)[t],1)
            lathe(g,foot,Z,2,[(.04,.037),(.311,.037)],(5,6,7)[t])
            if t:lathe(g,foot,Z,3,[(.301,.063),(.335,.063)],6,1,False)

def mast(g,t):
    box(g,1,(0,0,1.482),(.478,.414,.064))
    p=V((.186,.016,1.48))
    for a,b,w in [(1.485,3.877,.305),(3.845,6.052,.259),(6.012,7.926,.222)]:
        box(g,2,(0,0,(a+b)/2),(w,w,b-a),.018 if t else 0)
        q=V((w/2+.035,.016,b))
        line(g,7,p,q,.016,4)
        p=q
        if b>7:continue
        out=w/2+.049
        box(g,1,(0,0,b),(out*2,out*2,.179),.022)
        for side in (-1,1):
            for s in (-1,1):
                lathe(g,(s*(out-.082),side*(out-.003),b),side*Y,3,[(0,.037),(.031,.037)],6,1,False)
        lathe(g,(out-.007,0,b),X,3,[(0,.03),(.093,.03)],5)
        if t:
            for side in (-1,1):
                for s in (-1,1):
                    lathe(g,(side*(out-.004),s*(out-.045),b),side*X,3,[(0,.033),(.022,.033)],5,1,False)
        x=out+.078
        cable(g,[(x,0,b),(x+.036,0,b-.14),(x,0,b-.187),(x-.019,0,b-.151),(x,0,b-.033)],.0089)

def flood(g,t,x,z):
    # The two rows of floodlights idle six degrees below horizontal.
    A=.096
    def pt(u,v,d):
        return V((x+u,-.105+d*cos(A)-v*sin(A),z+d*sin(A)+v*cos(A)))
    def profile(w,h,d):
        return [pt(a,b,d) for a,b in corners(w,h,.03)]
    def uv(w,h):
        return [(.5+a/(2*w),.5+b/(2*h)) for a,b in corners(w,h,.03)]
    loops=[(.309,.237,.069),(.318,.247,-.093),(.252,.185,-.093),(.225,.163,-.042)]
    if t==2:loops.insert(1,(.317,.246,.05))
    for j,(w,h,d) in enumerate(loops):
        ring=profile(w,h,d)
        if j==0:
            g.face(ring,6,uv(w,h),out=Y)
        else:
            for k in range(len(ring)):
                g.face([prev[k-1],prev[k],ring[k],ring[k-1]],5 if j==len(loops)-1 else 4)
        prev=ring
    g.face(prev,5,uv(w,h),out=-Y)
    if t==2:
        for u in (-.214,-.159,.159,.214):
            box(g,4,(x+u,-.026,z),(.019,.069,.389),ends=0)
    box(g,1,(x,.048,z-.026),(.162,.176,.213))
    if t:
        for s in (-1,1):
            lathe(g,(x+s*.302,-.102,z),s*X,3,[(0,.032),(.043,.032)],6)

def head(g,t):
    # Black feed loops above the yoke connect to both horizontal swing rails.
    for z in (8.177,8.728):
        box(g,1,(0,.112,z-.016),(1.908,.071,.067))
        for x in (-.658,0,.658):flood(g,t,x,z)
    box(g,1,(0,.127,8.299),(.14,.139,1.113))
    box(g,2,(0,0,7.881),(1.718,.243,.071))
    for s in (-1,1):
        end=[(.081*s,7.565),(.837*s,7.858),(.081*s,7.861)]
        p=[(x,-.069,z) for x,z in end];q=[(x,.069,z) for x,z in end]
        for row,N in [(p,-Y),(q,Y)]:g.face(row,1,[(0,0),(1,.91),(0,1)],out=N)
        for j in range(3):g.face([p[j-1],p[j],q[j],q[j-1]],1,out=V((.08*s,0,-1)) if j==1 else (-s*X if j==0 else Z))
        x=s*.658
        cable(g,[(x,.111,8.72),(x+.046*s,.156,8.482),(x,.126,8.143),(x*.87,.157,7.848),(.041*s,.148,7.792)],.014)
        if t:
            box(g,1,(s*.945,.018,8.443),(.048,.217,.702))
    if t:
        for s in (-1,1):
            cable(g,[(.027*s,.184,8.67),(.14*s,.232,8.475),(.125*s,.219,8.313),(.031*s,.208,8.102)],.012)
    if t==2:
        for x in (-.658,0,.658):
            for z in (8.177,8.728):
                for a in (-1,1):
                    lathe(g,(x+a*.041,.119,z-.066),Y,3,[(0,.021),(.025,.021)],5)
        for h in [2.32,4.66,6.733]:
            w=.194 if h<3 else (.17 if h<5 else .147)
            box(g,3,(w,.016,h),(.052,.058,.031))
    box(g,1,(0,-.102,7.822),(.302,.126,.148))
    for x in (-.093,.093):lathe(g,(x,-.16,7.823),-Y,3,[(0,.037),(.033,.037)],6)

def model(g,t):
    cabinet(g,t);mast(g,t);head(g,t)
run('063',MATS,textures,model)
