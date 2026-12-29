"""Shared winter rescue kit atlas, painted from scalar fields."""
import numpy as np
from pathlib import Path
from PIL import Image
import os
out=Path(os.environ['TMPDIR'])/'probe_mif'
out.mkdir(exist_ok=True)
nr=np.random.default_rng(6453)
def field(w,h,size,sy=None):
    rng=nr.normal(size=(max(2,round(h/(sy or size))),max(2,round(w/size)))).astype('f')
    return np.array(Image.fromarray(rng).resize((w,h),Image.Resampling.BICUBIC))
def save(rgb,name):
    Image.fromarray(np.uint8(rgb.clip(0,255))).save(out/(name+'.png'))
def snow():
    w=h=1024
    cloud,pack,shards,chips,crust,powder,dust=[field(w,h,s) for s in (67,34,18,9,5,2,1)]
    relief=cloud*4+pack*4-abs(shards)*5+chips*2+crust*1.65+powder*.82+dust*.5
    d=np.roll(relief,2,1)-np.roll(relief,-2,1)+np.roll(relief,3,0)-np.roll(relief,-3,0)
    frost=relief*1.13+np.clip(d*2.72,-53,37)+dust*7
    ice=np.clip((shards*.67+chips*.54+crust*.47+.33*pack+.23*dust-1.26),0,1)
    ice+=np.clip((pack*.6+cloud*.8+dust*.16-1.15)*.6,0,1)
    y,x=np.indices((h,w),dtype='f')
    # The lower half of this atlas wraps the excavated wall. Coordinate v
    # follows the pressed floor, undercut edge and sunlit rim of the bank.
    a=x/w
    b=1-y/h
    band=np.exp(-((b-.35+.012*pack)/.111)**4)
    pocket=np.clip(np.minimum((a-.30)*40,(.829-a)*34)+.19*chips,0,1)
    depression=(band*.96+.24*np.exp(-((b-.208)/.1)**2))*pocket
    foot=np.exp(-((b-.142)/.060)**2)
    cool=70*depression+35*foot+12*abs(pack)+3*abs(chips)
    frost=frost*1.35
    save(np.stack((232+frost-ice*43-cool,237+frost-ice*37-cool*.944,249+frost-ice*29-cool*.857),axis=-1),'Packed powder')

def tools():
    atlas=np.zeros((1024,512,3))
    for i,(x0,y0,w,h,base) in enumerate([
        (0,0,128,1024,[143,138,138]),(128,0,128,512,[179,86,20]),(256,0,128,512,[184,81,20]),
        (384,0,128,512,[56,55,54]),(128,512,384,512,[54,53,53])]):
        y,x=np.indices((h,w),dtype='f')
        a=x/w
        b=1-y/h
        pitted,grain=field(w,h,4),field(w,h,1)
        brushed=field(w,h,2,40)
        chip=np.clip(2*(field(w,h,3,6)+grain*.34+pitted*.36-2.07),0,1)
        scratch=np.clip((field(w,h,1,17)+grain*.3-2)*2,0,1)
        v=pitted*4+grain*6+brushed*4+field(w,h,15)*5
        if i==0:
            v+=brushed*7-78*chip+23*scratch+7*grain
        if i in (1,2):
            v+=26*scratch+47*chip
            if i==1:
                wave=np.mod(b*17,1)
                # Raised transverse grip ribs on the upper orange shaft.
                v+=np.where(b>.514, -54*np.exp(-((wave-.27)/.153)**2)+27*np.exp(-((wave-.47)/.141)**2),0)
        if i==3:v+=chip*64+scratch*41
        if i==4:
            # Pressed ribs, dark rolled edges and the two bright dome rivets.
            v+=chip*42+scratch*43
            r=abs(a-.5)
            margin=np.minimum(np.minimum(.5-r,1-b),(1.44-r*1.32)-b)
            v+=48*np.exp(-((margin-.014)/.006)**2)-26*np.exp(-((margin-.029)/.012)**2)
            for offset in (.221,.409):
                u=r-offset
                rib=(b>.055)&(b<.72-(.003/np.maximum(.01,abs(u)*-1+.03))*.4)
                v+=rib*(43*np.exp(-((u+.008)/.006)**2)-33*np.exp(-((u-.007)/.010)**2))
            for c in (.195,.805):
                dx=(a-c)/.045
                dy=(b-.888)/.035
                d=np.hypot(dx,dy)
                v-=49*np.exp(-((d-1.06)/.34)**2)
                v=np.where(d<1,119-35*dx+42*dy-24*d+grain*7,v)
            v+=np.clip((.339-b+.037*pitted+.049*grain+.05*field(w,h,13))*12,0,1)*137
        atlas[y0:y0+h,x0:x0+w]=np.array(base)+v[:,:,None]
    save(atlas,'Rescue hardware')
snow()
tools()
