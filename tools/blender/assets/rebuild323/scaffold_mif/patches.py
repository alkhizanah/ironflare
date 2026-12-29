"""Median sRGB in corresponding patches of the turnaround and the rendered geometry."""
import json
from pathlib import Path
import numpy as np
from PIL import Image

OUT=Path.home()/'ssd/ironflare/rebuild323/mif'
REF=Path('zig-out/environment-review/rebuild323/references')


def sample(path,parts):
    image=np.asarray(Image.open(path).convert("RGB"))
    result={}
    for name,rectangles in parts.items():
        patches=[image[y:y+h,x:x+w].reshape(-1,3) for x,y,w,h in rectangles]
        result[name]=np.rint(np.median(np.concatenate(patches),axis=0)).astype(int).tolist()
    return result


def compare(title,target,rendered):
    stem=title[:3]
    rows={'reference':sample(REF/(title+'.png'),target)}
    for suffix in ('','-medium','-high'):
        name=stem+suffix
        rows[name]={}
        for view,parts in rendered.items():
            rows[name].update(sample(OUT/(name+'-'+view+'.png'),parts))
    for key,row in rows.items():
        print(key,row)
    (OUT/(stem+'.colors.json')).write_text(json.dumps(rows,indent=2)+'\n')
