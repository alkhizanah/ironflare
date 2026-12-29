"""Skid-mounted generator. Dimensions in metres, front towards -Y."""
from pathlib import Path
from math import tau, cos, sin
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parent))
import worksite as ws
from worksite import X, Y, Z, V, face


def loop(c, u, v, w, h, r=0):
    a,b=w/2,h/2
    corners=[(-a,-b),(a,-b),(a,b),(-a,b)] if not r else [
        (-a+r,-b),(a-r,-b),(a,-b+r),(a,b-r),
        (a-r,b),(-a+r,b),(-a,b-r),(-a,-b+r)]
    return [c+x*u+y*v for x,y in corners]


def connect(a,b,mat,normal=None):
    for k in range(len(a)):
        face([a[k-1],a[k],b[k],b[k-1]],mat,normal)


def shell(c,u,v,w,h,d,mat,r=0,closed=False,side=None):
    n=u.cross(v)
    a=loop(c,u,v,w,h,r)
    b=[p-d*n for p in a]
    face(a,mat,n,uv=[(.011+.978*((p-c).dot(u)/w+.5),.011+.978*((p-c).dot(v)/h+.5)) for p in a])
    connect(b,a,side or mat)
    if closed:
        face(b,mat,-n)


def disk(c,u,v,r,mat,sides=6):
    return [c+r*(u*cos(tau*i/sides)+v*sin(tau*i/sides)) for i in range(sides)]


def stud(c,u,v,r=.007):
    a=disk(c,u,v,r,'Zinc',5)
    for i in range(5):
        face([a[i-1],a[i],c+u.cross(v)*(.42*r)],'Zinc')


def body():
    # Folded steel pan, two full-length skids and a distinct yellow sill.
    for side in [-1,1]:
        shell(V((0,side*.412-.003,.132)),X,Y,2.5,.178,.132,'Skid',0,True)
    shell(V((0,-.003,.205)),X,Y,2.466,1.02,.073,'Pan',.022,True)
    shell(V((0,-.003,.388)),X,Y,2.42,.986,.183,'Sill',.019)
    shell(V((0,-.003,1.456)),X,Y,2.35,.869,1.068,'Paint',.042)
    shell(V((0,-.003,1.53)),X,Y,2.404,.975,.08,'Roof',.022,True,side='Edge')
    if tier:
        for sx in [-1,1]:
            for sy in [-1,1]:
                shell(V((sx*1.14,sy*.397-.003,1.45)),X,Y,.089,.087,1.062,'Edge',.009)
        shell(V((0,-.003,1.456)),X,Y,2.41,.98,.016,'Edge',.021)


def roof():
    def turned(x,y,profile,mat,n):
        rings=[disk(V((x,y,z)),X,Y,r,mat,n) for z,r in profile]
        for a,b in zip(rings,rings[1:]):
            connect(a,b,mat)
        face(rings[-1],mat,Z)
    turned(-.75,0,[(1.526,.106),(1.748,.106),(1.768,.136),(1.843,.136),(1.864,.113)],'Pipe',(8,12,16)[tier])
    turned(.75,-.192,[(1.529,.086),(1.578,.086),(1.59,.076)],'Zinc',(8,12,16)[tier])
    if tier:
        for x,y,r in [(-.75,0,.124),(.75,-.192,.098)]:
            turned(x,y,[(1.53,r),(1.542,r)],'Pan',10)
    for x in [-.335,.335]:
        shell(V((x,0,1.714)),X,Y,.077,.079,.184,'Pipe',.006 if tier==2 else 0)
    shell(V((0,0,1.714)),X,Y,.595,.073,.054,'Pan',closed=True)


