"""Six hollow-core planks with three open channels per plank and seated eyes."""
from collections import defaultdict
from pathlib import Path
from math import cos,sin,tau,pi,atan2
import json,sys,os
import paint

ROOT=Path.home()/'ssd/ironflare/rebuild323'
TEMP=Path(os.environ['TMPDIR'])/'precast_asset'
BASE=json.loads((ROOT/'spec.json').read_text())['070']
KEYS=['070','070-medium','070-high']
Q=[(0,0),(1,0),(1,1),(0,1)]


class Stack:
    def __init__(self,key):
        self.key=key
        self.level=KEYS.index(key)
        self.spec=dict(BASE,cap=(564,846,1128)[self.level])
        self.spec['materials']=[
            (.88,0,['Formed concrete','topA','topB','face','underside','bore','pocket']),
            (.90,0,['Sawn aggregate','cut0','cut1','cut2','cut3']),
            (.78,0,['Sawn timber','grain','end']),
            (.61,.48,['Bent steel','eye'])]
        self.spec['pockets']=[]
        self.groups=defaultdict(list)

    def face(self,name,p,label,uv=Q):
        self.groups[name].append((p,label,uv))

    def eye(self,x,y,z):
        # A tapered rebate is cast in the top of the slab, with sufficient
        # cover above the central channel. Both bar ends penetrate its floor.
        n=(6,8,12)[self.level]
        offset=.092
        arc=[(-1 if j<n//2 else 1,pi/2+pi*(j%(n//2))/(n//2-1)+(pi if j>=n//2 else 0)) for j in range(n)]
        def ring(r,h):
            return [(x+s*offset+r*cos(a),y+r*sin(a),h) for s,a in arc]
        outer=ring(.058,z)
        inner=ring(.045,z-.019)
        uv=[(.5+(u-x)/.3,.5+(v-y)/.116) for u,v,w in inner]
        self.face('Lifting | pocket floors',inner,'pocket',uv)
        for j in range(n):
            self.face('Lifting | chamfered recess',[outer[j],outer[j-1],inner[j-1],inner[j]],'face')
        m=(3,4,7)[self.level]
        angle=atan2(.084,.058)
        path=[(-.103,z-.027,angle),(-.043,.83431,angle*.5),(.043,.83431,-angle*.5),(.103,z-.027,-angle)]
        # The round centre lies just below the prescribed maximum. Account
        # for the tilted end sections so every tier shares the same silhouette.
        def section(u,h,t):
            return [(x+u-.012*sin(t)*cos(k*tau/m),y-.012*sin(k*tau/m),h+.012*cos(k*tau/m)) for k in range(m)]
        bands=[section(*p) for p in path]
        for j in range(3):
            a,b=bands[j:j+2]
            for k in range(m):
                self.face('Rounded | lifting irons',[a[k-1],a[k],b[k],b[k-1]],'eye')
        return outer

    def plank(self,tier,row,a,b,y,z):
        outline=[(-.345,0),(.345,0),(.36,.015),(.36,.165),(.345,.18),(-.345,.18),(-.36,.165),(-.36,.015)]
        left,right=[[(x,y+v,z+h) for v,h in outline] for x in (a,b)]
        # Alpha-cut cement faces leave uninterrupted round openings in front
        # of the through-channels. The UV mask is shared by all three tiers.
        for end,points in enumerate((left[::-1],right)):
            uv=[(.5+(v-y)/.72,(h-z)/.18) for _,v,h in points]
            if tier==1:uv=[(1-u,v) for u,v in uv]
            self.face('Cast | saw-cut ends',points,'cut'+str((tier+row)%2+2*end),uv)
        for k in range(8):
            p=[left[k-1],left[k],right[k],right[k-1]]
            if k==5 and tier==2:
                rings=[self.eye(x,y,z+.18) for x in (a+.5,b-.5)]
                self.spec['pockets'].append(('topB' if row else 'topA',a,b,y,z+.18,rings))
                continue
            label='underside' if k==1 else 'topA' if k==5 else 'face'
            v=(tier+3*row+.015)/6
            uv=[(0,v),(0,v+.16),(1,v+.16),(1,v)]
            if k in (1,5):uv=[(0,0),(0,1),(1,1),(1,0)]
            self.face('Cast | chamfered body',p,label,uv)
        # Inner walls run the full length. The clear diameter of the inner
        # polygons always exceeds the aperture, even at the coarsest tier.
        n=(4,8,12)[self.level]
        r=.0595/cos(pi/n)
        for offset in (-.21,0,.21):
            aa,bb=[[(x,y+offset+r*cos((j+.5)*tau/n),z+.09+r*sin((j+.5)*tau/n)) for j in range(n)] for x in (a,b)]
            for j in range(n):
                self.face('Rounded | hollow cores',[aa[j],aa[j-1],bb[j-1],bb[j]],'bore',
                          [(0,(j+1)/n),(0,j/n),(1,j/n),(1,(j+1)/n)])

    def batten(self,start,stop,y0,y1,z,extra=False):
        c=(0,.006,.009)[self.level]
        if extra or z==0:c=0
        p=[(start,z),(stop,z),(stop,z+.08),(start,z+.08)]
        if c:p=[(start+c,z),(stop-c,z),(stop,z+c),(stop,z+.08-c),(stop-c,z+.08),(start+c,z+.08),(start,z+.08-c),(start,z+c)]
        a,b=[[(x,y,h) for x,h in p] for y in (y0,y1)]
        uv=[((x-start)/(stop-start),(h-z)/.08) for x,h in p]
        self.face('Packing | sawn ends',a,'end',uv)
        self.face('Packing | sawn ends',b[::-1],'end',uv[::-1])
        for k in range(len(p)):
            self.face('Packing | sleepers',[a[k],a[k-1],b[k-1],b[k]],'grain',[(0,0),(0,1),(1,1),(1,0)])

    def build(self,charts):
        for i,(a,ends) in enumerate([(-2.004,(2.004,2.004)),(-1.88,(2.004,2.004)),(-2.004,(1.,1.90))]):
            for row,b in enumerate(ends):
                self.plank(i,row,a,b,(-.38,.38)[row],.08+.26*i)
            for x in (-1.325,1.325):
                self.batten(x-.125,x+.125,-.72,.72,.26*i)
        # Support the shortened front plank with a bearing block joined
        # to the right interlayer sleeper, leaving the original step visible.
        self.batten(.833,1.20,-.678,-.074,.52,True)
        count=sum(len(f)-2 for g in self.groups.values() for f,*_ in g)
        count+=sum(2+sum(len(r)+2 for r in rings) for *_,rings in self.spec['pockets'])
        print(self.key,count,self.spec['cap'])
        assert count<=self.spec['cap']
        (TEMP/(self.key+'.json')).write_text(json.dumps([self.spec,charts,self.groups]))

if __name__=='__main__':
    charts=paint.generate(TEMP)
    for key in sys.argv[1:] or KEYS:Stack(key).build(charts)
