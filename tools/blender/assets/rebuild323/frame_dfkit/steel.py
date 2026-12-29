"""Rolled steel and pressed galvanised flooring, shared by the two steelwork studies."""
from surface import Atlas,Material,g,sat,mix,tint,np
from sections import V,X,Y,Z,UV
class Mill(Atlas):
    def __init__(self,small=False):
        super().__init__(2048,{'Primer':(.73,.11),'Galvanized':(.62,.29),'Cement':(.88,0.),'Guardrail':(.64,.11)},7534+int(small))
        self.small=small
        self.ribs=7 if small else 6
        self.flange=[94,60,44] if small else [125,72,57]
        self.web=[86,60,47] if small else [116,70,57]
        self.column=[78,51,39] if small else [120,71,55]
        self.deck=[68,64,62] if small else [125,128,134]
        self.add('sheet',0,0,1024,1024,'Galvanized')
        self.add('soffit',1024,0,1024,1024,'Galvanized')
        for j,k in enumerate(('web','flange','column','post','rail','brace','edge','tread')):
            self.add(k,0,1024+j*128,1536,128,'Guardrail' if k in ('rail','brace') else 'Galvanized' if k in ('edge','tread') else 'Primer')
        for j,k in enumerate(('stone','foot','gusset','shoe','cap','stud','bolt','plate')):
            self.add(k,1536+j%2*256,1024+j//2*256,256,256,'Cement' if k=='stone' else 'Galvanized' if k in ('bolt','plate','stud') else 'Primer')
    def paint(self,p):
        k,x,y,e,d=p.name,p.x,p.y,p.e,p.d
        if k in ('sheet','soffit','edge','tread'):
            n=self.ribs
            w=x*n%1
            v=p.grain*.57+2.8*p.noise(3,43)+2*p.noise(1,103)
            if k=='tread':
                grip=(((x*30)%1-.5)**2+((y*6)%1-.5)**2)
                return tint([126,124,119],v+28*g(y-.115,.032)-18*g(e,2)+19*g(grip-.14,.064))
            if k=='edge':
                return tint(np.array(self.deck)+[26,25,23],v+14*g(e-6,4)-28*g(e,3)+22*np.cos(x*n*2*np.pi))
            if k=='soffit':
                v+=np.where((w>.2)&(w<.435),-25.,5.)
                v+=23*g(w-.425,.012)-24*g(w-.208,.017)
                v+=12*g(w-.55,.01)-13*g(w-.536,.012)
                v-=26*g(e,28)
                return tint(np.array(self.deck)+[3,1,-2],v)
            v+=np.where((w>.18)&(w<.45),8.,-6.)
            v+=20*g(w-.168,.013)-22*g(w-.098,.025)+11*g(w-.454,.008)-27*g(w-.503,.017)
            v+=8*g(w-.735,.015)-9*g(w-.758,.012)+5*g(w-.303,.012)
            v+=5*g(y-.016,.003)+11*g(y-.982,.003)-16*g(e,4)
            for u in (.034,.966):
                v-=32*g(w-.304,.024)*g(y-u,.006)
            return tint(self.deck,v)
        if k=='stone':
            rock=tint([100,93,83] if self.small else [141,131,119],6*p.b+6*p.m+5*p.f+13*d-17*g(e,4)+18*g(e-8,4))
            return mix(rock,[66,58,52],sat((p.stain-1.81)*1.8)*.8)
        if k in ('rail','brace'):
            return p.metal([223,144,13] if k=='rail' else [203,130,24],1.04)
        if k in ('column','post','web','flange'):
            c={'column':self.column,'post':self.web,'web':self.web,'flange':self.flange}[k]
            v=p.metal(c,.57)
            if self.small:
                v-=(p.b*3.3+p.m*2.5)[:,:,None]
                v+=(2*p.noise(141,4)+4*p.noise(2,2)+15*g(y-.029,.014)-12*g(y-.054,.017))[:,:,None]
            dark=g(y,.116)+g(y-1,.116)
            v+=(3*p.noise(93,3)-11*g(x,.043)-13*g(1-x,.036))[:,:,None]
            if k in ('web','post'):v-=22*dark[:,:,None]
            else:v+=(19*g(y-.067,.022)+17*g(y-.933,.021))[:,:,None]
            if k in ('column','post'):
                if not self.small:v-=8*g(x,.43)[:,:,None]
                v=mix(v,tint([120,102,88],p.grain),g(x,.046)*sat(.44+p.m*.32+p.stain*.41))
                for u in (.028,.054,.94,.966):
                    for q in (.22,.78):v=p.bolt(v,u,q,4.3,.63)
            return v
        if k=='stud':
            return tint([143,134,121],p.grain+11*np.sin(2*np.pi*x*17.)-27*g(x,.16)-28*g(y,.09))
        if k=='bolt':return p.bolt(p.metal([138,126,110],.71),.5,.5,90,1.05)
        if k=='plate':
            v=p.metal([65,59,55] if self.small else [124,110,99],.83)
            for u in (.235,.765):
                if self.small:
                    # The plate is taller than its width. Compensate for that UV aspect.
                    native=p.w
                    p.w=round(native*1.83)
                    v=p.bolt(v,u,.5,30,.71)
                    p.w=native
                else:
                    for a in (.23,.77):v=p.bolt(v,u,a,16,.72)
            return v
        v=p.metal(self.flange,.78)
        if k=='shoe':
            for u in (.24,.76):
                for q in (.224,.776):v=p.bolt(v,u,q,17,.76)
        if k=='foot':
            for u in (.104,.896):
                for q in (.104,.896):v=p.bolt(v,u,q,16.5)
            v-=(27*g(x-.5,.37)*g(y-.5,.37))[:,:,None]
        if k=='gusset':
            v+=(-28*g(x+y-.961,.029)+25*g(x+y-.91,.017)-17*g(x+y-.75,.027))[:,:,None]
            for u,q in ((.145,.145),(.19,.586),(.596,.182),(.32,.321)):v=p.bolt(v,u,1-q,10.5 if self.small else 13.5,.66 if self.small else .71)
        return v

def press(m,x,X_,y,Y_,z,Z_,expose=(True,True),sides=(True,True)):
    """Transverse cut of a rolled sheet. Six (or seven) flat crowns with two folded returns."""
    n=m.chart.ribs
    h=Z_-z
    seat=z+h*.23
    path=[(0.,seat)]
    for j in range(n):
        for u,H in ((.111,seat),(.171,Z_),(.44,Z_),(.50,seat)):
            path.append(((j+u)/n,H))
    path.append((1.,seat))
    def pt(uv,d):
        return (x+uv[0]*(X_-x),d,uv[1])
    for j,(a,b) in enumerate(zip(path,path[1:])):
        m.face('sheet',[pt(a,y),pt(b,y),pt(b,Y_),pt(a,Y_)],Z,[(a[0],0),(b[0],0),(b[0],1),(a[0],1)])
    m.face('soffit',[(x,y,z),(X_,y,z),(X_,Y_,z),(x,Y_,z)],-Z)
    for k,(a,d) in enumerate(((x,-X),(X_,X))):
        if sides[k]:m.face('edge',[(a,y,z),(a,Y_,z),(a,Y_,seat),(a,y,seat)],d)
    for k,(dy,d) in enumerate(((y,-Y),(Y_,Y))):
        if not expose[k]:continue
        m.face('edge',[(x,dy,z),(X_,dy,z),(X_,dy,seat),(x,dy,seat)],d)
        for j in range(n):
            a,b,c,f=path[1+j*4:5+j*4]
            m.face('edge',[pt(u,dy) for u in (a,b,c,f)],d,[(u[0],(u[1]-z)/h) for u in (a,b,c,f)])

def column(m,x,y,z,Z_,w,h):
    m.rolled((x,y,z),(x,y,Z_),w,h,.022,.021,up=Y,flange='column',body='post')
