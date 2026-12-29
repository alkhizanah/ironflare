"""Paint irregular heartwood, silver checks, rubbed iron, sawn end grain and snow."""
from plan import *
from PIL import Image
import numpy as np
rng=np.random.default_rng(42075)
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
def grain(i,post):
    # Vertical boards have the same longitudinal coordinate as the planks.
    fine=noise(W,H)
    warp=.013*noise(9,4)+.006*noise(41,4)+.004*noise(180,6)
    t=y+warp
    knots=0
    for j in range(4 if post else 3):
        px,py=rng.uniform(.06,.95),rng.uniform(.17,.87)
        if not post and not j:
            px,py=[(.689,.36),(.202,.571),(.139,.413)][i%3]
        dx=(x-px)/rng.uniform(.009,.027)*(.89 if not post else 2.4)
        dy=(y-py+.42*warp)/rng.uniform(.045,.127)
        r=np.hypot(dx,dy)
        t+=.093*dy*fall(r/2.27)
        knots+=-.63*fall(r/.87)+.26*np.sin(10*r+.2*fine)*fall(r/1.98)-.32*fall(dy/.169)*fall(dx/3.3)
    bands=100*t+noise(9,6)*1.6
    late=np.sin(bands)+.55*np.sin(2.27*bands+.32*noise(43,18))
    streak=noise(17,56)+noise(65,74)*.56
    shade=.97+.138*late+.105*streak+.117*noise(11,9)+.077*noise(84,74)+.084*fine+knots
    shade+=.108*np.sin(24*t+noise(6,4))
    for j in range(8):
        xx=x if j%2 else 1-x
        split=y-rng.uniform(.02,.98)+warp*.51+.013*noise(17,4)
        taper=sat((rng.uniform(.064,.28)-xx)*17)
        shade+=(-.73*fall(split/.014)+.28*fall((split-.021)/.009))*taper
    shade-=.51*sat(-streak-1.12)
    age=.09+.094*noise(13,11)+.059*noise(81,39)+.37*fall((abs(y-.5)-.496)/.049)
    if post:
        rgb=(78,53,36) if not i else (88,60,41)
    else:
        rgb=[(128,90,54),(120,82,49),(130,90,52),(94,73,54),(91,68,52),(94,71,53)][i]
    a=mix(tone(rgb,shade),tone((140,123,99),shade),age)
    # End checking and iron stains below the fastener positions.
    a=mix(a,(193,151,107),.76*sat(.66*fine+.4*noise(360,83)-1.12))
    if not post:
        l,r,z,side=PLANKS[i%3]
        u=l+x*(r-l)
        if i>=3:a*=(1-.32*fall(u/.15))[...,None]
        for s in (-1,1):
            dx=u-s*.134
            margin=np.maximum(abs(dx)-.032,abs(y-.5)*.22-.034)
            a*=(1-.61*fall(sat(margin)/.016)-.19*fall((dx+.004*noise(5,5))/.011)*sat((.43-y)*7))[...,None]
        a*=(1-.35*fall(y/.047)-.38*fall((1-y)/.067)+.29*fall((y-.069)/.023))[...,None]
        frost=sat((y-.979+noise(49,2)*.029+.027*fine)*80)
        frost*=sat((r-u-.06)*210 if side>0 else (u-l-.06)*210)
        a=mix(a,(237,239,243),frost*.88)
    else:
        a*=(1-.49*fall(x/.077)-.36*fall((1-x)/.042))[...,None]
        for l,r,z,_ in PLANKS:
            if i==0:a*=(1-.72*fall((x*2.15+.4-z)/.14))[...,None]
    return a
def rivet(a,u,v,r):
    d=np.hypot(u,v)
    a*= (1-.59*fall((d-r)/(.3*r)))[...,None]
    hot=fall((u+.3*r)/(.41*r))*fall((v-.42*r)/(.43*r))
    s=.55+.31*v/r+.5*hot+.44*fall((d-.89*r)/(.12*r))+.13*noise(W,H)
    return mix(a,tone((161,164,167),s),sat((r-d)*270))
def draw(tag):
    if tag.startswith('board'):return grain(int(tag[-1]),False)
    if tag.startswith('post'):return grain(int(tag[-1]),True)
    g=noise(W,H)
    a=noise(34,19)
    if tag=='snow':
        q=1.049+.083*g+.096*a+.055*noise(19,11)-.30*fall(y/.15)
        return tone((233,241,255),q)
    if tag=='end':
        radius=np.hypot(.52*(x+.25),y-.17)+.018*noise(8,13)+.008*g
        return tone((126,88,52),.94+.237*np.sin(83*radius)+.147*g+.145*a-.58*fall((y-.42-.127*x)/.024)-.31*fall((y-.801+.23*x)/.018))
    edge=np.minimum(.5-abs(x-.5),.5-abs(y-.5))
    shade=.95+.19*g+.133*a+.12*noise(7,7)+.51*fall((edge-.047)/.022)-.5*fall(edge/.036)
    col={'socket':(65,67,70),'nut':(69,65,57),'strap':(91,91,87),'rim':(69,68,65),'head':(103,101,98)}[tag]
    out=tone(col,shade)
    out=mix(out,(130,78,45),.53*sat(noise(28,43)+.28*g-1.13))
    if tag=='nut':out=rivet(out,x-.5,y-.5,.292)
    if tag=='socket':
        out=rivet(out,x-.5,y-.538,.128)
        out*=(1-.34*fall(y/.29))[...,None]
    if tag=='strap':
        for j in (-.134,.134):
            out=rivet(out,(x-.5)*.35-j,(y-.5)*.092,.023)
    return out
TMP.mkdir(exist_ok=True)
atlas=Image.new('RGB',(1024,1024))
for m,(a,b,w,h) in PATCH.items():
    grid(w,h)
    atlas.paste(Image.fromarray(np.uint8(np.clip(draw(m),0,255))),(a,b))
atlas.save(TMP/(ID+'.jpg'),quality=96,subsampling=0)
