"""Snap-together molded traffic barriers with recessed prisms and separate pin hardware."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parent.parent/'bag_mif')]
from workshop import *
from finish import textures

PAINTS=[('Vermilion',.58,0),('Chalk',.59,0),('Vermilion shell',.58,0),
        ('Chalk shell',.59,0),('Zinc',.47,.20),('Polyamide',.67,0),('Safety lens',.29,0)]
PROFILE=[(-.304,0),(-.304,.236),(-.19,.41),(-.132,1.008),(-.105,1.046),
         (.105,1.046),(.132,1.008),(.19,.41),(.304,.236),(.304,0)]
END=[(-.28,.015),(-.28,.228),(-.168,.397),(-.11,.996),(-.094,1.022),
     (.094,1.022),(.11,.996),(.168,.397),(.28,.228),(.28,.015)]

def rect(a,b,h,k):
    return [(a,h),(b,h),(b,k),(a,k)]

def box(g,m,c,w,d,z,h,nip=.0):
    x,y=c
    a=[(x+i,y+j,z) for i,j in rect(-w,w,-d,d)]
    b=[(x+i,y+j,h) for i,j in rect(nip-w,w-nip,nip-d,d-nip)]
    uv=[(.27,.833),(.74,.833),(.74,.942),(.27,.942)] if m<4 else None
    for i in range(4):
        p=[a[i-1],a[i],b[i],b[i-1]]
        normal=(V(p[1])-V(p[0])).cross(V(p[2])-V(p[0])).normalized()
        g.face(p,m,uv,ns=[(normal+.28*V(((i-x)/w,(j-y)/d,.91 if k>z else 0))).normalized() for i,j,k in p])
    g.face(b,m,uv)

def plug(g,x,lamp):
    n=6
    def profile(z,r):
        return [V((x+r*cos(tau*i/n),r*sin(tau*i/n),z)) for i in range(n)]
    a=profile(1.045,.057 if lamp else .051)
    b=profile(1.094,.056 if lamp else .049)
    for i in range(n):
        g.face([a[i-1],a[i],b[i],b[i-1]],5,smooth=True)
    g.face(b,5,[(.5+(p.x-x)*7,.5+p.y*7) for p in b])
    if lamp:
        box(g,5,(x,0),.024,.023,1.093,1.157)
        box(g,6,(x,0),.079,.062,1.151,1.235,.011)

def body(g,index,tier):
    x=(index-1.5)*.991
    m=index%2
    flip=-1 if index>1 else 1
    def enduv(y,z):
        return (.5+y/.72,(z+.016)/1.112)
    def cap(side,external):
        xe=x+side*.4885
        shell=END if external else PROFILE
        g.face([(xe,y,z) for y,z in shell],m+2,[enduv(*p) for p in shell],out=side*X)
        if external:
            for i in range(len(shell)):
                edge=[(xe-side*.024,*PROFILE[j]) for j in (i-1,i)]
                lip=[(xe,*shell[j]) for j in (i,i-1)]
                p=edge+lip
                g.face(p,m+2,[enduv(y,z) for xx,y,z in p],out=side*X)
        return xe-x-(side*.024 if external else 0)
    l=cap(-1,index==0);r=cap(1,index==3)
    def flat(i):
        a,b=PROFILE[i-1],PROFILE[i]
        y,z=a;dy=b[0]-y;dz=b[1]-z
        p=[(x+k,*pos) for k,pos in [(l,a),(r,a),(r,b),(l,b)]]
        uv=[(.5+flip*(xx-x)/1.024,(zz+.016)/1.112) for xx,yy,zz in p]
        if dz==0:
            uv=[(.5+flip*(xx-x)/1.024,(.921 if z else .073)+yy*.215) for xx,yy,zz in p]
        g.face(p,m,uv,out=V((0,-dz,dy)))
    for i in (0,2,4,5,6,8):flat(i)
    for sign in [-1,1]:
        def panel(a,b,h,k,well=None):
            def make(loop):
                p=[];uv=[]
                for dx,z,step in loop:
                    y=.304 if z<=.236 else .19-(z-.41)*.058/.598
                    p.append((x+dx,sign*(y-step),z))
                    uv.append((.5+flip*dx/1.024,(z+.016)/1.112))
                normal=(V(p[1])-V(p[0])).cross(V(p[2])-V(p[0])).normalized()
                if normal.y*sign<0:normal=-normal
                ns=[]
                for xx,yy,zz in p:
                    nx=max(0,(abs(xx-x)-.42)*2.95)*(1 if xx>x else -1)
                    nz=max(0,(zz-.94)*3.1)-max(0,(.048-zz)*3.12)
                    ns.append((normal*.87+sign*Y*.13+V((nx,0,nz))).normalized())
                g.face(p,m,uv,out=sign*Y,ns=ns)
            border=[(u,v,0) for u,v in rect(a,b,h,k)]
            if well:
                cx,cz,w,d,depth,nip=well
                for s,t in ((0,0),(nip,depth)):
                    new=[(u,v,t) for u,v in rect(cx-w+s,cx+w-s,cz-d+s,cz+d-s)]
                    for j in range(4):
                        make([border[j-1],border[j],new[j],new[j-1]])
                    border=new
            make(border)
        if tier>0:
            for j,a,b in [(-1,l,0),(1,0,r)]:
                panel(a,b,0,.236,(j*.231,.148,.136,.084,.067,.021))
        else:panel(l,r,0,.236)
        if tier==2:
            for j,a,b in [(-1,l,0),(1,0,r)]:
                panel(a,b,.41,.601,(j*.217,.511,.172,.061,.034,.019))
        panel(l,r,.601 if tier==2 else .41,1.008,(0,.748,.393,.116,.014,.014))
    for s in [-1,1]:box(g,m+2,(x+.227*s,0),.099,.083,1.045,1.155,.018)
    plug(g,x,m==0)

def model(g,tier):
    for i in range(4):body(g,i,tier)
    for x in [-.991,0,.991]:
        for sign in (-1,1):
            a,b=x-.044,x+.044;y=sign*.267
            for j in range(4):
                corners=rect(y-.016,y+.016,.288,.322)
                e,f=corners[j-1],corners[j]
                g.face([(a,*e),(a,*f),(b,*f),(b,*e)],4)

run('045',PAINTS,textures,model)
