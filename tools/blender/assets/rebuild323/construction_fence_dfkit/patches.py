"""Compare corresponding surface regions in the studio sheet and four saved elevations."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
sheet=Image.open('zig-out/environment-review/rebuild323/references/055-fence.png')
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
    for name in (['055'] if preview else ['before','055','055-medium','055-high']):
        stem=root/'before/055' if name=='before' else root/'dfkit'/name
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
for view,off in [('entry',0),('back',768)]:
    for name,box,obs in [
        ('outer',(51,112,60,416),(44,155,53,469)),
        ('centre',(371,188,381,324),(386,238,395,375)),
        ('top',(68,101,365,109),(61,141,379,147)),
        ('lower',(91,399,340,407),(67,455,369,462)),
        ('foot',(72,437,119,451),(72,497,109,505)),
        ('clamp',(368,165,402,177),(388,217,412,230))]:
        samples.append((view+name,'tone',view,tuple(v+off if i%2==0 else v for i,v in enumerate(box)),obs))
for view,off in [('left',0),('right',768)]:
    samples.extend([(view+'foot','tone',view,(272+off,954,293+off,970),(286,588,307,599)),
                    (view+'rail','tone',view,(377+off,556,391+off,921),(395,49,405,555)),
                    (view+'amber','tone',view,(301+off,956,329+off,960),(316,586,338,589))])
report(samples)

def wire_coverage(im,positions,top,bottom,r):
    # Integrate local contrast across a wire and compare to the frame.
    # This is stable for both full-pixel coverage and partial coverage.
    a=np.asarray(im,dtype='f')[int(top):int(bottom),:,1]
    samples=[]
    for x in map(round,positions):
        band=a[:,x-r:x+r+1]
        empty=np.percentile(band,90,axis=1,keepdims=True)
        samples.append(np.median(np.maximum(0,empty-band).sum(1)))
    return np.median(samples)
print('Integrated vertical wire contrast in green channel')
print('reference',wire_coverage(sheet,np.linspace(96,341,8),191,237,5))
for tag in (['055'] if preview else ['before','055','055-medium','055-high']):
    f=root/'before/055-entry.png' if tag=='before' else root/'dfkit'/(tag+'-entry.png')
    im=Image.open(f)
    s=im.width/800
    print(tag,wire_coverage(im,s*np.linspace(86,352,9),230*s,285*s,5)/s)
