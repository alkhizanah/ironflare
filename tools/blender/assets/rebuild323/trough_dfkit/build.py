"""Alpine spring trough. Blender -- 040 040-medium 040-high."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meshkit import bpy,k,V,X,Y,Z,Matrix,pi,tau,cos,sin,Random,generate
import timber

A,B = -.845,.92987
L,H = .624,.693
R,S = .342,.246
PAIR=(-1,1)


def profile(y,n,r,top):
    return [V((-r,y,top))]+[V((-r*cos(pi*i/n),y,L-.964*r*sin(pi*i/n))) for i in range(n+1)]+[V((r,y,top))]


def body(c):
    n=(10,14,18)[c.tier]
    for inner in (False,True):
        radius=S if inner else R
        a,b=(A+.074,B-.085) if inner else (A,B)
        p,q=profile(a,n,radius,H),profile(b,n,radius,H)
        for j in range(n+2):
            pts=[p[j],p[j+1],q[j+1],q[j]]
            uv=[(.008+.984*i/(n+2),.012+.976*t) for i,t in ((j,0),(j+1,0),(j+1,1),(j,1))]
            normal=(p[j]+p[j+1])/2-V((0,a,L))
            c.face('Inside' if inner else 'Hewn fir',pts,-normal if inner else normal,uv=uv,group=('channel',inner))
        for end,points in zip(PAIR,(p,q)):
            uv=[(.5+v.x/.716,.5+(v.z-L)/.716) for v in points]
            c.face('Inside' if inner else 'Wet cut',points,end*Y*(-1 if inner else 1),uv=uv)
    for t in PAIR:
        x0,x1=t*S,t*R
        c.face('Lip',[(x0,A,H),(x1,A,H),(x1,B,H),(x0,B,H)],Z,Y,seed=t*.45)
    for a,b in ((A,A+.074),(B-.085,B)):
        c.face('Wet cut',[(-S,a,H),(S,a,H),(S,b,H),(-S,b,H)],Z,Y)
    c.face('Spring',[(-.185,A+.074,.475),(.185,A+.074,.475),(.185,B-.085,.475),(-.185,B-.085,.475)],Z,Y)


def sleepers(c):
    for y in (-.595,.613):
        for lower in (True,False):
            x=.35 if lower else .325
            w=.18 if lower else .159
            h=.163 if lower else .326
            a=0 if lower else .163
            r=.031
            path=[(-w+r,a),(w-r,a),(w,a+r),(w,h-r),(w-r,h),(-w+r,h),(-w,h-r),(-w,a+r)]
            ob=k.sweep('Weathered sleeper',path,2*x)
            ob.data.transform(Matrix.Translation((0,y,0))@Matrix.Rotation(pi/2,4,'Z'))
            ob.data.update()
            for poly in ob.data.polygons:
                if poly.normal.z<-.997:
                    continue
                ends=abs(poly.normal.x)>.99
                pts=[ob.data.vertices[i].co for i in poly.vertices]
                if ends:
                    uv=[(.49+.12*y+(p.y-y)*1.54,.31+.12*y+1.45*a+(p.z-.5*(a+h))*1.6) for p in pts]
                    c.face('Butt',pts,poly.normal,uv=uv)
                else:
                    c.face('Sleeper',pts,poly.normal,X,seed=y+3*a)
            bpy.data.objects.remove(ob,do_unlink=True)
    # The curved belly sits in shallow housings on the upper two bearers.
    if c.tier==2:
        for y in (-.595,.613):
            for s in PAIR:
                shape=[(.12*s,.32),(.276*s,.32),(.264*s,.391),(.229*s,.383)]
                ob=k.sweep('Notch',shape,.24,at=(0,y,0))
                c.part(ob,'Sleeper',X,(-Z,),seed=s*y)


def hoops(c):
    n=(10,14,18)[c.tier]
    for y in (-.605,.704):
        a,b=y-.041,y+.041
        for j in range(n+2):
            p,q=profile(a,n,R+.009,H+.004),profile(b,n,R+.009,H+.004)
            norm=(p[j]+p[j+1])/2-V((0,a,L))
            c.face('Zinc',[p[j],p[j+1],q[j+1],q[j]],norm,uv=[(0,j*.34),(0,(j+1)*.34),(1,(j+1)*.34),(1,j*.34)],group=y)
            if c.tier==2 or (c.tier==1 and (j<4 or j>n-3)) or j in (0,n+1):
                for end,prof in zip(PAIR,(p,q)):
                    inner=profile(prof[0].y,n,R-.002,H-.001)
                    c.face('Zinc',[prof[j],prof[j+1],inner[j+1],inner[j]],Y*end)
        for s in PAIR:
            c.face('Zinc',[(s*.328,a,H+.004),(s*.351,a,H+.004),(s*.351,b,H+.004),(s*.328,b,H+.004)],Z)
            for i,angle in enumerate((0,.262,.562)):
                normal=V((s*cos(angle),0,-sin(angle)))
                center=V((s*.35*cos(angle),y,(L+.027 if not i else L)-.338*sin(angle)))
                tangent=Y.cross(normal)
                ns=(4,7,9)[c.tier]
                ring=[center+normal*.003+.016*(cos(tau*k/ns)*Y+sin(tau*k/ns)*tangent) for k in range(ns)]
                tip=center+normal*.015
                for j in range(ns):
                    c.face('Stud' if cos(tau*(j+.5)/ns)<-.02 else 'Iron',
                           [ring[j],ring[(j+1)%ns],tip],normal,group=(i,s,y))


def supply(c):
    path=[(-.058,-.994),(.058,-.994),(.073,-.981),(.073,-.851),(.062,-.842),(-.062,-.842),(-.073,-.851),(-.073,-.981)]
    ob=k.sweep('Feed post',path,.844,axis='z')
    c.part(ob,'Lip',Z,(-Z,),seed=.237)
    c.box('Sleeper',(0,-.918,.845),(.158,.164,.021),Y,(-Z,))
    # A spout projecting inwards, with an oblique cut and recessed dark bore.
    n=(5,7,9)[c.tier]
    def section(y,z,r):
        return [V((r*sin(tau*i/n),y-.51*r*cos(tau*i/n),z+r*cos(tau*i/n))) for i in range(n)]
    p=section(-.891,.797,.033)
    q=section(-.68,.769,.033)
    b=section(-.679,.769,.025)
    d=section(-.699,.769,.025)
    for j in range(n):
        t=(j+1)%n
        normal=(q[j]+q[t])/2-V((0,-.68,.769))
        c.face('Iron',[p[j],p[t],q[t],q[j]],normal,Y)
        c.face('Zinc',[q[j],q[t],b[t],b[j]],Y)
        c.face('Iron',[b[j],b[t],d[t],d[j]],-normal,Y)
    c.face('Iron',d,Y)
    for i in range(3):
        u=i/3;v=(i+1)/3
        def stream(t):
            return (0,-.672+.102*t,.747-.27*t*t)
        a,b=V(stream(u)),V(stream(v))
        if c.tier:
            c.beam('Spring',a,b,.005,ends=False)
        else:
            for axis in (X,Y):
                c.face('Spring',[a-axis*.003,a+axis*.003,b+axis*.003,b-axis*.003],axis.cross(Z))


def snow(c):
    n=(8,10,12)[c.tier]
    a=[V((.086*cos(tau*i/n),-.916+.084*sin(tau*i/n),.851)) for i in range(n)]
    b=[V((.06*cos(tau*i/n),-.916+.056*sin(tau*i/n),.881+.006*cos(4.35*i))) for i in range(n)]
    for i in range(n):
        j=(i+1)%n
        c.face('Snow',[a[i],a[j],b[j],b[i]],Z,group='crown')
        c.face('Snow',[b[i],b[j],(.008,-.93,.90909)],Z,group='crown')
    rng=Random(484)
    for s,intervals in [(-1,[(-.736,-.24),(.161,.878)]),(1,[(-.798,-.215),(.019,.764)])]:
        for start,end in intervals:
            ns=(4,6,10)[c.tier]
            last=None
            for j in range(ns+1):
                t=j/ns
                y=start+(end-start)*t
                w=rng.uniform(.019,.033) if j not in (0,ns) else .013
                h=rng.uniform(.009,.026) if j not in (0,ns) else .001
                x=.296*s+.006*sin(9*t+s)+rng.uniform(-.004,.004)
                row=[(x-w,y,H-.002),(x,y,H+h),(x+w,y,H-.002)]
                if last:
                    for i in (0,1):
                        c.face('Snow',[last[i],last[i+1],row[i+1],row[i]],Z,Y,group=(s,start))
                last=row


generate('040',timber,[body,sleepers,hoops,supply,snow],[503,754,1006])
