"""011 · North lake chalet. Scalloped board fretwork and glazed wall bays in metres."""
from pathlib import Path
from collections import defaultdict
from math import sin,cos,tau,pi,hypot
from random import Random
import json,os,sys
import numpy as np
import paint

ROOT=Path('/home/siduck/ssd/ironflare/rebuild323')
T=Path(os.environ['TMPDIR'])/'chalet_asset'
BASE=json.loads((ROOT/'spec.json').read_text())['011']
KEYS=['011','011-medium','011-high']
V=np.asarray
QUAD=[(0,0),(1,0),(1,1),(0,1)]
UP=(0,0,1)


class Chalet:
    def __init__(self,key):
        self.key=key
        self.level=KEYS.index(key)
        self.spec=dict(BASE,cap=int(BASE['cap']*(1+self.level*.5)))
        self.r=Random(84)
        self.walls=defaultdict(list)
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
            if str(i) in ends:continue
            span=min(1,length/4.8)
            x=self.r.uniform(0,1-span)
            y=self.r.uniform(.01,.23)
            d=min(.745,(w if i%2 else h)*2.55)
            self.face([start[i-1],start[i],stop[i],stop[i-1]],m,[(x,y),(x,y+d),(x+span,y+d),(x+span,y)])
        if 'a' in ends:self.face(start[::-1],m)
        if 'b' in ends:self.face(stop,m)

    def block(self,x,y,z,w,d,h,m='granite',skip='d',taper=1,front=None,top=None):
        def shape(r,z):
            return [(x+u*w*.5*r,y+v*d*.5*r,z) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        a,b=shape(1,z),shape(taper,z+h)
        for j,k in enumerate('frbl'):
            if k in skip:continue
            e=(j+1)%4
            poly=[a[j],a[e],b[e],b[j]]
            material=front if not j and front else m
            if material=="door":
                uv=[(0,0),(0,1),(1,1),(1,0)]
            else:uv=QUAD
            self.face(poly,material,uv)
        if 't' not in skip:self.face(b,top or m)
        if 'd' not in skip:self.face(a[::-1],m)

    def shell(self):
        self.block(0,0,-.99998,10.84,8.442,1.018,'granite','t')
        for i in range(4):
            self.side=i
            self.origin=((0,-4.2),(5.4,0),(0,4.2),(-5.4,0))[i]
            half=4.2 if i%2 else 5.4
            for level in (0,1):
                self.group='Rubble and timber'
                z=3.394*level
                top=6.612 if level else 3.394
                material='clapboard' if level and i%2==0 else 'fieldstone'
                windows=[-2.072,2.072] if i%2 else [-3.104,3.104]
                if i==0 and level: windows.append(0.)
                # Continuous wall UVs pass around the true recesses, through the sills and piers.
                holes=[(x,z+1.167,1.363,1.487) for x in windows]
                if i==level==0:holes.append((0.,.001,1.596,2.714))
                def rect(a,b,c,d):
                    if b-a<.0001 or d-c<.0001:return
                    p=[(a,0,c),(b,0,c),(b,0,d),(a,0,d)]
                    uv=[(.5+(x/(2*half))*(1 if not i%2 else .845),(h-z)/(top-z)) for x,_,h in p]
                    if i in (2,3): uv=[(1-u,v) for u,v in uv]
                    self.face(p,material,uv)
                cuts=sorted({z,top,*[q for _,h,_,d in holes for q in (h,h+d)]})
                for c,d in zip(cuts,cuts[1:]):
                    a=-half
                    for x,h,w,l in sorted(holes):
                        if h<d-.0001 and h+l>c+.0001:
                            rect(a,x-w*.5,c,d)
                            a=x+w*.5
                    rect(a,half,c,d)
                for x,h,w,l in holes:
                    a,b=x-w*.5,x+w*.5
                    t=h+l
                    p=[(a,0,h),(b,0,h),(b,0,t),(a,0,t)]
                    q=[(u,.173,k) for u,_,k in p]
                    for j in range(4):
                        self.face([p[j-1],p[j],q[j],q[j-1]],'shade' if j==3 else 'beam')
                    if h<.1:self.door(q)
                    else:self.window(x,h,w,l,q)
            self.group='Floor beams'
            self.beam((-half-.096,-.052,3.391),(half+.096,-.052,3.391),.197,.216,'beam','')
            if not i%2:
                self.group='Boarded gables'
                p=[(-half,0,6.612),(half,0,6.612),(half,0,6.922),(0,0,8.978),(-half,0,6.922)]
                self.face(p,'gable',[((h-6.612)/2.366,.5+x/10.8) for x,_,h in p])
                self.beam((-5.45,-.076,6.58),(5.45,-.076,6.58),.19,.194,'shade')
                self.beam((0,-.038,6.537),(0,-.038,8.998),.229,.194,'beam','')
            else:
                self.face([(-half,0,6.612),(half,0,6.612),(half,0,6.948),(-half,0,6.948)],'shade')
        self.side=0
        self.origin=(0,0)
        self.group='Quoins'
        for s in (-1,1):
            for t in (-1,1):
                self.beam((s*5.359,t*4.154,3.46),(s*5.359,t*4.154,6.942),.284,.265,'beam','')
                for j in range(6):
                    w,d=(.672,.45) if j%2==0 else (.46,.647)
                    self.block(s*(5.471-w*.5),t*(4.263-d*.5),.018+.545*j,w,d,.534,
                               'granite','dt'+('l' if s>0 else 'r')+('f' if t>0 else 'b'),taper=.972)
        if self.level:
            self.group='Gutter runs'
            for s in (-1,1):
                x=s*5.529
                self.beam((x,4.018,.073),(x,4.018,5.989),.121,.135,'iron')
                self.beam((x,4.018,5.944),(s*6.516,4.018,6.289),.132,.14,'iron')
                self.beam((s*6.482,4.018,6.275),(s*6.736,4.018,6.471),.152,.14,'iron')
                for k in (1.88,4.061,5.655):
                    self.block(x-.028*s,4.018,k,.223,.168,.073,'shade','')

    def window(self,x,z,w,h,q):
        self.group='Casements'
        self.face(q,'glass')
        a,b=x-w*.5,x+w*.5
        t=z+h
        self.beam((a-.105,-.019,z),(b+.105,-.019,z),.362,.108,'fir','ab' if self.level else '2')
        self.beam((a-.109,.008,t),(b+.109,.008,t),.248,.114,'beam','ab' if self.level else '23')
        for s in (-1,1):
            c=x+s*(w*.5+.396)
            self.block(c,-.078,z-.01,.626,.171,h+.033,'green','b' if self.level else 'bd',front='shutter')
            if self.level==2:
                self.beam((x+s*(w*.5+.023),.012,z),(x+s*(w*.5+.023),.012,t),.095,.122,'fir','')

        if self.level:
            self.beam((x,.134,z),(x,.134,t),.052,.086,'fir','')
            self.beam((a,.122,z+h*.494),(b,.122,z+h*.494),.069,.045,'fir','')
        if self.level==2:
            self.beam((a-.025,-.082,z+.078),(b+.023,-.082,z+.078),.198,.051,'powder','')

    def door(self,q):
        self.group='Entry'
        self.face(q,'door',[(0,0),(0,1),(1,1),(1,0)])
        for s in (-1,1):
            self.beam((s*.804,.009,.016),(s*.804,.009,2.715),.134,.231,'shade','')
        self.block(0,-.085,.013,1.812,.542,.066,'granite','bd')
        self.beam((-.967,-.028,2.721),(.967,-.028,2.721),.299,.17,'beam')
        for k in (.557,2.136):
            self.beam((-.727,.128,k),(.604,.128,k),.081,.091,'iron')
            if self.level:
                for x in (-.596,-.096,.494):
                    self.block(x,.074,k-.024,.049,.047,.048,'shade','b')
        self.block(.531,.135,1.231,.097,.091,.218,'iron','b')
        self.beam((.399,.069,1.361),(.577,.069,1.361),.073,.056,'iron')

    def carving(self,x,y,index):
        """Build two board halves meeting above and below a pierced ornament.
        The inner and outer outlines are extruded through 74 mm of solid pine.
        """
        self.group='Saw pierced balustrade'
        # Each pair describes height, then half width. Unlike a texture, the
        # central ornament remains open through both cheeks and casts shadows.
        profiles=[
            [(0,.194),(.24,.113),(.526,.201),(.812,.113),(1.098,.194)],
            [(0,.194),(.112,.187),(.196,.124),(.278,.116),(.526,.204),
             (.778,.116),(.872,.123),(.967,.193),(1.098,.193)],
            [(0,.196),(.107,.196),(.221,.115),(.294,.118),
             (.442,.189),(.531,.203),(.626,.188),(.768,.117),(.839,.115),
             (.981,.196),(1.098,.196)]]
        curve=profiles[self.level]
        if index%2==0:
            hole=[(-.137,0),(-.064,.103),(-.016,.042),(.019,.084),(.167,0)]
            if self.level==2:
                hole=[(-.154,0),(-.154,.017),(-.076,.017),(-.089,.112),(-.003,.045),
                      (-.012,.095),(.066,.038),(.053,.072),(.162,0)]
        else:
            hole=[(-.139,0),(-.045,.041),(.004,.115),(.047,.041),(.139,0)]
            if self.level==2:
                hole=[(-.143,0),(-.081,.043),(-.029,.022),(-.062,.094),(.001,.126),
                      (.064,.094),(.023,.022),(.084,.043),(.142,0)]
        h0=3.633
        offset=self.r.uniform(.068,.643)
        for sign in (-1,1):
            outer=[(sign*d,h) for h,d in curve]
            inner=[(sign*d,h+.549) for h,d in hole]
            path=outer+[(0,1.098)]+inner[::-1]+[(0,0)]
            def xyz(p,depth):
                return (x+p[0],y+depth,h0+p[1])
            uv=[(offset+h*.23,.5+u*2.21) for u,h in path]
            self.face([xyz(p,0) for p in path][::sign],'fir',uv[::sign])
            self.face([xyz(p,.074) for p in path][::-sign],'beam',uv[::-sign])
            for outline in (outer,inner[::-1]):
                for a,b in zip(outline,outline[1:]):
                    self.face([xyz(a,0),xyz(a,.074),xyz(b,.074),xyz(b,0)][::sign],'shade')

    def balcony(self):
        self.group='Balcony structure'
        self.block(0,-4.706,3.369,10.459,1.182,.164,'shade','b',top='deck')
        self.beam((-5.257,-5.251,3.369),(5.257,-5.251,3.369),.237,.287,'shade')
        self.beam((-5.233,-5.221,3.598),(5.233,-5.221,3.598),.221,.139,'fir')
        self.beam((-5.282,-5.223,4.761),(5.282,-5.223,4.761),.301,.136,'beam')
        for i in range(5):
            x=(i-2)*2.55
            self.beam((x,-5.237,3.375),(x,-5.237,4.756),.208,.268,'fir','')
            self.beam((x,-4.13,3.214),(x,-5.431,3.214),.283,.265,'beam','b')
            self.beam((x,-4.171,2.793),(x,-5.033,3.249),.193,.194,'shade','')
            for z in (3.548,4.612):
                self.block(x,-5.379,z-.037,.074,.044,.074,'iron','b' if self.level else 'blrtd')
            if i<4:
                for k in range(5):
                    self.carving(x+.121+(k+.5)*.4616,-5.252,i+k)
        for s in (-1,1):
            self.group='Return rails'
            for z,d in ((3.577,.167),(4.761,.141)):
                self.beam((s*5.108,-5.208,z),(s*5.108,-4.164,z),.238,d,'beam','')
            self.beam((s*5.108,-5.204,4.862),(s*5.108,-4.232,4.862),.226,.069,'powder','')
            self.side=1 if s==1 else 3
            self.origin=(s*5.161,-4.659)
            for k in range(2):
                self.carving((k-.5)*.415,0,k)
            self.side=0
            self.origin=(0,0)
        self.group='Rail snow'
        prev=None
        n=(9,14,19)[self.level]
        for j in range(n+1):
            x=-5.291+10.582*j/n
            h=4.927+.014*sin(j*1.65)
            v=[(x,-5.379,4.818),(x,-5.312,h),(x,-5.138,h-.006),(x,-5.081,4.819)]
            if prev:
                for k in range(3):self.face([prev[k],v[k],v[k+1],prev[k+1]],'powder')
            if j in (0,n):self.face(v,'powder',normal=(x,0,0))
            prev=v

    def roof(self):
        for s in (-1,1):
            self.group='Eaves'
            p=[(0,-5.292,9.103),(6.724*s,-5.292,6.497),(6.724*s,5.292,6.497),(0,5.292,9.103)]
            self.face(p,'shade',normal=UP)
            self.face([(x,y,z-.157) for x,y,z in p],'beam',normal=(0,0,-1))
            self.beam((s*6.719,-5.359,6.392),(s*6.719,5.359,6.392),.174,.212,'beam')
            self.beam((s*6.78,-5.414,6.505),(s*6.78,5.414,6.505),.1712,.121,'iron')
            # Shingled apron between the two stacked fascia boards.
            for end in (-1,1):
                self.beam((0,5.322*end,9.125),(6.737*s,5.322*end,6.516),.176,.065,'shade','b')
            n=[7,10,12][self.level]
            for j in range(n):
                y=-4.921+9.842*j/(n-1)
                self.beam((s*5.328,y,6.773),(s*6.565,y,6.289),.163,.164,'fir','b')
            for t in (-1,1):
                self.beam((0,5.311*t,8.988),(6.703*s,5.311*t,6.398),.208,.232,'beam')
                self.beam((0,5.388*t,9.044),(6.719*s,5.388*t,6.446),.144,.083,'fir')
                for x in (1.934,3.807,5.263):
                    z=8.755-.386*x
                    self.beam((x*s,t*4.086,z),(x*s,t*5.403,z),.243,.235,'beam','b')
            self.group='Settled snow'
            r=Random(277+s)
            prev=None
            n=[11,16,27][self.level]
            for j in range(n+1):
                u=j/n
                y=10.695*(u-.5)
                ridge=9.425+.038*sin(u*18)+.017*sin(u*73)
                reach=6.719+r.uniform(-.042,.091)
                h=6.646+.042*sin(u*21+s)+r.uniform(-.042,.045)
                cut=.044 if j in (0,n) else 0
                row=[(0,y,ridge-cut*.54),(s*6.479,y,6.816+.026*sin(u*41)-cut),
                     (s*reach,y,h),(s*(reach+.008),y,6.474)]
                if self.level:row.insert(1,(s*2.017,y,8.613+.04*sin(u*32)-cut*.5))
                if prev:
                    for k in range(len(row)-1):
                        a=abs(row[k][0])/7.121
                        b=abs(row[k+1][0])/7.121 if k<len(row)-2 else 1.
                        self.face([prev[k],row[k],row[k+1],prev[k+1]],'powder',
                                  [(u-1/n,1-a),(u,1-a),(u,1-b),(u-1/n,1-b)],
                                  UP if k<len(row)-2 else (s,0,0))
                if j in (0,n):
                    bottom=[(x,y,9.065-abs(x)*.3872) for x,y,z in row]
                    for k in range(len(row)-2):
                        self.face([bottom[k],bottom[k+1],row[k+1],row[k]],'powder',normal=(0,y,0))
                prev=row
        self.group='Chimney'
        self.block(0,1.925,8.856,1.097,1.084,.854,'stack','d')
        self.block(0,1.925,9.669,1.215,1.21,.056,'shade','d')
        for t in (-1,1):
            self.beam((0,t*5.413,8.786),(0,t*4.17,8.786),.251,.306,'fir','a')
        self.block(0,1.925,9.704,1.315,1.281,.156,'granite','')
        self.block(0,1.925,9.846,1.302,1.274,.1774,'powder','d',taper=.793)

    def build(self):
        self.shell()
        self.balcony()
        self.roof()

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
        model=Chalet(key)
        model.build()
        model.stage(charts)
