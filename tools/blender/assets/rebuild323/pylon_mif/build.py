"""#029. Dimensions from the original, aligned to both spans in alpinelift.zig."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import tools as m
from tools import V,X,Y,Z,face,rod,lathe,block,strip,cap,tau,cos,sin

def rock(w,d,b,z,h):
    rows=[]
    for e,dz in [(.019,0),(0,h-.048),(.043,h)]:
        a=w-e;f=d-e
        rows.append([V((x,y,z+dz)) for x,y in [(-a+b,-f),(a-b,-f),(a,-f+b),(a,f-b),(a-b,f),(-a+b,f),(-a,f-b),(-a,-f+b)]])
    for lo,hi in zip(rows,rows[1:]):
        for i in range(8):
            face([lo[i-1],lo[i],hi[i],hi[i-1]],'stone',[(0,(lo[0].z-z)/h),(1,(lo[0].z-z)/h),(1,(hi[0].z-z)/h),(0,(hi[0].z-z)/h)])
    cap(rows[-1],'stone')
def snow(c,rx,ry,h,n):
    def edge(j):
        a=tau*j/n
        return V((rx*cos(a)*(1+.085*sin(a*3)),ry*sin(a)*(1-.077*cos(4*a)),0))
    for i in range(n):
        a,b=edge(i-1),edge(i)
        lo=[c+a,c+b]
        hi=[c+q*.614+Z*h*(.692+.11*sin(j*4)) for j,q in ((i-1,a),(i,b))]
        face([*lo,*hi[::-1]],'snow')
        face([*hi,c+Z*h],'snow',[(.02,.54),(.97,.54),(.46,.97)],True)
def tower(t):
    m.region='anchor'
    rock(1.06009,.98009,.092,0,.34)
    rock(.56,.56,.082,.331,.209)
    for s in [-1,1]:
        snow(V((.615*s,.615*s,.335)),.394,.316,.169+.011*s,8+5*t)
    m.region='pole'
    lathe(V(),Z,[(.5,.365),(9.17,.226)],(16,24,32)[t],'shaft')
    for z,r in [(3.57,.391),(6.47,.325)]:
        lathe(V(),Z,[(z-.063,r-.093),(z-.058,r),(z+.06,r),(z+.067,r-.095)],(10,16,18)[t],['dark','band','frame'],soft=False)
    lathe(V(),Z,[(.526,.496),(.642,.496),(.65,.376),(.902,.36)],(12,20,22)[t],['band','frame','brace'],soft=False)
    for i in range(10):
        q=V((cos(tau*i/10),sin(tau*i/10),0));v=Z.cross(q)
        face([q*.355+Z*.64,q*.47+Z*.64,q*.355+Z*.91],'frame',[(0,0),(1,0),(0,1)])
        p=q*.424+Z*.645+v*.107
        bolt(p,.041,t)
        if t:
            for z,r in [(3.625,.35),(6.525,.282)]:
                bolt(q*r+Z*z,.029,t-1)
def bolt(p,r,t):
    n=[3,6,6][t]
    if t==2:
        rod(p,p+Z*.043,r,n,'steel','t',False)
    else:
        for i in range(n):
            face([p+V((cos(tau*j/n),sin(tau*j/n),0))*r for j in (i-1,i)]+[p+Z*.048],'steel',[(0,0),(1,0),(.5,1)])
def ladder(t):
    m.region='ladder'
    def dist(z):return -.642+.0332*(z-.6)
    for s in (-1,1):
        x=s*.22
        strip(V((x,dist(.50),.50)),V((x,dist(7.29),7.29)),.061,.068,'frame',X)
        block((x,dist(.503),.511),(.066,.074,.033),'steel','t')
        strip(V((x,dist(7.27),7.26)),V((x*1.18,-.698,7.314)),.048,.058,'steel',X)
    for i in range(17):
        z=.87+.38*i;y=dist(z)
        rod((-.222,y,z),(.222,y,z),.029,(4,6,8)[t],'steel')
        if i%4==0:
            for s in (-1,1):
                a=V((s*.216,y,z))
                b=V((s*.129,-.184,z))
                strip(a,b,.046,.05,'brace')
    block((0,dist(2.2)+.013,2.2),(.4,.032,.361),'plate')
    if t==2:
        for i in range(0,17,2):
            z=.87+.38*i
            for s in (-1,1):
                p=V((s*.22,dist(z)-.034,z))
                face([p+X*a+Z*b for a,b in [(-.021,-.021),(.021,-.021),(.021,.021),(-.021,.021)]],'steel')
    m.region='platform'
    # Leave the ladder bay open on its forward edge.
    for x,y,w,d in [(0,.072,1.52,.856),(-.502,-.548,.516,.384),(.502,-.548,.516,.384)]:
        block((x,y,7.24),(w,d,.12),'frame',top='grate')
    for x in (-.72,-.26,.26,.72):
        block((x,-.7,7.654),(.066,.066,.758),'frame','ut')
    for x in (-.72,.72):block((x,.46,7.654),(.066,.066,.758),'frame','ut')
    for z,r in [(7.674,.026),(8.014,.036)]:
        for s in (-1,1):
            strip(V((s*.255,-.7,z)),V((s*.739,-.7,z)),2*r,2*r,'steel')
            strip(V((s*.72,-.714,z)),V((s*.72,.476,z)),2*r,2*r,'frame')
        strip(V((-.742,.46,z)),V((.742,.46,z)),2*r,2*r,'frame')
    for s in (-1,1):
        if t:strip(V((s*.24,-.4,7.17)),V((s*.26,-.704,7.29)),.045,.045,'brace',X)
        if t:strip(V((s*.613,-.32,7.21)),V((s*.17,0,6.927)),.084,.051,'brace')
def wheel(s,y,t):
    m.region='sheaves'
    # Cable centered at z=9.115 on the 1.3x game instance.
    center=V((s*1.82,y,8.9))
    groove=9.115-center.z-.04466/1.3
    n=(10,16,16)[t]
    axis=X*s
    prof=[(-.108,.205,0),(-.039,.21,.34),(0,groove,.5),(.039,.21,.66),(.108,.205,1)]
    if t==2:prof=[(-.1,.174,.01)]+[(a,b,.04+f*.92) for a,b,f in prof]+[(.1,.174,.99)]
    lathe(center,axis,prof,n,'tread',arc=tau/4)
    for sign in (-1,1):
        row=[center+axis*sign*prof[-1][0]+(Z*cos(j*tau/n)-Y*s*sin(j*tau/n))*prof[-1][1] for j in range(n)]
        cap(row,'dish',sign<0)
    rod(center+axis*(-.153),center+axis*.15459,.054,(4,6,8)[t],'steel','bt',False)
    # Inboard arm holds the axle without crossing the running surface.
    block((s*1.69,y,9.087),(.064,.113,.427),'brace','tu')
    if t:
        block((s*1.82,y,9.265),(.262,.118,.126),'frame','t')
def crosshead(t):
    m.region='girder'
    block((0,0,9.265),(3.39,.384,.327),'beam')  # End in the side frame, clear of the cable.
    snow(V((0,-.024,9.422)),1.55,.193,.094,12+6*t)
    for s in (-1,1):
        m.region='girder'
        strip(V((s*.169,0,8.39)),V((s*1.167,0,9.174)),.119,.124,'brace')
        block((s*1.82,0,9.36),(.296,1.96018,.276),'frame')
        snow(V((s*1.82,0,9.493)),.139,.793,.05666,8+5*t)
        for y in (-.72,-.25,.25,.72):wheel(s,y,t)
def build(t):
    tower(t);ladder(t);crosshead(t)
m.make(build)
