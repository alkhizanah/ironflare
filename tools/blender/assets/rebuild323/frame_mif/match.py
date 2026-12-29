"""Compare corresponding material regions in the sheet and the review views."""
from plan import *
from PIL import Image
import numpy as np
SHEET="zig-out/environment-review/rebuild323/references/057-frame.png"
REGIONS=[
('entry','column',(196,331,203,416),(189,411,195,493)),
('entry','column',(318,340,327,411),(327,410,334,484)),
('entry','deck',(144,108,190,147),(81,180,171,224)),
('entry','deck',(472,106,537,144),(480,172,591,205)),
('entry','lower deck',(335,225,426,252),(352,309,440,334)),
('entry','guard',(156,59,230,63),(550,130,580,132)),
('back','column',(1080,322,1090,408),(327,410,334,484)),
('left','column',(130,778,144,929),(55,420,65,556)),
('right','column',(1222,797,1232,919),(55,420,65,556))]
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
