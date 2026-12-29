"""Compare the rack and the three paint colours directly with the studio reference."""
from pathlib import Path
from PIL import Image
import numpy as np
OUT=Path.home()/'ssd/ironflare/rebuild323/mif'
sheet=Image.open('zig-out/environment-review/rebuild323/references/006-boards.png').convert("RGB")
patches=[
('entry','turquoise',(156,166,219,212),(257,184,315,226)),
('entry','vermilion',(284,157,337,209),(381,180,428,223)),
('entry','blue',(405,177,464,217),(493,187,549,226)),
('entry','mark',(169,363,178,371),(270,370,281,377)),
('entry','upright',(94,162,108,451),(178,162,194,461)),
('entry','header',(208,62,443,79),(302,71,528,88)),
('entry','cap',(195,32,435,48),(279,50,502,61)),
('entry','highback',(185,229,203,244),(290,227,303,246)),
('entry','ratchet',(161,261,201,272),(266,257,303,270)),
('back','reverse',(1037,231,1099,277),(513,247,545,284)),
('back','red base',(929,224,967,278),(378,248,415,285)),
('back','blue base',(795,232,838,281),(257,247,292,285))]
for suffix in ('','-medium','-high'):
    errors=[]
    print('006'+suffix,'reference, rendered')
    for view,mat,a,b in patches:
        image=Image.open(OUT/('006'+suffix+'-'+view+'.png')).convert('RGB')
        assert image.size==(800,640)
        aa,bb=[np.asarray(im.crop(c)).mean((0,1)) for im,c in ((sheet,a),(image,b))]
        print(mat,aa.round().astype(int),bb.round().astype(int))
        errors.append(abs(aa-bb))
    print('Mean absolute channel difference',round(np.mean(errors),2))

