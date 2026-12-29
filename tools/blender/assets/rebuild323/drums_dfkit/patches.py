"""Compare corresponding surface regions in the studio sheet and four saved elevations."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
sheet=Image.open('zig-out/environment-review/rebuild323/references/054-drums.png')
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
    for name in (['054'] if preview else ['before','054','054-medium','054-high']):
        stem=root/'before/054' if name=='before' else root/'dfkit'/name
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
# Two drums are visible in each lower elevation. Reject narrow portions
# near the edges to keep the shade gradation separate from the enamel hue.
for view,xoff,yoff,keys in [
    ('entry',0,0,('red','yellow')),
    ('back',768,0,('grey','blue')),
    ('left',0,512,('blue','red')),
    ('right',768,512,('yellow','grey'))]:
    for idx,key in enumerate(keys):
        rx=250+idx*268+xoff
        sx=230+idx*340 if not yoff else 220+idx*360
        for j,(a,b,c,d) in enumerate([(119,173,212,263),(216,276,299,351),(313,365,397,457)]):
            samples.append((view+key+str(j),'tone',view,(rx-65,yoff+a,rx+65,yoff+b),(sx-65,c,sx+65,d)))
samples += [
    ('deck-end','tone','entry',(74,404,374,413),(58,494,134,503)),
    ('deck-side','tone','left',(73,919,356,928),(54,516,363,526)),
    ('block','tone','entry',(65,422,98,444),(49,508,84,524)),
    ('block-side','tone','left',(67,938,100,957),(52,533,84,555))]
report(samples)
