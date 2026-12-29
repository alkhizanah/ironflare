"""Compare corresponding surface regions in the studio sheet and four saved elevations."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
sheet=Image.open('zig-out/environment-review/rebuild323/references/067-pedbar.png')
preview='--preview' in sys.argv
def rgb(c):return '/'.join(str(round(v)) for v in c)

def sample(im,box,key):
    a=np.asarray(im.crop(box),dtype='f')[:,:,:3]
    r,g,b=a.transpose(2,0,1)
    if key=='orange':
        mask=(r>g+64)
    elif key=='cream':
        mask=(g>150)
    elif key=='yellow':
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
    for name in (['067'] if preview else ['before','067','067-medium','067-high']):
        stem=root/'before/067' if name=='before' else root/'dfkit'/name
        if preview:stem=Path("/home/siduck/ssd/tmp/ibl_dfkit_067_preview/dfkit/067")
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

samples=[]
for view,x in [('entry',0),('back',768)]:
    for name,key,a,b in [
        ('paint','orange',(112,106,659,207),(83,181,715,279)),
        ('paper','cream',(112,106,659,207),(83,181,715,279)),
        ('handrail','all',(113,62,643,70),(92,130,705,141)),
        ('lower','all',(140,362,645,371),(127,441,676,449)),
        ('post','all',(74,93,82,344),(48,163,57,430)),
        ('clamp','all',(89,110,105,126),(60,171,80,189)),
        ('foot','all',(105,430,155,443),(91,502,136,513)),
        ('picket','all',(380,232,386,353),(397,307,403,425))]:
        samples.append((view+name,key,view,(a[0]+x,a[1],a[2]+x,a[3]),b))
for view,x in [('left',0),('right',768)]:
    samples.extend([(view+'post','all',view,(378+x,565,391+x,897),(392,68,408,526)),
                    (view+'foot','all',view,(338+x,956,427+x,973),(354,578,449,596))])
report(samples)
