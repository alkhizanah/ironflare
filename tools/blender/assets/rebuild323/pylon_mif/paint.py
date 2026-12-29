"""Weathered enamel, dark hot-dipped steel and worn granite on one atlas."""
from plan import TMP,PATCH
from PIL import Image
import numpy as np
TMP.mkdir(exist_ok=True)
rng=np.random.default_rng(23192)
atlas=Image.new('RGB',(1024,1024))
def sat(t):return np.clip(t,0,1)
def n(w,h=None):
    a=rng.normal(size=(h or w,w)).astype('f')
    return np.array(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))
def mix(a,b,t):return a+(np.float32(b)-a)*sat(t)[...,None]
def g(t):return np.exp(-t*t)
def tone(c,t):return np.float32(c)*t[...,None]
def nut(out,x0,y0,r):
    a=(x-x0)*W/r;b=(y-y0)*H/r
    d=np.hypot(a,b)
    out=mix(out,(55,42,38),sat(1.4-d)*.89+.45*g((d-.87)/.67))
    out=mix(out,tone((154,150,134),1+.27*b-.19*a+.12*grit),sat(12*(.82-d)))
    return mix(out,tone((62,60,54),1+.25*b+.17*grit),sat(9*(.49-d)))
def draw(m):
    edge=np.minimum(np.minimum(x,1-x)*W,np.minimum(y,1-y)*H)
    wear=sat(.4*n(14,8)+.31*n(67,43)+.42*grit-.89)
    rust=sat(.51*n(15,5)+.31*grit+.46*wear-.99)
    lum=1+.108*n(10,20)+.11*n(68,70)+.164*grit
    if m=='snow':
        return tone((254,254,254),1.03+.035*grit+.032*n(63,28)+.023*n(14,5)-.072*g(y/.21))
    if m=='stone':
        a=n(15,4)*.17+n(31,15)*.106+n(66,27)*.15
        vein=np.abs(y-.45+.14*n(7,4)+.06*n(34,25)+.024*grit)
        fault=abs((x*3.6+.07*n(7,6)+.032*grit+.08)%1-.5)
        lum+=.14*n(201,61)+a-.22*g(vein/.037)-.33*g(fault/.023)-.34*g(y/.17)
        out=tone((87,77,63),lum)
        return mix(out,(206,200,187),sat(.87*n(112,22)+.83*grit-1.17)*.59)
    if m=='grate':
        a=(x*21)%1;b=(y*14)%1
        return tone((115,116,108),(.23+.72*np.maximum(a<.21,b<.23)+.28*g((b-.2)/.06))*lum)
    if m=='dish':
        r=np.hypot(x-.5,y-.5)*2
        out=tone((74,95,118),(1+.21*x-.29*y-.42*g((r-.34)/.21)+.32*g((r-.85)/.052))*(.48+.52*lum))
        out=mix(out,(34,37,36),sat(95*(r-.91)))
        out=mix(out,(148,154,157),g((r-.904)/.022))
        out=nut(out,.5,.5,44)
        return mix(out,tone((174,175,173),lum),sat((.169-r)*75))
    if m=='tread':
        rim=abs(y-.5)
        out=mix(tone((30,32,34),lum),tone((75,98,122),lum),sat((rim-.19)*35))
        return out*(1+.32*g((rim-.24)/.038)+.28*g((rim-.478)/.025))[...,None]
    c={'beam':(47,52,43),'plate':(149,114,39),'shaft':(55,62,52),'dark':(36,38,36),
       'steel':(145,144,139),'brace':(59,65,58),'band':(58,65,57),'frame':(69,78,70)}[m]
    lum=.93+.07*lum if m=='plate' else lum
    if m=='shaft':
        lum=.61+.39*lum+.069*n(93,222)+.041*n(54,16)+.057*n(6,6)
        for height in (.66,3.57,6.47,7.21,8.98):
            lum-=.36*g(((y*8.66+.5)-height)/.125)
    else:lum+=.33*g((edge-6)/2.3)-.23*g(edge/3.7)
    out=tone(c,lum)
    out=mix(out,(164,161,151),.72*wear)
    out=mix(out,(114,66,40),.45*rust)
    if m=='plate':
        out*= (1-.4*g((edge-7)/2.5))[...,None]
        for u in (.08,.92):
            for v in (.075,.925):out=nut(out,u,v,9)
    if m in ('beam','frame','brace'):
        for u in (.04,.96):
            for v in (.21,.79):out=nut(out,u,v,8)
    if m=='band':
        out*=(1-.53*g((y-.49)/.085)+.47*g((y-.59)/.051))[...,None]
        for i in range(10):out=nut(out,(i+.5)/10,.67,16)
    return out
for m,(l,t,W,H) in PATCH.items():
    y,x=np.mgrid[:H,:W].astype('f');x=(x+.5)/W;y=1-(y+.5)/H
    grit=n(W,H)
    atlas.paste(Image.fromarray(np.uint8(np.clip(draw(m),0,255))),(l,t))
atlas.save(TMP/'029.jpg',quality=95,subsampling=0)
