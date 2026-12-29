"""Mineral-flecked form faces, iron-oxide bleed and pinholes in porous cement."""
from PIL import Image
import numpy as np

TIES=[(j-2+.2495+shift,z) for j in range(4) for shift,z in
      ((0,.70),(.5,2.4),(0,4.01),(.5,5.71))]
R=np.random.default_rng(52066)
sat=lambda v:np.clip(v,0,1)
g=lambda v:np.exp(-v*v)

def mix(a,b,m):
    return a+(np.asarray(b)-a)*sat(m)[...,None]

def texture(name,w,h):
    v,u=np.mgrid[:h,:w].astype('f')
    x=(u+.5)/w
    y=1-(v+.5)/h
    def noise(s,t=None):
        img=R.standard_normal((max(2,int(h/(t or s))),max(2,int(w/s))),dtype='f')
        return np.asarray(Image.fromarray(img).resize((w,h),Image.Resampling.BICUBIC))
    dust=noise(1)
    grain=noise(2.2)
    chips=noise(4)
    film=noise(8)
    scum=noise(18)
    mottling=noise(56)
    brine=noise(122)
    if name in ('iron','cut','anchor'):
        q=15*dust+16*grain+9*chips+15*film+12*scum
        if name=='anchor':
            edge=np.minimum(np.minimum(x,1-x)*w,np.minimum(y,1-y)*h)
            q=q*.63-39*g(edge/12)+27*g((edge-5)/2)
            return np.array([158,117,74])+q[...,None]
        if name=='iron':
            t=(y*13+.41*np.sin(x*np.pi*2))%1
            q+=45*g((t-.41)/.12)-56*g((t-.63)/.13)
        return np.array([106,65,35])+q[...,None]
    wide=name in ('front','rear')
    patches=.3*brine+.36*mottling+.16*scum+.1*film
    vein=noise(2,38)
    runoff=noise(8,119)
    micro=noise(1.6,14)
    q=10*dust+6*grain+3*chips+3*film+4*patches+1.7*scum
    q+=1.7*micro+2*vein+2*runoff
    pores=sat((.75*grain+.55*chips+.65*dust-.38*film-2.14)*1.13)
    q+=23*np.roll(pores,1,axis=0)-72*pores
    voids=sat((chips*.72+grain*.41+film*.42+.19*dust-1.99)*1.85)
    q+=41*np.roll(voids,2,axis=0)-103*voids
    if name in ('top','base'):
        return np.asarray([143,135,121])+q[...,None]
    base={'front':(152,149,131),'rear':(168,164,155),
          'left':(148,144,125),'right':(171,166,154)}[name]
    z=y*6.4
    e=np.minimum(x,1-x)*w
    if wide:
        # Fine streaks at the board joints, interrupted by flecks of chipped paste.
        X=x*4-2
        mould=np.mod(X+.5,1)-.5
        col=np.minimum(3,np.floor(x*4).astype('i'))
        lift=(z>3.28).astype('i')
        variation=np.array([[-3,2,-1,4],[3,-2,2,-1]],dtype='f')
        q+=variation[lift,col]
        if name=="front": q-=6*(1-lift)
        q+=2.2*np.sin(81*X+1.2*runoff)+3*g(((X*5+.5)%1-.49)/.05)
        j=mould*w/4+.58*film+.32*grain+.53*runoff+.36*scum
        q+=(-66*g(j/1.36)+27*g((j-2.1)/1.58)-12*g((j+1.3)/4.5))*sat(.78+.13*mottling+.18*grain+.14*film)
        # Texture and geometry share exactly the measured shutter-tie centres.
        for a,b in TIES:
            i=int((a+2)*w/4)
            k=int((1-b/6.4)*h)
            box=np.s_[k-27:k+29,i-24:i+26]
            r=np.hypot(X[box]-a,z[box]-b)
            r+=.0017*grain[box]+.0015*chips[box]
            shadow=sat((.053-r)*240)
            q[box]+=-24*g((r-.056)/.004)+14*g((r-.063)/.005)-47*shadow
            q[box]+=-17*g(r/.029)
            q[box]-=sat((z[box]-b)*21)*22*g((r-.041)/.014)
            q[box]+=sat((b-z[box])*22)*33*g((r-.048)/.011)
        for a in (-1.498,0,1.498):
            q-=19*g((X-a)/.161)*g((z-3.03)/.058)
    # At the cold joint the shutter leaked a few millimetres of paste.
    j=(z-3.278)*h/6.4+.55*chips+.63*scum+.45*grain
    q+=-44*g(j/1.8)-11*g(j/5.5)+21*g((j+2.3)/1.44)
    q+=-9*g(e/4)+9*g((e-3.5)/2.4)
    paste=np.array(base)+q[...,None]
    bleed=sat((-1.4+runoff+.34*chips+.32*scum))*sat((z-5.55)*1.34)
    if wide:
        for a in range(-4,5):
            line=X-a*.45425-.006*scum-.002*grain-.005*runoff
            bleed+=g(line/.015)*g((6.41-z)/(.117+.04*np.sin(a*4)))*sat(.83+.23*grain+.17*film)
    paste=mix(paste,[128,83,44],.71*bleed)
    soil=sat((.34+.11*runoff+.086*chips+.14*film+.126*grain+.12*dust-z)*3.4)
    paste=mix(paste,[104,82,54],.48*soil**2)
    paste-=(45*g(z/.055)*sat(1+.38*grain))[...,None]
    return paste

def generate(work):
    layout={'front':(0,0,1024,1628),'rear':(1024,0,1024,1628),
            'left':(0,1628,1328,95),'right':(0,1723,1328,95),
            'top':(0,1818,1328,115),'base':(0,1933,1328,115),
            'iron':(1328,1628,230,420),'cut':(1558,1628,136,420),'anchor':(1694,1628,354,420)}
    im=Image.new('RGB',(2048,2048))
    charts={}
    for name,(x,y,w,h) in layout.items():
        if name in ('left','right'):
            tile=texture(name,h-10,w-10).transpose(1,0,2)
        else:
            tile=texture(name,w-10,h-10)
        tile=np.pad(np.uint8(np.clip(tile,0,255)),((5,5),(5,5),(0,0)),mode='edge')
        im.paste(Image.fromarray(tile),(x,y))
        charts[name]=(x+5,y+5,w-10,h-10)
    im.save(work/'052.jpg',quality=92,subsampling=1)
    return charts
