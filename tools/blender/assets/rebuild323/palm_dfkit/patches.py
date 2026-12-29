"""Compare leaf and trunk regions in the four orthographic elevations.
Use whole regions in all views to avoid bias from different individual pinnae.
"""
from pathlib import Path
import sys
from PIL import Image
import numpy as np
ROOT=Path.home()/'ssd/ironflare/rebuild323'
names=['entry','back','left','right']
sheet=Image.open('zig-out/environment-review/rebuild323/references/043-palm.png')
def sample(im):
    a=np.asarray(im.convert('RGB'),dtype='f')
    r,g,b=a.transpose(2,0,1)
    foreground=g<178
    y,x=np.where(foreground)
    h=(np.arange(im.height)[:,None]-y.min())/(y.max()-y.min())
    # Discard studio gray and pale edge pixels in the gaps between pinnae.
    foliage=(g>b+11)&(r<g*1.26)&foreground
    bark=(r>b+9)&(g<185)
    regions=[foliage&(h<.172),foliage&(h>=.172)&(h<.311),
             foliage&(h>=.311)&(abs(np.arange(im.width)[None,:]-im.width*.5)>im.width*.064)&(h<.545),
             bark&(h>=.5)&(h<.69)&(abs(np.arange(im.width)[None,:]-im.width*.5)<im.width*.10),
             bark&(h>=.71)&(h<.92),bark&(h>=.94)&(h<.995)]
    for region in regions:assert region.sum()>24,region.sum()
    return np.asarray([np.median(a[region],0) for region in regions])
ref=np.array([sample(sheet.crop((x,y,x+512,y+768))) for x,y in [(0,0),(512,0),(0,768),(512,768)]])
def fmt(t):return '/'.join(str(round(x)) for x in t)
preview='--preview' in sys.argv
for name in (['043'] if preview else ['before','043','043-medium','043-high']):
    stem=ROOT/'before/043' if name=='before' else ROOT/'dfkit'/name
    def view(key):
        f=stem.with_name(stem.name+'-'+key+'.png')
        im=Image.open(f)
        if not preview and name!='before':
            assert im.size==(800,640)
            assert f.stat().st_mtime_ns>max(stem.with_suffix(s).stat().st_mtime_ns for s in ('.blend','.glb'))
            im.load()
        return im
    if not preview:view('front');view('rear')
    val=np.array([sample(view(key)) for key in names])
    for i,part in enumerate(['spears','middle','older','upper','lower','foot']):
        print(name,part,'sheet',fmt(ref[:,i].mean(0)),'render',fmt(val[:,i].mean(0)),'views',*(fmt(v[i]) for v in val))
    print(name,'MAE',abs(ref-val).mean().round(2))
