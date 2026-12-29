"""Compare corresponding surface regions in the studio sheet and four saved elevations."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
sheet=Image.open('zig-out/environment-review/rebuild323/references/066-pallet.png')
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
    for name in (['066'] if preview else ['before','066','066-medium','066-high']):
        stem=root/'before/066' if name=='before' else root/'dfkit'/name
        if preview:stem=Path("/home/siduck/ssd/tmp/ibl_dfkit_066_preview/dfkit/066")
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
for v,x in [('entry',0),('back',627)]:
    for i,(y,z) in enumerate([(121,125),(216,232),(311,356),(402,469)]):
        samples.append((v+str(i),'all',v,(255+x,y-26,358+x,y+26),(329,z-32,472,z+32)))
    samples.append((v+'strap','all',v,(189+x,82,202+x,452),(241,88,258,510)))
    samples.append((v+'timber','all',v,(74+x,500,113+x,528),(110,557,158,596)))
for v,x in [('left',0),('right',627)]:
    for i,(y,z) in enumerate([(755,136),(859,260),(961,373),(1051,484)]):
        samples.append((v+str(i),'all',v,(264+x,y-28,355+x,y+28),(342,z-28,454,z+28)))
    samples.append((v+'timber','all',v,(103+x,1129,136+x,1168),(166,559,221,605)))
report(samples)
