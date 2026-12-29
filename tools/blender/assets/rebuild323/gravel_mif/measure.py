"""Compare corresponding rocks and fines, keeping the foreground only."""
import json
from pathlib import Path
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323/mif'
ref=Path('zig-out/environment-review/rebuild323/references/060-gravel.png')
def sample(path,locations):
    img=np.asarray(Image.open(path).convert("RGB"))
    results={}
    for key,parts in locations.items():
        values=np.concatenate([img[y:y+h,x:x+w].reshape(-1,3) for x,y,w,h in parts])
        values=values[values[:,2]<192]
        results[key]=np.rint(np.percentile(values,[10,50,90],axis=0)).astype(int).tolist()
    return results

stats={'reference':sample(ref,dict(buff=[(75,322,52,17)],dark=[(143,289,26,21),(401,398,32,14)],
        taupe=[(239,375,37,16),(390,166,24,10)],stone=[(671,259,35,12),(642,218,17,13)],
        fines=[(115,343,52,14),(427,383,40,17)]))}
for name in ['060','060-medium','060-high']:
    stats[name]=sample(root/(name+'-entry.png'),dict(buff=[(83,383,51,16)],
        dark=[(137,347,30,16),(428,511,27,17)],taupe=[(246,478,33,17),(398,153,26,10)],
        stone=[(710,316,29,13),(675,240,23,13)],fines=[(121,323,33,10),(609,204,45,18)]))
for k,v in stats.items():
    print(k,v)
(root/'060.colors.json').write_text(json.dumps(stats,indent=2)+"\n")
