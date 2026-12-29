"""Seeded alpine castings and prismatic reflector maps for the twin floodlight."""
from pathlib import Path
import numpy as np
from PIL import Image

D=Path('/home/siduck/ssd/tmp/flood_mif')
D.mkdir(exist_ok=True)
rng=np.random.default_rng(21417)

def canvas(w,h=None):
    global W,H,x,y
    W,H=w,h or w
    y,x=np.mgrid[0:H,0:W].astype('f')
    y/=H
    x/=W

def n(w,h=None):
    d=rng.normal(size=(h or w,w)).astype('f')
    return np.asarray(Image.fromarray(d).resize((W,H),Image.Resampling.BICUBIC))

def g(x):
    return np.exp(-x*x)

def tint(c,f):
    return np.float32(c)*f[:,:,None]

def mix(a,b,f):
    return a+(np.float32(b)-a)*np.clip(f,0,1)[:,:,None]

def write(k,im):
    Image.fromarray(np.uint8(np.clip(im,0,255))).save(D/(k+'.jpg'),quality=94,subsampling=0)

def cast(c):
    f=1+.067*n(8,6)+.071*n(31,24)+.104*n(96,75)+.129*n(W,H)
    f+=.36*np.maximum(n(138,95)+.77*n(344,234)-1.76,0)
    rust=np.clip(.73*n(67,53)+.61*n(141,128)+.31*n(W,H)-2.0,0,1)
    return mix(tint(c,f),tint((127,79,42),f),rust)

def bolt(a,u,v,r):
    i,j=(x-u)/r,(y-v)*H/(r*W)
    t=np.arctan2(j,i)
    d=np.hypot(i,j)
    a*=1-.60*g((d-1.13)/.32)[:,:,None]
    metal=tint((164,150,133),1+.20*np.sin(t-.6)+.08*n(W,H)-.79*g((d-.76)/.08)+.47*g((d-.98)/.049))
    hexagon=d*np.cos((t+np.pi/6)%(np.pi/3)-np.pi/6)
    metal=mix(metal,tint((140,135,126),1-.55*g((hexagon-.61)/.056)+.16*np.sin(t*6)+.07*n(W,H)),(hexagon<.65))
    a[:]=mix(a,metal,(1.05-d)*54)

def optics():
    canvas(512)
    u,v=2*x-1,2*y-1
    t=np.arctan2(v,u)
    d=np.hypot(u,v)
    # Pressed flutes break up the reflected bowl and the silvered facets.
    radius=d+.006*np.sin(86*t)+.003*n(13)
    f=.87+.085*n(19)+.055*n(72)+.046*n(260)+.056*n(W)
    f+=.11*np.sin(26*t+radius*2.9)*g((d-.61)/.34)+.078*np.cos(81*t)*g((d-.74)/.22)
    f+=.077*np.sin(x*376+5*d)+.041*np.cos(y*229-1.4*d)+.054*np.sin(177*radius)
    f+=.49*g((radius-.762)/.043)-.45*g((radius-.89)/.042)+.28*g((radius-.933)/.017)
    f+=.57*g((d-.18)/.06)+.67*g(u/.09)*g((v-.105)/.11)
    f+=.73*g((u+.38)/.32)*g((v-.21-.26*u)/.11)+.37*g((u-.45)/.29)*g((v-.37+.1*u)/.16)
    f*=1-.37*g((v+.84)/.45)
    write('Optic',tint((155,157,166),f))
    canvas(512)
    d=2*np.hypot(x-.5,y-.5)
    t=np.arctan2(y-.5,x-.5)
    f=1+.17*np.cos(t+.7)+.11*np.sin(2*t)+.091*n(288)+.071*n(W)
    f*=1-.60*g((d-.828)/.021)+.40*g((d-.876)/.014)-.66*g((d-.987)/.019)
    a=tint((143,140,136),f)
    for k in range(4):
        bolt(a,.5+.456*np.cos(k*np.pi/2),.5+.456*np.sin(k*np.pi/2),.021)
    write('Bezel',a)

