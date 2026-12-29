"""Budgeted solids. UV V follows the axis and U follows a jacket or casting."""
from workshop import *

def corners(x,y,r=0,k=1):
    if not r:return [(-x,-y),(x,-y),(x,y),(-x,y)]
    return [(a*(x-r)+r*cos((i+j/k)*pi*.5),b*(y-r)+r*sin((i+j/k)*pi*.5))
            for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for j in range(k+1)]

def box(g,m,p,size,r=0,ends=2):
    x,y,z=p;w,d,h=[q*.5 for q in size]
    profile=corners(w,d,r)
    a=[(x+u,y+v,z-h) for u,v in profile];b=[(xx,yy,z+h) for xx,yy,_ in a]
    for j in range(len(a)):
        g.face([a[j-1],a[j],b[j],b[j-1]],m)
    uv=[(.5+u*.475/w,.5+v*.475/d) for u,v in profile]
    if ends>0:g.face(b,m,uv)
    if ends>1:g.face(a,m,uv,out=-Z)

def lathe(g,p,axis,m,rings,n=8,ends=1,smooth=True,phase=0,capmat=None,capuv=None):
    axis=V(axis).normalized()
    a=(X if abs(axis.x)<.93 else Y)
    b=axis.cross(a).normalized();a=b.cross(axis)
    sn=[a*cos(phase+j*tau/n)+b*sin(phase+j*tau/n) for j in range(n)]
    uv=[(.5+.493*s.dot(a),.5+.493*s.dot(b)) for s in sn]
    for k,(z,r) in enumerate(rings):
        pts=[V(p)+z*axis+r*s for s in sn]
        if k==0 and ends>1:g.face(pts,m,uv,out=-axis)
        if k:
            for j in range(n):
                d=len(rings)-1
                surf=[(j/n,(k-1)/d),((j+1)/n,(k-1)/d),((j+1)/n,k/d),(j/n,k/d)]
                ns=[sn[j-1],sn[j],sn[j],sn[j-1]] if smooth else None
                g.face([old[j-1],old[j],pts[j],pts[j-1]],m,surf,ns=ns)
        old=pts
    if ends:g.face(pts,m if capmat is None else capmat,capuv or uv,out=axis)
