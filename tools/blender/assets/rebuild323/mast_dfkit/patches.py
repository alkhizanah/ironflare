"""Sample equivalent, unobstructed material patches at native render size.
Run from the repo with python patches.py [023 ...] after rendering.
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image

base = Path.home()/'ssd/ironflare/rebuild323'
sheet = Image.open('zig-out/environment-review/rebuild323/references/023-mast.png')
samples = {
    'blue panel': [('entry',(326,401,365,462),(453,371,487,416)),
                   ('back',(672,401,696,411),(319,372,347,380))],
    'cabinet': [('entry',(216,537,247,560),(390,479,417,490))],
    'ceramic': [('entry',(234,92,290,99),(398,91,437,96)),
                ('entry',(235,112,289,118),(398,102,437,109)),
                ('entry',(235,132,289,139),(398,116,437,121))],
    'vane': [('entry',(309,53,323,59),(451,61,458,67))],
    'stake': [('entry',(172,581,178,607),(340,504,343,520))],
    'anchor': [('entry',(424,668,457,692),(509,579,527,594)),
              ('entry',(244,721,284,742),(411,587,428,601))],
    'foundation': [('entry',(302,686,346,708),(432,584,454,593))],
    'snow': [('entry',(135,689,198,712),(304,580,361,596))],
}
def colour(image,box):
    return np.asarray(image.crop(box))[:,:,:3].mean((0,1))

def fmt(triplet):
    return '/'.join(str(round(v)) for v in triplet)

if __name__=='__main__':
    names = ['before',*(sys.argv[1:] or ['023','023-medium','023-high'])]
    print('Material / sheet /',*names)
    images = [{v:Image.open((base/'before' if name=='before' else base/'dfkit')/
              (('023' if name=='before' else name)+'-'+v+'.png')) for v in ('entry','back')} for name in names]
    error = []
    for group,rects in samples.items():
        target = np.array([colour(sheet,r) for v,r,p in rects])
        actual = np.array([[colour(ims[v],p) for v,r,p in rects] for ims in images])
        print(group.ljust(11),fmt(target.mean(0)),*(fmt(item.mean(0)) for item in actual))
        error.append(np.abs(actual-target))
    print('Mean absolute RGB error over all patches',np.concatenate(error,axis=1).mean((1,2)).round(2))
