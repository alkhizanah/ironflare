"""Paired diagonal ribs, mill scale, cut ends, zinc straps and split dunnage."""
import os
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
dest=Path(os.environ['TMPDIR'])/'rebar_mif'
dest.mkdir(exist_ok=True)
rng=np.random.default_rng(710)
def field(w,h,n,m):
    return np.array(Image.fromarray(rng.normal(size=(m,n)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
def photo(a):
    return Image.fromarray(np.clip(a,1,254).astype('B'))
def g(x,r):
    return np.exp(-(x/r)**2)
atlas=Image.new('RGB',(512,1024))
y,x=np.mgrid[:1024,:96]
for i,(base,pitch) in enumerate([((91,58,40),13.7),((78,48,34),13.1),((78,52,38),20.6),((72,46,31),21.)]):
    # Straight seams separate the opposing threads on a hot rolled bar.
    f=field(96,1024,96,1024)
    pits=field(96,1024,34,284)
    oxide=field(96,1024,10,63)
    spall=field(96,1024,17,166)
    axis=abs((x/96*4)%2-1)
    q=(y/pitch+axis*1.25+spall*.012)%1
    seam=np.minimum(axis,1-axis)
    rib=(42*g(q-.35,.111)+17*g(q-.44,.23)-35*g(q-.62,.105)-16*g(q-.74,.13))*(1-g(seam,.098))
    rib+=14*g(seam,.08)-16*g(seam-.11,.045)
    metal=base+np.array([1.38,.8,.5])*oxide[:,:,None]*10
    v=6*spall+12*pits+13*f+rib*(.91 if i<2 else .77)
    v+=14*g(y-6,3)-14*g(y-1016,8)
    if i<2:
        # Slender dark binding crossing the longitudinal ridges at ties.
        for j in range(6 if i==0 else 5):
            h=2.0 if i==0 else 1.72
            yy=1020-1016*(.28+.30*j-.12)/(h-.12)
            d=y-yy-5*np.sin((x*.065)+j*.3)
            v+=-41*g(d,2.8)+23*g(d+2,1.2)-15*g(d-4,2.4)
    atlas.paste(photo(metal+v[:,:,None]),(i*96,0))
for i,c in enumerate([(111,89,72),(134,130,126),(114,76,51),(42,34,28)]):
    y,x=np.mgrid[:256,:128]
    f=field(128,256,128,256)*11+field(128,256,38,63)*9+field(128,256,9,22)*6
    if i==0:
        r=np.hypot(x-64,(y-128)/2)
        f+=12*field(128,256,72,96)+11*g(r-54,3)-49*g(r-59,4)-18*g(r-61,3)+3*np.sin(x*1.87)
    if i==1:
        f+=12*g(x-9,5)+11*g(x-119,5)-31*g(x-2,4)-31*g(x-125,4)+6*field(128,256,88,5)
    if i==2:
        f+=5*np.sin(y*.61+x*.07)+26*g(y-28,4)-44*g(y-34,6)+22*g(y-222,4)-36*g(y-228,5)
    atlas.paste(photo(c+f[:,:,None]),(384,i*256))
atlas.save(dest/'Rolled reinforcement.png')
wood=Image.new('RGB',(512,256))
for i in range(4):
    y,x=np.mgrid[:64,:512]
    wave=field(512,64,7,6)*1.25+1.38*y
    v=field(512,64,512,64)*10+field(512,64,71,59)*12+field(512,64,5,29)*7+field(512,64,9,5)*8
    if i==3:
        for j in range(4):
            k=x[:,128*j:128*(j+1)]%128
            d=np.hypot(k*.8-30,y[:,128*j:128*(j+1)]+25)
            wave[:,128*j:128*(j+1)]=d*1.35+2*field(128,64,4,8)
        v+=16*field(512,64,409,64)
    else:
        for _ in range(4):
            sx,sy=rng.uniform(20,490),rng.uniform(0,64)
            d=np.hypot((x-sx)*.44,y-sy)
            wave+=8*g(d,12)
            v-=40*g(d,6)+20*g(d-8,1.2)
    v+=8*np.sin(wave)+9*np.sin(.43*wave)-40*g(y-62,3)-18*g(y-2,3)
    a=photo(np.array([(89,64,44),(99,71,49),(123,89,61),(94,68,43)][i])+v[:,:,None])
    d=ImageDraw.Draw(a)
    for j in range(4):
        dx=128*j+rng.integers(40,94)
        d.line([(dx,0),(dx-2,19),(dx+1,31),(dx-1,54)],fill='#402e1a',width=2) if i==3 else d.line([(dx,45),(dx+69,45),(dx+86,43)],fill='#402b19')
    wood.paste(a,(0,i*64))
wood.save(dest/'Split timber.png')
