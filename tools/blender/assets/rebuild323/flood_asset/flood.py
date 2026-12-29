"""#017 / paired cold-weather floodlights. All stations in metres, lens side toward -Y."""
from pathlib import Path
from collections import defaultdict
import os,sys,json
from math import cos,sin,pi,tau
from random import Random
import numpy as np
import paint

ROOT=Path('/home/siduck/ssd/ironflare/rebuild323')
T=Path(os.environ['TMPDIR'])/'flood_asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['017']
KEYS=['017','017-medium','017-high']
X0=-.001015
QUAD=[(0,0),(1,0),(1,1),(0,1)]
def unit(a):
    a=np.asarray(a)
    return a/np.linalg.norm(a)

def radial(n,r=.5):
    return [(.5+r*cos(tau*j/n),.5+r*sin(tau*j/n)) for j in range(n)]

class Tower:
    def __init__(self,key):
        self.key=key
        self.d=KEYS.index(key)
        self.spec=dict(SPEC,cap=int(SPEC['cap']*(1+self.d*.5)))
        self.groups=defaultdict(list)
        self.region='Foundation'
        self.tilt=None

    def coord(self,p):
        x,y,z=p
        if self.tilt is None:return (float(x),float(y),float(z))
        a=.068
        return (self.tilt+x,-.099+y*cos(a)-z*sin(a),5.563+y*sin(a)+z*cos(a))

    def face(self,p,m,uv=None,normal=None):
        if uv is None:uv=QUAD if len(p)==4 else radial(len(p),.494)
        if normal is not None:
            a,b,c=map(np.asarray,p[:3])
            if np.dot(np.cross(b-a,c-a),normal)<0:p,uv=p[::-1],uv[::-1]
        self.groups[self.region].append(([self.coord(q) for q in p],m,uv))

    def box(self,p,q,m,skip='',faces=None):
        x,y,z=p
        u,v,w=q
        a=[(x,y,z),(u,y,z),(u,v,z),(x,v,z)]
        b=[(x,y,w),(u,y,w),(u,v,w),(x,v,w)]
        for j,k in enumerate('frbl'):
            if k in skip:continue
            i=(j+1)%4
            uv=[(0,.25),(1,.25),(1,.415),(0,.415)] if m=='concrete' else None
            self.face([a[j],a[i],b[i],b[j]],(faces or {}).get(k,m),uv)
        if 't' not in skip:self.face(b,m)
        if 'd' not in skip:self.face(a[::-1],m)

    def tube(self,pts,radii,n,m,caps='',tip=None,phase=0):
        pts=np.array(pts)
        up=unit(pts[-1]-pts[0])
        first=unit(np.cross((0,1,0) if abs(up[1])<.93 else (1,0,0),up))
        last=None
        for k,(p,r) in enumerate(zip(pts,radii)):
            axis=unit(pts[min(k+1,len(pts)-1)]-pts[max(k-1,0)])
            v=unit(np.cross(axis,first))
            u=np.cross(v,axis)
            ring=[tuple(p+r*(u*cos(tau*j/n+phase)+v*sin(tau*j/n+phase))) for j in range(n)]
            if last:
                for j in range(n):
                    l=(j+1)%n
                    uv=[(j/n,0),((j+1)/n,0),((j+1)/n,1),(j/n,1)]
                    self.face([last[j],last[l],ring[l],ring[j]],m,uv)
            elif 'a' in caps:self.face(ring[::-1],tip or m)
            last=ring
        if 'b' in caps:self.face(last,tip or m)

    def drift(self,x,y,z,w,h,rise,n,seed):
        r=Random(seed)
        outer,inner=[],[]
        for j in range(n):
            a=tau*j/n
            dx,dy=w*cos(a)*r.uniform(.91,1.03),h*sin(a)*r.uniform(.87,1.06)
            outer.append((x+dx,y+dy,z-.007))
            inner.append((x+dx*.666+w*.036,y+dy*.619,z+rise*r.uniform(.45,.86)))
        peak=(x-w*.102,y+h*.071,z+rise)
        def place(p):self.face(p,'snow',[(.5+(u-x)*.46/w,.5+(v-y)*.46/h) for u,v,_ in p])
        for j in range(n):
            place([outer[j-1],outer[j],inner[j],inner[j-1]])
            place([inner[j-1],inner[j],peak])

    def base(self):
        k=self.d
        self.box((-.64,-.37,0),(.60,.84002,.18),'concrete','d')
        self.region='Power enclosure'
        self.box((.05,.35,.177),(.58,.82,.614),'door','dt',{'r':'latch'})
        self.box((.033,.333,.603),(.594,.836,.638),'bar','d')
        if k:
            self.box((.575,.611,.375),(.603,.738,.418),'zinc','l')
            self.box((.595,.639,.348),(.618,.675,.452),'iron','l')
        self.region='Windblown crust'
        self.drift(-.285,-.028,.18,.365,.34,.137,[6,11,12][k],3)
        self.drift(.32,.585,.636,.259,.24,.111,[7,10,10][k],8)

    def mast(self):
        k=self.d
        self.region='Tapered steel mast'
        def pole(z):
            t=(z-.2)/5.1
            return (-.26+.06*t,.05+.03*t,z)
        self.tube([pole(.223),pole(5.145)],[.15,.091],[10,14,16][k],'mast')
        self.region='Flange and split collars'
        for z,r in [(.276,.207),(2.402,.161),(4.34,.135)]:
            if z<1:
                self.tube([pole(.177),pole(.366)],[r,r],[9,12,12][k],'bar','b','shell')
                if k==2:
                    for i in range(4):
                        x,y=-.26+.177*cos(tau*i/4),.05+.177*sin(tau*i/4)
                        self.tube([(x,y,.362),(x,y,.393)],[.021,.021],5,'iron','b','pivot')
            else:
                self.tube([pole(z-.063),pole(z+.063)],[r,r],[8,10,12][k],'clamp','ab','zinc')
        self.region='Insulated feed'
        bends=[(.136,.404,.616),(-.035,.198,1.083),(-.079,.141,3.20),(-.092,.155,5.159)]
        if k:bends[1:2]=[(.108,.379,.746),(-.017,.212,1.006),(-.037,.20,1.180)]
        else:bends[1:2]=[(-.005,.224,.973),(-.033,.197,1.127)]
        self.tube(bends,[.022]*len(bends),[3,5,6][k],'feed')
        self.region='Crossarm and gussets'
        self.box((-.841,-.163,5.097),(.839,.163,5.193),'bar')
        for side in [-1,1]:
            p=(-.201+side*.064,.064,4.827)
            q=(-.202+side*.427,.005,5.132)
            self.tube([p,q],[.047,.047],4,'zinc',phase=pi/4)

    def fixture(self,s):
        k=self.d
        cx=X0+s*.437
        self.region='Yoke and pivots'
        # Bent strap, with both arms continuously joined underneath the lamp.
        shape=[(-.402,5.185),(.402,5.185),(.402,5.617),(.374,5.617),
               (.374,5.211),(-.374,5.211),(-.374,5.617),(-.402,5.617)]
        a,b=[[(cx+u,y,v) for u,v in shape] for y in (-.153,-.045)]
        for side,reverse in ((a,False),(b,True)):
            for loop in [(0,1,4,5),(1,2,3,4),(5,6,7,0)]:
                p=[side[i] for i in loop]
                self.face(p[::-1] if reverse else p,'zinc')
        for i in range(2,8):self.face([a[i-1],b[i-1],b[i],a[i]],'zinc')
        self.face([a[-1],b[-1],b[0],a[0]],'zinc')
        for t in (-1,1):
            stop=.424605 if t==s else .410
            self.tube([(cx+t*.348,-.099,5.563),(cx+t*stop,-.099,5.563)],
                      [.053,.053],[5,6,8][k],'bar','b','pivot')
        # Each lamp rotates about its transverse pivot, leaving a real gap below.
        self.tilt=cx
        self.region='Cast lamp housings'
        outline=[(-.296,-.301),(.296,-.301),(.354,-.243),(.354,.246),(.306,.294),(-.306,.294),(-.354,.246),(-.354,-.243)]
        a,b=[[(x,y,z) for x,z in outline] for y in (-.232,.215)]
        uv=[(.5+x/.708,.5+z/.602) for x,z in outline]
        self.face(a,'fascia',uv)
        self.face(b[::-1],'radiator',uv[::-1])
        for i in range(8):
            self.face([a[i-1],b[i-1],b[i],a[i]],'shell')
        self.region='Individual folded shades'
        # Nosed and sloping. The front point of the upper sheet controls Y extent.
        y=(-.63024+.099+.284*sin(.068))/cos(.068)
        top=[(-.354,y,.284),(.354,y,.284),(.354,-.205,.298),(-.354,-.205,.298)]
        base=[(x,v,z-.023) for x,v,z in top]
        self.face(top,'iron')
        self.face(base[::-1],'iron')
        for i in [0,1,3]:
            j=(i+1)%4
            self.face([base[i],base[j],top[j],top[i]],'iron')
        if k:
            for t in (-1,1):
                x=.352*t
                p=[(x,y,.263),(x,-.224,.275),(x,-.224,.162)]
                self.face(p,'iron',normal=(t,0,0))
                self.face([(x-.008*t,v,z) for _,v,z in p],'iron',normal=(-t,0,0))
        self.region='Lens, gasket and reflector'
        # A silver roll at the outer perimeter leads back to a glass plane
        # recessed by 53 mm. The reflector lives in the optical UV disc.
        n=[12,16,20][k]
        layers=[(.276,-.225,1),(.264,-.306,.928),(.221,-.253,.776)]
        if k:layers.insert(2,(.229,-.309,.846))
        prev=None
        for radius,depth,q in layers:
            ring=[(radius*cos(tau*j/n),depth,radius*sin(tau*j/n)-.008) for j in range(n)]
            uv=radial(n,.5*q)
            if prev:
                for i in range(n):
                    self.face([prev[i-1],prev[i],ring[i],ring[i-1]],'optic',[prior[i-1],prior[i],uv[i],uv[i-1]])
            prev,prior=ring,uv
        self.face(prev,'optic',prior)
        self.region='Rear cooling assembly'
        if k==2:
            for j in range(-3,4):
                x=j*.079
                # Die-cast triangular fins on the raised channels of the backplate.
                a=[(x-.014,.212,-.188),(x,.252,-.177),(x+.014,.212,-.188)]
                b=[(u,v,.211) for u,v,z in a]
                for i in (0,1):self.face([a[i],b[i],b[i+1],a[i+1]],'rib')
                self.face(a,'bar')
                self.face(b[::-1],'bar')
        self.tilt=None
        if k==0:
            self.tube([(cx,.105,5.361),(cx,.184,5.248),(cx-.155*s,.136,5.16)],[.025,.022,.019],3,'feed')
        if k:
            p=[(cx,.105,5.361),(cx,.181,5.333),(cx-.03*s,.191,5.227),(cx-.152*s,.146,5.15)]
            self.tube(p,[.026,.023,.019,.019],[0,4,5][k],'feed')
            if k==2:self.tube([(cx,.106,5.363),(cx,.165,5.338)],[.053,.051],6,'clamp','b','pivot')

    def cap(self):
        self.region='Continuous snow bridge'
        # Shoulders rise over either housing, with wind scour at the shared seam.
        n=[6,9,12][self.d]
        r=Random(143017)
        last=None
        for j in range(n+1):
            x=(j/n-.5)*1.566+X0
            wave=1-.60*(abs(x)/.784)**8-.44*np.exp(-(x/.135)**2)
            h=.113*wave+r.uniform(-.016,.003)
            z=min(5.97592,5.864+h)
            if j==round(n/4):z=5.97592
            p=[(x,-.383+r.uniform(-.015,.013),5.823+r.uniform(-.004,.003)),
               (x,-.286+r.uniform(-.026,.023),z-.006),
               (x,-.037+r.uniform(-.027,.036),z),
               (x,.114,5.852)]
            if last:
                for i in range(3):
                    poly=[last[i],p[i],p[i+1],last[i+1]]
                    self.face(poly,'snow',[(.5+u*.61,.747+v*1.6) for u,v,w in poly])
                if last[0][0]<.085 and x>-.085:
                    self.face([last[0],last[-1],p[-1],p[0]],'snow')
            if j in (0,n):self.face(p,'snow',normal=(x,0,0))
            last=p

    def generate(self,charts):
        self.base()
        self.mast()
        self.fixture(-1)
        self.fixture(1)
        self.cap()
        count={g:sum(len(p)-2 for p,_,_ in parts) for g,parts in self.groups.items()}
        print(self.key,sum(count.values()),count,flush=True)
        assert sum(count.values())<=self.spec['cap']
        (T/(self.key+'.json')).write_text(json.dumps([self.spec,charts,self.groups]))

if __name__=='__main__':
    T.mkdir(exist_ok=True,parents=True)
    charts=paint.generate(T/'017.jpg')
    for key in sys.argv[1:] or KEYS:Tower(key).generate(charts)
