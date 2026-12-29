"""Measure median sRGB in matching regions of the studio elevations and the art sheet."""
from pathlib import Path
from PIL import Image
import numpy as np

def rgb(path):
    return np.array(Image.open(path).convert("RGB"))

def median(im,rect):
    x,y,X,Y=rect
    return np.median(im[y:Y,x:X],axis=(0,1)).round().astype(int)

reference=rgb('zig-out/environment-review/rebuild323/references/038-toboggan.png')
folder=Path.home()/'ssd/ironflare/rebuild323/studio'

areas=[
    ('seat','entry',(371,108,399,189),(382,195,418,278)),
    ('rail top','entry',(224,163,243,194),(140,178,163,276)),
    ('crossbar','entry',(275,317,487,333),(285,329,523,350)),
    ('rail side','left',(186,722,426,740),(217,290,449,305)),
    ('runner','left',(193,848,429,867),(232,410,456,429)),
    ('post','left',(121,757,155,826),(149,328,181,392)),
    ('knot','entry',(206,310,226,331),(165,335,186,352)),
    ('end grain','back',(1135,290,1168,308),(375,367,425,385)),
]
if __name__=='__main__':
    import sys
    for tier in (sys.argv[1:] or ['','-medium','-high']):
        views={view:rgb(folder/f'038{tier}-{view}.png') for view in ('entry','left','back')}
        for name,view,ref,patch in areas:
            a=median(reference,ref)
            b=median(views[view],patch)
            print(tier,name,'art',a,'studio',b,'difference',b-a)
