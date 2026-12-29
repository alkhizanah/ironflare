"""Compare corresponding surface regions in the studio sheet and four saved elevations."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
sheet=Image.open('zig-out/environment-review/rebuild323/references/065-mixer.png')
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
    for name in (['065'] if preview else ['before','065','065-medium','065-high']):
        stem=root/'before/065' if name=='before' else root/'dfkit'/name
        if preview:stem=Path("/home/siduck/ssd/tmp/ibl_dfkit_065_preview/dfkit/065")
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
 ('upper','yellow','entry',(183,202,434,266),(302,235,497,310)),
 ('lower','yellow','entry',(225,349,366,376),(315,397,464,423)),
 ('rear','yellow','back',(843,192,1059,255),(294,259,498,322)),
 ('left','yellow','left',(183,827,237,907),(231,212,298,291)),
 ('right','yellow','right',(1018,813,1072,906),(486,221,545,298)),
 ('gear','tone','entry',(262,325,363,347),(365,369,433,386)),
 ('inside','tone','entry',(250,66,343,161),(353,88,445,154)),
 ('steering','dark','left',(251,805,404,950),(321,204,465,342)),
 ('foreleg','dark','entry',(140,417,162,538),(213,423,250,579)),
 ('rubber','dark','left',(123,1098,152,1160),(205,509,220,548)),
 ('pad','dark','entry',(137,576,169,586),(217,588,250,600)),
 ('motor','yellow','right',(861,971,970,1078),(370,403,472,504)),
])
