"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""
from pathlib import Path
from PIL import Image
import numpy as np

def rgb(path):
    return np.array(Image.open(path).convert("RGB"))

def median(im,rect):
    x,y,X,Y=rect
    return np.median(im[y:Y,x:X],axis=(0,1)).round().astype(int)

reference=rgb('zig-out/environment-review/rebuild323/references/030-ranger.png')
folder=Path.home()/'ssd/ironflare/rebuild323/studio'
areas=[
 ('pole','entry',(142,178,151,365),(139,188,149,442)),
 ('orange','entry',(95,68,113,98),(96,94,111,131)),
 ('fabric','entry',(66,80,84,100),(66,99,86,128)),
 ('sill','entry',(413,411,498,419),(446,507,526,516)),
 ('glass','entry',(389,361,450,394),(447,466,499,498)),
 ('shutter','entry',(402,317,562,348),(459,430,581,454)),
 ('jamb','right',(1000,840,1009,931),(370,448,377,544)),
 ('door','right',(1024,879,1072,921),(390,471,430,512)),
 ('wall','back',(888,314,905,386),(269,431,288,506)),
 ('slate','entry',(360,179,502,232),(410,267,563,333)),
 ('fieldstone','entry',(419,473,641,494),(456,575,678,598)),
]
images={(tier,angle):rgb(folder/f'030{tier}-{angle}.png') for tier in ['','-medium','-high'] for angle in ['entry','back','right']}
print('Patch | target | rendered')
for name,angle,art,actual in areas:
    print(name,median(reference,art),*(median(images[tier,angle],actual) for tier in ('','-medium','-high')))
