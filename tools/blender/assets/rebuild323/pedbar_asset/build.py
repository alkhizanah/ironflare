"""Portable traffic railing, with five reflective bands under folded keeper plates."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from fabricate import *

def vertical(md,x,z0,z1,w,m,caps=False,flip=False):
    ring=[(x+i*w/2,j*w/2,z0) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    top=[(x,y,z1) for x,y,z in ring]
    for i in range(4):
        md.face([ring[i-1],ring[i],top[i],top[i-1]],m,[(1-u,v) if (i%2==0)^flip else (u,v) for u,v in RECT])
    if caps:
        md.face(top,'Fold',RECT)
        md.face(ring[::-1],'Socket',RECT)

def rail(md,z,h,d,m):
    for s in S:
        md.panel([(x,s*d/2,z+v*h/2) for x,v in ((-.94,-1),(.94,-1),(.94,1),(-.94,1))],m,Y*s)
        md.panel([(x,y*d/2,z+s*h/2) for x,y in ((-.94,-1),(.94,-1),(.94,1),(-.94,1))],'Upper' if s>0 else 'Lower',Z*s)

def pad(md,x):
    # The diagonal shoulder turns down into a slightly dusty sole.
    if not md.t:
        prof=[(-.13,0),(.13,0),(.13,.042),(.117,.055),(-.117,.055),(-.13,.042)]
        sides=[[(x+s*.09,y,z) for y,z in prof] for s in S]
        for s,v in zip(S,sides):
            md.panel(v,'Rubber',s*X,[(.5+y/.27,.009+z/.056) for y,z in prof])
        for i in [0,2,3,4,5]:
            a,b=sides
            md.face([a[i-1],a[i],b[i],b[i-1]],'Rubber',[(0,0),(0,1),(1,1),(1,0)] if i==2 else [(0,1),(0,0),(1,0),(1,1)])
        return
    def corners(z,edge):
        w=.09-edge;d=.13-edge
        r=.013-edge*.5
        return [(x+u,y,z) for u,y in [(-w+r,-d),(w-r,-d),(w,-d+r),(w,d-r),(w-r,d),(-w+r,d),(-w,d-r),(-w,-d+r)]]
    a,b,c=corners(0,0),corners(.042,0),corners(.055,.011)
    for i in range(8):
        md.face([a[i-1],a[i],b[i],b[i-1]],'Rubber',[(0,0),(1,0),(1,.83),(0,.83)])
        md.face([b[i-1],b[i],c[i],c[i-1]],'Rubber',[(0,.83),(1,.83),(1,1),(0,1)])
    md.face(c,'Rubber')

def clip(md,s,z):
    # Front and rear plates overlap both the emblem-free panel and tube.
    # Their inner edges are bent around the insert. The buried root ends in the post.
    inner,outer=.881*s,.959*s
    for side in S:
        y=.039*side
        depth=lambda x:.0298 if (not md.t and x==outer) else .039
        md.panel([(x,side*depth(x),z+i*.032) for i,x in [(-1,inner),(-1,outer),(1,outer),(1,inner)]],'Keeper',side*Y)
        md.panel([(x,j*depth(x),z+side*.032) for x,j in [(inner,-1),(outer,-1),(outer,1),(inner,1)]],'Fold',side*Z)
        if md.t==2:
            # Signed axis controls orientation of the outside bolt surfaces.
            p=V((.914*s,y,z))
            md.cyl(p-.001*side*Y,p+.011*side*Y,.0149,'Fold',6,caps=False,flat=True)
            cap=[p+.011*side*Y+.0149*(X*cos(k*tau/6)+Z*sin(k*tau/6)) for k in range(6)]
            md.panel(cap,'Keeper',Y*side,[(.423+.177*cos(k*tau/6),.5+.216*sin(k*tau/6)) for k in range(6)])
    md.panel([(inner,y*.039,z+j*.032) for y,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],'Fold',-s*X)
    if md.t:md.panel([(outer,y*.039,z+j*.032) for y,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],'Fold',s*X)

def build(md):
    for i,s in enumerate(S):
        start=len(md.uv)
        pad(md,s*.8)
        if s>0:md.uv[start:]=[(1-u,v) for u,v in md.uv[start:]]
        vertical(md,s*.8,.055,.17,.06,'Socket',flip=bool(i))
        vertical(md,s*.97,.12,1.10,.06,'End'+str(i),True)
        for z in (.677,.923):clip(md,s,z)
        if md.t:md.box(.8*s,0,.178,.069,.068,.036,'Socket')
    for k in range(11):
        vertical(md,(k-5)*.16,.23,.62,.026,'Spindle',flip=bool(k%2))
    rail(md,.20,.06,.06,'Lower')
    rail(md,1.07,.06,.06,'Upper')
    rail(md,.80,.36,.044,'Film')
    if md.t:rail(md,.619,.013,.048,'Upper')
    props={'Film':(.67,.43),'Keeper':(.52,.55),'Socket':(.78,.29),'Fold':(.53,.58),'Rubber':(.95,0)}
    md.save('Pedestrian barrier',props)
run('067',build)
