"""Compare corresponding material regions in the sheet and the review views."""
from plan import *
from PIL import Image
import numpy as np
SHEET="zig-out/environment-review/rebuild323/references/058-framebay.png"
REGIONS=[
('entry','column',(80,206,104,450),(125,300,145,550)),
('entry','column',(578,196,597,448),(656,300,675,550)),
('entry','web',(198,130,436,145),(220,180,540,199)),
('entry','deck',(185,43,384,104),(180,65,420,145)),
('entry','fitting',(78,151,95,162),(126,193,144,211)),
('entry','pad',(60,506,118,517),(115,599,155,605)),
('back','deck',(975,48,1203,106),(379,69,622,149)),
('left','column',(96,760,103,966),(77,262,110,522)),
('right','column',(784,752,799,1015),(77,262,110,522))]
def compare(path):
    def read(p):return np.array(Image.open(p).convert('RGB'))
    def sample(a,rect,ratio):
        x,y,u,v=np.rint(np.array(rect)*ratio).astype(int)
        p=a[y:v,x:u]
        return p.mean((0,1)).round().astype(int),round(p.mean(2).std(),1)
    ref=read(SHEET)
    for view,label,s,p in REGIONS:
        dest=path.with_name(path.name.replace('-entry','-'+view))
        if dest.is_file():
            im=read(dest)
            print(view,label,*sample(ref,s,1),*sample(im,p,im.shape[1]/800))
if __name__=='__main__':compare(OUT/(ID+'-high-entry.png'))
