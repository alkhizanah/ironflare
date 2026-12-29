"""Corresponding semantic patches in the fixed lighting rig and the approval sheet."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np

root=Path('/home/siduck/ssd/ironflare/rebuild323/asset')
ref=Image.open('zig-out/environment-review/rebuild323/references/017-flood.png').convert('RGB')
assert ref.size==(1024,1536)
probes=[
 ('Glass','entry',(174,69,214,110),(346,70,371,94)),
 ('Face','entry',(149,65,156,104),(329,68,333,94)),
 ('Mast','entry',(245,289,265,405),(371,223,386,346)),
 ('Collar','entry',(243,245,269,254),(369,189,391,196)),
 ('Concrete','entry',(180,717,370,729),(346,590,452,601)),
 ('Cabinet','entry',(316,632,365,677),(410,551,448,578)),
 ('Tilt fork','right',(275,865,284,895),(378,94,384,115)),
 ('Housing','back',(680,57,735,92),(338,55,380,85)),
 ('Snow','entry',(159,35,237,43),(340,44,377,50)),
 ('Crossarm','entry',(151,133,224,140),(330,114,369,120))]
def samples(im,box):
    p=np.array(im.crop(box)).reshape(-1,3)
    return np.round(p.mean(0)).astype(int),np.round(p.std(0)).astype(int)
for key in sys.argv[1:] or ['017','017-medium','017-high']:
    views={name:Image.open(root/f'{key}-{name}.png').convert('RGB') for name in ('entry','right','back')}
    assert all(i.size==(800,640) for i in views.values())
    print(key,'              Reference RGB / Render RGB / Delta / Reference and render deviation')
    for label,view,a,b in probes:
        source,sa=samples(ref,a)
        out,sb=samples(views[view],b)
        print(f'{label:14}',source,out,out-source,sa,sb)
