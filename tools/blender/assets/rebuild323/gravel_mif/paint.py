"""Packed quarry fragment swatches and four isolated deposits of small angular grit."""
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

out = Path(os.environ['TMPDIR'])/'mif-site060'
out.mkdir(exist_ok=True)
rng=np.random.default_rng(4206)
size=192
y,x=np.indices((size,size),dtype='f')/size
def noise(n,m=0):
    return np.asarray(Image.fromarray(rng.standard_normal((n,m or n)).astype('f')).resize((size,size),Image.Resampling.BICUBIC))

def swatch(key):
    grey,limestone,basalt,sand=(94,85,77),(144,129,117),(94,86,81),(121,102,86)
    tint=[grey,limestone,basalt,sand][key%4]
    # Broken bedding, quartz fractures, granular inclusions and pale fresh edges.
    grain=noise(size)
    planes=noise(6)+.4*noise(13)+.23*noise(33)
    mineral=noise(55)
    striae=x*1.3+y*rng.uniform(-2,2)+.03*planes+.018*noise(32)+.009*grain
    seam=np.abs(striae%1-.5)
    light=15*planes+26*mineral+32*grain+9*noise(96,9)
    light+=(seam<.024)*42+(seam<.009)*28
    light+=35*(mineral>1.10)-28*(mineral< -1.18)
    if key>=8:
        light+=78*np.exp(-((y-.055)/.078)**2)-32*y-61*y**2
    else:
        light+=22*(np.sin(60*striae)+.55*planes>.88)
    return np.clip(tint+light[:,:,None],8,242).astype('uint8')

sheet=np.vstack([np.hstack([swatch(i*4+j) for j in range(4)]) for i in range(4)])
Image.fromarray(sheet).save(out/'Chips.jpg',quality=92,subsampling=1,optimize=True)
patches=Image.new('RGBA',(384,384))
for i in range(4):
    d=np.hypot((x-.51)*1.84,(y-.48)*2.34)
    grit=noise(173)
    density=np.exp(-d**2*4.8)
    cut=1.72*density+.28*noise(16)+.2*noise(9)+grit*.58>1.39
    tones=np.clip(np.array([108,89,70])+(18*grit+12*noise(60))[:,:,None],33,199)
    tile=Image.fromarray(np.dstack([tones,255*cut]).astype('uint8'))
    pen=ImageDraw.Draw(tile)
    for j in range(460):
        a,b=rng.normal((96,96),(35,30))
        if (a-96)**2+(b-96)**2>84**2: continue
        length=.6+rng.exponential(1.12)
        w=.42*length
        rgb=rng.choice([(89,76,62),(156,140,116),(112,99,81),(65,57,55),(181,163,140)])
        pen.polygon([(a-length,b),(a,b-w),(a+length,b),(a+.3,b+w)],fill=tuple(rgb))
        pen.line([(a-length,b),(a,b-w)],fill=tuple(rgb+31))
    patches.paste(tile,(i%2*size,i//2*size))
patches.save(out/'Fines.png',compress_level=9)
