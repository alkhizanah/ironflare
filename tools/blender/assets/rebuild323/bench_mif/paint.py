"""Paint irregular heartwood, silver checks, rubbed iron, crushed granite and snow."""
from layout import *
from PIL import Image
import numpy as np
rng=np.random.default_rng(50248)
def grid(w,h):
    global W,H,x,y
    W,H=w,h
    y,x=np.mgrid[:h,:w].astype('f')
    y=1-(y+.5)/h
    x=(x+.5)/w
def noise(w,h=None):
    a=rng.normal(size=(h or w,w)).astype('f')
    return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))
def sat(a):return np.clip(a,0,1)
def tone(c,v):return np.float32(c)*v[...,None]
def mix(a,b,f):return a+(np.float32(b)-a)*sat(f)[...,None]
def fall(x):return np.exp(-x*x)
def wood(i):
    # Knots bend the darker rings outward. End checks track the displaced grain.
    fine=noise(W,H)
    warp=.025*noise(12,3)+.008*noise(47,4)+.003*noise(150,6)
    t=y+warp
    knots=0
    for j in range(7):
        px,py=rng.uniform(.035,.965),rng.uniform(.09,.91)
        dx=(x-px)/rng.uniform(.006,.016)
        dy=(y-py+warp*.36)/rng.uniform(.051,.117)
        r=np.sqrt(dx*dx+dy*dy)
        t+=.109*dy*fall(r/2.05)
        knots+=-.59*fall(r/.93)+.205*np.sin(11*r)*fall(r/1.63)
        knots-=.33*fall(dy/.17)*fall(dx/3.4)
    wood=np.sin(110*t+noise(16,4))+np.sin(243*t+noise(46,5))*.49
    fissure=noise(18,96)+noise(80,88)*.53+fine*.21
    # Broad resin bands and dense latewood. Keep longitudinal detail legible in mipmaps.
    shade=.951+.124*wood+.064*noise(19,16)+.09*noise(24,53)+.081*noise(137,104)+.063*fine+knots
    shade+=.105*np.sin(30*t+noise(8,2)*.6)+.104*noise(10,7)
    shake=noise(26,3)*.011+warp*.31
    for a,z,span in ((.08,.31,.086),(.39,.61,.062),(.83,.24,.119),(.55,.39,.074)):
        xx=x-(a+.118*np.sin(7*i+z))
        yy=y+shake-z+.09*np.sin(i+a*4)
        b=fall(xx/span)
        shade-=.61*fall(yy/.018)*b
        shade+=.22*fall((yy+.025)/.014)*b
    shade-=.40*sat(fissure-1.15)
    for j in range(7):
        edge=x if j%2 else 1-x
        z=rng.uniform(.05,.95)
        shade-=.63*fall((y+warp*.45-z)/.013)*sat((rng.uniform(.03,.173)-edge)*24)
    # Individual boards bleach on their exposed top fibres and around splits.
    # The exposed seat has silvered faster than the upright rails.
    base=[(165,130,86),(175,139,93),(169,130,89),(123,93,57),(121,91,55),
          (123,91,55),(122,88,57),(139,103,67)][i]
    silver=.04+.14*noise(13,8)+.1*noise(46,32)+.43*fall((abs(y-.5)-.492)/.045)+.19*fall((abs(x-.5)-.499)/.016)
    out=mix(tone(base,shade),tone((159,138,113),shade),silver)
    # Delaminated varnish follows the winter checks. Long interrupted worn streaks.
    scars=noise(38,28)*.42+noise(13,48)*.65+noise(227,81)*.28+fine*.17
    out=mix(out,(181,154,115),sat(scars-1.25)*.7)
    out*= (1-.37*sat(-scars-.83))[...,None]
    # Under-cut chipped fibres.
    blend=sat(fine*.17+noise(108,63)*.33-.63)
    out=mix(out,(217,186,140),blend)
    # Rough lifted fibres and divots where the finish has flaked away.
    flecks=noise(440,62)+fine*.48
    patina=sat(.56+.37*scars+.24*noise(79,17))
    out+=tone((21,20,18),np.clip(flecks,-2.4,2.2)*patina)
    out=mix(out,(75,57,36),sat((-flecks-1.46)*1.8)*sat(fissure+.17)*.57)
    if i<6:
        A=(x-.5)*(1.98 if i<3 else 1.94)
        B=(y-.5)*(.16 if i<3 else .11)
        for u in FIX:
            r=np.hypot(A-u,B)
            out*= (1-.44*fall(r/.041)-.16*fall((A-u)/.081)*fall(B/.021))[...,None]
            # Weathered washer and hammered centre visible even on Low.
            out=mix(out,tone((58,49,42),1+fine*.09),sat((.022-r)*1100))
            out=mix(out,tone((144,146,143),.79+.26*B/.017+fine*.1),sat((.016-r)*1150))
            out+=tone((88,92,97),fall(np.hypot(A-u+.004,B-.006)/.006))
        if i<3:out=seat_frost(out,A,B+SEAT[i],i,fine)
    if i==5:
        # A discontinuous fringe of rime peeks over the top bevel.
        rim=.095+.02*noise(30,1)+.014*noise(160,6)+.012*fine
        f=sat((rim-(1-y))*52)*sat((.49-abs(x-.50))*42)
        out*=(1-.36*fall((y-.907)/.072))[...,None]
        out=mix(out,tone((207,218,229),1+fine*.061),f)
    return out
