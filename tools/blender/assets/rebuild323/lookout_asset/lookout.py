"""022 · Bolted chestnut trestle, occupied platform and splayed foundations in metres."""
from pathlib import Path
from collections import defaultdict
from math import sin,cos,tau,pi,hypot
from random import Random
import json,os,sys
import numpy as np
import paint

ROOT=Path('/home/siduck/ssd/ironflare/rebuild323')
T=Path(os.environ['TMPDIR'])/'lookout_asset'
BASE=json.loads((ROOT/'spec.json').read_text())['022']
KEYS=['022','022-medium','022-high']
V=np.asarray
QUAD=[(0,0),(1,0),(1,1),(0,1)]
UP=(0,0,1)


class Lookout:
    def __init__(self,key):
        self.key=key
        self.level=KEYS.index(key)
        self.spec=dict(BASE,cap=int(BASE['cap']*(1+self.level*.5)))
        self.r=Random(84)
        self.groups=defaultdict(list)
        self.side=0
        self.origin=(0,0)
        self.group='Foundations'

    def turn(self,p):
        x,y,z=p
        a,b=self.origin
        u,v=((x,y),(-y,x),(-x,-y),(y,-x))[self.side]
        return (float(a+u),float(b+v),float(z))

    def face(self,points,m,uv=None,normal=None):
        if uv is None:
            n=len(points)
            uv=QUAD if n==4 else [(.5+.48*cos(tau*j/n),.5+.48*sin(tau*j/n)) for j in range(n)]
        if normal is not None:
            a,b,c=map(V,points[:3])
            if np.dot(np.cross(b-a,c-a),V(normal))<0:
                points=points[::-1]
                uv=uv[::-1]
        self.groups[self.group].append(([self.turn(pt) for pt in points],m,uv))

    def beam(self,a,b,w,h,m='carrier',ends='',omit=(),top=None):
        # The first local axis is breadth. Keep all cut ends and saw marks
        # perpendicular to the long grain, including the diagonal timbers.
        a,b=V(a,dtype=float),V(b,dtype=float)
        u=b-a
        length=float(np.linalg.norm(u))
        u/=length
        v=np.cross((0,1,0) if abs(u[2])>.987 else UP,u)
        v*=w*.5/np.linalg.norm(v)
        p=np.cross(u,v)*h/w
        section=(-v-p,v-p,v+p,-v+p)
        start=[a+q for q in section]
        stop=[b+q for q in section]
        for j in range(4):
            if j in omit:continue
            l=(j+1)%4
            span=min(.99,max(.102,length/5.25))
            off=self.r.uniform(.002,.998-span)
            if m in ('girt','deck'):off,span=.004,.992
            uv=[(off,0),(off,1),(off+span,1),(off+span,0)]
            if top and j==2:uv=[(0,.62),(0,.82),(1,.82),(1,.62)]
            self.face([start[j],start[l],stop[l],stop[j]],top if j==2 and top else m,uv)
        cut='iron' if m in ('iron','oxide') else 'end'
        if 'a' in ends:self.face(start[::-1],cut)
        if 'b' in ends:self.face(stop,cut)

    def box(self,x,y,z,w,d,h,m,skip='',front=None,top=None):
        a=[(x+i*w/2,y+j*d/2,z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        b=[(u,v,z+h) for u,v,_ in a]
        for i,k in enumerate('frbl'):
            if k in skip:continue
            n=(i+1)%4
            self.face([a[i],a[n],b[n],b[i]],front if not i and front else m)
        if 't' not in skip:self.face(b,top or m)
        if 'd' not in skip:self.face(a[::-1],m)

    @staticmethod
    def reach(z):return 2.4-.54*z/7.55

    def leg(self,s,t):
        self.group='Four battered columns'
        def ring(z):
            q=self.reach(z)
            return [(s*q+i*.143,t*q+j*.143,z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        a,b=ring(.29),ring(7.262)
        for j in range(4):
            l=(j+1)%4
            x=self.r.uniform(.002,.042)
            self.face([a[j],a[l],b[l],b[j]],'leg'+str((s+t+j)%2),[(x,0),(x,1),(.99,1),(.99,0)])
        self.group='Footings'
        self.box(s*2.4,t*2.4,-.01174,.40002,.40002,.336,'stone','d')
        if self.level:
            self.box(s*2.383,t*2.383,.315,.343,.343,.083,'iron','d')
            if not self.level==2:return
            self.side=0 if t<0 else 2
            self.box(-t*s*2.382,-2.520,.376,.193,.055,.249,'iron','b','fishplate')
            self.side=0

    def fastening(self,x,y,z,r,n=6):
        a=[(x+r*cos(tau*j/n),y,z+r*sin(tau*j/n)) for j in range(n)]
        b=[(x+.88*r*cos(tau*j/n),y-.027,z+.88*r*sin(tau*j/n)) for j in range(n)]
        for j in range(n):self.face([a[j-1],a[j],b[j],b[j-1]],'iron')
        self.face(b,'bolt')

    def trestle(self):
        for x in [-1,1]:
            for y in [-1,1]:self.leg(x,y)
        levels=[.57,2.9,5.15,7.24]
        for i in range(4):
            self.side=i
            self.group='Girts and mortises'
            for z in levels[1:-1]:
                a=self.reach(z)
                self.beam((-a-.045,-a,z),(a+.045,-a,z),.19,.268,'girt')
                for s in [-1,1]:
                    if self.level:
                        self.box(s*a,-a-.15,z-.133,.28,.049,.266,'iron','b','fishplate')
                        if self.level==2:self.fastening(s*a,-a-.169,z,.058,6)
                    else:
                        self.face([(s*a+x,-self.reach(z+t)-.149,z+t) for x,t in
                                   [(-.122,-.126),(.122,-.126),(.122,.126),(-.122,.126)]],'fishplate')
                        for t in (-.126,.126):
                            self.face([(s*a+u,-self.reach(z+t)+v,z+t) for u,v in
                                       [(-.122,-.149),(.122,-.149),(.122,-.14),(-.122,-.14)]],'iron',normal=(0,0,t))
            self.group='Three diagonal bays'
            for j,(lo,hi) in enumerate(zip(levels,levels[1:])):
                s=-1 if (i+j)%2 else 1
                left,right=self.reach(lo),self.reach(hi)
                self.beam((s*left,-left,lo),(-s*right,-right,hi),.133,.152,'tie')
            self.group='Paired timber carriers'
            for offset in (-.112,.112):
                a=2.081 if i%2==0 else 1.688
                d=-1.88+offset
                self.beam((-a,d,7.399),(a,d,7.399),.183,.336,'carrier','ab' if i%2==0 else '')
            self.group='Bolted corner shoes'
            for s in [-1,1]:
                self.box(s*1.88,-2.067,7.027,.35,.086,.507,'iron','b','shoe')
                if self.level==2:
                    for h in (7.12,7.436):
                        for dx in (-.092,.092):self.fastening(s*1.88+dx,-2.104,h,.039,5)
            if self.level:
                self.group='Outriggers'
                for x in (-1.51,-.5,.5,1.51):
                    self.beam((x,-2.029,7.454),(x,-2.537,7.454),.168,.21,'carrier','b')
        self.side=0

    def stairs(self):
        # Fixed to the measured three flights, not the reversed elevation in
        # the turnaround. Y+ is the rear of the tower. Treads enter each stringer.
        for j,(z0,z1,sign) in enumerate([(.05,2.9,1),(2.9,5.15,-1),(5.15,7.45,1)]):
            self.group='Flight '+str(j+1)
            y0,y1=-1.35*sign,1.35*sign
            x=-.42 if j!=1 else .42
            for d in (-.38,.38):
                self.beam((x+d,y0,z0),(x+d,y1,z1),.076,.165,'carrier','ab')
            for k in range(10):
                u=(k+.5)/10
                y,z=y0+(y1-y0)*u,z0+(z1-z0)*u
                self.beam((x-.375,y,z+.030),(x+.375,y,z+.030),.257,.060,'fir','ab' if self.level else '')
            self.group='Landings and housing'
            self.beam((-1.,y1,z1-.029),(1.,y1,z1-.029),.598,.098,'fir','ab')
            # A carrying bar under each open return runs right through to the girts.
            if j<2:
                d=self.reach(z1)
                self.beam((-d+.039,y1,z1-.105),(d-.039,y1,z1-.105),.149,.162,'tie')
                for s in (-1,1):
                    self.beam((s*(d-.09),y1,z1-.105),(s*d,sign*d,z1-.061),.139,.14,'carrier')
            else:
                for s in (-1,1):
                    self.beam((s*.881,1.387,7.351),(s*.881,1.777,7.318),.117,.119,'carrier','a')
            if self.level:
                self.group='Inside grab rails'
                x0=x+(-.38 if j!=1 else .38)
                u0,u1=.063,.896 if j<2 else .586
                def pick(t,h):return (x0,y0+(y1-y0)*t,z0+(z1-z0)*t+h)
                for u in (u0,u1):self.beam(pick(u,0),pick(u,.684),.049,.049,'oxide')
                self.beam(pick(u0-.021,.684),pick(u1+.021,.684),.058,.064,'oxide','ab')

    def deck(self):
        self.group='Deck and underside hatch'
        # Seat the top landing in a shallow rebate. The underside panels and trim
        # bound the closed trapdoor over the final stair without capping the frame.
        self.box(0,0,7.556,5.20,5.20,.25,'deck','d','deck','siding')
        for i in range(4):
            self.side=i
            self.group='Oxidised guardrail'
            for x in ((-2.48,-1.24,0,1.24) if i else (-2.48,-1.71,-.692,.692,1.71)):
                self.beam((x,-2.48,7.78),(x,-2.48,9.078),.067,.067,'oxide')
                if self.level==2:self.box(x,-2.48,7.801,.108,.108,.116,'iron','d')
            for z,r in ((8.462,.044),(9.056,.065)):
                self.beam((-2.506,-2.48,z),(2.506,-2.48,z),r,r,'oxide','ab',top='snow' if z>9 else None)
            if self.level:
                self.group='Corner powder'
                # A shallow tongue of snow catches behind the toe trim.
                ring=[(-2.45,-2.44),(-1.73,-2.441),(-1.44,-2.32),
                      (-1.75,-2.15),(-2.133,-2.064),(-2.333,-1.664),(-2.467,-1.9)]
                for j in range(7):
                    self.face([(*ring[j-1],7.798),(*ring[j],7.798),(-2.198,-2.287,7.882)],'snow',
                              [(.15,.74),(.63,.74),(.39,.928)])
        self.side=0
        self.group='Deck and underside hatch'
        for a,b,c,d in [(-2.60,-2.60,-.905,2.60),(.018,-2.60,2.60,2.60),(-.905,-2.60,.018,-1.049),(-.905,1.662,.018,2.60)]:
            self.face([(a,b,7.556),(a,d,7.556),(c,d,7.556),(c,b,7.556)],'siding')
        self.box(-.4435,.306,7.546,.923,2.712,.26,'tie','t')
        for x in (-.935,.047):
            self.beam((x,-1.088,7.541),(x,1.684,7.541),.083,.167,'carrier','a')

    def room(self):
        for i in range(4):
            self.side=i
            self.group='Vertical plank enclosure'
            def panel(a,b,c,d):
                self.face([(a,-1.86,c),(b,-1.86,c),(b,-1.86,d),(a,-1.86,d)],'siding',
                          [(.5+u/3.72,(v-7.8)/3.51) for u,v in [(a,c),(b,c),(b,d),(a,d)]])
            if i:panel(-1.86,1.86,7.8,9.42)
            else:
                panel(-1.86,-.542,7.8,9.42)
                panel(.542,1.86,7.8,9.42)
                panel(-.542,.542,7.8,9.42)
            panel(-1.86,1.86,10.88,11.30)
            last=-1.86
            half=.47 if not i else .49
            for x in ([-1.24,1.24] if not i else [-1.2,0,1.2]):
                self.group='Vertical plank enclosure'
                panel(last,x-half,9.42,10.88)
                last=x+half
                self.group='Deep four-light windows'
                def loop(w,d,y):
                    return [(x+w*u,y,10.15+d*v) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
                a,b,c=loop(half,.73,-1.86),loop(half-.009,.717,-1.976),loop(half-.081,.654,-1.976)
                e=loop(half-.092,.642,-1.801)
                for left,right,m in [(a,b,'carrier'),(b,c,'fir'),(c,e,'tie')]:
                    for j in range(4):
                        self.face([left[j-1],left[j],right[j],right[j-1]],m,[(0,.07),(.28,.07),(.28,.93),(0,.93)])
                self.face(e,'glass'+str((i+int(np.sign(x)))%3))
                if self.level:
                    self.beam((x,-1.849,9.49),(x,-1.849,10.805),.038,.041,'fir')
                    self.beam((x-half+.077,-1.849,10.15),(x+half-.077,-1.849,10.15),.038,.04,'fir')
            self.group='Vertical plank enclosure'
            panel(last,1.86,9.42,10.88)
            self.group='Sill plates and lintels'
            for a,b in ([(-1.96,-.54),(.54,1.96)] if not i else [(-1.96,1.96)]):
                self.beam((a,-1.925,9.343),(b,-1.925,9.343),.204,.161,'fir','ab',top='snow')
            self.beam((-1.99,-1.906,11.151),(1.99,-1.906,11.151),.172,.254,'carrier','ab')
            self.beam((-1.857,-1.857,7.791),(-1.857,-1.857,11.305),.19,.19,'carrier')
        self.side=0
        self.group='Front plank door'
        self.box(0,-1.899,7.811,1.043,.106,2.406,'tie','bd','door')
        for x in [-.56,.56]:self.beam((x,-1.947,7.791),(x,-1.947,10.304),.112,.163,'carrier','b')
        self.beam((-.666,-1.943,10.249),(.666,-1.943,10.249),.19,.139,'fir','ab')
        for z in (8.214,9.014,9.794):self.beam((-.488,-1.984,z),(.488,-1.984,z),.079,.117,'fir','ab')
        self.box(.399,-2.014,8.923,.081,.081,.18,'iron','b','fishplate')
        if self.level:self.box(.342,-2.073,9.015,.158,.068,.052,'oxide','b')
    def roof(self):
        self.group='Eaves and corner rafters'
        self.box(0,0,11.307,4.968,4.968,.131,'carrier')
        n=[4,7,9][self.level]
        m=[4,6,9][self.level]
        for i in range(4):
            self.side=i
            self.group='Eaves and corner rafters'
            for j in range(n):
                x=(j/(n-1)-.5)*4.036
                self.beam((x,-1.836,11.284),(x,-2.425,11.145),.109,.162,'carrier','b')
            self.beam((-2.489,-2.479,11.408),(2.489,-2.479,11.408),.076,.102,'iron','ab')
            self.group='Hipped roof and drifting powder'
            self.face([(-2.49,-2.49,11.437),(2.49,-2.49,11.437),(0,0,12.213)],'iron',
                      [(0,0),(1,0),(.5,1)])
            last=None
            r=Random(228+i)
            for j in range(m+1):
                u=j/m
                taper=0 if j==0 or j==m else 1
                reach=2.45+r.uniform(-.072,.028)*taper
                crest=11.539+r.uniform(-.024,.034)*taper
                p=[((u-.5)*4.90,-reach,11.425),((u-.5)*4.816,-reach+.042,crest),
                   ((u-.5)*2.726,-1.363,11.931+r.uniform(-.017,.018)*taper)]
                if last:
                    for k,(v,t) in enumerate([(0,.073),(.073,.498)]):
                        pts=[last[k],p[k],p[k+1],last[k+1]]
                        self.face(pts,'snow',[(u-1/m,v),(u,v),(u,t),(u-1/m,t)])
                    self.face([last[-1],p[-1],(0,0,12.353)],'snow',[(u-1/m,.498),(u,.498),(.5,1)])
                last=p
        self.side=0
        self.box(0,0,12.305,.292,.292,.105,'oxide','d')
        if self.level:
            for i in range(4):
                self.side=i
                self.beam((-2.448,-2.448,11.482),(-.049,-.049,12.328),.059,.050,'oxide','a')
            self.side=0

    def generate(self,charts):
        self.trestle()
        self.stairs()
        self.deck()
        self.room()
        self.roof()
        count={g:sum(len(p)-2 for p,_,_ in parts) for g,parts in self.groups.items()}
        print(self.key,sum(count.values()),count,flush=True)
        assert sum(count.values())<=self.spec['cap']
        (T/(self.key+'.json')).write_text(json.dumps([self.spec,charts,self.groups]))

if __name__=='__main__':
    T.mkdir(exist_ok=True,parents=True)
    charts=paint.generate(T)
    for key in sys.argv[1:] or KEYS:Lookout(key).generate(charts)
