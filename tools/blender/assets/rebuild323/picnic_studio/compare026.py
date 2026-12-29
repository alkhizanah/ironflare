"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""
from pathlib import Path
from PIL import Image
import numpy as np

def rgb(path):
    return np.array(Image.open(path).convert("RGB"))

def median(im,rect):
    x,y,X,Y=rect
    return np.median(im[y:Y,x:X],axis=(0,1)).round().astype(int)

reference=rgb('zig-out/environment-review/rebuild323/references/026-picnic.png')
folder=Path.home()/'ssd/ironflare/rebuild323/studio'
areas=[
    ('top edge','entry',(219,182,351,193),(234,242,357,256)),
    ('seat edge','entry',(193,332,285,342),(288,394,387,407)),
    ('front leg','entry',(112,381,137,414),(134,459,154,494)),
    ('A brace','entry',(290,220,303,229),(262,282,280,291)),
    ('end grain','right',(1000,637,1050,649),(313,239,358,257)),
    ('leg side','right',(954,885,976,915),(174,501,202,527)),
    ('crossbeam','right',(1043,797,1101,815),(280,394,340,418)),
    ('snow','entry',(256,113,298,120),(217,182,296,209)),
    ('exposed top','entry',(430,131,504,140),(435,192,513,201)),
]
images={(tier,angle):rgb(folder/f'026{tier}-{angle}.png') for tier in ['','-medium','-high'] for angle in ['entry','right']}
print('Patch | target | low | medium | high')
for name,angle,art,actual in areas:
    print(name,median(reference,art),*(median(images[tier,angle],actual) for tier in ['','-medium','-high']))
