"""Fixed sample masks in the generated sheet and matching studio views."""
from pathlib import Path
import numpy as np
from PIL import Image
from plan import ID,OUT,ASSET
import sys
SHEET=Path('zig-out/environment-review/rebuild323/references')/(ID+'-'+ASSET.lower()+'.png')
SAMPLES={
 'rear':('back',(836,224,1045,486),(303,261,500,520)),
 'siding':('right',(1024,885,1166,1121),(498,257,589,518)),
 'jamb':('entry',(195,202,204,357),(286,267,296,429)),
 'gate':('entry',(344,439,409,454),(407,492,467,503)),
 'amber':('entry',(188,370,206,386),(293,450,307,460)),
 'clock':('entry',(298,112,327,153),(385,196,407,228)),
 'timer':('entry',(158,401,177,426),(269,469,284,488)),
 'launch':('entry',(224,531,409,569),(328,558,461,574)),
 'snow':('right',(907,715,1127,795),(382,94,548,177)),
 'window':('right',(969,878,989,918),(432,276,449,320))}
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
