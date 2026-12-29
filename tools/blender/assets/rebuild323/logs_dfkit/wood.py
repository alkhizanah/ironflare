"""Original charts for the winter pine stack. The 34 saw cuts each have their own pith."""
from math import tau
import numpy as np
from PIL import Image

N=2048
# Two columns of rough bark followed by four rows of nine end-grain samples.
def uv(key,s,t):
    if key<8:
        x,y,w,h=(key%2)*1024,(key//2)*304,1024,304
    else:
        k=key-8
        x,y,w,h=k%9*224,1216+k//9*208,224,208
    return ((x+5+s*(w-10))/N,1-(y+5+(1-t)*(h-10))/N)

def clip(x):return np.clip(x,0,1)
def ridge(x,w):return np.exp(-(x/w)**2)
def shade(rgb,v):return np.asarray(rgb,dtype='f')+v[:,:,None]
def mix(a,b,v):return a+(np.asarray(b,dtype='f')-a)*clip(v)[:,:,None]

def paint(idx,w,h):
    rng=np.random.default_rng(144452+idx*105)
    y,x=np.indices((h,w),dtype='f')
    u=(x-5)/(w-10);v=1-(y-5)/(h-10)
    def noise(nx,ny=None):
        src=rng.standard_normal((ny or nx,nx),dtype='f')
        return np.asarray(Image.fromarray(src).resize((w,h),Image.Resampling.BICUBIC))
    flake=rng.standard_normal((h,w),dtype='f')
    if idx>=42:
        powder=6*noise(7)+6*noise(20)+8*noise(97)+7*flake
        return shade([229,233,244],powder-24*clip((abs(v-.5)-.28)*4))
    if idx>=8:
        k=idx-8
        X,Y=2*u-1,2*v-1
        x0,y0=X-rng.uniform(-.155,.155),Y-rng.uniform(-.138,.138)
        r=np.hypot(x0,y0);ang=np.arctan2(y0,x0)
        top=noise(5);mid=noise(13);scuff=noise(37);detail=noise(100)
        rho=np.hypot(X,Y)+.009*mid+.006*scuff+.004*detail+.003*flake
        # Latewood spacing varies with the early growth rate and the prevailing wind.
        rr=r*(1+.023*np.sin(ang*3+idx)+.010*np.cos(7*ang-idx))+.006*top+.004*mid+.0018*scuff
        phase=rng.uniform(14,22)*rr+.28*np.sin(18*rr+idx)+.22*np.sin(8*rr)
        band=(phase+.5)%1-.5
        saw=rng.uniform(-1.4,1.4)
        teeth=np.sin((X*np.cos(saw)+Y*np.sin(saw))*153+.12*mid)
        lum=7*top+7*mid+6*scuff+7*detail+13*flake+6*teeth
        lum+=6*np.sin(37*rr+idx)-(31+8*top)*ridge(band,.135)+10*ridge(band-.24,.124)
        lum-=14*ridge(rr,.19)+53*ridge(rr,.023)
        lum+=8*ridge(rho-.72,.148)-20*ridge(rho-.85,.056)
        delta=[-12,2,8,-9,0,12,-10,13,3,7,-5,-4,-7,2,9,-13,-12][k//2]
        base=np.array([176,126,84])+np.array([1,.9,.8])*(delta+rng.uniform(-5,5))
        # Pale heartwood, cooler sapwood, and individual weathering of each cut.
        offsets=[(-4,-6,-8),(-7,-14,-17),(5,-2,-11),(-1,2,6),(4,-3,-8),
                 (3,-5,-14),(-4,-4,-2),(12,10,4),(9,5,0),(15,14,9),(6,-3,-8),
                 (6,2,0),(0,0,-1),(2,-3,-8),(5,-2,-10),(0,0,-5),(0,0,-5)]
        g=shade(base+offsets[k//2],lum)
        # Hairline shakes running along fibres, checks from the pith, shorter
        # checking from the edge and a few lifted splinters on one side of a split.
        turns=rng.integers(4,9)
        radial=rng.integers(1,5)
        init=rng.uniform(0,tau)
        for j in range(turns):
            a=init+tau*(j+rng.uniform(-.32,.32))/turns
            run=np.cos(ang-a)*r
            offset=np.sin(ang-a)*r+.006*scuff+.010*mid*clip(run*3)+.002*detail
            start=0 if j<radial else rng.uniform(.24,.79)
            end=rng.uniform(.39,1.1) if j<radial else rng.uniform(.95,1.22)
            width=rng.uniform(.0048,.0091)*(.74+(.75*run if j>=radial else .65*(1-run)))
            strength=clip((run-start)*24)*clip((end-run)*15)
            g+=((25*ridge(offset-width*1.45,width*.75)-95*ridge(offset,width))*strength)[:,:,None]
            if j==1:
                g-=(72*ridge(offset+.29*(run-.28),.009)*clip((run-.28)*48)*clip((.56-run)*17))[:,:,None]
        g+=((13*ridge(rho-.884,.012)-47*ridge(rho-.900,.011)))[:,:,None]
        edge=shade([64,39,26],13*mid+12*scuff+13*detail+14*flake+8*np.sin(ang*53))
        edge+=((20*ridge(rho-.924,.017)-24*ridge(rho-.974,.023)))[:,:,None]
        return mix(g,edge,(rho-.879)*91)
    cloud=noise(9,5);patch=noise(27,16);dents=noise(69,41);dust=noise(168,94)
    # Warped, elongated scales. Distance from the edge drives an undercut,
    # a cinnamon cambium reveal, and the brighter lip of each bark plate.
    sx=u*11.5+.44*cloud+.19*patch+.09*dents+.044*dust+.019*flake
    sy=v*35+.45*noise(13,8)+.21*noise(36,23)+.11*dents+.046*dust+.019*flake
    ix=np.floor(sx).astype(int);iy=np.floor(sy).astype(int)
    table=rng.random((45,45,4),dtype='f')
    d1=d2=np.full_like(x,999)
    hue=height=dy=np.zeros_like(x)
    for j in (-1,0,1):
        for i in (-1,0,1):
            jitter=table[(iy+j)%45,(ix+i)%45]
            rx=ix+i+.1+.8*jitter[:,:,0]-sx;ry=iy+j+.1+.8*jitter[:,:,1]-sy
            dist=rx*rx+ry*ry;hit=dist<d1

            d2=np.where(hit,d1,np.minimum(d2,dist))
            d1=np.minimum(d1,dist)
            hue=np.where(hit,jitter[:,:,2],hue)
            height=np.where(hit,jitter[:,:,3],height)
            dy=np.where(hit,ry,dy)
    gap=np.sqrt(d2)-np.sqrt(d1)
    curl=clip(.58-dy+.22*patch)
    lum=8*cloud+6*patch+8*dents+8*dust+15*flake+22*(height-.5)
    lum+=-48*ridge(gap,.066)-13*ridge(gap,.19)+35*ridge(gap-.18,.094)*curl
    split=noise(19,34)+.25*patch+.11*dents+.061*dust
    lum+=(-28*ridge(split,.093)+10*ridge(split+.212,.127))*clip(.53+cloud*.36)
    c=[(76,64,56),(92,80,73),(77,67,62),(91,80,73),
       (89,81,78),(98,88,85),(95,85,82),(93,80,71)][idx]
    g=shade(c,lum)
    peel=clip((hue+.21*patch+.14*dust+.10*flake-.871)*3.2)
    g+=peel[:,:,None]*[36,8,-6]
    g=mix(g,shade([156,152,143],lum*.75),clip((dents+.75*dust+.52*flake+patch*.49-1.74)*.57))
    # Pruned laterals with curled collars and the resinous heart of the knot.
    for ix0 in range(6):
        q=.23 if ix0%2 else .77
        dx=(u-rng.uniform(.13,.91))*1.51;dy=v-(q+rng.uniform(-.104,.104))
        scale=rng.uniform(.019,.043)
        r=np.hypot(dx*.77,dy+.08*dx)/scale+.055*dents+.046*dust
        g=mix(g,shade([73,48,29],lum*.46+16*np.cos(r*18)+25*ridge(r,.30)),clip((.62-r)*12))
        g+=(-38*ridge(r-.72,.17)+24*ridge(r-1.06,.23)-12*ridge(r-1.45,.14))[:,:,None]
    # Soil-darkened underside and small traces of windblown snow at the crest.
    g*= (1-.32*clip((abs(v-.5)-.30)*5)-.14*ridge(np.minimum(u,1-u),.015))[:,:,None]
    if idx!=7:
        dusting=clip((.092-.59*abs(v-.5)*9+.176*cloud+.16*patch+.093*dust+.11*flake)*4)
        g=mix(g,shade([204,209,219],12*flake+5*dust),dusting)
    return g

def atlas(path):
    im=Image.new('RGB',(N,N))
    for idx in range(44):
        if idx<8:x,y,w,h=(idx%2)*1024,(idx//2)*304,1024,304
        else:x,y,w,h=(idx-8)%9*224,1216+(idx-8)//9*208,224,208
        im.paste(Image.fromarray(np.clip(paint(idx,w,h),5,252).astype('uint8')),(x,y))
    im.save(path,quality=89,optimize=True,subsampling=1)
