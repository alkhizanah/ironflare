"""Paired interior patches, fixed six-view review cameras and supplied 1536x1024 sheet."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
root=Path('/home/siduck/ssd/ironflare/rebuild323/asset')
sheet=Image.open('zig-out/environment-review/rebuild323/references/014-fence.png')
assert sheet.size==(1536,1024)

def samples(im,boxes):
    p=np.concatenate([np.array(im.crop(box)).reshape(-1,3) for box in boxes])
    return np.round(p.mean(0)).astype(int),np.round(p.std(0)).astype(int)

def strips(xs,half,y,Y):
    return [(x-half,y,x+half,Y) for x in xs]

centres=[180,225,267,310,353,395,441,487,534,581]
xs=[round(400+(i-5)*51.45) for i in range(11)]
patches=[
('Slat centre',strips(centres,9,199,269),strips(xs,11,238,336)),
('Slat top',strips(centres,9,101,131),strips(xs,11,120,152)),
('End posts',[(111,211,137,263),(624,210,649,265)],[(70,236,97,337),(702,236,728,337)]),
('Top rail',[(154,158,604,181)],[(108,187,692,215)]),
('Low rail',[(156,295,600,318)],[(108,362,692,389)]),
('Rail powder',[(192,145,586,151)],[(130,170,670,176)]),
('Drift centre',[(299,429,393,464)],[(305,544,395,578)])]
for key in sys.argv[1:] or ['014','014-medium','014-high']:
    view=Image.open(root/(key+'-entry.png')).convert('RGB')
    rear=Image.open(root/(key+'-back.png')).convert('RGB')
    assert view.size==rear.size==(800,640)
    print(key, '             Reference RGB / Render RGB / Delta / Std Dev')
    for name,ref,probe in patches+[('Rear leg',[(864,375,877,405)],[(76,348,96,438)])]:
        a,av=samples(sheet,ref)
        b,bv=samples(rear if name=='Rear leg' else view,probe)
        print(f'{name:15}',a,b,b-a,av,bv)
