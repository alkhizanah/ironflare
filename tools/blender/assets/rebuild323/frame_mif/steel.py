"""Rolled steel sections and welded deck ribs with lengthwise UV grain."""
import sitekit as m
from sitekit import face,block,lathe,V,X,Y,Z,beam

def rolled(a,b,w,h,key='post',up=Z,ends=False):
    # Extrude a twelve-corner I section. D is longitudinal, U spans each flange.
    a,b=V(a),V(b)
    d=(b-a).normalized()
    u=up.cross(d).normalized()
    v=d.cross(u)
    x,y=.5*w,.5*h
    t=h*.109;k=h*.054
    profile=[(-x,-y),(x,-y),(x,-y+t),(k,-y+t),(k,y-t),(x,y-t),
             (x,y),(-x,y),(-x,y-t),(-k,y-t),(-k,-y+t),(-x,-y+t)]
    start=[a+u*p+v*q for p,q in profile]
    end=[b+u*p+v*q for p,q in profile]
    for i in range(12):
        j=(i+1)%12
        paint=(key,'lip','under','web','under','lip')[i%6]
        if key=='post' and i in (0,3,9):paint='shaft'
        if key in ('metal','yellow'):paint=key
        face([start[i],start[j],end[j],end[i]],paint,[(0,0),(0,1),(1,1),(1,0)])
    if ends:
        uv=[(.5+p/w,.5+q/h) for p,q in profile]
        for row,s in [(start,-1),(end,1)]:
            face(row[::s],key,uv[::s])

def stud(center,h,r,n,paint='bolt',axis=Z):
    lathe(V(center),axis,[(0,r),(h,r)],n,paint,'t',soft=False)
def foot(x,y,width,elev,t):
    block((x,y,elev*.5),(width,width,elev),'pad','u')
    steel=width*.842
    block((x,y,elev+.011),(steel,steel,.022),'strap','u',top='base')
    if t:
        for i in (-1,1):
            for j in (-1,1):
                stud((x+i*steel*.36,y+j*steel*.36,elev+.021),.049,width*.054,(4,4,6)[t])

def corrugation(x0,x1,y0,y1,z,h,n,front=False,back=False,side=False):
    # A folded skin carries across the full span, with open flutes at exposed ends.
    coords=[(0,0)]
    for i in range(n):
        for u,q in ((.16,0),(.262,1),(.756,1),(.846,0)):
            coords.append(((i+u)/n,q))
    coords.append((1,0))
    rows=[[(x0+(x1-x0)*u,y,z-h+q*h) for u,q in coords] for y in (y0,y1)]
    for j in range(1,len(coords)):
        u,v=coords[j-1][0],coords[j][0]
        scale=n/9 if m.ID=='057' else 1;u*=scale;v*=scale
        uv=[(u,0),(v,0),(v,1),(u,1)]
        face([rows[0][j-1],rows[0][j],rows[1][j],rows[1][j-1]],'lower' if z<4 else 'deck',uv)
        for i,flag in enumerate((front,back)):
            if not flag:continue
            l,r=rows[i][j-1],rows[i][j]
            lip=[V(l)-.015*Z,V(r)-.015*Z,r,l]
            face(lip[::-1] if i else lip,'metal',[(0,0),(.08,0),(.08,1),(0,1)])
    if side:
        for k in (0,-1):
            a,b=rows[0][k],rows[1][k]
            face([V(a)-.018*Z,V(b)-.018*Z,b,a][::1 if k==-1 else -1],'metal')
