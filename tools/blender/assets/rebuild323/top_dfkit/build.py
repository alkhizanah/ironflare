"""Alpine top 039. Run Blender from the project root with -- low medium high."""
import sys,json
from pathlib import Path
from math import sin,cos,tau,pi
from random import Random
import bpy
from mathutils import Vector as V
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as kit
import patina

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit';TMP=Path.home()/'ssd/tmp/top_dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['039']
AXES=[V(v) for v in ((1,0,0),(0,1,0),(0,0,1))]

class Hut:
    # Coordinates in each elevation are horizontal position, outward depth and height.
    def __init__(self,tier):
        self.t=tier
        self.vertices=[];self.faces=[];self.coords=[];self.roles=[];self.smooth=[]
        self.points={};self.side=0
        self.shelter=[]
    def transform(self,p):
        x,d,z=p
        return V(((x,-d,z),(d,x,z),(-x,d,z),(-d,-x,z))[self.side])
    def face(self,k,pts,n,tex=None,group=None):
        pts=[self.transform(p) for p in pts];n=self.transform(n)
        if tex is None:tex=[(0,0),(1,0),(1,1),(0,1)][:len(pts)]
        assert len(tex)==len(pts)
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(n)<0:
            pts.reverse();tex=tex[::-1]
        f=[]
        for pt in pts:
            ref=(group,tuple(round(q,6) for q in pt))
            if ref not in self.points:
                self.points[ref]=len(self.vertices)
                self.vertices.append(tuple(pt))
            f.append(self.points[ref])
        self.faces.append(f);self.coords.extend(patina.uv(k,*pair) for pair in tex)
        # The studio path tracer already accounts for the walls and roof.
        # Bake daylight falloff into GLB corners inside the open machinery
        # bay, where the realtime viewer has no indirect shadow calculation.
        inner=str(k).startswith('bay')
        for pt in pts:
            depth=min(1.,max(0.,(pt.y+2.25)/6.70))
            cover=1.
            if inner:
                cover=(.65-.48*depth)*(1.-.12*max(0.,(pt.z-7.0)/4))
            elif k=='cabinet':
                cover=.63
            elif k=='beam' and self.side and 7.8<=pt.z<=8.06:
                cover=.60-.28*depth
            self.shelter.append(cover)
        self.smooth.append(group is not None)
        self.roles.append('Glass' if k=='glass' else 'Metal' if k in patina.HARDWARE or k in ('steel','silver','dark','hinge','plate','cabinet','ramp') else 'Ice' if k=='ice' else 'Timber and minerals')
    def box(self,k,x,X,d,D,z,Z,hide='',grain=None,ends=None,offset=0):
        # Extract the toolkit surfaces, keeping grain continuous along each timber.
        size=(X-x,D-d,Z-z);low=(x,d,z)
        ob=kit.box(str(k),size,((x+X)/2,(d+D)/2,z))
        ob.data.update()
        for poly in ob.data.polygons:
            normal=poly.normal
            j=max(range(3),key=lambda a:abs(normal[a]))
            tag=('lr','bf','ut')[j][int(normal[j]>0)]
            if tag in hide:continue
            axes=[a for a in range(3) if a!=j]
            s=grain if grain in axes else max(axes,key=lambda a:size[a])
            b=next(a for a in axes if a!=s)
            pts=[ob.data.vertices[index].co.copy() for index in poly.vertices]
            tex=[((p[s]-low[s])/size[s],(p[b]-low[b])/size[b]) for p in pts]
            if offset:
                tex=[(offset+u*(1-abs(offset)),v) if offset>0 else (1+offset-u*(1+offset),v) for u,v in tex]
            self.face(ends if ends and tag=='f' else k,pts,normal,tex)
        bpy.data.objects.remove(ob,do_unlink=True)
    def count(self):
        return sum(len(f)-2 for f in self.faces)
    def status(self,what):print(what,self.count(),flush=True)
    def rod(self,k,x,d,z,Z,r,R,n):
        p=[(x+cos(i*tau/n)*r,d+sin(i*tau/n)*r,z) for i in range(n)]
        q=[(x+cos(i*tau/n)*R,d+sin(i*tau/n)*R,Z) for i in range(n)]
        for j in range(n):
            a=(j+1)%n
            pts=[p[j],q[j],q[a]] if not r else [p[j],q[j],q[a],p[a]]
            self.face(k,pts,(cos((j+.5)*tau/n),sin((j+.5)*tau/n),0),
                      [(j/n,0),(j/n,1),((j+1)/n,1),((j+1)/n,0)][:len(pts)],('mast',x,d,z))
        if r:self.face(k,q,(0,0,1),[(.50+.42*cos(i*tau/n),.5+.42*sin(i*tau/n)) for i in range(n)])
    def beam(self,k,p,q,w,h,end=False):
        p,q=V(p),V(q)
        a=(q-p).normalized()
        b=a.cross(AXES[2] if abs(a.z)<.8 else AXES[1]).normalized()
        c=a.cross(b)
        rings=[[o+b*(u*w)+c*(v*h) for u,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))] for o in (p,q)]
        for i in range(4):
            j=(i+1)%4
            self.face(k,[rings[0][i],rings[1][i],rings[1][j],rings[0][j]],(rings[0][i]+rings[0][j])*.5-p)
        if end:
            self.face(k,rings[0],-a)
            self.face(k,rings[1],a)
    def drift(self,x,d,w,h,z,th,seed):
        rng=Random(seed).uniform
        sides=1+self.t if w<1 else 2+self.t
        base=[];lip=[]
        for a,b in (((-1,-1),(1,-1)),((1,-1),(1,1)),((1,1),(-1,1)),((-1,1),(-1,-1))):
            for i in range(sides):
                t=i/sides
                f,g=(a[j]+t*(b[j]-a[j]) for j in (0,1))
                base.append((x+f*w,d+g*h,z-.02))
                lip.append((x+f*(w-.032),d+g*(h-.032),z+th*rng(.38,1.03)))
        mid=(x,d,z+th*1.26)
        for j,p in enumerate(base):
            q=base[j-1]
            self.face('frost',[q,p,lip[j],lip[j-1]],(p[0]-x,p[1]-d,0))
            tri=[lip[j-1],lip[j],mid]
            self.face('snow',tri,(0,0,1),[(.5+(a-x)*.49/w,.5+(b-d)*.49/h) for a,b,_ in tri])
    def supports(self):
        for s in (-1,1):
            a,b=((-4.73024,-3.31) if s<0 else (3.31,4.68005))
            for t in (-1,1):
                x=3.75*s;d=4*t-1
                self.box('cement',a,b,d-.45,d+.45,-1.00012,-.012,'u')
                self.box('cement',x-.598,x+.598,d-.592,d+.592,-.02,.45,'u')
                self.drift(x,d,.604,.596,.442,.083,753+3*s+t)
                self.box('steel',x-.374,x+.374,d-.36,d+.36,.441,.6,'u')
                self.beam('dark',(x,d,.506),(s*2.96,d-t*.86,3.65),.439,.447)
                if self.t:
                    self.box('dark',x-.39,x+.39,d-.38,d+.38,.532,.578,'u')
                    for a1 in (-1,1):
                        for b1 in (-1,1):
                            xx=x+a1*.278;dd=d+b1*.28
                            if self.t==2:self.rod('silver',xx,dd,.59,.704,.063,.053,5)
                            else:self.box('silver',xx-.048,xx+.048,dd-.051,dd+.051,.587,.686,'u')
                xd=3.385*s;dd=d-t*.42
                self.beam('rimpaint',(xd,dd,2.02),(s*3.09,-1,3.58),.153,.165)
                # Hold the web of the brace against the raked leg.
                xp=s*3.623
                self.box('plate',xp-.037,xp+.037,dd-.161,dd+.212,1.814,2.261)
                if self.t:
                    self.box('steel',s*3.08-.43,s*3.08+.43,d-.43-t*.87,d+.43-t*.87,3.411,3.56,'t')
            self.box('rimpaint',s*3.38-.089,s*3.38+.089,-4.59,2.59,1.943,2.092,'bf')
        self.box('rimpaint',-4.14,4.14,-5.34,4.4,3.52,3.945,'t')
        # Fir walking surface and steel I-beam bearers.
        for i in range(25):
            d=-5.34+i*9.74/25;D=d+9.74/25
            self.face('pan'+str((3*i+1)%5),[(-4.14,d,3.945),(4.14,d,3.945),(4.14,D,3.945),(-4.14,D,3.945)],(0,0,1))
        for x in (-3.35,-1.15,1.15,3.35):
            self.box('dark',x-.104,x+.104,-5.26,4.308,3.286,3.532,'t')
            if self.t==2:self.box('rim',x-.15,x+.15,-5.267,4.317,3.268,3.33)
        self.drift(0,-5.026,4.138,.303,3.945,.134,43)
        for s in (-1,1):
            self.drift(s*3.871,-1.119,.257,3.612,3.945,.079,103+s)
            self.drift(s*3.367,4.236,.76,.163,3.945,.087,632+s)
            for x,d in ((2.57,4.282),(4.022,4.282),(4.022,2.42)):
                self.box('rimpaint',x*s-.051,x*s+.051,d-.05,d+.05,3.94,5.104,'tu')
                if self.t:self.box('steel',x*s-.093,x*s+.093,d-.091,d+.091,3.94,4.097,'u')
            x=s*4.022
            self.box('frost',min(s*2.515,s*4.083),max(s*2.515,s*4.083),4.224,4.347,5.076,5.177)
            self.box('frost',x-.059,x+.059,2.354,4.23,5.073,5.17,'f')
        self.status('support')
    def ramp(self):
        # Flush hinged threshold and two projecting triangular deck brackets.
        a,b=4.365,6.004
        for z,Z,k in [(3.941,3.31,'ramp'),(3.767,3.139,'rim')]:
            self.face(k,[(-2.42,a,z),(2.42,a,z),(2.42,b,Z),(-2.42,b,Z)],(0,.38,1) if k=='ramp' else (0,-.38,-1))
        self.box('ochre',-2.51,2.51,5.965,6.06994,3.119,3.341)
        for s in (-1,1):
            self.beam('frame',(s*2.435,4.36,3.932),(s*2.435,6.007,3.294),.144,.227,True)
            self.beam('steel',(s*2.283,4.34,3.633),(s*2.283,5.01,3.586),.152,.142,True)
            self.box('plate',s*2.373-.171,s*2.373+.171,4.372,4.526,3.572,3.969,'b')
            if self.t:self.beam('silver',(s*2.436,4.371,4.039),(s*2.436,6.016,3.404),.158,.032,True)
        self.box('hinge',-2.349,2.349,4.302,4.493,3.838,3.974,'u')
        if self.t==2:
            for i in range(8):
                x=-2.32+i*.58
                self.box('steel',x,x+.289,4.28,4.51,3.89,3.988,'u')
        self.status('ramp')
    def casement(self,x,d):
        B=self.box
        for s in (-1,1):B('frame',x+s*.64-.061,x+s*.64+.061,d-.028,d+.167,5.374,6.596,'btu')
        B('frame',x-.744,x+.744,d-.04,d+.188,6.51,6.645,'b')
        B('sill',x-.757,x+.757,d-.02,d+.219,5.311,5.458,'b')
        B('glass',x-.621,x+.621,d+.003,d+.084,5.432,6.539,'brltu',grain=0)
        B('cleat',x-.023,x+.023,d+.073,d+.125,5.439,6.539,'btu')
        B('cleat',x-.614,x+.614,d+.079,d+.136,5.959,6.015,'brl')
        B('frost',x-.756,x+.756,d+.126,d+.221,5.432,5.482,'ub')
        if self.t:
            B('frost',x-.746,x+.746,d+.103,d+.179,6.644,6.701,'u')
            for s in (-1,1):B('beam',x+s*.574-.027,x+s*.574+.027,d+.048,d+.104,5.419,6.531,'btu')
    def shed(self):
        for s in (-1,1):
            for j,d in enumerate((2.38,-1.1,-4.58)):
                self.box('post',s*3.414-.182,s*3.414+.182,d-.191,d+.191,3.936,11.065,'tu',offset=.068*j)
            self.box('post',s*3.504-.116,s*3.504+.116,-4.634,2.448,7.814,8.041,'fb')
            if self.t:
                self.box('frost',s*3.582-.039,s*3.582+.039,-4.59,2.41,8.039,8.079,'u')
                for d in ((2.38,-1.1,-4.58) if self.t==2 else ()):
                    self.box('frame',s*3.574-.039,s*3.574+.039,d-.059,d+.059,3.99,10.95,'tu')
        for side in (1,2,3):
            self.side=side
            rear=side==2
            x,X,d=((-3.35,3.35,4.646) if rear else (-2.34,4.58,3.405) if side==1 else (-4.58,2.34,3.405))
            n=28
            for i in range(n):
                a=x+(X-x)*i/n;b=x+(X-x)*(i+1)/n
                # Clearance in two top boards at each rear rope fairlead.
                top=10.374 if rear and 2.137<abs((a+b)/2)<2.603 else 11.061
                k=(5*i+side*3+i//4)%12
                m=d+(.013*sin(i*3.4+side) if self.t==2 else 0)
                self.face(k,[(a,m,3.941),(b,m,3.941),(b,m,top),(a,m,top)],(0,1,0),[(0,0),(0,1),(1,1),(1,0)])
                if self.t==2:
                    j=d+.013*sin((i+1)*3.4+side)
                    self.face('beam',[(b,m,3.943),(b,j,3.943),(b,j,top),(b,m,top)],(1 if m>j else -1,0,0))
            for j in range(16):
                a=x+(X-x)*j/16;b=x+(X-x)*(j+1)/16
                top=10.358 if rear and 2.07<abs((a+b)/2)<2.61 else 11.06
                # The inside of the bay uses the same green boards as the
                # outer wall. Keep unpainted pine on the gable and crossrails.
                self.face('bay'+str((j*7+side)%4),[(a,d-.153,3.94),(b,d-.153,3.94),(b,d-.153,top),(a,d-.153,top)],(0,-1,0),[(0,0),(0,1),(1,1),(1,0)])
            self.box('beam',x,X,d-.251,d-.118,7.82,8.05,'f')
            for c in ((-1.55,0,1.55) if rear else (0,)):self.casement(c,d)
        self.side=0
        for x,X,d,D,Z in [(-1.14,.42,-2.88,-1.62,5.36),(.50,1.32,-2.52,-1.86,5.9)]:
            self.box('steel',x,X,d,D,3.94,Z,'u',ends='cabinet',grain=0)
            if self.t:
                self.box('dark',x-.043,X+.043,d-.034,D+.037,Z-.061,Z+.003,'u')
                self.box('hinge',x+.09,x+.154,D-.014,D+.058,4.49,4.627,'b')
        self.status('shed')
    def roof(self):
        for side,d in ((0,2.41),(2,4.63)):
            self.side=side
            self.box('post',-3.55,3.55,d-.183,d+.144,10.915,11.151)
            self.face('beam',[(-3.48,d-.05,10.966),(3.48,d-.05,10.966),(0,d-.05,12.571)],(0,-1,0))
            for s in (-1,1):
                for j in range(13):
                    a,b=3.4*j/13,3.4*(j+1)/13
                    p=12.63-.438*a;q=12.63-.438*b
                    self.face('pan'+str((j*7+s)%5),[(s*a,d,11.062),(s*b,d,11.062),(s*b,d,q),(s*a,d,p)],(0,1,0),[(0,0),(0,1),(1,1),(1,0)])
                self.beam('fascia',(0,d+.513,12.634),(s*4.012,d+.513,10.868),.176,.17,True)
                if self.t:
                    self.beam('frame',(0,d+.575,12.664),(s*4.014,d+.575,10.899),.104,.061,True)
                    self.beam('beam',(s*3.151,d-.176,11.045),(s*1.548,d-.176,11.896),.222,.166)
        self.side=0
        r=Random(101).uniform
        n=4+self.t*4
        H=SPEC['hi'][2]
        for s in (-1,1):
            self.face('truss',[(0,-5.155,12.548),(s*3.956,-5.155,10.808),(s*3.956,2.922,10.808),(0,2.922,12.548)],(-s*.44,0,-1))
            self.face('roof',[(0,-5.155,12.726),(s*3.96,-5.155,10.986),(s*3.96,2.922,10.986),(0,2.922,12.726)],(s*.44,0,1))
            self.box('fascia',s*3.912-.087,s*3.912+.087,-5.189,2.956,10.801,11.012)
            for j in range(8):
                d=-4.689+1.001*j
                self.box('beam',s*3.692-.228,s*3.692+.228,d-.073,d+.073,10.677,11.012,'tlr')
                if self.t==2:
                    self.beam('beam',(0,d,12.482),(s*3.45,d,10.967),.16,.18)
                if j!=2:
                    self.rod('ice',s*3.965,d+r(-.18,.18),10.81-r(.254,.645),10.86,0,r(.036,.078),3+self.t)
            # Soft wind-rounded end rolls and variable snow cover at the eaves.
            def ridge(j):
                d=-5.172+8.116*j/n
                return [(0,d,H-.018*(j%4)),(s*.262,d,H-.063-.014*(j%3)),
                        (s*r(3.64,3.775),d,11.431+r(-.037,.045)),(s*r(3.882,3.944),d,11.266+r(-.022,.064)),
                        (s*r(3.909,3.956),d,10.977)]
            a=ridge(0)
            for j in range(n+1):
                if j:
                    b=ridge(j)
                    for k in range(4):
                        self.face('snow' if k<3 else 'frost',[a[k],b[k],b[k+1],a[k+1]],(s*.45,0,1))
                    a=b
                if j==0 or j==n:
                    for k in range(3):
                        pts=[a[k],a[k+1]]+[(x,d,12.696-.437*abs(x)) for x,d,z in [a[k+1],a[k]]]
                        self.face('snow',pts,(0,(-1 if j==0 else 1),0))
                    self.face('snow',[a[-2],a[-1],pts[2]],(0,(-1 if not j else 1),0))
        self.status('roof')
    def machine(self):
        B=self.box;t=self.t
        # Column foot, motor flange and axle. Each shoulder laps its neighbour.
        B('hinge',-.626,.626,2.613,3.867,3.934,4.105,'u')
        B('steel',-.491,.491,2.756,3.724,4.09,4.387,'u')
        B('axle',-.322,.322,2.933,3.547,4.359,9.279,'tu')
        for sx in (-1,1):
            for sd in (-1,1):
                self.rod('silver',sx*.51,3.24+sd*.504,4.086,4.259,.075,.072,5+t)
        if t:
            for s in (-1,1):
                self.beam('steel',(s*.427,3.237,4.236),(s*.276,3.237,4.689),.206,.093)
                B('steel',s*.287-.035,s*.287+.035,3.526,3.577,4.367,9.275,'btu')
        # The base bolts face the ramp. Two bearing braces fit in the
        # High mesh without adding any new materials.
        B('plate',-.455,.455,3.718,3.76,4.107,4.382,'btu',grain=0)
        if t == 2:
            for s in (-1,1):
                self.beam('steel',(s*3.366,2.468,8.947),(s*2.635,3.159,10.104),.084,.088,True)
        B('dark',-.397,.397,2.85,3.63,9.237,9.343,'u')
        self.rod('hinge',0,3.24,9.292,10.192,.273,.273,10+t*3)
        self.rod('axle',0,3.24,9.379,9.802,.424,.424,10+t*4)
        # Two deep steel outriggers support the transverse I section clear of the cable.
        for s in (-1,1):
            x=s*3.214
            B('axle',x-.225,x+.225,2.202,3.438,10.121,10.556,'b')
            B('plate',x-.238,x+.238,3.431,3.537,10.071,10.591,'b',grain=0)
            B('plate',x-.19,x+.19,2.511,2.633,9.685,10.124,'bt',grain=0)
            if t:
                self.beam('steel',(x,2.505,9.795),(x,3.162,10.224),.176,.144)
                for dx in ((-.14,.14) if t==2 else ()):
                    for z in (10.177,10.49):
                        B('silver',x+dx-.049,x+dx+.049,3.535,3.598,z-.046,z+.046,'b')
        B('axle',-3.17,3.17,3.154,3.359,10.107,10.565,'lrtu')
        for z in (10.064,10.519):B('steel',-3.22,3.22,3.042,3.465,z,z+.067,'lr')
        B('steel',-.625,.625,2.821,3.659,9.998,10.116)
        B('plate',-.363,.363,3.306,3.619,10.103,10.611,'b',grain=0)
        self.rod('hinge',0,3.24,9.96,10.03,.415,.466,10+t*4)
        if t:
            for s in (-1,1):
                self.rod('silver',s*.504,3.564,10.112,10.209,.073,.068,6)
                self.rod('hinge',0,3.24,9.338 if s<0 else 9.791,9.391 if s<0 else 9.853,.489,.477,12+t*4)
        self.status('bearing')
    def bullwheel(self):
        n=(24,28,40)[self.t]
        # Wheel entered from the rear at local Y=+6. This follows the actual
        # span transform in alpinelift.zig, with the return visible at the open end.
        R=1.82*1.3
        for i in range(8):
            a=tau*i/8+pi/8
            self.beam('blue',(.354*cos(a),3.24+.354*sin(a),9.6),(2.145*cos(a),3.24+2.145*sin(a),9.6),.182,.175)
        profile=[(2.093,9.428,'rim'),(2.33,9.428,'blue'),(2.33,9.772,'rim'),(2.093,9.772,'blue')]
        if self.t:
            profile=[(2.084,9.428,'rim'),(2.392,9.428,'blue'),(2.392,9.534,'rim'),(2.327,9.553,'dark'),(2.327,9.649,'rim'),(2.392,9.668,'blue'),(2.392,9.772,'rim'),(2.084,9.772,'blue')]
        for i in range(n):
            a=i*tau/n;b=(i+1)*tau/n
            for j,(r,z,k) in enumerate(profile):
                q,Z,_=profile[(j+1)%len(profile)]
                p=[(d*cos(v),3.24+d*sin(v),h) for d,h,v in ((r,z,a),(r,z,b),(q,Z,b),(q,Z,a))]
                u=i%4*.25
                self.face(k,p,((Z-z)*cos(a),(Z-z)*sin(a),r-q),[(u,0),(u+.25,0),(u+.25,1),(u,1)])
        def cable(a,d,z):
            return [(cos(a)*(R+.045*cos(tau*j/m)),d+sin(a)*(R+.045*cos(tau*j/m)),z+.045*sin(tau*j/m)) for j in range(m)]
        m=(4,6,8)[self.t]
        # Rear fairleads meet the adjacent fitted span at the original anchor height.
        path=[cable(0,-6.01004,10.81),cable(0,-5.304,10.81),cable(0,2.198,9.6)]
        path+=[cable(j*tau/n,3.24,9.6) for j in range(n//2+1)]
        path+=[cable(pi,2.198,9.6),cable(pi,-5.304,10.81),cable(pi,-6.01004,10.81)]
        for a,b in zip(path,path[1:]):
            mid=(V(a[0])+V(a[m//2]))*.5
            for j in range(m):
                self.face('braid',[a[j-1],b[j-1],b[j],a[j]],(V(a[j-1])+V(a[j]))*.5-mid,group='rope')
        for s in (-1,1):
            x=s*R
            # Dark steel liner is let into the rear boards with clearance for the haul rope.
            for l,h,z,Z in ((-.31,-.062,10.32,11.025),(.062,.31,10.32,11.025),(-.062,.062,10.32,10.636),(-.062,.062,10.763,11.025)):
                self.face('dark',[(x+l,-4.557,z),(x+h,-4.557,z),(x+h,-4.557,Z),(x+l,-4.557,Z)],(0,-1,0))
            self.box('steel',x-.195,x+.195,-5.372,-4.445,10.345,10.598,'f')
            self.box('plate',x-.206,x+.206,-5.429,-5.174,10.537,10.715,'u',grain=0)
            # Hollow guide shoe. The end face shows the cable running through it.
            count=6+2*self.t
            for i in range(count):
                a,b=i*tau/count,(i+1)*tau/count
                def guide(v,d,r):
                    return x+r*cos(v),d,10.81+r*sin(v)
                self.face('hinge',[guide(a,-5.56,.14),guide(b,-5.56,.14),guide(b,-5.22,.14),guide(a,-5.22,.14)],(cos(a),0,sin(a)))
                self.face('steel',[guide(a,-5.56,.14),guide(b,-5.56,.14),guide(b,-5.56,.062),guide(a,-5.56,.062)],(0,-1,0))

        self.status('wheel')
    def design(self):
        self.supports()
        self.ramp()
        self.shed()
        self.roof()
        self.machine()
        self.bullwheel()
    def run(self,path):
        self.design()
        mesh=bpy.data.meshes.new('Alpine top')
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.update()
        ob=bpy.data.objects.new('Alpine top',mesh)
        bpy.context.collection.objects.link(ob)
        ob.select_set(True);bpy.context.view_layer.objects.active=ob
        uv=mesh.uv_layers.new(name='Alpine finishes')
        uv.data.foreach_set('uv',[a for p in self.coords for a in p])
        image=bpy.data.images.load(str(path));image.pack()
        roles=sorted(set(self.roles))
        for role in roles:
            mat=bpy.data.materials.new('top • '+role);mat.use_nodes=True
            tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
            tex.location=(-590,270);tex.image=image
            bs=mat.node_tree.nodes['Principled BSDF']
            bs.inputs['Roughness'].default_value={'Metal':.55,'Glass':.23,'Ice':.31}.get(role,.84)
            bs.inputs['Specular IOR Level'].default_value={'Metal':.29,'Glass':.10,'Ice':.46}.get(role,.17)
            if role=='Metal':bs.inputs['Metallic'].default_value=.38
            mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
            mesh.materials.append(mat)
        for poly,role,smooth in zip(mesh.polygons,self.roles,self.smooth):
            poly.material_index=roles.index(role);poly.use_smooth=smooth
        assert not mesh.validate()
        for j in range(3):
            lo=min(v.co[j] for v in mesh.vertices);hi=max(v.co[j] for v in mesh.vertices)
            print('bounds',j,lo,hi)
            assert abs(lo-SPEC['lo'][j])<.0001 and abs(hi-SPEC['hi'][j])<.0001
        base=['039','039-medium','039-high'][self.t]
        cap=[2556,3873,5164][self.t]
        ob['lpm_budget']=cap
        bpy.context.view_layer.update()
        stats=kit.stats(ob)
        print('STATS',stats,flush=True)
        assert stats['tris']==self.count()<=cap
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(base+'.blend')),compress=True)
        ao=mesh.color_attributes.new(name='Bay shelter',type='BYTE_COLOR',domain='CORNER')
        assert len(ao.data)==len(self.shelter)
        for corner,factor in zip(ao.data,self.shelter):
            corner.color=(factor,factor,factor,1.)
        mesh.color_attributes.active_color=ao
        bpy.ops.export_scene.gltf(filepath=str(OUT/(base+'.glb')),export_format='GLB',export_image_format='AUTO',export_animations=False,export_yup=True,export_vertex_color='ACTIVE')

if __name__=='__main__':
    TMP.mkdir(exist_ok=True)
    chart=TMP/'top039.jpg'
    patina.write(chart)
    for arg in sys.argv[sys.argv.index('--')+1:]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.temporary_directory=str(TMP)
        Hut(['low','medium','high'].index(arg)).run(chart)
