"""Construction 068. Interlocking folded steel and three levels of deep waling."""
from collections import defaultdict
from pathlib import Path
from math import cos,sin,tau
import json,sys,os
import paint

ROOT=Path.home()/'ssd/ironflare/rebuild323'
TEMP=Path(os.environ['TMPDIR'])/'pilewall_asset'
BASE=json.loads((ROOT/'spec.json').read_text())['068']
KEYS=['068','068-medium','068-high']
Q=[(0,0),(1,0),(1,1),(0,1)]


class Wall:
    def __init__(self,key):
        self.key=key
        self.level=KEYS.index(key)
        self.spec=dict(BASE,cap=(1060,1590,2120)[self.level])
        self.spec['materials']=[(.69,.32,['Folded steel','pile','rim','clutch']),
                                (.79,.18,['Weathered steel','web','edge','plate','strap','bolt','bracket'])]
        self.groups=defaultdict(list)

    def face(self,region,points,label,tex=Q):
        self.groups[region].append((points,label,tex))

    def section(self,name,profile,x0,x1,label,*,vertical=False,cover=None):
        # Extrude a counterclockwise profile in YZ or XY.
        forms=[[(a,b,t) if vertical else (t,a,b) for a,b in profile] for t in (x0,x1)]
        limits=[(min(col),max(col)) for col in zip(*profile)]
        uv=[tuple((x-a)/(b-a) for x,(a,b) in zip(p,limits)) for p in profile]
        lo,hi=forms
        self.face(name,lo[::-1],label,uv[::-1])
        self.face(name,hi,label,uv)
        for j in range(len(profile)):
            tex=cover.get(j,label) if cover else label
            self.face(name,[lo[j-1],lo[j],hi[j],hi[j-1]],tex,[(0,0),(0,1),(1,1),(1,0)])

    def panels(self):
        path=[]
        for j in range(13):
            # Widths of flat lands and steep oblique returns. Texture U follows
            # developed steel length instead of the frontal projection.
            for t,y,s in [(0,.100,0),(.32,.100,.19),(.5,-.20,.50),(.82,-.20,.69)]:
                path.append((-4+8*(j+t)/13,y,(j+s)/13))
        path.append((4,.10,1))
        for i,((a,b,u),(c,d,v)) in enumerate(zip(path,path[1:])):
            fl=[(a,b,-7.2),(c,d,-7.2),(c,d,.391),(a,b,.391)]
            rear=[(x,y+.02,z) for x,y,z in fl]
            uv=[(u,0),(v,0),(v,1),(u,1)]
            self.face('Piles | excavation',fl,'pile',uv)
            self.face('Piles | retained soil',rear[::-1],'pile',uv[::-1])
            self.face('Piles | cutting shoes',[fl[1],fl[0],rear[0],rear[1]],'rim')
            if i==0:self.face('Piles | end',[fl[3],rear[3],rear[0],fl[0]],'rim')
            if i==51:self.face('Piles | end',[fl[1],rear[1],rear[2],fl[2]],'rim')
        self.section('Top | protective channel',[(-.235,.365),(.12,.365),(.12,.48),(-.235,.48)],-4,4,'edge',cover={0:'web'})
        # Both terminal piles have an exposed rolled interlock. The outer
        # radius is within the joining envelope used by neighbouring modules.
        for s in [-1,1]:
            profile=[(0,.106),(0,-.16),(.041,-.198),(.100,-.198),(.121,-.157),(.093,-.119),(.068,-.144),(.079,-.163),(.044,-.158),(.031,-.124),(.031,.106)]
            profile=[(s*(4-t),y) for t,y in profile]
            if s==1:profile.reverse()
            self.section('Interlock | exposed clutch',profile,-7.2,.37,'clutch',vertical=True)
        for j in range(13):
            x=-4+8*(j+.32)/13
            k=.014
            self.section('Interlock | hooked seam',[(x-k,.088),(x+k,.088),(x+k,.116),(x-k,.116)],-7.2,.371,'clutch',vertical=True)

    def nut(self,x,z,y,r):
        steps=6 if self.level==2 else 4
        corners=[(cos(i*tau/steps+.52),sin(i*tau/steps+.52)) for i in range(steps)]
        uv=[(.5+.49*a,.5+.49*b) for a,b in corners]
        back,top=[[(x+a*r,t,z+b*r) for a,b in corners] for t in (y+.002,y-.028)]
        self.face('Hardware | hexagonal heads',top,'bolt',uv)
        for j in range(steps):
            self.face('Hardware | bolt returns',[back[j-1],back[j],top[j],top[j-1]],'bracket')

    def supports(self):
        for j,z in enumerate([-1.,-3.4,-5.8]):
            # Rolled I profile. Web and lips remain visible at the ends.
            p=[(-.525,-.191),(-.196,-.191),(-.196,-.155),(-.335,-.155),(-.335,.155),
               (-.196,.155),(-.196,.191),(-.525,.191),(-.525,.155),(-.375,.155),(-.375,-.155),(-.525,-.155)]
            self.section('Waling | rolled girder',[(a,z+b) for a,b in p],-4,4,'edge',cover={10:'web',4:'web'})
            for i in (1,5,9,12):
                x=-4+8*(i+.66)/13
                # The bearing block bridges the flange lips and sits against
                # the web. Its tapered seat takes load on the sheet crown.
                self.section('Connection | bearing plate',[(-.564,z-.15),(-.373,z-.15),(-.373,z+.15),(-.564,z+.15)],x-.184,x+.184,'bracket',cover={0:'plate'})
                k=round((x+4)*13/8-.66)
                seat=-4+8*(k+.66)/13
                self.section('Connection | triangular corbel',[(-.485,z-.189),(-.196,z-.49),(-.196,z-.189)],seat-.042,seat+.042,'bracket')
                if self.level:
                    for a in (-.097,.097):
                        for b in (-.077,.077): self.nut(x+a,z+b,-.564,.036)
        for x in (-2.48,1.52):
            p=[(x-.16,-.75),(x+.16,-.75),(x+.16,-.715),(x+.023,-.715),(x+.023,-.558),
               (x+.16,-.558),(x+.16,-.52),(x-.16,-.52),(x-.16,-.558),(x-.023,-.558),(x-.023,-.715),(x-.16,-.715)]
            self.section('Stiffeners | short soldier',p,-3.58,-.84,'edge',vertical=True,cover={1:'strap'})
            if self.level==2:
                # Flush fasteners share the front plane at the placement limit.
                for z in (-1.,-3.4):
                    self.section('Stiffeners | saddle',[(x-.185,-.712),(x+.185,-.712),(x+.185,-.548),(x-.185,-.548)],z-.135,z+.135,'bracket',vertical=True)

    def build(self,charts):
        self.panels()
        self.supports()
        print(self.key,{n:sum(len(p)-2 for p,_,_ in g) for n,g in self.groups.items()})
        count=sum(len(p)-2 for g in self.groups.values() for p,_,_ in g)
        print('Total',count,self.spec['cap'])
        assert count<=self.spec['cap']
        (TEMP/(self.key+'.json')).write_text(json.dumps([self.spec,charts,self.groups]))

if __name__=='__main__':
    charts=paint.generate(TEMP)
    for key in sys.argv[1:] or KEYS:Wall(key).build(charts)
