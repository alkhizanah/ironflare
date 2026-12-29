"""Compare interior RGB patches at the matched front elevation in the six-view rig."""
from pathlib import Path
from PIL import Image
import numpy as np
import sys

folder=Path('/home/siduck/ssd/ironflare/rebuild323/asset')
ref=Image.open('zig-out/environment-review/rebuild323/references/022-lookout.png').convert('RGB')
assert ref.size==(1024,1536)
patches=[
    ('Upper leg',(145,305,160,330),(307,292,315,312)),
    ('Lower leg',(124,554,137,600),(295,499,302,525)),
    ('Girt',(150,517,225,531),(324,470,376,479)),
    ('Footing',(91,686,125,712),(286,593,298,603)),
    ('Deck fascia',(170,240,297,248),(333,255,468,263)),
    ('Glass sky',(165,103,183,124),(331,124,342,141)),
    ('Glass field',(163,134,182,154),(330,151,341,170)),
    ('Door',(234,130,278,162),(383,170,417,192)),
    ('Chestnut siding',(154,178,205,197),(321,203,339,220)),
    ('Bearing plate',(148,260,162,279),(309,267,321,284)),
    ('Hip roof',(216,37,295,53),(359,52,442,63)),
]
def sample(im,box):
    a=np.array(im.crop(box)).reshape(-1,3)
    return np.round(a.mean(0)).astype(int),np.round(a.std(0)).astype(int)
for key in sys.argv[1:] or ['022','022-medium','022-high']:
    im=Image.open(folder/(key+'-entry.png')).convert('RGB')
    assert im.size==(800,640)
    print(key,'             Reference / rendered / delta / reference and rendered RGB deviation')
    for name,target,probe in patches:
        a,s=sample(ref,target)
        b,t=sample(im,probe)
        print(f'{name:18}',a,b,b-a,s,t)
