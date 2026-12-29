"""Comparable wood, galvanized steel, snow and sawn ends from four elevations."""
from plan import *
from PIL import Image
import numpy as np
SHEET="zig-out/environment-review/rebuild323/references/042-wayfinder.png"
REGIONS=[
('entry','upper',(156,107,214,146),(328,99,366,131)),
('entry','middle',(104,205,212,246),(284,176,367,208)),
('entry','bottom',(177,299,217,340),(338,252,368,284)),
('entry','post',(241,356,281,620),(394,300,425,503)),
('entry','socket',(236,641,255,677),(388,522,401,543)),
('entry','snow',(204,696,284,720),(367,575,449,590)),
('back','upper',(636,113,711,146),(288,97,346,129)),
('back','middle',(632,201,707,243),(294,173,346,204)),
('back','post',(745,370,788,624),(376,300,406,503)),
('left','end',(298,863,310,907),(421,107,429,138)),
('right','post',(745,1121,787,1385),(390,300,415,503))]
def compare(path):
    def read(p):return np.array(Image.open(p).convert('RGB'))
    def sample(a,rect):
        x,y,u,v=np.rint(np.array(rect)*(1 if a.shape[1]==1024 else a.shape[1]/800)).astype(int)
        p=a[y:v,x:u]
        return (p.mean((0,1)).round().astype(int),round(p.mean(2).std(),1))
    ref=read(SHEET)
    for view,label,s,p in REGIONS:
        dest=path.with_name(path.name.replace('-entry','-'+view))
        if dest.is_file():print(view,label,*sample(ref,s),*sample(read(dest),p))
if __name__=='__main__':compare(OUT/'042-high-entry.png')
