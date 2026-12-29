"""Seamless zinc-coated strands, impression of the swage and cut faces."""
from math import tau,cos,sin
from pathlib import Path
import numpy as np
import os
from PIL import Image
out=Path(os.environ['TMPDIR'])/'rope_mif'
out.mkdir(exist_ok=True)
rng=np.random.default_rng(3783)
h=w=512
y,x=np.indices((h,w),dtype='f')
def field(ww,hh):
    return np.asarray(Image.fromarray(rng.normal(size=(hh,ww)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
grain=field(w,h)
zinc=field(140,68)
mottle=field(36,24)
u=x/w
v=(y-4)/247
# A short periodic section that repeats along each cable. Each major lay has
# several fine wires, with bright rubbed crowns and oil in the valleys.
phase=7*v+9*u+.008*mottle
t=np.mod(phase,1)-.5
groove=np.exp(-((.5-abs(t))/.082)**2)
fine=np.mod(5*phase-8*u,1)-.5
value=132-91*groove+32*np.cos(t*tau)-26*t-23*abs(fine)+8*np.cos(fine*tau)
value+=5.3*grain+5*zinc+4*mottle
# Swage barrel. Polished rims around a slightly oxidised midsection.
a=x/336
edge=np.minimum(a,1-a)
wear=np.exp(-((edge-.028)/.011)**2)
band=63+5*grain+8*zinc+12*mottle+48*wear-31*np.exp(-(edge/.015)**2)
value=np.where(y<256,value,band)
# End-grain disks of the seven outer strands and their core. The sleeve
# uses a neighboring region for its shaded lip.
tip=21+grain*5
for j in range(8):
    dx=(x-424)/80-(.66*cos(j*tau/7) if j else 0)
    dy=(y-385)/80-(.66*sin(j*tau/7) if j else 0)
    d=np.hypot(dx,dy)/(.305 if j else .37)
    tip=np.where(d<.93,80+grain*9+zinc*8-32*dx-37*dy+42*np.exp(-((d-.84)/.081)**2),tip)
value=np.where((y>=256)&(x>338),tip,value)
rgb=np.stack([value+5,value+1,value-7],axis=-1)
Image.fromarray(rgb.clip(10,240).astype('uint8')).save(out/'Galvanized haul rope.png')
