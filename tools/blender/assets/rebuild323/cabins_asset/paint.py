"""Coated steel and weathered galvanized strip. All coordinates in chart space."""
import numpy as np
from PIL import Image

CHARTS = {
    "wall": (0,0,864,680), "end": (864,0,1184,680),
    "roof": (0,680,768,760), "door": (768,680,384,760),
    "glass": (1152,680,448,392), "smoke": (1600,680,448,392),
    "grip": (1152,1072,896,368),
    "channel": (0,1440,1024,123), "coping": (1024,1440,1024,123),
    "post": (0,1563,1024,144), "steel": (1024,1563,1024,144),
    "yellow": (0,1707,1024,128), "nosing": (1024,1707,1024,128),
    "bracket": (0,1835,225,213), "plate": (225,1835,225,213),
    "fold": (450,1835,322,213), "rubber": (772,1835,180,213),
    "jamb": (952,1835,300,213), "trim": (1252,1835,536,213),
    "flute": (1788,1835,260,213)
}
rng=np.random.default_rng(50293)
def sat(x): return np.clip(x,0,1)
def mix(a,b,w): return a+(np.asarray(b)-a)*sat(w)[...,None]
def g(x): return np.exp(-x*x)

def chart(name,w,h):
    y,x=np.mgrid[:h,:w].astype('f')
    x=(x+.5)/w
    y=(y+.5)/h
    def noise(px,py=None):
        arr=rng.standard_normal((max(2,int(h/(py or px))),max(2,int(w/px))),dtype=np.float32)
        return np.array(Image.fromarray(arr).resize((w,h),Image.Resampling.BICUBIC))
    grain=noise(1)
    small=noise(4)
    spots=noise(12)
    broad=noise(46)
    drip=noise(3,99)
    edge=np.minimum(np.minimum(x,1-x)*w,np.minimum(y,1-y)*h)
    wear=.65*grain+.51*small+.39*spots+.31*drip
    dirt=3.8*broad+2.8*spots+2.4*grain+1.1*small+3.2*drip
    def fixings(a,ux,vy,r):
        u=(ux*w)/r
        v=(vy*h)/r
        rad=np.hypot(u,v)
        sh=g((np.hypot(u-.12,v-.42)-1)/.42)
        a*=1-.61*sh[...,None]
        bolt=(143+33*np.cos(np.arctan2(u,v)*6)-47*v-61*g((rad-.75)/.09)+15*grain)
        return mix(a,bolt[...,None],(1-rad)*19)
    if name in ("wall","end","flute"):
        n={"wall":12,"end":18,"flute":1}[name]
        t=x*n+.001*drip
        joint=t-np.round(t)
        a=mix(np.array([175,174,174]),[62,84,99],(y-.744)*h)
        if name!="flute":
            ribs=38*g((joint+.036)/.031)-39*g((joint-.021)/.021)-12*g((joint-.061)/.044)
            ribs+=14*g((joint+.449)/.023)-9*g((joint+.425)/.019)
            ribs+=3.6*np.sin(x*n*2.47)
            a=a+(ribs*1.27+dirt+((6-6*sat((y-.704)*52)) if name=="wall" else 0))[...,None]
            a*=1-(.19*g(y/.048)+.18*g((1-y)/.049)+.19*g(x/.024)+.19*g((1-x)/.024))[...,None]
            for v in [.031,.254,.957]:
                a=fixings(a,joint/n,y-v,1.79)
            stain=sat(1.42*drip+.52*small+.59*spots+.3*grain-1.5)
            a*=1-(stain*.17*(g(y/.27)+g((1-y)/.26)))[...,None]
            a=mix(a,[158,147,123],(wear-1.27)*1.6*sat((y-.84)*10))
        return a
    if name=="roof":
        t=(x*12+.5)%1-.5
        v=(y*6+.5)%1-.5
        tone=11*g((t+.032)/.035)-22*g((t-.019)/.022)-13*g(v/.009)
        a=np.array([115,146,164])+(dirt*1.44+tone-22*g(edge/6))[...,None]
        return fixings(a,t/12,v/6,2.1)
    if name in ("glass","smoke"):
        skyline=.54+.1*noise(91,250)+.03*noise(32,170)
        sky=6*noise(65,38)+4*noise(120,100)
        buildings=9*noise(67,290)+4*noise(22,560)
        tones=sky*(1-y)+buildings*sat((y-skyline)*10)
        tones+=-17*y+13*x-14*g(edge/17)+1.4*drip+1.2*grain
        fog=sat(1.5-y-x)
        return np.array([53,68,74] if name=="glass" else [79,94,103])+(tones+9*fog)[...,None]
    if name=="door":
        a=np.array([114,136,147])+(dirt-28*g(edge/6)-9*g((1-y)/.062))[...,None]
        a=mix(a,[110,112,112],(.85*wear-.95)*sat((y-.81)*7))
        return a
    if name=="grip":
        u=x*69
        v=y*27
        bar=np.abs((u+.5)%1-.5)
        cross=np.abs((v+.5)%1-.5)
        tread=79+67*sat((.19-bar)*18)+28*sat((.09-cross)*24)-34*g((bar-.22)/.071)
        return np.array([0,2,5])+(tread+7*grain+5*broad)[...,None]
    bases={"trim":(243,243,239),"rubber":(21,26,30),"jamb":(56,68,75),
           "post":(48,53,57),"coping":(126,151,165),"fold":(144,164,176),
           "steel":(108,111,111),"bracket":(91,93,90),"nosing":(111,111,112),
           "plate":(105,107,105),"channel":(119,124,124),"yellow":(255,185,0)}
    tone=dirt*(.52 if name in ("jamb","rubber","trim") else 1.69)
    if name in ("channel","coping","nosing"):
        tone+=-31*g((y-.105)/.1)+22*g((y-.163)/.03)-27*g((1-y)/.086)
        tone+=26*g((y-.89)/.033)
        if name=="coping": tone+=19*g((y-.43)/.038)-29*g((y-.50)/.042)
    a=np.array(bases[name])+tone[...,None]
    if name in ("channel","nosing","coping"):
        t=(x*8+.5)%1-.5
        a=fixings(a,t/8,y-.63,3)
    if name in ("bracket","plate"):
        a=fixings(a,abs(x-.5)-.261,abs(y-.5)-.277,22)
    if name not in ("trim","rubber"):
        s=sat(.52*spots+.53*grain+.66*small+.77*g(edge/5)-1.68)
        a=mix(a,[100,68,38] if name!="yellow" else [97,88,76],s)
        a+=(11*g((edge-2.6)/1.52)-14*g(edge/1.5))[...,None]
    return a

def generate(tmp):
    im=Image.new("RGB",(2048,2048))
    charts={}
    for name,(x,y,w,h) in CHARTS.items():
        tile=chart(name,w-12,h-12)
        tile=np.pad(np.uint8(np.clip(tile,0,255)),((6,6),(6,6),(0,0)),mode="edge")
        im.paste(Image.fromarray(tile),(x,y))
        charts[name]=(x+6,y+6,w-12,h-12)
    im.save(tmp/"050.jpg",quality=93,subsampling=1)
    return charts
