"""035 granite. Continuous side chart with mineral bedding, long checks and snowmelt."""
import numpy as np
from PIL import Image
N=1792
TILES=[(0,0,N,416),(0,416,N,880),
       (0,1296,640,248),(640,1296,576,248),(1216,1296,576,248),
       (0,1544,800,248),(800,1544,544,248),(1344,1544,448,248)]
def uv(k,u,v):
    x,y,w,h=TILES[k]
    return ((x+5+u*(w-10))/N,1-(y+5+(1-v)*(h-10))/N)
def clip(x):return np.clip(x,0,1)
def peak(x,w):return np.exp(-(x/w)**2)
def rgb(c,x):return np.array(c,dtype='f')+x[:,:,None]
def mix(a,b,v):return a+(np.asarray(b,dtype='f')-a)*clip(v)[:,:,None]

def paint(i,w,h):
    r=np.random.default_rng(8112+i*61)
    y,x=np.indices((h,w),dtype='f')
    u=(x-5)/(w-10);v=1-(y-5)/(h-10)
    def noise(n,m=None):
        pic=r.standard_normal((m or max(3,int(n*h/w)),n),dtype='f')
        return np.asarray(Image.fromarray(pic).resize((w,h),Image.Resampling.BICUBIC))
    grain=r.standard_normal((h,w),dtype='f')
    a=noise(9);p=noise(34);q=noise(82);m=noise(193);f=noise(431)
    spark=6*grain+4.5*f+4*m
    white=rgb([214,222,237],6*a+6*p+5*q+spark+3*noise(390))
    if i==1:return white,3*a+p*2.8+spark*.18
    # Quartz lenses and gneissic folds in the beds.
    lobe=.59*f+.55*m+.61*grain+.30*q
    grains=8*grain+8*f+7*m+5*q
    structure=6*a+6*p+7*q
    d=structure+grains+45*clip((lobe-1.05)*1.42)-37*clip((-lobe-.85)*1.5)
    fill=[(120,114,105),None,(105,96,84),(100,94,84),(81,78,70),(97,94,82),(76,75,73),(90,83,72)]
    g=rgb(fill[i],d)
    g=mix(g,rgb([150,105,54],grains*.81),clip((p+.77*m+.55*f+.31*grain-1.55)*.86)*.69)
    warp=.010*q+.009*m+.004*f+.004*grain
    z=(.25+u*h/w*8-v*1.15+.08*p+.03*q+warp)
    grain_height=3.4*a+2.22*p+1.21*q+.24*grains
    for scale,tilt,phase in [(7,-.97,.28),(5,1.38,.72),(14,-1.93,.84)]:
        edge=((u*scale+v*tilt+.5+phase+.046*a+.014*p+warp)%1)-.5
        strength=clip(.66+.63*noise(24)+.28*q)
        g+=((-29*peak(edge,.010)+14*peak(edge-.017,.009)-12*peak(edge,.031))*strength)[:,:,None]
        grain_height-=9*peak(edge,.024)*strength
    # Crustose green-grey islands surrounded by narrow pale growing margins.
    mask=.52*noise(18)+.41*noise(70)+.28*f+.22*q+.16*grain
    growth=mask-(.71 if i in (4,5) else .99)
    g=mix(g,rgb([122,132,104],grains*.71+18*peak(growth,.052)),clip(growth*5)*.79)
    g=mix(g,rgb([156,115,51],grains*.63),clip((growth+.46*m-.72)*3)*.74)
    shadow=1-.41*clip((.18-v)*6)
    if i==0:
        # This UV line sits down inside the sculpted split, between the two lips.
        seam=v-.428+.004*m+.004*f+.005*q+.006*p
        shadow*=1-.28*peak(seam,.040)-.16*peak(seam,.095)
        grain_height-=16*peak(seam,.026)
        for s,width in ((.218,.009),(.318,.005),(.438,.011),(.724,.012),(.844,.007)):
            t=u-s+.0015*f+.002*m+.0013*p+.0016*q+.004*a+.004*(v-.55)
            run=clip(.91+.38*p+.21*grain+.21*q)*clip(v*2.3)
            shadow*=1-.52*peak(t,width)*run-.17*peak(t,width*2.4)*run
        shadow*=1-.2*peak(v-.803,.055)
    g*=shadow[:,:,None]
    if i in (0,2,3):
        boundary=.862+.043*p+.011*q+.012*m+.007*f+.007*grain
        if i==0:
            for s in (.218,.318,.438,.724,.844):boundary+=.066*peak(u-s,.016)
        frost=clip((v-boundary)*54)
        g=mix(g,white-(clip((1-v)*4)*25)[:,:,None],frost)
        grain_height=grain_height*(1-.7*frost)+frost*18
    return g,grain_height

def atlas(path):
    albedo=Image.new('RGB',(N,N));normals=Image.new('RGB',(N,N),(128,128,255))
    for i,(x,y,w,h) in enumerate(TILES):
        color,elevation=paint(i,w,h)
        albedo.paste(Image.fromarray(np.clip(color,4,251).astype('uint8')),(x,y))
        dy,dx=np.gradient(elevation)
        n=np.stack((-.065*dx,.065*dy,np.ones_like(dx)),axis=-1)
        n/=np.linalg.norm(n,axis=2,keepdims=True)
        normals.paste(Image.fromarray(((n+1)*127.5).astype('uint8')),(x,y))
    albedo.save(path,quality=89,subsampling=1,optimize=True)
    normals.save(path.with_name('cleavage035.jpg'),quality=78,subsampling=1,optimize=True)
