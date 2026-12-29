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


def case(m,w,d,lo,hi,k,bevel,skin,edge,cy=0):
    for j,(z,inset) in enumerate(((lo,bevel),(lo+bevel,0),(hi-bevel,0),(hi,bevel))):
        x,y=w*.5-inset,d*.5-inset
        t=max(.008,k-inset*.69)
        ring=[V((i,q+cy,z)) for i,q in
              ((x-t,-y),(x,-y+t),(x,y-t),(x-t,y),(-x+t,y),(-x,y-t),(-x,-y+t),(-x+t,-y))]
        if not j:
            m.panel(edge,ring,-Z)
        else:
            for i in range(8):
                axis=(ring[i-1]+ring[i])*.5-V((0,cy,z))
                key=skin if j==2 and not i%2 else edge
                m.panel(key,[prev[i-1],prev[i],ring[i],ring[i-1]],axis,Q if key==skin else None)
        prev=ring
    m.panel(edge,ring,Z)


def cabinet(m):
    case(m,1.1,.68,.168,.661,.044,.046,'Yellow','Fold')
    m.block('Fold',(0,0,.68),(.933,.55,.041))
    p=V((-.02,-.352,.42))
    q=[p+X*(x*.444)+Z*(y*.174) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    m.panel('Hatch',q,-Y,Q)
    for i,n in enumerate((-X,-Z,X,Z)):
        m.panel('Fold',[q[i-1],q[i],q[i]+Y*.013,q[i-1]+Y*.013],n)
    for z in (.322,.412,.502):
        m.block('Lever',(-.102,-.367,z),(.404,.032,.035),hide=(Y,))
    for sign in (-1,1):
        m.block('Black',(.579*sign,0,.145),(.072,.114,.287))
        m.block('Lever',(.58*sign,0,.009),(.08,.134,.018),hide=(-Z,))
    if m.tier:
        for side in (-1,1):
            if side<0:
                for z in (.352,.51):
                    m.block('Lock',(-.457,-.358,z),(.041,.026,.065),hide=(Y,))
            m.block('Lever',(.579*side,0,.268),(.079,.125,.045),ends=False)
    m.block('Lever',(0,0,.661),(.936,.552,.011),ends=False)
    if m.tier==2:
        m.block('Fold',(0,0,.699),(.908,.531,.011),hide=(-Z,))


def wheels(m):
    seg=(10,12,14)[m.tier]
    path=[(.338,.163),(.477,.163),(.501,.148)]
    if m.tier:
        path=[(.338,.144),(.36,.166),(.473,.166),(.501,.145)]
    if m.tier==2:
        path.append((.494,.104))
    for x in (-.34,.34):
        for sign in (-1,1):
            n=Y*sign
            radial=[X*cos(i*tau/seg+pi*.5)+Z*sin(i*tau/seg+pi*.5) for i in range(seg)]
            center=X*x+Z*path[1][1]
            for j,(depth,r) in enumerate(path):
                loop=[center+n*depth+t*r for t in radial]
                if not j:
                    m.panel('Black',loop,-n)
                else:
                    for i in range(seg):
                        normals=[]
                        for k,index in ((i-1,j-1),(i,j-1),(i,j),(i-1,j)):
                            v=radial[k]
                            angle=(-.23 if not index else .047 if index==(1 if not m.tier else 2)
                                   else -.09 if index==1 else .76 if index==3 else 1.32)
                            if m.tier==0 and index==2:angle=1.1
                            normals.append((v*cos(angle)+n*sin(angle)).normalized())
                        uv=[((i-1)/seg,(path[j-1][0]-.337)*6.04),(i/seg,(path[j-1][0]-.337)*6.04),
                            (i/seg,(depth-.337)*6.04),((i-1)/seg,(depth-.337)*6.04)]
                        if m.tier==2 and j==4:
                            uv=[(.5+v.x*3.36,.5+v.z*3.36) for v in [p-center for p in (prev[i-1],prev[i],loop[i],loop[i-1])]]
                        m.panel('Wheel' if j==4 else 'Tread',[prev[i-1],prev[i],loop[i],loop[i-1]],
                                radial[i-1]+radial[i] if j!=4 else n,uv,normals)
                prev=loop
            m.panel('Wheel',loop,n,[(.5+t.x*r*3.36,.5+t.z*r*3.36) for t in radial])
            if m.tier==2:
                m.lathe('Lock',center+n*.492,n,[(0,.046),(.008,.039)],8)


def post(m):
    n=(8,10,12)[m.tier]
    m.lathe('Black',(0,0,.697),Z,[(0,.135),(.027,.135)],n)
    m.lathe('Lever',(0,0,.718),Z,[(0,.093),(.097,.09)],n)
    m.lathe('Zinc',(0,0,.802),Z,[(0,.056),(.712,.056)],n,end=False)
    for i in (-1,1):
        for j in (-1,1):
            m.lathe('Lock',(.092*i,.065*j,.719),Z,[(0,.017),(.029,.017)],4+m.tier,smooth=False)
    if m.tier:
        m.lathe('Black',(0,0,1.443),Z,[(0,.073),(.035,.077)],n,end=False,startcap=True)


def head(m):
    case(m,.42,.3,1.47,2.4,.035,.051,'Panel','Black',.01)
    seg=(12,14,16)[m.tier]
    for key,z in (('Red',2.17),('Amber',1.9),('Green',1.63)):
        center=V((0,-.139,z))
        radial=[X*cos(tau*i/seg)+Z*sin(tau*i/seg) for i in range(seg)]
        def ring(d,r,tilt=0):
            return [center-Y*(d+v.z*tilt)+v*r for v in radial]
        start=ring(0,.127)
        lip=ring(.124,.124,.079)
        root=ring(.019,.126)
        lens=ring(.024,.1)
        def shell(a,b,role,normal,soft=False):
            for i in range(seg):
                normals=[radial[i-1],radial[i],radial[i],radial[i-1]]
                uv=[((i-1)/seg,.005),(i/seg,.005),(i/seg,.995),((i-1)/seg,.995)]
                axis=normal if normal else radial[i]+radial[i-1]
                m.panel(role,[a[i-1],a[i],b[i],b[i-1]],axis,uv,normals if soft else None)
        shell(start,lip,'Hood',None,True)
        shell(root,lens,'Seal',-Y)
        if m.tier:
            shell(lip,ring(.124,.12,.079),'Lever',-Y)
        uv=[(.5+t.x*.488,.5+t.z*.488) for t in radial]
        if m.tier:
            for i in range(seg):
                normals=[(-Y+radial[j]*.32).normalized() for j in (i-1,i)]+[-Y]
                m.panel(key,[lens[i-1],lens[i],center-Y*.041],-Y,[uv[i-1],uv[i],(.5,.5)],normals)
        else:
            m.panel(key,lens,-Y,uv)

def build(spec,tier):
    m=Model(tier)
    for func in (cabinet,wheels,post,head):
        start=m.count()
        func(m)
        print(func.__name__,m.count()-start)
    return m.finish(spec,tier)
