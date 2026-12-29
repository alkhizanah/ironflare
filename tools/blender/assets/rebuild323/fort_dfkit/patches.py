"""Measure matched packed-snow faces in unscaled reference and render pixels.
From the repository run python patches.py [018 ...] after rendering.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

base = Path.home()/'ssd/ironflare/rebuild323'
sheet = Image.open('zig-out/environment-review/rebuild323/references/018-fort.png')
samples = {
    # Each row pairs flat areas of the same course, orientation and material.
    'upper': [('entry',(342,112,456,147),(267,208,359,242)),
              ('back',(1037,182,1175,224),(439,241,552,282)),
              ('left',(198,620,313,670),(236,245,337,286))],
    'middle': [('entry',(424,204,536,236),(416,297,469,333)),
               ('back',(1118,270,1250,322),(330,332,465,373)),
               ('left',(310,736,425,778),(353,338,451,380))],
    'base': [('back',(891,353,953,402),(208,420,296,454)),
             ('left',(245,830,345,874),(258,429,373,466)),
             ('entry',(599,313,646,343),(589,418,637,456))],
    'bank': [('entry',(148,382,230,422),(207,446,318,478)),
             ('back',(1131,387,1269,423),(390,443,490,476))],
}

def colour(image,box):
    return np.asarray(image.crop(box))[:,:,:3].mean((0,1))

def fmt(triplet):
    return '/'.join(str(round(v)) for v in triplet)

if __name__=='__main__':
    names = ['before',*(sys.argv[1:] or ['018','018-medium','018-high'])]
    print('Material / sheet /',*names)
    images = [{v:Image.open((base/'before' if name=='before' else base/'dfkit')/
              (('018' if name=='before' else name)+'-'+v+'.png')) for v in ('entry','back','left')} for name in names]
    error = []
    for group,rects in samples.items():
        target = np.array([colour(sheet,r) for v,r,p in rects])
        actual = np.array([[colour(ims[v],p) for v,r,p in rects] for ims in images])
        print(group.ljust(9),fmt(target.mean(0)),*(fmt(item.mean(0)) for item in actual))
        error.append(np.abs(actual-target))
    print('Mean absolute RGB error over all patches',np.concatenate(error,axis=1).mean((1,2)).round(2))
