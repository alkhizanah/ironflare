"""Construction / fence. Welded open wire, hot-dip steel and rubber ballast."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from fabricate import *

FINISH={k:(.57,.42) for k in ('Post','Rail','Cap','Bridge','Nut','Shoe','Shank')}
FINISH.update(Wire=(.68,.34),Ballast=(.94,0),Crumb=(.94,0))

def rectangular(md,a,b,w,h,m,bevel=0,ends=''):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    i,j=(X,Y) if axis.z>.9 else (Y,Z)
    u,v,r=w/2,h/2,bevel
    t=[(-u,-v),(u,-v),(u,v),(-u,v)]
    if r:t=[(-u+r,-v),(u-r,-v),(u,-v+r),(u,v-r),(u-r,v),(-u+r,v),(-u,v-r),(-u,-v+r)]
    l=[a+q*i+k*j for q,k in t]
    f=[b+q*i+k*j for q,k in t]
    for n in range(len(t)):
        mat='Shank' if r and n%2==0 else m
        md.face([l[n-1],l[n],f[n],f[n-1]],mat,RECT if axis.z>.9 else [RECT[0],RECT[3],RECT[2],RECT[1]])
    if 'a' in ends:md.face(l[::-1],'Shank')
    if 'b' in ends:md.face(f,'Nut')

def pressed(md,x,y,z,w,d,h,m):
    for s in S:
        p=x+s*w/2
        md.panel([(p,y+i*d/2,z+j*h/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],'Shank',s*X)
        p=y+s*d/2
        md.panel([(x+i*w/2,p,z+j*h/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],m,s*Y)
        p=z+s*h/2
        md.panel([(x+i*w/2,y+j*d/2,p) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],'Nut',s*Z)

def ballast(md,x):
    yz=[(-.54,0),(.54,0),(.54,.07),(.41,.15),(-.41,.15),(-.54,.07)]
    profile=lambda b:[(x+b,y,z) for y,z in yz]
    inner=.13 if md.t<2 else .122
    a,b=profile(-inner),profile(inner)
    for i in range(len(a)):
        md.face([a[i-1],a[i],b[i],b[i-1]],'Crumb',RECT)
    for s,ring in [(-1,a),(1,b)]:
        if md.t==2:
            outer=[(x+.13*s,y*.983,z*.92+.006) for y,z in yz]
            for i in range(len(yz)):
                p=[ring[i-1],ring[i],outer[i],outer[i-1]]
                md.panel(p,'Crumb',s*X)
            ring=outer
        md.panel(ring,'Ballast',s*X,[(y/1.08+.5,z/.15) for _,y,z in ring])
    # Bottom flat of 55 mm rail is 212.5 mm. The socket bears on the 150 mm block.
    pressed(md,x,0,.18125,.238,.123,.0625,'Shoe')
    if md.t:
        md.box(x,0,.156,.253,.173,.015,'Shank')
    if md.t==2:
        for side in S:
            md.box(x,.033*side,.224,.218,.011,.026,'Nut')

def build(md):
    for s in S:ballast(md,1.72*s)
    # Outer cap defines the original maximum x. Its skirt laps the post in depth.
    for s in S:
        for x in [.05*s,1.948*s]:
            rectangular(md,(x,0,.12),(x,0,1.979),.06,.06,'Post',.0035,'a')
            rectangular(md,(x,0,1.979),(x,0,2.019),.064,.065,'Cap',.003 if md.t==2 else 0,'b')
        x0,x1=sorted([.08*s,1.918*s])
        for z in [.24,1.987]:
            rectangular(md,(x0,0,z),(x1,0,z),.055,.055,'Rail',.003 if md.t else 0)
        r=(.0032,.00325,.00345)[md.t]
        n=(3,4,5)[md.t]
        for i in range(1,10):
            x=x0+(x1-x0)*i/10
            md.cyl((x,-.0021,.266),(x,-.0021,1.961),r,'Wire',n,False,phase=pi/2 if n==3 else 0)
        for z in (.62,1.12,1.62):
            md.cyl((x0-.001,.0021,z),(x1+.001,.0021,z),r,'Wire',n,False,phase=pi/2 if n==4 else 0)
    for z in [.645,1.545]:
        for side in S:
            pressed(md,0,.038*side,z,.19,.016,.091,'Bridge')
            if md.t:
                for u in S:
                    md.cyl((u*.05,side*.045,z),(u*.05,side*.060,z),.019,'Nut',6,False,flat=True)
                    # Flat hex front face and the embedded washer on the bridge plate.
                    a=V((u*.05,side*.060,z))
                    end=[a+.019*(X*cos(i*tau/6)+Z*sin(i*tau/6)) for i in range(6)]
                    md.panel(end,'Nut',side*Y,[(.5+.42*cos(i*tau/6),.5+.42*sin(i*tau/6)) for i in range(6)])
    md.save('Freestanding fence',FINISH)
run('055',build)
