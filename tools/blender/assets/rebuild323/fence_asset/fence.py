"""014 · freestanding Alpine snow fence. Dimensions in metres from the original fixture."""
from collections import defaultdict
from math import cos,sin,tau,hypot,exp
from random import Random
from pathlib import Path
import json,os,sys
import numpy as np
import paint

ROOT=Path('/home/siduck/ssd/ironflare/rebuild323')
T=Path(os.environ['TMPDIR'])/'fence_asset'
BASE=json.loads((ROOT/'spec.json').read_text())['014']
KEYS=['014','014-medium','014-high']
S=.24
L=hypot(1,S)
def lean(x,d,z):
    """Fence coordinates. d follows the normal from the end-post centre toward the back."""
    return (x,-.020+S*z+d/L,z-S*d/L)

def section(w,h,r,sides=8):
    x,y=w/2,h/2
    if sides==4:return [(-x,-y),(x,-y),(x,y),(-x,y)]
    a=[(-x+r,-y),(x-r,-y),(x,-y+r)]
    if sides==8:a.extend([(x,y-r),(x-r,y),(-x+r,y),(-x,y-r)])
    else:a.extend([(x,y),(-x,y)])
    return a+[(-x,-y+r)]

def unit(p):
    a=np.array(p)
    return a/np.linalg.norm(a)

