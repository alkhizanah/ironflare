"""Fixed sample masks in the generated sheet and matching studio views."""
from pathlib import Path
import numpy as np
from PIL import Image
from plan import ID,OUT,ASSET
import sys
SHEET=Path('zig-out/environment-review/rebuild323/references')/(ID+'-'+ASSET.lower()+'.png')
SAMPLES={
  'shaft':('back',(745,472,789,627),(383,415,417,536)),
  'head':('entry',(146,38,363,55),(305,50,495,62)),
  'plate':('entry',(246,559,266,576),(392,467,408,482)),
  'snow':('entry',(180,705,221,712),(349,580,377,584)),
  'stone':('entry',(181,718,331,738),(343,588,456,601)),
  'sheave':('left',(183,840,205,855),(349,84,367,98))}
def sample(im,box):
    x,y,u,v=box
    return im[y:v,x:u].reshape(-1,3).mean(0).round().astype(int)
def compare(path):
    load=lambda p:np.asarray(Image.open(p).convert('RGB'))
    ref=load(SHEET)
    for key,(view,source,dst) in SAMPLES.items():
        image=load(path.with_name(path.name.replace('-entry','-'+view)))
        print(key,sample(ref,source),sample(image,dst))
if __name__=='__main__':
    for stem in sys.argv[1:] or [ID+'-high']:compare(OUT/(stem+'-entry.png'))
