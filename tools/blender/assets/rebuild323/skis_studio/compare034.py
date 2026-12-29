"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""
from pathlib import Path
from PIL import Image
import numpy as np

def rgb(path):
    return np.array(Image.open(path).convert("RGB"))

def median(im,rect):
    x,y,X,Y=rect
    return np.median(im[y:Y,x:X],axis=(0,1)).round().astype(int)

reference=rgb('zig-out/environment-review/rebuild323/references/034-skis.png')
folder=Path.home()/'ssd/ironflare/rebuild323/studio'
areas=[
    ('Ash', (99,157,121,235), (180,153,201,230)),
    ('Amber',(299,138,322,196),(456,138,473,199)),
    ('Honey',(470,145,491,232),(555,141,570,226)),
    ('Tail',(110,424,127,535),(199,435,217,532)),
    ('Harness',(98,300,125,307),(183,310,211,319)),
    ('Grip',(53,215,62,245),(153,232,161,259)),
    ('Snow',(115,575,155,590),(212,583,243,600)),
]
for tier in ('','-medium','-high'):
    im=rgb(folder/f'034{tier}-entry.png')
    for name,ref,patch in areas:
        a=median(reference,ref)
        b=median(im,patch)
        print(tier,name,'art',a,'studio',b,'difference',b-a)
