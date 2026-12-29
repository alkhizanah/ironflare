"""Construction stock profiles. Cross sections are in metres."""
from math import sin,cos,tau
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'genset_mif'))
import worksite as ws
from worksite import V,X,Y,Z,face


def rings(a,b,r,count,phase=0):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    u=Y if abs(axis.x)>.85 else X
    v=axis.cross(u).normalized()
    u=v.cross(axis)
    points=[r*(cos(tau*j/count+phase)*u+sin(tau*j/count+phase)*v) for j in range(count)]
    return [a+p for p in points],[b+p for p in points]


def tube(a,b,r,count,mat,caps=(False,False),uv=(0,0,1,1),flat=False):
    p,q=rings(a,b,r,count)
    x,y,w,h=uv
    for j in range(count):
        s=y+h*j/count
        t=y+h*(j+1)/count
        face([p[j-1],p[j],q[j],q[j-1]],mat,uv=[(x,s),(x,t),(x+w,t),(x+w,s)],smooth=not flat)
    axis=V(b)-V(a)
    if caps[0]:face(p,mat,-axis)
    if caps[1]:face(q,mat,axis)


def box(c,size,mat,ends=None,drop='',sideuv=None):
    c=V(c)
    u,v,w=[axis*s/2 for axis,s in zip((X,Y,Z),size)]
    for i,(a,b,n) in enumerate([(v,w,u),(u,w,v),(u,v,w)]):
        for sign in (-1,1):
            if 'xXyYzZ'[2*i+int(sign>0)] in drop:continue
            centre=c+sign*n
            grid=[(0,0),(1,0),(1,1),(0,1)]
            vertices=[centre+(2*x-1)*a+(2*y-1)*b for x,y in grid]
            if sideuv and i:
                x,y,h,k=sideuv
                grid=[(x+h*s,y+k*t) for s,t in grid]
            face(vertices,(ends or mat) if not i else mat,sign*n,grid)