def seat_frost(out,X,Y,i,grain):
    # Hand-swept area through the centre. Conceal the geometric perimeter in
    # matching feathered snow, pressured drag lines and short trains of crumbs.
    loose=noise(300,26)+.61*grain
    crust=noise(134,14)+loose*.68
    d=np.full_like(x,10)
    for cx,cy,rx,ry,h,skew,phase in BANKS[:3]:
        u,v=(X-cx)/rx,(Y-cy-skew*(X-cx))/ry
        ang=np.arctan2(v,u)
        edge=1+.106*np.sin(ang*5+phase)+.064*np.sin(ang*9-2*phase)+.036*np.cos(ang*14+phase)
        d=np.minimum(d,(np.hypot(u,v)-edge)*min(rx,ry))
    d+=.0078*crust
    pressure=fall((Y+.092+.038*np.cos(X*5))/.095)*fall((X-.115)/.65)
    out*= (1-.36*fall(np.maximum(0,d)/.061)-.208*pressure)[...,None]
    edge=.5-abs(y-.5)
    # Moisture on the rounded edges shows the narrow drainage channels from above.
    out*= (1-.39*fall((edge-.071)/.061))[...,None]
    bank=sat((.011-d)*290)
    crumbs=sat((loose-1.16)*2.7)*fall(np.maximum(0,d)/.069)
    # Thin packed lines follow the seams in the larch.
    ridge=sat((.092-edge+.029*crust)*25)*sat(noise(17,1)*.49+.37)
    trace=sat((noise(22,73)+.3*grain-1.12)*2)*fall((X+.025)/.46)
    ice=tone((211,220,228),1+grain*.047+noise(294,37)*.021)
    mask=np.maximum.reduce([bank,crumbs,ridge*.52,trace*.65])
    if i==0:
        chips=sat((loose-1.24)*3.6)*fall((X+.629)/.3)
        mask=np.maximum(mask,chips)
    out=mix(out,ice,mask)
    return out
def cut(i):
    # Each board has its own pith position, ring spacing, medullary rays and checks.
    px,py=[(.27,-.24),(.83,.04),(-.07,-.082),(.76,.656),(.407,-.37),(.018,.58)][i]
    a=x-px
    b=(y-py)*.491
    angle=np.arctan2(b,a)
    grain=noise(W,H)
    r=np.hypot(a,b)+noise(6,5)*.015+noise(53,37)*.0032
    phase=r*[83,109,97,115,89,74][i]+np.sin(angle*5)*.65+.23*grain
    band=np.sin(phase)
    shade=1+.118*band+.081*np.sin(phase*2.13)+.118*grain+.081*noise(37,26)
    shade-=.172*fall((band+.69)/.297)
    shade+=.083*fall(np.sin(angle*36+.19*grain)/.27)
    for j in range(4):
        theta=.42+i*.79+j*1.45
        line=a*np.sin(theta)-b*np.cos(theta)+.003*noise(12,7)
        crack=fall(line/(.0028+.007*r))*sat((a*np.cos(theta)+b*np.sin(theta)-.21)*12)
        shade-=.61*crack
    edge=np.minimum.reduce((x,1-x,y*.43,(1-y)*.43))
    shade*=.99-.44*fall(edge/.023)+.17*fall((edge-.036)/.011)
    tint=[(128,96,60),(140,99,56),(125,93,58),(120,85,52),(130,91,54),(121,91,59)][i]
    return tone(tint,shade)
def granite():
    micro=noise(W,H)
    chips=noise(130,120)+micro*.48
    mottling=noise(11,9)+.43*noise(47,35)
    matrix=.967+mottling*.083+chips*.11+micro*.082
    matrix+=.34*sat(chips-1.33)-.3*sat(-chips-1.1)
    matrix*=1-.35*fall(y/.103)-.28*fall((1-y)/.137)
    return mix(tone((73,68,61),matrix),tone((106,93,76),matrix),sat(noise(23,24)-.68)*.55)
def iron():
    patina=noise(28,93)+.59*noise(67,234)+.34*noise(W,H)
    wear=patina*.08+noise(13,6)*.069+noise(W,H)*.091
    return mix(tone((62,59,54),1+wear+.34*fall((abs(x-.5)-.477)/.029)),
               tone((127,80,46),1+wear),sat(patina-1.18)*.46)
def snow():
    h=noise(122,71)*.068+noise(W,H)*.047+noise(22,15)*.035+noise(7,5)*.028
    # The lower edge of wind-packed snow cools in its own shadow. Tile foot
    # doubles as the return along the front and back lips of the narrow cap.
    out=tone((254,261,271),1+h)
    return mix(out,tone((148,165,183),1+h*1.9),fall((y-.004)/.117)+fall((y-.998)/.104))
def bake():
    TEMP.mkdir(exist_ok=True)
    atlas=Image.new('RGB',(2048,1024))
    def put(x,y,tile):atlas.paste(Image.fromarray(np.clip(tile,0,255).astype('uint8')),(x,y))
    grid(1536,128)
    for i in range(8):put(0,i*128,wood(i))
    grid(512,384);put(1536,0,granite())
    grid(512,256);put(1536,384,snow())
    grid(256,384);put(1536,640,iron())
    grid(128,64)
    for i in range(6):put(1792+128*(i%2),640+64*(i//2),cut(i))
    grid(256,192)
    put(1792,832,tone((150,151,146),.84+.26*y+.11*noise(W,H)+.05*noise(12,8)))
    atlas.save(TEMP/'larch005.jpg',quality=95,subsampling=0)
if __name__=='__main__':bake()
