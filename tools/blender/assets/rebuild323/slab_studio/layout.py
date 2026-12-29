"""Authored sections through the tilted rock, ordered around the perimeter."""
from math import sin, cos, pi, tau, hypot, dist
W,H=3072,1000
# Keep the granite wrap close to the physical perimeter-to-height ratio.
TILES=[(0,0,3072,494),(0,494,936,237),(936,494,591,237),
       (0,731,1056,269),(1056,731,972,269),(1527,494,501,237),(2028,494,1044,506)]

# The first two rings form the bearing stones below the through crack.
# The second pair cut back into a joint running from the low toe to the
# raised shoulder. Three close sections beyond the brow roll over the snow.
P=[(-1.2295,-.045),(-1.031,-.335),(-.72,-.451),(-.35,-.563),
   (.069,-.572),(.459,-.52),(.864,-.363),(.974,-.11),
   (.973,.175),(.733,.486),(.25,.604),(-.26,.591),(-.746,.448),(-1.066,.303)]
D=[0.]
for a,b in zip(P,P[1:]+P[:1]):
    D.append(D[-1]+dist(a,b))
D=[d/D[-1] for d in D]
FRAGS=[(-.871,-.43,.268,.255,.234,.098,-.037),(-.501,-.554,.21,.134,.119,-.081,-.034),
       (.525,-.497,.298,.227,.295,.24,-.032),(.787,.464,.301,.222,.25,-.14,-.035),
       (.929,.096,.163,.19,.301,-.26,-.029)]
# Values are measured in metres. The crown is highest over the broad
# shoulder, with a shallow pitch across the short axis as well.
fault=(.098,.093,.103,.149,.191,.25,.316,.373,.412,.382,.314,.244,.156,.132)
crown=(.404,.378,.389,.433,.461,.538,.592,.623,.648,.631,.578,.541,.474,.441)
shelf=(.336,.301,.293,.336,.394,.441,.485,.54,.562,.547,.498,.457,.397,.358)
scarp=(1.,1.008,.968,1.027,1.012,1.03,.995,.983,.975,1.03,1.014,.949,1.008,1.012)
# Shorter snow shelf exposes the two chipped corners. The outward turn
# beneath the snow edge gives it thickness before it falls away.
snow_xy=[(-.972,-.036),(-.87,-.29),(-.683,-.407),(-.367,-.49),
         (.085,-.505),(.437,-.454),(.763,-.325),(.899,-.131),
         (.892,.18),(.708,.442),(.263,.546),(-.246,.552),(-.641,.423),(-.862,.269)]
def station(i):
    x,y=P[i]
    q=D[i]*tau
    j=fault[i]
    fx,fy=snow_xy[i]
    top=crown[i]
    bed=.889+.065*cos(q*3+.33)
    low=.985+.037*sin(3*q+.3)
    bevel=.077+.017*cos(q*5+1.7)
    joint=.909+.042*sin(q*4+.22)
    a=scarp[i]
    pts=[(x*bed+.027,y*bed,-.0373),
         (x*low+.008,y*low,max(.032,j-.087+.021*cos(4*q))),
         (x*(.966+.026*sin(q*4+.61)),y*(.974+.039*cos(q*5)),j-.029),
         (x*joint,y*joint,j+.002),
         (x*a,y*a,j+.043+.012*cos(q*4)),
         (fx*.987,fy*.981,shelf[i]),
         (fx*1.006,fy*1.023,top-.045-.009*sin(5*q+.25)),
         (fx*(1-bevel),fy*(1-bevel*1.65),top),
         (fx*.619,fy*.613,.536+.076*fx+.061*fy+.006*cos(5*q))]
    if i==0:
        # The broken point is bedded in a second fractured lip. The actual
        # projection ahead of its bearing is about six centimetres.
        pts[:5]=[(-1.026,-.028,-.0373),(-1.091,-.044,.026),(-1.115,-.049,.063),
                 (-1.135,-.035,.094),(-1.2295,-.045,.148)]
    if i==1:
        pts[:4]=[(-.98,-.299,-.0373),(-1.044,-.321,.042),
                 (-1.028,-.327,.089),(-.958,-.285,.113)]
    if i==13:
        pts[:3]=[(-.962,.259,-.0373),(-1.035,.285,.044),(-1.079,.292,.085)]
    if i==6:
        pts[3]=(.718,-.283,.323)
        pts[4]=(.86,-.347,.383)
    if i==8:
        pts[2]=(.902,.167,.364)
        pts[3]=(.853,.153,.416)
        pts[4]=(.99,.189,.46)
    return pts
KEYS=[station(i) for i in range(len(P))]
# Each seam is laid out at the true cross-section distance, including
# both faces of the recess. LOD subdivisions interpolate this same chart.
RINGS=(0,.177,.305,.385,.455,.62,.732,.835,.916)
paths=[]
for pts in KEYS:
    lengths=[0.]
    for a,b in zip(pts,pts[1:8]):
        lengths.append(lengths[-1]+dist(a,b))
    paths.append(lengths)
height=max(p[-1] for p in paths)*1.021
def bands(k):
    return [p[k]/height for p in paths]+[paths[0][k]/height]
def uv(which,u,v):
    x,y,w,h=TILES[which]
    if which==0:
        a=max(i for i in range(len(P)) if D[i]<=u)
        t=(u-D[a])/(D[a+1]-D[a])
        path=bands(RINGS.index(v))
        v=path[a]+(path[a+1]-path[a])*t
    return ((x+5+(w-10)*u)/W,1-(y+h-5-(h-10)*v)/H)
def samples(tier):
    extra=((),(0,2,3,5,8,11),(0,1,2,3,4,5,6,7,8,10,12))[tier]
    for k in range(len(P)):
        yield k,0
        if k in extra:
            yield k,.52
def outer(i,t,tier):
    s=D[i]+(D[i+1]-D[i])*t
    q=s*tau
    pts=[]
    for k,(a,b) in enumerate(zip(KEYS[i],KEYS[(i+1)%len(P)])):
        x,y,z=[u+(v-u)*t for u,v in zip(a,b)]
        if t:
            cut=.022*sin(13*q+k)+.019*cos(9*q+1.21)
            if k>=5:cut=.019+.021*cos(8*q+.97)
            x+=cut*cos(q+pi)
            y+=cut*sin(q+pi)
            if k>0:
                z+=(.004 if k>6 else .012)*sin(11*q+.23*k)
        pts.append((x,y,z))
    if tier<2:pts.pop()
    return s,list(zip(RINGS,pts))
