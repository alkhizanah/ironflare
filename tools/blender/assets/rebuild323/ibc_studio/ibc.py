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


def outline(x,y,cut,steps=1):
    out=[]
    for i in range(4):
        ex,ey=((1,-1),(1,1),(-1,1),(-1,-1))[i]
        for j in range(steps+1):
            a=(i-1+j/steps)*pi*.5
            u=V((cos(a),sin(a),0))
            out.append((V(((x-cut)*ex,(y-cut)*ey,0))+u*cut,u))
    return out


def cage(m):
    # Mitered hoops with broad rolled bends and welded upright seats.
    seg=(3,4,5)[m.tier]
    for z in (.194,.469,.747,1.043):
        count=3
        spine=outline(.582,.482,.052,1+(m.tier==2))
        hoops=[]
        for p,out in spine:
            a=[out*cos(i*tau/count)+Z*sin(i*tau/count) for i in range(count)]
            hoops.append(([p+Z*z+b*.0165 for b in a],a))
        for j,(a,ns) in enumerate(hoops):
            b,bs=hoops[j-1]
            for i in range(count):
                # Low has the inward face of a rail omitted against the moulding.
                if i==2 and (not m.tier or (m.tier==1 and z<.22)):continue
                normals=[bs[i-1],bs[i],ns[i],ns[i-1]]
                s=(a[i]-b[i]).length*3
                uv=[((i-1)/count,.035*j),(i/count,.035*j),(i/count,s+.035*j),((i-1)/count,s+.035*j)]
                m.panel('Zinc',[b[i-1],b[i],a[i],a[i-1]],sum(normals,V()),uv,normals)
    for sign in (-1,1):
        for x in (-.56,-.397,-.17,.17,.397,.56):
            m.lathe('Upright',(x,.471*sign,.177),Z,[(0,.015),(.865,.015)],seg,end=False)
        for y in (-.298,-.099,.099,.298):
            m.lathe('Upright',(.573*sign,y,.177),Z,[(0,.015),(.865,.015)],seg,end=False)


def reservoir(m):
    stages=[(.547,.447,.076,.179,-.095),(.547,.447,.076,.982,.14),
            (.48,.38,.059,1.08,2.75)]
    if m.tier:
        stages.insert(2,(.531,.431,.068,1.034,.86))
    if m.tier==2:
        stages.append((.413,.313,.064,1.083,16))
    for j,(w,d,r,z,tangent) in enumerate(stages):
        spine=outline(w,d,r,1+(m.tier>0))
        row=[p+Z*z for p,n in spine]
        directions=[(n+Z*tangent).normalized() for p,n in spine]
        if j==0:
            path=[0.]
            for a,b in zip(row,row[1:]):
                path.append(path[-1]+(a-b).length)
            path=[t*4.035/(path[-1]+(row[0]-row[-1]).length) for t in path]
        if j>0:
            for i,p in enumerate(row):
                if j==1 and not i:continue
                q=[last[i-1],last[i],row[i],row[i-1]]
                normals=[prev[i-1],prev[i],directions[i],directions[i-1]]
                lo,hi=path[i-1],path[i] if i else 4.035
                v=[(t,(p.z-.17)*1.076) for p,t in zip(q,(lo,hi,hi,lo))]
                m.panel('Ivory',q,sum(normals,V()),v,normals)
        last,prev=row,directions
    m.panel('Crown',row,Z,[(.5+p.x,.5+p.y) for p in row])
    # Cut the service pocket into the bottom edge of the front wall.
    arch=[(.187,.179),(.187,.366),(.232,.425),(.368,.425),(.413,.366),(.413,.179)]
    ring=[V((x,-.447,z)) for x,z in arch]
    inner=[V((.3+.72*(x-.3),-.343,.179+.89*(z-.179))) for x,z in arch]
    q=[V((-.471,-.447,.179)),*ring,V((.471,-.447,.179)),V((.471,-.447,.982)),V((-.471,-.447,.982))]
    m.face(q,'Ivory',[(path[-1]+(p.x+.471)*(4.035-path[-1])/.942,(p.z-.17)*1.076) for p in q],[-Y]*len(q))
    for i in range(1,len(ring)):
        m.panel('Pocket',[ring[i-1],ring[i],inner[i],inner[i-1]],V((.3,-.4,.25))-ring[i],Q)
    m.panel('Pocket',inner,-Y,[(.5+(p.x-.3)*4,(p.z-.179)*4) for p in inner])


def pallet(m):
    for a,b in [(0,.046),(.137,.18)]:
        if not m.tier:
            m.block('Pallet',(0,0,(a+b)*.5),(1.2,1.,b-a))
            continue
        pts=outline(.6,.5,.035)
        for i,(p,n) in enumerate(pts):
            u,v=pts[i-1]
            m.panel('Pallet',[u+Z*a,p+Z*a,p+Z*b,u+Z*b],v+n,
                    [(0,.01),((p-u).length*2,.01),((p-u).length*2,.19),(0,.19)])
        for z,n in ((a,-Z),(b,Z)):
            m.panel('Pallet',[p+Z*z for p,_ in pts],n)
    for y in (-.416,.416):
        for x in (-.517,0,.517):
            m.block('Pallet',(x,y,.091),(.148,.154,.092),ends=False)


def fittings(m):
    n=(8,9,13)[m.tier]
    cap=[(0,.129),(.082,.119)]
    if m.tier:
        cap=[(0,.131),(.017,.131),(.018,.122),(.082,.117)]
    m.lathe('Lid',(.18,-.1,1.078),Z,cap,n,cap='Rubber')
    p=V((.3,-.338,.287))
    m.lathe('Rubber',p,-Y,[(0,.064),(.056,.066)],n,end=False)
    m.lathe('Valve',p,-Y,[(.045,.064),(.098,.063)],n,cap='Outlet')
    m.block('Valve',(.3,-.399,.381),(.146,.045,.023))
    m.block('Rubber',(.3,-.394,.357),(.033,.033,.045),ends=False)
    for y,w,h,key,z in [(-.4562,.42,.176,'Tag',.608),(-.4845,.303,.032,'Rubber',.632)]:
        q=[V((-.088+i*w*.5,y,z+j*h*.5)) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        m.panel(key,q,-Y,Q)
        if m.tier:
            for i,norm in enumerate((-X,-Z,X,Z)):
                m.panel(key,[q[i-1],q[i],q[i]+Y*.012,q[i-1]+Y*.012],norm)
        if m.tier==2 and key=='Rubber':
            for x in (-.222,.039):
                m.lathe('Zinc',(x,-.456,z),-Y,[(0,.007),(.032,.007)],5)


def build(spec,tier):
    m=Model(tier)
    for func in (cage,reservoir,pallet,fittings):
        start=m.count()
        func(m)
        print(func.__name__,m.count()-start)
    return m.finish(spec,tier)
