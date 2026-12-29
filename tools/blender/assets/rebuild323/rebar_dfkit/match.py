"""Compare corresponding material regions in the sheet and the review views."""
from plan import *
from PIL import Image
import numpy as np
SHEET="zig-out/environment-review/rebuild323/references/071-rebar.png"
REGIONS=[('entry','post',(115,113,122,153),(186,122,193,169)),
('entry','hoop',(138,163,181,168),(204,185,252,189)),
('entry','bundle',(228,485,411,542),(312,516,492,563)),
('entry','strap',(196,476,209,543),(286,512,298,561)),
('entry','timber',(75,571,125,604),(178,579,218,601)),
('left','skid',(119,1184,522,1209),(155,580,546,601))]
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
