"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""
from pathlib import Path
from PIL import Image
import numpy as np

def rgb(path):
    return np.array(Image.open(path).convert("RGB"))

def median(im,rect):
    x,y,X,Y=rect
    return np.median(im[y:Y,x:X],axis=(0,1)).round().astype(int)

reference=rgb('zig-out/environment-review/rebuild323/references/017-flood.png')
folder=Path.home()/'ssd/ironflare/rebuild323/studio'
areas=[
    ('glass','entry',(172,69,215,108),(344,68,373,95)),
    ('bezel','entry',(159,80,163,100),(335,78,338,87)),
    ('casting','entry',(150,73,155,109),(329,73,334,92)),
    ('ribs','back',(680,61,735,90),(340,57,376,86)),
    ('rail','entry',(152,134,226,141),(329,114,371,120)),
    ('mast','entry',(244,286,264,401),(371,219,387,349)),
    ('collar','entry',(242,428,265,435),(368,373,387,379)),
    ('upper snow','entry',(168,30,222,41),(345,44,374,50)),
    ('cabinet','entry',(316,634,360,677),(411,549,441,578)),
    ('concrete','entry',(207,714,340,730),(362,591,438,602)),
    ('lower snow','entry',(198,687,256,703),(357,579,385,586)),
]
images={(tier,angle):rgb(folder/f'017{tier}-{angle}.png') for tier in ['','-medium','-high'] for angle in ['entry','back']}
print('Patch | target | low | medium | high')
for name,angle,art,actual in areas:
    print(name,median(reference,art),*(median(images[tier,angle],actual) for tier in ['','-medium','-high']))
