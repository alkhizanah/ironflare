"""Original albedos for an IBC tote with kiln dust, clay wash and worn galvanizing."""
from workshop import *

MATS=[('Polyethylene',.48,0),('Hot dipped',.49,.49),('Regrind',.81,0),('Screw closure',.61,0),
      ('Brass plate',.64,.13),('Iron oxide',.56,.15),('Shadows',.88,0),('Pocket molding',.55,0),('Pulled zinc',.55,.48)]
def sat(x):return np.clip(x,0,1)
def bell(x):return np.exp(-x*x)
def tone(rgb,v):return np.array(rgb,'f')*v[:,:,None]
def blend(a,b,m):return a+(b-a)*sat(m)[:,:,None]

def dust(f):
    return f.layer()+.34*f.grain+.31*f.noise(f.size[0]//4,f.size[1]//4)
def plastic():
    f=Paint((896,768),624)
    u,v=f.u,f.v;x=(u-.5)*1.16
    m=dust(f)
    streak=f.noise(161,6)+.43*f.noise(381,12)
    tint=1+.026*f.grain+.026*f.layer()
    for s in [-.414,-.174,.174,.414]:
        tint-=.07*bell((x-s)/.034)
        tint+=.023*bell((x-s-.032)/.018)
    for h in [.017,.342,.638,.94]:
        tint-=.09*bell((v-h+.012)/.03)
    tint-=.135*bell(v/.129)
    body=tone([194,181,162],tint)
    clay=sat((streak-.83)*.43)*sat(v-.01)
    clay+=.94*sat((v-.39)*2)*bell((x+.095)/.039)*sat(streak+.62)
    clay+=sat((m+streak*.16-1.52)*6)
    clay+=.34*sat((1.45*m-1)*4)*sat(v+.23)
    clay+=.62*sat((.092+.045*m-v)*26)
    clay+=sat((.02+.072*m-abs(.925-v))*32)*.24
    clay*=.47+.188*f.grain+.19*m
    return blend(body,tone([103,67,27],.94+.156*m+.125*f.grain),clay)

def textures():
    finish=plastic()
    paint(MATS[0][0],finish)
    h,w=finish.shape[:2]
    v,u=np.mgrid[:h,:w].astype('f')
    x=((u+.5)/w-.5)/.88;z=((v+.5)/h-.025)/1.04+.168
    d=((abs(x-.292)/.104)**4+(abs(z-.331)/.139)**4)**.25
    shade=1-.145*sat((1.19-d)*1.85)-.07*bell((d-.94)/.135)+.01*bell((d-1.18)/.073)
    paint(MATS[7][0],finish*shade[:,:,None])

    for i,c,size in [(1,[147,145,142],(128,704)),(2,[59,56,53],(512,176)),(3,[37,35,33],(512,240)),(4,[185,130,45],(384,160)),(5,[108,65,44],(320,320)),(6,[7,5,4],(32,32))]:
        f=Paint(size,3531+i)
        u,v=f.u,f.v; m=dust(f);g=f.grain
        t=1+.15*g+.114*m
        if i==1:
            t+=.37*bell((u-.23)/.087)+.22*bell((u-.78)/.133)
            t-=.14*bell((u-.52)/.078)
        if i==2:
            t+=.62*bell((v-.94)/.024)+.55*bell((v-.073)/.031)-.29*bell(v/.03)
        if i==3:
            d=np.abs((u*14+.5)%1-.5)
            t+=1.06*bell((d-.067)/.023)-.57*bell(d/.048)+.31*bell((v-.305)/.038)
            t+=.21*(v<.27)-.42*(v<.13)+.42*bell((v-.12)/.025)+.86*bell((v-.95)/.018)
        if i==4:
            t=1+.042*g+.027*m
        if i==5:
            r=np.hypot(u-.5,v-.5)
            a=np.arctan2(v-.5,u-.5)
            t+=.66*bell((r-.375)/.018)-.36*bell((r-.406)/.016)
            t+=sat((r-.374)*44)*.81*bell(np.sin(5*a)/.17)
        rgb=tone(c,t)
        if i not in (5,6):
            b=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
            chips=sat((m-1.05+(.62 if i!=1 else .15)*bell(b/.048))*7)
            if i==1:chips+=sat((m+bell((v-.29)/.015)+bell((v-.62)/.014)-1.28)*4)
            rgb=blend(rgb,tone(([129,76,32] if i==1 else [144,122,93]),.91+.24*g),chips*.83)
        if i==4:
            bar=sat((.357-abs(u-.5))*352)*sat((.095-abs(v-.619))*267)
            for k in (-.307,-.18,.304):
                r=np.hypot(u-.5-k,(v-.619)*.424)
                t+=.63*bell((r-.011)/.003)-.66*bell(r/.009)
            rgb=blend(rgb,tone([54,47,39],t+.127*m),bar)
            rgb*=1-.28*sat(np.roll(bar,-6,axis=0)-bar)[:,:,None]
        if i==1:
            paint(MATS[8][0],rgb*.65)
        paint(MATS[i][0],rgb)
