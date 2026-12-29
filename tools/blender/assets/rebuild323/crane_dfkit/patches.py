"""Compare corresponding surface regions in the studio sheet and four saved elevations."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
sheet=Image.open('zig-out/environment-review/rebuild323/references/053-crane.png')
preview='--preview' in sys.argv
def rgb(c):return '/'.join(str(round(v)) for v in c)

def sample(im,box,key):
    a=np.asarray(im.crop(box),dtype='f')[:,:,:3]
    r,g,b=a.transpose(2,0,1)
    if key=='yellow':
        mask=(r>b+58)&(g>b+24)&(r>96)
    elif key=='wire':
        mask=(g<185)&(abs(g-r)<26)&(abs(b-r)<35)
    elif key=='dark':
        mask=(g<106)&(abs(g-r)<27)&(abs(b-r)<38)
    elif key=='aggregate':
        mask=(g<199)&(abs(r-b)<49)
    else:
        mask=np.ones_like(r,dtype=bool)
    if mask.sum()<3:mask=np.ones_like(r,dtype=bool)
    return np.median(a[mask],0)

def report(samples):
    results=[]
    for name in (['053'] if preview else ['before','053','053-medium','053-high']):
        stem=root/'before/053' if name=='before' else root/'dfkit'/name
        images={}
        for view in ['entry','back','left','right']+([] if preview else ['front','rear']):
            f=stem.with_name(stem.name+'-'+view+'.png')
            im=Image.open(f)
            if not preview and name!='before':
                assert im.size==(800,640)
                assert f.stat().st_mtime_ns>max(stem.with_suffix(s).stat().st_mtime_ns for s in ('.blend','.glb'))
                im.load()
            images[view]=im
        err=[]
        for label,key,view,a,b in samples:
            im=images[view]
            obs=sample(im,tuple(round(x*im.width/800) for x in b),key)
            target=sample(sheet,a,key)
            err.append(abs(obs-target))
            print(name,label,rgb(target),rgb(obs))
        print(name,'MAE',np.mean(err).round(2))

report([
    ('mast','yellow','entry',(417,224,455,513),(528,217,562,547)),
    ('mast-back','yellow','back',(800,224,839,513),(238,217,274,547)),
    ('mast-left','yellow','left',(294,850,331,1148),(384,190,417,528)),
    ('mast-right','yellow','right',(923,850,964,1148),(384,233,417,538)),
    ('arm','yellow','entry',(84,31,349,148),(187,43,465,152)),
    ('arm-back','yellow','back',(885,40,1172,146),(338,45,617,153)),
    ('block','yellow','entry',(39,268,55,291),(150,256,160,272)),
    ('A-frame','yellow','entry',(446,82,514,145),(553,105,620,160)),
    ('hoist','wire','entry',(44,41,48,268),(152,50,157,255)),
    ('foot','aggregate','entry',(385,599,407,610),(508,598,524,604)),
    ('ballast','aggregate','entry',(536,187,573,208),(624,186,648,200)),
    ('ballast-back','aggregate','back',(680,187,716,208),(152,186,176,200)),
    ('glass','dark','entry',(475,150,493,167),(581,162,594,177)),
])

