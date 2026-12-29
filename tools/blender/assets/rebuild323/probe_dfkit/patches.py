"""Sample equivalent, unobstructed material patches at native render size.
Run from the repo with python patches.py [028 ...] after rendering.
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image

base = Path.home()/'ssd/ironflare/rebuild323'
sheet = Image.open('zig-out/environment-review/rebuild323/references/028-probe.png')
samples={
 'ring':[('entry',(219,44,226,56),(345,61,351,72))],
 'alloy':[('entry',(235,212,246,259),(359,211,366,256))],
 'red':[('entry',(232,181,249,194),(357,182,368,192))],
 'orange':[('entry',(345,393,351,411),(479,394,485,410))],
 'blade':[('entry',(288,466,305,481),(430,449,445,467))],
 'packed':[('entry',(213,553,301,598),(375,539,433,574))],
 'loose':[('entry',(125,504,192,544),(292,498,344,535))],
 'back snow':[('back',(777,527,916,590),(384,504,485,554))],
}
def colour(image,box):
    return np.asarray(image.crop(box))[:,:,:3].mean((0,1))

def fmt(triplet):
    return '/'.join(str(round(v)) for v in triplet)

if __name__=='__main__':
    names = ['before',*(sys.argv[1:] or ['028','028-medium','028-high'])]
    print('Material / sheet /',*names)
    images = [{v:Image.open((base/'before' if name=='before' else base/'dfkit')/
              (('028' if name=='before' else name)+'-'+v+'.png')) for v in ('entry','back')} for name in names]
    error = []
    for group,rects in samples.items():
        target = np.array([colour(sheet,r) for v,r,p in rects])
        actual = np.array([[colour(ims[v],p) for v,r,p in rects] for ims in images])
        print(group.ljust(11),fmt(target.mean(0)),*(fmt(item.mean(0)) for item in actual))
        error.append(np.abs(actual-target))
    print('Mean absolute RGB error over all patches',np.concatenate(error,axis=1).mean((1,2)).round(2))
