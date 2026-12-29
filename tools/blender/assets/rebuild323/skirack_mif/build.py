"""Eight through-fingers with worn gable ends, strapped legs and compressed snow."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import tools as m
from tools import V,X,Y,Z,face,cap,rod,tau,cos,sin
from plan import PEGS

def timber(a,b,u,v,wood,e=.009,ends='',tip='end',bevel=0):
    w,h=u.length,v.length
    if e:
        U=e/w;T=e/h
        cross=[(-1+U,-1),(1-U,-1),(1,-1+T),(1,1-T),(1-U,1),(-1+U,1),(-1,1-T),(-1,-1+T)]
    else:cross=[(-1,-1),(1,-1),(1,1),(-1,1)]
    def ring(c,f):return [c+(u*i+v*j)*f for i,j in cross]
    def bridge(p,q,start,end):
        for j in range(len(p)):
            x,y=cross[j-1];r,s=cross[j]
            if abs(x-r)>abs(y-s):v1,v2=(x+1)/2,(r+1)/2
            else:v1,v2=(y+1)/2,(s+1)/2
            if e and j%2==0:v1,v2=(.052,.19) if s<0 else (.81,.948)
            face([p[j-1],p[j],q[j],q[j-1]],wood,[(start,v1),(start,v2),(end,v2),(end,v1)])
    offset=(b-a).normalized()*bevel
    p=ring(a+offset,1);q=ring(b-offset,1)
    bridge(p,q,.01,.99)
    if bevel:
        l=ring(a,1-bevel/max(w,h));r=ring(b,1-bevel/max(w,h))
        bridge(l,p,0,.01);bridge(q,r,.99,1)
        p,q=l,r
    uv=[(.5+i*.497,.5+j*.497) for i,j in cross]
    if 'a' in ends:face(p[::-1],tip,uv[::-1])
    if 'b' in ends:face(q,tip,uv)
def rivet(p,normal,r,t):
    v=normal.cross(Z).normalized();u=v.cross(normal)
    n=(5,7,8)[t]
    for i in range(n):
        face([p+(u*cos(j*tau/n)+v*sin(j*tau/n))*r for j in (i-1,i)]+[p+normal*.009],'zinc',[(0,0),(1,0),(.5,1)])
def joint(x,y,t):
    s=1 if x>0 else -1
    d=1 if y>0 else -1
    center=V((x+s*.056,y,.533))
    normal=X*s
    def patch(p):
        return [p+V((0,.049*a-.014*b*d,.049*b)) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    near=patch(center+normal*.009)
    far=patch(center-normal*.008)
    face(near[::s],'strap')
    for j in range(4):face([far[j-1],far[j],near[j],near[j-1]][::s],'strap')
    rivet(center+normal*.009,normal,.014,t)
    rivet(V((x,d*.3989,.537)),V((0,d,.2958)).normalized(),.014,t)
def patch(x,y,rx,ry,h,count,drift):
    def e(i):
        a=tau*i/count
        dx=rx*cos(a)*(1+(.064 if drift else .143)*sin(a*7))
        dy=ry*sin(a)*(1-.07*cos(a*4))
        return V((x+dx,max(-.57081,min(.57081,y+dy)),-.0059))
    center=V((x,y,h))
    if drift:center+=V((.016,-.054,0))
    for i in range(count):
        a=e(i-1);b=e(i)
        if drift:
            l=[center*.53+q*.47+Z*(h*(.14+.121*sin(j*3))) for j,q in ((i-1,a),(i,b))]
            face([a,b,*l[::-1]],'snow',smooth=True)
            a,b=l
        face([a,b,center],'snow',[(.02,.1),(.98,.1),(.5,.89)],True)
def powder(y,z,w,h,length,count):
    for j in range(count+1):
        f=j/count;x=(2*f-1)*length
        k=.09 if j in (0,count) else .97+.052*sin(j*4)+.043*cos(j*7)
        a=w*(1+.083*sin(3.34*j))
        upper=z+h*min(k,1)
        if not y and j==count//2:upper=1.50915
        sec=[(y-a,z),(y-.73*a,upper-.001),(y+.67*a,upper),(y+.998*a,z)]
        row=[V((x,b,q)) for b,q in sec]
        if j:
            for i in range(3):face([last[i],row[i],row[i+1],last[i+1]],'snow',[((j-1)/count,i/3),(f,i/3),(f,(i+1)/3),((j-1)/count,(i+1)/3)],True)
        last=row
def build(t):
    m.region='comb'
    timber(V((-.99002,0,1.38)),V((.99002,0,1.38)),Y*.12,Z*.08,'shaft',.026,'ab','end',.027)
    for i,x in enumerate(PEGS):
        timber(V((x,-.298,1.343)),V((x,.298,1.343)),-X*.035,Z*.049,'peg'+str(i%2),
               .007 if t else 0,'ab','dark2' if i in (0,3,5,6) else 'dark',.004 if t==2 else 0)
    for s in (-1,1):
        x=.84*s
        m.region='ties'
        timber(V((x,-.358,.533)),V((x,.358,.533)),-X*.051,Z*.047,'rail1',.006 if t else 0)
        timber(V((-.84,.318*s,.528)),V((.84,.318*s,.528)),Y*.041,Z*.046,'rail'+str(int(s==1)),.009)
        for j in (-1,1):
            m.region='legs'
            timber(V((x,j*.51582,-.04308)),V((x,j*.083,1.42)),X*.055,Y*.055,
                   'leg'+str(int(s==1)*2+int(j==1)),.009,'b')
            m.region='hardware'
            joint(x,j*.339,t)
            m.region='contact'
            patch(x,j*.496,.112,.078,.039,(11,15,16)[t],False)
    patch(.820,-.328,.20541,.231,.153,(10,16,18)[t],True)
    m.region='powder'
    powder(0,1.454,.102,.05515,.936,(10,16,18)[t])
    for s in (-1,1):powder(s*.318,.573,.037,.012,.793,(4,7,9)[t])
m.make(build)
