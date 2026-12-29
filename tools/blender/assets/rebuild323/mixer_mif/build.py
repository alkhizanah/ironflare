"""Portable concrete mixer. Dimensions in metres, construction-kit origin."""
from pathlib import Path
from math import pi,tau,sin,cos,radians
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cabins_mif'))
import geometry as g
from geometry import face,box,V
M={'Bowl':(.62,.25,.08),'Plate':(.57,.2,.16),'Bore':(.93,0,.14),'Frame':(.62,.32,.2),
   'Band':(.58,.46,.21),'Rubber':(.88,0,.14),'Wheel':(.73,.11,.19),
   'Cooling':(.57,.22,.09),'Ochre':(.57,.21,.08)}
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
D=V((0,-sin(radians(40)),cos(radians(40))))
R=D.cross(X)
mouth=.416
origin=V((0,.023,1.28758-mouth*D.z-.263*R.z))
def spin(c,a,n,profile,segments,start=None,end=None,u=1):
    c=V(c);a=V(a).normalized()
    e=Y if abs(a.x)>.5 else X;f=a.cross(e)
    radial=[e*cos(tau*i/n)+f*sin(tau*i/n) for i in range(n)]
    def ring(p):
        z,r,angle=p
        return [c+a*z+w*r for w in radial],[a*sin(radians(angle))+w*cos(radians(angle)) for w in radial]
    def lid(p,m,rev):
        xy=[(.5+.498*cos(tau*i/n),.5+.498*sin(tau*i/n)) for i in range(n)]
        face(p[::-1] if rev else p,m,xy[::-1] if rev else xy)
    p,norm=ring(profile[0])
    if start:lid(p,start,True)
    for coords,(m,b,t) in zip(profile[1:],segments,strict=True):
        q,other=ring(coords)
        repeat=8 if m=='Band' and a.z>.5 else u
        for i in range(n):
            j=(i+1)%n
            face((p[i],p[j],q[j],q[i]),m,[(i*repeat/n,b),((i+1)*repeat/n,b),((i+1)*repeat/n,t),(i*repeat/n,t)],[norm[i],norm[j],other[j],other[i]])
        p,norm=q,other
    if end:lid(p,end,False)
def girder(a,b,w,d,m='Frame',ends=False):
    a,b=V(a),V(b)
    v=(b-a).normalized()
    j=(Y if abs(v.x)>.93 else X)
    u=v.cross(j).normalized();t=u.cross(v)
    p=[a+t*(i*w/2)+u*(j*d/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for i in range(4):
        k=(i+1)%4
        face([p[i],p[k],p[k]+b-a,p[i]+b-a],m,[(0,0),(0,1),(1,1),(1,0)])
    if ends:face(p[::-1],m);face([v+b-a for v in p],m)
def drum(level):
    g.section='Spun drum'
    n=(16,24,32)[level]
    p=[(-.371,.163,-67),(-.207,.363,-30),(-.048,.391,-6),(-.036,.414,-27),(.029,.414,24),(.04,.394,19),(.392,.257 if not level else .25,21),(.402,.263,0),(.416,.263,64),(.415,.242 if not level else .245,133),(.019,.374,194),(-.30,.244,158)]
    s=[('Bowl',.008,.246),('Bowl',.246,.43),('Band',.02,.14),('Band',.14,.91),('Band',.91,.99),('Bowl',.5,.994),('Ochre',.76,.87),('Band',.08,.67),('Band',.67,.98),('Bore',.993,.35),('Bore',.35,.02)]
    if level:
        p.insert(1,(-.299,.276,-51));s[:1]=[('Bowl',.008,.127),('Bowl',.127,.246)]
        p.insert(-2,(.398,.24,194));s[-2:-1]=[('Bore',.997,.946),('Bore',.946,.35)]
    spin(origin,D,n,p,s,'Plate','Bore')
    # Helical lift blade enters the wall of the bowl along its outer edge.
    for sign in (-1,1):
        tip=origin+D*.32+X*(sign*.269)+R*.029
        foot=origin-D*.19+X*(sign*.302)-R*.129
        face([tip,foot,foot-X*.139*sign+R*.119,tip-X*.102*sign+R*.057],'Band')
def chassis(level):
    g.section='Frame'
    for side in (-1,1):
        top=(side*.414,.02,.791)
        girder((side*.38,-.437,.024),top,.062,.075)
        girder((side*.37,.33,.15),top,.061,.073)
        girder((side*.386,-.304,.26),(side*.373,.328,.166),.046,.048)
        box((side*.38,-.4395,.024),(.12,.119,.048),'Rubber',mats={'t':'Frame'})
        box((side*.418,.023,.791),(.058,.147,.15),'Ochre' if side>0 else 'Frame','r' if side<0 else 'l')
    girder((-.43,.329,.166),(.43,.329,.166),.05,.052)
    for side in (-1,1):
        g.section='Transport wheels'
        r=.16168
        profile=[(.384,.137,-65),(.399,r,-12),(.486,r,12),(.502,.137,66)]
        m=[('Rubber',.015,.15),('Rubber',.15,.85),('Rubber',.85,.991)]
        spin((0,.329,r),side*X,(12,16,20)[level],profile,m,'Wheel','Wheel',4)
    g.section='Motor'
    c=V((.314,-.023,.351))
    # Folded cabinet, clipped bottom corners and two banks of cooling slots.
    yz=[(-.121,-.142),(.121,-.142),(.15,-.11),(.15,.11),(.121,.142),(-.121,.142),(-.15,.11),(-.15,-.11)]
    a=[c+V((-.129,y,z)) for y,z in yz];b=[v+X*.258 for v in a]
    uv=[(.5+y/.314,.5+z/.3) for y,z in yz]
    face(a[::-1],'Ochre',uv[::-1]);face(b,'Cooling',uv)
    for i in range(8):
        j=(i+1)%8
        face([a[i],a[j],b[j],b[i]],'Cooling' if i==6 else 'Ochre',[(0,0),(0,1),(1,1),(1,0)])
    if level==2:
        for i in range(5):
            box((.445,-.023,.28+i*.036),(.009,.164,.008),'Ochre','l')
def controls(level):
    g.section='Pivot and handwheel'
    c=V((0,.023,.791))
    spin(c,X,(8,12,16)[level],[(.427,.065,-3),(.491,.065,8),(.5,.052,57)],[('Ochre',.01,.8),('Ochre',.8,.98)],None,'Plate')
    spin(c,-X,(6,10,12)[level],[(.429,.04,0),(.502,.04,0)],[('Band',0,1)],None,'Wheel')
    n=(14,18,22)[level]
    section=(3,4,5)[level]
    p=[]
    for i in range(section+1):
        ang=tau*i/section
        p.append((.482+.013*sin(ang),.151+.013*cos(ang),360*i/section))
    spin(c,-X,n,p,[('Frame',i/section,(i+1)/section) for i in range(section)],u=3)
    for i in range(5):
        a=tau*i/5+pi/2
        center=c-.482*X
        girder(center,center+(Y*cos(a)+Z*sin(a))*.151,.015,.021)
def build(level):
    drum(level);chassis(level);controls(level)
g.make('065',M,build)
