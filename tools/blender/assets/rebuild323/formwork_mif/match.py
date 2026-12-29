"""Compare corresponding material regions in the sheet and the review views."""
from plan import *
from PIL import Image
import numpy as np
SHEET="zig-out/environment-review/rebuild323/references/056-formwork.png"
REGIONS=[
('entry','ply1',(69,246,146,327),(128,263,221,353)),
('entry','ply2',(204,241,286,328),(277,255,371,352)),
('entry','mid rail',(84,339,121,345),(142,369,211,375)),
('entry','guard',(78,38,204,42),(136,38,289,42)),
('back','back ply',(831,349,916,392),(278,391,368,432)),
('back','waler',(819,218,844,231),(266,240,294,253)),
('left','upright',(339,778,355,945),(398,196,410,370)),
('right','upright',(901,778,915,945),(388,196,403,370))]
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
