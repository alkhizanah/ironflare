"""Inspect the modeled seals, welds, shoes and stringer contacts per tier."""
import os,sys,json
from pathlib import Path
from collections import Counter
for key in sys.argv[1:]:
    spec,uv,groups=json.loads((Path(os.environ["TMPDIR"])/"cabins_asset"/(key+".json")).read_text())
    for i in range(5):
        windows=groups[f"Unit {i} | skin and seals"]
        counts=Counter(m for p,m,t in windows)
        assert counts["glass"]+counts["smoke"]==5 and counts["door"]==1
        assert counts["rubber"]>=20
    stair=groups["Stair | feet, landing and twin stringers"]
    treads=groups["Stair | anti-slip treads"]
    assert sum(m=="grip" for p,m,t in treads)==18
    for y in [-3.732,-2.123]:
        contact=[pt for face,m,uv in stair for pt in face if abs(pt[1]-y)<.07 and m=="channel"]
        assert min(x for x,_,z in contact)<-9.16 and max(x for x,_,z in contact)>-2.125
        # At both stations the 249 mm vertical web passes through the bearing shoe.
        assert min(z for _,_,z in contact)<.048 and max(z for _,_,z in contact)>3.31
    print(key,"5 doors, 25 recessed lights, 18 treads, both sloping webs seated")
    # Sample the real front-facing web at each nosing. A continuous run
    # also requires bearing across the width of the tread, not just in xz.
    web=next(p for p,m,t in stair if m=="channel" and min(pt[1] for pt in p)<-3.77)
    ends=sorted(set(x for x,y,z in web))
    levels=[sorted(z for x,y,z in web if x==station) for station in ends]
    for face,material,uv in treads:
        if material!="grip":continue
        x=sum(p[0] for p in face)/4
        t=(x-ends[0])/(ends[1]-ends[0])
        bottom,top=[a+(b-a)*t for a,b in zip(*levels)]
        assert face[0][2]-.064 < top and face[0][2]>bottom
        assert min(p[1] for p in face)<-3.674 and max(p[1] for p in face)>-2.177
    for i in (3,4):
        group=groups[f"Unit {i} | galvanized end frames"]
        locks=[p for p,m,uv in group if m=="post" and min(v[2] for v in p)<3.36 and max(v[2] for v in p)>3.4]
        assert len(locks)==16