def panels():
    canvas(512,420)
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y)*.83)
    for k in ('Cowl','Fins','Door','Case'):
        a=cast({'Cowl':(79,78,77),'Fins':(70,69,68),'Case':(95,95,94)}.get(k,(112,112,111)))
        a*= (1-.59*g((edge-.035)/.012)+.72*g((edge-.018)/.009)-.43*g((edge-.058)/.023))[:,:,None]
        a*= (1-.47*g(y/.129)-.23*g((y-.984)/.066))[:,:,None]
        if k=='Fins':
            f=1-.13*g((x-.49)/.49)
            t=((x-.143)*10)%1
            inside=(x>.113)&(x<.888)&(y>.107)&(y<.873)
            f+=inside*(1.04*g((t-.24)/.088)-.36*g((t-.6)/.18)+.54*g((t-.15)/.278))
            a*=f[:,:,None]
            q=np.hypot((x-.5)/.078,(y-.79)/.106)
            a=mix(a,tint((114,107,98),1+.19*n(W,H)-.85*g((q-.65)/.24)),q<1)
        if k=='Cowl':
            q=np.hypot(x-.5,(y-.5)*.83)
            a*=(1-.77*g((q-.377)/.046)+.25*g((q-.40)/.009))[:,:,None]
        for u in [.078,.922]:
            for v in [.088,.912]:
                bolt(a,u,v,.029)
        if k=='Door':
            b=cast((165,150,131))
            q=np.maximum(np.abs((x-.862)/.091),np.abs((y-.512)/.067))
            a*=1-.82*g((q-1)/.26)[:,:,None]
            a=mix(a,b*(1-.51*g((q-.93)/.063))[:,:,None],q<1)
            bolt(a,.858,.513,.033)
        write(k,a)
    canvas(256)
    a=cast((107,105,100))
    bolt(a,.5,.5,.451)
    write('Nut',a)
    # A two-piece pressure casting with an oxidized gasket and rubbed return.
    canvas(320,320)
    a=cast((74,75,76))
    f=1-.47*g((x-.15)/.023)+.42*g((x-.185)/.018)-.53*g((x-.84)/.017)+.48*g((x-.866)/.016)
    f*=1-.49*g((y-.05)/.03)-.32*g((y-.93)/.036)+.29*g((y-.10)/.017)
    a*=f[:,:,None]
    for pos in [.1,.9]:
        for v in [.132,.875]:bolt(a,pos,v,.036)
    write('Cheek',a)

def stock():
    canvas(384,768)
    f=1+.063*n(32,9)+.031*n(81,15)
    a=cast((70,69,71))*f[:,:,None]
    write('Mast',a)
    canvas(384)
    for k,c in {'Graphite':(63,62,62),'Zinc':(133,129,123),'Rubber':(22,21,23),'Weather':(94,92,89)}.items():
        write(k,cast(c))
    canvas(384,96)
    edge=np.minimum(y,1-y)
    a=cast((157,156,156))
    a*=(1-.62*g((edge-.042)/.034)+.47*g((edge-.115)/.026))[:,:,None]
    for t in [.127,.375,.625,.875]:
        bolt(a,t,.51,.038)
    write('Collar',a)
    canvas(512)
    f=1+.079*n(11)+.068*n(38)+.107*n(119)+.14*n(271)+.11*n(W)
    f-=np.clip((n(114)+.72*n(384)-1.46)*.39,0,.7)
    write('Rock',tint((76,70,61),f))
    frost=f+.056*n(137)+.12*n(38)
    dust=np.clip((.31-y-.25*(x-.16)+.12*n(5)+.11*n(47)+.11*n(274)+.08*n(W))*4,0,1)
    write('Deck',mix(tint((95,87,79),frost),tint((214,215,225),1+.05*n(244)),dust))
    canvas(256)
    write('Snow',tint((253,254,255),1.032+.051*n(11)+.050*n(46)+.060*n(188)+.031*n(W)))

if __name__=='__main__':
    optics()
    panels()
    stock()
