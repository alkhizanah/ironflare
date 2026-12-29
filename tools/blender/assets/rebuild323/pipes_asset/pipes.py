"""Five open-ended concrete pipes, with formed sockets and load-bearing packing."""
from collections import defaultdict
from pathlib import Path
from math import cos,sin,tau,atan2,hypot,sqrt
import json,sys,os
import paint

ROOT=Path.home()/'ssd/ironflare/rebuild323'
TEMP=Path(os.environ['TMPDIR'])/'pipes_asset'
BASE=json.loads((ROOT/'spec.json').read_text())['069']
KEYS=['069','069-medium','069-high']
Q=[(0,0),(1,0),(1,1),(0,1)]


class Bundle:
    def __init__(self,key):
        self.key=key
        self.level=KEYS.index(key)
        self.spec=dict(BASE,cap=(1444,2166,2888)[self.level])
        self.spec['materials']=[(.88,0,['Cast concrete','shell','rim','bore','socket']),
                                (.80,0,['Sawn wood','grain','end','chock'])]
        self.groups=defaultdict(list)

    def pipe(self,i,x,z):
        # Each row bears on the neighbouring cast collars at 60 degrees.
        # The shallow taper on the older spigot produces a 32 mm fall in the
        # upper barrels. Their lips and bell ends then both bear on the stack.
        size=(17,20,24)[self.level]
        phase=(.008,.514,.027,.535,.019)[i]
        start=-1.17+.04*(i%2)
        def point(r,d,theta):
            height=z-(.03*max(0,1-d/2.09) if i>=3 else 0)
            vertical=sin(theta)
            if size==17 and abs(vertical)>.97:
                vertical=1 if vertical>0 else -1
            return (x+r*cos(theta),start+d,height+r*vertical)
        def angle(j):
            if size==17:
                # Distribute thirteen radial vertices over the bearing arcs
                # and four more along the free outside quadrant.
                return tau*(20*j if j<=6 else 120+24*(j-6) if j<=11 else 240+20*(j-11))/360
            a=tau*j/size
            # Align support contacts on every tier even between different
            # radial resolutions. Avoid a gap under a faceted upper barrel.
            for k in (1,2,4,5):
                if j==round(k*size/6):
                    return tau*k/6
            return a
        # Each knot specifies the material and UV range to the next knot.
        profile=[(.447,0,'rim',.12,.77),(.518,0,'rim',.77,.98),
                 (.545,.028,'shell',.012,.855),(.529,2.015,'shell',.855,.90),
                 (.56,2.09,'shell',.90,.995)]
        if self.level:
            profile[-1]=(.56,2.09,'shell',.90,.98)
            profile.append((.56,2.305,'rim',.99,.86))
        profile.extend([(.538 if self.level else .56,2.33,'rim',.86,.31),
                        (.482,2.33,'socket',.995,.78)])
        if self.level==2:
            profile[-1]=(.486,2.33,'socket',.995,.91)
            profile.append((.463,2.307,'socket',.91,.78))
        if self.level:
            profile.append((.463,2.239,'socket',.78,.22))
        profile.append((.422,2.188,'bore',1.,0.))
        for k,(r,d,chart,v0,v1) in enumerate(profile):
            rr,dd=profile[(k+1)%len(profile)][:2]
            scale=hypot(dd-d,rr-r)
            radial,axial=(dd-d)/scale,(r-rr)/scale
            def normal(a):
                return (cos(a)*radial,axial,sin(a)*radial)
            for j in range(size):
                a,b=angle(j),angle(j+1)
                pts=[point(r,d,a),point(rr,dd,a),point(rr,dd,b),point(r,d,b)]
                u0=phase+.46*a/tau
                u1=phase+.46*b/tau
                coords=[(u0,v0),(u0,v1),(u1,v1),(u1,v0)]
                self.groups[f'Rounded | casting {i+1:02}'].append(
                    (pts,chart,coords,[normal(a),normal(a),normal(b),normal(b)]))

    def timber(self):
        # Cross members span all three lower barrels. Wedges meet their
        # lower quadrants at the actual load points of both sleepers.
        for i,y in enumerate((-.75,.75)):
            support=.66-(.545-.016*(y+1.125)/1.987)
            c=(0,.007,.012)[self.level]
            p=[(-.095,0),(.095,0),(.095,support),(-.095,support)]
            if c:
                p=[(-.095+c,0),(.095-c,0),(.095,c),(.095,support-c),(.095-c,support),(-.095+c,support),(-.095,support-c),(-.095,c)]
            a,b=[[(x,y+t,z) for t,z in p] for x in (-1.82,1.82)]
            uv=[(.5+t/.20,z/.15) for t,z in p]
            g=self.groups['Timber | sleepers']
            g.append((a[::-1],'end',uv[::-1],None))
            g.append((b,'end',uv,None))
            for j in range(len(a)):
                g.append(([a[j-1],a[j],b[j],b[j-1]],'grain',[(0,0),(0,1),(1,1),(1,0)],None))
            for s in (-1,1):
                # A 42 degree bearing face and a short flat cut at the toe.
                r=.66-support
                run=.89
                tip=1.12+r*(sqrt(1+run**2)-1)/run
                p=[(tip,support-.001),(1.813,support-.001),(tip+.28/run+.024,support+.28),(tip+.28/run,support+.28)]
                if self.level==2:p[1:2]=[(1.813,support-.001),(1.813,support+.022)]
                if s<0:p.reverse()
                a,b=[[(s*x,t,z) for x,z in p] for t in (y-.087,y+.087)]
                uv=[((x-1.29)/.54,(z-support+.003)/.288) for x,z in p]
                g=self.groups['Timber | chocks']
                g.append((a,'chock',uv,None))
                g.append((b[::-1],'chock',uv[::-1],None))
                for j in range(len(p)):
                    g.append(([a[j],a[j-1],b[j-1],b[j]],'end',Q,None))

    def build(self,charts):
        for i,(x,z) in enumerate([(-1.12,.66),(0,.66),(1.12,.66),(-.56,1.63),(.56,1.63)]):
            self.pipe(i,x,z)
        self.timber()
        count=sum(len(f)-2 for g in self.groups.values() for f,*_ in g)
        print(self.key,count,self.spec['cap'])
        assert count<=self.spec['cap']
        (TEMP/(self.key+'.json')).write_text(json.dumps([self.spec,charts,self.groups]))

if __name__=='__main__':
    charts=paint.generate(TEMP)
    for key in sys.argv[1:] or KEYS:Bundle(key).build(charts)
