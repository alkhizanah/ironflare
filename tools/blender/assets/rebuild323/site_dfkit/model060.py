"""One layer of crushed stone laid out in the reference's four irregular pockets."""
import random
from math import radians
# Centers and extents are in a hand-measured reference plane. Positive vertical
# screen coordinates map towards the south edge of the scatter.
chips=[
(53,330,30,21,13,4),(103,328,91,59,-8,0),(89,296,28,15,-15,5),
(140,292,63,43,-14,1),(157,304,50,31,-43,2),(171,277,46,24,21,4),(191,322,61,28,20,2),
(211,282,31,17,13,6),(128,257,41,26,15,0),
(254,381,67,41,18,6),(368,349,46,13,17,5),(384,373,41,23,16,4),(421,401,55,38,-19,2),
(305,173,42,15,-7,0),(322,162,29,16,7,2),(347,151,37,27,23,1),
(402,171,47,28,-9,6),(448,157,26,12,4,4),
(588,181,35,19,15,7),(624,196,49,26,-11,3),(657,225,52,32,13,2),(638,244,41,13,-8,4),
(685,260,50,28,8,1),(693,274,64,26,10,4),(666,284,31,16,-19,5),(681,296,29,13,11,1),
(589,289,42,24,8,5),(545,316,47,29,-20,3),(675,326,51,31,-9,0),(645,337,36,23,10,3),(611,375,25,10,22,6)]
def shard(j,cx,cy,w,h,degrees,m):
    rng=random.Random(647+j)
    angle=radians(degrees)
    R=cos(angle);S=sin(angle)
    n=5 if w>=40 else 4
    if w>70:n+=1
    ob=df.prism('Spalled chip',n,1,1,radius_top=.68,rotate=rng.randrange(55))
    mesh=ob.data
    # A skewed break plane changes the upper polygon without rounding the rim.
    sx,sy=rng.uniform(-.23,.23),rng.uniform(-.24,.24)
    height=min(1,(w/56)**.54)*rng.uniform(.67,1.11)
    lo=[]
    for v in list(mesh.vertices)[:n]:
        r=rng.uniform(.71,1.26)
        lo.append((v.co.x*r,v.co.y*r))
    top=[]
    for k,(x,y) in enumerate(lo):
        r=rng.uniform(.39,.79)
        top.append((x*r+.24*sx,y*r+.27*sy,height*(.86+x*sx*.77+y*sy*.67+rng.uniform(-.16,.14))))
    if tier:
        # Keep the original corners and interpolate additional chipped edges.
        # The shape and contact perimeter stay registered across LODs.
        bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.meshes.remove(mesh)
        for i in range(tier):
            k=max(range(len(lo)),key=lambda j:sum((a-b)**2 for a,b in zip(lo[j],lo[j-1])))
            a,b=lo[k-1],lo[k]
            c,d=top[k-1],top[k]
            lo.insert(k,tuple((u+v)*.54 for u,v in zip(a,b)))
            top.insert(k,tuple((u+v)*rng.uniform(.45,.54) for u,v in zip(c,d)))
        n+=tier
        ob=df.prism('Fracture rim',n,1,1,radius_top=.68)
        mesh=ob.data
    xyz=[]
    for u,v,z in [(x,y,0.) for x,y in lo]+top:
        a=u*w*.442;b=v*h*.281
        xyz.append((cx+R*a-S*b,-cy+S*a+R*b,z))
    # Top uses a continuous planar projection. Each broken side gets its
    # own local UVs, then diagonal facets are triangulated independently.
    for poly in mesh.polygons:
        ids=list(poly.vertices)
        if max(ids)<n:continue
        if min(ids)>=n:
            uv=[(.5+top[i-n][0]*.38,.696+top[i-n][1]*.24) for i in ids]
            for k in range(1,len(ids)-1):pieces.append(([xyz[i] for i in (ids[0],ids[k],ids[k+1])],'face'+str(m),[uv[0],uv[k],uv[k+1]]))
        else:
            a=ids.index(min(ids))
            ids=ids[a:]+ids[:a]
            if ids[1]>=n:ids=ids[-1:]+ids[:-1]
            u= rng.uniform(.02,.34)
            uv=[(u,.04),(.94,.07),(.82,.37),(u+.13,.37)]
            for ix in ((0,1,2),(0,2,3)):pieces.append(([xyz[ids[k]] for k in ix],'face'+str(m),[uv[k] for k in ix]))
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(mesh)

pieces=[]
for j,c in enumerate(chips):shard(j,*c)
# Transparent grains occupy small discontinuous islands beneath the fragments.
for i,(x,y,w,h) in enumerate([(115,330,137,73),(151,289,123,69),(255,386,78,52),(415,399,98,56),
    (314,164,98,50),(396,172,51,31),(620,199,79,51),(659,225,65,41),(684,272,94,63),
    (541,315,63,39),(648,332,67,32),(382,372,63,41),(185,325,98,54),(605,290,74,51),(145,252,64,41),(703,326,63,54),(363,347,61,34)]):
    pieces.append(([(a,b,.0022+i*.00017) for a,b in section(x-w*.467,x+w*.467,-y-h*.343,-y+h*.343)],'dust'+str(i%8),UV))
r=random.Random(488)
for i in range((3,35,70)[tier]):
    x,y,w,h,a,m=r.choice(chips[1:-1])
    theta=r.uniform(0,tau)
    x+=.51*w*cos(theta);y+=.42*h*sin(theta)
    w=r.uniform(1.35,4.42)
    ring=[(x+cos(theta+k*tau/3)*w*(1+.18*k),-y+sin(theta+k*tau/3)*w*(.4+.19*k),0) for k in range(3)]
    for j in range(3):pieces.append(([ring[j-1],ring[j],(x+.23*w,-y,.099*w/6)],'face'+str(m),[(.19,.49),(.81,.52),(.42,.88)]))
L=SPECS[unit]['lo'];H=SPECS[unit]['hi']
allpts=[pt for ps,_,_ in pieces for pt in ps]
rngs=[(min(q),max(q)) for q in zip(*allpts)]
def scale(v):
    return V([lo+(hi-lo)*(u-a)/(b-a) for u,lo,hi,(a,b) in zip(v,L,H,rngs)])
for pts,tile,uv in pieces:face([scale(q) for q in pts],tile,uv)
