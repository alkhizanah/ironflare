"""Sample equivalent, unobstructed material patches at native render size.
Run from the repo with python patches.py [032 ...] after rendering.
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image

base = Path.home()/'ssd/ironflare/rebuild323'
sheet = Image.open('zig-out/environment-review/rebuild323/references/032-rope.png')
samples={
 'far lay':[('entry',(232,142,239,169),(107,137,114,172))],
 'mid lay':[('entry',(205,284,212,307),(107,266,114,329))],
 'tail lay':[('entry',(115,568,133,595),(108,526,114,534))],
 'crimp':[('entry',(147,455,168,480),(106,79,115,94))],
 'return':[('back',(860,151,866,178),(686,135,692,184))],
}
def colour(image,box):
    return np.asarray(image.crop(box))[:,:,:3].mean((0,1))

def fmt(triplet):
    return '/'.join(str(round(v)) for v in triplet)

if __name__=='__main__':
    names = ['before',*(sys.argv[1:] or ['032','032-medium','032-high'])]
    print('Material / sheet /',*names)
    images = [{v:Image.open((base/'before' if name=='before' else base/'dfkit')/
              (('032' if name=='before' else name)+'-'+v+'.png')) for v in ('entry','back')} for name in names]
    error = []
    for group,rects in samples.items():
        target = np.array([colour(sheet,r) for v,r,p in rects])
        actual = np.array([[colour(ims[v],p) for v,r,p in rects] for ims in images])
        print(group.ljust(11),fmt(target.mean(0)),*(fmt(item.mean(0)) for item in actual))
        error.append(np.abs(actual-target))
    print('Mean absolute RGB error over all patches',np.concatenate(error,axis=1).mean((1,2)).round(2))
