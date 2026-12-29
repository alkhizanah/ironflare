"""Compare corresponding material regions in the sheet and the review views."""
from plan import *
from PIL import Image
import numpy as np
SHEET="zig-out/environment-review/rebuild323/references/072-sand.png"
REGIONS=[("entry","bank",(220,302,381,347),(269,358,408,438)),
("entry","shoulder",(416,186,485,248),(406,240,465,303)),
("entry","scoop",(520,248,579,301),(509,309,549,380)),
("back","slope",(1102,277,1248,326),(381,300,495,361)),
("left","slope",(287,703,407,796),(338,272,454,372)),
("right","slope",(1197,693,1283,804),(461,237,527,367))]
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
