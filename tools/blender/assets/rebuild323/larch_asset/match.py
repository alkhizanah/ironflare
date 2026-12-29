"""Compare sRGB colors and canopy occupation under the shared review conditions."""
from pathlib import Path
from PIL import Image
import numpy as np
import sys

def sample(path,ref=False):
    im=np.array(Image.open(path).convert('RGB')).astype('f')
    if ref:
        im=im[10:750,70:450]
    else:
        im=im[41:599,255:545]
    r,g,b=im.transpose(2,0,1)
    foliage=(r<160)&(g>b+11)&(g>r+2)
    wood=(r>b+13)&(r>g+6)&(r<180)
    shade=(r<168)&(g<170)
    print(path.name)
    for tag,low,high,mask in (('leader',0,.175,foliage),('mid',.175,.42,foliage),('low',.42,.67,foliage),('bark',.675,.951,wood)):
        zone=slice(int(len(r)*low),int(len(r)*high))
        cols=im[zone][mask[zone]]
        print(tag,np.rint(cols.mean(axis=0)).astype(int) if len(cols) else None,'mask %.1f%%, cover %.1f%%'%(100*mask[zone].mean(),100*shade[zone].mean()))
if __name__=='__main__':
    sample(Path('zig-out/environment-review/rebuild323/references/019-larch.png'),True)
    for stem in sys.argv[1:] or ('019','019-medium','019-high'):
        sample(Path.home()/f'ssd/ironflare/rebuild323/asset/{stem}-entry.png')
