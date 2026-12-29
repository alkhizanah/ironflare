"""Paint irregular heartwood, silver checks, rubbed iron, sawn end grain and snow."""
from plan import *
from PIL import Image
import numpy as np
rng=np.random.default_rng(33098)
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
    base=[(188,141,97),(151,110,76),(158,118,79),(160,119,78),(151,109,71),(169,131,93),(161,121,83),(98,71,50)][i]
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
    if 1<=i<=4:
        out*=(1-.48*fall(x/.103)-.35*fall((x-.98)/.095))[...,None]
        d=np.hypot((x-.394)*1.463,(y-.5)*.11)
        out*=(1-.64*fall(d/.021))[...,None]
        out=mix(out,(54,50,45),sat((.018-d)*720))
    if i==0:
        for u in PEGS:
            dx=(x-.5)*1.98-u
            slot=fall(dx/.052)*fall((y-.29)/.44)
            out*=(1-.77*slot)[...,None]
        out*=(.862+.201*y)[...,None]
    if i in (5,6):
        for u in (.059,.941):
            d=np.hypot((x-u)*1.68,(y-.5)*.092)
            out=mix(out,(48,45,44),sat((.014-d)*660))
            out=mix(out,tone((145,147,143),1+fine*.15),sat((.009-d)*660))
        ice=sat((y-.94+.016*noise(30,2)+.023*fine)*46)
        out=mix(out,tone((232,234,237),1+.063*fine),ice)
        out*=(1-.29*fall((abs(x-.5)-.436)/.032))[...,None]
    if i==7:
        out*=(1-.38*fall((abs(x-.5)-.201)/.067))[...,None]
        out=mix(out,(223,223,217),sat((y-.963+.021*fine)*73)*.79)
    return out
def cut(m):
    fine=noise(W,H)
    r=np.hypot(x-.44,y-.39)+.018*noise(5,5)+.009*fine
    s=1+.125*np.cos(r*79)+.107*np.cos(r*143)+.12*fine+.082*noise(49,61)+.12*noise(7,7)
    a=np.arctan2(y-.39,x-.44)+.019*noise(8,9)
    for theta in ((.55,2.04,-1.29) if m=='dark' else (.17,3.09,-1.81,1.82)):
        s-=.73*fall((a-theta)/.042)
    s+=.36*fall((abs(x-.5)-.47)/.031)+.28*fall((abs(y-.5)-.467)/.022)
    out=tone((134,98,63) if m=='end' else (72,57,44),s)
    if m!='end':
        out=mix(out,tone((234,234,226),1+fine*.079),sat((y-.952+.034*fine+.017*noise(11,5))*39))
    return out
def draw(m):
    if m=='shaft':return wood(0)
    if m.startswith('leg'):return wood(1+int(m[-1]))
    if m.startswith('rail'):return wood(5+int(m[-1]))
    if m.startswith('peg'):return wood(7)
    if m in ('end','dark','dark2'):return cut(m)
    q=noise(W,H)
    if m=='snow':
        return tone((251,252,255),1.036+.037*q+.041*noise(37,26)+.027*noise(13,6)-.064*fall(y/.15))
    d=.5-np.maximum(abs(x-.5),abs(y-.5))
    s=.976+.137*q+.09*noise(11,15)+.37*fall((d-.046)/.024)-.46*fall(d/.043)
    if m=='strap':
        r=np.hypot(x-.5,y-.5)
        s-=.61*fall((r-.155)/.068)
        s+=.51*fall(r/.108)
    return mix(tone((106,102,97) if m=='strap' else (170,168,162),s),(93,56,35),sat(.31*q+.46*noise(16,18)-.69))
TMP.mkdir(exist_ok=True)
atlas=Image.new('RGB',(1024,1024))
for m,(a,b,w,h) in PATCH.items():
    grid(w,h)
    atlas.paste(Image.fromarray(np.uint8(np.clip(draw(m),0,255))),(a,b))
atlas.save(TMP/(ID+'.jpg'),quality=96,subsampling=0)
