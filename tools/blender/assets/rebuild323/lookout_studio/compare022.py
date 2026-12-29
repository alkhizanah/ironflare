"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""
from pathlib import Path
from PIL import Image
import numpy as np

def rgb(path):
    return np.array(Image.open(path).convert("RGB"))

def median(im,rect):
    x,y,X,Y=rect
    return np.median(im[y:Y,x:X],axis=(0,1)).round().astype(int)

reference=rgb('zig-out/environment-review/rebuild323/references/022-lookout.png')
folder=Path.home()/'ssd/ironflare/rebuild323/studio'
areas=[
    ('leg','entry',(112,578,123,613),(295,509,303,541)),
    ('girt','entry',(161,521,193,531),(319,470,349,479)),
    ('deck','entry',(164,240,206,247),(322,258,366,265)),
    ('pier','entry',(92,690,127,712),(287,589,302,603)),
    ('wall','entry',(159,178,201,197),(328,205,363,222)),
    ('door','entry',(237,133,271,158),(383,166,415,192)),
    ('upper pane','entry',(167,104,182,123),(331,123,343,142)),
    ('lower pane','entry',(167,133,182,154),(331,154,343,173)),
    ('snow','entry',(192,45,243,52),(355,63,389,72)),
    ('plate','entry',(147,259,161,278),(308,273,319,286)),
]
images={(tier,angle):rgb(folder/f'022{tier}-{angle}.png') for tier in ['','-medium','-high'] for angle in ['entry']}
print('Patch | target | low | medium | high')
for name,angle,art,actual in areas:
    print(name,median(reference,art),*(median(images[tier,angle],actual) for tier in ['','-medium','-high']))
