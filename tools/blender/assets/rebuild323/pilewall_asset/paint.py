"""Rolled mill scale, iron bloom and layered silty tide marks."""
from PIL import Image
import numpy as np
R=np.random.default_rng(68114)
sat=lambda v:np.clip(v,0,1)
g=lambda v:np.exp(-v*v)


def mix(a,b,t):
    return a+(np.asarray(b)-a)*sat(t)[...,None]


def texture(name,w,h):
    def noise(s,t=None):
        img=R.standard_normal((max(2,int(h/(t or s))),max(2,int(w/s))),dtype='f')
        return np.asarray(Image.fromarray(img).resize((w,h),Image.Resampling.BICUBIC))
    v,u=np.mgrid[:h,:w].astype('f')
    x=(u+.5)/w
    y=1-(v+.5)/h
    grain=noise(1)
    chip=noise(2.3)
    rust=noise(5)
    patch=noise(12)
    bloom=noise(30)
    if name in ('pile','clutch'):
        drift=noise(65)
        run=noise(3,62)
        groove=noise(1,12)
        f=x*13%1
        edge=np.minimum.reduce([f,1-f,abs(f-.19),abs(f-.50),abs(f-.69)])
        # Oxidation under disturbed mill scale and the irregular buried zone.
        foot=.114+.027*bloom+.028*drift+.014*rust+.014*chip
        film=grain*.27+chip*.48+rust*.37+patch*.36+run*.25+bloom*.24+drift*.15
        abrasion=sat((film-1.08+.39*g(edge/.026))*2.1)
        buried=sat((foot-y)*6.8+.32*film)
        crimp=37*g(edge/.010)*sat(.66+.25*groove+.18*patch)
        q=9*grain+5*groove+3*run+4*patch+4*bloom+2*drift+5*chip+crimp
        if name=='clutch':
            q+=23*g(np.minimum(y,1-y)/.068)-11
            buried=sat((.145-x+.02*film)*7)
        base=np.array([83,81,80] if name=="pile" else [68,64,60],'f')+q[...,None]
        base=mix(base,[158,109,74],.82*abrasion)
        base=mix(base,[118,78,48],.75*buried)
        base+=((13*chip+17*rust+20*grain+13*patch)*buried)[...,None]
        return base
    q=12*grain+8*chip+6*rust+7*patch+6*bloom
    shade={'web':(150,114,88),'edge':(128,90,64),'rim':(77,66,55),'bracket':(103,73,52),
           'plate':(132,91,62),'strap':(128,87,54),'bolt':(99,76,55)}[name]
    edge=np.minimum(y,1-y)
    q+=37*g((edge-.039)/.035)-22*g(edge/.016)
    base=np.array(shade,dtype='f')+q[...,None]
    base=mix(base,[70,63,61],sat((.4*grain+.3*chip+.5*patch+.4*bloom-1.09)*2.3))
    if name in ('plate','strap'):
        for c in (.5-.097/.368,.5+.097/.368) if name=='plate' else (.18/2.74,1-.16/2.74):
            for d in (.5-.077/.3,.5+.077/.3):
                a=(x-c)*(.368 if name=='plate' else 2.74)
                b=(y-d)*(.3 if name=='plate' else .32)
                r=np.hypot(a,b)
                base-=((61*g((r-.036)/.012)+23*g((r-.045)/.022)))[...,None]
                base+=((61*g((r-.026)/.008)+30*g(r/.025))*np.clip((b+.012)/.026,-1,1))[...,None]
    return base


def generate(work):
    layout={'pile':(0,0,2048,1504),'web':(0,1504,2048,115),'edge':(0,1619,2048,91),
            'clutch':(0,1710,2048,96),'strap':(0,1806,900,134),'rim':(0,1940,900,108),
            'bolt':(900,1806,240,242),'plate':(1140,1806,302,242),'bracket':(1442,1806,606,242)}
    im=Image.new('RGB',(2048,2048))
    charts={}
    for name,(x,y,w,h) in layout.items():
        tile=texture(name,w-10,h-10)
        tile=np.pad(np.uint8(np.clip(tile,0,255)),((5,5),(5,5),(0,0)),mode='edge')
        im.paste(Image.fromarray(tile),(x,y))
        charts[name]=(x+5,y+5,w-10,h-10)
    im.save(work/'068.jpg',quality=91,subsampling=1)
    return charts
