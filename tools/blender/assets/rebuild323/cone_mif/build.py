"""Continuous molded cone with varying-resolution loops at its smaller end."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cabins_mif'))
from geometry import make,face
import geometry as geo
from math import sin,cos,tau,pi
materials={'Crumb_edge':(.87,0,.18),'Crumb_top':(.81,0,.2),
           'Signal_PVC':('Bead_finish',.074,.13),'Hollow':(.84,0,.085)}
def slab(level):
    geo.section='Rubber foot'
    rings=[]
    for half,r,z,up,tex in [(.175,.015,0,.008,.003),(.173,.018,.035,.309,.65),(.155,.013,.055,.894,.995)]:
        p=[]
        for a in range(4):
            for j in range(1+(level==2)+1):
                t=pi*(a+2)/2
                q=t+j*pi/(2*(1+(level==2)))
                x=(half-r)*(-1 if a in [0,3] else 1)+r*cos(q)
                y=(half-r)*(-1 if a in [0,1] else 1)+r*sin(q)
                p.append(((x,y,z),(cos(q),sin(q),up)))
        rings.append((p,tex))
    for (a,v),(b,t) in zip(rings,rings[1:]):
        for i in range(len(a)):
            k=(i+1)%len(a)
            points,norm=zip(a[i],a[k],b[k],b[i])
            # Preserve the wide straight sides; turn only in the corner chamfers.
            u0=(i//(len(a)//4))*.173
            u1=u0+.78 if k%(len(a)//4)==0 else u0+.043
            face(points,'Crumb_edge',[(u0,v),(u1,v),(u1,t),(u0,t)],norm)
    for pts,reverse in [(rings[0][0][::-1],True),(rings[-1][0],False)]:
        p=[v[0] for v in pts]
        face(p,'Crumb_top',[(.5+x/.351,.5+y/.351) for x,y,z in p])
def unit(t):return (-sin(t*tau),cos(t*tau))
def link(lo,hi,mat,lower,upper):
    # Join unlike ring sizes by advancing the shorter projected edge first.
    na,ra,za,ang_a=lo
    nb,rb,zb,ang_b=hi
    def pt(i,n,r,z,ang,v):
        x,y=unit(i/n)
        return (x*r,y*r,z),(i/n,v),(x*cos(ang),y*cos(ang),sin(ang))
    i=j=0
    while i<na or j<nb:
        a=pt(i,*lo,lower);b=pt(j,*hi,upper)
        step=(i+1)*nb-(j+1)*na
        data=[a]
        if step<=0:
            i+=1;data.append(pt(i,*lo,lower))
        if step>=0:
            j+=1;data.append(pt(j,*hi,upper))
        data.append(b)
        points,uv,norm=zip(*data)
        face(points,mat,uv,norm)
def body(level):
    geo.section='Taper and curled mouth'
    n=(16,18,22)[level]
    rings=[(n,.128,.055,.126),(n,.040,.743,.126)]
    if level:rings.append((n,.0388,.7478,.80))
    rings.append(((8,14,16)[level],.0338,.75,1.753))
    for a,b in zip(rings,rings[1:]):
        link(a,b,'Signal_PVC',(a[2]-.055)/.695,(b[2]-.055)/.695)
    n=(6,10,12)[level]
    link((*rings[-1][:3],pi), (n,.033,.666,pi),'Hollow',1,0)
    p=[unit(i/n) for i in range(n)]
    face([(x*.033,y*.033,.666) for x,y in p],'Hollow',[(.5+.2*x,.21+.18*y) for x,y in p])
def build(level):
    slab(level)
    body(level)
make('051',materials,build)
