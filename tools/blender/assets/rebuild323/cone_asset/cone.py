"""051, hollow flexible delineator. The low rim and throat use hand-set normals."""
from collections import defaultdict
from pathlib import Path
from math import cos,sin,tau,pi
import json,os,sys
import paint

WORK=Path(os.environ['TMPDIR'])/'cone_asset'
ROOT=Path.home()/'ssd/ironflare/rebuild323'
BASE=json.loads((ROOT/'spec.json').read_text())['051']
KEYS=('051','051-medium','051-high')


def build(key,charts):
    level=KEYS.index(key)
    spec=dict(BASE,cap=(120,180,240)[level])
    spec['materials']=[
        (.532,0.,['PVC and reflective tape','body','lip','lining']),
        (.88,0.,['recycled rubber','top','toe','bevel','sole']),
    ]
    facets=defaultdict(list)
    # The mouth stays completely open. Its dark internal return descends
    # to within the tapered shell. A black circle on the slab catches zenith views.
    n=(12,16,18)[level]
    profile=[(.1288,.054),(.0389,.743)]
    if level==2:
        profile.insert(1,(.127,.061))
    if level:
        profile.append((.0367,.748))
    profile.extend([(.0304,.750),(.038,.533)])
    outer=[]
    for r,z in profile:
        outer.append([(r*cos(pi/2+tau*j/n),r*sin(pi/2+tau*j/n),z) for j in range(n)])
    for a,b in zip(outer,outer[1:]):
        z0,z1=a[0][-1],b[0][-1]
        mat="lining" if z1<z0 else "lip" if z0>.740 else "body"
        if mat=="body":
            v0=(z0-.054)/.689
            v1=(z1-.054)/.689
        else:
            v0,v1=(0,1) if mat=="lining" else ((z0-.743)/.007,(z1-.743)/.007)
        label={"body":"Rounded | flexible shell","lip":"Rounded | curled lip","lining":"Rounded | inner wall"}[mat]
        for j in range(n):
            k=(j+1)%n
            facets[label].append(([a[j],a[k],b[k],b[j]],mat,
                                  [(j/n,v0),((j+1)/n,v0),((j+1)/n,v1),(j/n,v1)]))
    # A softly clipped square with a wide pressed upper bevel. High adds a
    # lower radius to the contact pad. Sole is closed for an overturned cone.
    def square(w,r,z):
        return [(x,y,z) for x,y in [(-w+r,-w),(w-r,-w),(w,-w+r),(w,w-r),
                                     (w-r,w),(-w+r,w),(-w,w-r),(-w,-w+r)]]
    rings=[square(.175,.012,0),square(.172,.013,.037),square(.159,.015,.055)]
    if level==2:
        rings[0]=square(.170,.013,0)
        rings.insert(1,square(.175,.012,.005))
    def uv(p):
        return [(.5+x/.318,.5+y/.318) for x,y,z in p]
    for a,b in zip(rings,rings[1:]):
        bevel=b[0][2]>.038
        surface="bevel" if bevel else "toe"
        z0,z1=(0,1) if bevel else (a[0][2]/.037,b[0][2]/.037)
        for j in range(8):
            k=(j+1)%8
            v=((j//2)%2)/2
            u0,u1=(v,v+.464) if not j%2 else (v+.464,v+.50)
            facets['Rubber | perimeter'].append(([a[j],a[k],b[k],b[j]],surface,[(u0,z0),(u1,z0),(u1,z1),(u0,z1)]))
    facets['Rubber | pad'].append((rings[-1],"top",uv(rings[-1])))
    facets['Rubber | pad'].append((rings[0][::-1],"sole",[(.5+x/.35,.5+y/.35) for x,y,z in rings[0][::-1]]))
    tris=sum(len(f)-2 for group in facets.values() for f,m,u in group)
    assert tris<=spec['cap']
    print(key,tris,flush=True)
    (WORK/(key+'.json')).write_text(json.dumps([spec,charts,facets]))


if __name__=='__main__':
    charts=paint.generate(WORK)
    for key in sys.argv[1:] or KEYS:
        build(key,charts)
