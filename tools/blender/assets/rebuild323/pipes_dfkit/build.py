"""069. Five full-length spun pipes resting on a pair of wedged sleepers."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parent.parent/'formwork_dfkit')]
from sections import *
from concrete import *
class Castings(Atlas):
    def __init__(self):
        super().__init__(2048,{'Spun cement':(.86,0.),'Sawn pine':(.74,0.),'Joint face':(.82,0.)},698)
        for i,k in enumerate(('shell','shell2')):
            self.add(k,0,732*i,1140,732,'Spun cement')
        self.add('bore',1140,0,908,744,'Spun cement')
        self.add('bell',1140,744,908,220,'Spun cement')
        for i,k in enumerate(('spigot','socket','recess','arrises')):
            self.add(k,1140,964+i*125,908,125,'Joint face')
        self.add('timber',0,1464,2048,218,'Sawn pine')
        self.add('chock',0,1682,708,366,'Sawn pine')
        self.add('end',708,1682,378,366,'Sawn pine')
        self.add('wedge',1086,1682,414,366,'Sawn pine')
        self.add('slope',1500,1682,548,366,'Spun cement')
    def paint(self,p):
        x,y,k=p.x,p.y,p.name
        if k in ('timber','end','chock','wedge'):
            if k=='end':return wood(p,[96,67,39],True)
            if k=='wedge':return wood(p,[121,83,51],True)
            v=wood(p,[150,111,65] if k=='chock' else [162,126,84])
            if k=='timber':
                v-=(24*g(y-.51,.033)+16*g(y-1,.15)+12*g(y,.17))[:,:,None]
            if k=='chock':
                edge=.45-.012*p.m
                v+=(-46*g(x-edge,.004)+22*g(x-edge-.008,.004))[:,:,None]
            return v
        ng,chip=aggregate(p)
        mixstone=tint([121,98,66],p.grain)
        if k=='bore':
            a=np.minimum(y,1-y)
            arm=63+112*np.exp(-a*5.9)
            grain=ng*.70+3*p.noise(53,2.4)
            return tint([13,1,-12],arm+grain-16*g(y-.06,.013))
        if k in ('shell','shell2','bell','slope'):
            rgb={'shell':[163,156,148],'shell2':[172,165,156],
                 'bell':[168,161,151],'slope':[153,145,139]}[k]
            grain=ng*1.12+1.7*p.noise(50,2.)
            # A narrow line where the two halves of the mould meet.
            t=y-(.33 if k=='bell' else .527)-.00091*p.m
            joint=0 if k=='slope' else -39*g(t,.0035)+13*g(t-.005,.0035)-20*g(t-.013,.003)-11*g(t,.014)
            v=tint(rgb,grain+joint)
            tan=sat((p.b+2.18*g(y-.087,.051)+p.stain*.73-1.75)*.61)
            v=mix(v,tint([161,130,91],ng),tan*.61)
            v=mix(v,mixstone,chip*.79)
            v=mix(v,tint([63,53,40],ng),sat((p.stain+.43*p.d-2.4)*1.81))
            height=-np.cos(tau*x)
            shade=.47*sat((.255-height)/.91)
            return v*(1-shade[:,:,None])
        # The rear rebate has an annular seal seat and a narrow pale bevel,
        # both registered to the change in section on the inside of the bell.
        v=tint([163,154,142],ng*1.49+7.2*p.d)
        v=mix(v,mixstone,sat((p.stain-1.27)*1.24))
        v=mix(v,tint([221,218,211],ng*.76),chip*.90)
        dark=-15*g(y,.06)-18*g(y-1,.067)+16*g(y-.072,.041)+13*g(y-.925,.038)
        if k=='socket':dark+=9
        if k=='spigot':dark+=14*sat((y-.684)*4)-14*g(y-.82,.021)
        if k=='recess':dark+=-49*g(y-.48,.17)-23*g(y-.39,.039)+14*g(y-.66,.042)
        if k=='arrises':dark+=8.
        return v+dark[:,:,None]

def tube(m,i,x):
    high=i>2
    n=(18 if i==1 else 20,22,28 if high else 26)[m.t]
    a=-1.13-.04*(i%2)
    b=a+2.33
    r=.528
    # Hubs meet at the rear. The upper spigots settle into the front valley.
    seat=.66+((2*r)**2-.565**2)**.5-.003
    def h(y):return .66 if not high else seat+(1.63-seat)*min(1,(y-a)/2.08)
    def ring(y,rad):
        return [V((x+rad*sin(tau*j/n),y,h(y)-rad*cos(tau*j/n))) for j in range(n)]
    shell='shell2' if i%2 else 'shell'
    # Profile from front to rear, returning through the bore.
    sections=[(a+(0 if m.t==0 else .015),r,shell,0.,1.),
              (b-.319,r,'slope',0.,1.),(b-.252,.56,'bell',0.,1.)]
    if m.t==2:sections.append((b-.015,.56,'arrises',0.,1.))
    sections.append((b,.549 if m.t==2 else .56,'socket',0.,1.))
    sections.append((b,.483,'recess',0.,.50 if m.t else 1.))
    if m.t:sections.append((b-.048,.476,'recess',.50,1.))
    sections += [(b-.073,.424,'bore',1.,0.),
                 (a+.019,.424,'arrises' if m.t else 'spigot',1.,0.)]
    if m.t:sections.append((a,.443,'spigot',1.,0.))
    rings=[ring(q[0],q[1]) for q in sections]
    for t,(y,R,chart,start,end) in enumerate(sections):
        t2=(t+1)%len(rings)
        lo,hi=rings[t],rings[t2]
        # A hard edge between moulded faces, continuously interpolated around the tube.
        shift=0 if chart in ('shell','shell2','bell','slope') else (i*7+2*t)%n
        for j in range(n):
            k=(j+1)%n
            u=(j+shift)%n/n
            q=[lo[j],hi[j],hi[k],lo[k]]
            m.face(chart,q,None,[(u,1-start),(u,1-end),(u+1/n,1-end),(u+1/n,1-start)],(i,t))

def sleeper(m,y):
    top=.132
    if not m.t:
        m.box('timber',-1.82,1.82,y-.092,y+.092,0.,top,'d',{'l':'end','r':'end'},grain=0)
    else:
        pts=[(-.092,.012),(-.08,0),(.08,0),(.092,.012),(.092,.12),(.08,top),(-.08,top),(-.092,.12)]
        for s in (-1,1):
            m.face('end',[(s*1.82,y+d,z) for d,z in pts],s*X,[(.5+d/.184,z/top) for d,z in pts])
        for (u,v),(w,z) in zip(pts,pts[1:]+pts[:1]):
            m.face('timber',[(x,y+d,h) for x,d,h in ((-1.82,u,v),(1.82,u,v),(1.82,w,z),(-1.82,w,z))],V((0,z-v,u-w)))
    for s in (-1,1):
        # The 0.8 slope is tangent to the outside pipe at approximately Z=0.33.
        pts=[(1.381,top),(1.82,top),(1.82,.173),(1.568,.365)]
        if m.t:pts=[(1.381,top),(1.82,top),(1.82,.173),(1.598,.365),(1.568,.365)]
        for side in (-1,1):
            m.face('chock',[(s*x,y+side*.08,z) for x,z in pts],side*Y,[((x-1.381)/.439,(z-top)/.233) for x,z in pts])
        for (x,z),(xx,zz) in zip(pts[1:],pts[2:]+pts[:1]):
            m.face('wedge',[(s*a,y+b,h) for a,b,h in ((x,-.08,z),(x,.08,z),(xx,.08,zz),(xx,-.08,zz))],V((s*(zz-z),0,x-xx)))
def model(m):
    for i,x in enumerate((-1.13,0,1.13,-.565,.565)):tube(m,i,x)
    for y in (-.75,.75):sleeper(m,y)
if __name__=='__main__':build('069',(1444,2166,2888),model,Castings())

