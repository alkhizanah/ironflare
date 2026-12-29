"""Ironflare portable mixer. Origin and tipped drum axis from construction_site."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from fabricate import *

D=V((0,-.62,.72)).normalized()
C=.82*Z
PBR={'Enamel':(.68,.52),'Paint':(.62,.34),'Strut':(.76,.35),'Steel':(.61,.51),'Roll':(.59,.38),'Race':(.64,.46),'Tread':(.93,0),'Sidewall':(.91,0),'Bowl':(.92,0)}

def spin(md,c,d,points,faces,n,ends=(None,None),phase=0):
    # Each vertex on a circular section has its own analytic revolution normal.
    x,y=basis(d)
    dirs=[x*cos(phase+tau*k/n)+y*sin(phase+tau*k/n) for k in range(n)]
    rings=[[c+d*u+v*r for v in dirs] for u,r in points]
    for j,(m,v,w) in enumerate(faces):
        u,r=points[j]
        z,s=points[j+1]
        ns=[(p*(z-u)-d*(s-r)).normalized() for p in dirs]
        for k in range(n):
            h=(k+1)%n
            md.face([rings[j][k],rings[j][h],rings[j+1][h],rings[j+1][k]],m,
                    [(k/n,v),((k+1)/n,v),((k+1)/n,w),(k/n,w)],
                    [ns[k],ns[h],ns[h],ns[k]])
    for side,mat in zip([0,-1],ends):
        if mat:
            uv=[(.5+.488*r.dot(x),.5+.488*r.dot(y)) for r in dirs]
            md.panel(rings[side],mat,-d if side==0 else d,uv)

def drum(md):
    n=[16,20,28][md.t]
    points=[(-.42,.166)]
    paint=[]
    def to(u,r,m,a,b):
        points.append((u,r));paint.append((m,a,b))
    to(-.285,.363,'Enamel',.001,.193)
    if md.t:to(-.201,.397,'Enamel',.193,.291)
    to(-.091,.415,'Enamel',.291 if md.t else .193,.435)
    to(-.086,.437,'Race',.001,.08)
    to(-.022,.437,'Race',.08,.925)
    to(-.017,.417,'Race',.925,.998)
    to(.059,.412,'Enamel',.545,.62)
    to(.364,.26,'Enamel',.62,.997)
    to(.372,.271,'Roll',.01,.26)
    if md.t:to(.379,.275,'Roll',.26,.44)
    to(.386,.268,'Roll',.44 if md.t else .26,.69)
    to(.382,.251,'Roll',.69,.999)
    to(.057,.393,'Bowl',.998,.605)
    if md.t==2:to(-.17,.385,'Bowl',.605,.343)
    to(-.333,.268,'Bowl',.343 if md.t==2 else .605,.003)
    spin(md,C,D,points,paint,n,('Base','Bowl'))
    # Longitudinal internal paddle catches light falling through the throat.
    for s in ([1] if not md.t else S):
        radial=(.62*s*X+.79*s*D.cross(X)).normalized()
        md.beam(C+D*.16+radial*.264,C-D*.25+radial*.253,.016,.164,'Vane',up=radial)
    print('deck',md.triangles())

def wheel(md,s):
    n=[12,16,20][md.t]
    o=V((.44*s,.32068,.17))
    if md.t==0:
        spin(md,o,s*X,[(-.057,.17),(.042,.17),(.062,.148)],[('Tread',.008,.873),('Tread',.873,.992)],n,('Sidewall','Sidewall'))
        return
    spin(md,o,s*X,[(-.057,.148),(-.045,.17),(.042,.17),(.062,.148)],
         [('Tread',.008,.121),('Tread',.121,.873),('Tread',.873,.992)],n,('Sidewall','Sidewall'))

def housing(md,a,b,y,z,w,h,cut,m):
    pts=[(-w+cut,-h),(w-cut,-h),(w,-h+cut),(w,h-cut),(w-cut,h),(-w+cut,h),(-w,h-cut),(-w,-h+cut)]
    if m=='Bearing' and md.t==0:pts=[(-w,-h),(w,-h),(w,h),(-w,h)]
    ring=lambda x:[(x,y+u,z+v) for u,v in pts]
    lo,hi=ring(a),ring(b)
    for i in range(len(pts)):
        md.face([lo[i-1],lo[i],hi[i],hi[i-1]],'Motor' if i==7 and m=='Motor' else 'Paint',[(0,0),(0,1),(1,1),(1,0)])
    md.panel(lo,'Paint',-X,[(.5+u/(2.01*w),.5+v/(2.01*h)) for u,v in pts])
    md.panel(hi,m,X,[(.5+u/(2.01*w),.5+v/(2.01*h)) for u,v in pts])

def handwheel(md):
    c=V((-.485,0,.75))
    p=[(-.012,.162),(.011,.162),(0,.14),(-.012,.162)]
    if md.t:p=[(-.012,.156),(0,.166),(.012,.156),(.0,.141),(-.012,.156)]
    spin(md,c,X,p,[('Steel',.001,.99)]*(len(p)-1),[14,20,24][md.t])
    for k in range(5):
        d=Z*cos(tau*k/5)+Y*sin(tau*k/5)
        md.beam(c+d*.014,c+d*.151,.018,.021,'Steel',caps=False,up=X)
    md.cyl(c+.048*X,c-.011*X,.031,'Steel',6,flat=True)
    print('rig',md.triangles())

def build(md):
    drum(md)
    for s in S:
        wheel(md,s)
        md.box(.38*s,-.4395,.025,.116,.119,.05,'Foot')
        p=V((s*.411,0,.750))
        for y,z in [(-.451,.031),(.32068,.17)]:
            md.beam((.379*s,y,z),p,.063,.066,'Strut',.004 if md.t==2 else 0,False)
        md.beam((s*.387,-.302,.268),(s*.372,.305,.19),.052,.052,'Strut',caps=False)
        md.cyl(p-.031*s*X,p+.059*s*X,.056,'Steel',6 if not md.t else 8,False)
        if s<0:
            n=6 if not md.t else 8
            md.panel([p+.059*s*X+.056*(Z*cos(k*tau/n)+Y*sin(k*tau/n)) for k in range(n)],'Steel',-X,[(.5+.46*cos(k*tau/n),.5+.46*sin(k*tau/n))for k in range(n)])
    md.beam((-.44,.32068,.17),(.44,.32068,.17),.053,.055,'Steel',caps=False)
    print('foot',md.triangles())
    housing(md,.209,.451,-.021,.332,.144,.132,.035,'Motor')
    housing(md,.435,.473,0,.75,.081,.082,.014,'Bearing')
    md.cyl((.472,0,.75),(.502,0,.75),.057,'Paint',8+md.t*2)
    handwheel(md)
    if md.t:
        md.cyl((-.485,0,.75),(-.502,0,.75),.023,'Race',6,flat=True)
    md.save('Site mixer',PBR)
run('065',build)
