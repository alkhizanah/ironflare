"""Mineral, rime and snow depth painting in the individual stone charts."""
import numpy as np
from PIL import Image

SIZE=1536
# Charts run along the geological strike. Seam padding is outside the live area.
CHARTS=[(0,0,1024,512),(0,512,1024,472),(0,984,1024,352),
        (0,1336,768,200),(768,1336,768,200)]
CHARTS.extend((1024,j*196,512,196) for j in range(5))
CHARTS.append((1024,980,512,356))
PAD=6

def uv(index,u,v):
    x,y,w,h=CHARTS[index]
    return ((x+PAD+u*(w-2*PAD))/SIZE,1-(y+PAD+(1-v)*(h-2*PAD))/SIZE)

def smooth(t):
    w=np.clip(t,0,1)
    return w*w*(3-2*w)

def paint(index,w,h,stones,drift):
    """Fractured feldspar/biotite granite with two families of warped shear joints."""
    rng=np.random.default_rng(50107+index*69)
    w-=2*PAD; h-=2*PAD
    y,x=np.indices((h,w),dtype='f')
    u=(x+.5)/w
    t=1-(y+.5)/h
    def noise(n, m=None):
        m=m or max(2,int(n*h/w))
        a=rng.normal(size=(m,n)).astype('f')
        # Periodic side wall. Blend identical borders even in the fine grain.
        src=np.pad(a,((2,2),(2,2)),mode='wrap')
        return np.asarray(Image.fromarray(src).resize((w,h),Image.Resampling.BICUBIC,
                    box=(2,2,n+2,m+2)))
    def grain():
        return rng.normal(size=(h,w)).astype('f')

    coarse=noise(6); mass=noise(14); patch=noise(29)
    small=noise(106); grit=noise(219); fleck=noise(439); fine=grain()
    if index==10:
        s=coarse*3+mass*2.5+3*patch+2.2*small+3*grit+4.6*fine
        s+=4.7*np.sin(37*t+2*coarse+1.4*patch)*smooth(mass+.3)
        # Contact occlusion and cold reflection around buried stone margins.
        xx=(u-.5)/.39
        yy=(t-.5)/.54
        rows=[]
        for row in drift:
            ry,le,ri,*values=row
            rows.append(np.interp(xx[0],np.linspace(le,ri,15),[0,*values,0]))
        zz=np.array([np.interp(yy[:,k],[r[0] for r in drift],np.array(rows)[:,k])
                     for k in range(w)]).T*.01
        ao=np.zeros_like(t)
        for cx,cy,rx,ry,ht,dx,dy,*_ in stones:
            frac=zz/ht
            dist=np.hypot((xx-cx-dx*frac)/rx,(yy-cy-dy*frac)/ry)
            ao+=smooth((1.31-dist-frac**2*.31)*1.78)*smooth((1.15-frac)*3)
        ao=np.minimum(1.2,ao)
        rgb=np.array([199,214,232],dtype='f')+s[:,:,None]-ao[:,:,None]*[60,48,33]
        return np.clip(rgb,0,255).astype('uint8')

    # Interleaved pink feldspar, white quartz, darker mica and iron staining.
    q=small*.61+grit*.75+fleck*.66+fine*.46
    quartz=smooth(q*1.33-1.04)
    mica=smooth(-q*1.46-1.18)
    oxide=smooth(patch*.73+.55*grit+.24*fleck-.34)
    base=102+4.5*coarse+3.4*mass+3.2*patch+2.5*small+3*grit+4.5*fleck+5.5*fine
    base+=12*quartz-11*mica
    seam=np.zeros_like(u)
    ledges=np.zeros_like(u)
    tilt=noise(9,3)*.8+noise(23,8)*.38+small*.124+grit*.069+fine*.019
    # Offset the fracture planes. Strike and dip vary between rocks but slope together.
    for k,(freq,slope,phase) in enumerate(((6,-3.48,.5),(3,.95,1.83),(9,-1.25,4.55))):
        v=(u*freq+t*slope+tilt*.138+phase+index*.197)
        d=(v+.5)%1-.5
        power=smooth(noise(10,5)*.48+.54+patch*.28+small*.18)*(1-.15*k)
        seam+=power*np.exp(-(d/.021)**2)
        ledges+=power*(np.exp(-((d-.034)/.032)**2)-np.exp(-((d+.037)/.055)**2))
        base-=power*18*np.exp(-(d/.081)**2)
    # Broken quartz stringers at a shallower angle, thinned and lost inside mica.
    vein=np.exp(-((((u*2+t*3.6+tilt*.24)%1)-.5)/.036)**2)*smooth(.5+patch*.72-mica)
    relief=coarse*4.7+mass*3+patch*2+small*.8+grit*.33+fleck*.15+fine*.078
    relief+=ledges*.54-seam*.73+vein*.45
    sy,sx=np.gradient(relief)
    shading=np.clip(-sx*1.26-sy*.73,-1,1)
    base+=shading*6.2-24*seam+9*ledges+13*vein
    # Raking light on tilted slab faces. Each fault splits the block into two
    # planes, with a recessed joint, a lip on its lower face and hairline splays.
    twist=.012*mass+.004*patch+.0021*small+.0014*grit
    strike=2*np.pi*(u-.13+.018*index)
    primary=t-(.515+.232*np.sin(strike)+.068*np.cos(2*strike))+.72*twist
    second=t-(.716+.122*np.cos(strike-.56)-.042*np.sin(3*strike))+.60*twist
    cleft=(3*u-.76*t+.13*index+.031*mass+.012*patch+.005*grit+.5)%1-.5
    ledge=smooth(1.65*coarse+.9)+.3
    for dist,width,expose in ((primary,.008,.94),(second,.005,ledge*.48),
                              (cleft,.014,smooth(.42+mass*.5)*.96)):
        base-=expose*(31*np.exp(-(dist/width)**2)+12*np.exp(-(dist/(width*3.2))**2))
        base+=expose*17*np.exp(-((dist+width*1.8)/(width*1.28))**2)
    base+=9*(smooth(primary*41+.5)-smooth(second*47+.5))
    base+=5.4*np.tanh(38*cleft)*(1-abs(cleft)*2)
    base-=5*smooth(.54+mass)*smooth(1.31-t)
    base*=.62+.38*smooth(t*3.12)
    # Darken damp stone closest to the main clefts and surfaces under the saddle.
    if index in (0,1):
        gap=(.47 if index==0 else .01)
        base-=16*smooth((np.cos(2*np.pi*(u-gap))-.60)*2.4)*smooth(1.38-t*1.5)
    base-=6*smooth(-noise(68,7)-.55)*smooth(1.2-t)
    warm=oxide*7.8+coarse*1.8+mass*1.8+4.4
    rgb=np.stack((base+warm,base+.15*warm,base-.90*warm),axis=-1)
    # The wind sweeps the front-left corner clean. Powder collects on the lee,
    # with a broken edge that follows individual ledges instead of a white band.
    lee=np.cos(2*np.pi*(u-.128))
    threshold=[.875,.846,.861,.772,.833,.989,.903,1.18,1.12,1.13][index]
    snowline=threshold-.046*lee+.029*coarse+.012*patch+.007*small+.006*grit
    snow=smooth((t-snowline+.006*fine)*33)
    snow+=.42*smooth((t-snowline+.103)*8)*smooth(grit*.6+fine*.7-.64)
    snow=smooth(snow)
    light=2.7*small+4*grit+5*fine+3*patch+6*coarse
    frost=np.array([211,223,239],dtype='f')+light[:,:,None]
    rgb=rgb*(1-snow[:,:,None])+frost*snow[:,:,None]
    return np.clip(rgb,20,255).astype('uint8')

def atlas(path,stones,drift):
    image=Image.new('RGB',(SIZE,SIZE))
    for i,(x,y,w,h) in enumerate(CHARTS):
        a=paint(i,w,h,stones,drift)
        pic=np.pad(a,((0,0),(PAD,PAD),(0,0)),mode='wrap')
        pic=np.pad(pic,((PAD,PAD),(0,0),(0,0)),mode='edge')
        image.paste(Image.fromarray(pic),(x,y))
    image.save(path,quality=83,subsampling=2,optimize=True)
    # Match the restrained relief to the painted faults without assigning the
    # colour texture as a tangent normal. Smaller than the colour atlas.
    small=image.convert('L').resize((768,768),Image.Resampling.LANCZOS)
    values=np.asarray(small,dtype='f')
    y,x=np.gradient(values)
    scale=.0115*(1-.52*smooth((values-157)/41))
    normals=np.stack((-x*scale,y*scale,np.ones_like(x)),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1)[:,:,None]
    tex=Image.fromarray(np.clip(127.5+127.5*normals,0,255).astype('uint8'))
    tex.save(path.with_name('cleavage007.jpg'),quality=82,subsampling=0,optimize=True)
