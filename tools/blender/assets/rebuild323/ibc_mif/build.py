"""Forkable tote with welded pipe cage, recessed butterfly tap and blow-molded vessel."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parent.parent/'bag_mif')]
from forms import *
from weather import MATS,textures

def cage(g,t):
    # Intermediate uprights leave a broad central front bay for the placard.
    bars=[(x,.473*s) for s in (-1,1) for x in (-.409,-.173,.173,.409)]
    bars+=[(.573*s,y) for s in (-1,1) for y in (-.30,-.10,.10,.30)]
    bars+=[(s*.566,u*.466) for s in (-1,1) for u in (-1,1)]
    for j,(x,y) in enumerate(bars):
        lathe(g,(x,y,0),Z,8,[(.179,.015),(1.043,.015)],(3,4,4)[t],ends=0,phase=j*pi/2)
    for h in (.185,.481,.759,1.045):
        path=corners(.585,.485,.047,1 if t<2 else 2)
        outer=[]
        for a,b in path:
            n=V((a-max(-.538,min(.538,a)),b-max(-.438,min(.438,b)),0)).normalized()
            outer.append((V((a,b,h)),n))
        # Open-backed roll profile on Low, fully cylindrical sections on the other tiers.
        angles=[-1.91,0,1.91] if t==0 else [-pi*.613,0,pi*.613,pi*1.387]
        for i,(b,v) in enumerate(outer):
            a,u=outer[i-1]
            for j in range(len(angles)-1):
                vectors=[(u*cos(q)+Z*sin(q)) for q in angles[j:j+2]]
                pair=[(v*cos(q)+Z*sin(q)) for q in angles[j:j+2]]
                ns=[vectors[0],pair[0],pair[1],vectors[1]]
                p=[o+n*.015 for o,n in zip([a,b,b,a],ns)]
                uv=[(.03,.02),(.03,.98),(.965,.98),(.965,.02)]
                g.face(p,1,uv,ns=ns)

def pallet(g,t):
    for h,d in [(.021,.042),(.157,.026)]:
        box(g,2,(0,0,h),(1.20,1.,d),r=.032 if t==2 or (t==1 and h<.05) else 0)
    for x in (-.516,0,.516):
        for s in (-1,1):
            box(g,2,(x,s*.416,.093),(.148 if x else .134,.151,.102),ends=0)
    box(g,6,(0,0,.094),(.906,.703,.103),ends=0)

def vessel(g,t):
    def ring(z,x,y,r,nz):
        ps=[]
        for a,b in corners(x,y,r,t+1):
            d=V((a-max(-x+r,min(x-r,a)),b-max(-y+r,min(y-r,b)),0)).normalized()
            ps.append((V((a,b,z)),(d+nz*Z).normalized()))
        return ps
    levels=[(.168,.56,.46,.077,0)]
    if t>0:levels+=[(.95,.56,.46,.077,.105),(1.026,.544,.444,.095,.74)]
    else:levels+=[(.995,.56,.46,.061,.386)]
    levels.append((1.072,.472,.372,.085,3.06))
    prev=None
    for k,v in enumerate(levels):
        loop=ring(*v)
        if prev:
            for j in range(len(loop)):
                points=[prev[j-1],prev[j],loop[j],loop[j-1]]
                p,ns=zip(*points)
                if k==1 and min(q.y for q in p)<-.45 and abs(p[0].x-p[1].x)>.8:
                    well(g,p,ns)
                else:
                    front=abs((ns[0]+ns[1]).y)>=abs((ns[0]+ns[1]).x)
                    uv=[(.5+(.88*q.x if front else 1.06*q.y),.025+(q.z-.168)*1.04) for q in p]
                    g.face(p,0,uv,ns=ns)
        prev=loop
    p,ns=zip(*loop)
    g.face(p,0,[(.5+q.x,.5+q.y) for q in p],ns=ns)

def well(g,p,ns):
    prev=p
    for w,h,y in [(.101,.132,-.46),(.084,.106,-.354)]:
        loop=[V((.292+a,y,.331+b)) for a,b in corners(w,h)]
        for i in range(4):
            q=[prev[i-1],prev[i],loop[i],loop[i-1]]
            normals=[ns[i-1],ns[i],-Y,-Y] if y<-.417 else None
            g.face(q,7,[(.5+.88*a.x,.025+(a.z-.168)*1.04) for a in q],ns=normals,out=-Y)
        prev=loop
    g.face(prev,7,[(.5+.88*q.x,.025+(q.z-.168)*1.04) for q in prev],out=-Y)

def valve(g,t):
    n=(7,9,11)[t]
    p=(.292,-.352,.289)
    lathe(g,p,-Y,3,[(0,.043),(.060,.049)],n,0)
    profile=[(.054,.065),(.093,.063)]
    if t:profile=[(.048,.051),(.058,.067),(.085,.067),(.093,.061)]
    if t==1:profile.pop(0)
    lathe(g,p,-Y,5,profile,n,1,False)
    box(g,3,(.292,-.389,.361),(.034,.035,.074),ends=0)
    box(g,5,(.302,-.390,.398),(.137,.04,.022),r=.009 if t==2 else 0)

def model(g,t):
    pallet(g,t);vessel(g,t);cage(g,t);valve(g,t)
    profile=[(0,.131),(.091,.122)] if t==0 else [(0,.122),(.018,.133),(.026,.133),(.085,.125),(.091,.115)]
    if t==1:profile=[profile[0],profile[2],profile[-1]]
    if t==2:profile.pop(1)
    lathe(g,(.18,-.07,1.069),Z,3,profile,(9,10,14)[t],capuv=[(.5+.292*cos(j*tau/(9,10,14)[t]),.179+.04*sin(j*tau/(9,10,14)[t])) for j in range((9,10,14)[t])])
    if t:box(g,4,(-.079,-.466,.619),(.404,.011,.168))
    else:g.face([(x-.079,-.462,z+.619) for x,z in corners(.202,.084)],4)
run('062',MATS,textures,model)
