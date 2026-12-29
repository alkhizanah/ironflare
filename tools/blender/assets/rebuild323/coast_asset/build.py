"""Build island candidates outside Blender. Run via run213.sh to pack and verify."""
import json
import os
from math import pi, sin, cos
from pathlib import Path
from paint import Paint
from collections import defaultdict

ROOT = Path('/home/siduck/ssd/ironflare/rebuild323')
SCRATCH = Path(os.environ['TMPDIR'])/'coast_asset'
SPECS = json.loads((ROOT/'spec.json').read_text())
RECT = [(0,0),(1,0),(1,1),(0,1)]

class House:
    def __init__(self,ident):
        self.ident = ident
        self.spec = SPECS[str(ident)].copy()
        self.p = Paint(ident)
        self.walls = defaultdict(list)
        self.side = 0
        self.offset = 0
        self.hx=self.hy=2.14
        self.group='Stonework'

    def turn(self,p):
        x,y,z=p
        y-=self.offset
        return ((x,y,z),(-y,x,z),(-x,-y,z),(y,-x,z))[self.side]

    def face(self,verts,mat,uv=None):
        if uv is None:
            uv = RECT if len(verts)==4 else [(.5+.48*cos(2*pi*i/len(verts)),.5+.48*sin(2*pi*i/len(verts))) for i in range(len(verts))]
        self.walls[self.group].append(([self.turn(v) for v in verts],mat,uv))

    def panel(self,a,b,z,t,y,mat):
        self.face([(a,y,z),(b,y,z),(b,y,t),(a,y,t)],mat)

    def box(self,x,y,z,w,d,h,mat,skip='',front=None,taper=1,top=None):
        """Extrude a centered horizontal rectangle with optional unused face removal.

        Local y points away from the viewer. Skip flags are front/right/back/left/down/top.
        """
        def ring(s,l):
            return [(x+dx*w*s*.5,y+dy*d*s*.5,l) for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        a,b=ring(1,z),ring(taper,z+h)
        for i,k in enumerate('frbl'):
            j=(i+1)%4
            if k not in skip:
                self.face([a[i],a[j],b[j],b[i]],front if front and not i else mat)
        if 'd' not in skip:self.face(a[::-1],mat)
        if 't' not in skip:self.face(b,top or mat)

    def post(self,x,y,z,r,h,mat,n=6,taper=1,cap=True):
        rings = [[(x+s*r*cos(2*pi*i/n),y+s*r*sin(2*pi*i/n),k) for i in range(n)] for s,k in [(1,z),(taper,z+h)]]
        a,b=rings
        for i in range(n):self.face([a[i-1],a[i],b[i],b[i-1]],mat)
        if cap:self.face(b,mat)

    def wall(self,i,h,ops,drain=None):
        """Emit the stone skin, split at the true cutouts in each vertical band."""
        self.side=i
        self.group='Limewash'
        self.offset=(self.hx if i%2 else self.hy)
        w=(self.hy if i%2 else self.hx)*2
        self.p.wall(i,w,h,ops,drain)
        def rect(a,b,c,d):
            if b<=a+.0001 or d<=c+.0001:return
            vs=[(a,0,c),(b,0,c),(b,0,d),(a,0,d)]
            self.face(vs,'wall'+str(i),[(.5+x/w,z/h) for x,_,z in vs])
        cuts=sorted({0,h,*[v for _,z,_,l,_ in ops for v in (z,z+l)]})
        for z,t in zip(cuts,cuts[1:]):
            start=-w*.5
            for x,b,ww,hh,kind in sorted(ops):
                if b<t-.001 and b+hh>z+.001:
                    rect(start,x-ww*.5,z,t)
                    start=x+ww*.5
            rect(start,w*.5,z,t)
        if drain is not None:
            self.box(drain,-.027,h-.31,.15,.064,.123,'stone','b')
            self.panel(drain-.055,drain+.055,h-.291,h-.236,-.0599,'shadow')

    def reveal(self,x,z,w,h,D=.212):
        a,b=x-w*.5,x+w*.5
        for j,(lo,hi,y1,y2,m) in enumerate([(0,.038,0,.038,'stone'),(.038,.038,.038,D,'jamb')]):
            f=[(a+lo,y1,z+lo),(b-lo,y1,z+lo),(b-lo,y1,z+h-lo),(a+lo,y1,z+h-lo)]
            k=[(a+hi,y2,z+hi),(b-hi,y2,z+hi),(b-hi,y2,z+h-hi),(a+hi,y2,z+h-hi)]
            for i in range(4):self.face([f[i-1],f[i],k[i],k[i-1]],m if j==0 or i!=3 else 'shadow')
        self.panel(a+.037,b-.037,z+.037,z+h-.037,D,'indigo')

    def roof(self,top):
        self.group='Terrace'
        self.offset=self.side=0
        w=1.928
        self.face([(-w,-w,top),(w,-w,top),(w,w,top),(-w,w,top)],'pave')
        for i in range(4):
            self.side=i
            def rim(r,z,R,t,mat):
                self.face([(-r,-r,z),(r,-r,z),(R,-R,t),(-R,-R,t)],mat)
            rim(2.14,top+.225,2.20004,top+.24,'stone')
            rim(2.20004,top+.24,2.20004,top+.313,'wall')
            rim(2.20004,top+.313,2.172,top+.34,'chalk')
            rim(2.172,top+.34,w,top+.34,'chalk')
            rim(w,top+.34,w,top,'stone')
        self.side=0
        self.chimney(-1.46,1.447,top)

    def chimney(self,x,y,z):
        self.group='Vent stack'
        self.box(x,y,z,.733,.736,.128,'stone','d',taper=.87)
        self.box(x,y,z+.127,.627,.628,.847,'wall','td',taper=.914)
        self.box(x,y,z+.973,.672,.669,.077,'stone')
        self.box(x,y,z+1.047,.372,.357,.188,'black','td')
        for s in (-1,1):
            for t in (-1,1):
                self.box(x+s*.235,y+t*.235,z+1.047,.123,.123,.181,'wall','td')
        self.box(x,y,z+1.223,.765,.765,.061,'chalk','t')
        self.box(x,y,z+1.284,.765,.765,.116,'stone','d',taper=.08,top='chalk')