class Fence:
    def __init__(self,key):
        self.key=key
        self.level=KEYS.index(key)
        self.spec=dict(BASE,cap=int(BASE['cap']*(1+self.level*.5)))
        self.groups=defaultdict(list)
        self.group='Frame'

    def face(self,p,m,t,normal=None):
        if normal is not None:
            a,b,c=map(np.array,p[:3])
            if np.dot(np.cross(b-a,c-a),normal)<0:
                p,t=p[::-1],t[::-1]
        self.groups[self.group].append((p,m,t))

    def timber(self,i,x,w,h,d,top,lower,r,sides):
        self.group='Split spruce pickets' if i<11 else 'End posts' if i<13 else 'Kickstand legs'
        outline=section(w,h,r,sides)
        a,b=[],[]
        for u,v in outline:
            if i<13:
                q=lean(x+u,d+v,lower)
                if i>=11:q=(q[0],q[1],-.01241)
                a.append(q)
                b.append(lean(x+u,d+v,top+u*.051*sin(i*17)))
            else:
                # Each leg is cut flush with the ground. The upper bevel seats on
                # the back plane of the upright over the final 23 mm at the toe.
                a.append((x+u,.658+v,-.01241))
                b.append((x+u,.345+v,1.205-.32*v))
        for j,(u,v) in enumerate(outline):
            k=(j+1)%len(a)
            p,q=outline[k]
            if abs(u-p)>=abs(v-q):
                left,right=u/w+.5,p/w+.5
            else:
                left,right=.5+.442*v/h,.5+.442*q/h
            self.face([a[j],a[k],b[k],b[j]],'board'+str(i),[(left,0),(right,0),(right,1),(left,1)])
        uv=[(.5+u/w,.5+v/h) for u,v in outline]
        material='end0' if i<13 else 'end2'
        self.face(b,material,uv)
        if i<11:self.face(a[::-1],material,uv[::-1])

    def pin(self,c,axis,r,n,small=False):
        self.group='Clench nails' if small else 'Pivot bolts and washers'
        c=np.array(c)
        axis=unit(axis)
        side=unit(np.cross((0,0,1),axis))
        up=np.cross(axis,side)
        angles=[tau*(i+.5)/n for i in range(n)]
        disc=[cos(t)*side+sin(t)*up for t in angles]
        def ring(rho,l):
            return [tuple(c+r*(l*axis+rho*p)) for p in disc]
        def mapping(rho):
            return [(.5+.497*rho*cos(t),.5+.497*rho*sin(t)) for t in angles]
        if small:
            a=ring(1,-.023)
            tip=tuple(c+axis*(r*.489))
            uv=mapping(1)
            for i in range(n):self.face([a[i-1],a[i],tip],'nail',[uv[i-1],uv[i],(.5,.5)])
            return
        a=ring(1,-.055)
        b=ring(1,.205)
        for i in range(n):self.face([a[i-1],a[i],b[i],b[i-1]],'edge',[(0,0),(1,0),(1,1),(0,1)])
        self.face(b,'washer',mapping(1))
        if self.level:
            n=6
            cap=[tuple(c+r*(.568*(cos(t)*side+sin(t)*up)+.184*axis)) for t in (tau*i/n for i in range(n))]
            top=[tuple(c+r*(.483*(cos(t)*side+sin(t)*up)+.509*axis)) for t in (tau*i/n for i in range(n))]
            for i in range(n):self.face([cap[i-1],cap[i],top[i],top[i-1]],'edge',[(0,0),(1,0),(1,1),(0,1)])
            self.face(top,'washer',[(.5+.245*cos(tau*i/n),.5+.245*sin(tau*i/n)) for i in range(n)])

    def rail(self,j,z):
        self.group='Honey cross rails'
        outline=section(.062,.130,.006)
        a,b=[ [lean(x,-.0905+d,z+v/L) for d,v in outline] for x in (-1.00121,1.00121)]
        for k,(d,v) in enumerate(outline):
            l=(k+1)%len(a)
            e,t=outline[l]
            if abs(t-v)>=abs(e-d):
                y0,y1=.5+v/.13,.5+t/.13
            else:
                y0,y1=.5+d/.066,.5+e/.066
            self.face([a[k],a[l],b[l],b[k]],'rail'+str(j),[(0,y0),(0,y1),(1,y1),(1,y0)])
        uv=[(.5+d/.062,.5+v/.13) for d,v in outline]
        self.face(b,'end1',uv)
        self.face(a[::-1],'end1',uv[::-1])
        for x in (-.93,.93):self.pin(lean(x,-.1215,z),(0,-1,S),.024,[7,8,10][self.level])
        if self.level==2:
            for i in range(11):
                x,dz=paint.tack(i,j)
                self.pin(lean(x,-.1215,z+dz/L),(0,-1,S),.0101,5,True)

    def ledge(self,j,z):
        self.group='Snow on upper rail' if j else 'Snow on lower rail'
        # Vary the thickness continuously. The underside is buried in the rail.
        n=[15,18,21][self.level]
        r=Random(1471+j)
        last=None
        for i in range(n+1):
            u=i/n
            x=(u-.5)*1.973+(0 if i in (0,n) else r.uniform(-.020,.020))
            h=.040+.005*sin(x*23+j*5)+r.uniform(-.013,.013)
            if i in (0,n):h*=.35
            lip=r.uniform(-.010,.007)
            profile=[(-.118+lip*.34,.057),(-.123+lip,.066+h*.74),(-.083,.066+h),(-.048,.059)]
            if self.level==2:profile.insert(2,(-.105,.067+h))
            now=[lean(x+(.010*r.uniform(-1,1) if i not in (0,n) else 0),d,z+v/L) for d,v in profile]
            m=len(now)-1
            if last:
                for k in range(m):
                    self.face([last[k],now[k],now[k+1],last[k+1]],'snow',
                              [((i-1)/n,k/m),(u,k/m),(u,(k+1)/m),((i-1)/n,(k+1)/m)])
            if i in (0,n):
                self.face(now,'snow',[(.5+.46*cos(tau*t/(m+1)),.5+.46*sin(tau*t/(m+1))) for t in range(m+1)],(x,0,0))
            last=now

    def windrow(self):
        # Off-centre compacted crest, a short rear fall and a longer windward tongue.
        self.group='Ground drift'
        n,m=[(14,6),(17,7),(20,7)][self.level]
        rows=[]
        r=Random(176)
        for i in range(n+1):
            x=(i/n-.5)*1.87
            if i not in (0,n):x+=r.uniform(-.024,.024)
            g=exp(-((x+.167)/.52)**2)
            foot=.072+.445*exp(-((x+.005)/.587)**2)+.057*g+.021*sin(14*x)+r.uniform(-.024,.024)
            if i==n//2:foot=.59288
            else:foot=min(foot,.562)
            h=(.046+.225*g+.040*exp(-((x-.361)/.31)**2)+r.uniform(-.018,.018))
            reach=.083+.155*g+r.uniform(-.014,.020)
            crown=-.031+.034*sin(x*9)+r.uniform(-.011,.011)
            row=[]
            for k in range(m+1):
                if k<=m-2:
                    v=k/(m-2)
                    y=crown*v-foot*(1-v)
                    z=h*(.986*v**1.26+.025*sin(3.14*v))
                else:
                    v=(k-(m-2))/2
                    y=crown*(1-v)+reach*v
                    z=h*(1-v**1.63)
                xx=x
                if k not in (0,m):
                    y+=r.uniform(-.014,.014)
                    z+=r.uniform(-.014,.014)
                    xx+=r.uniform(-.028,.028)
                if k in (0,m) or i in (0,n):z=-.0095
                row.append((xx,y,z))
            rows.append(row)
        for i in range(n):
            for j in range(m):
                poly=[rows[i][j],rows[i+1][j],rows[i+1][j+1],rows[i][j+1]]
                uv=[(.505+.49*x,.688+.96*y) for x,y,z in poly]
                self.face(poly,'snow',uv)

    def generate(self,charts):
        for i,x in enumerate(paint.stations):
            self.timber(i,x,.092,.035,-.0421,paint.tops[i],.089,.004,[4,6,8][self.level])
        for i,x in enumerate((-.93,.93)):
            self.timber(11+i,x,.124,.120,0,1.606671-(.021*i),0,.008,8)
            self.timber(13+i,x,.083,.080,0,0,0,.005,[4,8,8][self.level])
            q=(1.14-(-.01241))/(1.205-.32*.04+.01241)
            self.pin((x,.698+(.385-.698)*q,1.14),(0,1,.260),.026,[7,8,10][self.level])
        for j,z in enumerate(paint.levels):
            self.rail(j,z)
            self.ledge(j,z)
        self.windrow()
        count={g:sum(len(p)-2 for p,_,_ in parts) for g,parts in self.groups.items()}
        print(self.key,sum(count.values()),count,flush=True)
        assert sum(count.values())<=self.spec['cap']
        (T/(self.key+'.json')).write_text(json.dumps([self.spec,charts,self.groups]))

if __name__=='__main__':
    T.mkdir(exist_ok=True,parents=True)
    charts=paint.generate(T/'014.jpg')
    for key in sys.argv[1:] or KEYS:Fence(key).generate(charts)
