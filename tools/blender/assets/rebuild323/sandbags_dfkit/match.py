"""Compare corresponding material regions in the sheet and the review views."""
from plan import *
from PIL import Image
import numpy as np
SHEET="zig-out/environment-review/rebuild323/references/073-sandbags.png"
REGIONS=[("entry","upper",(57,136,143,174),(68,223,137,251)),
("entry","upper 2",(198,136,267,171),(181,219,256,257)),
("entry","centre",(290,241,385,264),(307,325,380,348)),
("entry","bottom",(61,321,142,341),(75,403,135,420)),
("back","top",(1470,139,1574,173),(664,220,738,253)),
("left","top",(333,560,471,600),(338,209,460,256)),
("right","end",(1159,785,1283,823),(340,472,465,509))]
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
