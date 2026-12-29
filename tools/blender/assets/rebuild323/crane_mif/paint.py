"""Enamel, galvanised fasteners, safety glass and aggregate. No photo inputs."""
from pathlib import Path
import os
import numpy as np
from PIL import Image,ImageDraw
dest=Path(os.environ['TMPDIR'])/'crane_mif'
dest.mkdir(exist_ok=True)
rng=np.random.default_rng(53)
W=256
y,x=np.mgrid[:W,:W]
edge=np.minimum.reduce([x,y,255-x,255-y])
def noise(n):
    return np.array(Image.fromarray(rng.standard_normal((n,n)).astype('f')).resize((W,W),Image.Resampling.BICUBIC))
def fastener(d,x,y,r):
    for xo,yo,rad,c in [(2,4,1.34,'#57351a'),(0,0,1.25,'#c3ad82'),(0,0,1.16,'#887b6b'),(0,0,1.04,'#493a2e')]:
        d.ellipse((x+xo-rad*r,y+yo-rad*r,x+xo+rad*r,y+yo+rad*r),fill=c)
    d.regular_polygon((x,y,r),6,rotation=12,fill='#998775',outline='#eadab9',width=2)
    d.ellipse((x-r*.59,y-r*.59,x+r*.59,y+r*.59),fill='#61574e',outline='#403832',width=2)
    d.ellipse((x-r*.49,y-r*.5,x+r*.49,y+r*.46),fill='#aca599',outline='#e3d9c8',width=1)
atlas=Image.new('RGB',(1024,1024))
colors=[(222,147,0),(158,101,0),(168,111,1),(188,136,0),
        (42,40,36),(88,78,57),(222,202,172),(43,51,58),
        (134,121,100),(181,166,144),(197,135,0),(181,114,0),
        (214,148,0),(177,118,0),(195,191,171),(42,38,34)]
for k,c in enumerate(colors):
    color=np.ones((W,W,3))*c
    fine,grain,soft,patch=noise(W),noise(68),noise(14),noise(5)
    wear=np.clip((grain+.45*fine+.48*soft+3*np.exp(-edge/8)-2.62)*3,0,1)
    value=4.1*fine+5*grain+5*soft+3*patch
    if k in (8,9):
        value+=6*fine+7*soft+5*patch-28*(grain>1.7)-38*np.exp(-edge/6)
        for _ in range(20):
            ox,oy=rng.uniform(0,256,2)
            value-=rng.uniform(5,31)*np.exp(-abs(x-ox)/rng.uniform(1,5))*np.maximum(0,1-(y-oy)/rng.uniform(24,188))*(y>oy)
    elif k==7:
        value=1.2*fine+23*(.55-y/W)+8*np.sin(.018*x+.028*y)+np.clip(60-abs(x+y*.4-100),0,45)*.36
    elif k==15:
        value=1.5*fine+10*np.sin(.72*x+.22*y)
    else:
        if k==0:value+=8*np.sin(.025*y)-30*np.exp(-np.minimum(y,255-y)/13)
        value-=33*np.exp(-edge/10)
        color=color*(1-wear[:,:,None])+wear[:,:,None]*[105,77,47]
    im=Image.fromarray(np.clip(color+value[:,:,None],1,255).astype('B'))
    d=ImageDraw.Draw(im)
    if k in (2,3,10,11):
        d.rectangle((5,6,250,249),outline='#815020',width=6)
        d.line([(9,241),(9,10),(246,10)],fill='#ffd466',width=3)
        if k==2:
            for yy in (65,185):fastener(d,128,yy,31)
        if k==3:
            for xx in (52,204):
                for yy in (54,202):fastener(d,xx,yy,17)
        if k==10:fastener(d,126,125,69)
        if k==11:
            for xx in range(25,245,28):
                d.line((xx,29,xx-9,218),fill='#754418',width=12)
                d.line((xx+6,29,xx-3,218),fill='#f3aa3b',width=4)
    elif k==14:
        for yy in range(35,218,16):
            d.line((26,yy,226,yy),fill='#574c41',width=8)
            d.line((26,yy+6,226,yy+6),fill='#f2e4c9',width=3)
    elif k==7:
        d.rectangle((4,4,251,251),outline='#343332',width=12)
        d.line((9,241,239,241),fill='#bac2be',width=3)
    elif k in (8,9):
        for xx in (32,224):
            for yy in (42,214):
                d.ellipse((xx-5,yy-4,xx+5,yy+7),fill='#d0bfa5')
                d.ellipse((xx-5,yy-5,xx+5,yy+4),fill='#776857')
    atlas.paste(im,(k%4*W,k//4*W))
atlas.save(dest/'Crane enamel.png')
