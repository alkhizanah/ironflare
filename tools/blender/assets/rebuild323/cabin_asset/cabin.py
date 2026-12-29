"""008 · South porch cabin. Measured shell, log courses, and two independently laid roofs."""
from pathlib import Path
from collections import defaultdict
from math import sin,cos,tau,pi,hypot
from random import Random
import json,os,sys
import numpy as np
import paint

ROOT=Path('/home/siduck/ssd/ironflare/rebuild323')
T=Path(os.environ['TMPDIR'])/'cabin_asset'
BASE=json.loads((ROOT/'spec.json').read_text())['008']
KEYS=['008','008-medium','008-high']
V=np.asarray
QUAD=[(0,0),(1,0),(1,1),(0,1)]
UP=(0,0,1)


class Cabin:
    def __init__(self,key):
        self.key=key
        self.level=KEYS.index(key)
        self.spec=dict(BASE,cap=int(BASE['cap']*(1+self.level*.5)))
        self.r=Random(84)
        self.walls=defaultdict(list)
        self.side=0
        self.origin=(0,0)
        self.group='Rock footings'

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
        self.walls[self.group].append(([self.turn(pt) for pt in points],m,uv))

    def beam(self,a,b,w,h,m='beam',ends='ab'):
        a,b=V(a),V(b)
        u=b-a
        length=float(np.linalg.norm(u))
        u=u/length
        v=np.cross((0,1,0) if abs(u[2])>.98 else UP,u)
        v*=w/2/np.linalg.norm(v)
        p=np.cross(u,v)*h/w
        section=[-v-p,v-p,v+p,-v+p]
        start=[a+q for q in section]
        stop=[b+q for q in section]
        for i in range(4):
            span=min(1,length/4.8)
            x=self.r.uniform(0,1-span)
            y=self.r.uniform(.01,.23)
            d=min(.745,(w if i%2 else h)*2.55)
            self.face([start[i-1],start[i],stop[i],stop[i-1]],m,[(x,y),(x,y+d),(x+span,y+d),(x+span,y)])
        if 'a' in ends:self.face(start[::-1],m)
        if 'b' in ends:self.face(stop,m)

    def block(self,x,y,z,w,d,h,m='masonry',skip='d',taper=1,front=None,rows=None,top=None):
        def shape(r,z):
            return [(x+u*w*.5*r,y+v*d*.5*r,z) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        a,b=shape(1,z),shape(taper,z+h)
        for j,k in enumerate('frbl'):
            if k in skip:continue
            e=(j+1)%4
            poly=[a[j],a[e],b[e],b[j]]
            material=front if not j and front else m
            if material in ('door','shutter'):
                uv=[(0,0),(0,1),(1,1),(1,0)]
            elif material=='masonry':
                n=max(1,round((w if not j%2 else d)/4.2))
                for l in range(n):
                    left=l/n
                    right=(l+1)/n
                    def lerp(p,q,f):return V(p)*(1-f)+V(q)*f
                    pts=[lerp(a[j],a[e],left),lerp(a[j],a[e],right),lerp(b[j],b[e],right),lerp(b[j],b[e],left)]
                    f=min(1,(w if not j%2 else d)/n/3.85)
                    run=min(1,(rows or max(1,round(h/.32)))/6)
                    q=self.r.uniform(0,1-f)
                    r=self.r.randint(0,round((1-run)*6))/6
                    self.face(pts,m,[(q,r),(q+f,r),(q+f,r+run),(q,r+run)])
                continue
            else:uv=QUAD
            self.face(poly,material,uv)
        if 't' not in skip:self.face(b,top or m)
        if 'd' not in skip:self.face(a[::-1],m)

    def shell(self):
        # Bed the deck and stack below the original snow line. No floating porch corners.
        self.block(0,1.25,-1.00005,8.222,6.234,1.53,rows=5)
        for s in (-1,1):
            self.block(3.743*s,-3.173,-1.00005,1.206,2.757,1.309,rows=5)
        self.block(0,-4.665,-1.00005,2.112,.670,1.116,rows=5)
        self.block(4.431,1.25,-1.00005,1.121,2.497,1.023,rows=4)
        for i,origin in enumerate(((0,-1.66),(3.88,1.25),(0,4.16),(-3.88,1.25))):
            self.side,self.origin=i,origin
            width=3.88 if i%2==0 else 2.91
            holes=[(0,.45,1.44,2.749),(-2.38,1.476,1.31,1.36),(2.38,1.476,1.31,1.36)] if i==0 else (
                [] if i==1 else [(0,1.49,1.356,1.336)])
            self.group='Round log courses'
            for k in range(9):
                z=.625+k*.36+(.067 if i%2 else 0)
                # Crown courses tuck under the overhanging roof boards.
                tail=(.158 if i%2 and k==8 else .394)
                a=-width-tail-self.r.uniform(-.027,.026)
                for x,b,w,h in sorted(holes):
                    if b-.126<z<b+h+.128:
                        self.log(a,x-w*.5,z,k,a< -width,False)
                        a=x+w*.5
                self.log(a,width+tail+self.r.uniform(-.027,.026),z,k,a< -width,True)
            # Backing inside the corner notches. Glazing, panel door and gables close the exterior.
            self.face([(-width,.072,.455),(width,.072,.455),(width,.072,3.731),(-width,.072,3.731)],'shade')
            if i%2:
                self.group='Boarded gables'
                self.face([(-3.09,-.062,3.56),(3.08,-.062,3.56),(0,-.062,6.425)],'gable',[(0,0),(0,1),(1,.5)])
                self.beam((-3.04,-.125,3.635),(3.04,-.125,3.635),.15,.18,'shade')
                if self.level:
                    for j in range(-9,10):
                        x=(j+.5)*.294
                        hi=6.283-abs(x)*.922
                        if hi>3.73:self.beam((x,-.081,3.71),(x,-.081,hi),.036,.046,'beam','')
            for x,z,w,h in holes:
                if z<1:self.entry(x,z,w,h)
                else:self.window(x,z,w,h,i!=0)
        self.side=0
        self.origin=(0,0)

    def log(self,a,b,z,k,cap1,cap2):
        # Circumference split aligns the outside half with the baked chinking and grain.
        n=[8,10,12][self.level]
        r=self.r.uniform(.202,.212)
        phase=pi/n if n%4 else 0
        cut=[(-cos(tau*j/n+phase)*r,z+sin(tau*j/n+phase)*r) for j in range(n)]
        start=[(a,y,u) for y,u in cut]
        stop=[(b,y,u) for y,u in cut]
        m='log'+str((k+self.side+self.r.randrange(2))%4)
        u=min(1,(b-a)/8.6)
        x=self.r.uniform(0,1-u)
        for j in range(n):
            t=(j+1)%n
            def v(i):return (sin(tau*i/n+phase)+1)/2
            self.face([start[j],stop[j],stop[t],start[t]],m,
                      [(x,v(j)),(x+u,v(j)),(x+u,v(t)),(x,v(t))])
        phase=self.r.random()*tau
        uv=[(.5+.49*cos(phase+tau*i/n),.5+.49*sin(phase+tau*i/n)) for i in range(n)]
        if cap1:self.face(start,'rings',uv)
        if cap2:self.face(stop[::-1],'rings',uv[::-1])

    def window(self,x,z,w,h,shutters):
        self.group='Recessed lights'
        l,r=x-w/2,x+w/2
        t=z+h
        self.face([(l,-.028,z),(r,-.028,z),(r,-.028,t),(l,-.028,t)],'glass')
        # A full timber buck bears on the flat cuts between the staggered log courses.
        self.beam((l-.013,-.058,z-.111),(r+.013,-.058,z-.111),.22,.159,'beam','')
        self.beam((l-.013,-.066,t+.091),(r+.013,-.066,t+.091),.23,.184,'beam','')
        for u in (l,r):
            self.beam((u,-.123,z-.04),(u,-.123,t+.02),.135,.325,'fir','')
        self.beam((l-.156,-.179,z),(r+.156,-.179,z),.397,.113,'fir')
        self.beam((l-.138,-.146,t),(r+.138,-.146,t),.32,.122,'beam')
        self.beam((x,-.083,z),(x,-.083,t),.056,.091,'fir','')
        self.beam((l,-.095,z+h*.494),(r,-.095,z+h*.494),.089,.057,'beam','')
        if self.level:
            for u in [l+.081,r-.081]:
                self.beam((u,-.095,z+.034),(u,-.095,t-.032),.036,.112,'shade','')
            self.beam((l-.104,-.259,t+.074),(r+.104,-.259,t+.074),.146,.042,'fir')
            self.beam((l,-.241,z+.082),(r,-.241,z+.082),.217,.039,'powder')
        if shutters:
            self.group='Oxide shutters'
            for s in (-1,1):
                c=x+s*(w*.5+.428)
                self.block(c,-.264,z-.033,.616,.104,h+.06,'shade','',front='shutter')
                for y in (z+.142,t-.125):
                    self.beam((c-.31,-.333,y),(c+.31,-.333,y),.066,.082,'shade')
                    if self.level==2:
                        for d in (-.23,.23):
                            self.block(c+d,-.375,y-.023,.048,.037,.046,'lead','b')
                if self.level:
                    for d in (-.106,.106):
                        self.beam((c+d,-.319,z-.016),(c+d,-.319,t+.017),.014,.014,'shade','')

    def entry(self,x,z,w,h):
        self.group='Iron strap entry'
        self.block(x,-.011,z,w,.162,h,'beam','bd',front='door')
        for s in (-1,1):
            self.beam((s*w*.5,-.14,z-.041),(s*w*.5,-.14,z+h),.15,.334,'fir','')
        self.beam((-.892,-.172,z+h),(.892,-.172,z+h),.367,.172,'beam')
        self.beam((-.817,-.204,z),(.817,-.204,z),.394,.122,'beam')
        for y in (z+.569,z+h-.403):
            self.beam((-.038,-.126,y),(.678,-.126,y),.076,.092,'iron')
            self.beam((.638,-.153,y-.124),(.638,-.153,y+.132),.059,.074,'iron')
            if self.level:
                for u in (.012,.303,.539):
                    self.block(u,-.168,y-.024,.042,.025,.042,'lead','b')
        self.block(-.423,-.116,z+1.324,.097,.061,.225,'iron','b')
        self.beam((-.495,-.186,z+1.44),(-.31,-.186,z+1.44),.099,.054,'iron')
        if self.level==2:
            for j in range(1,7):
                u=(j/7-.5)*w
                self.beam((u,-.096,z+.051),(u,-.096,z+h-.054),.014,.013,'shade','')

    def porch(self):
        self.group='Covered deck'
        self.block(0,-3.008,.274,8.64,2.952,.154,'shade','',top='deck')
        self.block(0,-4.706,.105,2.155,.576,.109,'beam','d',top='deck')
        self.beam((-1.091,-4.924,.197),(1.091,-4.924,.197),.146,.081,'fir')
        self.beam((-4.356,-4.474,.365),(4.356,-4.474,.365),.172,.168,'beam')
        self.beam((-4.916,-4.293,3.093),(4.916,-4.293,3.093),.221,.238,'shade')
        for x in (-4.113,-1.386,1.386,4.113):
            self.beam((x,-4.286,.407),(x,-4.286,3.164),.236,.223,'fir','')
            for s in (-1,1):
                if abs(x+s*.603)<4.17:
                    self.beam((x,-4.285,2.395),(x+s*.662,-4.285,3.047),.144,.153,'beam','')
            if self.level:
                self.block(x,-4.286,.431,.262,.272,.115,'iron','d')
                self.block(x,-4.286,2.911,.277,.271,.087,'beam','dt')
        for s in (-1,1):
            # Railing on two porch bays and both open returns. The stair remains clear.
            for a,b,n in [((s*1.386,-4.29),(s*4.116,-4.29),5),((s*4.116,-4.29),(s*4.116,-1.81),4)]:
                for h,d in ((1.368,.113),(.508,.083)):
                    self.beam((*a,h),(*b,h),.136,d,'beam','')
                for j in range(1,n+1):
                    u=V(a)+(V(b)-a)*j/(n+1)
                    self.beam((*u,.538),(*u,1.322),.084,.085,'fir','')
            self.beam((4.105*s,-1.88,.411),(4.105*s,-1.88,1.42),.135,.144,'beam','b')
        if self.level:
            for j in range(18):
                x=(j-8.5)*.476
                self.beam((x,-4.486,.429),(x,-1.829,.429),.467,.038,'beam' if j%3 else 'fir','a')

    def flue(self):
        self.group='Stepped hearth and stack'
        cx,cy=4.422,1.25
        self.block(cx,cy,-.02,1.102,2.516,1.247,rows=4)
        self.block(cx,cy,1.218,1.054,2.408,.146,'masonry',rows=1)
        self.block(cx,cy,1.35,.996,2.082,1.055,rows=3)
        self.block(cx,cy,2.394,.997,2.083,.328,'masonry',taper=.573,rows=1)
        self.block(cx,cy,2.697,.884,1.027,1.585,'masonry','td',rows=5)
        self.block(cx,cy,4.282,.884,1.027,1.619,'masonry','td',rows=5)
        self.block(cx,cy,5.901,.884,1.027,1.391,'masonry','td',rows=5)
        self.block(cx,cy,7.276,1.056,1.178,.155,'masonry',rows=1)
        self.block(cx,cy,7.415,1.065,1.186,.071,'powder',taper=.992)
        self.block(cx,cy,7.486,1.056,1.175,.05706,'powder',taper=.712)
        self.group='Folded ridge flashing'
        # Fold the apron down both roof slopes, with raised vertical hems around the stack.
        self.block(cx,cy,6.22,.948,1.085,.59,'lead','dt')
        for s in (-1,1):
            for x in [cx-.451,cx+.451]:
                self.beam((x,cy+s*.53,6.509),(x,cy+s*.53,6.78),.061,.044,'iron','')
            self.beam((cx-.453,cy+s*.542,6.603),(cx+.453,cy+s*.542,6.603),.048,.026,'iron','')
        self.block(cx,cy,6.745,1.003,1.144,.079,'iron','d',taper=.948)
        for s in (-1,1):
            y0=cy+s*.511
            y1=cy+s*.748
            a,b=cx-.546,cx+.555
            self.face([(a,y0,6.483),(b,y0,6.483),(b,y1,6.172),(a,y1,6.172)],'lead',normal=UP)
            self.beam((a,y1,6.141),(b,y1,6.141),.066,.079,'iron')
            for x in (a,b):
                self.face([(x,cy,6.779),(x,y1,6.17),(x,y1,6.062),(x,cy,6.64)],'lead',normal=(x-cx,0,0))
        if self.level:
            # Selected projecting courses and stone corbels are individually bedded.
            for i in range(20):
                z=i*.313+.063
                if 1.18<z<1.371 or 2.25<z<2.676:continue
                x=4.973 if z<1.17 else (4.92 if z<2.25 else 4.864)
                w=2.497 if z<1.17 else (2.063 if z<2.25 else 1.014)
                n=3 if w>1.1 else (1+i%2)
                j=(i*7+1)%n
                for k in (range(n) if self.level==2 else [j]):
                    self.block(x-.017,cy-w/2+(k+.5)*w/n,z,.089,w/n-.028,.285,'masonry','l',rows=1)

    def roof(self):
        self.group='Pitched rafters'
        # Three runs share the ridge and lower bearing line. Eaves remain separated by a
        # short vertical step so the valley reads even in the front orthographic view.
        runs=[(1.25,6.48,-1.674,3.846),(1.25,6.48,5.018,3.068),(-1.623,3.718,-4.714,3.164)]
        for j,(y0,z0,y1,z1) in enumerate(runs):
            P=lambda y,z:[(-5.032,y,z),(5.032,y,z)]
            a,b=P(y0,z0),P(y1,z1)
            c,d=P(y0,z0-.144),P(y1,z1-.144)
            self.face([a[0],a[1],b[1],b[0]],'shade',normal=UP)
            self.face([c[0],c[1],d[1],d[0]],'shade',normal=(0,0,-1))
            self.beam((-5.067,y1,z1-.064),(5.067,y1,z1-.064),.174,.202,'beam')
            self.beam((-5.119,y1,z1+.025),(5.119,y1,z1+.025),.205,.047,'iron')
            for s in (-1,1):
                self.beam((5.017*s,y0,z0-.076),(5.017*s,y1,z1-.076),.176,.229,'fir')
                self.beam((5.086*s,y0,z0+.036),(5.086*s,y1,z1+.036),.126,.063,'shade')
            if j==2:
                self.beam((-5.02,-1.695,3.644),(5.02,-1.695,3.644),.223,.183,'shade')
            rafter_count=(9 if j==2 else 5)+2*self.level
            for k in range(rafter_count):
                # Front lean-to rafters bear on the cross beam over the four posts.
                x=-4.798+9.596*k/(rafter_count-1)
                y=(y1-.81 if j==1 else y0)
                z=z0+(z1-z0)*(y-y0)/(y1-y0)
                self.beam((x,y,z-.196),(x,y1,z1-.196),.14,.166,'beam','b')
            self.snow(j,y0,z0,y1,z1)
        if self.level==2:
            # Shingle noses peep through intermittent, sun-thinned pockets at the eaves.
            for y,z,s in [(-4.714,3.171,-1),(5.018,3.071,1)]:
                for k in range(31):
                    x=-4.87+k*.3243
                    self.beam((x-.152,y+s*.058,z),(x+.152,y+s*.058,z),.14,.047,'shade' if k%4 else 'beam','b')
        self.group='Purlins'
        for s in (-1,1):
            for y in (-1.226,.064,1.25,2.557,3.804):
                z=6.48-abs(y-1.25)*.902-.267
                self.beam((s*3.727,y,z),(s*5.15999,y,z),.187,.207,'beam','b')
        self.icicles()

    def snow(self,j,y0,z0,y1,z1):
        self.group='Settled snow'
        r=Random(830+j)
        N=(22,29,42)[self.level]
        # Expose a dark strip of roofing and a tapered snow return at the pitch break.
        def wave(i):
            return .022*sin(i*3.823+j)+.027*cos(i*1.68+j*3)+.013*sin(i*.603)
        rows=[]
        s=1 if j==1 else -1
        for i in range(N+1):
            t=i/N
            x=-5.018+t*10.036
            ridge=.27+.037*sin(t*18)+.027*cos(t*48)+.015*sin(t*98)
            reach=(.071 if j==0 else .104)+wave(i)*.84
            if j==1 and i==N//3:reach=.1623
            lip=.089+wave(i)*1.2+r.uniform(-.032,.043)
            powder=.22 if j!=2 else .149
            pitch=z1-z0
            start=(x,y0,z0+(ridge if j!=2 else .148+wave(i)))
            line=[start]
            if j<2:
                line.append((x,y0+s*.116,z0+.193+.018*sin(t*31)+wave(i)*.48))
            if self.level:
                line.append((x,y0+(y1-y0)*.32,z0+.32*pitch+powder+.019*sin(i*2)))
            line.extend([(x,y1-s*.181,z1-pitch*.181/abs(y1-y0)+powder+wave(i)*.84),
                         (x,y1+s*reach,z1+lip+.029),(x,y1+s*(reach-.019),z1-.012)])
            rows.append(line)
        for i in range(1,N+1):
            for k in range(1,len(rows[0])):
                a,b=rows[i-1],rows[i]
                q=[a[k-1],b[k-1],b[k],a[k]]
                def uv(idx,k):
                    return (idx/N,max(0,min(1,1-abs(rows[idx][k][1]-y0)/abs(y1-y0)))) if k<len(a)-1 else (idx/N,.037)
                self.face(q,'powder', [uv(i-1,k-1),uv(i,k-1),uv(i,k),uv(i-1,k)],normal=UP if k<len(a)-1 else (0,s,0))
        for index in (0,N):
            a=rows[index]
            lower=[(x,y,z0+(y-y0)/(y1-y0)*(z1-z0)-.046) for x,y,z in a]
            for k in range(1,len(a)-1):
                self.face([lower[k-1],lower[k],a[k],a[k-1]],'powder',normal=(index-N*.5,0,0))

    def icicles(self):
        self.group='Thaw'
        r=Random(202)
        for y,z in [(-4.816,3.188),(5.113,3.088)]:
            for x in (-4.051,-2.348,-.416,1.49,3.98):
                for i in range(1+self.level):
                    u=x+i*.083+r.uniform(-.026,.026)
                    h=r.uniform(.122,.339)/(1+.47*i)
                    radius=.027+r.uniform(-.006,.006)
                    ring=[(u+radius*cos(tau*l/4),y+radius*sin(tau*l/4),z) for l in range(4)]
                    for k in range(4):
                        self.face([ring[k],ring[k-1],(u+.009,y,z-h)],'powder')

    def build(self):
        self.shell()
        self.porch()
        self.roof()
        self.flue()

    def stage(self,charts):
        counts={g:sum(len(q)-2 for q,m,uv in parts) for g,parts in self.walls.items()}
        n=sum(counts.values())
        print(self.key,n,self.spec['cap'],counts,flush=True)
        for axis in range(3):
            values=[pt[axis] for fs in self.walls.values() for q,m,uv in fs for pt in q]
            print(axis,min(values),max(values))
        assert n<=self.spec['cap']
        (T/(self.key+'.json')).write_text(json.dumps([self.spec,charts,self.walls]))


if __name__=='__main__':
    charts=paint.generate(T)
    for key in sys.argv[1:]:
        model=Cabin(key)
        model.build()
        model.stage(charts)