def grille(o,u,wide):
    n=u.cross(Z)
    w,h,k=(.676,.79,5) if wide else (.626,.646,4)
    depth=.036 if wide else .029
    back=loop(o,u,Z,w,h)
    outer=loop(o+n*depth,u,Z,w,h)
    inner=loop(o+n*depth,u,Z,w-.068,h-.077)
    connect(back,outer,'Pan')
    connect(outer,inner,'Bezel',n)
    connect(inner,loop(o,u,Z,w-.068,h-.077),'Rubber')
    face(back,'Mesh',n)
    # Fold the front edges forward and down to expose a real shadow gap.
    pitch=(h-.052)/k
    for i in range(k):
        root=o+Z*((i-(k-1)/2)*pitch+.036)
        q=root+(.021 if wide else .009)*n
        p=q+(.045 if wide else .045)*n-Z*.062
        l=(w-.079)/2*u
        paint='Lip' if wide else 'Silver'
        face([q-l,q+l,p+l,p-l],paint,n)
        face([p-l,p+l,p+l-.012*Z,p-l-.012*Z],paint,n,uv=[(.02,.94),(.98,.94),(.98,.74),(.02,.74)])
        for end in (l,-l):
            face([q+end,p+end,p+end-.012*Z], 'Pan',end)
        if tier:
            face([q-l,q+l,p+l-.012*Z,p-l-.012*Z],'Pan',-n)
        if tier==2:
            face([q-l,q+l,q+l-.021*n,q-l-.021*n],paint,Z)
    if tier==2:
        for side in [-1,1]:
            for sign in [-1,1]:
                stud(o+n*depth+u*side*(w/2-.017)+sign*Z*(h/2-.018),u,Z,.008)


def door(c,u,outer):
    n=u.cross(Z)
    w=.647 if outer else .673
    face(loop(c,u,Z,w+.023,.924,.021),'Rubber',n)
    shell(c+.016*n,u,Z,w,.901,.017,'DoorB' if outer else 'DoorA',.014)
    u=X
    for offset in [-.33,.33]:
        p=c-(w/2-.005)*u+offset*Z
        shell(p+.036*n,Z.cross(n),Z,.102,.091,.036,'Hinge',.008 if tier==2 else 0,side='Pan')
        if tier==2:
            shell(p+.045*n,Z.cross(n),Z,.016,.095,.009,'Zinc')
    handle=c+(w/2-.059)*u+.032*Z
    shell(handle+.036*n,Z.cross(n),Z,.076,.131,.020,'Catch',.009 if tier==2 else 0)
    shell(handle+.062*n-.029*u+.03*Z,Z.cross(n),Z,.134,.048,.027,'Zinc',.012 if tier else 0)
    if tier:
        stud(handle+.062*n+.03*Z,Z.cross(n),Z,.016)


def controls():
    # All four sides of the instrument box lie inside the right door reveal.
    c=V((.756,-.471,1.158))
    shell(c,X,Z,.457,.317,.018,'Controls',.014,side='Pan')
    shell(c-Z*.061-.005*Y,X,Z,.351,.108,.006,'Display')
    for i,mat in enumerate(['Amber','Green','Ivory']):
        p=c+X*((i-1)*.13)+Z*.067
        shell(p-.019*Y,X,Z,.068,.064,.020,mat,.004 if tier==2 else 0,side='Rubber')
    if tier:
        for i in [-1,1]:
            for j in [-1,1]:
                stud(c+X*i*.205+Z*j*.135,X,Z,.009)


for name in sys.argv[sys.argv.index('--')+1:]:
    tier=ws.reset(name)
    body()
    roof()
    for sign in [-1,1]:
        u=-sign*X
        grille(V((-.718,sign*.437-.003,.909)),u,True)
        grille(V((sign*1.176,-.003,.90)),sign*Y,False)
        for x in [.064,.756]:
            door(V((x,sign*.436-.003,.91)),X if sign==-1 else -X,x>.5)
    controls()

    atlas=json.loads((ws.folder/'map.json').read_text())
    keys=list(ws.mats)
    ws.mats.clear()
    for i,slot in enumerate(ws.slots):
        key,x,y,w,h=atlas[keys[slot]]
        ws.slots[i]=ws.mats.setdefault(key,len(ws.mats))
        ws.corners[i]=[(x+u*w,y+v*h) for u,v in ws.corners[i]]
    ws.export({'Steel':(.62,.32),'Enamel':(.58,)})
