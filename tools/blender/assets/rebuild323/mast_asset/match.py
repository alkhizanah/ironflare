"""Manually matched regions in the generated sheet and registered front render."""
from pathlib import Path
import numpy as np
from PIL import Image
import sys
from plan import OUT
def regions(sheet):
    if sheet:
        return {'panel':[(324,402,371,468)],'vane':[(310,53,324,61),(308,65,323,69)],
                'case':[(212,539,250,562)],'timber':[(278,686,321,710),(335,686,353,709)],
                'stake':[(171,515,180,545),(171,581,180,609)],
                'anchor':[(426,671,456,692),(247,724,281,746)],
                'skirts':[(231,y,292,y+7) for y in (93,111,132)],
                'legs':[(234,168,240,196),(285,167,290,198)],
                'cups':[(211,23,223,36),(292,22,306,35)],
                'snow':[(145,682,165,704),(185,687,204,708)]}
    return {'panel':[(452,372,489,417)],'vane':[(458,62,464,68),(457,74,464,78)],
            'case':[(386,477,413,490)],'timber':[(451,582,462,594)],
            'stake':[(339,462,344,478),(339,501,344,518)],
            'anchor':[(509,575,527,593),(411,585,428,603)],
            'skirts':[(397,y,441,y+5) for y in (87,102,117)],
            'legs':[(400,142,405,174),(435,142,440,174)],
            'cups':[(390,44,396,50),(456,43,463,50)],
            'snow':[(347,581,365,595),(333,589,347,598)]}
def sample(path,sheet=False):
    im=np.array(Image.open(path).convert('RGB')).astype('f')
    ans={}
    for tag,boxes in regions(sheet).items():
        cols=np.concatenate([im[y:v,x:u].reshape(-1,3) for x,y,u,v in boxes])
        ans[tag]=cols.mean(axis=0).round().astype(int)
    return ans
def compare(path):
    ref=sample(Path('zig-out/environment-review/rebuild323/references/023-mast.png'),True)
    q=sample(path)
    print(path.name)
    for key,rgb in ref.items():print(key,rgb,q[key])
if __name__=='__main__':
    for stem in sys.argv[1:] or ['023-high']:compare(OUT/(stem+'-entry.png'))
