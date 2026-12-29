"""Compare mean sRGB values in matching regions under the shared studio lights."""
from PIL import Image
import numpy as np
from pathlib import Path

root=Path.home()/'ssd/ironflare/rebuild323/studio'
ref=Image.open('zig-out/environment-review/rebuild323/references/040-trough.png').convert('RGB')
regions={"side":["left",[181,707,478,776],[175,272,572,339]],"leg":["left",[141,854,217,933],[112,420,182,495]],"post":["left",[665,617,716,869],[709,193,745,447]],"end":["back",[1041,235,1189,335],[350,363,455,433]],"iron":["left",[113,713,137,775],[136,268,153,322]]}
def sample(im,box):
    return np.array(im.crop(box)).mean(axis=(0,1)).round().astype(int)
print('material, reference, Low, Medium, High')
for key,(view,refbox,viewbox) in regions.items():
    print(key,sample(ref,refbox),end=' ')
    for suffix in ('','-medium','-high'):
        img=Image.open(root/('040'+suffix+'-'+view+'.png')).convert('RGB')
        print(sample(img,viewbox),end=' ')
    print()
