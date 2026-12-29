"""Compare median RGB from matching reference and review patches. Run at the repository root."""
from pathlib import Path
from PIL import Image
import numpy as np
P=Path('zig-out/environment-review/rebuild323/references')
D=Path.home()/'ssd/ironflare/rebuild323/dfkit'
def read(p):return np.asarray(Image.open(p))[:,:,:3]
def med(im,box):
 x,y,X,Y=box
 return np.median(im[y:Y,x:X],axis=(0,1)).astype(int)
for i in ['047','048','049']:
 ref=read(next(P.glob(i+'*.png')))
 red=i=='049'
 for tier in ('','-medium','-high'):
  if not (D/(i+tier+'-right.png')).exists(): continue
  front=read(D/(i+tier+'-entry.png'));door=read(D/(i+tier+'-right.png'))
  rear=read(D/(i+tier+'-back.png')) if (D/(i+tier+'-back.png')).exists() else front
  print(i,tier)
  for name,im,study,target in [('broad',front,(93,177,625,328),(93,260,630,409)),('rear',rear,(818,186,1450,350),(89,248,697,432)),('post',front,(40,166,51,342),(50,253,58,404)),('door',door,(962,695,1002,735) if red else (959,720,996,777),(277,308,337,368)),('rod',door,(1019,674,1027,706) if red else (1006,645,1015,682),(263,309,269,382)),('roof',front,(86,61,677,98) if red else (188,87,223,94),(100,150,653,197) if red else (82,166,125,177))]:
   print(name,*med(ref,study),'vs',*med(im,target))
