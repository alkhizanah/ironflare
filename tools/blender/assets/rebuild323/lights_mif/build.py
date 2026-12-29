"""Portable signal on a wheeled battery case, with three individual deep bell visors."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root),str(root.parent/'ibc_mif'),str(root.parent/'bag_mif')]
from forms import *
from coatings import MATS,textures

def chamfer(g,x,y,base,top,r,m,panel,bevel):
    levels=[(base,bevel),(base+bevel,0),(top-bevel,0),(top,bevel)]
    last=None
    for j,(z,k) in enumerate(levels):
        pts=[(a,b,z) for a,b in corners(x-k,y-k,r if k==0 else .012)]
        if j:
            for q in range(8):
                material=panel if j==2 and q%2==0 else m
                g.face([last[q-1],last[q],pts[q],pts[q-1]],material)
        if j in (0,3):
            g.face(pts,m,[(.5+a/(x*2),.5+b/(y*2)) for a,b,z in pts],out=Z if j else -Z)
        last=pts

def wheel(g,t,side,x):
    n=(11,12,14)[t];center=V((x,side*.336,.168))
    # A cut tread shoulder and a circular sidewall with four hub fasteners.
    prof=[(0,.168),(.161,.168)] if not t else [(0,.148),(.018,.168),(.136,.168),(.161,.145)]
    a=[X*cos(j*tau/n-pi*.5)+Z*sin(j*tau/n-pi*.5) for j in range(n)]
    for j,(off,r) in enumerate(prof):
        ring=[center+Y*side*off+r*s for s in a]
        if not j:
            g.face(ring,8,[(.5+.49*s.x,.5+.49*s.z) for s in a],out=-side*Y)
        else:
            for k in range(n):
                u=k/n;v=(k+1)/n;bottom=prof[j-1][0]/.161;top=off/.161
                g.face([prev[k-1],prev[k],ring[k],ring[k-1]],4,
                       [(u,bottom),(v,bottom),(v,top),(u,top)],
                       ns=[a[k-1],a[k],a[k],a[k-1]],out=a[k]+a[k-1])
        prev=ring
    g.face(ring,5,[(.5+.499*s.x,.5+.499*s.z) for s in a],out=side*Y)
    if t==2:lathe(g,center+Y*side*.159,side*Y,6,[(0,.032),(.006,.029)],7,1)

def base(g,t):
    chamfer(g,.548,.34,.167,.714,.038,0,0,.043)
    box(g,0,(0,0,.737),(.949,.57,.054),.024 if t else 0)
    box(g,12,(0,-.345,.447),(.918,.022,.357))
    for z in (.379,.468,.557):box(g,2,(-.085,-.369,z),(.397,.034,.034))
    for s in [-1,1]:
        box(g,2,(s*.58,0,.158),(.069,.11,.311),ends=1)
        box(g,2,(s*.578,0,.009),(.084,.131,.018))
        for x in (-.349,.349):wheel(g,t,s,x)
    for x in (-.349,.349):lathe(g,(x,-.349,.168),Y,2,[(0,.047),(.698,.047)],4,0)
    lathe(g,(0,0,.754),Z,2,[(0,.136),(.032,.136)],(6,10,14)[t])
    lathe(g,(0,0,.783),Z,2,[(0,.09),(.10,.085)],(7,10,12)[t])
    lathe(g,(0,0,.881),Z,1,[(0,.057),(.602,.057)],(9,12,16)[t],0)
    for s in (-1,1):
        for u in ((-1,1) if t else (-1,)):
            lathe(g,(s*.092,u*.061,.785),Z,6,[(0,.017),(.023,.017)],5,1,False)

def head(g,t):
    chamfer(g,.206,.149,1.45,2.40,.029,2,3,.042)
    n=(12,14,16)[t]
    for i in range(3):
        p=V((0,-.147,2.205-i*.276))
        vec=[X*cos(j*tau/n)+Z*sin(j*tau/n) for j in range(n)]
        seed=None
        steps=[(0,.129),(.026,.129),(.028,.11)]
        if t==2:steps.append((.038,.079))
        for k,(d,r) in enumerate(steps):
            face=[p+r*q-Y*d for q in vec]
            if seed:
                for a in range(n):
                    points=[seed[a-1],seed[a],face[a],face[a-1]]
                    if k==3:
                        uv=[(.5+s.x/(2*.111),.5+s.z/(2*.111)) for s in [vec[a-1]*.11,vec[a]*.11,vec[a]*.079,vec[a-1]*.079]]
                        g.face(points,9+i,uv,out=-Y)
                    else:g.face(points,8,out=vec[a] if k==1 else -Y)
            seed=face
        g.face(face,9+i,[(.5+q.x*r/.222,.5+q.z*r/.222) for q in vec],out=-Y)
        # Deep upper cut and angled lower sweep let the lens read from below.
        a=[p+b*.131-Y*.022 for b in vec]
        b=[p+v*.129-Y*(.130+.073*v.z) for v in vec]
        c=[p+v*.123-Y*(.130+.073*v.z) for v in vec]
        for j in range(n):
            g.face([a[j-1],a[j],b[j],b[j-1]],7,ns=[vec[j-1],vec[j],vec[j],vec[j-1]],out=vec[j])
            if t==2:g.face([b[j-1],b[j],c[j],c[j-1]],2,out=-Y)

def model(g,t):
    base(g,t);head(g,t)
run('064',MATS,textures,model)
