"""Compare the four views, removing the grey cyclorama from color samples."""
from pathlib import Path
import numpy as np
from PIL import Image
from plan import OUT
SHEET=Path('zig-out/environment-review/rebuild323/references/043-palm.png')
def stats(im):
    a=np.array(im.convert('RGB'),dtype='f')
    r,g,b=a.transpose(2,0,1)
    # Olive and yellow green leaflets against the neutral studio backdrop.
    foliage=(g>b+13)&(g>r-17)&(g<191)
    wood=(r>b+8)&(r>g+4)&(r<190)
    result=[]
    for y,u,mask in [(0,.17,foliage),(.17,.35,foliage),(.35,.58,foliage),(.60,.95,wood)]:
        sl=slice(round(y*len(a)),round(u*len(a)))
        colors=a[sl][mask[sl]]
        result.append((colors.mean(0).round().astype(int).tolist(),round(100*mask[sl].mean(),1)))
    return result
def compare(path):
    sheet=Image.open(SHEET)
    for view,rect in [('entry',(9,16,511,738)),('back',(524,16,1023,738)),
                      ('left',(4,773,503,1508)),('right',(518,773,1019,1508))]:
        p=path.with_name(path.name.replace('-entry','-'+view))
        if p.exists():
            im=Image.open(p);q=im.width/800
            sample=im.crop(tuple(round(i*q) for i in (208,36,592,601)))
            print(view,'new, reference. Young / middle / old / trunk')
            print(stats(sample));print(stats(sheet.crop(rect)))
if __name__=='__main__':compare(OUT/'043-high-entry.png')
