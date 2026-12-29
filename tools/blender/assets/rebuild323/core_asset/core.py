"""052 | Two concrete lifts. The face triangulation follows the socket rims."""
from collections import defaultdict
from pathlib import Path
import json,os,sys
from math import cos,sin,tau,pi
import paint

T=Path(os.environ['TMPDIR'])/'core_asset'
ROOT=Path.home()/'ssd/ironflare/rebuild323'
BASE=json.loads((ROOT/'spec.json').read_text())['052']
KEYS=['052','052-medium','052-high']
Q=[(0,0),(1,0),(1,1),(0,1)]
CORNERS=[(-1,-1),(1,-1),(1,1),(-1,1)]


class Formwork:
    def __init__(self,key):
        self.key=key
        self.level=KEYS.index(key)
        self.groups=defaultdict(list)
        self.spec=dict(BASE,cap=(652,978,1304)[self.level])
        self.spec['materials']=[(.895,0,['Formed cement']),(.70,.21,['Oxide','iron','cut','anchor'])]
        self.spec['perforations']=[]

    def casting(self,side):
        front=side==-1
        label='front' if front else 'rear'
        # Continuous UVs cross the walls, rims and irregular outlines. Every
        # tie pierces the outer plane and terminates in the same mass of concrete.
        n=(6,6,8)[self.level]
        holes=[]
        def uv(x,z):
            return ((2+x)/4,z/6.4)
        def face(points,material=label,coords=None):
            if not coords:
                coords=[uv(x,z) for x,y,z in points]
            if not front:
                points=points[::-1]
                coords=coords[::-1]
            self.groups['Sockets | '+label].append((points,material,coords))
        for x,z in paint.TIES:
            def ring(r,depth):
                return [(x+r*cos(tau*i/n),side*(.15-depth),z+r*sin(tau*i/n)) for i in range(n)]
            outer=ring(.054,0)
            holes.append(outer)
            if self.level==0:
                for j in range(n):
                    face([outer[j-1],outer[j],(x,.114*side,z)])
            else:
                inner=ring(.038,.031)
                for j in range(n):
                    face([outer[j-1],outer[j],inner[j],inner[j-1]])
                face(inner)
        self.spec['perforations'].append((label,side,holes))
        for x in [-1.498,0,1.498]:
            p,q=[[(x+.14*a,side*y,3.11+.09*b) for a,b in CORNERS] for y in (.149,.158)]
            face(q,'anchor',Q)
            for j in range(4):
                if self.level==0 and j==1:
                    continue
                face([p[j-1],p[j],q[j],q[j-1]],'iron',Q)

    def returns(self):
        for a,b,name in [((-2,6.4),(2,6.4),'top'),((2,6.4),(2,0),'right'),
                         ((2,0),(-2,0),'base'),((-2,0),(-2,6.4),'left')]:
            x,z=a
            u,w=b
            points=[(x,-.15,z),(u,-.15,w),(u,.15,w),(x,.15,z)]
            if name in ('right','left'):
                tex=[(1-v/6.4,.5-y/.3) for x,y,v in points]
            else:
                tex=Q
            self.groups['Concrete | returns'].append((points,name,tex))

    def bars(self):
        # Heights preserve each cut end of the starter cage from the existing
        # mesh. The horizontal ties are let into the two outermost verticals.
        n=4 if self.level==2 else 3
        def bar(y,x,top):
            vertical=x is not None
            radius=.0218 if vertical else .0128
            arc=[(radius*cos(tau*j/n+pi/4),radius*sin(tau*j/n+pi/4)) for j in range(n)]
            if vertical:
                rings=[[(x+dx,y+dy,z) for dx,dy in arc] for z in (6.388,top)]
            else:
                rings=[[(x,y+dy,6.50+dz) for dy,dz in arc] for x in (-1.817,1.817)]
            p,q=rings
            for j in range(n):
                a,b=j/n,(j+1)/n
                self.groups['Rounded | deformed bars'].append(
                    ([p[j-1],p[j],q[j],q[j-1]],'iron',[(a,0),(b,0),(b,1),(a,1)]))
            if vertical or self.level!=1:
                ends=[q] if vertical else [p[::-1],q]
                for end in ends:
                    self.groups['Steel | cuts'].append(
                        (end,'cut',[(.5+.47*cos(tau*j/n),.5+.47*sin(tau*j/n)) for j in range(n)]))
        for y,heights in [(-.08,[.562,.579,.543,.584,.589,.521,.602,.538,.559]),
                          (.08,[.569,.546,.523,.596,.546,.615,.614,.56,.63199])]:
            for j,h in enumerate(heights):
                bar(y,(j-4)*.45425,6+h)
            bar(y,None,6.5)

    def generate(self,charts):
        self.casting(-1)
        self.casting(1)
        self.returns()
        self.bars()
        (T/(self.key+'.json')).write_text(json.dumps([self.spec,charts,self.groups]))


if __name__=='__main__':
    charts=paint.generate(T)
    for key in sys.argv[1:] or KEYS:
        Formwork(key).generate(charts)
