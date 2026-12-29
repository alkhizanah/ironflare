"""Compare mean sRGB values in matching regions under the shared studio lights."""
from PIL import Image
import numpy as np
from pathlib import Path

root=Path.home()/'ssd/ironflare/rebuild323/studio'
ref=Image.open('zig-out/environment-review/rebuild323/references/041-washhouse.png').convert('RGB')
regions={"north door":["entry",[139,222,199,318],[133,342,183,426]],"third door":["entry",[495,222,545,318],[439,342,481,426]],"centre post":["entry",[435,223,455,354],[382,350,393,458]],"side":["right",[1230,587,1496,654],[221,275,512,386]],"bench":["right",[1250,733,1441,745],[306,460,549,477]],"rear":["rear",[1132,196,1503,314],[342,334,574,394]]}
def sample(im,box):
    return np.array(im.crop(box)).mean(axis=(0,1)).round().astype(int)
print('material, reference, Low, Medium, High')
for key,(view,refbox,viewbox) in regions.items():
    print(key,sample(ref,refbox),end=' ')
    for suffix in ('','-medium','-high'):
        img=Image.open(root/('041'+suffix+'-'+view+'.png')).convert('RGB')
        print(sample(img,viewbox),end=' ')
    print()
