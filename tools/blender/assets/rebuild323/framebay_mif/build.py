"""Open-sided frame bay with its seven-rib deck and four original knee locations."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import sitekit as m
from sitekit import V,X,Y,Z,face,block,beam,lathe
from steel import stud,rolled,corrugation
def wedge(p,u,w,h,thick,paint):
    # Short stiffeners are welded to both intersecting faces.
    n=u.cross(Z)
    points=[p,p+u*w,p+Z*h]
    a=[q-n*thick for q in points]
    b=[q+n*thick for q in points]
    uv=[(0,1),(1,1),(0,0)]
    face(a[::-1],paint,uv[::-1]);face(b,paint,uv)
    face([a[1],a[2],b[2],b[1]],'lip')

def support(x,y,t):
    m.region='footings'
    block((x,y,.034),(.32,.32,.068),'pad','u')
    block((x,y,.079),(.298,.298,.022),'strap','u',top='base')
    for a in (-1,1):
        for b in (-1,1):
            foot=V((x+a*.12,y+b*.121,.088))
            stud(foot,.042,.019,4 if not t else 6,'metal')
            if t==2:stud(foot+Z*.041,.027,.012,4,'bolt')
        wedge(V((x+.007*a,y,.089)),X*a,.123,.149,.011,'strap')
    m.region='columns'
    rolled((x,y,.087),(x,y,3.07),.201,.224,up=-Y)
    block((x,y,3.08),(.279,.279,.03),'strap','u',top='post')
    for u in (X*(1 if x>0 else -1),Y*(1 if y>0 else -1)):
        c=V((x,y,2.925))+u*(.112 if u.y else .103)
        block(c,(.031,.149,.253) if u.x else (.149,.031,.253),'splice','tu')
        if t:
            for dz in (-.067,.067):stud(c+Z*dz+u*.014,.016,.022,5 if t==1 else 6,'bolt',u)

def knee(base,u,n,t):
    m.region='braces'
    # Each diagonal follows the old knee rather than spanning the bay.
    r=base+Z*2.838
    a=r-Z*.586+u*.085
    b=r+u*.674
    beam(a,b,.094,.093,'strap',ends='bt')
    for s in (-1,1):
        p=r+u*.093+n*(s*.042)
        q=[p,p+u*.547,p-Z*.54]
        winding=1 if u.cross(-Z).dot(n)*s>0 else -1
        q=q[::winding]
        uv=[(0,1),(1,1),(0,0)][::winding]
        face(q,'head',uv)
        if t and s==1:
            for dx,dz in ((.067,-.084),(.398,-.076),(.065,-.398)):
                stud(p+u*dx+Z*dz,.019,.021,4,'bolt',n)
    if t==2:
        beam(a+n*.046,b+n*.046,.027,.082,'lip')
        beam(r+u*.092-Z*.009,r+u*.637-Z*.009,.119,.034,'lip')
def build(t):
    for x in (-1.84,1.84):
        for y in (-1.84,1.84):support(x,y,t)
    for a in (-1.84,1.84):
        m.region='perimeter'
        rolled((-1.74,a,2.955),(1.74,a,2.955),.17,.23,'strap')
        rolled((a,-1.73,2.955),(a,1.73,2.955),.17,.23,'strap')
        knee(V((-1.84,a,0)),X,Y*(1 if a>0 else -1),t)
        knee(V((a,-1.84,0)),Y,X*(1 if a>0 else -1),t)
    m.region='deck'
    for x in (-.62,.62):
        rolled((x,-1.765,2.96),(x,1.765,2.96),.103,.171,'strap')
    corrugation(-1.76,.619,-1.755,1.755,3.091,.045,7,t==2,t==2,True)
m.make(build)
