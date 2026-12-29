"""Island courtyard house 213. Local X across each facade, Y into the wall."""
from build import House, SCRATCH
from math import sin,cos,pi
import json,sys

TIERS = ['213','213-medium','213-high']

class Courtyard(House):
    def __init__(self,key):
        super().__init__(213)
        self.key=key
        self.t=TIERS.index(key)
        self.spec['cap']=int(self.spec['cap']*(1+.5*self.t))

    def pin(self,x,y,z,r,d,m,n=6):
        def ring(rr,yy):
            return [(x+rr*cos(i*2*pi/n),yy,z+rr*sin(i*2*pi/n)) for i in range(n)]
        a,b=ring(r,y),ring(.79*r,y-d)
        self.face(b,m)
        for i in range(n):
            self.face([a[i-1],a[i],b[i],b[i-1]],m)

    def plinth(self,i,door):
        self.group='Limewash'
        spans=[(-2.177,2.177)] if door is None else [(-2.177,door-.59),(door+.59,2.177)]
        for a,b in spans:
            def pt(x,z):return (x,-.037 if z<.204 else 0,z)
            def uv(x,z):return (.5+x/4.354,z/3.525)
            for h,k in [(0,.199),(.199,.224)]:
                self.face([pt(a,h),pt(b,h),pt(b,k),pt(a,k)],'wall'+str(i),[uv(a,h),uv(b,h),uv(b,k),uv(a,k)])
            if door is not None:
                x=b if a< -2 else a
                f=[pt(x,0),pt(x,.199),pt(x,.224),(x,0,0)]
                self.face(f if x>door else f[::-1],'stone')

    def lamp(self,x,z):
        self.group='Coach lights'
        self.box(x,-.015,z+.038,.083,.044,.193,'iron','b')
        self.box(x,-.063,z+.201,.031,.111,.04,'iron','b')
        n=6+2*self.t
        # Tapered panes, flared hood and finials. The far rim touches the wall bracket.
        y=-.076
        def ring(R,k):
            return [(x+1.68*R*cos(2*pi*j/n),y+.87*R*sin(2*pi*j/n),z+k) for j in range(n)]
        old=None
        for r,h,m in [(.009,-.207,'iron'),(.061,-.15,'iron'),(.061,-.126,'bronze'),(.079,.062,'lamp'),
                      (.091,.062,'iron'),(.091,.083,'iron'),(.025,.158,'iron'),(.023,.207,'bronze')]:
            new=ring(r,h)
            if old:
                for j in range(n):
                    self.face([old[j-1],old[j],new[j],new[j-1]],m)
            old=new
        self.face(new,'bronze')
        for s in (-1,1):
            self.box(x+s*.055,-.130,z-.14,.016,.021,.211,'iron','td')
        if self.t:
            self.box(x,-.135,z-.135,.014,.021,.208,'iron','td')
            self.post(x,-.076,z-.231,.019,.035,'bronze',6)

    def entry(self,x,z,w,h):
        self.group='Six-panel doors'
        self.reveal(x,z,w,h,.221)
        self.box(x,.026,z,w+.279,.36514,.156,'stone','bd',top='chalk')
        self.box(x,.035,z+.145,w-.083,.32,.03,'jamb','bd')
        self.box(x,-.033,z+h-.01,w+.205,.125,.134,'stone','b',top='chalk')
        for s in (-1,1):
            self.box(x+s*(w*.5+.035),-.027,z+.151,.084,.074,h-.161,'stone','btd')
        left,right=x-w/2+.08,x+w/2-.08
        bot,top=z+.152,z+h-.082
        self.panel(left,right,bot,top,.204,'door')
        if self.t:
            # Step the six panel mouldings, leaving the recessed fields on the door leaf.
            for a,b in [(.108,.445),(.555,.892)]:
                for c,d in [(.064,.257),(.303,.524),(.584,.936)]:
                    def rect(k,y):
                        return [(left+(right-left)*u,y,bot+(top-bot)*v) for u,v in outline(k)]
                    def outline(k):
                        return [(a-k,c-k*.43),(b+k,c-k*.43),(b+k,d+k*.43),(a-k,d+k*.43)]
                    old=rect(-.009,.204)
                    for k,y in [(.01,.184),(.028,.203)]:
                        new=rect(k,y)
                        for j in range(4):
                            self.face([old[j],old[j-1],new[j-1],new[j]],'accent' if j==3 else 'indigo')
                        old=new
        self.pin(x+.336,.208,1.483,.061,.028,'iron',6+self.t*2)
        self.pin(x+.336,.185,1.483,.041,.057,'bronze',7+self.t*2)
        if self.t==2:
            self.pin(x+.336,.132,1.483,.034,.014,'bronze',8)
        if self.t:
            self.pin(x+.336,.207,1.32,.016,.012,'oxide',5)
            for k in (.44,1.42,2.28):
                self.post(left-.008,.191,k,.013,.094,'oxide',6)
        self.lamp(x+(.872 if x<0 else -.872),2.284)
        self.group='Air brick'
        self.box(.016,-.026,2.976,.243,.074,.245,'stone','b')
        self.panel(-.064,.096,3.016,3.176,-.065,'screen')
        if self.t:
            for s in (-1,1):
                self.box(.016+s*.091,-.069,3.009,.019,.018,.177,'chalk','b')
                self.box(.016,-.069,3.09+s*.094,.20,.018,.017,'chalk','b')

    def shutter(self,x,z,w,h,s):
        self.group='Louvered shutters'
        width=.414
        c=x+s*(w*.5+.041+width*.5)
        a,b=c-width*.5,c+width*.5
        edge=c-s*width*.5
        t=z+h
        self.box(c,-.066,z,width,.061,h,'indigo','','shutter')
        for k in (-1,1):
            self.box(c+k*(width/2-.023),-.102,z,.046,.026,h,'accent','b')
        # Two banks of seven inclined blades. Return faces are recessed in the framed panel.
        for j in range(2):
            low,high=(z+.074,z+h*.49-.054) if j==0 else (z+h*.49+.054,t-.077)
            for k in range(7):
                pitch=(high-low)/7
                h0=low+k*pitch
                h1=h0+pitch
                d=-.125 if self.t else -.117
                self.face([(a+.045,d,h0+.008),(b-.045,d,h0+.008),(b-.045,-.098,h1),(a+.045,-.098,h1)],'accent')
                if self.t:
                    self.face([(a+.045,-.096,h0),(b-.045,-.096,h0),(b-.045,d,h0+.008),(a+.045,d,h0+.008)],'indigo')
        for h0,hh in [(z,.075),(z+h*.49-.054,.108),(t-.077,.077)]:
            self.box(c,-.103,h0,width-.091,.029,hh,'indigo','blr')
        for f in (.081,.909):
            k=z+f*h
            self.box(edge-s*.019,-.059,k-.036,.119,.124,.046,'iron','b')
            self.post(edge,-.108,k-.065,.023,.108,'oxide',5+self.t)
            if self.t==2:
                self.pin(edge+s*.066,-.115,k-.009,.013,.012,'bronze',5)
        if self.t:
            self.box(c,-.123,z-.032,.026,.036,.112,'iron','b')
            self.pin(c,-.132,z+.018,.023,.019,'oxide',5)
        if self.t==2:
            for k in (z+.041,t-.043):
                self.pin(c+s*(width/2-.026),-.114,k,.014,.012,'bronze',5)

    def casement(self,x,z,w,h):
        self.group='Casements'
        self.reveal(x,z,w,h,.205)
        a=w*.5-.088
        b,t=z+.084,z+h-.084
        self.panel(x-a,x+a,b,t,.195,'glass')
        self.box(x,.168,b,.06,.064,t-b,'indigo','btd')
        self.box(x,.164,(b+t)*.5-.014,a*2,.033,.033,'indigo','blr')
        if self.t:
            for s in (-1,1):
                self.box(x+s*(a+.018),.153,b-.029,.046,.064,t-b+.058,'accent','btd')
                self.box(x,.161,(b if s<0 else t)-.016,a*2,.052,.032,'accent','blr')
                if self.t==2:
                    self.box(x+s*.028,.137,b,.019,.022,t-b,'accent','btd')
                    self.box(x+s*(w*.5-.047),.055,z+.019,.027,.047,h-.038,'stone','btd')
        self.box(x,.024,z-.067,w+.162,.36114,.116,'stone','b',top='chalk')
        self.box(x,-.037,z+h-.01,w+.135,.096,.116,'stone','b',top='chalk')
        for s in (-1,1):self.shutter(x,z+.044,w,h-.066,s)

    def build(self):
        for i in range(4):
            door=(-.983 if i==0 else .983) if i in (0,2) else None
            window=(1.022,0,-1.022,None)[i]
            ops=[]
            if door is not None:ops.append((door,0,1.044,2.629,'door'))
            if window is not None:ops.append((window,1.146,.901,1.386,'win'))
            self.wall(i,3.525,ops,1.711 if i==3 else None)
            self.plinth(i,door)
            for x,z,w,h,kind in ops:
                if kind=='door':self.entry(x,z,w,h)
                else:self.casement(x,z,w,h)
        self.roof(3.3)
        self.face([(-2.14,-2.14,0),(-2.14,2.14,0),(2.14,2.14,0),(2.14,-2.14,0)],'stone')

    def stage(self):
        count={g:sum(len(v)-2 for v,m,u in fs) for g,fs in self.walls.items()}
        print(self.key,sum(count.values()),self.spec['cap'],count,flush=True)
        assert sum(count.values())<=self.spec['cap']
        self.p.canvas.save(SCRATCH/'213.jpg',quality=94,subsampling=0,optimize=True)
        (SCRATCH/(self.key+'.json')).write_text(json.dumps([self.spec,self.p.charts,self.walls]))

if __name__ == "__main__":
    for key in sys.argv[1:]:
        house=Courtyard(key)
        house.build()
        house.stage()
