from math import cos,sin,pi,tau
from mesh import Mesh,V

X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
Q=[(.005,.005),(.995,.005),(.995,.995),(.005,.995)]


class Model(Mesh):
    def __init__(self,tier):
        super().__init__()
        self.tier=tier

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def panel(self,key,q,n,uv=None,ns=None):
        q=list(map(V,q))
        n=V(n).normalized()
        if uv is None:
            u=Z.cross(n).normalized() if abs(n.z)<.985 else X
            v=n.cross(u).normalized()
            uv=[(p.dot(u)*2.75+.19,p.dot(v)*2.75+.35) for p in q]
        if (q[1]-q[0]).cross(q[2]-q[0]).dot(n)<0:
            q=q[::-1]
            uv=uv[::-1]
            if ns: ns=ns[::-1]
        self.face(q,key,uv,ns)

    def beam(self,key,a,b,w,h=None,hide=(),guide=Z,ends=True):
        a,b=V(a),V(b)
        d=(b-a).normalized()
        if abs(guide.dot(d))>.97: guide=Y
        u=guide.cross(d).normalized()
        v=d.cross(u).normalized()
        k=(h or w)*.5
        ring=[u*i*w*.5+v*j*k for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        for i,normal in enumerate((-u,-v,u,v)):
            if any(n.dot(normal)>.995 for n in hide):continue
            self.panel(key,[a+ring[i-1],a+ring[i],b+ring[i],b+ring[i-1]],normal)
        if ends:
            for p,n in ((a,-d),(b,d)):
                if not any(f.dot(n)>.995 for f in hide):
                    self.panel(key,[p+j for j in ring],n)

    def block(self,key,center,dims,**opts):
        a,b,c=dims
        self.beam(key,V(center)-Z*c*.5,V(center)+Z*c*.5,a,b,**opts)

    def lathe(self,key,start,d,profile,seg,end=True,cap=None,startcap=False,guide=X,smooth=True):
        d=V(d).normalized()
        if abs(guide.dot(d))>.97:guide=Y
        v=d.cross(guide).normalized()
        u=v.cross(d)
        radial=[u*cos(tau*i/seg)+v*sin(tau*i/seg) for i in range(seg)]
        def disk(points,key,n):
            self.panel(key,points,n,[(.5+.492*cos(tau*i/seg),.5+.492*sin(tau*i/seg)) for i in range(seg)])
        for j,(offset,r) in enumerate(profile):
            ring=[V(start)+d*offset+q*r for q in radial]
            if j==0:
                if startcap:disk(ring,key,-d)
            else:
                s=offset-profile[j-1][0]
                t=profile[j-1][1]-r
                for i in range(seg):
                    normals=[(radial[k]*s+d*t).normalized() for k in (i-1,i,i,i-1)]
                    uv=[((i-1)/seg,.005),(i/seg,.005),(i/seg,.995),((i-1)/seg,.995)]
                    self.panel(key,[previous[i-1],previous[i],ring[i],ring[i-1]],normals[0]+normals[1],uv,normals if smooth else None)
            previous=ring
        if end:disk(ring,cap or key,d)


def plate(m,key,center,n,w,h,depth=0):
    u=Z.cross(n)
    q=[center+u*(i*w*.5)+Z*(j*h*.5) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    m.panel(key,q,n,Q)
    if depth:
        for i,t in enumerate((-u,-Z,u,Z)):
            m.panel(key,[q[i-1],q[i],q[i]-n*depth,q[i-1]-n*depth],t)


def skid(m):
    m.block('Skid',(0,0,.2),(2,1.44,.16))
    for s in (-1,1):
        m.block('Skid',(0,s*.55,.061),(1.9,.2,.122),hide=(Z,))
        for i in (-1,1):
            x=i*.78
            m.beam('Skid',(x,s*.61,.194),(x,s*1.63,.194),.139,.093)
            m.lathe('Skid',(x,s*1.62,0),Z,[(0,.12010432),(.045,.12010432)],(8,8,12)[m.tier],startcap=True)
            m.lathe('Lock',(x,s*1.62,.04),Z,[(0,.04),(.265,.04)],(4,6,6)[m.tier])
            if m.tier:
                m.block('Lock',(x,1.613*s,.199),(.163,.144,.096),ends=False)
                m.block('Zinc',(x,1.62*s,.312),(.129,.072,.029),hide=(-Z,))
                m.beam('Zinc',(x,s*.7,.183),(x,s*.97,.183),.166,.119,ends=False)


def cabinet(m):
    m.block('Enamel',(0,0,.785),(1.8,1.28,1.016),ends=False)
    m.block('Enamel',(0,0,1.34),(1.88,1.36,.12))
    m.block('Steel',(0,0,1.418),(.54,.477,.038),hide=(-Z,))
    for n in (-Y,Y):
        p=X*.391+n*.675+Z*.793
        plate(m,'Hatch',p,n,.753,.913,.036)
        plate(m,'Lock',p+X*.27+n*.024,n,.112,.154,.026)
        plate(m,'Steel',p+X*.275+n*.045,n,.04,.086,.028)
        for z in (.536,1.05):
            plate(m,'Steel',X*.029+n*.692+Z*z,n,.078,.117,.059)
    for n in (-Y,Y,X):
        u=Z.cross(n)
        base=V((-.391,0,.79))+n*.651 if not n.x else X*.912+Z*.79
        plate(m,'Black',base,n,.614,.625,.014)
        for d in (-1,1):
            m.beam('Lock',base+Z*(.302*d)-u*.31,base+Z*(.302*d)+u*.31,.056,.041,ends=False)
            m.beam('Lock',base+u*(.30*d)-Z*.315,base+u*(.30*d)+Z*.315,.043,.063)
        for j in range(7):
            p=base+n*.008+Z*(.249-.078*j)
            a,b=p-u*.284,p+u*.284
            c=n*.047-Z*.034
            m.panel('Steel',[a,b,b+c,a+c],n+Z,Q)
            m.panel('Lock',[a+c,b+c,b+c-Z*.016,a+c-Z*.016],n,Q)
    if m.tier:
        m.block('Lock',(0,0,1.285),(1.852,1.302,.027),ends=False)
        m.block('Enamel',(0,0,.302),(1.808,1.292,.054),ends=False)
    if m.tier==2:
        for sign in (-1,1):
            m.block('Enamel',(-.91,.563*sign,.79),(.027,.069,.982),ends=False)
            for j in (-1,1):
                m.lathe('Skid',(.21*j,.189*sign,1.432),Z,[(0,.028),(.029,.028)],6)


def mast(m):
    for lo,hi,w in [(1.418,3.82,.334),(3.74,6.04,.275),(5.995,7.96,.216)]:
        m.beam('Zinc',(0,0,lo),(0,0,hi),w,ends=False)
        for sign in (-1,1):
            p=(w*.5+.001)
            for n in (-Y,Y):
                plate(m,'Steel',n*p+X*((p-.011)*sign)+Z*((lo+hi)*.5),n,.023,hi-lo)
    m.beam('Black',(.199,0,1.4),(.146,0,7.91),.036,ends=False)
    for z,w in ((3.79,.423),(5.99,.37)):
        m.block('Steel',(0,0,z),(w,w,.164))
        for n in (-Y,Y,X,-X):
            plate(m,'Collar',Z*z+n*(w*.5+.005),n,w,.162)
        m.lathe('Lock',(w*.48,0,z),X,[(0,.036),(.102,.036)],5)
        loop=[(.06,.011),(.124,-.119),(.097,-.172),(.054,-.113),(.076,-.017)]
        if m.tier:
            for a,b in zip(loop,loop[1:]):
                m.beam('Skid',(w*.5+a[0],0,z+a[1]),(w*.5+b[0],0,z+b[1]),.014,ends=False)
        if m.tier==2:
            for n in (-Y,Y):
                for i in (-1,1):
                    m.lathe('Zinc',n*(w*.5+.003)+Z*z+X*(w*i*.31),n,[(0,.031),(.022,.031)],6)
    if m.tier:
        for z,w in ((1.60,.218),(2.62,.21),(4.39,.202),(5.54,.198),(6.53,.19)):
            m.block('Lock',(w-.033,0,z),(.128,.059,.029),hide=(-X,))
    for s in (-1,1):
        p=V((s*.112,0,7.558))
        q=V((s*.837,0,7.903))
        m.beam('Steel',p,q,.106,.077)
        for sign in (-1,1):
            d=Y*sign*.045
            m.panel('Zinc',[p+d,q+d,V((p.x,0,7.903))+d],Y*sign)
    m.beam('Lock',(-.862,0,7.948),(.862,0,7.948),.184,.116)
    for x in (-.63,.63):
        m.block('Steel',(x,-.05,8.008),(.187,.156,.104),ends=False)
        if m.tier:
            m.block('Steel',(x,.06,8.43),(.084,.091,.816))
            m.lathe('Zinc',(x,.078,8.462),Y,[(0,.036),(.045,.036)],6)
    if m.tier:
        for s in (-1,1):
            m.block('Steel',(.112*s,0,7.793),(.046,.273,.289))
            m.lathe('Lock',(.113*s,0,7.815),X*s,[(0,.067),(.048,.067)],8)
            m.lathe('Zinc',(.147*s,0,7.815),X*s,[(0,.044),(.029,.044)],6)
    m.block('Steel',(0,.117,8.302),(.156,.142,1.003))
    plate(m,'Collar',V((0,-.142,7.818)),-Y,.272,.119,.058)
    m.beam('Skid',(-.937,.044,8.467),(.937,.044,8.467),.123,.069)
    for s in (-1,1):
        m.block('Steel',(.967*s,-.051,8.443),(.038,.146,.64))
        for z in (8.211,8.718):
            m.lathe('Zinc',(.899*s,-.065,z),X*s,[(0,.045),(.101,.045)],6)


def array(m):
    tilt=.093
    n=V((0,-cos(tilt),-sin(tilt)))
    up=V((0,-sin(tilt),cos(tilt)))
    for x in (-.636,0,.636):
        for j in range(2):
            c=V((x,-.097,8.997-.241*cos(tilt)-.087*sin(tilt)-.505*j))
            def frame(w,h,d,corner=0):
                a,b=w*.5,h*.5
                if corner:
                    k=corner
                    pairs=[(-a+k,-b),(a-k,-b),(a,-b+k),(a,b-k),(a-k,b),(-a+k,b),(-a,b-k),(-a,-b+k)]
                else:
                    pairs=[(-a,-b),(a,-b),(a,b),(-a,b)]
                return [c+X*i+up*j+n*d for i,j in pairs]
            def uv(p):
                return (.5+(p-c).x/.634,.5+(p-c).dot(up)/.482)
            outer=frame(.624,.482,.12,.026)
            back=frame(.624,.482,-.087,.026)
            aperture=frame(.49,.354,.12)
            inner=frame(.468,.335,.091)
            source=frame(.164,.116,-.009)
            for i in range(8):
                axis=(outer[i]+outer[i-1])*.5-c-n*.12
                m.panel('Black',[outer[i-1],outer[i],back[i],back[i-1]],axis)
                a=(i//2)
                ring=[outer[i-1],outer[i],aperture[a]]
                if i%2:
                    ring=[outer[i-1],outer[i],aperture[(a+1)%4],aperture[a]]
                m.panel('Bezel',ring,n,[uv(p) for p in ring])
            for i in range(4):
                inside=(c+n*.12-(aperture[i-1]+aperture[i])*.5).normalized()
                m.panel('Lock',[aperture[i-1],aperture[i],inner[i],inner[i-1]],n+inside,Q)
                m.panel('Reflector',[inner[i-1],inner[i],source[i],source[i-1]],n+inside,[(a,(i+b)*.25) for a,b in Q])
            m.panel('Emitter',source,n,Q)
            m.panel('Fins',back,-n,[uv(p) for p in back])
            m.block('Lock',c-n*.12-up*.088,(.15,.093,.164),hide=(-Y,))
            if m.tier:
                for k in range(-4,5,2):
                    a=c+X*(k*.061)-n*.101
                    m.beam('Black',a-up*.203,a+up*.204,.022,.055,hide=(-Y,),ends=False)
            if m.tier==2:
                for k in (-3,3):
                    a=c+X*(k*.061)-n*.101
                    m.beam('Lock',a-up*.191,a+up*.198,.022,.054,ends=False,hide=(-Y,))
                for i in (-1,1):
                    for h in (-1,1):
                        m.lathe('Zinc',c+X*(i*.271)+up*(h*.202)+n*.118,n,[(0,.013),(.012,.013)],4)
            if x and (j or m.tier):
                q=c-n*.141-up*.133
                path=[q,q+V((0,.042,-.096)),q+V((-x*.104,.051,-.17)),V((x*.41,.105,q.z-.18)),V((0,.111,q.z+.017))]
                for a,b in zip(path,path[1:]):
                    m.beam('Black',a,b,.022,ends=False)


def build(spec,tier):
    m=Model(tier)
    for func in (skid,cabinet,mast,array):
        start=m.count()
        func(m)
        print(func.__name__,m.count()-start)
    return m.finish(spec,tier)
