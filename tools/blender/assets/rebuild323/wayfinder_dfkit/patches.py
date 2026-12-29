"""Compare same-sized physical patches on each sign, its shaft and the snow."""
from pathlib import Path
from PIL import Image
import numpy as np,sys

root=Path.home()/'ssd/ironflare/rebuild323'
ref=Image.open('zig-out/environment-review/rebuild323/references/042-wayfinder.png')
samples=[
    ('upper','entry',(155,102,214,149),(328,98,373,132)),
    ('middle','entry',(105,201,204,239),(289,179,364,203)),
    ('lower','entry',(172,295,216,341),(341,249,372,283)),
    ('rear top','back',(634,104,702,146),(313,100,351,131)),
    ('rear mid','back',(832,200,909,244),(451,182,493,208)),
    ('mast','entry',(239,373,282,627),(394,315,425,505)),
    ('back','back',(746,364,790,621),(375,310,406,504)),
    ('left','left',(241,1144,284,1366),(385,323,410,501)),
    ('right','right',(740,1133,785,1326),(389,318,416,489)),
    ('foot','entry',(239,639,286,653),(390,519,429,534)),
    ('base','entry',(169,704,369,725),(332,578,481,594)),
    ('cap','entry',(245,42,277,53),(399,54,418,62)),
]

def read(img,box,width):
    a=np.asarray(img.crop(tuple(round(v*img.width/width) for v in box)))[:,:,:3]
    return np.rint(a.mean((0,1))).astype(int)

for stem in (['042'] if '--preview' in sys.argv else ['before','042','042-medium','042-high']):
    path=root/'before/042' if stem=='before' else root/'dfkit'/stem
    images={}
    for v in (['entry','back','left'] if '--preview' in sys.argv else ['front','rear','entry','back','left','right']):
        f=path.with_name(path.name+'-'+v+'.png')
        images[v]=Image.open(f)
        if stem!='before' and '--preview' not in sys.argv:
            assert images[v].size==(800,640)
            assert f.stat().st_mtime_ns>=max(path.with_suffix(ext).stat().st_mtime_ns for ext in ('.blend','.glb'))
            images[v].load()
    err=[]
    for key,v,a,b in samples:
        if v not in images: continue
        expected,measured=read(ref,a,1024),read(images[v],b,800)
        err.extend(abs(measured-expected))
        print(stem,key,expected,measured)
    print(stem,'MAE',round(float(np.mean(err)),2))
