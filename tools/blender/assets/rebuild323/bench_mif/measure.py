"""Compare the bench's studio materials to corresponding regions on the turnaround."""
from layout import OUT
from PIL import Image
import numpy as np
from pathlib import Path
sheet = Image.open('zig-out/environment-review/rebuild323/references/005-bench.png').convert('RGB')
patches=[
('entry','backrest',(163,130,600,155),(157,199,609,225)),
('entry','stone',(94,333,160,425),(93,399,151,486)),
('entry','seat',(302,277,550,304),(294,345,532,374)),
('entry','seat snow',(91,250,199,280),(95,322,194,348)),
('back','steel',(886,119,907,142),(666,201,686,221)),
('right','granite',(1066,826,1192,908),(307,418,467,507)),
('right','cut ends',(1018,786,1080,799),(253,378,307,397)),
('right','foot snow',(1146,950,1201,971),(399,567,467,593))]
for suffix in ('','-medium','-high'):
    errors=[]
    print('005'+suffix,'sheet, render')
    for view,mat,a,b in patches:
        image=Image.open(OUT/('005'+suffix+'-'+view+'.png')).convert('RGB')
        assert image.size==(800,640)
        aa,bb=[np.asarray(im.crop(c)).mean((0,1)) for im,c in ((sheet,a),(image,b))]
        print(mat,aa.round().astype(int),bb.round().astype(int))
        errors.append(abs(aa-bb))
    print('Mean absolute channel difference',round(np.mean(errors),2))
