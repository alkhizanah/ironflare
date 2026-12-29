"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""
from pathlib import Path
from PIL import Image
import numpy as np

def rgb(path):
    return np.array(Image.open(path).convert("RGB"))

def median(im,rect):
    x,y,X,Y=rect
    return np.median(im[y:Y,x:X],axis=(0,1)).round().astype(int)

reference=rgb('zig-out/environment-review/rebuild323/references/013-drum.png')
folder=Path.home()/'ssd/ironflare/rebuild323/studio'
areas=[
    ('upper enamel','entry',(283,132,366,181),(355,185,422,239)),
    ('lower enamel','entry',(282,308,374,342),(349,376,442,408)),
    ('front post','entry',(90,366,146,432),(175,395,232,467)),
    ('bottom post','entry',(90,489,146,556),(175,525,232,589)),
    ('hoop','entry',(235,128,250,201),(296,187,310,252)),
    ('pan','entry',(212,531,384,557),(306,572,473,597)),
    ('head','left',(232,771,345,884),(332,246,447,361)),
    ('boss','right',(928,813,976,877),(376,287,422,346)),
    ('hose','entry',(529,158,538,205),(615,260,622,321)),
    ('snow','entry',(105,338,135,351),(191,373,215,382)),
]
images={(tier,angle):rgb(folder/f'013{tier}-{angle}.png') for tier in ['','-medium','-high'] for angle in ['left','right','entry']}
print('Patch | target | low | medium | high')
for name,angle,art,actual in areas:
    print(name,median(reference,art),*(median(images[tier,angle],actual) for tier in ['','-medium','-high']))
