"""Reproducible patch measurements of the level elevations in sRGB, 0–255."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np

root = Path.home()/'ssd/ironflare/rebuild323/dfkit'
ref = Image.open('zig-out/environment-review/rebuild323/references/014-fence.png')
# Each entry samples wood clear of adjacent gaps and hardware or the snow interior.
areas = {
    'pickets': [('entry',(x-8,210,x+8,259),(400+51.4*(i-5)-9,258,400+51.4*(i-5)+9,323))
                for i,x in zip((0,1,2,3,4,6,7,8,9,10),[175,221,266,310,353,395,439,484,533,582])],
    'posts': [('entry',(109,199,140,265),(70,253,100,324)),
              ('entry',(620,201,643,263),(700,253,730,324))],
    'rails': [('entry',(151,y-6,596,y+6),(120,t-9,680,t+9)) for y,t in ((169,199),(306,376))],
    'drift': [('entry',(295,425,392,460),(285,531,404,571))],
    'powder': [('entry',(153,146,589,151),(131,169,667,173))],
    'braces': [('back',(879,242,892,272),(78,268,94,317)),
               ('back',(1415,245,1429,275),(706,268,722,317)),
               ('left',(229,821,247,838),(245,391,259,410)),
               ('right',(1278,810,1294,834),(545,392,557,408))],
}

def rgb(source,box):
    return np.asarray(source.crop(tuple(round(n) for n in box)))[:,:,:3].mean((0,1))

def fmt(triplet):
    return '/'.join(str(int(round(n))) for n in triplet)

if __name__=='__main__':
    tiers = sys.argv[1:] or ['014','014-medium','014-high']
    print('Area / reference /',*tiers)
    ims = [{v:Image.open(root/f'{tag}-{v}.png') for v in ('entry','back','left','right')} for tag in tiers]
    for name,patches in areas.items():
        means = [np.mean([rgb(ref,box) for v,box,other in patches],axis=0)]
        for views in ims:
            means.append(np.mean([rgb(views[v],other) for v,box,other in patches],axis=0))
        print(name.ljust(9),*(fmt(t) for t in means))
